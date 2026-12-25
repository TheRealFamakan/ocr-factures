import type { FactureExtraite } from "@/types/facture";

const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function extraireFacture(file: File): Promise<FactureExtraite> {
  const body = new FormData();
  body.append("file", file);

  const response = await fetch(`${apiUrl}/extract`, { method: "POST", body });
  if (!response.ok) {
    throw new Error(`L'extraction a échoué (HTTP ${response.status}).`);
  }
  return (await response.json()) as FactureExtraite;
}
