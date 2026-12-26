"""
nettoyeur.py — Module P1 (nettoyage et prétraitement d'image) pour le projet OCR factures.

Point d'entrée principal exploitable par P2 :
    from m1_nettoyage.nettoyeur import nettoyer_image

    chemin_propre = nettoyer_image("data/originales/facture_001.jpg")
    # -> renvoie le chemin (str) de l'image nettoyée (exploitable directement par P2)

Ce module est la source unique de vérité partagée entre :
- le pipeline applicatif (P1 -> P2 -> P3 -> P4)
- les notebooks Google Colab (prétraitement CORD v2 et SROIE avec sauvegarde sur Drive)

Principes :
- Chaque image traverse les 10 étapes en mémoire (aucune recompression JPEG intermédiaire).
- Les étapes géométriques (recadrage, perspective, rotation, redimensionnement) produisent
  une matrice homogène 3×3 cumulée permettant de recaler les annotations (quads CORD, bboxes SROIE).
- Les étapes conditionnelles (perspective, angle, éclairage, contraste, bruit, netteté)
  ne s'appliquent que si la mesure dépasse le seuil défini dans CFG_DEFAUT.
"""

from __future__ import annotations

import argparse
import ast
import copy
import json
import math
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

import cv2
import numpy as np

# ---------------------------------------------------------------------------
# Configuration par défaut (seuils calibrés sur l'EDA CORD v2)
# ---------------------------------------------------------------------------
CFG_DEFAUT: dict[str, Any] = {
    "cote_detection": 1280,
    "recadrage": {"margin": 0.02, "min_area": 0.15, "max_area": 0.98, "min_keep": 0.60},
    "perspective": {
        "trapeze_min": 0.10,
        "trapeze_max": 0.35,
        "angle_dev_max": 20,
        "quad_sur_contour_min": 0.95,
        "aire_min": 0.35,
        "aire_max": 0.995,
        "cotes_au_bord_max": 0,
        "marge_bord": 0.015,
        "ratio_aspect": (0.7, 1.4),
    },
    "angle": {"plage": 5.0, "pas": 0.5, "angle_min": 1.0, "gain_min": 0.10},
    "taille": {"cote_cible": 1280, "agrandir": False},
    "eclairage": {"ombre_ratio_max": 0.6, "zone_sombre_max": 0.15},
    "contraste": {"std_max": 30, "clip": 2.0, "grille": 8},
    "bruit": {"seuil": 1.5, "h": 3},
    "nettete": {"seuil": 50, "sigma": 1.2, "force": 0.6},
    "jpeg_qualite": 92,
}

NOMS_ETAPES: dict[str, str] = {
    "01": "chargement",
    "02": "recadrage",
    "03": "perspective",
    "04": "redressement_angle",
    "05": "redimensionnement",
    "06": "eclairage",
    "07": "contraste",
    "08": "debruitage",
    "09": "nettete",
    "10": "final",
}

RACINE_PROJET = Path(__file__).resolve().parent.parent
DOSSIER_SORTIE_DEFAUT = RACINE_PROJET / "data" / "nettoyees"


