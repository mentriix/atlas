import { precio, rr } from "../../traducir";
import type { Setup } from "../../types";

interface Props {
  setup: Setup | null;
}

export default function TradePlan({ setup }: Props) {
  const vacio = !setup;
  return (
    <div className={`trade-plan ${vacio ? "is-empty" : ""}`}>
      <div className="trade-cell">
        <span className="label">Entrada</span>
        <b className={`price-lg ${vacio ? "tone-empty" : "tone-accent"}`}>{setup ? precio(setup.entrada) : "—"}</b>
      </div>
      <div className="trade-cell">
        <span className="label">SL</span>
        <b className={`price-lg ${vacio ? "tone-empty" : "tone-bear"}`}>{setup ? precio(setup.stop) : "—"}</b>
      </div>
      <div className="trade-cell">
        <span className="label">TP</span>
        <b className={`price-lg ${vacio ? "tone-empty" : "tone-bull"}`}>{setup ? precio(setup.objetivo) : "—"}</b>
      </div>
      <div className="trade-cell">
        <span className="label">R:R</span>
        <b className={`price-lg ${vacio ? "tone-empty" : "tone-accent"}`}>{setup ? rr(setup.rr) : "—"}</b>
      </div>
    </div>
  );
}
