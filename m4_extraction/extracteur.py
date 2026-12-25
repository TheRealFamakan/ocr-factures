"""Point d'entrée du module P4 : texte (+ positions) -> dictionnaire au format FactureExtraite.

    from m4_extraction import extraire
    resultat = extraire("recu_001", texte, regions)

Entrée  : texte = lignes du reçu (str) ; regions = liste de morceaux {"text", "quad", "row_id", "reading_order"} (facultatif)
Sortie  : dict avec fournisseur, adresse, numero_facture, date, devise, total_ht, tva_taux, tva_montant,
          total_ttc, methode_total, needs_review, warnings
"""
from decimal import Decimal, ROUND_HALF_UP

from .nettoyage_texte import nettoyer_date_plus, nombres_dans
from .position import trouver_total_position
from .regles import (lire_champ, trouver_adresse, trouver_devise, trouver_fournisseur,
                     trouver_numero_facture, trouver_total)
from .mots_cles import MOTS_HT, MOTS_REMISE, MOTS_SERVICE, MOTS_TVA
from .verification import verifier

# Une valeur minuscule (quantité) n'est pas un total : on la refuse si le reçu contient de gros montants.
# (valeur trop petite si < seuil_petit, gros montant si >= seuil_grand)
PROFILS = {
    "defaut": (1, 10),        # factures et reçus en général (SROIE, factures marocaines/françaises)
    "cord": (1000, 10000),    # CORD v2 : montants en rupiah, très grands
}


def extraire(doc_id, texte, regions=None, profil="defaut"):
    lignes = [l for l in texte.splitlines() if l.strip()]
    seuil_petit, seuil_grand = PROFILS[profil]

    # total : d'abord la position du mot TOTAL, sinon la cascade de 5 méthodes
    total, methode = None, "rien_trouve"
    if regions:
        v = trouver_total_position(regions)
        tous = [n for l in lignes for n in nombres_dans(l)]
        plus_grand = max(tous) if tous else 0
        if v is not None and not (v < seuil_petit and plus_grand >= seuil_grand):
            total, methode = v, "position_total"
    if total is None:
        total, methode = trouver_total(lignes)

    devise = trouver_devise(texte)
    if total is not None and devise == "MYR":
        total = float(
            (Decimal(str(total)) * 20).quantize(Decimal("1"), rounding=ROUND_HALF_UP) / 20
        )

    ht, _ = lire_champ(lignes, regions, MOTS_HT)
    tva, taux = lire_champ(lignes, regions, MOTS_TVA, eviter=("total", "included", "incl"))
    service, _ = lire_champ(lignes, regions, MOTS_SERVICE)
    remise, _ = lire_champ(lignes, regions, MOTS_REMISE)

    fournisseur = trouver_fournisseur(lignes)
    f = {
        "doc_id": doc_id,
        "fournisseur": fournisseur,
        "adresse": trouver_adresse(lignes, fournisseur),
        "numero_facture": trouver_numero_facture(texte),
        "date": nettoyer_date_plus(texte),
        "devise": devise,
        "total_ht": ht, "tva_taux": taux, "tva_montant": tva,
        "total_ttc": total, "methode_total": methode,
    }
    graves, infos = verifier(f, service, remise)
    f["lignes"] = []
    f["needs_review"] = bool(graves)
    f["warnings"] = graves + infos
    return f