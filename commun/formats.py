"""Format canonique des résultats échangés entre les étapes."""

from typing import TypedDict


class ChampFacture(TypedDict, total=False):
    valeur: str | float | None
    confiance: float | None
    valide: bool | None
    avertissements: list[str]


class FactureExtraite(TypedDict, total=False):
    numero_facture: ChampFacture
    date: ChampFacture
    fournisseur: ChampFacture
    ice: ChampFacture
    montant_ht: ChampFacture
    montant_tva: ChampFacture
    montant_ttc: ChampFacture
    devise: ChampFacture
    avertissements: list[str]
