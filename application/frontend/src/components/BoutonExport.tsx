import type { FactureExtraite } from "@/types/facture";

export function BoutonExport({ facture }: { facture: FactureExtraite | null }) {
  function telecharger() {
    if (!facture) return;
    const contenu = new Blob([JSON.stringify(facture, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(contenu);
    const lien = document.createElement("a");
    lien.href = url;
    lien.download = `${facture.doc_id || "facture"}.json`;
    lien.click();
    URL.revokeObjectURL(url);
  }

  return (
    <button className="button button-secondary" disabled={!facture} onClick={telecharger} type="button">
      Télécharger le JSON
    </button>
  );
}
