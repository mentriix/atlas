import { useMemo } from "react";
import { useSnapRows } from "../../hooks/useSnapRows";
import EmptyState from "../../ui/EmptyState";
import SearchField from "../../ui/SearchField";
import { Skeleton, SkeletonLista } from "../../ui/Skeleton";
import { etiquetaClase, p1Numero } from "../../traducir";
import type { Clase, Marco, Setup } from "../../types";
import SetupRow from "./SetupRow";

const CLASE_ORDEN: Record<Clase, number> = { FUT: 0, HL: 1, CRZ: 2, CFD: 3, "S/COT": 4 };
const GRADO_ORDEN: Record<string, number> = { "A+": 0, A: 1, B: 2 };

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

function ordenarSetups(setups: Setup[]): Setup[] {
  return setups.filter((s) => s.tier === "A" || s.tier === "A+").sort((a, b) => {
    const claseDiff = (CLASE_ORDEN[a.clase] ?? 9) - (CLASE_ORDEN[b.clase] ?? 9);
    if (claseDiff) return claseDiff;
    const fuerzaDiff = Math.abs(p1Numero(b.fuerza, b.direccion) ?? 0) - Math.abs(p1Numero(a.fuerza, a.direccion) ?? 0);
    if (fuerzaDiff) return fuerzaDiff;
    return (GRADO_ORDEN[a.tier] ?? 9) - (GRADO_ORDEN[b.tier] ?? 9);
  });
}

export default function SetupList({ setups, selected, query, marco, loading, demo, onQuery, onSelect, onClear }: Props) {
  const showSkeleton = demo || (loading && setups.length === 0);
  const scrollRef = useSnapRows(!showSkeleton && setups.length > 0, ".setup-row");
  const emptySearch = !showSkeleton && setups.length === 0 && Boolean(query.trim());
  const ordenados = useMemo(() => ordenarSetups(setups), [setups]);
  const visibles = ordenados.length;

  return (
    <section className="island glass-panel list-island" data-testid="setup-list">
      <div className="list-head">
        <span className="list-head-title">Setups del día</span>
        {showSkeleton ? <Skeleton w={24} h={15} strong /> : <b className="list-head-count num">{visibles}</b>}
      </div>
      <div className="list-search">
        <SearchField value={query} onChange={onQuery} />
      </div>
      <div className="setup-scroll" ref={scrollRef}>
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
        {!showSkeleton && ordenados.map((s, i) => {
          const prev = ordenados[i - 1];
          const grupo = !prev || prev.clase !== s.clase;
          return (
            <div key={s.activo}>
              {grupo ? <div className="setup-group">{etiquetaClase(s.clase)}</div> : null}
              <SetupRow setup={s} selected={selected === s.activo} onSelect={onSelect} />
            </div>
          );
        })}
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
            <span>{visibles === 1 ? "1 setup" : `${visibles} setups`}</span>
          </>
        )}
      </div>
    </section>
  );
}
