import { precio, rr } from "../../traducir";
import type { Setup } from "../../types";

interface Props {
  setup: Setup | null;
}

export default function TradePlan({ setup }: Props) {
  return (
    <div className="trade-plan">
      <div className="trade-cell">
        <span className="label">Entrada</span>
        <b className="price-lg tone-accent">{setup ? precio(setup.entrada) : "Sin dato"}</b>
      </div>
      <div className="trade-cell">
        <span className="label">SL</span>
        <b className="price-lg tone-bear">{setup ? precio(setup.stop) : "Sin dato"}</b>
      </div>
      <div className="trade-cell">
        <span className="label">TP</span>
        <b className="price-lg tone-bull">{setup ? precio(setup.objetivo) : "Sin dato"}</b>
      </div>
      <div className="trade-cell">
        <span className="label">R:R</span>
        <b className="price-lg tone-accent">{setup ? rr(setup.rr) : "Sin dato"}</b>
      </div>
    </div>
  );
}
