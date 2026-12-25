"""Orchestration P1 -> P2 -> P3 -> P4."""
from pathlib import Path

from m4_extraction import extraire
from m4_extraction.entrees import organiser, texte_depuis_regions

from .adaptateurs import adapter_p1, adapter_p2, adapter_p3


def traiter_image(chemin_image: str) -> dict:
    image_nettoyee = adapter_p1(chemin_image)
    rectangles = adapter_p2(image_nettoyee)
    regions = adapter_p3(image_nettoyee, rectangles)
    regions = organiser(regions)
    texte = texte_depuis_regions(regions)
    resultat = extraire(Path(chemin_image).stem, texte, regions or None)
    resultat["needs_review"] = True
    resultat["warnings"].insert(
        0, "P1, P2 et P3 sont simulés : leurs modules ne sont pas implémentés."
    )
    return resultat
