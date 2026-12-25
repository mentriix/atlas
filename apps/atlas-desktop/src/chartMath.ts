import type { Marco, Vela } from "./types";

const INTRADIA = new Set<Marco>(["4H", "1H", "30m", "10m", "5m"]);

export function esMarcoIntradia(marco: string): boolean {
  return INTRADIA.has(marco as Marco);
}

export function aUnixSegundos(valor: unknown): number | null {
  if (typeof valor === "number" && Number.isFinite(valor)) {
    if (valor > 1e12) return Math.floor(valor / 1000);
    if (valor > 0) return Math.floor(valor);
    return null;
  }
  if (typeof valor === "string" && valor.trim()) {
    const texto = valor.trim();
    if (/^\d+(\.\d+)?$/.test(texto)) return aUnixSegundos(Number(texto));
    const ms = Date.parse(texto.length === 10 ? `${texto}T00:00:00Z` : texto);
    if (Number.isFinite(ms)) return Math.floor(ms / 1000);
  }
  return null;
}

function numeroFinito(valor: unknown): number | null {
  const n = typeof valor === "number" ? valor : typeof valor === "string" ? Number(valor) : NaN;
  return Number.isFinite(n) ? n : null;
}

export function normalizarVelas(velas: Array<Partial<Vela> | null | undefined> | null | undefined): Vela[] {
  if (!velas?.length) return [];
  const porTiempo = new Map<number, Vela>();
  for (const cruda of velas) {
    if (!cruda) continue;
    const time = aUnixSegundos(cruda.time ?? cruda.tiempo);
    const open = numeroFinito(cruda.open);
    const high = numeroFinito(cruda.high);
    const low = numeroFinito(cruda.low);
    const close = numeroFinito(cruda.close);
    if (time == null || open == null || high == null || low == null || close == null) continue;
    porTiempo.set(time, {
      time,
      tiempo: typeof cruda.tiempo === "string" && cruda.tiempo ? cruda.tiempo : new Date(time * 1000).toISOString(),
      open,
      high,
      low,
      close,
    });
  }
  return [...porTiempo.values()].sort((a, b) => a.time - b.time);
}

export function mensajeSinVelas(marco: string): string {
  return `Sin velas locales disponibles en ${marco} para este activo`;
}

export function indiceBarraHasta(velas: Array<{ time: number }>, unix: number): number {
  let lo = 0;
  let hi = velas.length - 1;
  let hallado = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (velas[mid].time <= unix) {
      hallado = mid;
      lo = mid + 1;
    } else {
      hi = mid - 1;
    }
  }
  return hallado;
}

export function clampXInicio(opts: {
  unixInicio: number;
  velas: Array<{ time: number }>;
  timeToCoordinate: (time: number) => number | null;
  visibleFrom?: number | null;
  visibleTo?: number | null;
  plotWidth: number;
}): number | null {
  const { unixInicio, velas, timeToCoordinate, visibleFrom, visibleTo, plotWidth } = opts;
  if (!velas.length) return 0;
  const directo = timeToCoordinate(unixInicio);
  if (directo != null && Number.isFinite(directo)) {
    if (directo > plotWidth) return null;
    return Math.max(0, directo);
  }
  const idx = indiceBarraHasta(velas, unixInicio);
  if (idx < 0) return 0;
  if (visibleTo != null && idx > visibleTo + 1) return null;
  const xBarra = timeToCoordinate(velas[idx].time);
  if (xBarra != null && Number.isFinite(xBarra)) {
    if (xBarra > plotWidth) return null;
    return Math.max(0, xBarra);
  }
  if (visibleFrom != null && idx < visibleFrom) return 0;
  if (unixInicio <= velas[0].time) return 0;
  return 0;
}
