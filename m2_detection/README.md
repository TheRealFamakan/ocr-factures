# Détection des zones de texte (P2)

Projet OCR de factures : **P1** nettoyage -> **P2** détection -> **P3** lecture -> **P4** intégration (JSON).
Cette partie (P2) reçoit une image nettoyée et renvoie les quatre points de chaque zone de texte.

## Contenu livré

| Notebook | Rôle |
|---|---|
| `d-tection.ipynb` | Benchmark de DBNet, CRAFT et EAST et choix du modèle |
| `detection-contours.ipynb` | Essai de fine-tuning et fonction finale de détection |

Les deux s'exécutent sur Kaggle avec **GPU (T4)** et **Internet** activés. Les données ne sont
pas incluses : les ajouter au notebook et adapter les chemins.

## Données
Images nettoyées par P1 (`10_final`) et annotations (`11_labels/*_ground_truth_transformee.json`).

| Dataset | Train | Validation | Test | Annotation |
|---|---|---|---|---|
| CORD v2 | 800 | 100 | 100 | mots |
| SROIE | 556 | 62 (pris sur le train) | 361 | lignes |

## Partie 1 : benchmark (`d-tection.ipynb`)

1. Vérification des chemins et des annotations (affichage de mots découpés).
2. Contrôle du GPU, installation de docTR, téléchargement du modèle EAST.
3. Appariement des 1000 images CORD avec leurs annotations (23 909 mots).
4. Évaluation des trois modèles pré-entraînés : précision, rappel, F1, IoU et temps.

| Modèle | Précision | Rappel | F1@0.5 | F1@0.75 | IoU moyen | ms/image |
|---|---|---|---|---|---|---|
| **DBNet (db_resnet50)** | 0,839 | 0,866 | **0,853** | **0,649** | 0,814 | 154 (GPU) |
| CRAFT | 0,685 | 0,520 | 0,592 | 0,349 | 0,757 | 331 (GPU) |
| EAST | 0,490 | 0,479 | 0,485 | 0,244 | 0,731 | 655 (CPU) |

**Choix : DBNet**, meilleur sur tous les scores de qualité.

## Partie 2 : fine-tuning et fonction finale (`detection-contours.ipynb`)

| Étape | Action |
|---|---|
| 1-2 | Installation et création du script d'entraînement |
| 3-4 | Repérage et configuration des chemins CORD et SROIE |
| 5 | Chargement et appariement des annotations |
| Doublons | 8 images du train SROIE présentes aussi dans le test : retirées |
| 6 | Contrôles : mots ou lignes, boîtes hors image, doublons |
| 7 | Contrôle visuel des rectangles |
| Découpage | Lignes SROIE coupées en mots sur les blancs (2,2 % en secours selon les caractères) |
| 8-9 | Validation des données, fusion (1356 images) et mesure avant entraînement |
| 10 | Entraînement |
| 11 | Comparaison avant/après sur le test |
| 12 | Fonction `detecter_texte` et test sur une image |

Environ 1 % des boîtes CORD dépassent l'image.

### Essais de fine-tuning
| Essai | Taux d'apprentissage | Époques | Résultat |
|---|---|---|---|
| 1 | 1e-4 | 5 (arrêt anticipé) | pas mieux que le modèle d'origine |
| 2 | 1e-5 | 8 | pas mieux que le modèle d'origine |

Le notebook conserve les sorties du **second essai** ; le premier a été exécuté avant avec les
mêmes données. Le choix se fait sur la validation (0,6 x F1@0.5 + 0,4 x F1@0.75).

## Résultat retenu : DBNet pré-entraîné, sans réentraînement

| Test | Précision@0.5 | Rappel@0.5 | F1@0.5 | F1@0.75 |
|---|---|---|---|---|
| CORD (100 images) | 0,851 | 0,918 | **0,883** | 0,720 |
| SROIE (361 images) | 0,813 | 0,853 | **0,832** | 0,478 |

## Fonction pour le pipeline (étape 12)

```python
detecter_texte(chemin_image_nettoyee)
# -> [{"quad": [[x1,y1],[x2,y2],[x3,y3],[x4,y4]], "score": 0.64}, ...]
```

Testée sur une image SROIE : 114 zones détectées. Les poids DBNet sont téléchargés
automatiquement par docTR. Seule la version de `detecteur.py` écrite à l'étape 12 est à utiliser.

## Limites
- Rectangles droits : les textes penchés sont moins bien encadrés.
- Découpage SROIE approximatif, ce qui affecte ses scores.
- Le benchmark inclut les images de test CORD.
- Données composées surtout de tickets : à tester sur de vraies factures.

## Sources
DBNet et ses poids proviennent de docTR (Mindee). Code préparé avec l'aide d'un assistant IA.
