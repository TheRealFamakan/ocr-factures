export interface ChampFacture {
  valeur?: string | number | null;
  confiance?: number | null;
  valide?: boolean | null;
  avertissements?: string[];
}

export interface FactureExtraite {
  numero_facture?: ChampFacture;
  date?: ChampFacture;
  fournisseur?: ChampFacture;
  ice?: ChampFacture;
  montant_ht?: ChampFacture;
  montant_tva?: ChampFacture;
  montant_ttc?: ChampFacture;
  devise?: ChampFacture;
  avertissements?: string[];
}
