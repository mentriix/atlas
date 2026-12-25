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
        <b className={`price-lg num ${vacio ? "tone-empty" : ""}`}>{setup ? precio(setup.entrada) : "—"}</b>
      </div>
      <div className="trade-cell">
        <span className="label is-sl">Stop loss</span>
        <b className={`price-lg num ${vacio ? "tone-empty" : ""}`}>{setup ? precio(setup.stop) : "—"}</b>
      </div>
      <div className="trade-cell">
        <span className="label is-tp">Take profit</span>
        <b className={`price-lg num ${vacio ? "tone-empty" : ""}`}>{setup ? precio(setup.objetivo) : "—"}</b>
      </div>
      <div className="trade-cell is-rr">
        <span className="label is-rr">R:R</span>
        <b className={`price-lg num ${vacio ? "tone-empty" : ""}`}>{setup ? rr(setup.rr) : "—"}</b>
      </div>
    </div>
  );
}
