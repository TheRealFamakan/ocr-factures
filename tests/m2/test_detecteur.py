import numpy as np

from m2_detection import detecteur


def test_detecter_texte_convertit_les_boites_normalisees_en_pixels(monkeypatch):
    class FauxModele:
        def __call__(self, _images):
            return [{
                "words": [
                    (0.5, 0.25, 0.9, 0.5, 0.87654),
                    (0.1, 0.1, 0.4, 0.2, 0.91234),
                ],
            }]

    monkeypatch.setattr(detecteur, "_modele", lambda: FauxModele())
    image = np.zeros((100, 200, 3), dtype=np.uint8)

    resultat = detecteur.detecter_texte(image)

    assert resultat == [
        {"quad": [[20, 10], [80, 10], [80, 20], [20, 20]], "score": 0.9123},
        {"quad": [[100, 25], [180, 25], [180, 50], [100, 50]], "score": 0.8765},
    ]
