import Tag from "../../ui/Tag";
import { contextoSetup, etiquetaClase, etiquetaDir, nombreCorto, precio, rr } from "../../traducir";
import type { Setup } from "../../types";

interface Props {
  setup: Setup;
  selected: boolean;
  onSelect: (activo: string) => void;
}

export default function SetupRow({ setup, selected, onSelect }: Props) {
  const dirClass = setup.direccion === "ALCISTA" ? "tone-bull" : "tone-bear";
  return (
    <article
      className={`setup-row ${selected ? "is-selected sel" : ""}`}
      onClick={() => onSelect(setup.activo)}
      data-testid={`setup-${setup.activo}`}
    >
      <div className="setup-row-top">
        <div className="setup-name row-title">{nombreCorto(setup.activo, setup.nombre)}</div>
        <div className="setup-meta">
          <span className="setup-market">{etiquetaClase(setup.clase)}</span>
          <span className={`setup-dir ${dirClass}`}>{etiquetaDir(setup.direccion)}</span>
          <Tag grade={setup.tier} />
        </div>
      </div>
      <div className="setup-prices price">
        <span className={selected ? "tone-accent" : "tone-text"}>{precio(setup.entrada)}</span>
        <span className="tone-bear">{precio(setup.stop)}</span>
        <span className="tone-bull">{precio(setup.objetivo)}</span>
        <span className="tone-text">{rr(setup.rr)}</span>
      </div>
      {selected ? <div className="setup-context">{contextoSetup(setup)}</div> : null}
    </article>
  );
}
