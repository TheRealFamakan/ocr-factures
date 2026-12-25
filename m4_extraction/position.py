"""Total trouvé grâce à la POSITION des mots (coordonnées des rectangles de P2/P3).
Idée : on prend le mot TOTAL et le nombre le plus proche à sa droite, à la même hauteur."""
import re

from .mots_cles import REGEX_TOTAL, total_a_eviter
from .nettoyage_texte import nombres_dans, recoller

def geom_region(r):
    xs = [p[0] for p in r["quad"]]
    ys = [p[1] for p in r["quad"]]
    return min(xs), max(xs), (min(ys) + max(ys)) / 2, max(max(ys) - min(ys), 1)

def est_nombre(texte):
    """Vrai si le morceau est surtout un nombre (ex. '41,000', 'RP224,908')."""
    return bool(re.search(r"\d", texte)) and len(re.sub(r"[^A-Za-z]", "", texte)) <= 3

def valeur_a_droite(regions, label, tol=0.5, poids=8):
    """Nombre le plus proche à droite du morceau 'label', à la même hauteur."""
    lx1, lx2, lcy, lh = geom_region(label)
    candidats = []
    for r in regions:
        if r is label or not est_nombre(r["text"]):
            continue
        x1, x2, cy, h = geom_region(r)
        if x1 < lx2 - 0.3 * lh:                       # le nombre doit être à droite
            continue
        dy = abs(cy - lcy)
        if dy > tol * max(lh, h):                      # et à peu près à la même hauteur
            continue
        candidats.append((dy * poids + (x1 - lx2), r, x2, h))
    if not candidats:
        return None
    candidats.sort(key=lambda t: t[0])
    _, meilleur, bx2, bh = candidats[0]
    texte = meilleur["text"]
    for _, r, _x2, _h in sorted(candidats[1:], key=lambda t: geom_region(t[1])[0]):
        x1 = geom_region(r)[0]
        if re.fullmatch(r"\s*\d{3}\s*", r["text"]) and 0 <= x1 - bx2 <= 2.5 * bh and re.search(r"[.,]\s*$", texte):
            texte += " " + r["text"]                   # '16,' + '500'
            break
    nombres = nombres_dans(recoller(texte))
    return nombres[-1] if nombres else None

def voisin_a_eviter(regions, label):
    """Vrai si le mot juste à droite est 'DISC', 'TAX', 'ITEMS'... (ex. 'TOTAL DISC')."""
    lx1, lx2, lcy, lh = geom_region(label)
    for r in regions:
        if r is label:
            continue
        x1, x2, cy, h = geom_region(r)
        if 0 <= x1 - lx2 <= 3 * lh and abs(cy - lcy) <= 0.5 * max(lh, h):
            if any(m in r["text"].lower() for m in ("disc", "tax", "item", "qty", "service")):
                return True
    return False

def trouver_total_position(regions):
    """Cherche les mots 'TOTAL' et lit le nombre à leur droite. Prend le dernier (ou 'GRAND TOTAL')."""
    trouves = []
    ordre = sorted(regions, key=lambda r: r.get("reading_order", 0))
    resume_taxes = [
        r.get("reading_order", 0) for r in ordre
        if re.search(r"\b(?:gst|tax|vat)\s+summary\b", r["text"], re.I)
    ]
    debut_resume_taxes = min(resume_taxes) if resume_taxes else None
    for r in ordre:
        t = r["text"].lower()
        if debut_resume_taxes is not None and r.get("reading_order", 0) > debut_resume_taxes:
            continue
        if REGEX_TOTAL.search(t) and not total_a_eviter(t) and not voisin_a_eviter(regions, r):
            v = valeur_a_droite(regions, r)
            if v is None:
                nombres = nombres_dans(recoller(r["text"]))
                v = nombres[-1] if nombres else None
            if v and v >= 1:
                trouves.append((v, "grand" in t))
    if not trouves:
        return None
    grands = [t for t in trouves if t[1]]
    return (grands[-1] if grands else trouves[-1])[0]

def bande_droite(regions, label, tol=0.5):
    """Texte des morceaux situés à droite de 'label', à la même hauteur."""
    lx1, lx2, lcy, lh = geom_region(label)
    morceaux = []
    for r in regions:
        if r is label:
            continue
        x1, x2, cy, h = geom_region(r)
        if x1 >= lx2 - 0.3 * lh and abs(cy - lcy) <= tol * max(lh, h):
            morceaux.append((x1, r["text"]))
    return " ".join(t for _, t in sorted(morceaux))