"""Règles métier : total (5 méthodes), fournisseur, adresse, devise, numéro de facture, HT, TVA."""
import re

from .mots_cles import (DEVISES, MOTS_CARTE, MOTS_CASH, MOTS_FIN_ADRESSE, MOTS_IGNORES,
                        MOTS_SOCIETE, MOTS_SOCIETE_FORMELLE, REGEX_CHANGE, REGEX_NUMERO, REGEX_TOTAL,
                        total_a_eviter)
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
        if REGEX_TOTAL.search(bas) and not total_a_eviter(bas):
            v = valeur_apres(lignes, i)
            if v and not (v < 1000 and plus_grand >= 10000):    # valeur minuscule = quantité
                return v, "ligne_total"

    # 2. argent donné - monnaie rendue
    cash, rendu = None, None
    for l in lignes:
        bas = l.lower()
        if REGEX_CHANGE.search(bas):
            rendu = dernier_nombre(l) if rendu is None else rendu
        elif any(re.search(rf"\b{re.escape(m)}\b", bas) for m in MOTS_CASH):
            cash = dernier_nombre(l) if cash is None else cash
    if cash and rendu is not None and cash - rendu > 0:
        return cash - rendu, "cash_moins_monnaie"

    for ligne in lignes:
        if re.match(r"^\s*to\s*:\s*(?:rm\b)?", ligne, re.I):
            v = dernier_nombre(ligne)
            if v:
                return v, "montant_du"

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
        if not _est_meta_adresse(l) and re.search(MOTS_SOCIETE_FORMELLE, l.lower()):
            fournisseur = l
            break
    else:
        fournisseur = None
    if fournisseur is None:
        for _, l in candidates:
            if (not _est_meta_adresse(l) and not re.search(r"\d", l)
                    and re.search(MOTS_SOCIETE, l.lower())):
                fournisseur = l
                break
    if fournisseur is None:
        for i, l in candidates:
            suivante = lignes[i + 1] if i + 1 < len(lignes) else ""
            if (not _est_meta_adresse(l) and not any(m in l.lower() for m in MOTS_IGNORES)
                    and not _est_nom_personne(l, suivante)):
                fournisseur = l
                break
    if fournisseur is None:
        return None

    fournisseur = re.sub(r"\(?\s*\d{4,}\s*-\s*[A-Za-z0-9]+\s*\)?", "", fournisseur).strip()
    i = next((index for index, ligne in enumerate(lignes)
              if _normaliser_nom(ligne) == _normaliser_nom(fournisseur)), -1)
    lignes_prefixees = 0
    if i > 0 and re.match(
        r"^(?:sdn\b|bhd\b|bnd\b|s\s*/\s*b\b|ltd\b|limited\b|plc\b|inc\b|corp\b|enterprise\b)",
        fournisseur,
        re.I,
    ):
        precedente = lignes[i - 1].strip()
        if precedente and not _est_meta_adresse(precedente) and not _est_code_enregistrement(precedente):
            fournisseur = f"{precedente} {fournisseur}"
            i -= 1
            lignes_prefixees = 1
    if i >= 0:
        consommees = 1 + lignes_prefixees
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
        and not _est_meta_adresse(suivante)
        and not _est_debut_adresse(suivante)
        and not re.search(r"\d{4,}\s*-?\s*[A-Za-z]?\s*$", suivante)
    )


def _normaliser_nom(ligne):
    ligne = re.sub(r"\(?\s*\d{4,}\s*-\s*[a-z0-9]+\s*\)?", "", ligne, flags=re.I)
    return re.sub(r"\s+", " ", ligne.strip()).lower()


def _est_code_enregistrement(ligne):
    return bool(re.fullmatch(
        r"\(?\s*(?:[a-z]{1,4}\d{4,}[a-z0-9]*(?:\s*-\s*[a-z0-9]+)?|"
        r"\d{4,}(?:\s*-\s*[a-z0-9]+|[a-z]))\s*\)?",
        ligne.strip(),
        re.I,
    ))


def _est_meta_adresse(ligne):
    return bool(re.match(
        r"^\s*\(?\s*(?:(?:co[\s.]*)?(?:reg|registration)\b|co\s+(?:no|number)\b|"
        r"company\s+(?:no|number)\b|br\s+(?:no|number)\b|brn(?:\s+(?:no|number))?\b|"
        r"site\s*(?:no|number)?\s*:|gst(?:\s+(?:no|id|reg))?\b)",
        ligne,
        re.I,
    ))


def _est_debut_adresse(ligne):
    if re.fullmatch(r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}", ligne.strip()):
        return False
    if (len(re.sub(r"\D", "", ligne)) >= 8
            and re.fullmatch(r"\+?[\d\s()./-]+", ligne.strip())):
        return False
    return bool(re.match(
        r"^\s*(?:no(?:\b|[.\s]*\d)|lot\b|jalan\b|jln\b|road\b|street\b|st\b|suite\b|unit\b|"
        r"block\b|floor\b|level\b|po\s+box\b|taman\b|kawasan\b|autoroute\b|"
        r"[a-z](?:-[a-z0-9]+)+\b|[a-z]?\d+[a-z0-9/-]*\b)",
        ligne,
        re.I,
    ))


def _est_contexte_lieu(ligne, fournisseur):
    return bool(re.search(
        r"\b(?:plaza|mall|tower|building|industrial|business\s+park|complex|centre|center)\b",
        ligne,
        re.I,
    ))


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
    contexte_lieu = []
    adresse_commencee = False
    for l in lignes[debut:debut + 12]:
        bas = l.lower()
        if _est_code_enregistrement(l):
            continue
        if _est_meta_adresse(bas):
            if adresse_commencee:
                break
            continue
        if not adresse_commencee:
            if _est_debut_adresse(l):
                morceaux.extend(contexte_lieu)
                adresse_commencee = True
                morceaux.append(l.strip())
            elif _est_contexte_lieu(l, fournisseur):
                contexte_lieu.append(l.strip())
            continue
        if re.search(MOTS_FIN_ADRESSE, bas) or re.fullmatch(r"[+().:/\-\d\s]{8,}", l.strip()):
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