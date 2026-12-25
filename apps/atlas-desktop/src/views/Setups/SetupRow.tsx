import Tag from "../../ui/Tag";
import { etiquetaDir, etiquetaP1, nombreCorto, precio, rr, sesgoDebil, tickerCorto } from "../../traducir";
import type { Setup } from "../../types";

interface Props {
  setup: Setup;
  selected: boolean;
  onSelect: (activo: string) => void;
}

export default function SetupRow({ setup, selected, onSelect }: Props) {
  const ticker = tickerCorto(setup.activo);
  const p1 = etiquetaP1(setup.fuerza, setup.direccion);
  const debil = sesgoDebil(setup.fuerza, setup.direccion);
  const alcista = setup.direccion === "ALCISTA";
  return (
    <article
      className={`setup-row ${selected ? "is-selected sel" : ""}`}
      onClick={() => onSelect(setup.activo)}
      data-testid={`setup-${setup.activo}`}
      title={p1 || undefined}
    >
      <div className="setup-row-top">
        <div className="setup-name row-title">{nombreCorto(setup.activo, setup.nombre)}</div>
        {ticker ? <span className="asset-ticker">{ticker}</span> : null}
        {debil ? <span className="p1-weak" title={p1} aria-hidden /> : null}
        <span className="setup-spacer" />
        <span className="setup-rr num">{rr(setup.rr)}</span>
        <span className="dir-pill">
          <i className={alcista ? "dot-bull" : "dot-bear"} />
          {etiquetaDir(setup.direccion)}
        </span>
        <Tag grade={setup.tier} />
      </div>
      <div className="setup-metrics">
        <span><em>Entrada</em><b className="num">{precio(setup.entrada)}</b></span>
        <span><em>SL</em><b className="num">{precio(setup.stop)}</b></span>
        <span><em>TP</em><b className="num">{precio(setup.objetivo)}</b></span>
      </div>
    </article>
  );
}
