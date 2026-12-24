import Chart from "../../Chart";
import Tag from "../../ui/Tag";
import { claseTono, etiquetaClase, etiquetaDir, factor, frase, motivo, nombreCorto, tonoFactor } from "../../traducir";
import type { ChartPayload, Marco, Setup } from "../../types";
import TimeframeBar from "./TimeframeBar";
import TradePlan from "./TradePlan";

interface Props {
  setup: Setup | null;
  chart: ChartPayload | null;
  marco: Marco;
  clase: string;
  dir: string;
  onMarco: (marco: Marco) => void;
  onClase: (clase: string) => void;
  onDir: (dir: string) => void;
}

export default function ChartPanel({ setup, chart, marco, clase, dir, onMarco, onClase, onDir }: Props) {
  const nombre = nombreCorto(setup?.activo ?? chart?.activo ?? "", setup?.nombre ?? chart?.nombre);
  const mercado = setup?.clase ?? chart?.clase;
  const direccion = setup?.direccion ?? chart?.sesgo;
  const grado = setup?.tier;

  return (
    <section className="island chart-island">
      <div className="chart-head">
        <div className="chart-id">
          <strong className="panel-title">{nombre || "Sin activo"}</strong>
          {mercado ? <span className="caption tone-3">{etiquetaClase(mercado)}</span> : null}
          {direccion && direccion !== "NEUTRAL" ? (
            <span className={`setup-dir ${direccion === "ALCISTA" ? "tone-bull" : "tone-bear"}`}>{etiquetaDir(direccion)}</span>
          ) : null}
          {grado ? <Tag grade={grado} /> : null}
        </div>
        {chart?.paso1 ? (
          <div className="chart-factors">
            <FactorInline nombre="COT" valor={frase(factor(chart.paso1.cot))} />
            <FactorInline nombre="Estacionalidad" valor={frase(factor(chart.paso1.estacionalidad))} />
            <FactorInline nombre="Valoración" valor={frase(factor(chart.paso1.valoracion))} />
          </div>
        ) : null}
      </div>
      <TradePlan setup={setup} />
      <TimeframeBar marco={marco} clase={clase} dir={dir} onMarco={onMarco} onClase={onClase} onDir={onDir} />
      {chart && !chart.disponibilidad.disponible ? (
        <div className="empty is-warn">
          Sin datos para {marco}. {motivo(chart.disponibilidad.motivo)}
          {chart.disponibilidad.limite ? ` ${chart.disponibilidad.limite}` : ""}
        </div>
      ) : null}
      <Chart data={chart} marco={marco} />
    </section>
  );
}

function FactorInline({ nombre, valor }: { nombre: string; valor: string }) {
  return (
    <div className="chart-factor">
      <span>{nombre}</span>
      <b className={claseTono(tonoFactor(valor))}>{valor || "Sin dato"}</b>
    </div>
  );
}
