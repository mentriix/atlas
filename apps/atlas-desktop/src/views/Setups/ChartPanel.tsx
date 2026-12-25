import Chart from "../../Chart";
import Tag from "../../ui/Tag";
import {
  contextoSetup,
  etiquetaClase,
  etiquetaDir,
  etiquetaP1,
  factor,
  frase,
  motivo,
  nombreCorto,
  tickerCorto,
  tonoFactor,
} from "../../traducir";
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
  const simbolo = setup?.activo ?? chart?.activo ?? "";
  const nombre = nombreCorto(simbolo, setup?.nombre ?? chart?.nombre);
  const ticker = tickerCorto(simbolo);
  const mercado = setup?.clase ?? chart?.clase;
  const direccion = setup?.direccion ?? chart?.sesgo;
  const grado = setup?.tier;
  const p1 = etiquetaP1(setup?.fuerza ?? chart?.fuerza, direccion, chart?.paso1?.puntuacion);
  const contexto = setup ? contextoSetup(setup) : "";

  return (
    <section className="island chart-island">
      <div className="chart-head">
        <div className="chart-id">
          <strong className="panel-title">{nombre || "Sin activo"}</strong>
          {ticker ? <span className="asset-ticker">{ticker}</span> : null}
          {mercado ? <span className="caption tone-3">{etiquetaClase(mercado)}</span> : null}
          {direccion && direccion !== "NEUTRAL" ? (
            <span className="dir-pill">
              <i className={direccion === "ALCISTA" ? "dot-bull" : "dot-bear"} />
              {etiquetaDir(direccion)}
            </span>
          ) : null}
          {p1 ? <span className="p1-badge num">{p1}</span> : null}
          {grado ? <Tag grade={grado} /> : null}
          {contexto ? <span className="chart-context">{contexto}</span> : null}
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
  const tono = tonoFactor(valor);
  return (
    <div className="chart-factor">
      <span>{nombre}</span>
      <b className="tone-2">
        {tono === "bull" || tono === "bear" ? <i className={tono === "bull" ? "dot-bull" : "dot-bear"} /> : null}
        {valor || "Sin dato"}
      </b>
    </div>
  );
}
