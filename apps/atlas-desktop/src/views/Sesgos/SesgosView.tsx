import { useMemo, useState } from "react";
import Dropdown from "../../ui/Dropdown";
import EmptyState from "../../ui/EmptyState";
import SearchField from "../../ui/SearchField";
import { SkeletonTabla } from "../../ui/Skeleton";
import { useSnapRows } from "../../hooks/useSnapRows";
import {
  etiquetaClase,
  etiquetaDir,
  factor,
  factorCot,
  frase,
  fuerza,
  motivo,
  nombreCorto,
  tickerCorto,
  tonoFactor,
} from "../../traducir";
import type { Clase, FilaSesgo } from "../../types";
import { MERCADOS } from "../Setups/TimeframeBar";

const CLASE_ORDEN: Record<Clase, number> = { FUT: 0, HL: 1, CRZ: 2, CFD: 3, "S/COT": 4 };

interface Props {
  sesgos: {
    alcistas: number;
    bajistas: number;
    neutrales: number;
    activos: FilaSesgo[];
    neutrales_filas: FilaSesgo[];
  } | null;
  clase: string;
  query: string;
  loading: boolean;
  demo: boolean;
  onClase: (clase: string) => void;
  onQuery: (value: string) => void;
  onOpen: (simbolo: string) => void;
}

export default function SesgosView({ sesgos, clase, query, loading, demo, onClase, onQuery, onOpen }: Props) {
  const [sesgoFiltro, setSesgoFiltro] = useState<"Todos" | "ALCISTA" | "BAJISTA" | "NEUTRAL">("Todos");
  const showSkeleton = demo || loading || !sesgos;
  const scrollRef = useSnapRows(!showSkeleton, ".data-row");
  const filtrar = (f: FilaSesgo) =>
    (clase === "Todos" || f.clase === clase)
    && (sesgoFiltro === "Todos" || f.sesgo === sesgoFiltro)
    && (!query
      || f.activo.toUpperCase().includes(query.toUpperCase())
      || (f.nombre ?? "").toUpperCase().includes(query.toUpperCase())
      || nombreCorto(f.activo, f.nombre).toUpperCase().includes(query.toUpperCase()));

  const filas = useMemo(() => {
    if (!sesgos) return [];
    return [...sesgos.activos, ...sesgos.neutrales_filas]
      .filter(filtrar)
      .sort((a, b) => {
        const claseDiff = (CLASE_ORDEN[a.clase] ?? 9) - (CLASE_ORDEN[b.clase] ?? 9);
        if (claseDiff) return claseDiff;
        const scoreDiff = Math.abs(b.puntuacion ?? 0) - Math.abs(a.puntuacion ?? 0);
        if (scoreDiff) return scoreDiff;
        return nombreCorto(a.activo, a.nombre).localeCompare(nombreCorto(b.activo, b.nombre), "es");
      });
  }, [sesgos, clase, query, sesgoFiltro]);

  const hayFiltro = Boolean(query.trim()) || clase !== "Todos" || sesgoFiltro !== "Todos";
  const limpiar = () => {
    onQuery("");
    onClase("Todos");
    setSesgoFiltro("Todos");
  };

  return (
    <div className="page">
      <div className="island summary-bar">
        <div className="kpi-inline">
          <button type="button" className={`kpi-item is-filter ${sesgoFiltro === "ALCISTA" ? "is-on" : ""}`} onClick={() => setSesgoFiltro((v) => v === "ALCISTA" ? "Todos" : "ALCISTA")}>
            <span className="caption"><i className="dot-bull" />ALCISTAS</span>
            <b className="kpi tone-text">{sesgos?.alcistas ?? 0}</b>
          </button>
          <button type="button" className={`kpi-item is-filter ${sesgoFiltro === "BAJISTA" ? "is-on" : ""}`} onClick={() => setSesgoFiltro((v) => v === "BAJISTA" ? "Todos" : "BAJISTA")}>
            <span className="caption"><i className="dot-bear" />BAJISTAS</span>
            <b className="kpi tone-text">{sesgos?.bajistas ?? 0}</b>
          </button>
          <button type="button" className={`kpi-item is-filter ${sesgoFiltro === "NEUTRAL" ? "is-on" : ""}`} onClick={() => setSesgoFiltro((v) => v === "NEUTRAL" ? "Todos" : "NEUTRAL")}>
            <span className="caption">NEUTRALES</span>
            <b className="kpi tone-text">{sesgos?.neutrales ?? 0}</b>
          </button>
        </div>
        <div className="summary-filters">
          <span className="count-total">
            {sesgos ? `${sesgos.alcistas + sesgos.bajistas + sesgos.neutrales} sesgos` : ""}
          </span>
          <Dropdown label="Mercados" value={clase} options={MERCADOS} onChange={onClase} testid="dd-mercado-sesgos" />
          <SearchField value={query} onChange={onQuery} compact />
        </div>
      </div>
      <section className="island table-island">
        <div className="table-scroll" ref={scrollRef}>
          {showSkeleton ? <SkeletonTabla rows={12} cols={5} /> : (
            <div className="data-table">
              <div className="data-head sesgos-grid label" aria-hidden>
                <span>Activo</span>
                <span>COT</span>
                <span>Estacionalidad</span>
                <span>Valoración</span>
                <span style={{ textAlign: "right" }}>Sesgo</span>
              </div>
              {filas.length === 0 && hayFiltro ? (
                <EmptyState onClear={limpiar} />
              ) : filas.map((f) => (
                <BiasRow key={`${f.clase}-${f.activo}`} fila={f} onOpen={onOpen} />
              ))}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

function BiasRow({ fila, onOpen }: { fila: FilaSesgo; onOpen: (simbolo: string) => void }) {
  const ticker = tickerCorto(fila.activo);
  const neutral = fila.sesgo === "NEUTRAL";
  return (
    <article className="data-row sesgos-grid" onClick={() => onOpen(fila.activo)}>
      <div className="asset-cell">
        <span className="asset-name">{nombreCorto(fila.activo, fila.nombre)}</span>
        {ticker ? <span className="asset-ticker">{ticker}</span> : null}
        <span className="asset-market">{etiquetaClase(fila.clase)}</span>
      </div>
      <FactorCell valor={frase(factorCot(fila.cot))} />
      <FactorCell valor={frase(factor(fila.estacionalidad))} />
      <FactorCell valor={frase(factor(fila.valoracion))} />
      <div className="bias-cell">
        <span className="caption tone-3">{fila.sesgo === "NEUTRAL" ? motivo(fila.motivo_neutral) : (fila.fuerza ? fuerza(fila.fuerza) : "")}</span>
        {fila.puntuacion != null ? (
          <span className={`num ${neutral ? "is-neutral" : ""}`}>{fila.puntuacion > 0 ? `+${fila.puntuacion}` : String(fila.puntuacion)}</span>
        ) : null}
        <span className={`body-strong dir-inline ${fila.sesgo === "ALCISTA" ? "is-bull" : fila.sesgo === "BAJISTA" ? "is-bear" : "tone-2"}`}>
          {!neutral ? <i className={fila.sesgo === "ALCISTA" ? "dot-bull" : "dot-bear"} /> : null}
          {etiquetaDir(fila.sesgo)}
        </span>
      </div>
    </article>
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
