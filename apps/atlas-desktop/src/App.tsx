import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import Chart from "./Chart";
import Dropdown from "./Dropdown";
import { IconActivos, IconAvanzado, IconSearch, IconSesgos, IconSetups } from "./icons";
import { Skeleton, SkeletonGrafico, SkeletonKpis, SkeletonLista, SkeletonTabla } from "./Skeleton";
import { contextoSetup, etiquetaClase, etiquetaDir, factor, fuerza, motivo, nombreCorto, precio, razonSesgo, rr } from "./traducir";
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

function Dir({ d }: { d: string }) {
  const key = d === "ALCISTA" || d === "BAJISTA" ? d : "NEUTRAL";
  return <span className={`dir ${key}`}>{etiquetaDir(d)}</span>;
}

function useSnapRows(enabled: boolean, rev = 0) {
  const ref = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const el = ref.current;
    const shell = el?.parentElement;
    if (!el || !shell || !enabled) return;
    const snap = () => {
      el.style.height = "";
      el.style.maxHeight = "";
      el.style.removeProperty("--row-h");
      const header = el.querySelector("thead")?.getBoundingClientRect().height ?? 44;
      const rowNodes = [...el.querySelectorAll("tbody tr, .skel-row")];
      const row = Math.max(52, ...rowNodes.map((node) => node.getBoundingClientRect().height));
      const shellStyle = getComputedStyle(shell);
      const pad = parseFloat(shellStyle.paddingTop) + parseFloat(shellStyle.paddingBottom);
      const siblings = [...shell.children].reduce((sum, child) => {
        if (child === el) return sum;
        const node = child as HTMLElement;
        const cs = getComputedStyle(node);
        return sum + node.offsetHeight + parseFloat(cs.marginTop) + parseFloat(cs.marginBottom);
      }, 0);
      const room = shell.clientHeight - pad - siblings;
      const fit = Math.max(1, Math.floor((room - header) / row));
      const present = el.querySelectorAll("tbody tr").length;
      const sesgos = shell.classList.contains("sesgos-table");
      const fill = shell.classList.contains("activos-table") || sesgos;
      const rows = sesgos && present > 0 && present <= fit ? present : fit;
      const rowH = fill ? Math.max(row, (room - header) / rows) : row;
      const target = Math.round(header + rows * rowH);
      if (fill) el.style.setProperty("--row-h", `${rowH}px`);
      el.style.height = `${target}px`;
      el.style.maxHeight = `${target}px`;
    };
    snap();
    const ro = new ResizeObserver(snap);
    ro.observe(shell);
    return () => ro.disconnect();
  }, [enabled, rev]);
  return ref;
}