# ---------------------------------------------------------------------------
# Utilitaires E/S et géométrie
# ---------------------------------------------------------------------------
def fusionner_cfg(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Fusionne une configuration partielle avec CFG_DEFAUT sans muter l'original."""
    resultat = copy.deepcopy(CFG_DEFAUT)
    if not cfg:
        return resultat
    for cle, val in cfg.items():
        if isinstance(val, dict) and isinstance(resultat.get(cle), dict):
            resultat[cle].update(val)
        else:
            resultat[cle] = val
    return resultat


def lire_image_rgb(chemin: str | Path) -> np.ndarray:
    """Lit une image en RGB (compatible chemins Unicode Windows & Google Drive).

    Utilise IMREAD_IGNORE_ORIENTATION pour conserver la grille de pixels telle quelle
    (cohérent avec les annotations CORD v2 et SROIE).
    """
    p = Path(chemin)
    if not p.exists():
        raise FileNotFoundError(f"Image introuvable : {p}")
    donnees = np.fromfile(str(p), dtype=np.uint8)
    bgr = cv2.imdecode(donnees, cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
    if bgr is None:
        raise IOError(f"Image illisible : {p}")
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def ecrire_image_rgb(chemin: str | Path, rgb: np.ndarray, jpeg_qualite: int = 92) -> str:
    """Enregistre une image RGB sur disque (compatible chemins Unicode Windows & Drive)."""
    p = Path(chemin)
    p.parent.mkdir(parents=True, exist_ok=True)
    ext = p.suffix.lower() or ".jpg"
    params: list[int] = []
    if ext in (".jpg", ".jpeg"):
        params = [cv2.IMWRITE_JPEG_QUALITY, int(jpeg_qualite)]
    elif ext == ".png":
        params = [cv2.IMWRITE_PNG_COMPRESSION, 3]
    elif ext == ".webp":
        params = [cv2.IMWRITE_WEBP_QUALITY, int(jpeg_qualite)]
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    ok, buf = cv2.imencode(ext, bgr, params)
    if not ok:
        raise IOError(f"Encodage impossible pour : {p}")
    buf.tofile(str(p))
    return str(p)


def reduire(img: np.ndarray, cote: int) -> tuple[np.ndarray, float]:
    """Réduit (sans agrandir) pour que le côté long vaille au plus `cote`."""
    h, w = img.shape[:2]
    f = min(1.0, cote / max(h, w))
    if f < 1.0:
        img = cv2.resize(
            img,
            (max(1, int(round(w * f))), max(1, int(round(h * f)))),
            interpolation=cv2.INTER_AREA,
        )
    return img, f


def mat3(M2: np.ndarray) -> np.ndarray:
    """Convertit une matrice affine 2×3 en matrice homogène 3×3."""
    return np.vstack([M2, [0.0, 0.0, 1.0]]).astype(float)


def _ordonner(pts: np.ndarray) -> np.ndarray:
    """Ordonne 4 coins : haut-gauche, haut-droit, bas-droit, bas-gauche."""
    s_ = pts.sum(axis=1)
    d_ = np.diff(pts, axis=1).ravel()
    return np.array(
        [pts[s_.argmin()], pts[d_.argmin()], pts[s_.argmax()], pts[d_.argmax()]],
        dtype=np.float32,
    )


# ---------------------------------------------------------------------------
# Fonctions de mesure réutilisables (EDA & pipeline)
# ---------------------------------------------------------------------------
def detecter_quad(
    img: np.ndarray,
    cote_detection: int = 1280,
) -> tuple[np.ndarray, float, float] | None:
    """Détecte le quadrilatère principal du document (coins dans la résolution d'origine)."""
    small, f = reduire(img, cote_detection)
    hs, ws = small.shape[:2]
    gris = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY) if small.ndim == 3 else small
    g = cv2.GaussianBlur(gris, (7, 7), 0)
    _, bw = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    bw = cv2.morphologyEx(bw, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (25, 25)))
    cnts, _ = cv2.findContours(bw, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts:
        return None
    c = max(cnts, key=cv2.contourArea)
    aire = cv2.contourArea(c) / (hs * ws)
    hull = cv2.convexHull(c)
    peri = cv2.arcLength(hull, True)
    quad = None
    for eps in (0.01, 0.02, 0.03, 0.05, 0.08):
        ap = cv2.approxPolyDP(hull, eps * peri, True)
        if len(ap) == 4:
            quad = ap.reshape(4, 2).astype(np.float32)
            break
    if quad is None:
        return None
    ratio_qh = cv2.contourArea(quad) / max(cv2.contourArea(hull), 1.0)
    return _ordonner(quad) / f, float(aire), float(ratio_qh)


def mesures_quad(q: np.ndarray) -> tuple[float, float, float, float, float, float]:
    """Retourne (haut, bas, gauche, droite, trapeze, ecart_angle_max)."""
    hg, hd, bd, bg = q
    dist = lambda a, b: float(np.linalg.norm(a - b))
    haut, bas, gauche, droite = dist(hg, hd), dist(bg, bd), dist(hg, bg), dist(hd, bd)
    trap = max(
        abs(haut - bas) / max(haut, bas, 1e-6),
        abs(gauche - droite) / max(gauche, droite, 1e-6),
    )
    devs = []
    for i in range(4):
        a, b = q[i - 1] - q[i], q[(i + 1) % 4] - q[i]
        cosang = float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))
        devs.append(abs(math.degrees(math.acos(max(-1.0, min(1.0, cosang)))) - 90.0))
    return haut, bas, gauche, droite, float(trap), float(max(devs))


