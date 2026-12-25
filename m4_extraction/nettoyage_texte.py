"""Normalisation des valeurs textuelles extraites de factures françaises."""

import re


_MONTANT_RE = re.compile(
    r"^[+-]?(?:\d{1,3}(?:[ .]\d{3})+|\d+)(?:,\d{1,2})?$"
)
_DEVISE_RE = re.compile(r"^(?:(?:MAD|EUR|DH|€)\s*)|(?:\s*(?:MAD|EUR|DH|€))$", re.IGNORECASE)


def normaliser_texte(texte: str) -> str:
    """Remplace les suites d'espaces, y compris insécables, par un espace."""
    return " ".join(texte.split())


def normaliser_montant(texte: str) -> float | None:
    """Convertit un montant français en nombre, ou renvoie None s'il est invalide."""
    valeur = normaliser_texte(texte)
    valeur = _DEVISE_RE.sub("", valeur).strip()

    if not _MONTANT_RE.fullmatch(valeur):
        return None

    valeur = valeur.replace(" ", "").replace(".", "").replace(",", ".")
    return float(valeur)
"""Nettoyage du texte : nombres ('1 234,56' -> 1234.56) et dates (-> 'AAAA-MM-JJ')."""
import re

REGEX_NOMBRE = (r"\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?"      # 120.000   1.234.567
                r"|\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?"      # 120,000
                r"|\d{1,3}(?: \d{3})+(?![.,]?\d)"         # 377 859
                r"|\d+(?:[.,]\d+)?")

def nombres_dans(ligne):
    valeurs = []
    for m in re.finditer(REGEX_NOMBRE, ligne):
        v = nettoyer_nombre(m.group())
        if v is not None and len(m.group()) <= 11:
            valeurs.append(v)
    return valeurs

def dernier_nombre(ligne):
    n = nombres_dans(ligne)
    return n[-1] if n else None

def nettoyer_nombre(s):
    """Transforme '1 234,56', '45.000' ou '1,234.56' en nombre. None si impossible."""
    s = re.sub(r"[^\d.,]", "", s.replace(" ", ""))
    if not s:
        return None
    if "," in s and "." in s:                      # les deux : le dernier signe est la virgule décimale
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s or "." in s:
        sep = "," if "," in s else "."
        parties = s.split(sep)
        if len(parties[-1]) == 3 and len(parties) >= 2:   # ex: 45.000 -> milliers
            s = "".join(parties)
        else:
            s = ".".join(["".join(parties[:-1]), parties[-1]])
    try:
        return float(s)
    except ValueError:
        return None

def nettoyer_date(texte):
    """Cherche une date et la renvoie en 'AAAA-MM-JJ'. None si rien trouvé."""
    m = re.search(r"\b(20\d{2})[/\-.](\d{1,2})[/\-.](\d{1,2})\b", texte)
    if m:
        a, mo, j = m.groups()
    else:
        m = re.search(r"\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})\b", texte)
        if not m:
            return None
        j, mo, a = m.groups()
        if len(a) == 2:
            a = "20" + a
    j, mo, a = int(j), int(mo), int(a)
    if not (1 <= mo <= 12 and 1 <= j <= 31):
        return None
    return f"{a:04d}-{mo:02d}-{j:02d}"

def recoller(texte):
    """'16, 500' (coupé en deux) devient '16.500'."""
    return re.sub(r"(\d)[.,]\s+(\d{3})\b", r"\1.\2", texte)

MOIS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}

def nettoyer_date_plus(texte):
    d = nettoyer_date(texte)
    if d:
        return d
    m = re.search(r"\b(\d{1,2})[\s\-/.,]*([A-Za-z]{3})[a-z]*[\s\-/.,]*(\d{2,4})\b", texte)
    if m and m.group(2).lower() in MOIS:
        j, mo, a = int(m.group(1)), MOIS[m.group(2).lower()], int(m.group(3))
        if a < 100:
            a += 2000
        if 1 <= j <= 31:
            return f"{a:04d}-{mo:02d}-{j:02d}"
    return None