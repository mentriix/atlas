import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import { DEMO_CHARTS, DEMO_SALUD, DEMO_SESGOS, DEMO_SETUPS, DEMO_UNIVERSO, demoMode } from "./demo";
import TopBar from "./ui/TopBar";
import ActivosView from "./views/Activos/ActivosView";
import AvanzadoView from "./views/Avanzado/AvanzadoView";
import SesgosView from "./views/Sesgos/SesgosView";
import SetupsView from "./views/Setups/SetupsView";
import {
  type ChartPayload,
  type Clase,
  type FilaSesgo,
  type Marco,
  type Setup,
  type Vista,
} from "./types";

const DEMO = demoMode();
const LIST_MIN = 280;
const LIST_MAX = 420;
const LIST_DEFAULT = 336;

function esAborto(e: unknown) {
  return e instanceof DOMException && e.name === "AbortError";
}

function esperar(ms: number, signal?: AbortSignal) {
  return new Promise<void>((resolve, reject) => {
    const t = window.setTimeout(() => resolve(), ms);
    signal?.addEventListener("abort", () => {
      window.clearTimeout(t);
      reject(new DOMException("Aborted", "AbortError"));
    }, { once: true });
  });
}

async function reintentar<T>(fn: () => Promise<T>, signal?: AbortSignal, intentos = 16): Promise<T> {
  let ultimo: unknown;
  for (let i = 0; i < intentos; i += 1) {
    try {
      return await fn();
    } catch (e) {
      if (esAborto(e)) throw e;
      ultimo = e;
      if (i < intentos - 1) await esperar(300, signal);
    }
  }
  throw ultimo instanceof Error ? ultimo : new Error("la API no responde");
}

