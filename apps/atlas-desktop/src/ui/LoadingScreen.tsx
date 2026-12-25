import { useEffect, useState } from "react";
import atlasLogo3d from "../assets/atlas-logo-3d.png";

export interface CargaEstado {
  fase: 1 | 2 | 3 | 4;
  progreso: number;
  inicio: number;
}

const TEXTOS: Record<CargaEstado["fase"], string> = {
  1: "Iniciando motor local ATLAS...",
  2: "Cargando sesgos de mercado (COT y valoración)...",
  3: "Escaneando zonas de Oferta y Demanda y setups...",
  4: "Preparando gráficos y niveles...",
};

const TECHOS: Record<CargaEstado["fase"], number> = {
  1: 20,
  2: 55,
  3: 90,
  4: 99,
};

export function progresoAsintotico(fase: CargaEstado["fase"], base: number, desde: number): number {
  const techo = TECHOS[fase];
  const t = 1 - Math.exp(-(Date.now() - desde) / 3800);
  return Math.min(techo - 0.4, base + (techo - base) * t);
}

export default function LoadingScreen({ carga }: { carga: CargaEstado }) {
  const [, setTick] = useState(0);
  useEffect(() => {
    const id = window.setInterval(() => setTick((n) => n + 1), 200);
    return () => window.clearInterval(id);
  }, []);
  const pct = Math.max(0, Math.min(100, Math.round(carga.progreso)));
  const segundos = Math.max(0, Math.floor((Date.now() - carga.inicio) / 1000));
  return (
    <div className="loading-screen" data-testid="loading-screen">
      <img className="loading-logo" src={atlasLogo3d} width={88} height={88} alt="" />
      <p className="loading-status">{TEXTOS[carga.fase]}</p>
      <div
        className="loading-track"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={pct}
        aria-label={TEXTOS[carga.fase]}
      >
        <div className="loading-fill" style={{ width: `${pct}%` }}>
          <span className="loading-sheen" />
        </div>
      </div>
      <div className="loading-meta">
        <span className="num">{pct}%</span>
        <span className="num">{segundos} s</span>
      </div>
    </div>
  );
}
