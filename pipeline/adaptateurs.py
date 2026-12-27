"""Adaptateurs à interface stable pour les étapes P1, P2 et P3."""
from m1_nettoyage.nettoyeur import nettoyer_image
from m2_detection.detecteur import detecter_texte
from m3_lecture.lecteur import lire_regions


def adapter_p1(chemin_image: str) -> str:
    return nettoyer_image(chemin_image)


def adapter_p2(chemin_image: str) -> list[dict]:
    return detecter_texte(chemin_image)


def adapter_p3(chemin_image: str, rectangles: list[dict]) -> list[dict]:
    return lire_regions(chemin_image, rectangles)
