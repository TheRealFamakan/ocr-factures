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
