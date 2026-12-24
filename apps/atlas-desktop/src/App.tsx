import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import Chart from "./Chart";
import Dropdown from "./Dropdown";
import { IconActivos, IconAvanzado, IconSearch, IconSesgos, IconSetups } from "./icons";
import { Skeleton, SkeletonGrafico, SkeletonKpis, SkeletonLista, SkeletonSesgos, SkeletonTabla } from "./Skeleton";
import { contextoSetup, etiquetaClase, etiquetaDir, etiquetaGrupo, factor, factorCorto, fuerza, motivo, nombreCorto, precio, rr } from "./traducir";
import {
  MARCOS,
  type ChartPayload,
  type Clase,
  type FilaSesgo,
  type Marco,
  type Setup,
  type Vista,
} from "./types";

const DEMO = typeof window !== "undefined" && new URLSearchParams(window.location.search).get("demo_loading") === "1";

const MERCADOS = [
  { id: "Todos", label: "Todos" },
  { id: "FUT", label: "Futuros" },
  { id: "HL", label: "Hyperliquid" },
  { id: "CRZ", label: "Cruces" },
  { id: "CFD", label: "CFD" },
  { id: "S/COT", label: "Sin COT" },
];
const SESGOS_FILTRO = [
  { id: "Todos", label: "Todos" },
  { id: "Alcista", label: "Alcista" },
  { id: "Bajista", label: "Bajista" },
];

function ClasePill({ clase }: { clase: Clase }) {
  const cls = clase === "S/COT" ? "SCOT" : clase;
  return <span className={`clase ${cls}`}>{etiquetaClase(clase)}</span>;
}

function frase(texto: string) {
  return texto ? texto.charAt(0).toUpperCase() + texto.slice(1) : texto;
}

function tonoFactor(valor: string) {
  const v = valor.toLowerCase();
  if (v.includes("alcista")) return "up";
  if (v.includes("bajista")) return "down";
  return "flat";
}

function Factor({ nombre, valor, soloValor = false }: { nombre: string; valor: string; soloValor?: boolean }) {
  const texto = frase(valor);
  return (
    <div className={`factor-tile ${tonoFactor(texto)}`} aria-label={soloValor ? `${nombre}: ${texto || "Sin dato"}` : undefined}>
      {!soloValor && <span>{nombre}</span>}
      <b>{texto || "Sin dato"}</b>
    </div>
  );
}

function Dir({ d }: { d: string }) {
  const key = d === "ALCISTA" || d === "BAJISTA" ? d : "NEUTRAL";
  return <span className={`dir ${key}`}>{etiquetaDir(d)}</span>;
}

