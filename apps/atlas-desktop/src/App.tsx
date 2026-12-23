import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "./api";
import Chart from "./Chart";
import Dropdown from "./Dropdown";
import { IconActivos, IconAvanzado, IconSesgos, IconSetups } from "./icons";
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
  return <span className={`clase ${cls}`}>{clase}</span>;
}

function Dir({ d }: { d: string }) {
  const key = d === "ALCISTA" || d === "BAJISTA" ? d : "NEUTRAL";
  return (
    <span className={`dir ${key}`}>
      <i />
      {etiquetaDir(d)}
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
  const [neutrosAbiertos, setNeutrosAbiertos] = useState(true);
  const [detalle, setDetalle] = useState<string | null>(null);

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
      api.sesgos().then(setSesgos).catch((e) => setError(String(e))).finally(() => setCargandoSesgos(false));
    }
    if (vista === "activos" || vista === "avanzado") {
      setCargandoActivos(true);
      api.activos().then((r) => setUniverso(r.universo)).catch((e) => setError(String(e))).finally(() => setCargandoActivos(false));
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
    api.chart(symbol, tf).then(setChart).catch((e) => setError(String(e)));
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
    && (!q || f.activo.toUpperCase().includes(q.toUpperCase()) || (f.nombre ?? "").toUpperCase().includes(q.toUpperCase()));

  return (
    <div className="app">
      <div className="shell">
        <aside className="island sidebar">
          <div className="wordmark"><i />ATLAS</div>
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
            <div className="status-pill"><Skeleton w="100%" h={14} r={999} /></div>
          ) : (
            <div className="status-pill">
              <span className={`dot ${salud.ok && salud.datos ? "" : "warn"}`} />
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
        </aside>

        <main className="main">
          {vista === "setups" && (
            <div className="setups-grid">
              <section className="island list-island" data-testid="setup-list">
                <input className="search" placeholder="Buscar activo" value={q} onChange={(e) => setQ(e.target.value)} />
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
                        <div className="setup-id">{s.activo} <ClasePill clase={s.clase} /></div>
                        <span className={`badge ${s.tier === "A+" ? "ap" : s.tier === "A" ? "a" : "b"}`}>{s.tier}</span>
                      </div>
                      <div className="setup-name">{nombreCorto(s.activo, s.nombre)}</div>
                      <div className="setup-meta"><Dir d={s.direccion} /></div>
                      <div className="metrics mono">
                        <div><span>Entrada</span><b>{precio(s.entrada)}</b></div>
                        <div><span>SL</span><b>{precio(s.stop)}</b></div>
                        <div><span>TP</span><b>{precio(s.objetivo)}</b></div>
                        <div><span>R:R</span><b>{rr(s.rr)}</b></div>
                      </div>
                      <div className="setup-context">{contextoSetup(s)}</div>
                    </article>
                  ))}
                </div>
              </section>

              <section className="island chart-island">
                {DEMO ? <SkeletonGrafico /> : (
                  <>
                    <div className="chart-bar">
                      <div className="chart-title">
                        <strong>{setupSel?.activo ?? chart?.activo ?? "—"}</strong>
                        <span>{nombreCorto(setupSel?.activo ?? chart?.activo ?? "", setupSel?.nombre ?? chart?.nombre)}</span>
                        {setupSel && <Dir d={setupSel.direccion} />}
                      </div>
                      <Dropdown
                        label=""
                        value={tf}
                        options={MARCOS.map((m) => ({ id: m, label: m }))}
                        onChange={(id) => setTf(id as Marco)}
                        testid="dd-tf"
                      />
                      <Dropdown
                        label="Mercados:"
                        value={clase}
                        options={MERCADOS}
                        onChange={setClase}
                        testid="dd-mercado"
                      />
                      <Dropdown
                        label="Sesgo:"
                        value={dir}
                        options={SESGOS_FILTRO}
                        onChange={setDir}
                        testid="dd-sesgo"
                      />
                    </div>
                    {setupSel && (
                      <div className="levels">
                        <div className="level-pill"><span>Entrada</span><b className="mono">{precio(setupSel.entrada)}</b></div>
                        <div className="level-pill"><span>Stop Loss</span><b className="mono">{precio(setupSel.stop)}</b></div>
                        <div className="level-pill"><span>Take Profit</span><b className="mono">{precio(setupSel.objetivo)}</b></div>
                        <div className="level-pill"><span>R:R</span><b className="mono">{rr(setupSel.rr)}</b></div>
                      </div>
                    )}
                    {chart && !chart.disponibilidad.disponible && (
                      <div className="empty warn">
                        Sin datos para {tf}. {motivo(chart.disponibilidad.motivo)}
                        {chart.disponibilidad.limite ? ` · ${chart.disponibilidad.limite}` : ""}
                      </div>
                    )}
                    <Chart data={chart} />
                    {chart?.paso1 && (
                      <div className="paso1-grid">
                        <div className="mini"><span>COT</span>{factor(chart.paso1.cot)}</div>
                        <div className="mini"><span>Estacionalidad</span>{factor(chart.paso1.estacionalidad)}</div>
                        <div className="mini"><span>Valoración</span>{factor(chart.paso1.valoracion)}</div>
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
                  <p>Paso 1: COT, estacionalidad y valoración. Un sesgo neutral no se opera.</p>
                </div>
              </header>
              {DEMO || cargandoSesgos ? <SkeletonKpis /> : sesgos && (
                <div className="kpi-row">
                  <div className="island kpi alc"><span>Alcistas</span><b>{sesgos.alcistas}</b></div>
                  <div className="island kpi baj"><span>Bajistas</span><b>{sesgos.bajistas}</b></div>
                  <div className="island kpi neu"><span>Neutrales</span><b>{sesgos.neutrales}</b></div>
                </div>
              )}
              <div className="island toolbar">
                <Dropdown label="Mercados:" value={clase} options={MERCADOS} onChange={setClase} testid="dd-mercado-sesgos" />
                <input className="search" placeholder="Buscar" value={q} onChange={(e) => setQ(e.target.value)} />
              </div>
              <div className="island table-wrap sesgos-table">
                {DEMO || cargandoSesgos ? <SkeletonTabla /> : sesgos && (
                  <>
                    <table className="table">
                      <colgroup>
                        <col className="col-clase" /><col className="col-activo" /><col className="col-sesgo" /><col className="col-fuerza" /><col />
                      </colgroup>
                      <thead>
                        <tr><th>Clase</th><th>Activo</th><th>Sesgo</th><th>Fuerza</th><th>Por qué</th></tr>
                      </thead>
                      <tbody>
                        {sesgos.activos.filter(filtrarFila).map((f) => (
                          <tr key={`${f.clase}-${f.activo}`} onClick={() => abrir(f.activo)}>
                            <td><ClasePill clase={f.clase} /></td>
                            <td className="activo-cell"><strong>{f.activo}</strong> <span className="name ellipsis" title={f.nombre}>{nombreCorto(f.activo, f.nombre)}</span></td>
                            <td><Dir d={f.sesgo} /></td>
                            <td>{f.fuerza ?? "—"}{f.puntuacion != null ? ` · ${f.puntuacion > 0 ? "+" : ""}${f.puntuacion}` : ""}</td>
                            <td className="name">{razonSesgo(f)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    <button className="neutros-toggle" onClick={() => setNeutrosAbiertos((v) => !v)}>
                      <span className={`chev ${neutrosAbiertos ? "open" : ""}`} />
                      {neutrosAbiertos ? "Ocultar" : "Mostrar"} {sesgos.neutrales} neutrales
                    </button>
                    {neutrosAbiertos && (
                      <table className="table">
                        <colgroup>
                          <col className="col-clase" /><col className="col-activo" /><col className="col-sesgo" /><col className="col-fuerza" /><col />
                        </colgroup>
                        <tbody>
                          {sesgos.neutrales_filas.filter(filtrarFila).map((f) => (
                            <tr key={`${f.clase}-${f.activo}-n`} onClick={() => abrir(f.activo)}>
                              <td><ClasePill clase={f.clase} /></td>
                              <td className="activo-cell"><strong>{f.activo}</strong> <span className="name ellipsis" title={f.nombre}>{nombreCorto(f.activo, f.nombre)}</span></td>
                              <td><Dir d="NEUTRAL" /></td>
                              <td>—</td>
                              <td className="name">{razonSesgo({ ...f, sesgo: "NEUTRAL" })}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    )}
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
                  <p>Universo operable con clase, grupo y sesgo actual.</p>
                </div>
              </header>
              <div className="island toolbar">
                <Dropdown label="Mercados:" value={clase} options={MERCADOS} onChange={setClase} testid="dd-mercado-activos" />
                <Dropdown
                  label="Grupo:"
                  value={grupo}
                  options={grupos.map((g) => ({ id: g, label: g === "Todos" ? "Todos" : g }))}
                  onChange={setGrupo}
                  testid="dd-grupo"
                />
                <input className="search" placeholder="Buscar" value={q} onChange={(e) => setQ(e.target.value)} />
              </div>
              <div className="island table-wrap activos-table">
                {DEMO || cargandoActivos ? <SkeletonTabla rows={10} /> : (
                  <table className="table">
                    <thead>
                      <tr>
                        <th>Activo</th><th>Clase</th><th>Grupo</th><th>Sesgo</th><th>Fuerza / estado</th>
                      </tr>
                    </thead>
                    <tbody>
                      {universo
                        .filter((u) => (clase === "Todos" || u.clase === clase)
                          && (grupo === "Todos" || u.grupo === grupo)
                          && (!q || u.simbolo.toUpperCase().includes(q.toUpperCase()) || u.nombre.toUpperCase().includes(q.toUpperCase())))
                        .map((u) => {
                          const s = sesgoPorActivo.get(u.simbolo);
                          return (
                            <tr key={`${u.clase}-${u.simbolo}`} onClick={() => abrir(u.simbolo)}>
                              <td className="activo-cell"><strong>{u.simbolo}</strong> <span className="name ellipsis" title={u.nombre}>{nombreCorto(u.simbolo, u.nombre)}</span></td>
                              <td><ClasePill clase={u.clase} /></td>
                              <td className="name">{u.grupo}</td>
                              <td><Dir d={s?.sesgo ?? "NEUTRAL"} /></td>
                              <td className="name nowrap" title={s?.fuerza ? fuerza(s.fuerza) : motivo(s?.motivo_neutral)}>{s?.fuerza ? `${fuerza(s.fuerza)}${s.puntuacion != null ? ` · ${s.puntuacion > 0 ? "+" : ""}${s.puntuacion}` : ""}` : motivo(s?.motivo_neutral)}</td>
                            </tr>
                          );
                        })}
                    </tbody>
                  </table>
                )}
              </div>
            </div>
          )}

          {vista === "avanzado" && (
            <div className="page-island page-wrap">
              <header className="view-head">
                <div>
                  <h1>Avanzado</h1>
                  <p>Estado local del motor, cobertura de mercados y reglas S&amp;D.</p>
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
                <>
                  <section className="status-strip">
                    <div className="status-kpi"><span>Estado API</span><b>{salud.ok ? "Conectada" : (salud.motivo ?? "Sin conexión")}</b></div>
                    <div className="status-kpi"><span>Último COT</span><b>{salud.cot ?? "sin datos"}</b></div>
                    <div className="status-kpi"><span>Últimos precios</span><b>{salud.precios ?? "caché local"}</b></div>
                    <div className="status-kpi"><span>Activos activos</span><b>{universo.length || "—"}</b></div>
                  </section>
                  <div className="adv-grid">
                    <section className="island adv-card">
                      <h2>Reglas del motor S&amp;D</h2>
                      <div className="rules">
                        <div><b>Paso 1.</b> COT, estacionalidad y valoración. Sesgo neutral: no se opera.</div>
                        <div><b>Paso 2.</b> Zonas RBR / DBR / RBD / DBD, base de 1 a 6 velas, salida explosiva.</div>
                        <div><b>Frescura.</b> Se priorizan zonas sin toques; un toque baja la calidad.</div>
                        <div><b>Margen.</b> Beneficio mínimo 1:3 desde la proximal.</div>
                        <div><b>Llegada.</b> En contra o lateral, recorrido limpio de al menos 1:2.</div>
                      </div>
                    </section>
                    <section className="island adv-card">
                      <h2>Cobertura y límites de histórico</h2>
                      <div className="kv">
                        <div><span>1W · 4D · 2D · 1D</span><b>Barras diarias reales</b></div>
                        <div><span>4H · 1H</span><b>Yahoo 60m · ~730 días</b></div>
                        <div><span>30m · 10m · 5m</span><b>Yahoo · ~60 días</b></div>
                        <div><span>Intradía</span><b>Yahoo 1H / 30m / 5m</b></div>
                      </div>
                      <p>Si falta intradía, ATLAS lo declara. No se fabrican velas.</p>
                      <p>Mercados: {etiquetaClase("FUT")}, {etiquetaClase("HL")}, {etiquetaClase("CRZ")}, {etiquetaClase("CFD")}, {etiquetaClase("S/COT")}.</p>
                      <p>ATLAS no envía órdenes ni se conecta a un bróker. Hyperliquid es solo ejecución: el análisis usa el activo de referencia con más historia.</p>
                    </section>
                  </div>
                </>
              )}
            </div>
          )}
        </main>
      </div>
      {error && !DEMO && <div className="error-toast">{error}</div>}
    </div>
  );
}
