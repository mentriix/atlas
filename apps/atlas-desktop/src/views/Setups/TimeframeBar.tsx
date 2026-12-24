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

interface Props {
  marco: Marco;
  clase: string;
  dir: string;
  onMarco: (marco: Marco) => void;
  onClase: (clase: string) => void;
  onDir: (dir: string) => void;
}

export default function TimeframeBar({ marco, clase, dir, onMarco, onClase, onDir }: Props) {
  return (
    <div className="chart-toolbar">
      <Segmented
        value={marco}
        options={MARCOS.map((m) => ({ id: m, label: m }))}
        onChange={(id) => onMarco(id as Marco)}
        testid="tf-bar"
      />
      <div className="chart-filters">
        <Dropdown label="Mercados" value={clase} options={MERCADOS} onChange={onClase} testid="dd-mercado" toolbar />
        <Dropdown label="Sesgo" value={dir} options={SESGOS_FILTRO} onChange={onDir} testid="dd-sesgo" toolbar />
      </div>
    </div>
  );
}

export { MERCADOS };
