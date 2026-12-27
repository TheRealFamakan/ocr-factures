"""Détection des zones de texte avec DBNet (docTR)."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np


def _charger_image_rgb(image: str | os.PathLike | np.ndarray) -> np.ndarray:
    if isinstance(image, (str, os.PathLike)):
        chemin = Path(image)
        if not chemin.is_file():
            raise FileNotFoundError(f"Image introuvable : {chemin}")
        image = cv2.imdecode(
            np.fromfile(str(chemin), dtype=np.uint8),
            cv2.IMREAD_COLOR,
        )
        if image is None:
            raise ValueError(f"Image illisible : {chemin}")

    if not isinstance(image, np.ndarray):
        raise TypeError("image_nettoyee doit être un chemin ou un tableau NumPy.")
    if image.ndim == 2:
        return cv2.cvtColor(image, cv2.COLOR_GRAY2RGB)
    if image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("L'image doit avoir 1 ou 3 canaux.")
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)


@lru_cache(maxsize=1)
def _modele():
    import torch
    from doctr.models import detection_predictor

    modele = detection_predictor(
        "db_resnet50",
        pretrained=True,
        assume_straight_pages=True,
        preserve_aspect_ratio=True,
        symmetric_pad=True,
    )
    return modele.cuda() if torch.cuda.is_available() else modele


def detecter_texte(image_nettoyee: str | os.PathLike | np.ndarray) -> list[dict]:
    """Renvoie les quadrilatères détectés en coordonnées pixels et leur score."""
    image = _charger_image_rgb(image_nettoyee)
    hauteur, largeur = image.shape[:2]
    boites = _modele()([image])[0]["words"]

    regions = []
    for xmin, ymin, xmax, ymax, score in boites:
        x1, x2 = (
            int(np.clip(round(float(x) * largeur), 0, largeur - 1))
            for x in (xmin, xmax)
        )
        y1, y2 = (
            int(np.clip(round(float(y) * hauteur), 0, hauteur - 1))
            for y in (ymin, ymax)
        )
        if x2 > x1 and y2 > y1:
            regions.append({
                "quad": [[x1, y1], [x2, y1], [x2, y2], [x1, y2]],
                "score": round(float(score), 4),
            })

    return sorted(regions, key=lambda r: (r["quad"][0][1], r["quad"][0][0]))
