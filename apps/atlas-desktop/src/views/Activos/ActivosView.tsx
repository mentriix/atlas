import { useMemo } from "react";
import Dropdown from "../../ui/Dropdown";
import EmptyState from "../../ui/EmptyState";
import SearchField from "../../ui/SearchField";
import { SkeletonTabla } from "../../ui/Skeleton";
import { useSnapRows } from "../../hooks/useSnapRows";
import {
  etiquetaClase,
  etiquetaDir,
  etiquetaGrupo,
  factorCot,
  factorCorto,
  frase,
  nombreCorto,
  tickerCorto,
  tonoFactor,
} from "../../traducir";
import type { Clase, FilaSesgo } from "../../types";
import { MERCADOS } from "../Setups/TimeframeBar";

const CLASE_ORDEN: Record<Clase, number> = { FUT: 0, HL: 1, CRZ: 2, CFD: 3, "S/COT": 4 };

interface UniversoItem {
  simbolo: string;
  nombre: string;
  clase: Clase;
  grupo: string;
}

interface Props {
  universo: UniversoItem[];
  sesgoPorActivo: Map<string, FilaSesgo>;
  grupos: string[];
  clase: string;
  grupo: string;
  query: string;
  loading: boolean;
  demo: boolean;
  onClase: (clase: string) => void;
  onGrupo: (grupo: string) => void;
  onQuery: (value: string) => void;
  onOpen: (simbolo: string) => void;
}

export default function ActivosView({
  universo,
  sesgoPorActivo,
  grupos,
  clase,
  grupo,
  query,
  loading,
  demo,
  onClase,
  onGrupo,
  onQuery,
  onOpen,
}: Props) {
  const showSkeleton = demo || loading;
  const scrollRef = useSnapRows(!showSkeleton && universo.length > 0, ".data-row");
  const filas = useMemo(() => universo
    .filter((u) =>
      (clase === "Todos" || u.clase === clase)
      && (grupo === "Todos" || u.grupo === grupo)
      && (!query
        || u.simbolo.toUpperCase().includes(query.toUpperCase())
        || u.nombre.toUpperCase().includes(query.toUpperCase())
        || nombreCorto(u.simbolo, u.nombre).toUpperCase().includes(query.toUpperCase())),
    )
    .sort((a, b) => {
      const claseDiff = (CLASE_ORDEN[a.clase] ?? 9) - (CLASE_ORDEN[b.clase] ?? 9);
      if (claseDiff) return claseDiff;
      return nombreCorto(a.simbolo, a.nombre).localeCompare(nombreCorto(b.simbolo, b.nombre), "es");
    }), [universo, clase, grupo, query]);

  const hayFiltro = Boolean(query.trim()) || clase !== "Todos" || grupo !== "Todos";
  const limpiar = () => {
    onQuery("");
    onClase("Todos");
    onGrupo("Todos");
  };

  return (
    <div className="page">
      <div className="island summary-bar">
        <div className="summary-filters">
          <Dropdown label="Mercados" value={clase} options={MERCADOS} onChange={onClase} testid="dd-mercado-activos" />
          <Dropdown
            label="Grupo"
            value={grupo}
            options={grupos.map((g) => ({ id: g, label: g === "Todos" ? "Todos" : etiquetaGrupo(g) }))}
            onChange={onGrupo}
            testid="dd-grupo"
          />
          <SearchField value={query} onChange={onQuery} compact />
        </div>
        <span className="count-total">{filas.length} activos</span>
      </div>
      <section className="island table-island">
        <div className="table-scroll" ref={scrollRef}>
          {showSkeleton ? <SkeletonTabla rows={12} cols={6} /> : (
            <div className="data-table">
              <div className="data-head activos-grid label" aria-hidden>
                <span>Activo</span>
                <span>Grupo</span>
                <span>COT</span>
                <span>Estacionalidad</span>
                <span>Valoración</span>
                <span style={{ textAlign: "right" }}>Sesgo</span>
              </div>
              {filas.length === 0 && hayFiltro ? (
                <EmptyState onClear={limpiar} />
              ) : filas.map((u) => {
                const s = sesgoPorActivo.get(u.simbolo);
                const ticker = tickerCorto(u.simbolo);
                const sesgo = s?.sesgo ?? "NEUTRAL";
                const neutral = sesgo === "NEUTRAL";
                return (
                  <article key={`${u.clase}-${u.simbolo}`} className="data-row activos-grid" onClick={() => onOpen(u.simbolo)}>
                    <div className="asset-cell">
                      <span className="asset-name">{nombreCorto(u.simbolo, u.nombre)}</span>
                      {ticker ? <span className="asset-ticker">{ticker}</span> : null}
                      <span className="asset-market">{etiquetaClase(u.clase)}</span>
                    </div>
                    <span className="caption tone-3">{etiquetaGrupo(u.grupo)}</span>
                    <FactorCell valor={frase(factorCot(s?.cot))} />
                    <FactorCell valor={frase(factorCorto(s?.estacionalidad))} />
                    <FactorCell valor={frase(factorCorto(s?.valoracion))} />
                    <div className="bias-cell">
                      {s?.puntuacion != null ? (
                        <span className={`num ${neutral ? "is-neutral" : ""}`}>{s.puntuacion > 0 ? `+${s.puntuacion}` : String(s.puntuacion)}</span>
                      ) : (
                        <span className="caption tone-4">Sin sesgo</span>
                      )}
                      <span className={`body-strong dir-inline ${sesgo === "ALCISTA" ? "is-bull" : sesgo === "BAJISTA" ? "is-bear" : "tone-2"}`}>
                        {!neutral ? <i className={sesgo === "ALCISTA" ? "dot-bull" : "dot-bear"} /> : null}
                        {etiquetaDir(sesgo)}
                      </span>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

function FactorCell({ valor }: { valor: string }) {
  const tono = tonoFactor(valor);
  const mute = tono === "mute" || tono === "flat";
  return (
    <span className={`factor-cell ${mute ? "tone-4" : "tone-2"}`}>
      {tono === "bull" || tono === "bear" ? <i className={tono === "bull" ? "dot-bull" : "dot-bear"} /> : null}
      {valor}
    </span>
  );
}