function Fuerza({ fuerzaTxt, puntos }: { fuerzaTxt?: string | null; puntos?: number | null }) {
  if (!fuerzaTxt && puntos == null) return <span>—</span>;
  return (
    <span className="fuerza">
      {fuerzaTxt ? <span>{fuerza(fuerzaTxt)}</span> : null}
      {puntos != null ? <span className="score">{puntos > 0 ? `+${puntos}` : String(puntos)}</span> : null}
    </span>
  );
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
    cot?: string | null;
    precios?: string | null;
    motivo?: string | null;
  }>({ ok: false, datos: false });
  const [saludLista, setSaludLista] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [cargando, setCargando] = useState(!DEMO);
  const [cargandoSesgos, setCargandoSesgos] = useState(false);
  const [cargandoActivos, setCargandoActivos] = useState(false);
  const [neutrosAbiertos, setNeutrosAbiertos] = useState(false);
  const [detalle, setDetalle] = useState<string | null>(null);
  const sesgosScrollRef = useSnapRows(vista === "sesgos" && !DEMO && !cargandoSesgos && Boolean(sesgos), neutrosAbiertos ? 1 : 0);
  const activosScrollRef = useSnapRows(vista === "activos" && !DEMO && !cargandoActivos);

  const refrescarSalud = useCallback(() => {
    api.health()
      .then((h) => {
        const cot = h.cot_hasta ?? h.estado?.cot?.ultimo_disponible ?? null;
        const precios = h.precios_hasta ?? h.estado?.precios?.ultima_barra ?? null;
        setSalud({
          ok: Boolean(h.ok),
          datos: Boolean(h.datos_cargados ?? (cot && precios)),
          cot,
          precios,
          motivo: h.ok ? null : "la API no responde",
        });
      })
      .catch(() => setSalud({ ok: false, datos: false, motivo: "la API no responde" }))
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
                {salud.ok && salud.datos
                  ? "Datos al día"
                  : salud.ok
                    ? "Faltan datos"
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
                      <span className={`badge ${s.tier === "A+" ? "ap" : s.tier === "A" ? "a" : "b"}`}>{s.tier}</span>
                    </div>
                    <div className="setup-meta">
                      <ClasePill clase={s.clase} />
                      <Dir d={s.direccion} />
                    </div>
                    <div className="metrics mono">
                      <div><span>Entrada</span><b>{precio(s.entrada)}</b></div>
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
                  <div className="chart-bar">
                    <div className="chart-title">
                      <strong>{nombreCorto(setupSel?.activo ?? chart?.activo ?? "", setupSel?.nombre ?? chart?.nombre)}</strong>
                      {setupSel && <span className={`badge ${setupSel.tier === "A+" ? "ap" : setupSel.tier === "A" ? "a" : "b"}`}>{setupSel.tier}</span>}
                      {setupSel && <Dir d={setupSel.direccion} />}
                    </div>
                    {setupSel && <div className="chart-kicker">{etiquetaClase(setupSel.clase)}</div>}
                  </div>
                  {setupSel && (
                    <div className="levels">
                      <div className="level-pill"><span>Entrada</span><b className="mono">{precio(setupSel.entrada)}</b></div>
                      <div className="level-pill sl"><span>Stop Loss</span><b className="mono">{precio(setupSel.stop)}</b></div>
                      <div className="level-pill tp"><span>Take Profit</span><b className="mono">{precio(setupSel.objetivo)}</b></div>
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
                  {chart && !chart.disponibilidad.disponible && (
                    <div className="empty warn">
                      Sin datos para {tf}. {motivo(chart.disponibilidad.motivo)}
                      {chart.disponibilidad.limite ? ` ${chart.disponibilidad.limite}` : ""}
                    </div>
                  )}
                  <Chart data={chart} />
                  {chart?.paso1 && (
                    <div className="paso1-grid">
                      <div className="mini"><span>COT</span>{frase(factor(chart.paso1.cot))}</div>
                      <div className="mini"><span>Estacionalidad</span>{frase(factor(chart.paso1.estacionalidad))}</div>
                      <div className="mini"><span>Valoración</span>{frase(factor(chart.paso1.valoracion))}</div>
                    </div>
                  )}
                </>
              )}
            </section>
          </div>
        )}

        {vista === "sesgos" && (
          <div className="page-island page-wrap">
            <header className="view-head">
              <div>
                <h1>Sesgos</h1>
                <p>COT, estacionalidad y valoración. Un sesgo neutral no se opera.</p>
              </div>
            </header>
            {DEMO || cargandoSesgos ? <SkeletonKpis /> : sesgos && (
              <div className="island kpi-row">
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
            <div className="island table-wrap sesgos-table">
              {DEMO || cargandoSesgos ? <SkeletonTabla /> : sesgos && (
                <>
                  <div className="sesgos-scroll" ref={sesgosScrollRef}>
                    <table className="table">
                      <colgroup>
                        <col className="col-clase" /><col className="col-activo" /><col className="col-sesgo" /><col className="col-fuerza" /><col />
                      </colgroup>
                      <thead>
                        <tr><th>Mercado</th><th>Activo</th><th>Sesgo</th><th>Fuerza</th><th>Por qué</th></tr>
                      </thead>
                      <tbody>
                        {sesgos.activos.filter(filtrarFila).map((f) => (
                          <tr key={`${f.clase}-${f.activo}`} onClick={() => abrir(f.activo)}>
                            <td><ClasePill clase={f.clase} /></td>
                            <td className="activo-cell"><strong>{nombreCorto(f.activo, f.nombre)}</strong></td>
                            <td><Dir d={f.sesgo} /></td>
                            <td><Fuerza fuerzaTxt={f.fuerza} puntos={f.puntuacion} /></td>
                            <td className="name">{razonSesgo(f)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    {neutrosAbiertos && (
                      <table className="table">
                        <colgroup>
                          <col className="col-clase" /><col className="col-activo" /><col className="col-sesgo" /><col className="col-fuerza" /><col />
                        </colgroup>
                        <tbody>
                          {sesgos.neutrales_filas.filter(filtrarFila).map((f) => (
                            <tr key={`${f.clase}-${f.activo}-n`} onClick={() => abrir(f.activo)}>
                              <td><ClasePill clase={f.clase} /></td>
                              <td className="activo-cell"><strong>{nombreCorto(f.activo, f.nombre)}</strong></td>
                              <td><Dir d="NEUTRAL" /></td>
                              <td>—</td>
                              <td className="name">{razonSesgo({ ...f, sesgo: "NEUTRAL" })}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    )}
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
          <div className="page-island page-wrap">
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
                options={grupos.map((g) => ({ id: g, label: g === "Todos" ? "Todos" : g }))}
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
                {DEMO || cargandoActivos ? <SkeletonTabla rows={10} /> : (
                  <table className="table">
                    <thead>
                      <tr>
                        <th>Activo</th><th>Mercado</th><th>Grupo</th><th>Sesgo</th><th>Fuerza</th>
                      </tr>
                    </thead>
                    <tbody>
                      {universo
                        .filter((u) => (clase === "Todos" || u.clase === clase)
                          && (grupo === "Todos" || u.grupo === grupo)
                          && (!q || u.simbolo.toUpperCase().includes(q.toUpperCase()) || u.nombre.toUpperCase().includes(q.toUpperCase()) || nombreCorto(u.simbolo, u.nombre).toUpperCase().includes(q.toUpperCase())))
                        .map((u) => {
                          const s = sesgoPorActivo.get(u.simbolo);
                          return (
                            <tr key={`${u.clase}-${u.simbolo}`} onClick={() => abrir(u.simbolo)}>
                              <td className="activo-cell"><strong>{nombreCorto(u.simbolo, u.nombre)}</strong></td>
                              <td><ClasePill clase={u.clase} /></td>
                              <td className="name">{u.grupo}</td>
                              <td><Dir d={s?.sesgo ?? "NEUTRAL"} /></td>
                              <td className="name nowrap">
                                {s?.fuerza ? <Fuerza fuerzaTxt={s.fuerza} puntos={s.puntuacion} /> : motivo(s?.motivo_neutral)}
                              </td>
                            </tr>
                          );
                        })}
                    </tbody>
                  </table>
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
                <button className="btn accent" onClick={() => { refrescarSalud(); void cargarSetups(); }}>Actualizar datos</button>
              )}
            </header>
            {DEMO ? (
              <>
                <SkeletonKpis />
                <SkeletonTabla rows={6} />
              </>
            ) : (
              <div className="adv-board">
                <section className="island status-strip">
                  <div className="status-kpi"><span>API</span><b>{salud.ok ? "Conectada" : (salud.motivo ?? "Sin conexión")}</b></div>
                  <div className="status-kpi"><span>COT</span><b>{salud.cot ?? "Sin datos"}</b></div>
                  <div className="status-kpi"><span>Precios</span><b>{salud.precios ?? "Caché local"}</b></div>
                  <div className="status-kpi"><span>Activos</span><b>{universo.length || "—"}</b></div>
                </section>
                <div className="adv-grid">
                  <section className="island adv-card">
                    <h2>Reglas</h2>
                    <div className="spec-list">
                      <div><b>Paso 1</b><span>COT, estacionalidad y valoración</span></div>
                      <div><b>Paso 2</b><span>Zonas de oferta y demanda</span></div>
                      <div><b>Frescura</b><span>Sin toques primero</span></div>
                      <div><b>Margen</b><span>Mínimo 1:3</span></div>
                      <div><b>Llegada</b><span>Mínimo 1:2</span></div>
                      <div><b>Neutral</b><span>No se opera</span></div>
                    </div>
                  </section>
                  <section className="island adv-card adv-card-mercados">
                    <h2>Mercados</h2>
                    <div className="spec-list">
                      <div><b>Futuros</b><span>Catálogo con COT</span></div>
                      <div><b>Hyperliquid</b><span>Perpetuos</span></div>
                      <div><b>Cruces</b><span>Pares de divisas</span></div>
                      <div><b>CFD</b><span>Ejecución en CFD</span></div>
                      <div><b>Sin COT</b><span>Sin informe COT</span></div>
                    </div>
                  </section>
                  <section className="island adv-card adv-wide">
                    <h2>Histórico</h2>
                    <div className="spec-row">
                      <div><b>1W 4D 2D 1D</b><span>Diario real</span></div>
                      <div><b>4H 1H</b><span>Yahoo 60m, 730 días</span></div>
                      <div><b>30m 10m 5m</b><span>Yahoo, 60 días</span></div>
                      <div><b>Intradía</b><span>Yahoo 1H 30m 5m</span></div>
                    </div>
                  </section>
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