def estimer_angle(
    im: np.ndarray,
    plage: float = 5.0,
    pas: float = 0.5,
    taille: int = 900,
    binarisation: str = "adaptatif",
) -> tuple[float, float]:
    """Estime l'angle (degrés) à appliquer pour redresser l'image et son gain de variance."""
    g = cv2.cvtColor(im, cv2.COLOR_RGB2GRAY) if im.ndim == 3 else im
    h, w = g.shape
    f = taille / max(h, w)
    if f < 1.0:
        g = cv2.resize(g, (max(1, int(w * f)), max(1, int(h * f))), interpolation=cv2.INTER_AREA)
    g = cv2.GaussianBlur(g, (3, 3), 0)
    if binarisation == "otsu":
        _, bw = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    else:
        bw = cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 31, 10)
    h, w = bw.shape

    def score(a: float) -> float:
        M = cv2.getRotationMatrix2D((w / 2, h / 2), a, 1.0)
        r = cv2.warpAffine(bw, M, (w, h), flags=cv2.INTER_NEAREST, borderValue=0)
        return float(r.sum(axis=1, dtype=np.float64).var())

    angles = np.arange(-plage, plage + pas / 2, pas)
    scores = np.array([score(float(a)) for a in angles])
    v0 = score(0.0)
    gain = (scores.max() - v0) / v0 if v0 > 0 else 0.0
    return float(angles[scores.argmax()]), float(gain)


