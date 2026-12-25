# Module P4 : extraction

P4 reçoit le texte OCR de P3, regroupé par lignes, et renvoie un dictionnaire de
champs de facture. Les régions sont facultatives et suivent le format
`{"text", "quad", "row_id", "reading_order"}`.

```python
from m4_extraction import extraire

facture = extraire(
    "facture-001",
    "SOCIETE ATLAS SARL\nTotal HT 450,00\nTVA 20% 90,00\nTotal TTC 540,00 MAD",
)
print(facture["total_ttc"])  # 540.0
```

Le résultat contient `doc_id`, `fournisseur`, `adresse`, `numero_facture`,
`date` (AAAA-MM-JJ), `devise`, `total_ht`, `tva_taux`, `tva_montant`,
`total_ttc`, `methode_total`, `lignes`, `needs_review` et `warnings`.
Les valeurs non trouvées sont `None`. `profil="cord"` adapte les seuils de
montants aux reçus CORD.

P4 utilise des règles métier et la position des mots; il ne remplace pas un OCR.
SROIE couvre surtout des reçus malaisiens en anglais (quatre champs) et CORD
des tickets indonésiens (totaux et taxes). Aucun des deux jeux ne valide
l'extraction du numéro de facture, de l'ICE/IF/RC ou des factures françaises.

Mesure SROIE train (626 reçus, données locales non versionnées) : fournisseur
82 %, adresse 7 %, date 99 % et total 86 % exacts. Pour reproduire ces scores :
`python scripts/evaluer_sroie.py --data data/sroie/SROIE2019 --split train`.

Tests : `python -m pytest tests/m4 -q`.
