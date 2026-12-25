import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import { DEMO_CHARTS, DEMO_SALUD, DEMO_SESGOS, DEMO_SETUPS, DEMO_UNIVERSO, demoMode } from "./demo";
import LoadingScreen, { progresoAsintotico, type CargaEstado } from "./ui/LoadingScreen";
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
  const [cargandoSesgos, setCargandoSesgos] = useState(false);
  const [cargandoActivos, setCargandoActivos] = useState(false);
  const [cargandoChart, setCargandoChart] = useState(false);
  const [detalle, setDetalle] = useState<string | null>(null);
  const [actualizando, setActualizando] = useState(false);
  const [ultimaSync, setUltimaSync] = useState<string | null>(null);
  const [bootListo, setBootListo] = useState(DEMO === "data" || DEMO === "empty");
  const [carga, setCarga] = useState<CargaEstado>({ fase: 1, progreso: 2, inicio: Date.now() });
  const faseDesde = useRef(Date.now());
  const chartRef = useRef<ChartPayload | null>(chart);
  const detalleRef = useRef<string | null>(detalle);
  const selRef = useRef<string | null>(sel);
  const chartReq = useRef(0);
  const chartCache = useRef(new Map<string, ChartPayload>());
  const cargarSetupsRef = useRef<(signal?: AbortSignal) => Promise<string | null>>(async () => null);
  chartRef.current = chart;
  detalleRef.current = detalle;
  selRef.current = sel;

  useEffect(() => {
    if (bootListo && DEMO !== "loading") return;
    const id = window.setInterval(() => {
      setCarga((prev) => ({
        ...prev,
        progreso: DEMO === "loading"
          ? Math.min(96, prev.progreso + 1.4)
          : progresoAsintotico(prev.fase, prev.fase === 1 ? 2 : prev.fase === 2 ? 20 : prev.fase === 3 ? 55 : 90, faseDesde.current),
      }));
      if (DEMO === "loading") {
        setCarga((prev) => ({
          ...prev,
          fase: prev.progreso < 20 ? 1 : prev.progreso < 55 ? 2 : prev.progreso < 90 ? 3 : 4,
        }));
      }
    }, 200);
    return () => window.clearInterval(id);
  }, [bootListo]);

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
    if (!bootListo) return;
    const ctrl = new AbortController();
    refrescarSalud(ctrl.signal);
    return () => ctrl.abort();
  }, [refrescarSalud, bootListo]);

  const cargarSetups = useCallback(async (signal?: AbortSignal): Promise<string | null> => {
    if (DEMO === "loading") return null;
    if (DEMO === "error") {
      setCargando(false);
      setError("No hay conexión con la API local.");
      return null;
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
      let elegido: string | null = null;
      setSetups(filtrados);
      setSel((prev) => {
        elegido = detalleRef.current ?? prev ?? filtrados[0]?.activo ?? null;
        return elegido;
      });
      setCargando(false);
      setError(null);
      return elegido;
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
      let elegido: string | null = null;
      setSetups(ordenados);
      setSel((prev) => {
        elegido = detalleRef.current ?? prev ?? ordenados[0]?.activo ?? null;
        return elegido;
      });
      return elegido;
    } catch (e) {
      if (esAborto(e)) return null;
      setError(e instanceof Error ? e.message : "error");
      return selRef.current;
    } finally {
      if (!signal?.aborted) setCargando(false);
    }
  }, [tf, clase, dir, q]);
  cargarSetupsRef.current = cargarSetups;

  useEffect(() => {
    if (DEMO === "loading" || DEMO === "data" || DEMO === "empty" || DEMO === "error") {
      if (DEMO === "data" || DEMO === "empty") setBootListo(true);
      if (DEMO === "error") {
        setSalud({ ok: false, datos: false, alDia: false, motivo: "la API no responde" });
        setSaludLista(true);
        setError("No hay conexión con la API local.");
        setCargando(false);
      }
      return;
    }
    const ctrl = new AbortController();
    const avanzar = (fase: CargaEstado["fase"], progreso: number) => {
      faseDesde.current = Date.now();
      setCarga((prev) => ({ ...prev, fase, progreso }));
    };
    (async () => {
      try {
        avanzar(1, 4);
        const saludResp = await reintentar(() => api.health(ctrl.signal), ctrl.signal);
        if (ctrl.signal.aborted) return;
        aplicarSalud(saludResp);
        setSaludLista(true);
        avanzar(2, 20);
        const sesgosResp = await reintentar(() => api.sesgos(ctrl.signal), ctrl.signal);
        if (ctrl.signal.aborted) return;
        setSesgos(sesgosResp);
        avanzar(3, 55);
        const simbolo = await cargarSetupsRef.current(ctrl.signal);
        if (ctrl.signal.aborted) return;
        avanzar(4, 90);
        if (simbolo) {
          setCargandoChart(true);
          try {
            const payload = await reintentar(() => api.chart(simbolo, "1D", ctrl.signal), ctrl.signal);
            if (!ctrl.signal.aborted) {
              chartCache.current.set(`${simbolo}|1D`, payload);
              setChart(payload);
            }
          } catch (e) {
            if (esAborto(e)) return;
          } finally {
            if (!ctrl.signal.aborted) setCargandoChart(false);
          }
        }
        if (ctrl.signal.aborted) return;
        setCarga((prev) => ({ ...prev, fase: 4, progreso: 100 }));
        setBootListo(true);
      } catch (e) {
        if (esAborto(e)) return;
        setSalud({ ok: false, datos: false, alDia: false, motivo: "la API no responde" });
        setSaludLista(true);
        setError(e instanceof Error ? e.message : "error");
        setCargando(false);
      }
    })();
    return () => ctrl.abort();
  }, [aplicarSalud]);

  useEffect(() => {
    if (!bootListo || vista !== "setups") return;
    const ctrl = new AbortController();
    void cargarSetups(ctrl.signal);
    return () => ctrl.abort();
  }, [vista, cargarSetups, bootListo]);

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
    if (!bootListo) return;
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
    const clave = `${symbol}|${tf}`;
    const cached = chartCache.current.get(clave);
    if (cached) {
      chartCache.current.delete(clave);
      chartCache.current.set(clave, cached);
      setChart(cached);
      setCargandoChart(false);
      return;
    }
    const actual = chartRef.current;
    if (actual && actual.activo === symbol && actual.marco === tf) return;
    const req = ++chartReq.current;
    setCargandoChart(true);
    const ctrl = new AbortController();
    reintentar(() => api.chart(symbol, tf, ctrl.signal), ctrl.signal)
      .then((payload) => {
        if (ctrl.signal.aborted || req !== chartReq.current) return;
        chartCache.current.set(clave, payload);
        if (chartCache.current.size > 48) {
          const antigua = chartCache.current.keys().next().value;
          if (antigua) chartCache.current.delete(antigua);
        }
        setChart(payload);
      })
      .catch((e) => {
        if (esAborto(e) || req !== chartReq.current) return;
        setError(e instanceof Error ? e.message : "error");
      })
      .finally(() => {
        if (!ctrl.signal.aborted && req === chartReq.current) setCargandoChart(false);
      });
    return () => ctrl.abort();
  }, [sel, detalle, tf, vista, bootListo]);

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
    const cached = chartCache.current.get(`${simbolo}|${tf}`);
    if (cached) setChart(cached);
  };

  const cambiarVista = (siguiente: Vista) => {
    setVista(siguiente);
    if (siguiente === "setups") setDetalle(null);
  };

  const demoUi = DEMO === "loading";
  const sinConexion = Boolean(error) && !salud.ok && setups.length === 0 && DEMO !== "loading";
  const cargaVisible = DEMO === "loading" || (!bootListo && !sinConexion);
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
        {cargaVisible ? <LoadingScreen carga={carga} /> : null}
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
        {vista === "setups" && !sinConexion && !cargaVisible && (
          <SetupsView
            setups={setups}
            selected={sel}
            setup={setupSel}
            chart={chart}
            chartLoading={cargandoChart}
            query={q}
            marco={tf}
            clase={clase}
            dir={dir}
            loading={cargando}
            onQuery={setQ}
            onSelect={setSel}
            onClear={() => { setQ(""); setClase("Todos"); setDir("Todos"); }}
            onMarco={setTf}
            onClase={setClase}
            onDir={setDir}
          />
        )}
        {vista === "sesgos" && !cargaVisible && (
          <SesgosView
            sesgos={sesgos}
            clase={clase}
            query={q}
            loading={cargandoSesgos}
            demo={false}
            carga={carga}
            onClase={setClase}
            onQuery={setQ}
            onOpen={abrir}
          />
        )}
        {vista === "activos" && !cargaVisible && (
          <ActivosView
            universo={universo}
            sesgoPorActivo={sesgoPorActivo}
            grupos={grupos}
            clase={clase}
            grupo={grupo}
            query={q}
            loading={cargandoActivos || cargandoSesgos}
            demo={false}
            carga={carga}
            onClase={setClase}
            onGrupo={setGrupo}
            onQuery={setQ}
            onOpen={abrir}
          />
        )}
        {vista === "avanzado" && !cargaVisible && (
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
