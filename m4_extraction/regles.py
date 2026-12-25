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
    candidates = [
        (i, l.strip()) for i, l in enumerate(lignes[:8])
        if len(re.sub(r"[^A-Za-z]", "", l)) >= 3
    ]
    for _, l in candidates:
        if re.search(MOTS_SOCIETE, l.lower()):
            fournisseur = l
            break
    else:
        fournisseur = None
    if fournisseur is None:
        for i, l in candidates:
            suivante = lignes[i + 1] if i + 1 < len(lignes) else ""
            if not any(m in l.lower() for m in MOTS_IGNORES) and not _est_nom_personne(l, suivante):
                fournisseur = l
                break
    if fournisseur is None:
        return None

    fournisseur = re.sub(r"\(?\s*\d{4,}\s*-\s*[A-Za-z0-9]+\s*\)?", "", fournisseur).strip()
    i = next((index for index, ligne in enumerate(lignes)
              if _normaliser_nom(ligne) == _normaliser_nom(fournisseur)), -1)
    if i >= 0:
        consommees = 1
        while i + consommees < len(lignes):
            precedente = fournisseur.lower()
            suite = lignes[i + consommees].strip()
            bas = suite.lower()
            si_ouvert = precedente.count("(") > precedente.count(")")
            continuation = (
                fournisseur.rstrip().endswith(("&", "("))
                or si_ouvert
                or re.match(
                    r"^(?:enterprise|enterprises|sdn\b|bhd\b|bnd\b|s\s*/\s*b\b|"
                    r"ltd\b|limited\b|plc\b|inc\b|corp\b|company\b|holdings\b|"
                    r"group\b|resources\b|trading\b|industries\b)",
                    bas,
                )
            )
            if (not continuation or not suite
                    or re.fullmatch(r"\(?\s*\d{4,}\s*-?\s*[A-Za-z]?\s*\)?", suite)
                    or re.match(r"^(?:no\b|lot\b|tel\b|telephone\b|phone\b|fax\b|gst\b|"
                                r"company\s+no\b|br\s+no\b|date\b|doc(?:ument)?\s+no\b)", bas)
                    or re.search(r"\d", suite)):
                break
            fournisseur = f"{fournisseur} {suite}"
            consommees += 1
            if fournisseur.count("(") <= fournisseur.count(")"):
                break
    fournisseur = re.sub(r"^dwne?r(?=\s+by\s+.*\bs\s*/\s*b\b)", "OWNER", fournisseur, flags=re.I)
    return re.sub(r"\s+", " ", fournisseur).strip()


def _est_nom_personne(ligne, suivante):
    mots = re.findall(r"[A-Za-z]+", ligne)
    return (
        len(mots) == 3
        and bool(re.fullmatch(r"[A-Z][A-Z .'-]*", ligne.strip()))
        and not re.search(MOTS_SOCIETE, ligne.lower())
        and (len(re.findall(r"[A-Za-z]+", suivante)) >= 4 or "&" in suivante)
        and not re.search(r"\d{4,}\s*-?\s*[A-Za-z]?\s*$", suivante)
    )


def _normaliser_nom(ligne):
    ligne = re.sub(r"\(?\s*\d{4,}\s*-\s*[a-z0-9]+\s*\)?", "", ligne, flags=re.I)
    return re.sub(r"\s+", " ", ligne.strip()).lower()


def trouver_adresse(lignes, fournisseur):
    if not fournisseur:
        return None
    nettoye = _normaliser_nom(fournisseur)
    i = None
    lignes_fournisseur = 1
    for index, ligne in enumerate(lignes):
        candidat = _normaliser_nom(ligne)
        if candidat and (nettoye == candidat or nettoye.startswith(candidat + " ")):
            i = index
            cumul = candidat
            while index + lignes_fournisseur < len(lignes):
                suite = _normaliser_nom(lignes[index + lignes_fournisseur])
                if not suite or not nettoye.startswith(cumul + " " + suite):
                    break
                cumul = f"{cumul} {suite}"
                lignes_fournisseur += 1
            break
    if i is None:
        return None
    debut = i + lignes_fournisseur
    morceaux = []
    for l in lignes[debut:debut + 7]:
        bas = l.lower()
        if re.fullmatch(r"\(?\s*\d{4,}\s*-?\s*[A-Za-z]?\s*\)?", l.strip()):
            continue
        if re.match(r"^\s*\(?\s*(?:co[\s.]*)?(?:reg|registration)\b", bas):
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