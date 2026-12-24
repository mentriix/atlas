import Dropdown from "../../ui/Dropdown";
import SearchField from "../../ui/SearchField";
import { SkeletonTabla } from "../../ui/Skeleton";
import { useSnapRows } from "../../hooks/useSnapRows";
import {
  claseTono,
  etiquetaClase,
  etiquetaDir,
  factor,
  frase,
  fuerza,
  motivo,
  nombreCorto,
  tonoFactor,
} from "../../traducir";
import type { FilaSesgo } from "../../types";
import { MERCADOS } from "../Setups/TimeframeBar";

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
  const showSkeleton = demo || loading || !sesgos;
  const scrollRef = useSnapRows(!showSkeleton, ".data-row");
  const filtrar = (f: FilaSesgo) =>
    (clase === "Todos" || f.clase === clase)
    && (!query
      || f.activo.toUpperCase().includes(query.toUpperCase())
      || (f.nombre ?? "").toUpperCase().includes(query.toUpperCase())
      || nombreCorto(f.activo, f.nombre).toUpperCase().includes(query.toUpperCase()));

  return (
    <div className="page">
      <div className="island summary-bar">
        <div className="kpi-inline">
          <div className="kpi-item">
            <span className="caption">ALCISTAS</span>
            <b className="kpi tone-bull">{sesgos?.alcistas ?? 0}</b>
          </div>
          <div className="kpi-item">
            <span className="caption">BAJISTAS</span>
            <b className="kpi tone-bear">{sesgos?.bajistas ?? 0}</b>
          </div>
          <div className="kpi-item">
            <span className="caption">NEUTRALES</span>
            <b className="kpi tone-text">{sesgos?.neutrales ?? 0}</b>
          </div>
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
              {sesgos.activos.filter(filtrar).map((f) => (
                <BiasRow key={`${f.clase}-${f.activo}`} fila={f} onOpen={onOpen} />
              ))}
              {sesgos.neutrales_filas.filter(filtrar).map((f) => (
                <BiasRow key={`${f.clase}-${f.activo}-n`} fila={f} onOpen={onOpen} />
              ))}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

function BiasRow({ fila, onOpen }: { fila: FilaSesgo; onOpen: (simbolo: string) => void }) {
  const rail = fila.sesgo === "ALCISTA" ? "is-bull" : fila.sesgo === "BAJISTA" ? "is-bear" : "";
  const dirClass = fila.sesgo === "ALCISTA" ? "tone-bull" : fila.sesgo === "BAJISTA" ? "tone-bear" : "tone-2";
  return (
    <article className="data-row sesgos-grid" onClick={() => onOpen(fila.activo)}>
      <div className="asset-cell">
        <span className={`asset-rail ${rail}`} />
        <span className="asset-name">{nombreCorto(fila.activo, fila.nombre)}</span>
        <span className="asset-market">{etiquetaClase(fila.clase)}</span>
      </div>
      <FactorCell valor={frase(factor(fila.cot))} />
      <FactorCell valor={frase(factor(fila.estacionalidad))} />
      <FactorCell valor={frase(factor(fila.valoracion))} />
      <div className="bias-cell">
        <span className="caption tone-3">{fila.sesgo === "NEUTRAL" ? motivo(fila.motivo_neutral) : (fila.fuerza ? fuerza(fila.fuerza) : "")}</span>
        {fila.puntuacion != null ? (
          <span className="num">{fila.puntuacion > 0 ? `+${fila.puntuacion}` : String(fila.puntuacion)}</span>
        ) : null}
        <span className={`body-strong ${dirClass}`}>{etiquetaDir(fila.sesgo)}</span>
      </div>
    </article>
  );
}

function FactorCell({ valor }: { valor: string }) {
  return <span className={`factor-cell ${claseTono(tonoFactor(valor))}`}>{valor}</span>;
}
