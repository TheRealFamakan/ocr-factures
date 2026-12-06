# Architecture

Le pipeline suit quatre étapes : M1 nettoie l'image, M2 localise les zones utiles, M3 lit le texte et M4 extrait puis vérifie les champs. `pipeline/orchestrateur.py` coordonne les étapes ; `application/` fournit l'API et l'interface.
