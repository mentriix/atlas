import { useSnapRows } from "../../hooks/useSnapRows";
import EmptyState from "../../ui/EmptyState";
import SearchField from "../../ui/SearchField";
import { Skeleton, SkeletonLista } from "../../ui/Skeleton";
import type { Marco, Setup } from "../../types";
import SetupRow from "./SetupRow";

interface Props {
  setups: Setup[];
  selected: string | null;
  query: string;
  marco: Marco;
  loading: boolean;
  demo: boolean;
  onQuery: (value: string) => void;
  onSelect: (activo: string) => void;
  onClear?: () => void;
}

export default function SetupList({ setups, selected, query, marco, loading, demo, onQuery, onSelect, onClear }: Props) {
  const showSkeleton = demo || (loading && setups.length === 0);
  const scrollRef = useSnapRows(!showSkeleton && setups.length > 0, ".setup-row");
  const emptySearch = !showSkeleton && setups.length === 0 && Boolean(query.trim());

  return (
    <section className="island list-island" data-testid="setup-list">
      <div className="list-head">
        <span className="list-head-title">Setups del día</span>
        {showSkeleton ? <Skeleton w={24} h={15} strong /> : <b className="list-head-count">{setups.length}</b>}
      </div>
      <div className="list-search">
        <SearchField value={query} onChange={onQuery} />
      </div>
      <div className="setup-scroll" ref={scrollRef}>
        <div className="list-cols setup-cols-header setup-prices label" aria-hidden>
          <span>Entrada</span>
          <span>SL</span>
          <span>TP</span>
          <span>R:R</span>
        </div>
        {showSkeleton && <SkeletonLista />}
        {emptySearch && (
          <EmptyState
            detail={`Ningún setup coincide con ${query.trim()}.`}
            onClear={onClear ?? (() => onQuery(""))}
          />
        )}
        {!showSkeleton && setups.length === 0 && !emptySearch && (
          <div className="empty">Sin setups en {marco}. Hace falta sesgo alineado, zona fresca y R de al menos 1:3.</div>
        )}
        {!showSkeleton && setups.map((s) => (
          <SetupRow key={s.activo} setup={s} selected={selected === s.activo} onSelect={onSelect} />
        ))}
      </div>
      <div className="list-foot">
        {showSkeleton ? (
          <>
            <Skeleton w={28} h={12} />
            <Skeleton w={72} h={12} />
          </>
        ) : (
          <>
            <span className="num">{marco}</span>
            <span>{setups.length === 1 ? "1 setup" : `${setups.length} setups`}</span>
          </>
        )}
      </div>
    </section>
  );
}
