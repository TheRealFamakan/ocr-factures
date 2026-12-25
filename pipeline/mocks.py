"""Mêmes interfaces que les adaptateurs P1/P2/P3, en attendant leurs modules."""
from pathlib import Path


def nettoyer_image(chemin_image: str) -> str:
    chemin = Path(chemin_image)
    if not chemin.is_file():
        raise FileNotFoundError(f"Image introuvable : {chemin_image}")
    return str(chemin)


def detecter_rectangles(chemin_image: str) -> list[dict]:
    return []


def lire_rectangles(chemin_image: str, rectangles: list[dict]) -> list[dict]:
    return []
