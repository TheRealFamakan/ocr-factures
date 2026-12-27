"""
P3 - Lecture OCR avec TrOCR.

Fonction principale :
    lire_regions(image_nettoyee, regions)

Entree :
    - image_nettoyee : chemin ou image BGR nettoyee par P1 (la meme que celle donnee a P2).
    - regions : liste de dictionnaires contenant les quadrilateres de P2.

Sortie :
    [
        {
            "text": "TOTAL 12500",
            "quad": [[x1,y1], [x2,y2], [x3,y3], [x4,y4]],
            "row_id": 0,
            "reading_order": 0,
            "confidence": 0.95
        }
    ]
"""

from __future__ import annotations

import os
from pathlib import Path
from functools import lru_cache

import cv2
import numpy as np


# ============================================================
# CONFIGURATION
# ============================================================

NOM_MODELE = "microsoft/trocr-base-printed"
PETIT_COTE = 16
BATCH_SIZE = 16


# ============================================================
# 1. CHARGEMENT DE L'IMAGE
# ============================================================

def _charger_image(image) -> np.ndarray:
    """
    Charge une image depuis un chemin ou accepte un tableau BGR.
    """

    if isinstance(image, (str, os.PathLike)):
        chemin = Path(image)

        if not chemin.is_file():
            raise FileNotFoundError(f"Image introuvable : {chemin}")

        img = cv2.imdecode(
            np.fromfile(str(chemin), dtype=np.uint8),
            cv2.IMREAD_COLOR
        )

        if img is None:
            raise ValueError(f"Impossible de lire l'image : {chemin}")

        return img

    if not isinstance(image, np.ndarray):
        raise TypeError("image_nettoyee doit être un chemin ou un tableau NumPy.")

    if image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("L'image doit être une image couleur BGR à 3 canaux.")

    return image


# ============================================================
# 2. NORMALISATION DES QUADRILATERES
# ============================================================

def _ordonner_quad(points) -> np.ndarray:
    """
    Ordonne les quatre points :
    haut-gauche, haut-droit, bas-droit, bas-gauche.
    """

    points = np.asarray(points, dtype=np.float32).reshape(-1, 2)

    if len(points) < 4:
        raise ValueError("Un quadrilatère doit contenir quatre points.")

    if len(points) > 4:
        points = cv2.boxPoints(cv2.minAreaRect(points))

    centre = points.mean(axis=0)

    angles = np.arctan2(
        points[:, 1] - centre[1],
        points[:, 0] - centre[0]
    )

    points = points[np.argsort(angles)]

    # Le premier point correspond au point supérieur gauche
    points = np.roll(
        points,
        -int(np.argmin(points.sum(axis=1))),
        axis=0
    )

    return points.astype(np.float32)


# ============================================================
# 3. EXTRACTION DU TEXTE (CROP)
# ============================================================

def _decouper_region(image: np.ndarray, quad: np.ndarray) -> np.ndarray:
    """
    Extrait une région de texte avec correction perspective.
    """

    tl, tr, br, bl = quad

    largeur = int(round(max(
        np.linalg.norm(tr - tl),
        np.linalg.norm(br - bl)
    )))

    hauteur = int(round(max(
        np.linalg.norm(bl - tl),
        np.linalg.norm(br - tr)
    )))

    if largeur < 2 or hauteur < 2:
        raise ValueError("Quadrilatère invalide.")

    destination = np.float32([
        [0, 0],
        [largeur - 1, 0],
        [largeur - 1, hauteur - 1],
        [0, hauteur - 1]
    ])

    matrice = cv2.getPerspectiveTransform(quad, destination)

    crop = cv2.warpPerspective(
        image,
        matrice,
        (largeur, hauteur),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE
    )

    gris = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)

    if gris.max() < 20 or gris.std() < 2:
        raise ValueError("Région vide, noire ou uniforme.")

    return crop


# ============================================================
# 4. AGRANDISSEMENT DES PETITES REGIONS
# ============================================================

