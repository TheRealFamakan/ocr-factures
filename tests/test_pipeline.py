from pathlib import Path

from PIL import Image

from pipeline.orchestrateur import traiter_image


def test_pipeline_mock_sur_image_temporaire(tmp_path: Path):
    image_path = tmp_path / "recu.png"
    Image.new("RGB", (4, 4), color="white").save(image_path)

    resultat = traiter_image(str(image_path))

    assert resultat["doc_id"] == "recu"
    assert resultat["total_ttc"] is None
    assert resultat["needs_review"] is True
    assert "P1, P2 et P3 sont simulés" in resultat["warnings"][0]
