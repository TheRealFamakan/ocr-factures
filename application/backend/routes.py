"""Routes HTTP du backend."""

from fastapi import APIRouter, File, HTTPException, UploadFile

router = APIRouter()


@router.post("/extract")
async def extract(file: UploadFile = File(...)) -> None:
    """Point d'entrée réservé à l'extraction, en attente du pipeline M1-M4."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Nom de fichier manquant.")
    raise HTTPException(
        status_code=501,
        detail="Le pipeline d'extraction n'est pas encore implémenté.",
    )
