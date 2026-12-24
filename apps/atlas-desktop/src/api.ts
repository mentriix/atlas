const BASE = import.meta.env.VITE_API_BASE ?? "";

import type { ChartPayload } from "./types";

async function get<T>(path: string, timeoutMs = 300000): Promise<T> {
  const ctrl = new AbortController();
  const timer = window.setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const r = await fetch(`${BASE}${path}`, { signal: ctrl.signal });
    if (!r.ok) {
      const txt = await r.text();
      throw new Error(txt || `HTTP ${r.status}`);
    }
    return r.json() as Promise<T>;
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") {
      throw new Error("La API no responde");
    }
    throw e;
  } finally {
    window.clearTimeout(timer);
  }
}

export const api = {
  health: () => get<import("./types").Salud>("/api/health", 20000),
  setups: (tf: string, clase: string, direccion: string, q: string) => {
    const p = new URLSearchParams({ tf });
    if (clase && clase !== "Todos") p.set("clase", clase);
    if (direccion && direccion !== "Todos") p.set("direccion", direccion);
    if (q) p.set("q", q);
    return get<{ setups: import("./types").Setup[]; total: number; sin_datos: unknown[]; marco: string }>(
      `/api/setups?${p}`,
    );
  },
  chart: (symbol: string, tf: string) =>
    get<import("./types").ChartPayload>(`/api/chart/${encodeURIComponent(symbol)}?tf=${encodeURIComponent(tf)}`),
  sesgos: () =>
    get<{
      alcistas: number;
      bajistas: number;
      neutrales: number;
      activos: import("./types").FilaSesgo[];
      neutrales_filas: import("./types").FilaSesgo[];
    }>("/api/sesgos"),
  activos: () =>
    get<{
      universo: Array<{ simbolo: string; nombre: string; clase: import("./types").Clase; grupo: string; modo: string }>;
    }>("/api/activos"),
  activo: (symbol: string, tf: string) =>
    get<{
      sesgo: Record<string, unknown>;
      tecnico: { setup: ChartPayload["setup"]; zonas: ChartPayload["zonas"]; paso1: ChartPayload["paso1"] };
      clasificacion: Record<string, unknown>;
    }>(`/api/activo/${encodeURIComponent(symbol)}?tf=${encodeURIComponent(tf)}`),
};
