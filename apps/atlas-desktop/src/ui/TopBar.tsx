import AtlasLogo from "./AtlasLogo";
import type { Vista } from "../types";

const TABS: Array<{ id: Vista; label: string }> = [
  { id: "setups", label: "Setups" },
  { id: "sesgos", label: "Sesgos" },
  { id: "activos", label: "Activos" },
  { id: "avanzado", label: "Avanzado" },
];

interface SaludVista {
  ok: boolean;
  alDia: boolean;
  cot?: string | null;
  precios?: string | null;
  motivo?: string | null;
  pendiente?: string | null;
}

interface Props {
  vista: Vista;
  onVista: (vista: Vista) => void;
  salud: SaludVista;
  saludLista: boolean;
  actualizando: boolean;
  cargandoFondo: boolean;
  demo: boolean;
}

export default function TopBar({ vista, onVista, salud, saludLista, actualizando, cargandoFondo, demo }: Props) {
  const tono = actualizando ? "is-busy" : !salud.ok ? "is-down" : salud.alDia ? "is-ok" : "is-warn";
  const texto = actualizando
    ? "Actualizando"
    : salud.ok && salud.alDia
      ? "Datos al día"
      : salud.ok
        ? "Hay datos pendientes"
        : (salud.motivo ?? "API no disponible");
  const detalle = salud.pendiente
    || (salud.ok && !salud.alDia
      ? `Precios hasta ${salud.precios ?? "sin fecha"}. COT ${salud.cot ?? "sin fecha"}.`
      : salud.motivo)
    || "Estado de sincronización de COT y precios.";

  return (
    <header className="topbar">
      <div className="wordmark">
        <AtlasLogo />
        <span className="wordmark-text">ATLAS</span>
      </div>
      <nav className="nav">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            className={`nav-tab ${vista === tab.id ? "is-active" : ""}`}
            onClick={() => onVista(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </nav>
      {demo || !saludLista ? (
        <div className="status-line">
          <span className="status-text">Cargando</span>
        </div>
      ) : (
        <div className="status-line">
          <span className={`status-dot ${tono}`} aria-hidden />
          <span className="status-tip" tabIndex={0}>
            <span className="status-text">{texto}</span>
            <span className="status-pop" role="tooltip">{detalle}</span>
          </span>
          {salud.cot ? <span className="status-date num">COT {salud.cot}</span> : null}
        </div>
      )}
      {cargandoFondo ? <div className="topbar-progress" aria-hidden><span /></div> : null}
    </header>
  );
}
