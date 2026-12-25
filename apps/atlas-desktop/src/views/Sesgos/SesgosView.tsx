import { useMemo, useState } from "react";
import DataTable from "../../ui/DataTable";
import Dropdown from "../../ui/Dropdown";
import EmptyState from "../../ui/EmptyState";
import SearchField from "../../ui/SearchField";
import LoadingScreen, { type CargaEstado } from "../../ui/LoadingScreen";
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

const COLUMNAS = [
  { id: "activo", label: "Activo" },
  { id: "cot", label: "COT" },
  { id: "estacionalidad", label: "Estacionalidad" },
  { id: "valoracion", label: "Valoración" },
  { id: "sesgo", label: "Sesgo", align: "right" as const },
];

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
  carga: CargaEstado;
  onClase: (clase: string) => void;
  onQuery: (value: string) => void;
  onOpen: (simbolo: string) => void;
}

export default function SesgosView({ sesgos, clase, query, demo, carga, onClase, onQuery, onOpen }: Props) {
  const [sesgoFiltro, setSesgoFiltro] = useState<"Todos" | "ALCISTA" | "BAJISTA" | "NEUTRAL">("Todos");
  const [sortId, setSortId] = useState("activo");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");
  const showCarga = demo || !sesgos;
  const filtrar = (f: FilaSesgo) =>
    (clase === "Todos" || f.clase === clase)
    && (sesgoFiltro === "Todos" || f.sesgo === sesgoFiltro)
    && (!query
      || f.activo.toUpperCase().includes(query.toUpperCase())
      || (f.nombre ?? "").toUpperCase().includes(query.toUpperCase())
      || nombreCorto(f.activo, f.nombre).toUpperCase().includes(query.toUpperCase()));

  const filas = useMemo(() => {
    if (!sesgos) return [];
    const base = [...sesgos.activos, ...sesgos.neutrales_filas].filter(filtrar);
    return base.sort((a, b) => {
      const dir = sortDir === "asc" ? 1 : -1;
      if (sortId === "sesgo") return dir * a.sesgo.localeCompare(b.sesgo);
      if (sortId === "cot") return dir * String(a.cot ?? "").localeCompare(String(b.cot ?? ""));
        const claseDiff = (CLASE_ORDEN[a.clase] ?? 9) - (CLASE_ORDEN[b.clase] ?? 9);
      if (claseDiff && sortId === "activo") return claseDiff;
      if (sortId === "activo") {
        const scoreDiff = Math.abs(b.puntuacion ?? 0) - Math.abs(a.puntuacion ?? 0);
        if (scoreDiff) return scoreDiff;
      }
      return dir * nombreCorto(a.activo, a.nombre).localeCompare(nombreCorto(b.activo, b.nombre), "es");
    });
  }, [sesgos, clase, query, sesgoFiltro, sortId, sortDir]);

  const total = (sesgos?.alcistas ?? 0) + (sesgos?.bajistas ?? 0) + (sesgos?.neutrales ?? 0);
  const hayFiltro = Boolean(query.trim()) || clase !== "Todos" || sesgoFiltro !== "Todos";
  const limpiar = () => {
    onQuery("");
    onClase("Todos");
    setSesgoFiltro("Todos");
  };

  const onSort = (id: string) => {
    if (sortId === id) setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    else {
      setSortId(id);
      setSortDir("asc");
    }
  };

  return (
    <div className="page">
      <div className="page-head">
        <div className="page-head-copy">
          <h1 className="view-title">Sesgos de mercado</h1>
          <span className="page-head-meta">{sesgos ? `${total} activos` : ""}</span>
        </div>
        <div className="page-tools">
          <Dropdown
            label="Sesgo"
            value={sesgoFiltro === "Todos" ? "Todos" : sesgoFiltro === "ALCISTA" ? "Alcista" : sesgoFiltro === "BAJISTA" ? "Bajista" : "Neutral"}
            options={[
              { id: "Todos", label: "Todos" },
              { id: "Alcista", label: "Alcista" },
              { id: "Bajista", label: "Bajista" },
              { id: "Neutral", label: "Neutral" },
            ]}
            onChange={(id) => setSesgoFiltro(id === "Alcista" ? "ALCISTA" : id === "Bajista" ? "BAJISTA" : id === "Neutral" ? "NEUTRAL" : "Todos")}
            testid="dd-sesgo-sesgos"
          />
          <Dropdown label="Mercados" value={clase} options={MERCADOS} onChange={onClase} testid="dd-mercado-sesgos" />
          <SearchField value={query} onChange={onQuery} compact />
        </div>
      </div>
      <div className="summary-band">
        <div className="kpi-inline">
          <button type="button" className="kpi-item" onClick={() => setSesgoFiltro((v) => v === "ALCISTA" ? "Todos" : "ALCISTA")}>
            <span className="caption">Alcistas</span>
            <b className="kpi tone-bull num">{sesgos?.alcistas ?? 0}</b>
          </button>
          <button type="button" className="kpi-item" onClick={() => setSesgoFiltro((v) => v === "BAJISTA" ? "Todos" : "BAJISTA")}>
            <span className="caption">Bajistas</span>
            <b className="kpi tone-bear num">{sesgos?.bajistas ?? 0}</b>
          </button>
          <button type="button" className="kpi-item" onClick={() => setSesgoFiltro((v) => v === "NEUTRAL" ? "Todos" : "NEUTRAL")}>
            <span className="caption">Neutrales</span>
            <b className="kpi num">{sesgos?.neutrales ?? 0}</b>
          </button>
        </div>
        <div className="bias-bar" aria-hidden>
          <span className="is-bull" style={{ width: `${total ? ((sesgos?.alcistas ?? 0) / total) * 100 : 0}%` }} />
          <span className="is-bear" style={{ width: `${total ? ((sesgos?.bajistas ?? 0) / total) * 100 : 0}%` }} />
          <span className="is-flat" style={{ width: `${total ? ((sesgos?.neutrales ?? 0) / total) * 100 : 0}%` }} />
        </div>
      </div>
      <section className="panel table-island">
        <div className="table-scroll">
          {showCarga ? <LoadingScreen carga={carga} /> : (
            <DataTable
              columns={COLUMNAS}
              rows={filas}
              gridClass="sesgos-grid"
              rowKey={(f) => `${f.clase}-${f.activo}`}
              sortId={sortId}
              sortDir={sortDir}
              onSort={onSort}
              empty={hayFiltro ? <EmptyState title="No se encontraron setups" onClear={limpiar} /> : <div className="empty">No hay sesgos disponibles.</div>}
              renderRow={(f) => <BiasRow fila={f} onOpen={onOpen} />}
            />
          )}
        </div>
      </section>
    </div>
  );
}

function BiasRow({ fila, onOpen }: { fila: FilaSesgo; onOpen: (simbolo: string) => void }) {
  const ticker = tickerCorto(fila.activo);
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
          <span className="num">{fila.puntuacion > 0 ? `+${fila.puntuacion}` : String(fila.puntuacion)}</span>
        ) : null}
        <span className={`dir-inline ${fila.sesgo === "ALCISTA" ? "is-bull" : fila.sesgo === "BAJISTA" ? "is-bear" : "tone-2"}`}>
          {etiquetaDir(fila.sesgo)}
        </span>
      </div>
    </article>
  );
}

function FactorCell({ valor }: { valor: string }) {
  const tono = tonoFactor(valor);
  const mute = tono === "mute" || tono === "flat";
  return <span className={`factor-cell ${mute ? "tone-4" : "tone-2"}`}>{valor}</span>;
}
