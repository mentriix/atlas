import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "./api";
import Chart from "./Chart";
import { factor, fuerza, motivo, precio } from "./traducir";
import {
  CLASES,
  MARCOS,
  type ChartPayload,
  type Clase,
  type FilaSesgo,
  type Marco,
  type Setup,
  type Vista,
} from "./types";

function ClasePill({ clase }: { clase: Clase }) {
  const cls = clase === "S/COT" ? "SCOT" : clase;
  return <span className={`clase ${cls}`}>{clase}</span>;
}

function Dir({ d }: { d: string }) {
  if (d === "ALCISTA") return <span className="dir ALCISTA">▲ ALCISTA</span>;
  if (d === "BAJISTA") return <span className="dir BAJISTA">▼ BAJISTA</span>;
  return <span className="dir NEUTRAL">— NEUTRAL</span>;
}

export default function App() {
  const [vista, setVista] = useState<Vista>("setups");
  const [tf, setTf] = useState<Marco>("1D");
  const [clase, setClase] = useState<(typeof CLASES)[number]>("Todos");
  const [dir, setDir] = useState<"Todos" | "Alcista" | "Bajista">("Todos");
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
  const [salud, setSalud] = useState<{ al_dia: boolean; cot?: string | null }>({ al_dia: false });
  const [error, setError] = useState<string | null>(null);
  const [cargando, setCargando] = useState(false);
  const [cargandoSesgos, setCargandoSesgos] = useState(false);
  const [paso1abierto, setPaso1abierto] = useState(false);
  const [detalle, setDetalle] = useState<string | null>(null);

  useEffect(() => {
    api.health()
      .then((h) => setSalud({ al_dia: h.al_dia, cot: h.estado?.cot?.ultimo_disponible ?? null }))
      .catch(() => setSalud({ al_dia: false }));
  }, []);

  const cargarSetups = useCallback(async () => {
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
    if (vista === "sesgos") {
      setCargandoSesgos(true);
      api.sesgos().then(setSesgos).catch((e) => setError(String(e))).finally(() => setCargandoSesgos(false));
    }
    if (vista === "activos") {
      api.activos().then((r) => setUniverso(r.universo)).catch((e) => setError(String(e)));
    }
  }, [vista]);

  useEffect(() => {
    const symbol = detalle ?? sel;
    if (!symbol) {
      setChart(null);
      return;
    }
    if (vista !== "setups" && !detalle) return;
    api.chart(symbol, tf).then(setChart).catch((e) => setError(String(e)));
  }, [sel, detalle, tf, vista]);

  const setupSel = useMemo(() => setups.find((s) => s.activo === sel) ?? null, [setups, sel]);

  return (
    <div className="app">
      <header className="top">
        <div className="wordmark">atlas</div>
        <nav className="nav">
          {(["setups", "sesgos", "activos"] as Vista[]).map((v) => (
            <button key={v} className={vista === v ? "activo" : ""} onClick={() => { setVista(v); setDetalle(null); }}>
              {v === "setups" ? "Setups" : v === "sesgos" ? "Sesgos" : "Activos"}
            </button>
          ))}
          <button className={vista === "avanzado" ? "activo" : ""} onClick={() => setVista("avanzado")}>
            Avanzado
          </button>
        </nav>
        <div className="status">
          <span className={`dot ${salud.al_dia ? "" : "warn"}`} />
          {salud.al_dia ? "Al día" : "Revisar datos"}
          {salud.cot ? <span>COT {salud.cot}</span> : null}
        </div>
      </header>

      {vista === "setups" && (
        <>
          <div className="filters">
            <div className="pills">
              {MARCOS.map((m) => (
                <button key={m} className={`pill ${tf === m ? "on" : ""}`} onClick={() => setTf(m)}>{m}</button>
              ))}
            </div>
            <div className="pills">
              {CLASES.map((c) => (
                <button key={c} className={`pill ${clase === c ? "on" : ""}`} onClick={() => setClase(c)}>{c}</button>
              ))}
            </div>
            <div className="pills">
              {(["Todos", "Alcista", "Bajista"] as const).map((d) => (
                <button key={d} className={`pill ${dir === d ? "on" : ""}`} onClick={() => setDir(d)}>{d}</button>
              ))}
            </div>
            <input className="search" placeholder="Buscar" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          <div className="workspace">
            <aside className="list" data-testid="setup-list">
              {cargando && setups.length === 0 && <div className="empty">Cargando…</div>}
              {!cargando && setups.length === 0 && (
                <div className="empty">Sin setups en {tf}. Hace falta sesgo alineado, zona fresca y R ≥ 1:3.</div>
              )}
              {setups.map((s) => (
                <div
                  key={s.activo}
                  className={`row ${s.direccion === "ALCISTA" ? "alcista" : "bajista"} ${sel === s.activo ? "sel" : ""}`}
                  onClick={() => setSel(s.activo)}
                  data-testid={`setup-${s.activo}`}
                >
                  <div className="id">
                    {s.activo} <ClasePill clase={s.clase} />
                    <span className="name">{s.nombre}</span>
                  </div>
                  <span className={`badge ${s.tier === "A+" ? "ap" : s.tier === "A" ? "a" : "b"}`}>{s.tier}</span>
                  <div className="meta"><Dir d={s.direccion} /></div>
                  <div className="nums mono">
                    <span>E {precio(s.entrada)}</span>
                    <span>SL {precio(s.stop)}</span>
                    <span>TP {precio(s.objetivo)}</span>
                    <span className="rr">{s.rr.toFixed(1)}R</span>
                  </div>
                  <div className="meta">{s.razon}</div>
                </div>
              ))}
            </aside>
            <section className="hero">
              {chart && !chart.disponibilidad.disponible && (
                <div className="empty warn">
                  Sin datos para {tf}. {motivo(chart.disponibilidad.motivo)}
                  {chart.disponibilidad.limite ? ` · ${chart.disponibilidad.limite}` : ""}
                </div>
              )}
              {setupSel && (
                <div className="strip">
                  <div><div className="k">Entrada</div><div className="v">{precio(setupSel.entrada)}</div></div>
                  <div><div className="k">SL</div><div className="v">{precio(setupSel.stop)}</div></div>
                  <div><div className="k">TP</div><div className="v">{precio(setupSel.objetivo)}</div></div>
                  <div><div className="k">R:R</div><div className="v">{setupSel.rr.toFixed(2)}</div></div>
                  <div><Dir d={setupSel.direccion} /></div>
                </div>
              )}
              <Chart data={chart} />
              {chart?.paso1 && (
                <details className="paso1" open={paso1abierto} onToggle={(e) => setPaso1abierto((e.target as HTMLDetailsElement).open)}>
                  <summary>Paso 1 · {chart.paso1.sesgo}{chart.paso1.fuerza ? ` · ${fuerza(chart.paso1.fuerza)}` : ""}</summary>
                  <div className="grid">
                    <div><span>COT</span>{factor(chart.paso1.cot)}</div>
                    <div><span>Estacionalidad</span>{factor(chart.paso1.estacionalidad)}</div>
                    <div><span>Valoración</span>{factor(chart.paso1.valoracion)}</div>
                  </div>
                </details>
              )}
            </section>
          </div>
        </>
      )}

      {vista === "sesgos" && (
        <div className="page">
          <div className="filters" style={{ margin: "-16px -20px 16px" }}>
            <div className="pills">
              {CLASES.map((c) => (
                <button key={c} className={`pill ${clase === c ? "on" : ""}`} onClick={() => setClase(c)}>{c}</button>
              ))}
            </div>
            <input className="search" placeholder="Buscar" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          {cargandoSesgos && <div className="empty">Cargando sesgos…</div>}
          {sesgos && (
            <>
              <div className="summary">
                {sesgos.alcistas} ALCISTA · {sesgos.bajistas} BAJISTA · {sesgos.neutrales} NEUTRAL
              </div>
              <table className="table">
                <thead>
                  <tr>
                    <th>Clase</th><th>Activo</th><th>Sesgo</th><th>Fuerza</th><th>Por qué</th>
                  </tr>
                </thead>
                <tbody>
                  {sesgos.activos
                    .filter((f) => (clase === "Todos" || f.clase === clase) && (!q || f.activo.toUpperCase().includes(q.toUpperCase()) || (f.nombre ?? "").toUpperCase().includes(q.toUpperCase())))
                    .map((f) => (
                      <tr key={`${f.clase}-${f.activo}`} onClick={() => { setDetalle(f.activo); setVista("setups"); setSel(f.activo); }}>
                        <td><ClasePill clase={f.clase} /></td>
                        <td><strong>{f.activo}</strong> <span className="name">{f.nombre}</span></td>
                        <td><Dir d={f.sesgo} /></td>
                        <td>{f.fuerza ?? "—"} {f.puntuacion != null ? `· ${f.puntuacion > 0 ? "+" : ""}${f.puntuacion}` : ""}</td>
                        <td className="name">{[
                          f.cot ? `COT ${factor(f.cot)}` : null,
                          f.estacionalidad ? `estacionalidad ${factor(f.estacionalidad)}` : null,
                          f.valoracion ? `valoración ${factor(f.valoracion)}` : null,
                        ].filter(Boolean).join(" · ")}</td>
                      </tr>
                    ))}
                </tbody>
              </table>
              <details className="neutros">
                <summary>{sesgos.neutrales} neutrales</summary>
                <table className="table">
                  <tbody>
                    {sesgos.neutrales_filas
                      .filter((f) => clase === "Todos" || f.clase === clase)
                      .map((f) => (
                        <tr key={`${f.clase}-${f.activo}-n`} onClick={() => { setDetalle(f.activo); setSel(f.activo); setVista("setups"); }}>
                          <td><ClasePill clase={f.clase} /></td>
                          <td>{f.activo}</td>
                          <td><Dir d="NEUTRAL" /></td>
                          <td className="name">{motivo(f.motivo_neutral)}</td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </details>
            </>
          )}
        </div>
      )}

      {vista === "activos" && (
        <div className="page">
          <div className="filters" style={{ margin: "-16px -20px 16px" }}>
            <div className="pills">
              {CLASES.map((c) => (
                <button key={c} className={`pill ${clase === c ? "on" : ""}`} onClick={() => setClase(c)}>{c}</button>
              ))}
            </div>
            <input className="search" placeholder="Buscar" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          <table className="table">
            <thead><tr><th>Clase</th><th>Activo</th><th>Grupo</th></tr></thead>
            <tbody>
              {universo
                .filter((u) => (clase === "Todos" || u.clase === clase) && (!q || u.simbolo.toUpperCase().includes(q.toUpperCase()) || u.nombre.toUpperCase().includes(q.toUpperCase())))
                .map((u) => (
                  <tr key={`${u.clase}-${u.simbolo}`} onClick={() => { setDetalle(u.simbolo); setSel(u.simbolo); setVista("setups"); }}>
                    <td><ClasePill clase={u.clase} /></td>
                    <td><strong>{u.simbolo}</strong> <span className="name">{u.nombre}</span></td>
                    <td className="name">{u.grupo}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      )}

      {vista === "avanzado" && (
        <div className="page">
          <p className="summary">Estado de datos, reglas y límites de marcos. ATLAS no envía órdenes.</p>
          <div className="paso1">
            <div className="grid">
              <div><span>API</span>{salud.al_dia ? "Al día" : "Revisar datos"}</div>
              <div><span>COT</span>{salud.cot ?? "sin datos"}</div>
              <div><span>Intradía</span>Yahoo 1H ~730d · 30m/5m ~60d</div>
            </div>
          </div>
        </div>
      )}

      {error && <div className="empty warn">{error}</div>}
    </div>
  );
}
