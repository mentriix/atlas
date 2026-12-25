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
        <span className="label"><i className="dot-entry" />Entrada</span>
        <b className={`price-lg num ${vacio ? "tone-empty" : ""}`}>{setup ? precio(setup.entrada) : "—"}</b>
      </div>
      <div className="trade-cell">
        <span className="label"><i className="dot-bear" />SL</span>
        <b className={`price-lg num ${vacio ? "tone-empty" : ""}`}>{setup ? precio(setup.stop) : "—"}</b>
      </div>
      <div className="trade-cell">
        <span className="label"><i className="dot-bull" />TP</span>
        <b className={`price-lg num ${vacio ? "tone-empty" : ""}`}>{setup ? precio(setup.objetivo) : "—"}</b>
      </div>
      <div className="trade-cell is-rr">
        <span className="label"><i className="dot-rr" />R:R</span>
        <b className={`price-lg num ${vacio ? "tone-empty" : ""}`}>{setup ? rr(setup.rr) : "—"}</b>
      </div>
    </div>
  );
}
