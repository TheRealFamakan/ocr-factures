"""Évaluation du module P4 : SROIE (fournisseur, date, adresse, total) et CORD (total, HT, TVA).

RÈGLE DE MÉTHODE : on règle le code sur train / validation. Le test se lance une seule fois, à la fin.
"""
import json
import re
from difflib import SequenceMatcher

from .extracteur import extraire
from .nettoyage_texte import nettoyer_date_plus, nettoyer_nombre


def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def ressemblance(a, b):
    return SequenceMatcher(None, norm(a), norm(b)).ratio()


# ---------------------------------------------------------------- SROIE
def evaluer_sroie(donnees, nom="SROIE", afficher_erreurs=False, max_erreurs=8):
    """donnees = liste de {"id", "regions", "verite"} (voir entrees.charger_sroie)."""
    from .entrees import texte_depuis_regions
    stats = {c: {"exact": 0, "proche": 0, "n": 0} for c in ("company", "address", "date", "total")}
    erreurs = {c: 0 for c in stats}
    for d in donnees:
        s = extraire(d["id"], texte_depuis_regions(d["regions"]), d["regions"])
        v = d["verite"]
        paires = {
            "company": (s["fournisseur"], v.get("company")),
            "address": (s["adresse"], v.get("address")),
            "date": (s["date"], nettoyer_date_plus(v.get("date", "")) if v.get("date") else None),
            "total": (s["total_ttc"], nettoyer_nombre(v.get("total", "")) if v.get("total") else None),
        }
        for champ, (pred, vrai) in paires.items():
            if vrai in (None, ""):
                continue
            stats[champ]["n"] += 1
            if champ == "total":
                exact = pred is not None and abs(pred - vrai) < 0.01
                proche = exact
            elif champ == "date":
                exact = proche = (pred == vrai)
            else:
                exact = bool(pred) and norm(pred) == norm(vrai)
                proche = bool(pred) and ressemblance(pred, vrai) >= 0.9
            stats[champ]["exact"] += exact
            stats[champ]["proche"] += proche
            if not proche and afficher_erreurs and erreurs[champ] < max_erreurs:
                print(f"[{d['id']}] {champ}: trouvé={pred!r} | attendu={vrai!r}")
                erreurs[champ] += 1
    print(f"\n=== {nom} ({len(donnees)} reçus) ===")
    res = {}
    for champ, st in stats.items():
        n = max(st["n"], 1)
        e, p = round(100 * st["exact"] / n), round(100 * st["proche"] / n)
        print(f"{champ:8s}: exact {st['exact']}/{st['n']} ({e} %)   proche {st['proche']}/{st['n']} ({p} %)")
        res[champ] = {"exact": e, "proche": p, "n": st["n"]}
    return res


# ---------------------------------------------------------------- CORD
CHAMPS_CORD = ["total_ttc", "total_ht", "tva_montant"]


def verites_cord(chaine_gt):
    """Bonnes réponses CORD : total, sous-total (~HT) et taxe."""
    gt = json.loads(chaine_gt)["gt_parse"]

    def prendre(bloc, cle):
        b = gt.get(bloc, {})
        if isinstance(b, list):
            b = b[0] if b else {}
        v = b.get(cle) if isinstance(b, dict) else None
        return nettoyer_nombre(str(v)) if v not in (None, "") else None

    return {"total_ttc": prendre("total", "total_price"),
            "total_ht": prendre("sub_total", "subtotal_price"),
            "tva_montant": prendre("sub_total", "tax_price")}


def evaluer_cord(recus, nom="CORD", afficher_erreurs=False, max_erreurs=8):
    """recus = liste de {"id", "texte", "regions" (facultatif), "verite": {total_ttc, total_ht, tva_montant}}."""
    stats = {c: [0, 0] for c in CHAMPS_CORD}
    n_recus = marques = total_faux = total_faux_signales = erreurs = 0
    for r in recus:
        sortie = extraire(r["id"], r["texte"], r.get("regions"), profil="cord")
        n_recus += 1
        marques += sortie["needs_review"]
        for c in CHAMPS_CORD:
            vrai = r["verite"].get(c)
            if vrai is None:
                continue
            ok = sortie[c] is not None and abs(sortie[c] - vrai) < 0.01
            stats[c][0] += ok
            stats[c][1] += 1
            if c == "total_ttc" and not ok:
                total_faux += 1
                total_faux_signales += sortie["needs_review"]
            if not ok and afficher_erreurs and erreurs < max_erreurs:
                print(f"[{r['id']}] {c}: trouvé={sortie[c]!r} | attendu={vrai!r}")
                erreurs += 1

    def pct(a, b):
        return round(100 * a / b) if b else None

    print(f"\n=== {nom} ({n_recus} reçus) ===")
    for c in CHAMPS_CORD:
        print(f"   {c:12s}: {stats[c][0]}/{stats[c][1]}  ({pct(*stats[c])} %)")
    print(f"   marqués 'à revérifier' : {pct(marques, n_recus)} %   |   totaux faux signalés : {pct(total_faux_signales, total_faux)} %")
    res = {c: pct(*stats[c]) for c in CHAMPS_CORD}
    res["a_reverifier"] = pct(marques, n_recus)
    res["faux_signales"] = pct(total_faux_signales, total_faux)
    return res