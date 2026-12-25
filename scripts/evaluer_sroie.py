"""Évalue le module P4 sur SROIE.

    python scripts/evaluer_sroie.py --data data/sroie/SROIE2019 --split train
    python scripts/evaluer_sroie.py --data data/sroie/SROIE2019 --split test      (UNE SEULE FOIS, à la fin)
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from m4_extraction.entrees import charger_sroie
from m4_extraction.evaluation import evaluer_sroie

parser = argparse.ArgumentParser()
parser.add_argument("--data", required=True, help="dossier SROIE2019 (contient train/ et test/)")
parser.add_argument("--split", default="train", choices=["train", "test"])
parser.add_argument("--erreurs", type=int, default=8, help="nombre d'erreurs à afficher par champ (0 = aucune)")
args = parser.parse_args()

donnees = charger_sroie(args.data, args.split)
print(args.split, ":", len(donnees), "reçus")
evaluer_sroie(donnees, f"SROIE {args.split}", afficher_erreurs=args.erreurs > 0, max_erreurs=args.erreurs)