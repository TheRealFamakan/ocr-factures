# OCR de factures

Projet collaboratif de traitement de factures : nettoyage d'image (M1), détection (M2), lecture OCR (M3) et extraction des champs (M4).

## Prérequis

- Python 3.11 ou plus récent
- Node.js 20 ou plus récent et npm
- Docker avec Docker Compose (facultatif)

## Installation locale

```powershell
cd ocr-factures
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -r application\backend\requirements.txt
Copy-Item .env.example .env
```

Pour le frontend :

```powershell
cd application\frontend
npm install
Copy-Item .env.local.example .env.local
npm run dev
```

Dans un autre terminal, depuis la racine `ocr-factures` :

```powershell
py -m uvicorn application.backend.main:app --reload
```

Le frontend est accessible sur <http://localhost:3000> et l'API sur <http://localhost:8000/docs>.

## Lancement avec Docker Compose

Depuis la racine du projet :

```powershell
docker compose up --build
```

Le backend est exposé sur le port 8000 et le frontend sur le port 3000. L'endpoint d'extraction est un point de départ : les étapes OCR seront raccordées au pipeline au fur et à mesure de leur implémentation.

## Données et modèles

- `data/originales/` : factures source, conservées hors Git.
- `data/nettoyees/` : sorties de prétraitement, conservées hors Git.
- `data/verite/` : annotations JSON, conservées hors Git.
- `data/echantillons/` : petits exemples partageables et versionnables pour les tests.
- `models/` : poids des modèles, conservés hors Git.

Ne placez jamais de clé API ni d'autre secret dans Git. Utilisez `.env` localement à partir de `.env.example`.

## Organisation

Les dossiers `m1_nettoyage/` à `m4_extraction/` isolent les étapes du projet. `commun/` définit les formats et utilitaires partagés ; `pipeline/` orchestre les étapes ; `application/` contient l'API et l'interface web. Les fichiers non encore implémentés sont des points d'entrée réservés.
