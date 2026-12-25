import { RefreshCw } from "lucide-react";
import { useState } from "react";
import { etiquetaGrupo } from "../../traducir";
import type { Clase } from "../../types";

const GRUPOS_ORDEN = ["divisas", "agricolas", "cripto", "indices", "energia", "metales", "bonos", "acciones"];

interface Props {
  salud: {
    ok: boolean;
    alDia?: boolean;
    cot?: string | null;
    precios?: string | null;
    motivo?: string | null;
  };
  universoCount: number;
  conteoClase: Map<Clase, number>;
  conteoGrupo: Array<[string, number]>;
  demo: boolean;
  onRefresh: () => void;
}

export default function AvanzadoView({ salud, universoCount, conteoClase, conteoGrupo, demo, onRefresh }: Props) {
  const [estadoBtn, setEstadoBtn] = useState<"reposo" | "cargando" | "exito" | "error">("reposo");
  const total = Math.max(universoCount, 1);
  const cobertura = [
    { label: "Futuros", n: conteoClase.get("FUT") ?? 0 },
    { label: "Hyperliquid", n: conteoClase.get("HL") ?? 0 },
    { label: "Cruces", n: conteoClase.get("CRZ") ?? 0 },
    { label: "CFD", n: conteoClase.get("CFD") ?? 0 },
    { label: "Sin COT", n: conteoClase.get("S/COT") ?? 0 },
  ];
  const grupos = GRUPOS_ORDEN.map((g) => {
    const hit = conteoGrupo.find(([nombre]) => nombre === g);
    return [g, hit?.[1] ?? 0] as [string, number];
  });
  const maxGrupo = Math.max(...grupos.map(([, n]) => n), 1);

  const refrescar = () => {
    if (demo) return;
    setEstadoBtn("cargando");
    try {
      onRefresh();
      window.setTimeout(() => setEstadoBtn(salud.ok ? "exito" : "error"), 700);
      window.setTimeout(() => setEstadoBtn("reposo"), 2200);
    } catch {
      setEstadoBtn("error");
    }
  };

  const btnClass = `btn-primary btn-refresh ${estadoBtn === "cargando" ? "is-loading" : ""} ${estadoBtn === "exito" ? "is-ok" : ""} ${estadoBtn === "error" ? "is-error" : ""}`;

  return (
    <div className="page adv-page">
      <div className="page-head">
        <div className="page-head-copy">
          <h1 className="view-title">Avanzado</h1>
          <span className="page-head-meta">Centro de control técnico</span>
        </div>
      </div>
      <div className="adv-status">
        <div className="adv-cell">
          <span className="label">API</span>
          <b className={salud.ok ? "tone-bull" : "tone-bear"}>{salud.ok ? "Conectada" : (salud.motivo ?? "Sin conexión")}</b>
        </div>
        <div className="adv-cell">
          <span className="label">COT</span>
          <b className="num">{salud.cot ?? "Sin datos"}</b>
        </div>
        <div className="adv-cell">
          <span className="label">Precios</span>
          <b className="num">{salud.precios ?? "Caché local"}</b>
        </div>
        <div className="adv-cell">
          <span className="label">Activos</span>
          <b className="num">{universoCount || "Sin dato"}</b>
        </div>
        <div className="adv-action">
          <button type="button" className={btnClass} onClick={refrescar} disabled={demo || estadoBtn === "cargando"}>
            <RefreshCw size={14} strokeWidth={1.6} />
            {estadoBtn === "cargando" ? "Actualizando" : estadoBtn === "exito" ? "Actualizado" : estadoBtn === "error" ? "Error" : "Actualizar datos"}
          </button>
        </div>
      </div>
      <div className="adv-grid">
        <section className="adv-panel">
          <h2 className="section-title">Cobertura por mercado</h2>
          {cobertura.map((fila) => (
            <div className="cover-row" key={fila.label}>
              <div className="plain-row">
                <span>{fila.label}</span>
                <b className="num">{fila.n}</b>
              </div>
              <div className="cover-track">
                <div className="cover-fill" style={{ width: fila.n > 0 ? `${Math.max(4, Math.round((fila.n / total) * 100))}%` : "0%" }} />
              </div>
            </div>
          ))}
        </section>
        <section className="adv-panel">
          <h2 className="section-title">Universo por grupo</h2>
          <div className="universe-cols">
            {grupos.map(([nombre, n]) => (
              <div className="universe-item" key={nombre}>
                <div className="plain-row">
                  <span>{etiquetaGrupo(nombre)}</span>
                  <b className="num">{n}</b>
                </div>
                <div className="cover-track">
                  <div className="cover-fill" style={{ width: `${Math.round((n / maxGrupo) * 100)}%` }} />
                </div>
              </div>
            ))}
          </div>
        </section>
        <section className="adv-panel">
          <h2 className="section-title">Histórico y sincronización</h2>
          <div className="plain-row"><span>1W 4D 2D 1D</span><b>Diario</b></div>
          <div className="plain-row"><span>4H 1H</span><b>730 días</b></div>
          <div className="plain-row"><span>30m 10m 5m</span><b>60 días</b></div>
          <div className="plain-row"><span>Estado</span><b>{salud.alDia ? "Al día" : "Pendiente"}</b></div>
          <div className="plain-row"><span>Último COT</span><b className="num">{salud.cot ?? "Sin dato"}</b></div>
          <div className="plain-row"><span>Último precio</span><b className="num">{salud.precios ?? "Sin dato"}</b></div>
        </section>
      </div>
      <div className="adv-method-row">
        <section className="adv-panel">
          <h2 className="section-title"><span className="step-kicker">01</span>Paso 1: Sesgo</h2>
          <p className="method-copy">COT, estacionalidad y valoración definen si el activo se puede operar.</p>
          <div className="plain-row"><span>COT</span><b>Extremo válido</b></div>
          <div className="plain-row"><span>Estacionalidad</span><b>Confluencia, no decide sola</b></div>
          <div className="plain-row"><span>Valoración</span><b>Umbral ±75</b></div>
          <div className="plain-row"><span>Flujo</span><b>Futuros primero</b></div>
          <div className="plain-row"><span>Umbral sesgo</span><b>Puntuación ≥ ±2</b></div>
          <div className="plain-row"><span>Índices</span><b>Valoración frente a bonos</b></div>
        </section>
        <section className="adv-panel">
          <h2 className="section-title"><span className="step-kicker">02</span>Paso 2: Zonas</h2>
          <p className="method-copy">Solo zonas frescas de demanda u oferta con margen y llegada suficientes.</p>
          <div className="plain-row"><span>Cobertura HTF</span><b>Dentro de zona HTF</b></div>
          <div className="plain-row"><span>Frescura</span><b>Sin toques</b></div>
          <div className="plain-row"><span>Margen mín. al pico</span><b className="num">1:3</b></div>
          <div className="plain-row"><span>Llegada mínima</span><b className="num">1:2</b></div>
          <div className="plain-row"><span>SL distal ± 33%</span><b>Colchón de zona</b></div>
          <div className="plain-row"><span>Calidad</span><b>A / A+</b></div>
        </section>
      </div>
    </div>
  );
}
