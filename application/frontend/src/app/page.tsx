"use client";

import { useState } from "react";

export default function HomePage() {
  const [message, setMessage] = useState("");

  return (
    <main>
      <h1>OCR de factures</h1>
      <p>Déposez une facture pour lancer son analyse.</p>
      <input
        aria-label="Choisir une facture"
        accept="application/pdf,image/jpeg,image/png"
        onChange={() => setMessage("L'interface sera reliée au pipeline OCR prochainement.")}
        type="file"
      />
      {message && <p role="status">{message}</p>}
    </main>
  );
}
