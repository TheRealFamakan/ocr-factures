"""Routes HTTP du backend."""
from io import BytesIO
from pathlib import Path
import tempfile

from fastapi import APIRouter, File, HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

from pipeline.orchestrateur import traiter_image

router = APIRouter()


@router.post("/extract")
async def extract(file: UploadFile = File(...)) -> dict:
    """Reçoit une image et renvoie le résultat P4 au format JSON."""
    if not file.filename or not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=415, detail="Un fichier image est requis.")
    contenu = await file.read()
    if not contenu:
        raise HTTPException(status_code=400, detail="Le fichier image est vide.")
    try:
        Image.open(BytesIO(contenu)).verify()
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(status_code=400, detail="Le fichier n'est pas une image valide.") from exc

    suffixe = Path(file.filename).suffix
    with tempfile.NamedTemporaryFile(suffix=suffixe, delete=False) as temporaire:
        chemin = Path(temporaire.name)
    try:
        chemin.write_bytes(contenu)
        resultat = traiter_image(str(chemin))
        resultat["doc_id"] = Path(file.filename).stem
        return resultat
    finally:
        chemin.unlink(missing_ok=True)
