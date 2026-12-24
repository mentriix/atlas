import Dropdown from "../../ui/Dropdown";
import SearchField from "../../ui/SearchField";
import { SkeletonTabla } from "../../ui/Skeleton";
import { useSnapRows } from "../../hooks/useSnapRows";
import {
  claseTono,
  etiquetaClase,
  etiquetaDir,
  etiquetaGrupo,
  factorCorto,
  frase,
  nombreCorto,
  tonoFactor,
} from "../../traducir";
import type { Clase, FilaSesgo } from "../../types";
import { MERCADOS } from "../Setups/TimeframeBar";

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
  const filas = universo.filter((u) =>
    (clase === "Todos" || u.clase === clase)
    && (grupo === "Todos" || u.grupo === grupo)
    && (!query
      || u.simbolo.toUpperCase().includes(query.toUpperCase())
      || u.nombre.toUpperCase().includes(query.toUpperCase())
      || nombreCorto(u.simbolo, u.nombre).toUpperCase().includes(query.toUpperCase())),
  );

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
              {filas.map((u) => {
                const s = sesgoPorActivo.get(u.simbolo);
                const rail = s?.sesgo === "ALCISTA" ? "is-bull" : s?.sesgo === "BAJISTA" ? "is-bear" : "";
                const dirClass = s?.sesgo === "ALCISTA" ? "tone-bull" : s?.sesgo === "BAJISTA" ? "tone-bear" : "tone-2";
                return (
                  <article key={`${u.clase}-${u.simbolo}`} className="data-row activos-grid" onClick={() => onOpen(u.simbolo)}>
                    <div className="asset-cell">
                      <span className={`asset-rail ${rail}`} />
                      <span className="asset-name">{nombreCorto(u.simbolo, u.nombre)}</span>
                      <span className="asset-market">{etiquetaClase(u.clase)}</span>
                    </div>
                    <span className="caption tone-3">{etiquetaGrupo(u.grupo)}</span>
                    <FactorCell valor={frase(factorCorto(s?.cot))} />
                    <FactorCell valor={frase(factorCorto(s?.estacionalidad))} />
                    <FactorCell valor={frase(factorCorto(s?.valoracion))} />
                    <div className="bias-cell">
                      {s?.puntuacion != null ? (
                        <span className="num">{s.puntuacion > 0 ? `+${s.puntuacion}` : String(s.puntuacion)}</span>
                      ) : (
                        <span className="caption tone-3">Sin sesgo</span>
                      )}
                      <span className={`body-strong ${dirClass}`}>{etiquetaDir(s?.sesgo ?? "NEUTRAL")}</span>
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
  return <span className={`factor-cell ${claseTono(tonoFactor(valor))}`}>{valor}</span>;
}
