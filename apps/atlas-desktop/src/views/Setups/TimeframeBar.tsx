import Segmented from "../../ui/Segmented";
import Dropdown from "../../ui/Dropdown";
import { MARCOS, type Marco } from "../../types";

const MERCADOS = [
  { id: "Todos", label: "Todos" },
  { id: "FUT", label: "Futuros" },
  { id: "HL", label: "Hyperliquid" },
  { id: "CRZ", label: "Cruces" },
  { id: "CFD", label: "CFD" },
  { id: "S/COT", label: "Sin COT" },
];

const SESGOS_FILTRO = [
  { id: "Todos", label: "Todos" },
  { id: "Alcista", label: "Alcista" },
  { id: "Bajista", label: "Bajista" },
];

export type ModoGrafico = "zonas" | "tradingview";
export type Encuadre = "precio" | "setup";

interface Props {
  marco: Marco;
  clase: string;
  dir: string;
  modo: ModoGrafico;
  encuadre: Encuadre;
  mostrarEncuadre: boolean;
  onMarco: (marco: Marco) => void;
  onClase: (clase: string) => void;
  onDir: (dir: string) => void;
  onModo: (modo: ModoGrafico) => void;
  onEncuadre: (encuadre: Encuadre) => void;
}

export default function TimeframeBar({
  marco, clase, dir, modo, encuadre, mostrarEncuadre,
  onMarco, onClase, onDir, onModo, onEncuadre,
}: Props) {
  return (
    <div className="chart-toolbar">
      <div className="chart-toolbar-left">
        <Segmented
          value={marco}
          options={MARCOS.map((m) => ({ id: m, label: m }))}
          onChange={(id) => onMarco(id as Marco)}
          testid="tf-bar"
        />
        <div className="mode-switch" role="tablist" data-testid="chart-mode">
          <button
            type="button"
            role="tab"
            aria-selected={modo === "zonas"}
            className={`mode-btn ${modo === "zonas" ? "is-active" : ""}`}
            onClick={() => onModo("zonas")}
          >
            Zonas S&D
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={modo === "tradingview"}
            className={`mode-btn ${modo === "tradingview" ? "is-active" : ""}`}
            onClick={() => onModo("tradingview")}
          >
            TradingView
          </button>
        </div>
        {mostrarEncuadre ? (
          <div className="frame-switch" role="tablist" data-testid="chart-frame">
            <button
              type="button"
              className={`frame-btn ${encuadre === "precio" ? "is-active" : ""}`}
              onClick={() => onEncuadre("precio")}
            >
              Precio
            </button>
            <button
              type="button"
              className={`frame-btn ${encuadre === "setup" ? "is-active" : ""}`}
              onClick={() => onEncuadre("setup")}
            >
              Setup
            </button>
          </div>
        ) : null}
      </div>
      <div className="chart-filters">
        <Dropdown label="Mercados" value={clase} options={MERCADOS} onChange={onClase} testid="dd-mercado" toolbar />
        <Dropdown label="Sesgo" value={dir} options={SESGOS_FILTRO} onChange={onDir} testid="dd-sesgo" toolbar />
      </div>
    </div>
  );
}

export { MERCADOS };
