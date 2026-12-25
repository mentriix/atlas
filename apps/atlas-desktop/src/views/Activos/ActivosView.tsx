import { useMemo, useState } from "react";
import DataTable from "../../ui/DataTable";
import Dropdown from "../../ui/Dropdown";
import EmptyState from "../../ui/EmptyState";
import SearchField from "../../ui/SearchField";
import LoadingScreen, { type CargaEstado } from "../../ui/LoadingScreen";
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

const COLUMNAS = [
  { id: "activo", label: "Activo" },
  { id: "grupo", label: "Grupo" },
  { id: "cot", label: "COT" },
  { id: "estacionalidad", label: "Estacionalidad" },
  { id: "valoracion", label: "Valoración" },
  { id: "sesgo", label: "Sesgo", align: "right" as const },
];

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
  carga: CargaEstado;
  onClase: (clase: string) => void;
  onGrupo: (grupo: string) => void;
  onQuery: (value: string) => void;
  onOpen: (simbolo: string) => void;
}

export default function ActivosView({
  universo, sesgoPorActivo, grupos, clase, grupo, query, loading, demo, carga,
  onClase, onGrupo, onQuery, onOpen,
}: Props) {
  const [sortId, setSortId] = useState("activo");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");
  const showCarga = demo || (loading && universo.length === 0);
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
      const dir = sortDir === "asc" ? 1 : -1;
      if (sortId === "grupo") return dir * a.grupo.localeCompare(b.grupo, "es");
      const claseDiff = (CLASE_ORDEN[a.clase] ?? 9) - (CLASE_ORDEN[b.clase] ?? 9);
      if (claseDiff && sortId === "activo") return claseDiff;
      return dir * nombreCorto(a.simbolo, a.nombre).localeCompare(nombreCorto(b.simbolo, b.nombre), "es");
    }), [universo, clase, grupo, query, sortId, sortDir]);

  const hayFiltro = Boolean(query.trim()) || clase !== "Todos" || grupo !== "Todos";
  const limpiar = () => {
    onQuery("");
    onClase("Todos");
    onGrupo("Todos");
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
          <h1 className="view-title">Universo de activos</h1>
          <span className="page-head-meta count-total">{universo.length} activos</span>
        </div>
        <div className="page-tools">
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
      </div>
      <section className="panel table-island">
        <div className="table-scroll">
          {showCarga ? <LoadingScreen carga={carga} /> : (
            <DataTable
              columns={COLUMNAS}
              rows={filas}
              gridClass="activos-grid"
              rowKey={(u) => `${u.clase}-${u.simbolo}`}
              sortId={sortId}
              sortDir={sortDir}
              onSort={onSort}
              empty={hayFiltro ? <EmptyState title="No se encontraron activos" onClear={limpiar} /> : <div className="empty">No hay activos en el universo.</div>}
              renderRow={(u) => {
                const s = sesgoPorActivo.get(u.simbolo);
                const ticker = tickerCorto(u.simbolo);
                const sesgo = s?.sesgo ?? "NEUTRAL";
                return (
                  <article className="data-row activos-grid" onClick={() => onOpen(u.simbolo)}>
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
                        <span className="num">{s.puntuacion > 0 ? `+${s.puntuacion}` : String(s.puntuacion)}</span>
                      ) : (
                        <span className="caption tone-4">Sin sesgo</span>
                      )}
                      <span className={`dir-inline ${sesgo === "ALCISTA" ? "is-bull" : sesgo === "BAJISTA" ? "is-bear" : "tone-2"}`}>
                        {etiquetaDir(sesgo)}
                      </span>
                    </div>
                  </article>
                );
              }}
            />
          )}
        </div>
      </section>
    </div>
  );
}

function FactorCell({ valor }: { valor: string }) {
  const tono = tonoFactor(valor);
  const mute = tono === "mute" || tono === "flat";
  return <span className={`factor-cell ${mute ? "tone-4" : "tone-2"}`}>{valor}</span>;
}
