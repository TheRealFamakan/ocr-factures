import asyncio
from io import BytesIO

import pytest
from fastapi import HTTPException
from PIL import Image
from starlette.datastructures import Headers
from starlette.datastructures import UploadFile

from application.backend.routes import extract


def _png_bytes():
    image = Image.new("RGB", (4, 4), color="white")
    contenu = BytesIO()
    image.save(contenu, format="PNG")
    return contenu.getvalue()


def test_extract_renvoie_le_resultat_du_pipeline(monkeypatch):
    fichier = UploadFile(
        filename="recu.png",
        file=BytesIO(_png_bytes()),
        headers=Headers({"content-type": "image/png"}),
    )
    resultat_attendu = {
        "doc_id": "recu",
        "fournisseur": "SOCIETE ATLAS",
        "total_ttc": 540.0,
        "needs_review": False,
        "warnings": [],
    }
    monkeypatch.setattr(
        "application.backend.routes.traiter_image",
        lambda _chemin: dict(resultat_attendu),
    )

    resultat = asyncio.run(extract(fichier))

    assert resultat == resultat_attendu


def test_extract_refuse_un_fichier_qui_n_est_pas_une_image():
    fichier = UploadFile(
        filename="recu.txt",
        file=BytesIO(b"pas une image"),
        headers=Headers({"content-type": "text/plain"}),
    )

    with pytest.raises(HTTPException) as erreur:
        asyncio.run(extract(fichier))

    assert erreur.value.status_code == 415
