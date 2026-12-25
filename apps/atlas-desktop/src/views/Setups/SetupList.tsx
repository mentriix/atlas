import { useEffect, useMemo, useRef } from "react";
import EmptyState from "../../ui/EmptyState";
import SearchField from "../../ui/SearchField";
import { Skeleton, SkeletonLista } from "../../ui/Skeleton";
import { etiquetaClase, p1Numero } from "../../traducir";
import type { Clase, Setup } from "../../types";
import SetupRow from "./SetupRow";

const CLASE_ORDEN: Record<Clase, number> = { FUT: 0, HL: 1, CRZ: 2, CFD: 3, "S/COT": 4 };
const GRADO_ORDEN: Record<string, number> = { "A+": 0, A: 1, B: 2 };

interface Props {
  setups: Setup[];
  selected: string | null;
  query: string;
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
    const gradoDiff = (GRADO_ORDEN[a.tier] ?? 9) - (GRADO_ORDEN[b.tier] ?? 9);
    if (gradoDiff) return gradoDiff;
    return Math.abs(p1Numero(b.fuerza, b.direccion) ?? 0) - Math.abs(p1Numero(a.fuerza, a.direccion) ?? 0);
  });
}

export default function SetupList({ setups, selected, query, loading, demo, onQuery, onSelect, onClear }: Props) {
  const showSkeleton = demo || (loading && setups.length === 0);
  const emptySearch = !showSkeleton && setups.length === 0 && Boolean(query.trim());
  const ordenados = useMemo(() => ordenarSetups(setups), [setups]);
  const visibles = ordenados.length;
  const listaRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const nodo = listaRef.current;
    if (!nodo) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
      if (!ordenados.length) return;
      e.preventDefault();
      const idx = Math.max(0, ordenados.findIndex((s) => s.activo === selected));
      const next = e.key === "ArrowDown"
        ? Math.min(ordenados.length - 1, idx + 1)
        : Math.max(0, idx - 1);
      onSelect(ordenados[next].activo);
    };
    nodo.addEventListener("keydown", onKey);
    return () => nodo.removeEventListener("keydown", onKey);
  }, [onSelect, ordenados, selected]);

  return (
    <section className="panel list-island" data-testid="setup-list" ref={listaRef} tabIndex={0}>
      <div className="list-head">
        <span className="list-head-title">Setups del día</span>
        {showSkeleton ? <Skeleton w={24} h={15} strong /> : <b className="list-head-count num">{visibles}</b>}
      </div>
      <div className="list-search">
        <SearchField value={query} onChange={onQuery} />
      </div>
      <div className="setup-scroll">
        {showSkeleton && <SkeletonLista />}
        {emptySearch && (
          <EmptyState
            title="No se encontraron setups"
            detail={`Ningún setup coincide con ${query.trim()}.`}
            onClear={onClear ?? (() => onQuery(""))}
          />
        )}
        {!showSkeleton && setups.length === 0 && !emptySearch && (
          <div className="empty">No hay setups que cumplan los criterios actuales.</div>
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
    </section>
  );
}