def estimer_fond(g: np.ndarray) -> tuple[np.ndarray, float, float]:
    """Estime le fond lumineux (gris uint8) et renvoie (fond_full, ombre_ratio, zone_sombre)."""
    p = 256 / max(g.shape)
    pet = cv2.resize(
        g,
        (max(16, int(g.shape[1] * p)), max(16, int(g.shape[0] * p))),
        interpolation=cv2.INTER_AREA,
    )
    fond = cv2.GaussianBlur(
        cv2.morphologyEx(pet, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))),
        (0, 0),
        8,
    )
    hh, ww = fond.shape
    zone = fond[
        int(0.1 * hh) : max(int(0.9 * hh), int(0.1 * hh) + 1),
        int(0.1 * ww) : max(int(0.9 * ww), int(0.1 * ww) + 1),
    ].astype(np.float64)
    z8 = np.clip(zone, 0, 255).astype(np.uint8)
    seuil, _ = cv2.threshold(z8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    clair, sombre = zone[zone > seuil], zone[zone <= seuil]
    if clair.size > 0.2 * zone.size and sombre.size > 0.02 * zone.size and clair.mean() - sombre.mean() > 60:
        zone = clair
    q5, q50, q95 = np.percentile(zone, [5, 50, 95])
    ombre_ratio = float(q5 / q95) if q95 > 0 else 1.0
    zone_sombre = float((zone < 0.8 * q50).mean())
    fond_full = cv2.resize(fond, (g.shape[1], g.shape[0]), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    return fond_full, ombre_ratio, zone_sombre


def mesurer_bruit(gc: np.ndarray) -> float:
    """Écart-type du résidu (image - médian 3×3) sur les zones sans contours."""
    res = gc.astype(np.float32) - cv2.medianBlur(gc, 3).astype(np.float32)
    gb = cv2.GaussianBlur(gc, (5, 5), 0).astype(np.float32)
    grad = np.hypot(cv2.Sobel(gb, cv2.CV_32F, 1, 0), cv2.Sobel(gb, cv2.CV_32F, 0, 1))
    r = res[grad <= np.percentile(grad, 40)]
    lo, hi = np.percentile(r, [1, 99])
    return float(r[(r >= lo) & (r <= hi)].std())


# ---------------------------------------------------------------------------
# Étapes du pipeline (01 -> 10)
# Chaque fonction prend (img_rgb, cfg) et renvoie (img_rgb, M_3x3 | None, info)
# ---------------------------------------------------------------------------
EtapeResultat = tuple[np.ndarray, np.ndarray | None, dict[str, Any]]


def e01_chargement(img: np.ndarray, cfg: dict[str, Any] = CFG_DEFAUT) -> EtapeResultat:
    h, w = img.shape[:2]
    return img, None, {"W": int(w), "H": int(h), "ratio_h_w": round(h / w, 3)}


def e02_recadrage(img: np.ndarray, cfg: dict[str, Any] = CFG_DEFAUT) -> EtapeResultat:
    c = cfg["recadrage"]
    h, w = img.shape[:2]
    small, f = reduire(img, cfg["cote_detection"])
    hs, ws = small.shape[:2]
    g = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_RGB2GRAY), (7, 7), 0)
    _, bw = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    bw = cv2.morphologyEx(bw, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (25, 25)))
    cnts, _ = cv2.findContours(bw, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts:
        return img, None, {"applique": False, "statut": "raw_no_contour"}
    cmax = max(cnts, key=cv2.contourArea)
    frac = cv2.contourArea(cmax) / (hs * ws)
    if not (c["min_area"] <= frac <= c["max_area"]):
        return img, None, {
            "applique": False,
            "statut": "raw_area_out_of_range",
            "aire_contour": round(float(frac), 3),
        }
    x, y, cw, ch = cv2.boundingRect(cmax)
    mx, my = int(c["margin"] * ws), int(c["margin"] * hs)
    x0, y0 = max(0, x - mx), max(0, y - my)
    x1, y1 = min(ws, x + cw + mx), min(hs, y + ch + my)
    X0, Y0 = int(round(x0 / f)), int(round(y0 / f))
    X1, Y1 = min(w, int(round(x1 / f))), min(h, int(round(y1 / f)))
    garde = (X1 - X0) * (Y1 - Y0) / (h * w)
    if garde < c["min_keep"]:
        return img, None, {
            "applique": False,
            "statut": "raw_guarded_overcrop",
            "surface_gardee": round(float(garde), 3),
        }
    crop = img[Y0:Y1, X0:X1].copy()
    M = np.array([[1.0, 0.0, -float(X0)], [0.0, 1.0, -float(Y0)], [0.0, 0.0, 1.0]], dtype=float)
    return crop, M, {"applique": True, "statut": "crop_ok", "surface_gardee": round(float(garde), 3)}


def _cotes_au_bord(q: np.ndarray, w: int, h: int, marge: float = 0.015) -> int:
    """Compte le nombre de côtés du quadrilatère collés aux bords du cadre de l'image."""
    mx, my = marge * w, marge * h
    cotes = 0
    for i in range(4):
        p1, p2 = q[i], q[(i + 1) % 4]
        if (
            (p1[0] <= mx and p2[0] <= mx)
            or (p1[0] >= w - 1 - mx and p2[0] >= w - 1 - mx)
            or (p1[1] <= my and p2[1] <= my)
            or (p1[1] >= h - 1 - my and p2[1] >= h - 1 - my)
        ):
            cotes += 1
    return cotes


def e03_perspective(img: np.ndarray, cfg: dict[str, Any] = CFG_DEFAUT) -> EtapeResultat:
    c = cfg["perspective"]
    h, w = img.shape[:2]
    r = detecter_quad(img, cfg["cote_detection"])
    if r is None:
        return img, None, {"applique": False, "raison": "quad_non_detecte"}
    q, aire, ratio_qh = r
    coins_uniques = len({(round(float(x), 1), round(float(y), 1)) for x, y in q})
    haut, bas, g_, d_, trap, dev = mesures_quad(q)
    cotes_bord = _cotes_au_bord(q, w, h, marge=c.get("marge_bord", 0.015))
    info: dict[str, Any] = {
        "applique": False,
        "trapeze": round(trap, 3),
        "angle_dev": round(dev, 1),
        "aire_contour": round(aire, 3),
        "quad_sur_contour": round(ratio_qh, 3),
        "cotes_au_bord": int(cotes_bord),
    }
    if coins_uniques < 4:
        info["raison"] = "quad_degenere"
        return img, None, info
    if not (c["aire_min"] <= aire <= c["aire_max"]):
        info["raison"] = "aire_hors_plage"
        return img, None, info
    if ratio_qh < c["quad_sur_contour_min"]:
        info["raison"] = "quad_peu_fiable"
        return img, None, info
    if cotes_bord > c.get("cotes_au_bord_max", 0):
        info["raison"] = "quad_colle_au_bord"
        return img, None, info
    if trap < c["trapeze_min"]:
        info["raison"] = "deja_rectangulaire"
        return img, None, info
    if trap > c.get("trapeze_max", 0.35):
        info["raison"] = "trapeze_excessif"
        return img, None, info
    if dev > c["angle_dev_max"]:
        info["raison"] = "angles_aberrants"
        return img, None, info
    Wd, Hd = int(round(max(haut, bas))), int(round(max(g_, d_)))
    if Wd < 50 or Hd < 50 or not (c["ratio_aspect"][0] <= (Hd / Wd) / (h / w) <= c["ratio_aspect"][1]):
        info["raison"] = "aspect_aberrant"
        return img, None, info
    dst = np.array([[0, 0], [Wd - 1, 0], [Wd - 1, Hd - 1], [0, Hd - 1]], dtype=np.float32)
    M = cv2.getPerspectiveTransform(q, dst)
    out = cv2.warpPerspective(img, M, (Wd, Hd), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    info["applique"] = True
    return out, M.astype(float), info


def e04_redressement(img: np.ndarray, cfg: dict[str, Any] = CFG_DEFAUT) -> EtapeResultat:
    c = cfg["angle"]
    a, gain = estimer_angle(img, plage=c["plage"], pas=c["pas"])
    info = {"angle": a, "gain": round(gain, 3), "applique": False}
    if abs(a) < c["angle_min"] or gain < c["gain_min"]:
        return img, None, info
    h, w = img.shape[:2]
    M2 = cv2.getRotationMatrix2D((w / 2, h / 2), a, 1.0)
    out = cv2.warpAffine(img, M2, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    info["applique"] = True
    return out, mat3(M2), info


def e05_taille(img: np.ndarray, cfg: dict[str, Any] = CFG_DEFAUT) -> EtapeResultat:
    c = cfg["taille"]
    h, w = img.shape[:2]
    f = c["cote_cible"] / max(h, w)
    if f >= 1.0 and not c["agrandir"]:
        return img, None, {"applique": False, "facteur": 1.0, "W": int(w), "H": int(h)}
    nw, nh = max(1, int(round(w * f))), max(1, int(round(h * f)))
    out = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA if f < 1.0 else cv2.INTER_CUBIC)
    return out, np.diag([nw / w, nh / h, 1.0]), {
        "applique": True,
        "facteur": round(float(f), 3),
        "W": int(nw),
        "H": int(nh),
    }


def e06_eclairage(img: np.ndarray, cfg: dict[str, Any] = CFG_DEFAUT) -> EtapeResultat:
    c = cfg["eclairage"]
    _, ombre, sombre = estimer_fond(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY))
    info = {"ombre_ratio": round(ombre, 3), "zone_sombre": round(sombre, 3), "applique": False}
    if not (ombre < c["ombre_ratio_max"] or sombre > c["zone_sombre_max"]):
        return img, None, info
    lab = cv2.cvtColor(img, cv2.COLOR_RGB2LAB)
    L = lab[..., 0]
    fondL, _, _ = estimer_fond(L)
    fondL = np.maximum(fondL, 30.0)
    cible = float(np.percentile(fondL, 95))
    lab[..., 0] = np.clip(L.astype(np.float32) / fondL * cible, 0, 255).astype(np.uint8)
    info["applique"] = True
    return cv2.cvtColor(lab, cv2.COLOR_LAB2RGB), None, info


def e07_contraste(img: np.ndarray, cfg: dict[str, Any] = CFG_DEFAUT) -> EtapeResultat:
    c = cfg["contraste"]
    std = float(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).std())
    info = {"contraste_std": round(std, 1), "applique": False}
    if std >= c["std_max"]:
        return img, None, info
    lab = cv2.cvtColor(img, cv2.COLOR_RGB2LAB)
    clahe = cv2.createCLAHE(clipLimit=c["clip"], tileGridSize=(c["grille"], c["grille"]))
    lab[..., 0] = clahe.apply(lab[..., 0])
    info["applique"] = True
    return cv2.cvtColor(lab, cv2.COLOR_LAB2RGB), None, info


