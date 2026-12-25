import type { ChartPayload, Marco, Setup } from "../../types";
import ChartPanel from "./ChartPanel";
import SetupList from "./SetupList";

interface Props {
  setups: Setup[];
  selected: string | null;
  setup: Setup | null;
  chart: ChartPayload | null;
  chartLoading?: boolean;
  query: string;
  marco: Marco;
  clase: string;
  dir: string;
  loading: boolean;
  onQuery: (value: string) => void;
  onSelect: (activo: string) => void;
  onClear?: () => void;
  onMarco: (marco: Marco) => void;
  onClase: (clase: string) => void;
  onDir: (dir: string) => void;
}

export default function SetupsView(props: Props) {
  const emptySearch = !props.loading && props.setups.length === 0 && Boolean(props.query.trim());
  return (
    <div className="setups-grid">
      <SetupList
        setups={props.setups}
        selected={props.selected}
        query={props.query}
        onQuery={props.onQuery}
        onSelect={props.onSelect}
        onClear={props.onClear}
      />
      <ChartPanel
        setup={props.setup}
        chart={props.chart}
        selected={props.selected}
        loading={props.chartLoading}
        marco={props.marco}
        clase={props.clase}
        dir={props.dir}
        emptySearch={emptySearch}
        onMarco={props.onMarco}
        onClase={props.onClase}
        onDir={props.onDir}
      />
    </div>
  );
}