export default function App() {
  const [vista, setVista] = useState<Vista>("setups");
  const [tf, setTf] = useState<Marco>("1D");
  const [clase, setClase] = useState("Todos");
  const [dir, setDir] = useState("Todos");
  const [grupo, setGrupo] = useState("Todos");
  const [q, setQ] = useState(DEMO === "empty" ? "zzzz-sin-resultado" : "");
  const [setups, setSetups] = useState<Setup[]>([]);
  const [sel, setSel] = useState<string | null>(null);
  const [chart, setChart] = useState<ChartPayload | null>(null);
  const [sesgos, setSesgos] = useState<{
    alcistas: number;
    bajistas: number;
    neutrales: number;
    activos: FilaSesgo[];
    neutrales_filas: FilaSesgo[];
  } | null>(null);
  const [universo, setUniverso] = useState<Array<{ simbolo: string; nombre: string; clase: Clase; grupo: string }>>([]);
  const [salud, setSalud] = useState<{
    ok: boolean;
    datos: boolean;
    alDia: boolean;
    cot?: string | null;
    precios?: string | null;
    motivo?: string | null;
    pendiente?: string | null;
  }>({ ok: false, datos: false, alDia: false });
  const [saludLista, setSaludLista] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [cargando, setCargando] = useState(DEMO !== "data" && DEMO !== "empty");
  const [mostrarCarga, setMostrarCarga] = useState(DEMO === "loading");
  const [cargandoSesgos, setCargandoSesgos] = useState(false);
  const [cargandoActivos, setCargandoActivos] = useState(false);
  const [detalle, setDetalle] = useState<string | null>(null);
  const [actualizando, setActualizando] = useState(false);
  const [listWidth, setListWidth] = useState(LIST_DEFAULT);
  const [ultimaSync, setUltimaSync] = useState<string | null>(null);
  const drag = useRef(false);

  useEffect(() => {
    if (!cargando) {
      setMostrarCarga(false);
      return;
    }
    const t = window.setTimeout(() => setMostrarCarga(true), 180);
    return () => window.clearTimeout(t);
  }, [cargando]);

  const aplicarSalud = useCallback((h: Awaited<ReturnType<typeof api.health>>) => {
    const cot = h.cot_hasta ?? h.estado?.cot?.ultimo_disponible ?? null;
    const precios = h.precios_hasta ?? h.estado?.precios?.ultima_barra ?? null;
    const estado = h.estado as {
      accion?: string;
      cot?: { faltan?: unknown[] };
      precios?: { atrasadas?: unknown[] };
    } | undefined;
    const atrasadas = estado?.precios?.atrasadas ?? [];
    const faltanCot = estado?.cot?.faltan ?? [];
    const partes = [
      atrasadas.length ? `${atrasadas.length} serie${atrasadas.length === 1 ? "" : "s"} de precios atrasada${atrasadas.length === 1 ? "" : "s"}` : null,
      faltanCot.length ? `${faltanCot.length} informe${faltanCot.length === 1 ? "" : "s"} COT pendiente${faltanCot.length === 1 ? "" : "s"}` : null,
      estado?.accion ?? h.estado?.accion ?? null,
      precios ? `Último precio ${precios}` : null,
      cot ? `COT ${cot}` : null,
    ].filter(Boolean);
    setSalud({
      ok: Boolean(h.ok),
      datos: Boolean(h.datos_cargados ?? (cot && precios)),
      alDia: Boolean(h.al_dia),
      cot,
      precios,
      motivo: h.ok ? null : "la API no responde",
      pendiente: partes.length ? partes.join(". ") : null,
    });
    if (h.ok) setUltimaSync(cot || precios || new Date().toISOString().slice(0, 10));
  }, []);

  const refrescarSalud = useCallback((signal?: AbortSignal) => {
    if (DEMO === "data" || DEMO === "empty" || DEMO === "loading") {
      aplicarSalud(DEMO_SALUD);
      setSaludLista(true);
      return;
    }
    if (DEMO === "error") {
      setSalud({ ok: false, datos: false, alDia: false, motivo: "la API no responde" });
      setSaludLista(true);
      setError("No hay conexión con la API local.");
      return;
    }
    setActualizando(true);
    reintentar(() => api.health(signal), signal)
      .then(aplicarSalud)
      .catch((e) => {
        if (esAborto(e)) return;
        setSalud({ ok: false, datos: false, alDia: false, motivo: "la API no responde" });
      })
      .finally(() => {
        setSaludLista(true);
        setActualizando(false);
      });
  }, [aplicarSalud]);

  useEffect(() => {
    const ctrl = new AbortController();
    refrescarSalud(ctrl.signal);
    return () => ctrl.abort();
  }, [refrescarSalud]);

  const cargarSetups = useCallback(async (signal?: AbortSignal) => {
    if (DEMO === "loading") return;
    if (DEMO === "error") {
      setCargando(false);
      setError("No hay conexión con la API local.");
      return;
    }
    if (DEMO === "data" || DEMO === "empty") {
      const orden = { FUT: 0, HL: 1, CRZ: 2, CFD: 3, "S/COT": 4 } as Record<string, number>;
      const grado = { "A+": 0, A: 1, B: 2 } as Record<string, number>;
      const filtrados = DEMO_SETUPS.filter((s) => {
        if (clase !== "Todos" && s.clase !== clase) return false;
        if (dir === "Alcista" && s.direccion !== "ALCISTA") return false;
        if (dir === "Bajista" && s.direccion !== "BAJISTA") return false;
        if (q && !`${s.activo} ${s.nombre}`.toUpperCase().includes(q.toUpperCase())) return false;
        return s.tier === "A" || s.tier === "A+";
      }).sort((a, b) => {
        const claseDiff = (orden[a.clase] ?? 9) - (orden[b.clase] ?? 9);
        if (claseDiff) return claseDiff;
        const gradoDiff = (grado[a.tier] ?? 9) - (grado[b.tier] ?? 9);
        if (gradoDiff) return gradoDiff;
        return a.nombre.localeCompare(b.nombre, "es");
      });
      setSetups(filtrados);
      setSel((prev) => (prev && filtrados.some((s) => s.activo === prev) ? prev : filtrados[0]?.activo ?? null));
      setCargando(false);
      setError(null);
      return;
    }
    setCargando(true);
    setError(null);
    try {
      const r = await reintentar(
        () => api.setups(tf, clase, dir === "Todos" ? "Todos" : dir === "Alcista" ? "ALCISTA" : "BAJISTA", q, signal),
        signal,
      );
      const ordenados = r.setups.filter((s) => s.tier === "A" || s.tier === "A+").sort((a, b) => {
        const orden = { FUT: 0, HL: 1, CRZ: 2, CFD: 3, "S/COT": 4 } as Record<string, number>;
        const grado = { "A+": 0, A: 1, B: 2 } as Record<string, number>;
        const claseDiff = (orden[a.clase] ?? 9) - (orden[b.clase] ?? 9);
        if (claseDiff) return claseDiff;
        const fuerza = (s: typeof a) => {
          const clave = (s.fuerza ?? "").trim().toLowerCase();
          return clave === "fuerte" ? 4 : clave === "moderado" || clave === "moderada" ? 3 : clave === "debil" || clave === "débil" ? 2 : 0;
        };
        const fuerzaDiff = fuerza(b) - fuerza(a);
        if (fuerzaDiff) return fuerzaDiff;
        return (grado[a.tier] ?? 9) - (grado[b.tier] ?? 9);
      });
      setSetups(ordenados);
      setSel((prev) => {
        if (prev && ordenados.some((s) => s.activo === prev)) return prev;
        return ordenados[0]?.activo ?? null;
      });
    } catch (e) {
      if (esAborto(e)) return;
      setError(e instanceof Error ? e.message : "error");
    } finally {
      if (!signal?.aborted) setCargando(false);
    }
  }, [tf, clase, dir, q]);

  useEffect(() => {
    if (vista !== "setups") return;
    const ctrl = new AbortController();
    void cargarSetups(ctrl.signal);
    return () => ctrl.abort();
  }, [vista, cargarSetups]);

  useEffect(() => {
    if (DEMO === "loading") return;
    if (DEMO === "data" || DEMO === "empty") {
      setSesgos(DEMO_SESGOS);
      setUniverso(DEMO_UNIVERSO);
      return;
    }
    if (DEMO === "error") return;
    const ctrl = new AbortController();
    if (vista === "sesgos" || vista === "activos") {
      setCargandoSesgos(true);
      reintentar(() => api.sesgos(ctrl.signal), ctrl.signal)
        .then(setSesgos)
        .catch((e) => { if (!esAborto(e)) setError(e instanceof Error ? e.message : "error"); })
        .finally(() => { if (!ctrl.signal.aborted) setCargandoSesgos(false); });
    }
    if (vista === "activos" || vista === "avanzado") {
      setCargandoActivos(true);
      reintentar(() => api.activos(ctrl.signal), ctrl.signal)
        .then((r) => setUniverso(r.universo))
        .catch((e) => { if (!esAborto(e)) setError(e instanceof Error ? e.message : "error"); })
        .finally(() => { if (!ctrl.signal.aborted) setCargandoActivos(false); });
    }
    return () => ctrl.abort();
  }, [vista]);

  useEffect(() => {
    if (DEMO === "loading" || DEMO === "error") return;
    const symbol = detalle ?? sel;
    if (!symbol) {
      setChart(null);
      return;
    }
    if (vista !== "setups" && !detalle) return;
    if (DEMO === "data" || DEMO === "empty") {
      setChart(DEMO_CHARTS[symbol] ?? null);
      return;
    }
    setChart(null);
    const ctrl = new AbortController();
    reintentar(() => api.chart(symbol, tf, ctrl.signal), ctrl.signal)
      .then((payload) => { if (!ctrl.signal.aborted) setChart(payload); })
      .catch((e) => { if (!esAborto(e)) setError(e instanceof Error ? e.message : "error"); });
    return () => ctrl.abort();
  }, [sel, detalle, tf, vista]);

  useEffect(() => {
    const move = (e: PointerEvent) => {
      if (!drag.current) return;
      const next = Math.min(LIST_MAX, Math.max(LIST_MIN, e.clientX - 16));
      setListWidth(next);
    };
    const up = () => {
      drag.current = false;
      document.body.style.cursor = "";
      document.querySelector("[data-split-handle]")?.classList.remove("is-drag");
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
    return () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
    };
  }, []);

  useEffect(() => {
    const handle = document.querySelector("[data-split-handle]");
    if (!handle) return;
    const down = (e: Event) => {
      drag.current = true;
      document.body.style.cursor = "col-resize";
      (e.currentTarget as HTMLElement).classList.add("is-drag");
    };
    handle.addEventListener("pointerdown", down);
    return () => handle.removeEventListener("pointerdown", down);
  }, [vista, mostrarCarga, cargando]);

  const setupSel = useMemo(() => setups.find((s) => s.activo === sel) ?? null, [setups, sel]);
  const grupos = useMemo(() => ["Todos", ...Array.from(new Set(universo.map((u) => u.grupo))).sort()], [universo]);
  const conteoClase = useMemo(() => {
    const m = new Map<Clase, number>();
    for (const u of universo) m.set(u.clase, (m.get(u.clase) ?? 0) + 1);
    return m;
  }, [universo]);
  const conteoGrupo = useMemo(() => {
    const m = new Map<string, number>();
    for (const u of universo) m.set(u.grupo, (m.get(u.grupo) ?? 0) + 1);
    return [...m.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  }, [universo]);
  const sesgoPorActivo = useMemo(() => {
    const m = new Map<string, FilaSesgo>();
    for (const f of [...(sesgos?.activos ?? []), ...(sesgos?.neutrales_filas ?? [])]) m.set(f.activo, f);
    return m;
  }, [sesgos]);

  const abrir = (simbolo: string) => {
    setDetalle(simbolo);
    setSel(simbolo);
    setVista("setups");
  };

  const cambiarVista = (siguiente: Vista) => {
    setVista(siguiente);
    if (siguiente === "setups") setDetalle(null);
  };

  const demoUi = DEMO === "loading";
  const sinConexion = Boolean(error) && !salud.ok && setups.length === 0 && DEMO !== "loading";

  return (
    <div className="app">
      <TopBar
        vista={vista}
        onVista={cambiarVista}
        salud={salud}
        saludLista={saludLista}
        actualizando={actualizando}
        demo={demoUi}
      />
      <main className="main">
        {sinConexion ? (
          <div className="error-banner" data-testid="error-conexion">
            <div>
              <strong>Error de conexión</strong>
              <p>No se pudo contactar la API. Última sincronización válida: {ultimaSync ?? salud.cot ?? "sin dato"}.</p>
            </div>
            <button type="button" className="btn-secondary" onClick={() => { refrescarSalud(); void cargarSetups(); }}>
              Reintentar
            </button>
          </div>
        ) : null}
        {vista === "setups" && !sinConexion && (
          <SetupsView
            setups={setups}
            selected={sel}
            setup={setupSel}
            chart={chart}
            query={q}
            marco={tf}
            clase={clase}
            dir={dir}
            loading={mostrarCarga}
            demo={demoUi}
            listWidth={listWidth}
            onQuery={setQ}
            onSelect={setSel}
            onClear={() => { setQ(""); setClase("Todos"); setDir("Todos"); }}
            onMarco={setTf}
            onClase={setClase}
            onDir={setDir}
          />
        )}
        {vista === "sesgos" && (
          <SesgosView
            sesgos={sesgos}
            clase={clase}
            query={q}
            loading={cargandoSesgos}
            demo={demoUi}
            onClase={setClase}
            onQuery={setQ}
            onOpen={abrir}
          />
        )}
        {vista === "activos" && (
          <ActivosView
            universo={universo}
            sesgoPorActivo={sesgoPorActivo}
            grupos={grupos}
            clase={clase}
            grupo={grupo}
            query={q}
            loading={cargandoActivos || cargandoSesgos}
            demo={demoUi}
            onClase={setClase}
            onGrupo={setGrupo}
            onQuery={setQ}
            onOpen={abrir}
          />
        )}
        {vista === "avanzado" && (
          <AvanzadoView
            salud={salud}
            universoCount={universo.length}
            conteoClase={conteoClase}
            conteoGrupo={conteoGrupo}
            demo={demoUi}
            onRefresh={() => { refrescarSalud(); void cargarSetups(); }}
          />
        )}
      </main>
    </div>
  );
}
