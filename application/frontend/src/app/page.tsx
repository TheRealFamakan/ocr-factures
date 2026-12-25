"use client";

import { useEffect, useState } from "react";
import { BoutonExport } from "@/components/BoutonExport";
import { TableauChamps } from "@/components/TableauChamps";
import { ZoneDepot } from "@/components/ZoneDepot";
import { extraireFacture } from "@/lib/api";
import type { FactureExtraite } from "@/types/facture";

export default function HomePage() {
  const [facture, setFacture] = useState<FactureExtraite | null>(null);
  const [image, setImage] = useState<File | null>(null);
  const [erreur, setErreur] = useState("");
  const [chargement, setChargement] = useState(false);
  const [apercu, setApercu] = useState("");

  useEffect(() => {
    if (!image) {
      setApercu("");
      return;
    }
    const url = URL.createObjectURL(image);
    setApercu(url);
    return () => URL.revokeObjectURL(url);
  }, [image]);

  async function analyser(file: File) {
    if (!file.type.startsWith("image/")) {
      setErreur("Choisissez un fichier image.");
      return;
    }
    setImage(file);
    setFacture(null);
    setErreur("");
    setChargement(true);
    try {
      setFacture(await extraireFacture(file));
    } catch (error) {
      setErreur(error instanceof Error ? error.message : "Erreur pendant l'extraction.");
    } finally {
      setChargement(false);
    }
  }

  return (
    <main className="container">
      <header className="header">
        <p className="eyebrow">Assistant de traitement</p>
        <h1>OCR de factures</h1>
        <p>Déposez une image pour extraire les informations principales.</p>
      </header>

      <ZoneDepot onFile={analyser} />
      {chargement && <p className="notice" role="status">Analyse en cours…</p>}
      {erreur && <p className="error" role="alert">{erreur}</p>}

      {image && (
        <section className="preview" aria-label="Image sélectionnée">
          <h2>{image.name}</h2>
          {apercu && <img src={apercu} alt="Aperçu de la facture déposée" />}
        </section>
      )}

      {facture && (
        <section className="results">
          {facture.needs_review && (
            <div className="warning" role="alert">
              <strong>À revérifier</strong>
              <ul>
                {facture.warnings.map((warning, index) => <li key={`${index}-${warning}`}>{warning}</li>)}
              </ul>
            </div>
          )}
          <TableauChamps facture={facture} />
          <BoutonExport facture={facture} />
        </section>
      )}
    </main>
  );
}
