function esTauri(): boolean {
  if (typeof window === "undefined") return false;
  return (
    "__TAURI_INTERNALS__" in window
    || window.location.hostname === "tauri.localhost"
    || window.location.protocol === "tauri:"
  );
}

const BASE = import.meta.env.VITE_API_BASE ?? (esTauri() ? "http://127.0.0.1:8765" : "");

import type { ChartPayload } from "./types";

async function get<T>(path: string, timeoutMs = 300000, signal?: AbortSignal): Promise<T> {
  const ctrl = new AbortController();
  const timer = window.setTimeout(() => ctrl.abort(), timeoutMs);
  const onAbort = () => ctrl.abort();
  signal?.addEventListener("abort", onAbort);
  try {
    const r = await fetch(`${BASE}${path}`, { signal: ctrl.signal });
    if (!r.ok) {
      const txt = await r.text();
      throw new Error(txt || `HTTP ${r.status}`);
    }
    return r.json() as Promise<T>;
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") {
      if (signal?.aborted) throw e;
      throw new Error("La API no responde");
    }
    throw e;
  } finally {
    window.clearTimeout(timer);
    signal?.removeEventListener("abort", onAbort);
  }
}

export const api = {
  health: (signal?: AbortSignal) => get<import("./types").Salud>("/api/health", 20000, signal),
  setups: (tf: string, clase: string, direccion: string, q: string, signal?: AbortSignal) => {
    const p = new URLSearchParams({ tf });
    if (clase && clase !== "Todos") p.set("clase", clase);
    if (direccion && direccion !== "Todos") p.set("direccion", direccion);
    if (q) p.set("q", q);
    return get<{ setups: import("./types").Setup[]; total: number; sin_datos: unknown[]; marco: string }>(
      `/api/setups?${p}`,
      300000,
      signal,
    );
  },
  chart: (symbol: string, tf: string, signal?: AbortSignal) =>
    get<import("./types").ChartPayload>(
      `/api/chart/${encodeURIComponent(symbol)}?tf=${encodeURIComponent(tf)}`,
      300000,
      signal,
    ),
  sesgos: (signal?: AbortSignal) =>
    get<{
      alcistas: number;
      bajistas: number;
      neutrales: number;
      activos: import("./types").FilaSesgo[];
      neutrales_filas: import("./types").FilaSesgo[];
    }>("/api/sesgos", 300000, signal),
  activos: (signal?: AbortSignal) =>
    get<{
      universo: Array<{ simbolo: string; nombre: string; clase: import("./types").Clase; grupo: string; modo: string }>;
    }>("/api/activos", 300000, signal),
  activo: (symbol: string, tf: string, signal?: AbortSignal) =>
    get<{
      sesgo: Record<string, unknown>;
      tecnico: { setup: ChartPayload["setup"]; zonas: ChartPayload["zonas"]; paso1: ChartPayload["paso1"] };
      clasificacion: Record<string, unknown>;
    }>(`/api/activo/${encodeURIComponent(symbol)}?tf=${encodeURIComponent(tf)}`, 300000, signal),
};
