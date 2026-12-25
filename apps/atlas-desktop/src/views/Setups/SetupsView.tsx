import { SkeletonGrafico } from "../../ui/Skeleton";
import type { ChartPayload, Marco, Setup } from "../../types";
import ChartPanel from "./ChartPanel";
import SetupList from "./SetupList";

interface Props {
  setups: Setup[];
  selected: string | null;
  setup: Setup | null;
  chart: ChartPayload | null;
  query: string;
  marco: Marco;
  clase: string;
  dir: string;
  loading: boolean;
  demo: boolean;
  listWidth: number;
  onQuery: (value: string) => void;
  onSelect: (activo: string) => void;
  onClear?: () => void;
  onMarco: (marco: Marco) => void;
  onClase: (clase: string) => void;
  onDir: (dir: string) => void;
}

export default function SetupsView(props: Props) {
  const emptySearch = !props.demo && !props.loading && props.setups.length === 0 && Boolean(props.query.trim());
  return (
    <div className="setups-grid" style={{ ["--list-w" as string]: `${props.listWidth}px` }}>
      <SetupList
        setups={props.setups}
        selected={props.selected}
        query={props.query}
        loading={props.loading}
        demo={props.demo}
        onQuery={props.onQuery}
        onSelect={props.onSelect}
        onClear={props.onClear}
      />
      <div className="split-handle" data-split-handle aria-hidden />
      {props.demo || (props.loading && props.setups.length === 0) ? (
        <section className="panel chart-island">
          <SkeletonGrafico />
        </section>
      ) : (
        <ChartPanel
          setup={props.setup}
          chart={props.chart}
          marco={props.marco}
          clase={props.clase}
          dir={props.dir}
          emptySearch={emptySearch}
          onMarco={props.onMarco}
          onClase={props.onClase}
          onDir={props.onDir}
        />
      )}
    </div>
  );
}
