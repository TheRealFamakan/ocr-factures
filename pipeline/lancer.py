"""Interface en ligne de commande du pipeline."""

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(description="Traiter une facture avec le pipeline OCR.")
    parser.add_argument("facture", help="Chemin du fichier PDF ou image à traiter")
    parser.parse_args()
    parser.error("Le pipeline sera disponible après l'implémentation des étapes M1 à M4.")


if __name__ == "__main__":
    main()
