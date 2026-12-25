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


def test_extract_renvoie_le_resultat_mock():
    fichier = UploadFile(
        filename="recu.png",
        file=BytesIO(_png_bytes()),
        headers=Headers({"content-type": "image/png"}),
    )

    resultat = asyncio.run(extract(fichier))

    assert resultat["doc_id"].endswith("recu")
    assert resultat["needs_review"] is True
    assert any("simulés" in warning for warning in resultat["warnings"])


def test_extract_refuse_un_fichier_qui_n_est_pas_une_image():
    fichier = UploadFile(
        filename="recu.txt",
        file=BytesIO(b"pas une image"),
        headers=Headers({"content-type": "text/plain"}),
    )

    with pytest.raises(HTTPException) as erreur:
        asyncio.run(extract(fichier))

    assert erreur.value.status_code == 415
