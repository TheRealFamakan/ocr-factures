# Application OCR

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
`.env.local` si l'adresse de l'API doit être changée. P1, P2 et P3 sont
actuellement simulés; la réponse l'indique et demande une vérification.
