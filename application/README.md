# Application OCR

Le pipeline utilise P1 (OpenCV), P2 (DBNet via docTR) et P3 (TrOCR). Les modèles
préentraînés P2 et P3 sont téléchargés automatiquement au premier traitement ;
l'inférence fonctionne sur CPU mais peut prendre du temps.

Installer les dépendances depuis la racine du dépôt :

```powershell
python -m pip install -r pipeline\requirements.txt
python -m pip install -r application\backend\requirements.txt
```

Depuis la racine du dépôt, lancer le backend :

```powershell
python -m uvicorn application.backend.main:app --reload
```

Dans un autre terminal, lancer le frontend :

```powershell
cd application\frontend
npm run dev
```

Le backend écoute sur `http://localhost:8000` et le frontend sur
`http://localhost:3000`. Copier `application/frontend/.env.local.example` vers
`.env.local` si l'adresse de l'API doit être changée.
