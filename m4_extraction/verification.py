"""Vérification de cohérence : HT + TVA = TTC, HT x taux = TVA, total absent ou estimé..."""
from .mots_cles import METHODES_FIABLES

def verifier(f, service=None, remise=None):
    """f = dictionnaire des champs. Renvoie (graves, infos)."""
    graves, infos = [], []
    ht, tva, ttc, taux = f["total_ht"], f["tva_montant"], f["total_ttc"], f["tva_taux"]

    if ttc is None:
        graves.append("total absent")
    elif f["methode_total"] not in METHODES_FIABLES:
        graves.append("total estimé, à revérifier")

    if ht is not None and tva is not None and ttc is not None:
        tolerance = max(1.0, 0.01 * ttc)
        sans = ht + tva
        avec = ht - abs(remise or 0) + (service or 0) + tva
        if min(abs(ttc - sans), abs(ttc - avec)) > tolerance:
            graves.append(f"HT + TVA différent de TTC (écart {round(ttc - sans, 2)})")
    if ht is not None and taux is not None and tva is not None:
        if abs(ht * taux / 100 - tva) > max(1.0, 0.03 * tva):
            graves.append("TVA différente de HT x taux")
    if ht is not None and ttc is not None and ttc < ht * 0.95:
        graves.append("TTC plus petit que HT")

    d = f["date"]
    if d is not None and not (2000 <= int(d[:4]) <= 2035):
        graves.append("date invalide")

    for champ in ("fournisseur", "date", "numero_facture", "total_ht", "tva_montant", "devise"):
        if f[champ] is None:
            infos.append(f"champ absent : {champ}")
    return graves, infos