import type { Vista } from "../types";
import { Skeleton } from "./Skeleton";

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
  demo: boolean;
}

export default function TopBar({ vista, onVista, salud, saludLista, demo }: Props) {
  const tono = !salud.ok ? "is-down" : salud.alDia ? "is-ok" : "is-warn";
  const texto = salud.ok && salud.alDia
    ? "Datos al día"
    : salud.ok
      ? "Hay datos pendientes"
      : (salud.motivo ?? "API no disponible");
  const detalle = salud.pendiente
    || (salud.ok && !salud.alDia
      ? `Precios hasta ${salud.precios ?? "sin fecha"}. COT ${salud.cot ?? "sin fecha"}.`
      : null);

  return (
    <header className="island topbar">
      <div className="wordmark">
        <span className="wordmark-mark" aria-hidden />
        <span className="wordmark-text">ATLAS</span>
        <span className="wordmark-div" aria-hidden />
      </div>
      <nav className="nav">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            className={`nav-tab nav-btn ${vista === tab.id ? "is-active activo" : ""}`}
            onClick={() => onVista(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </nav>
      {demo || !saludLista ? (
        <div className="status-line">
          <Skeleton w={88} h={13} />
          <Skeleton w={92} h={12} />
        </div>
      ) : (
        <div className="status-line">
          <span className={`status-dot ${tono}`} aria-hidden />
          {salud.ok && !salud.alDia && detalle ? (
            <span className="status-tip" tabIndex={0}>
              <span className="status-text">{texto}</span>
              <span className="status-pop" role="tooltip">{detalle}</span>
            </span>
          ) : (
            <span className="status-text">{texto}</span>
          )}
          {salud.cot ? (
            <>
              <span className="status-sep" aria-hidden />
              <span className="status-date">COT {salud.cot}</span>
            </>
          ) : null}
        </div>
      )}
    </header>
  );
}
