# Contexte pour l'agent : module P4 du projet OCR

Je suis **P4** dans une équipe de 4. Réponds en **français simple et court**. Je suis étudiant (ENSA Khouribga), je n'ai **pas de GPU** sur mon PC.

## Le projet
Chaîne OCR de factures/reçus en 4 étapes :
`image → P1 nettoyage (OpenCV) → P2 détection du texte (DBNet) → P3 lecture (TrOCR) → P4 extraction → JSON`

**Ma partie (P4)** : à partir du texte lu par P3, trouver fournisseur, adresse, numéro de facture, date, devise, total HT, TVA (taux, montant), total TTC ; vérifier la cohérence (HT + TVA = TTC) ; sortir un JSON. Méthode : règles métier (mots-clés, regex, position des mots). Un LLM en secours est optionnel.

**Mon livrable = le dossier `m4_extraction/`** (module Python) + `tests/m4/` + `scripts/`. Les notebooks (`notebooks/m4/`) ne sont que des essais.

## Contrat d'entrée / sortie
- Entrée : `texte` (lignes du reçu) et `regions` (facultatif) = liste de morceaux `{"text", "quad", "row_id", "reading_order"}` (format de P3).
- Sortie : `extraire(doc_id, texte, regions=None, profil="defaut")` renvoie un dict : `fournisseur, adresse, numero_facture, date (AAAA-MM-JJ), devise, total_ht, tva_taux, tva_montant, total_ttc, methode_total, needs_review, warnings, lignes`.
- Le format commun est dans `commun/formats.py` (**ne pas le modifier sans l'accord des 4**). Il manque encore `adresse` et `methode_total` : à proposer à l'équipe.
- `profil="cord"` pour CORD (montants en rupiah), `"defaut"` pour le reste.

## Structure du module
| Fichier | Rôle |
|---|---|
| `extracteur.py` | `extraire()` : assemble tout |
| `regles.py` | total (5 méthodes), fournisseur, adresse, devise, numéro de facture, HT, TVA |
| `position.py` | total trouvé par la position du mot TOTAL (nombre le plus proche à droite) |
| `verification.py` | cohérence : HT + TVA = TTC, HT x taux = TVA, total absent/estimé |
| `nettoyage_texte.py` | nombres (`1 234,56`), dates |
| `mots_cles.py` | mots-clés et regex (FR/EN) |
| `entrees.py` | lecture SROIE, regroupement en lignes |
| `evaluation.py` | évaluation SROIE et CORD |

## Règles de travail (importantes)
1. **Ne jamais régler le code sur le test.** On règle sur `train` / `validation`. Le test se lance une seule fois à la fin.
2. Chaque changement : ajouter ou adapter un test, puis `python -m pytest tests/m4 -q` doit passer.
3. Pas de dépendance lourde, tout doit tourner sur CPU.
4. Ne pas toucher aux dossiers des autres membres ni à `commun/`.
5. Pas de nouveau notebook comme livrable : tout va dans le module.

## Données (hors Git, dans `data/`)
- SROIE : `data/sroie/SROIE2019/` (`train`, `test` avec `box/`, `entities/`, `img/`). Kaggle : `urbikn/sroie-datasetv2`.
- Sortie de P3 : `data/p3/ocr_predictions_for_member4.json` (Kaggle, dataset `from-p3`).
- CORD v2 : téléchargé tout seul par `scripts/evaluer_cord.py` (Hugging Face).
- Mes factures annotées : `data/annotation_factures.csv` (à remplir, colonne `ensemble` = dev ou test).

## Commandes
```
python -m pytest tests/m4 -q
python scripts/evaluer_sroie.py --data data/sroie/SROIE2019 --split train
python scripts/evaluer_cord.py --p3 data/p3/ocr_predictions_for_member4.json --split validation
```

## Résultats actuels (le test a DÉJÀ été lancé une fois)
- CORD, chaîne réelle (rectangles de P2), test : total 73 %, sous-total 38 %, TVA 68 %, 52 % des totaux faux sont signalés.
- SROIE, test (version notebook) : entreprise 63 % exact / 64 % proche, adresse 52 / 65, date 98, total 71.
- Le module a depuis de petits changements (mots de fin d'adresse en français, devise MYR) non mesurés sur SROIE.
- Toute amélioration se règle sur `train` ; dans le rapport, indiquer que le test a été lancé deux fois.

## Erreurs connues sur SROIE train (à corriger dans cet ordre)
1. **Fournisseur** : retirer les numéros d'enregistrement `(519537-X)` ; recoller un nom écrit sur 2 lignes (`HOME MASTER HARDWARE &` puis `ELECTRICAL`) ; ne pas prendre un nom de personne en 1re ligne (`TAN WOON YANN`).
2. **Adresse** : s'arrêter à `COMPANY NO`, `BR NO`, `TELEPHONE` ; ne pas inclure la suite du nom d'entreprise ; cas où l'adresse sort `None`.
3. **Total** : arrondi à 0,05 (60,31 trouvé, 60,3 attendu) ; codes pris pour des totaux (3908 au lieu de 73). Regarder d'abord le texte de ces reçus.

## Suite prévue
- A. Corriger les règles ci-dessus (sur train).
- B. Ajuster LayoutLM sur SROIE (poids de base dans `SROIE2019/layoutlm-base-uncased`) : l'entraînement se fait sur Kaggle (GPU) dans UN seul notebook ; on récupère les poids et on fait l'inférence en local sur CPU.
- C. Annoter 10 à 20 vraies factures (marocaines/françaises) et mesurer numéro, ICE/IF/RC, TVA, date, fournisseur.
- D. Mots-clés français. Arabe : hors périmètre pour l'instant.
- E. Option : LLM en secours quand les règles échouent.
- F. Brancher le module dans `pipeline/` avec les modules de P1, P2, P3.

## Limites des données (à dire dans le rapport)
- CORD : tickets indonésiens, seulement total / sous-total / taxe comme bonnes réponses. Le texte de P3 ne contient que les articles et les montants (pas l'en-tête).
- SROIE : reçus malaisiens en anglais, 4 champs (entreprise, date, adresse, total), texte du dataset avec petites erreurs (donc on ne teste ni P2 ni P3).
- Aucun des deux ne contient numéro de facture, ICE, TVA détaillée ni français : d'où l'annotation de vraies factures.