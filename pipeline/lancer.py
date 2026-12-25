"""Interface en ligne de commande du pipeline."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.orchestrateur import traiter_image


def main() -> None:
    parser = argparse.ArgumentParser(description="Traiter une facture avec le pipeline OCR.")
    parser.add_argument("facture", help="Chemin du fichier image à traiter")
    args = parser.parse_args()
    print(json.dumps(traiter_image(args.facture), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
