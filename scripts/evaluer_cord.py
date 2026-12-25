"""Évalue le module P4 sur CORD v2, à partir du fichier de P3 (ocr_predictions_for_member4.json).

    pip install datasets
    python scripts/evaluer_cord.py --p3 data/p3/ocr_predictions_for_member4.json --split validation
    python scripts/evaluer_cord.py --p3 data/p3/ocr_predictions_for_member4.json --split test      (UNE SEULE FOIS)

Les bonnes réponses viennent du dataset CORD (téléchargé automatiquement depuis Hugging Face).
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from m4_extraction.entrees import texte_depuis_regions
from m4_extraction.evaluation import evaluer_cord, verites_cord

parser = argparse.ArgumentParser()
parser.add_argument("--p3", required=True, help="fichier ocr_predictions_for_member4.json")
parser.add_argument("--split", default="validation", choices=["validation", "test"])
parser.add_argument("--erreurs", type=int, default=8)
args = parser.parse_args()

from datasets import load_dataset

ds = load_dataset("naver-clova-ix/cord-v2")
gts = ds[args.split].select_columns(["ground_truth"])["ground_truth"]       # sans décoder les images
verites = [verites_cord(g) for g in gts]

with open(args.p3, encoding="utf-8") as f:
    donnees = json.load(f)

groupes = {}
for e in donnees:
    if e["split"] != args.split:
        continue
    numero = int(re.search(r"(\d+)", e["image"]).group(1))                  # test_0004.jpg -> 4
    groupes.setdefault(e["source"], []).append({
        "id": e["image"], "texte": texte_depuis_regions(e["regions"]),
        "regions": e["regions"], "verite": verites[numero],
    })

for source, recus in sorted(groupes.items()):            # dbnet = chaîne réelle ; ground_truth = rectangles parfaits
    evaluer_cord(recus, f"CORD {args.split} | rectangles {source}", afficher_erreurs=args.erreurs > 0, max_erreurs=args.erreurs)