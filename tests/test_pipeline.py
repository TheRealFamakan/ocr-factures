from pathlib import Path

from pipeline import orchestrateur


def test_pipeline_relie_les_etapes_et_extrait_les_champs(monkeypatch, tmp_path: Path):
    image_path = tmp_path / "recu.png"
    image_path.write_bytes(b"image")
    regions = [{
        "text": "TOTAL TTC 540,00 MAD",
        "quad": [[10, 10], [200, 10], [200, 30], [10, 30]],
        "row_id": 0,
        "reading_order": 0,
    }]
    appels = []

    monkeypatch.setattr(orchestrateur, "adapter_p1", lambda path: appels.append(("p1", path)) or "nettoyee.png")
    monkeypatch.setattr(orchestrateur, "adapter_p2", lambda image: appels.append(("p2", image)) or [])
    monkeypatch.setattr(orchestrateur, "adapter_p3", lambda image, boxes: appels.append(("p3", image, boxes)) or regions)

    resultat = orchestrateur.traiter_image(str(image_path))

    assert appels == [
        ("p1", str(image_path)),
        ("p2", "nettoyee.png"),
        ("p3", "nettoyee.png", []),
    ]
    assert resultat["doc_id"] == "recu"
    assert resultat["total_ttc"] == 540.0
    assert resultat["devise"] == "MAD"
    assert not any("simulés" in warning for warning in resultat["warnings"])


def test_pipeline_signale_quand_aucun_texte_est_lu(monkeypatch, tmp_path: Path):
    image_path = tmp_path / "vide.png"
    image_path.write_bytes(b"image")
    monkeypatch.setattr(orchestrateur, "adapter_p1", lambda _: "nettoyee.png")
    monkeypatch.setattr(orchestrateur, "adapter_p2", lambda _: [])
    monkeypatch.setattr(orchestrateur, "adapter_p3", lambda _image, _boxes: [])

    resultat = orchestrateur.traiter_image(str(image_path))

    assert resultat["needs_review"] is True
    assert "Aucun texte OCR" in resultat["warnings"][0]
