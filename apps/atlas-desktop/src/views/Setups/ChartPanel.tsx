import { useMemo, useState } from "react";
import Chart from "../../Chart";
import TradingViewChart from "../../TradingViewChart";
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
} from "../../traducir";
import type { ChartPayload, Marco, Setup } from "../../types";
import TimeframeBar, { type Encuadre, type ModoGrafico } from "./TimeframeBar";
import TradePlan from "./TradePlan";

interface Props {
  setup: Setup | null;
  chart: ChartPayload | null;
  marco: Marco;
  clase: string;
  dir: string;
  emptySearch?: boolean;
  onMarco: (marco: Marco) => void;
  onClase: (clase: string) => void;
  onDir: (dir: string) => void;
}

function zonaLejos(setup: Setup | null, chart: ChartPayload | null): boolean {
  const precio = setup?.precio_actual ?? chart?.velas[chart.velas.length - 1]?.close;
  const entrada = setup?.entrada ?? chart?.setup?.entrada;
  if (precio == null || entrada == null) return false;
  const dist = setup?.distancia_pct ?? (Math.abs(precio - entrada) / Math.max(Math.abs(precio), 1e-9)) * 100;
  return !setup?.en_zona && dist >= 1.2;
}

export default function ChartPanel({ setup, chart, marco, clase, dir, emptySearch, onMarco, onClase, onDir }: Props) {
  const [modo, setModo] = useState<ModoGrafico>("zonas");
  const [encuadre, setEncuadre] = useState<Encuadre>("setup");
  const simbolo = setup?.activo ?? chart?.activo ?? "";
  const nombre = nombreCorto(simbolo, setup?.nombre ?? chart?.nombre);
  const ticker = tickerCorto(simbolo);
  const mercado = setup?.clase ?? chart?.clase;
  const direccion = setup?.direccion ?? chart?.sesgo;
  const grado = setup?.tier;
  const p1 = etiquetaP1(setup?.fuerza ?? chart?.fuerza, direccion, chart?.paso1?.puntuacion);
  const contexto = setup ? contextoSetup(setup) : "";
  const lejos = useMemo(() => zonaLejos(setup, chart), [setup, chart]);

  if (emptySearch) {
    return (
      <section className="panel chart-island">
        <div className="chart-wrap">
          <div className="chart-empty-brand" aria-hidden>
            <img src={new URL("../../assets/branding/atlas-symbol.svg", import.meta.url).href} width={96} height={96} alt="" />
          </div>
          <div className="chart-empty">No se encontraron setups</div>
        </div>
      </section>
    );
  }

  return (
    <section className="panel chart-island">
      <div className="chart-head">
        <div className="chart-id">
          <strong className="panel-title">{nombre || "Sin activo"}</strong>
          {ticker ? <span className="sc-ticker">{ticker}</span> : null}
          {mercado ? <span className="meta-pill">{etiquetaClase(mercado)}</span> : null}
          {direccion && direccion !== "NEUTRAL" ? (
            <span className={`dir-pill ${direccion === "ALCISTA" ? "is-bull" : "is-bear"}`}>
              {etiquetaDir(direccion)}
            </span>
          ) : null}
          {grado ? <Tag grade={grado} /> : null}
        </div>
        <div className="chart-level-2">
          {p1 ? <span className="p1-badge num">Paso 1 {p1.replace("P1 ", "")}</span> : null}
          {chart?.paso1 ? (
            <>
              <FactorInline nombre="COT" valor={frase(factor(chart.paso1.cot))} />
              <FactorInline nombre="Estacionalidad" valor={frase(factor(chart.paso1.estacionalidad))} />
              <FactorInline nombre="Valoración" valor={frase(factor(chart.paso1.valoracion))} />
            </>
          ) : null}
          {contexto ? <span className="chart-context">{contexto}</span> : null}
        </div>
      </div>
      <TradePlan setup={setup} />
      <TimeframeBar
        marco={marco}
        clase={clase}
        dir={dir}
        modo={modo}
        encuadre={encuadre}
        mostrarEncuadre={lejos && modo === "zonas"}
        onMarco={onMarco}
        onClase={onClase}
        onDir={onDir}
        onModo={setModo}
        onEncuadre={setEncuadre}
      />
      {chart && !chart.disponibilidad.disponible ? (
        <div className="empty is-warn">
          Sin datos para {marco}. {motivo(chart.disponibilidad.motivo)}
          {chart.disponibilidad.limite ? ` ${chart.disponibilidad.limite}` : ""}
        </div>
      ) : null}
      {modo === "tradingview" ? (
        <TradingViewChart activo={simbolo} marco={marco} />
      ) : (
        <Chart data={chart} marco={marco} encuadre={lejos ? encuadre : "setup"} />
      )}
    </section>
  );
}

function FactorInline({ nombre, valor }: { nombre: string; valor: string }) {
  return (
    <div className="chart-factor">
      <span>{nombre}</span>
      <b className="tone-2">{valor || "Sin dato"}</b>
    </div>
  );
}