function useSnapRows(enabled: boolean, selector: string) {
  const ref = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const el = ref.current;
    const shell = el?.parentElement;
    if (!el || !shell || !enabled) return;
    const snap = () => {
      el.style.height = "";
      el.style.maxHeight = "";
      void el.offsetHeight;
      const top = el.getBoundingClientRect().top;
      const limit = top + el.clientHeight;
      const nodes = [...el.querySelectorAll(selector)] as HTMLElement[];
      let lastFull = top;
      for (const node of nodes) {
        const box = node.getBoundingClientRect();
        if (box.bottom <= limit + 0.5) lastFull = Math.max(lastFull, box.bottom);
      }
      if (lastFull > top + 40) {
        const height = Math.round(lastFull - top);
        el.style.height = `${height}px`;
        el.style.maxHeight = `${height}px`;
      }
    };
    snap();
    const ro = new ResizeObserver(snap);
    ro.observe(shell);
    return () => ro.disconnect();
  }, [enabled, selector]);
  return ref;
}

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
  }>({ ok: false, datos: false, alDia: false });
  const [saludLista, setSaludLista] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [cargando, setCargando] = useState(!DEMO);
  const [cargandoSesgos, setCargandoSesgos] = useState(false);
  const [cargandoActivos, setCargandoActivos] = useState(false);
  const [neutrosAbiertos, setNeutrosAbiertos] = useState(true);
  const [detalle, setDetalle] = useState<string | null>(null);
  const activosScrollRef = useSnapRows(vista === "activos" && !DEMO && !cargandoActivos && !cargandoSesgos, ".list-row");
  const sesgosScrollRef = useSnapRows(vista === "sesgos" && !DEMO && !cargandoSesgos && Boolean(sesgos), ".list-row");

  const refrescarSalud = useCallback(() => {
    api.health()
      .then((h) => {
        const cot = h.cot_hasta ?? h.estado?.cot?.ultimo_disponible ?? null;
        const precios = h.precios_hasta ?? h.estado?.precios?.ultima_barra ?? null;
        setSalud({
          ok: Boolean(h.ok),
          datos: Boolean(h.datos_cargados ?? (cot && precios)),
          alDia: Boolean(h.al_dia),
          cot,
          precios,
          motivo: h.ok ? null : "la API no responde",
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
      setSetups(r.setups);
      setSel((prev) => {
        if (prev && r.setups.some((s) => s.activo === prev)) return prev;
        return r.setups[0]?.activo ?? null;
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
    if (vista !== "setups" && !detalle) return;
    api.chart(symbol, tf).then(setChart).catch((e) => setError(e instanceof Error ? e.message : "error"));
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

  const filtrarFila = (f: FilaSesgo) =>
    (clase === "Todos" || f.clase === clase)
    && (!q || f.activo.toUpperCase().includes(q.toUpperCase()) || (f.nombre ?? "").toUpperCase().includes(q.toUpperCase()) || nombreCorto(f.activo, f.nombre).toUpperCase().includes(q.toUpperCase()));

  return (
    <div className="app">
      <header className="island topbar">
        <div className="wordmark">
          <span className="wordmark-mark" aria-hidden />
          <span className="wordmark-text">ATLAS</span>
        </div>
        <nav className="nav">
          <button className={vista === "setups" ? "activo" : ""} onClick={() => { setVista("setups"); setDetalle(null); }}>
            <IconSetups /> Setups
          </button>
          <button className={vista === "sesgos" ? "activo" : ""} onClick={() => setVista("sesgos")}>
            <IconSesgos /> Sesgos
          </button>
          <button className={vista === "activos" ? "activo" : ""} onClick={() => setVista("activos")}>
            <IconActivos /> Activos
          </button>
          <button className={vista === "avanzado" ? "activo" : ""} onClick={() => setVista("avanzado")}>
            <IconAvanzado /> Avanzado
          </button>
        </nav>
        {DEMO || !saludLista ? (
          <div className="status-pill">
            <div className="status-copy">
              <Skeleton w={88} h={18} r={3} />
              <Skeleton w={78} h={15} r={3} />
            </div>
          </div>
        ) : (
          <div className="status-pill">
            <div className="status-copy">
              <b>
                {salud.ok && salud.alDia
                  ? "Datos al día"
                  : salud.ok
                    ? "Hay datos pendientes"
                    : (salud.motivo ?? "API no disponible")}
              </b>
              {salud.cot ? <span className="status-date">COT {salud.cot}</span> : null}
            </div>
          </div>
        )}
      </header>

      <main className="main">
        {vista === "setups" && (
          <div className="setups-grid">
            <section className="island list-island" data-testid="setup-list">
              <div className="list-head">
                <span>Setups del día</span>
                {DEMO || (cargando && setups.length === 0) ? <Skeleton w={24} h={20} r={3} /> : <b className="mono">{String(setups.length).padStart(2, "0")}</b>}
              </div>
              <label className="search-wrap">
                <IconSearch />
                <input className="search" placeholder="Buscar activo" value={q} onChange={(e) => setQ(e.target.value)} />
              </label>
              <div className="setup-scroll">
                {(DEMO || (cargando && setups.length === 0)) && <SkeletonLista />}
                {!DEMO && !cargando && setups.length === 0 && (
                  <div className="empty">Sin setups en {tf}. Hace falta sesgo alineado, zona fresca y R ≥ 1:3.</div>
                )}
                {!DEMO && setups.map((s) => (
                  <article
                    key={s.activo}
                    className={`setup-card ${sel === s.activo ? "sel" : ""}`}
                    onClick={() => setSel(s.activo)}
                    data-testid={`setup-${s.activo}`}
                  >
                    <div className="setup-card-top">
                      <div className="setup-id">{nombreCorto(s.activo, s.nombre)}</div>
                      <ClasePill clase={s.clase} />
                      <Dir d={s.direccion} />
                      <span className={`badge ${s.tier === "A+" ? "ap" : s.tier === "A" ? "a" : "b"}`}>{s.tier}</span>
                    </div>
                    <div className="metrics mono">
                      <div><span>Entrada</span><b className="entry">{precio(s.entrada)}</b></div>
                      <div><span>SL</span><b className="sl">{precio(s.stop)}</b></div>
                      <div><span>TP</span><b className="tp">{precio(s.objetivo)}</b></div>
                      <div><span>R:R</span><b className="rr">{rr(s.rr)}</b></div>
                    </div>
                    <div className="setup-context">{contextoSetup(s)}</div>
                  </article>
                ))}
              </div>
              <div className="list-foot">
                {DEMO || (cargando && setups.length === 0) ? (
                  <>
                    <Skeleton w={28} h={12} r={3} />
                    <Skeleton w={86} h={12} r={3} />
                  </>
                ) : (
                  <>
                    <b className="mono">{tf}</b>
                    <span>{setups.length === 1 ? "1 setup" : `${setups.length} setups`}</span>
                  </>
                )}
              </div>
            </section>

            <section className="island chart-island">
              {DEMO ? <SkeletonGrafico /> : (
                <>
                  <div className="chart-head">
                    <div className="chart-title">
                      <strong>{nombreCorto(setupSel?.activo ?? chart?.activo ?? "", setupSel?.nombre ?? chart?.nombre)}</strong>
                      {setupSel && <span className={`badge ${setupSel.tier === "A+" ? "ap" : setupSel.tier === "A" ? "a" : "b"}`}>{setupSel.tier}</span>}
                      {setupSel && <Dir d={setupSel.direccion} />}
                    </div>
                    {chart?.paso1 && (
                      <div className="chart-factors">
                        <span>COT <b className={tonoFactor(frase(factor(chart.paso1.cot)))}>{frase(factor(chart.paso1.cot))}</b></span>
                        <span>Estacionalidad <b className={tonoFactor(frase(factor(chart.paso1.estacionalidad)))}>{frase(factor(chart.paso1.estacionalidad))}</b></span>
                        <span>Valoración <b className={tonoFactor(frase(factor(chart.paso1.valoracion)))}>{frase(factor(chart.paso1.valoracion))}</b></span>
                      </div>
                    )}
                  </div>
                  <div className="chart-plan">
                    {setupSel && (
                      <div className="levels">
                        <div className="level-pill"><span>Entrada</span><b className="mono">{precio(setupSel.entrada)}</b></div>
                        <div className="level-pill sl"><span>SL</span><b className="mono">{precio(setupSel.stop)}</b></div>
                        <div className="level-pill tp"><span>TP</span><b className="mono">{precio(setupSel.objetivo)}</b></div>
                        <div className="level-pill rr"><span>R:R</span><b className="mono">{rr(setupSel.rr)}</b></div>
                      </div>
                    )}
                    <div className="chart-filters">
                      <Dropdown
                        label=""
                        value={tf}
                        options={MARCOS.map((m) => ({ id: m, label: m }))}
                        onChange={(id) => setTf(id as Marco)}
                        testid="dd-tf"
                      />
                      <Dropdown
                        label="Mercados"
                        value={clase}
                        options={MERCADOS}
                        onChange={setClase}
                        testid="dd-mercado"
                      />
                      <Dropdown
                        label="Sesgo"
                        value={dir}
                        options={SESGOS_FILTRO}
                        onChange={setDir}
                        testid="dd-sesgo"
                      />
                    </div>
                  </div>
                  {chart && !chart.disponibilidad.disponible && (
                    <div className="empty warn">
                      Sin datos para {tf}. {motivo(chart.disponibilidad.motivo)}
                      {chart.disponibilidad.limite ? ` ${chart.disponibilidad.limite}` : ""}
                    </div>
                  )}
                  <Chart data={chart} marco={tf} />
                </>
              )}
            </section>
          </div>
        )}

        {vista === "sesgos" && (
          <div className="page-island page-wrap page-wide">
            <header className="view-head">
              <div>
                <h1>Sesgos</h1>
                <p>COT, estacionalidad y valoración. Un sesgo neutral no se opera.</p>
              </div>
            </header>
            {DEMO || cargandoSesgos ? <SkeletonKpis /> : sesgos && (
              <div className="kpi-row">
                <div className="kpi alc"><span>Alcistas</span><b>{sesgos.alcistas}</b></div>
                <div className="kpi baj"><span>Bajistas</span><b>{sesgos.bajistas}</b></div>
                <div className="kpi neu"><span>Neutrales</span><b>{sesgos.neutrales}</b></div>
              </div>
            )}
            <div className="island toolbar">
              <Dropdown label="Mercados" value={clase} options={MERCADOS} onChange={setClase} testid="dd-mercado-sesgos" />
              <label className="search-wrap">
                <IconSearch />
                <input className="search" placeholder="Buscar" value={q} onChange={(e) => setQ(e.target.value)} />
              </label>
            </div>
            <div className="island sesgos-table">
              {DEMO || cargandoSesgos ? <SkeletonSesgos /> : sesgos && (
                <>
                  <div className="sesgos-scroll" ref={sesgosScrollRef}>
                    <div className="bias-board">
                      <div className="bias-board-head list-head-row" aria-hidden>
                        <span>Activo</span>
                        <span>COT</span>
                        <span>Estacionalidad</span>
                        <span>Valoración</span>
                        <span>Sesgo</span>
                      </div>
                      {sesgos.activos.filter(filtrarFila).map((f) => (
                        <article
                          key={`${f.clase}-${f.activo}`}
                          className={`bias-board-row list-row ${f.sesgo === "ALCISTA" ? "alcista" : f.sesgo === "BAJISTA" ? "bajista" : "neutral"}`}
                          onClick={() => abrir(f.activo)}
                        >
                          <div className="bias-id">
                            <strong>{nombreCorto(f.activo, f.nombre)}</strong>
                            <span>{etiquetaClase(f.clase)}</span>
                          </div>
                          <Factor nombre="COT" valor={factor(f.cot)} soloValor />
                          <Factor nombre="Estacionalidad" valor={factor(f.estacionalidad)} soloValor />
                          <Factor nombre="Valoración" valor={factor(f.valoracion)} soloValor />
                          <div className="bias-verdict">
                            <span>{f.fuerza ? fuerza(f.fuerza) : "Sin fuerza"}</span>
                            <strong className="bias-score">{f.puntuacion != null ? (f.puntuacion > 0 ? `+${f.puntuacion}` : String(f.puntuacion)) : "Sin dato"}</strong>
                            <Dir d={f.sesgo} />
                          </div>
                        </article>
                      ))}
                      {neutrosAbiertos && sesgos.neutrales_filas.filter(filtrarFila).map((f) => (
                        <article
                          key={`${f.clase}-${f.activo}-n`}
                          className="bias-board-row list-row neutral"
                          onClick={() => abrir(f.activo)}
                        >
                          <div className="bias-id">
                            <strong>{nombreCorto(f.activo, f.nombre)}</strong>
                            <span>{etiquetaClase(f.clase)}</span>
                          </div>
                          <Factor nombre="COT" valor={factor(f.cot)} soloValor />
                          <Factor nombre="Estacionalidad" valor={factor(f.estacionalidad)} soloValor />
                          <Factor nombre="Valoración" valor={factor(f.valoracion)} soloValor />
                          <div className="bias-verdict">
                            <span>{motivo(f.motivo_neutral)}</span>
                            <Dir d="NEUTRAL" />
                          </div>
                        </article>
                      ))}
                    </div>
                  </div>
                  <button className="neutros-toggle" onClick={() => setNeutrosAbiertos((v) => !v)}>
                    <span className={`chev ${neutrosAbiertos ? "open" : ""}`} />
                    {neutrosAbiertos ? "Ocultar" : "Mostrar"} {sesgos.neutrales} neutrales
                  </button>
                </>
              )}
            </div>
          </div>
        )}

        {vista === "activos" && (
          <div className="page-island page-wrap page-wide">
            <header className="view-head">
              <div>
                <h1>Activos</h1>
                <p>Universo operable, mercado y sesgo actual.</p>
              </div>
            </header>
            <div className="island toolbar">
              <Dropdown label="Mercados" value={clase} options={MERCADOS} onChange={setClase} testid="dd-mercado-activos" />
              <Dropdown
                label="Grupo"
                value={grupo}
                options={grupos.map((g) => ({ id: g, label: g === "Todos" ? "Todos" : etiquetaGrupo(g) }))}
                onChange={setGrupo}
                testid="dd-grupo"
              />
              <label className="search-wrap">
                <IconSearch />
                <input className="search" placeholder="Buscar" value={q} onChange={(e) => setQ(e.target.value)} />
              </label>
            </div>
            <div className="island table-shell activos-table">
              <div className="table-wrap" ref={activosScrollRef}>
                {DEMO || cargandoActivos || cargandoSesgos ? <SkeletonTabla rows={16} /> : (
                  <div className="bias-board activos-board">
                    <div className="bias-board-head activos-head list-head-row" aria-hidden>
                      <span>Activo</span>
                      <span>Grupo</span>
                      <span>COT</span>
                      <span>Estacionalidad</span>
                      <span>Valoración</span>
                      <span>Sesgo</span>
                    </div>
                    {universo
                      .filter((u) => (clase === "Todos" || u.clase === clase)
                        && (grupo === "Todos" || u.grupo === grupo)
                        && (!q || u.simbolo.toUpperCase().includes(q.toUpperCase()) || u.nombre.toUpperCase().includes(q.toUpperCase()) || nombreCorto(u.simbolo, u.nombre).toUpperCase().includes(q.toUpperCase())))
                      .map((u) => {
                        const s = sesgoPorActivo.get(u.simbolo);
                        const operable = s?.sesgo === "ALCISTA" || s?.sesgo === "BAJISTA";
                        return (
                          <article
                            key={`${u.clase}-${u.simbolo}`}
                            className={`bias-board-row activos-row list-row ${s?.sesgo === "ALCISTA" ? "alcista" : s?.sesgo === "BAJISTA" ? "bajista" : "neutral"}`}
                            onClick={() => abrir(u.simbolo)}
                          >
                            <div className="bias-id">
                              <strong>{nombreCorto(u.simbolo, u.nombre)}</strong>
                              <span>{etiquetaClase(u.clase)}</span>
                            </div>
                            <span className="activo-grupo">{etiquetaGrupo(u.grupo)}</span>
                            <Factor nombre="COT" valor={factorCorto(s?.cot)} soloValor />
                            <Factor nombre="Estacionalidad" valor={factorCorto(s?.estacionalidad)} soloValor />
                            <Factor nombre="Valoración" valor={factorCorto(s?.valoracion)} soloValor />
                            <div className="bias-verdict">
                              {operable ? (
                                <strong className="bias-score">{s?.puntuacion != null ? (s.puntuacion > 0 ? `+${s.puntuacion}` : String(s.puntuacion)) : "Sin dato"}</strong>
                              ) : <span>Sin sesgo</span>}
                              <Dir d={s?.sesgo ?? "NEUTRAL"} />
                            </div>
                          </article>
                        );
                      })}
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {vista === "avanzado" && (
          <div className="page-island page-wrap avanzado-wrap">
            <header className="view-head">
              <div>
                <h1>Avanzado</h1>
                <p>Estado del motor y cobertura.</p>
              </div>
              {!DEMO && (
                <button className="btn" onClick={() => { refrescarSalud(); void cargarSetups(); }}>Actualizar datos</button>
              )}
            </header>
            {DEMO ? (
              <div className="skel-adv">
                <div className="skel-status">
                  {Array.from({ length: 4 }).map((_, i) => (
                    <div className="skel-status-cell" key={i}>
                      <Skeleton w={56} h={10} />
                      <Skeleton className="skel-head" w={96} h={22} />
                    </div>
                  ))}
                </div>
                <Skeleton h={108} r={16} />
                <div className="skel-adv-fill">
                  <Skeleton h="100%" r={16} />
                  <Skeleton h="100%" r={16} />
                </div>
              </div>
            ) : (
              <div className="adv-board">
                <div className="adv-status">
                  <div className={salud.ok ? "ok" : ""}><span>API</span><b>{salud.ok ? "Conectada" : (salud.motivo ?? "Sin conexión")}</b></div>
                  <div><span>COT</span><b>{salud.cot ?? "Sin datos"}</b></div>
                  <div><span>Precios</span><b>{salud.precios ?? "Caché local"}</b></div>
                  <div><span>Activos</span><b>{universo.length || "Sin dato"}</b></div>
                </div>
                <div className="island adv-method">
                  <section>
                    <em>Paso 1</em>
                    <h2>Sesgo</h2>
                    <p>COT, estacionalidad y valoración. Un sesgo neutral no se opera. Margen mínimo 1:3. Llegada mínima 1:2.</p>
                  </section>
                  <section>
                    <em>Paso 2</em>
                    <h2>Zonas</h2>
                    <p>Oferta y demanda frescas. La zona se opera en el primer toque. Calidad operable A y A+.</p>
                  </section>
                </div>
                <div className="adv-grid">
                  <section className="island coverage">
                    <h2>Cobertura</h2>
                    <div className="plain-list">
                      <div><span>Futuros</span><b>{conteoClase.get("FUT") ?? 0}</b><em>Catálogo con COT</em></div>
                      <div><span>Hyperliquid</span><b>{conteoClase.get("HL") ?? 0}</b><em>Perpetuos</em></div>
                      <div><span>Cruces</span><b>{conteoClase.get("CRZ") ?? 0}</b><em>Pares de divisas</em></div>
                      <div><span>CFD</span><b>{conteoClase.get("CFD") ?? 0}</b><em>Ejecución en CFD</em></div>
                      <div><span>Sin COT</span><b>{conteoClase.get("S/COT") ?? 0}</b><em>Sin informe COT</em></div>
                    </div>
                  </section>
                  <section className="island rules-board">
                    <h2>Para operar</h2>
                    <div className="plain-list">
                      <div><span>Sesgo alineado</span><em>Neutral no se opera.</em></div>
                      <div><span>Zona fresca</span><em>Se opera el primer toque.</em></div>
                      <div><span>Calidad A o A+</span><em>Solo zonas operables.</em></div>
                      <div><span>Margen 1:3</span><em>Tres veces el riesgo.</em></div>
                      <div><span>Llegada 1:2</span><em>Recorrido mínimo al objetivo.</em></div>
                      <div><span>Sin órdenes</span><em>ATLAS no envía órdenes.</em></div>
                    </div>
                    <div className="adv-note">
                      <b>
                        {salud.ok && salud.alDia
                          ? "Datos al día"
                          : salud.ok
                            ? "Hay datos pendientes"
                            : (salud.motivo ?? "API no disponible")}
                      </b>
                      <span>COT {salud.cot ?? "sin fecha"}</span>
                      <span>Precios {salud.precios ?? "sin fecha"}</span>
                    </div>
                  </section>
                  <div className="adv-side">
                    <section className="island history">
                      <h2>Histórico</h2>
                      <div className="plain-list">
                        <div><span>1W 4D 2D 1D</span><em>Diario real</em></div>
                        <div><span>4H 1H</span><em>Yahoo 60m, 730 días</em></div>
                        <div><span>30m 10m 5m</span><em>Yahoo, 60 días</em></div>
                        <div><span>Intradía</span><em>Yahoo 1H 30m 5m</em></div>
                      </div>
                    </section>
                    <section className="island universe-board">
                      <h2>Universo por grupo</h2>
                      <div className="plain-list universe-list">
                        {conteoGrupo.map(([grupoNombre, n]) => (
                          <div key={grupoNombre}>
                            <span>{etiquetaGrupo(grupoNombre)}</span>
                            <b>{n}</b>
                          </div>
                        ))}
                      </div>
                    </section>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}
      </main>
      {error && !DEMO && <div className="error-toast">{error}</div>}
    </div>
  );
}
