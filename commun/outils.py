"""Utilitaires simples pour charger des documents et écrire du JSON."""

import json
from pathlib import Path
from typing import Any

from PIL import Image


def lire_image(chemin: str | Path) -> Image.Image:
    """Ouvre une image et la convertit en niveaux de gris."""
    with Image.open(chemin) as image:
        return image.convert("L")


def lire_pdf(chemin: str | Path) -> list[Image.Image]:
    """Convertit les pages d'un PDF en images."""
    import fitz

    pages: list[Image.Image] = []
    with fitz.open(chemin) as document:
        for page in document:
            pixmap = page.get_pixmap()
            pages.append(Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples))
    return pages


def sauvegarder_json(donnees: Any, chemin: str | Path) -> None:
    """Enregistre des données JSON en UTF-8 en créant le dossier parent."""
    destination = Path(chemin)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(donnees, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