def e08_debruitage(img: np.ndarray, cfg: dict[str, Any] = CFG_DEFAUT) -> EtapeResultat:
    c = cfg["bruit"]
    b = mesurer_bruit(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY))
    info = {"bruit": round(b, 3), "applique": False}
    if b <= c["seuil"]:
        return img, None, info
    bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
    den = cv2.fastNlMeansDenoisingColored(bgr, None, c["h"], c["h"], 7, 21)
    info["applique"] = True
    return cv2.cvtColor(den, cv2.COLOR_BGR2RGB), None, info


def e09_nettete(img: np.ndarray, cfg: dict[str, Any] = CFG_DEFAUT) -> EtapeResultat:
    c = cfg["nettete"]
    n = float(cv2.Laplacian(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY), cv2.CV_64F).var())
    info = {"nettete": round(n, 1), "applique": False}
    if n >= c["seuil"]:
        return img, None, info
    flou = cv2.GaussianBlur(img, (0, 0), c["sigma"])
    out = cv2.addWeighted(img, 1.0 + c["force"], flou, -c["force"], 0)
    info["applique"] = True
    return out, None, info


def e10_final(img: np.ndarray, cfg: dict[str, Any] = CFG_DEFAUT) -> EtapeResultat:
    h, w = img.shape[:2]
    return img, None, {"W": int(w), "H": int(h)}


