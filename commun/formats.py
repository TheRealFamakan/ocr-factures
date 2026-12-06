"""
formats.py : le "format d'échange" du projet OCR.

Ce fichier décrit la FORME des données que les étapes se passent entre elles.

    Image -> P1 (nettoie) -> P2 (trouve le texte) -> P3 (lit) -> P4 (extrait) -> JSON

    P2 donne  : une liste de Rectangle
    P3 donne  : une liste de LigneTexte
    P4 donne  : une FactureExtraite

RÈGLE : on ne modifie ce fichier qu'après accord des 4 membres.
Si on change ici, on change aussi application/frontend/src/types/facture.ts.

Installation : pip install pydantic
"""

from typing import List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# FICHE 1 : Rectangle  (donné par P2)
# Un rectangle autour d'une zone de texte.
# Les positions sont en pixels, (0, 0) = coin en haut à gauche de l'image.
# ---------------------------------------------------------------------------
class Rectangle(BaseModel):
    x1: float  # bord gauche
    y1: float  # bord haut
    x2: float  # bord droit
    y2: float  # bord bas
    score: float = Field(default=1.0, ge=0.0, le=1.0)  # confiance de P2 (0 à 1)


# ---------------------------------------------------------------------------
# FICHE 2 : LigneTexte  (donnée par P3)
# Le texte lu dans un rectangle.
# ---------------------------------------------------------------------------
class LigneTexte(BaseModel):
    text: str  # le texte lu, ex : "TOTAL TTC : 120,00"
    box: Rectangle  # où se trouve ce texte
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)  # confiance de P3 (0 à 1)
    lang: Optional[str] = None  # "fr", "ar" ou "mixte"
    handwritten: bool = False  # True si écrit à la main


# ---------------------------------------------------------------------------
# FICHE 3 : FactureLue  (le paquet qui circule entre P3 et P4)
# Toutes les lignes de texte d'une facture.
# ---------------------------------------------------------------------------
class FactureLue(BaseModel):
    doc_id: str  # nom du fichier, ex : "facture_001"
    image_path: str = ""  # chemin de l'image (facultatif)
    lines: List[LigneTexte] = []  # les lignes lues par P3


# ---------------------------------------------------------------------------
# FICHE 4 : LigneAchat  (une ligne d'achat dans la facture)
# ---------------------------------------------------------------------------
class LigneAchat(BaseModel):
    designation: Optional[str] = None  # nom du produit
    qte: Optional[float] = None  # quantité
    prix_unitaire: Optional[float] = None
    montant: Optional[float] = None  # quantité x prix


# ---------------------------------------------------------------------------
# FICHE 5 : FactureExtraite  (RÉSULTAT FINAL, donné par P4)
# None veut dire "non trouvé".
# ---------------------------------------------------------------------------
class FactureExtraite(BaseModel):
    doc_id: str
    fournisseur: Optional[str] = None
    numero_facture: Optional[str] = None
    date: Optional[str] = None  # format unique : "AAAA-MM-JJ", ex : "2026-11-12"
    devise: Optional[str] = None  # "MAD", "EUR", ...
    total_ht: Optional[float] = None  # total hors taxe
    tva_taux: Optional[float] = None  # ex : 20.0 pour 20 %
    tva_montant: Optional[float] = None
    total_ttc: Optional[float] = None  # total toutes taxes comprises
    lignes: List[LigneAchat] = []
    needs_review: bool = False  # True si une vérification a échoué
    warnings: List[str] = []  # explications, ex : "HT + TVA different de TTC"


# ---------------------------------------------------------------------------
# Petit test : python commun/formats.py
# Si ça s'affiche sans erreur, le fichier est correct.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    ligne = LigneTexte(
        text="TOTAL TTC : 120,00 MAD",
        box=Rectangle(x1=40, y1=600, x2=300, y2=640, score=0.97),
        confidence=0.93,
        lang="fr",
    )
    facture = FactureLue(doc_id="facture_001", lines=[ligne])

    resultat = FactureExtraite(
        doc_id="facture_001",
        fournisseur="Marjane",
        date="2026-11-12",
        devise="MAD",
        total_ttc=120.0,
    )

    print(facture.model_dump_json(indent=2))
    print(resultat.model_dump_json(indent=2))