def _preparer_petit(image: np.ndarray) -> np.ndarray:
    """
    Agrandit les petits crops sans déformer leur contenu.
    """

    hauteur, largeur = image.shape[:2]

    facteur = max(1.0, 32 / hauteur)

    if facteur > 1:
        image = cv2.resize(
            image,
            (
                max(1, round(largeur * facteur)),
                32
            ),
            interpolation=cv2.INTER_CUBIC
        )

    h, w = image.shape[:2]

    bord = np.concatenate([
        image[0],
        image[-1],
        image[:, 0],
        image[:, -1]
    ])

    couleur = [int(v) for v in np.median(bord, axis=0)]

    return cv2.copyMakeBorder(
        image,
        max(0, 32 - h) // 2 + 4,
        max(0, 32 - h) - max(0, 32 - h) // 2 + 4,
        max(0, 32 - w) // 2 + 4,
        max(0, 32 - w) - max(0, 32 - w) // 2 + 4,
        cv2.BORDER_CONSTANT,
        value=couleur
    )


# ============================================================
# 5. CHARGEMENT DU MODELE TrOCR
# ============================================================

@lru_cache(maxsize=1)
def _charger_trocr():
    """
    Charge TrOCR une seule fois.
    Le modèle est téléchargé automatiquement depuis Hugging Face.
    Retourne une fonction : liste de crops BGR -> [(texte, confiance)].
    """

    import torch
    from PIL import Image
    from transformers import (
        TrOCRProcessor,
        VisionEncoderDecoderModel
    )

    device = "cuda" if torch.cuda.is_available() else "cpu"

    print(f"[P3] Chargement de TrOCR sur {device}...")

    processor = TrOCRProcessor.from_pretrained(NOM_MODELE)

    modele = VisionEncoderDecoderModel.from_pretrained(
        NOM_MODELE
    ).to(device).eval()

    # Certaines versions de transformers n'initialisent pas ces poids : on les recalcule.
    for m in modele.modules():
        if type(m).__name__ == "TrOCRSinusoidalPositionalEmbedding":
            n, dim = m.weights.shape
            m.weights = m.get_embedding(n, dim, m.padding_idx).to(device)

    pad = modele.generation_config.pad_token_id
    pad = processor.tokenizer.pad_token_id if pad is None else pad

    def reconnaitre(crops):
        images_pil = [
            Image.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
            for crop in crops
        ]

        entrees = processor(
            images=images_pil,
            return_tensors="pt"
        ).pixel_values.to(device)

        with torch.inference_mode():
            sorties = modele.generate(
                entrees,
                max_new_tokens=48,
                num_beams=1,
                do_sample=False,
                output_scores=True,
                return_dict_in_generate=True
            )

        textes = processor.batch_decode(
            sorties.sequences,
            skip_special_tokens=True
        )

        # Confiance = probabilité moyenne des mots générés (entre 0 et 1)
        log_probs = torch.stack(
            [torch.log_softmax(s.float(), dim=-1) for s in sorties.scores],
            dim=1
        )
        tokens = sorties.sequences[:, -log_probs.shape[1]:]
        choisis = log_probs.gather(2, tokens.unsqueeze(-1)).squeeze(-1)
        masque = (tokens != pad).float()
        confiances = torch.exp(
            (choisis * masque).sum(1) / masque.sum(1).clamp(min=1)
        )

        return [
            (texte.strip(), float(c))
            for texte, c in zip(textes, confiances.cpu())
        ]

    # Contrôle : un texte connu doit être relu correctement, sinon les poids sont mal chargés
    test = np.full((70, 330, 3), 255, np.uint8)
    cv2.putText(test, "TOTAL 12500", (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (0, 0, 0), 2)
    lu = reconnaitre([test])[0][0]
    if "TOTAL" not in lu.upper() and "12500" not in lu:
        raise RuntimeError(f"TrOCR produit une sortie aberrante ({lu!r}) : poids mal chargés")

    print("[P3] TrOCR chargé.")

    return reconnaitre


# ============================================================
# 6. CALCUL DE L'ORDRE DE LECTURE
# ============================================================

def _ordre_lecture(quads: list[np.ndarray]):
    """
    Classe les régions par rangée, puis de gauche à droite.
    """

    if not quads:
        return [], []

    Q = np.array(quads, dtype=np.float32)

    directions = Q[:, 1] - Q[:, 0]

    angle = -np.median(
        np.arctan2(directions[:, 1], directions[:, 0])
    )

    rotation = np.array([
        [np.cos(angle), np.sin(angle)],
        [-np.sin(angle), np.cos(angle)]
    ])

    centres = Q.mean(axis=1) @ rotation

    hauteur_mediane = np.median(
        np.linalg.norm(Q[:, 3] - Q[:, 0], axis=1)
    )

    rangs = [0] * len(Q)
    rang = -1
    dernier_y = None

    for i in np.argsort(centres[:, 1]):

        y = centres[i, 1]

        if dernier_y is None or y - dernier_y > 0.6 * hauteur_mediane:
            rang += 1

        rangs[i] = rang
        dernier_y = y

    ordres = [0] * len(Q)

    indices = sorted(
        range(len(Q)),
        key=lambda i: (rangs[i], centres[i, 0])
    )

    for position, i in enumerate(indices):
        ordres[i] = position

    return ordres, rangs


# ============================================================
# 7. FONCTION PRINCIPALE UTILISEE PAR P4
# ============================================================

def lire_regions(
    image_nettoyee,
    regions,
    batch_size: int = BATCH_SIZE
) -> list[dict]:
    """
    Reconnaît le texte dans les régions détectées par P2.

    Paramètres
    ----------
    image_nettoyee :
        Chemin ou tableau BGR de l'image nettoyée par P1.

    regions :
        Liste de dictionnaires contenant la clé "quad".

    batch_size :
        Nombre de régions traitées simultanément.

    Retour
    ------
    Liste triée par ordre de lecture de dictionnaires contenant :
        text, quad, row_id, reading_order, confidence.
    Les régions invalides (hors image, dégénérées, crop noir) sont ignorées.
    Le texte est celui de TrOCR : souvent en MAJUSCULES, et "," / "." peuvent
    être confondus dans les montants.
    """

    if not isinstance(batch_size, int) or batch_size <= 0:
        raise ValueError("batch_size doit être positif.")

    if regions is None:
        raise ValueError("regions ne doit pas être None.")

    image = _charger_image(image_nettoyee)

    hauteur, largeur = image.shape[:2]

    quads_valides = []
    crops = []

    nb_invalides = 0

    for region in regions:

        try:
            if not isinstance(region, dict):
                raise ValueError("Format de région incorrect.")

            quad = _ordonner_quad(region["quad"])

            # Vérification des coordonnées
            if (
                (quad[:, 0] < 0).any()
                or (quad[:, 0] >= largeur).any()
                or (quad[:, 1] < 0).any()
                or (quad[:, 1] >= hauteur).any()
            ):
                raise ValueError("Coordonnées hors image.")

            crop = _decouper_region(image, quad)

            if min(crop.shape[:2]) < PETIT_COTE:
                crop = _preparer_petit(crop)

            quads_valides.append(quad)
            crops.append(crop)

        except (ValueError, KeyError, TypeError, cv2.error):
            nb_invalides += 1
            continue

    if nb_invalides:
        print(f"[P3] {nb_invalides} régions invalides ignorées.")

    if not crops:
        return []

    # Reconnaissance
    reconnaitre = _charger_trocr()

    predictions = []

    for debut in range(0, len(crops), batch_size):

        lot = crops[debut:debut + batch_size]

        predictions.extend(reconnaitre(lot))

    if len(predictions) != len(crops):
        raise RuntimeError("Le nombre de prédictions ne correspond pas aux crops.")

    # Ordre de lecture
    ordres, rangs = _ordre_lecture(quads_valides)

    resultats = []

    for quad, prediction, ordre, rang in zip(
        quads_valides,
        predictions,
        ordres,
        rangs
    ):

        texte, confiance = prediction

        resultats.append({
            "text": texte,
            "quad": [
                [round(float(x), 1), round(float(y), 1)]
                for x, y in quad
            ],
            "row_id": int(rang),
            "reading_order": int(ordre),
            "confidence": round(float(confiance), 4)
        })

    resultats.sort(key=lambda x: x["reading_order"])

    return resultats