ETAPES: list[tuple[str, str, Callable[[np.ndarray, dict[str, Any]], EtapeResultat]]] = [
    ("01", "chargement", e01_chargement),
    ("02", "recadrage", e02_recadrage),
    ("03", "perspective", e03_perspective),
    ("04", "redressement_angle", e04_redressement),
    ("05", "redimensionnement", e05_taille),
    ("06", "eclairage", e06_eclairage),
    ("07", "contraste", e07_contraste),
    ("08", "debruitage", e08_debruitage),
    ("09", "nettete", e09_nettete),
    ("10", "final", e10_final),
]


# ---------------------------------------------------------------------------
# API principale P1 -> P2
# ---------------------------------------------------------------------------
def nettoyer_image_array(
    img_rgb: np.ndarray,
    cfg: dict[str, Any] | None = None,
    retourner_details: bool = False,
    callback_etape: Callable[[str, str, np.ndarray, dict[str, Any]], None] | None = None,
) -> np.ndarray | tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Exécute la chaîne de nettoyage complète en mémoire sur une image RGB."""
    conf = fusionner_cfg(cfg)
    img = img_rgb.copy()
    h0, w0 = img.shape[:2]
    T = np.eye(3, dtype=float)
    log: dict[str, Any] = {"W0": int(w0), "H0": int(h0)}

    for code_, nom_etape, fn in ETAPES:
        img, M, info = fn(img, conf)
        if M is not None:
            T = M @ T
        for k, v in info.items():
            log[f"{code_}_{k}"] = v
        if callback_etape is not None:
            callback_etape(code_, nom_etape, img, info)

    log["W_final"] = int(img.shape[1])
    log["H_final"] = int(img.shape[0])
    log["T"] = T.tolist()
    if retourner_details:
        return img, T, log
    return img


def nettoyer_image(
    chemin_entree: str | Path,
    chemin_sortie: str | Path | None = None,
    cfg: dict[str, Any] | None = None,
    dossier_etapes: dict[str, str | Path] | None = None,
    sauver_etapes: set[str] | None = None,
    retourner_details: bool = False,
) -> str | tuple[str, np.ndarray, dict[str, Any]]:
    """Nettoie une image à partir de son chemin et renvoie le chemin de l'image nettoyée.

    Paramètres
    ----------
    chemin_entree : str | Path
        Chemin vers l'image brute (JPG, PNG, BMP, WEBP, TIFF...).
    chemin_sortie : str | Path | None, optional
        Chemin de destination. Si None, enregistre dans `data/nettoyees/<nom_fichier>`.
    cfg : dict | None, optional
        Surcharge partielle de CFG_DEFAUT.
    dossier_etapes : dict[str, str | Path] | None, optional
        Mapping {"01": dossier_01, ..., "10": dossier_10} pour sauvegarder aussi les étapes
        intermédiaires (utilisé par le notebook Colab sur Google Drive).
    sauver_etapes : set[str] | None, optional
        Codes d'étapes à sauvegarder si `dossier_etapes` est fourni (toutes par défaut).
    retourner_details : bool, optional
        Si False (défaut, contrat P1 -> P2), renvoie uniquement le chemin (str) de l'image
        nettoyée. Si True, renvoie `(chemin_sortie, T_3x3, log)`.
    """
    entree = Path(chemin_entree)
    nom = entree.name
    conf = fusionner_cfg(cfg)

    if chemin_sortie is None:
        ext = entree.suffix.lower() if entree.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp") else ".jpg"
        sortie = DOSSIER_SORTIE_DEFAUT / f"{entree.stem}{ext}"
    else:
        sortie = Path(chemin_sortie)

    a_sauver = set(sauver_etapes) if sauver_etapes is not None else (set(dossier_etapes) if dossier_etapes else set())

    def _sauver_intermediaire(code_: str, _nom: str, im: np.ndarray, _info: dict[str, Any]) -> None:
        if dossier_etapes and code_ in a_sauver and code_ in dossier_etapes:
            ecrire_image_rgb(Path(dossier_etapes[code_]) / nom, im, jpeg_qualite=conf["jpeg_qualite"])

    img_rgb = lire_image_rgb(entree)
    img_finale, T, log = nettoyer_image_array(
        img_rgb,
        cfg=conf,
        retourner_details=True,
        callback_etape=_sauver_intermediaire if dossier_etapes else None,
    )
    log["image"] = nom
    log["chemin_entree"] = str(entree)
    chemin_final = ecrire_image_rgb(sortie, img_finale, jpeg_qualite=conf["jpeg_qualite"])
    log["chemin_sortie"] = chemin_final

    if retourner_details:
        return chemin_final, T, log
    return chemin_final


def nettoyer_lot(
    chemins_entree: list[str | Path],
    dossier_sortie: str | Path,
    cfg: dict[str, Any] | None = None,
    workers: int = 4,
) -> list[str]:
    """Nettoie un lot d'images en parallèle et renvoie la liste des chemins nettoyés."""
    dest = Path(dossier_sortie)
    dest.mkdir(parents=True, exist_ok=True)

    def _un(p: str | Path) -> str:
        pp = Path(p)
        return nettoyer_image(pp, dest / pp.name, cfg=cfg)  # type: ignore[return-value]

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        return list(pool.map(_un, chemins_entree))


