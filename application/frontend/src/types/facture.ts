export interface LigneAchat {
  designation: string | null;
  qte: number | null;
  prix_unitaire: number | null;
  montant: number | null;
}

export interface FactureExtraite {
  doc_id: string;
  fournisseur: string | null;
  adresse: string | null;
  numero_facture: string | null;
  date: string | null;
  devise: string | null;
  total_ht: number | null;
  tva_taux: number | null;
  tva_montant: number | null;
  total_ttc: number | null;
  methode_total: string | null;
  needs_review: boolean;
  warnings: string[];
  lignes: LigneAchat[];
}
