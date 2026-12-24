import { etiquetaGrupo } from "../../traducir";
import type { Clase } from "../../types";

const GRUPOS_ORDEN = ["divisas", "agricolas", "cripto", "indices", "energia", "metales", "bonos", "acciones"];

interface Props {
  salud: {
    ok: boolean;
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

  return (
    <div className="page">
      <div className="island adv-status">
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
          <button type="button" className="btn-secondary" onClick={onRefresh} disabled={demo}>
            Actualizar datos
          </button>
        </div>
      </div>
      <div className="adv-grid">
        <section className="island adv-panel">
          <h2>Cobertura</h2>
          {cobertura.map((fila) => (
            <div className="cover-row" key={fila.label}>
              <div className="plain-row">
                <span>{fila.label}</span>
                <b className="num">{fila.n}</b>
              </div>
              <div className="cover-track">
                <div
                  className="cover-fill"
                  style={{ width: fila.n > 0 ? `${Math.max(4, Math.round((fila.n / total) * 100))}%` : "0%" }}
                />
              </div>
            </div>
          ))}
        </section>
        <section className="island adv-panel">
          <h2>Para operar</h2>
          <div className="plain-row"><span>Sesgo alineado</span></div>
          <div className="plain-row"><span>Zona fresca</span></div>
          <div className="plain-row"><span>Calidad A o A+</span></div>
          <div className="plain-row"><span>Margen 1:3</span></div>
          <div className="plain-row"><span>Llegada 1:2</span></div>
          <div className="plain-row"><span>Sin órdenes</span></div>
        </section>
        <section className="island adv-panel">
          <h2>Histórico</h2>
          <div className="plain-row"><span>1W 4D 2D 1D</span><b>Diario</b></div>
          <div className="plain-row"><span>4H 1H</span><b>730 días</b></div>
          <div className="plain-row"><span>30m 10m 5m</span><b>60 días</b></div>
          <div className="plain-row"><span>Intradía</span><b>1H 30m 5m</b></div>
          <div className="method-block">
            <div className="plain-row"><span>Paso 1: Sesgo</span></div>
            <p>COT, estacionalidad y valoración definen si el activo se puede operar.</p>
            <div className="plain-row"><span>Paso 2: Zonas</span></div>
            <p>Solo zonas frescas de demanda u oferta con margen y llegada suficientes.</p>
          </div>
        </section>
        <section className="island adv-panel">
          <h2>Universo por grupo</h2>
          <div className="universe-cols">
            {grupos.map(([nombre, n]) => (
              <div className="plain-row" key={nombre}>
                <span>{etiquetaGrupo(nombre)}</span>
                <b className="num">{n}</b>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}
