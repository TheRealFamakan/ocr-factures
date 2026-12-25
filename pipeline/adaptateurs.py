"""Adaptateurs à interface stable pour les étapes P1, P2 et P3."""
from . import mocks


def adapter_p1(chemin_image: str) -> str:
    return mocks.nettoyer_image(chemin_image)


def adapter_p2(chemin_image: str) -> list[dict]:
    return mocks.detecter_rectangles(chemin_image)


def adapter_p3(chemin_image: str, rectangles: list[dict]) -> list[dict]:
    return mocks.lire_rectangles(chemin_image, rectangles)
