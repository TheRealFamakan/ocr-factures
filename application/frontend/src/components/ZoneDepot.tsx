type ZoneDepotProps = {
  onFile: (file: File) => void;
};

export function ZoneDepot({ onFile }: ZoneDepotProps) {
  function recevoirFichiers(files: FileList | null) {
    const file = files?.[0];
    if (file) onFile(file);
  }

  return (
    <label
      className="drop-zone"
      htmlFor="facture-file"
      onDragOver={(event) => event.preventDefault()}
      onDrop={(event) => {
        event.preventDefault();
        recevoirFichiers(event.dataTransfer.files);
      }}
    >
      <input
        className="sr-only"
        id="facture-file"
        aria-label="Choisir une facture"
        accept="image/*"
        type="file"
        onChange={(event) => recevoirFichiers(event.currentTarget.files)}
      />
      <span className="drop-zone-title">Déposez une image ici</span>
      <span>ou cliquez pour choisir un fichier</span>
      <span className="muted">PNG, JPEG, TIFF, etc.</span>
    </label>
  );
}