# ---------------------------------------------------------------------------
# Utilitaires d'annotations (CORD v2 quads & SROIE bboxes)
# ---------------------------------------------------------------------------
def _parse_montant_texte(brut: str) -> float | None:
    """Parse une chaîne unique en montant float (sans taux % ni préfixes type 'Pb1')."""
    sans_pct = re.sub(r"\d+(?:[.,]\d+)?\s*%", " ", brut)
    # Recolle les séparateurs de milliers par espace (ex. '154 000' -> '154000')
    sans_pct = re.sub(r"\b(\d{1,3}(?:\s\d{3})+)\b", lambda m: m.group(1).replace(" ", ""), sans_pct)
    tokens = re.findall(r"\d[\d.,]*", sans_pct)
    if not tokens:
        return None
    if len(tokens) > 1:
        # S'il y a plusieurs nombres (ex. 'Pb1 10% 7,000' -> ['1', '7,000']), garder le dernier montant >= 2 chiffres
        txt = next((t for t in reversed(tokens) if len(re.sub(r"\D", "", t)) >= 2), tokens[-1])
    else:
        txt = tokens[0]
    txt = txt.strip(".,")
    if not txt:
        return None
    # Séparateurs de milliers purs (ex. 1.346.000 ou 60,000)
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", txt):
        return float(re.sub(r"[.,]", "", txt))
    # Milliers + décimales (ex. 1,234.56, 1.234,56, 9,817.8 ou 45.545.45)
    m = re.fullmatch(r"(\d{1,3}(?:[.,]\d{3})+)[.,](\d{1,2})", txt)
    if m:
        return float(re.sub(r"[.,]", "", m.group(1)) + "." + m.group(2))
    # Décimales simples (ex. 9.00, 60.30, 12,50)
    m = re.fullmatch(r"(\d+)[.,](\d{1,2})", txt)
    if m:
        return float(m.group(1) + "." + m.group(2))
    return float(re.sub(r"[.,]", "", txt))


def parse_montant(s: Any) -> float | None:
    """Convertit un montant texte (ou liste de montants CORD) en float.

    Exemples :
        '1.346.000'             -> 1346000.0
        '60,000'                -> 60000.0
        '40,000.'               -> 40000.0
        'Rp 25.500'             -> 25500.0
        'RM 60.30'              -> 60.3
        '1,234.56'              -> 1234.56
        '12,50'                 -> 12.5
        'Pb1 10% 7,000'         -> 7000.0
        ['49.636', '49.636']    -> 49636.0
        ['10.000%', '546']      -> 546.0
        ['9,817.8', '0']        -> 9817.8
        ['30.273 200', '3.027'] -> 3027.0
        None                    -> None
    """
    if s is None or isinstance(s, bool):
        return None
    if isinstance(s, (int, float)):
        return None if (isinstance(s, float) and math.isnan(s)) else float(s)
    if isinstance(s, str):
        brut = s.strip()
        if not brut:
            return None
        if brut.startswith("[") and brut.endswith("]"):
            try:
                lst = ast.literal_eval(brut)
            except (ValueError, SyntaxError):
                lst = None
            if isinstance(lst, (list, tuple)):
                return parse_montant(lst)
        return _parse_montant_texte(brut)
    if isinstance(s, (list, tuple)):
        candidats_propres: list[float] = []
        candidats_tous: list[float] = []
        for elem in s:
            if elem is None or isinstance(elem, bool):
                continue
            if isinstance(elem, (int, float)):
                if not (isinstance(elem, float) and math.isnan(elem)):
                    val = float(elem)
                    candidats_propres.append(val)
                    candidats_tous.append(val)
                continue
            brut = str(elem).strip()
            if not brut or "%" in brut:
                continue
            # Vérifie si l'élément contient un seul montant (sans espace parasite non-milliers)
            sans_prefix = re.sub(r"^(?:rp\.?|rm)\s*", "", brut, flags=re.IGNORECASE).strip()
            sans_milliers_sp = re.sub(r"\b(\d{1,3}(?:\s\d{3})+)\b", lambda m: m.group(1).replace(" ", ""), sans_prefix)
            est_propre = len(re.findall(r"\d[\d.,]*", sans_milliers_sp)) == 1
            val = _parse_montant_texte(brut)
            if val is None:
                continue
            candidats_tous.append(val)
            if est_propre:
                candidats_propres.append(val)
        pool = candidats_propres or candidats_tous
        if not pool:
            return None
        non_nuls = [v for v in pool if v != 0.0]
        return (non_nuls[-1] if non_nuls else pool[-1])
    return _parse_montant_texte(str(s))


