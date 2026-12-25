import type { FactureExtraite } from "@/types/facture";

type Props = { facture: FactureExtraite };

function afficher(valeur: string | number | null) {
  if (valeur === null || valeur === "") return "—";
  if (typeof valeur === "number") return valeur.toLocaleString("fr-FR");
  return valeur;
}

export function TableauChamps({ facture }: Props) {
  const champs: [string, string | number | null][] = [
    ["Fournisseur", facture.fournisseur],
    ["Adresse", facture.adresse],
    ["Numéro de facture", facture.numero_facture],
    ["Date", facture.date],
    ["Devise", facture.devise],
    ["Total HT", facture.total_ht],
    ["Taux TVA", facture.tva_taux === null ? null : `${facture.tva_taux} %`],
    ["Montant TVA", facture.tva_montant],
    ["Total TTC", facture.total_ttc],
  ];

  return (
    <section aria-label="Champs extraits">
      <h2>Champs extraits</h2>
      <dl className="fields">
        {champs.map(([nom, valeur]) => (
          <div className="field" key={nom}>
            <dt>{nom}</dt>
            <dd>{afficher(valeur)}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
