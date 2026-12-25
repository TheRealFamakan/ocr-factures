"""Règles métier : total (5 méthodes), fournisseur, adresse, devise, numéro de facture, HT, TVA."""
import re

from .mots_cles import (DEVISES, MOTS_A_EVITER, MOTS_CARTE, MOTS_CASH, MOTS_FIN_ADRESSE, MOTS_IGNORES,
                        MOTS_SOCIETE, REGEX_CHANGE, REGEX_NUMERO, REGEX_TOTAL)
from .nettoyage_texte import dernier_nombre, nettoyer_nombre, nombres_dans, recoller
from .position import bande_droite

def valeur_apres(lignes, i):
    """Plus grand nombre de la ligne i, sinon des 2 lignes suivantes."""
    for j in (i, i + 1, i + 2):
        if j < len(lignes):
            nombres = nombres_dans(lignes[j])
            if nombres:
                return max(nombres)
    return None

def trouver_total(lignes):
    """Renvoie (valeur, méthode utilisée)."""
    tous = [n for l in lignes for n in nombres_dans(l)]
    plus_grand = max(tous) if tous else 0

    # 1. ligne 'TOTAL' (sans sous-total, remise, taxe...)
    for i, ligne in enumerate(lignes):
        bas = ligne.lower()
        if REGEX_TOTAL.search(bas) and not any(m in bas for m in MOTS_A_EVITER):
            v = valeur_apres(lignes, i)
            if v and not (v < 1000 and plus_grand >= 10000):    # valeur minuscule = quantité
                return v, "ligne_total"

    # 2. argent donné - monnaie rendue
    cash, rendu = None, None
    for l in lignes:
        bas = l.lower()
        if REGEX_CHANGE.search(bas):
            rendu = dernier_nombre(l) if rendu is None else rendu
        elif any(m in bas for m in MOTS_CASH):
            cash = dernier_nombre(l) if cash is None else cash
    if cash and rendu is not None and cash - rendu > 0:
        return cash - rendu, "cash_moins_monnaie"

    # 3. ligne 'sous-total'
    for i, ligne in enumerate(lignes):
        bas = ligne.lower()
        if "subtotal" in bas or "sub total" in bas or "sous-total" in bas:
            v = valeur_apres(lignes, i)
            if v:
                return v, "sous_total"

    # 4. paiement par carte, ou cash sans monnaie rendue
    for l in lignes:
        bas = l.lower()
        if any(m in bas for m in MOTS_CARTE) and not REGEX_CHANGE.search(bas):
            v = dernier_nombre(l)
            if v:
                return v, "paiement"
    if cash:
        return cash, "paiement"

    # 5. dernier recours : le plus grand montant
    if plus_grand:
        return plus_grand, "plus_grand_montant"
    return None, "rien_trouve"

def trouver_fournisseur(lignes):
    candidates = [l.strip() for l in lignes[:8] if len(re.sub(r"[^A-Za-z]", "", l)) >= 3]
    for l in candidates:
        if re.search(MOTS_SOCIETE, l.lower()):
            fournisseur = l
            break
    else:
        fournisseur = None
    if fournisseur is None:
        for l in candidates:
            if not any(m in l.lower() for m in MOTS_IGNORES):
                fournisseur = l
                break
    if fournisseur is None:
        return None

    fournisseur = re.sub(r"\(?\s*\d{4,}\s*-\s*[A-Za-z0-9]+\s*\)?", "", fournisseur).strip()
    i = next((index for index, ligne in enumerate(lignes)
              if fournisseur.split(" & ")[0].strip() in ligne.strip()), -1)
    if i >= 0 and fournisseur.rstrip().endswith("&") and i + 1 < len(lignes):
        suite = lignes[i + 1].strip()
        if suite and not re.search(r"\d|company\s+no|br\s+no|telephone|tel\b", suite, re.I):
            fournisseur = f"{fournisseur} {suite}"
    return re.sub(r"\s+", " ", fournisseur).strip()


def trouver_adresse(lignes, fournisseur):
    if not fournisseur:
        return None
    nettoye = re.sub(r"\s+", " ", fournisseur.strip()).lower()
    i = None
    lignes_fournisseur = 1
    for index, ligne in enumerate(lignes):
        candidat = re.sub(r"\s+", " ", ligne.strip()).lower()
        candidat = re.sub(r"\(?\s*\d{4,}\s*-\s*[a-z0-9]+\s*\)?", "", candidat).strip()
        if candidat and (nettoye == candidat or nettoye.startswith(candidat + " ")):
            i = index
            if nettoye.startswith(candidat + " "):
                lignes_fournisseur = 2
            break
    if i is None:
        return None
    debut = i + lignes_fournisseur
    morceaux = []
    for l in lignes[debut:debut + 7]:
        bas = l.lower()
        if re.fullmatch(r"\(?\s*\d{4,}\s*-?\s*[A-Za-z]?\s*\)?", l.strip()):
            continue
        if re.search(MOTS_FIN_ADRESSE, bas):
            break
        morceaux.append(l.strip())
    return " ".join(morceaux) if morceaux else None

def trouver_numero_facture(texte):
    for m in REGEX_NUMERO.finditer(texte):
        candidat = m.group(1)
        if re.search(r"\d", candidat):                 # un numéro contient au moins un chiffre
            return candidat
    return None

def montant_et_taux(texte):
    """'TAX 10.00 % 5.164' -> (5164.0, 10.0)"""
    texte = recoller(re.sub(r"\bpb1\b", " ", texte, flags=re.I))
    taux = None
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*%", texte)
    if m:
        taux = nettoyer_nombre(m.group(1))
        texte = texte.replace(m.group(0), " ")
    nombres = nombres_dans(texte)
    return (nombres[-1] if nombres else None), taux

def lire_champ(lignes, regions, mots, eviter=()):
    """Cherche un mot-clé, renvoie (montant, taux) du premier endroit où un montant est lu."""
    if regions:
        for r in sorted(regions, key=lambda r: r.get("reading_order", 0)):
            t = r["text"].lower()
            if any(m in t for m in mots) and not any(e in t for e in eviter):
                montant, taux = montant_et_taux(r["text"] + " " + bande_droite(regions, r))
                if montant is not None:
                    return montant, taux
    else:
        for ligne in lignes:
            bas = ligne.lower()
            if any(m in bas for m in mots) and not any(e in bas for e in eviter):
                montant, taux = montant_et_taux(ligne)
                if montant is not None:
                    return montant, taux
    return None, None


def trouver_devise(texte):
    bas = texte.lower()
    for code, motif in DEVISES:
        if re.search(motif, bas):
            return code
    return None