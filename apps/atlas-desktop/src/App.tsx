import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "./api";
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

const DEMO = typeof window !== "undefined" && new URLSearchParams(window.location.search).get("demo_loading") === "1";

export default function App() {
  const [vista, setVista] = useState<Vista>("setups");
  const [tf, setTf] = useState<Marco>("1D");
  const [clase, setClase] = useState("Todos");
  const [dir, setDir] = useState("Todos");
  const [grupo, setGrupo] = useState("Todos");
  const [q, setQ] = useState("");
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
  const [cargando, setCargando] = useState(!DEMO);
  const [cargandoSesgos, setCargandoSesgos] = useState(false);
  const [cargandoActivos, setCargandoActivos] = useState(false);
  const [detalle, setDetalle] = useState<string | null>(null);

  const refrescarSalud = useCallback(() => {
    api.health()
      .then((h) => {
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
      })
      .catch(() => setSalud({ ok: false, datos: false, alDia: false, motivo: "la API no responde" }))
      .finally(() => setSaludLista(true));
  }, []);

  useEffect(() => { refrescarSalud(); }, [refrescarSalud]);

  const cargarSetups = useCallback(async () => {
    if (DEMO) return;
    setCargando(true);
    setError(null);
    try {
      const r = await api.setups(tf, clase, dir === "Todos" ? "Todos" : dir === "Alcista" ? "ALCISTA" : "BAJISTA", q);
      const ordenados = r.setups.filter((s) => s.tier === "A" || s.tier === "A+").sort((a, b) => {
        const clase = { FUT: 0, HL: 1, CRZ: 2, CFD: 3, "S/COT": 4 } as Record<string, number>;
        const grado = { "A+": 0, A: 1, B: 2 } as Record<string, number>;
        const claseDiff = (clase[a.clase] ?? 9) - (clase[b.clase] ?? 9);
        if (claseDiff) return claseDiff;
        const fuerza = (s: typeof a) => {
          const clave = (s.fuerza ?? "").trim().toLowerCase();
          const n = clave === "fuerte" ? 4 : clave === "moderado" || clave === "moderada" ? 3 : clave === "debil" || clave === "débil" ? 2 : 0;
          return n;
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
      setError(e instanceof Error ? e.message : "error");
    } finally {
      setCargando(false);
    }
  }, [tf, clase, dir, q]);

  useEffect(() => {
    if (vista === "setups") void cargarSetups();
  }, [vista, cargarSetups]);

  useEffect(() => {
    if (DEMO) return;
    if (vista === "sesgos" || vista === "activos") {
      setCargandoSesgos(true);
      api.sesgos().then(setSesgos).catch((e) => setError(e instanceof Error ? e.message : "error")).finally(() => setCargandoSesgos(false));
    }
    if (vista === "activos" || vista === "avanzado") {
      setCargandoActivos(true);
      api.activos().then((r) => setUniverso(r.universo)).catch((e) => setError(e instanceof Error ? e.message : "error")).finally(() => setCargandoActivos(false));
    }
  }, [vista]);

  useEffect(() => {
    if (DEMO) return;
    const symbol = detalle ?? sel;
    if (!symbol) {
      setChart(null);
      return;
    }
    setChart(null);
    if (vista !== "setups" && !detalle) return;
    let vivo = true;
    api.chart(symbol, tf)
      .then((payload) => { if (vivo) setChart(payload); })
      .catch((e) => { if (vivo) setError(e instanceof Error ? e.message : "error"); });
    return () => { vivo = false; };
  }, [sel, detalle, tf, vista]);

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
    for (const f of [...(sesgos?.activos ?? []), ...(sesgos?.neutrales_filas ?? [])]) {
      m.set(f.activo, f);
    }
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

  return (
    <div className="app">
      <TopBar vista={vista} onVista={cambiarVista} salud={salud} saludLista={saludLista} demo={DEMO} />
      <main className="main">
        {vista === "setups" && (
          <SetupsView
            setups={setups}
            selected={sel}
            setup={setupSel}
            chart={chart}
            query={q}
            marco={tf}
            clase={clase}
            dir={dir}
            loading={cargando}
            demo={DEMO}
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
            demo={DEMO}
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
            demo={DEMO}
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
            demo={DEMO}
            onRefresh={() => { refrescarSalud(); void cargarSetups(); }}
          />
        )}
      </main>
      {error && !DEMO && <div className="error-toast">{error}</div>}
    </div>
  );
}

