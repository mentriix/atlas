import Tag from "../../ui/Tag";
import { etiquetaDir, etiquetaPatron, nombreCorto, precio, rr, tickerCorto } from "../../traducir";
import type { Setup } from "../../types";

interface Props {
  setup: Setup;
  selected: boolean;
  onSelect: (activo: string) => void;
}

function estadoZona(setup: Setup): string {
  const tipo = etiquetaPatron(setup.patron) || (setup.direccion === "ALCISTA" ? "Demanda" : "Oferta");
  const fresca = setup.fresca !== false && !(setup.toques && setup.toques > 0);
  return `${tipo} ${fresca ? "fresca" : "testeada"}`;
}

export default function SetupRow({ setup, selected, onSelect }: Props) {
  const ticker = tickerCorto(setup.activo);
  const alcista = setup.direccion === "ALCISTA";
  return (
    <article
      className={`setup-row ${selected ? "is-selected" : ""}`}
      onClick={() => onSelect(setup.activo)}
      data-testid={`setup-${setup.activo}`}
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          onSelect(setup.activo);
        }
      }}
    >
      <div className="setup-row-top">
        <div className="setup-name">{nombreCorto(setup.activo, setup.nombre)}</div>
        {ticker ? <span className="sc-ticker">{ticker}</span> : null}
        <span className="setup-spacer" />
        <span className="setup-rr num">{rr(setup.rr)}</span>
      </div>
      <div className="setup-row-mid">
        <span className={`dir-inline ${alcista ? "is-bull" : "is-bear"}`}>{etiquetaDir(setup.direccion)}</span>
        <Tag grade={setup.tier} />
        <span className="zone-pill">{estadoZona(setup)}</span>
      </div>
      <div className="setup-metrics">
        <span><em>Entrada</em><b className="num">{precio(setup.entrada)}</b></span>
        <span><em>SL</em><b className="num">{precio(setup.stop)}</b></span>
        <span><em>TP</em><b className="num">{precio(setup.objetivo)}</b></span>
      </div>
    </article>
  );
}