def transformer_points(pts: np.ndarray, T: np.ndarray) -> np.ndarray:
    """Applique une matrice homogène 3×3 `T` à un tableau (N, 2) de points."""
    p = np.asarray(pts, dtype=float)
    hom = np.hstack([p, np.ones((len(p), 1), dtype=float)])
    res = (T @ hom.T).T
    return res[:, :2] / res[:, 2:3]


def transformer_quads(o: Any, T: np.ndarray) -> None:
    """Applique T (3×3) sur place à tous les quads CORD {x1,y1,...,x4,y4}."""
    if isinstance(o, dict):
        if all(k in o for k in ("x1", "y1", "x2", "y2", "x3", "y3", "x4", "y4")):
            pts = np.array([[float(o[f"x{i}"]), float(o[f"y{i}"])] for i in range(1, 5)])
            tr = transformer_points(pts, T)
            for i in range(1, 5):
                o[f"x{i}"] = round(float(tr[i - 1, 0]), 1)
                o[f"y{i}"] = round(float(tr[i - 1, 1]), 1)
            return
        for v in o.values():
            transformer_quads(v, T)
    elif isinstance(o, list):
        for v in o:
            transformer_quads(v, T)


def transformer_bboxes(
    bboxes: list[list[float | int]],
    T: np.ndarray,
    largeur: int | None = None,
    hauteur: int | None = None,
) -> list[list[int]]:
    """Transforme des boîtes SROIE [x0, y0, x1, y1] avec T (3×3) en boîtes englobantes recalées."""
    out: list[list[int]] = []
    for box in bboxes:
        if len(box) != 4:
            continue
        x0, y0, x1, y1 = (float(v) for v in box)
        coins = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], dtype=float)
        tr = transformer_points(coins, T)
        nx0, ny0 = float(tr[:, 0].min()), float(tr[:, 1].min())
        nx1, ny1 = float(tr[:, 0].max()), float(tr[:, 1].max())
        if largeur is not None:
            nx0 = max(0.0, min(float(largeur), nx0))
            nx1 = max(0.0, min(float(largeur), nx1))
        if hauteur is not None:
            ny0 = max(0.0, min(float(hauteur), ny0))
            ny1 = max(0.0, min(float(hauteur), ny1))
        out.append([int(round(nx0)), int(round(ny0)), int(round(nx1)), int(round(ny1))])
    return out


# ---------------------------------------------------------------------------
# Interface ligne de commande (tests rapides)
# ---------------------------------------------------------------------------
def _main() -> None:
    parser = argparse.ArgumentParser(description="Nettoyer une image de facture (module P1).")
    parser.add_argument("image", help="Chemin de l'image d'entrée.")
    parser.add_argument("-o", "--output", default=None, help="Chemin de l'image nettoyée.")
    parser.add_argument("--json", action="store_true", help="Afficher les métriques du traitement.")
    args = parser.parse_args()

    if args.json:
        chemin, _T, log = nettoyer_image(args.image, args.output, retourner_details=True)  # type: ignore[misc]
        print(json.dumps({"chemin_sortie": chemin, **log}, ensure_ascii=False, indent=2))
    else:
        print(nettoyer_image(args.image, args.output))


if __name__ == "__main__":
    _main()
