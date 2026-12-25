# Proposition de champs communs pour P4

À valider par les quatre membres avant toute modification de `commun/formats.py`.

Ajouter à `FactureExtraite` :

```python
adresse: Optional[str] = None
methode_total: Optional[str] = None
```

`adresse` contient l'adresse du fournisseur si elle est détectée.
`methode_total` indique la règle qui a fourni `total_ttc` (par exemple
`position_total`, `ligne_total`, `sous_total` ou `paiement`). Il vaut `None`
si le total n'a pas été trouvé.

Le module P4 renvoie déjà ces deux clés dans son dictionnaire; aucun fichier
commun n'a été modifié.
