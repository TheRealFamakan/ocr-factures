"""Lecture des entrées : fichiers SROIE (box + entities) et regroupement des morceaux en lignes."""
import glob
import json
import os
import re

def lire_box(chemin):
    """Une ligne = x1,y1,x2,y2,x3,y3,x4,y4,texte (le texte peut contenir des virgules)."""
    regions = []
    with open(chemin, encoding="utf-8", errors="ignore") as f:
        for ligne in f:
            ligne = ligne.strip()
            if not ligne:
                continue
            p = ligne.split(",", 8)
            if len(p) < 9 or not p[8].strip():
                continue
            try:
                c = [float(v) for v in p[:8]]
            except ValueError:
                continue
            regions.append({"text": p[8].strip(),
                            "quad": [[c[0], c[1]], [c[2], c[3]], [c[4], c[5]], [c[6], c[7]]]})
    return regions

def organiser(regions, tolerance=0.5):
    """Regroupe les morceaux en lignes (selon la hauteur) et donne l'ordre de lecture."""
    items = []
    for r in regions:
        xs = [p[0] for p in r["quad"]]; ys = [p[1] for p in r["quad"]]
        items.append({"r": r, "cy": (min(ys) + max(ys)) / 2, "h": max(max(ys) - min(ys), 1), "x": min(xs)})
    items.sort(key=lambda m: m["cy"])
    lignes = []
    for m in items:
        for L in lignes:
            if abs(m["cy"] - L[0]) <= tolerance * min(m["h"], L[1]):
                L[2].append(m)
                L[0] = sum(p["cy"] for p in L[2]) / len(L[2])
                break
        else:
            lignes.append([m["cy"], m["h"], [m]])
    lignes.sort(key=lambda L: L[0])
    sortie, ordre = [], 0
    for row_id, L in enumerate(lignes):
        for m in sorted(L[2], key=lambda p: p["x"]):
            r = dict(m["r"]); r["row_id"] = row_id; r["reading_order"] = ordre
            ordre += 1
            sortie.append(r)
    return sortie

def texte_depuis_regions(regions):
    morceaux = sorted(regions, key=lambda r: r.get("reading_order", 0))
    lignes, ordre = {}, []
    for r in morceaux:
        k = r.get("row_id")
        if k not in lignes:
            lignes[k] = []
            ordre.append(k)
        lignes[k].append(str(r.get("text", "")))
    return "\n".join(" ".join(lignes[k]) for k in ordre)

def lire_entities(chemin):
    """Les bonnes réponses : company, date, address, total."""
    brut = open(chemin, encoding="utf-8", errors="ignore").read()
    try:
        d = json.loads(brut)
    except Exception:
        d = {}
        for cle in ("company", "date", "address", "total"):
            m = re.search(r'"%s"\s*:\s*"(.*?)"\s*(?:,|\n|\})' % cle, brut, re.S)
            if m:
                d[cle] = m.group(1)
    return {k: str(v).strip() for k, v in d.items()}


def charger_sroie(base, split):
    """base = dossier SROIE2019, split = 'train' ou 'test'. Renvoie une liste de reçus avec leurs bonnes réponses."""
    donnees = []
    for chemin in sorted(glob.glob(f"{base}/{split}/box/*.txt")):
        nom = os.path.basename(chemin)[:-4]
        ent = f"{base}/{split}/entities/{nom}.txt"
        if not os.path.exists(ent):
            continue
        regions = organiser(lire_box(chemin))
        if regions:
            donnees.append({"id": nom, "regions": regions, "verite": lire_entities(ent)})
    return donnees