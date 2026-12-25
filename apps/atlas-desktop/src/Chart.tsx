import { useEffect, useRef, useState } from "react";
import {
  ColorType,
  CrosshairMode,
  createChart,
  type IChartApi,
  type ISeriesApi,
  type MouseEventParams,
  type Time,
  type UTCTimestamp,
} from "lightweight-charts";
import { esMarcoIntradia, mensajeSinVelas, normalizarVelas } from "./chartMath";
import { decimalEs } from "./traducir";
import type { ChartPayload, Marco, Vela } from "./types";
import ChartErrorBoundary from "./ui/ChartErrorBoundary";
import { LOOKBACK, preciosEscala, ZonasPrimitive } from "./zonasPrimitive";

interface Props {
  data: ChartPayload | null;
  marco: Marco;
  encuadre?: "precio" | "setup";
  loading?: boolean;
  simbolo?: string | null;
}

interface OhlcVista {
  fecha: string;
  open: number;
  high: number;
  low: number;
  close: number;
}

const BULL = "#089981";
const BEAR = "#F23645";
const FONT_CHART = "Geist Mono Variable, Geist Mono, ui-monospace, monospace";
const RIGHT_OFFSET = 12;

function formatoPrecio(n: number) {
  const abs = Math.abs(n);
  const dec = abs >= 1000 ? 2 : abs >= 100 ? 2 : abs >= 1 ? 4 : 5;
  return decimalEs(n, dec);
}

const MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"];

function fechaDe(time: Time): Date {
  if (typeof time === "number") return new Date(time * 1000);
  if (typeof time === "string") return new Date(time);
  return new Date(Date.UTC(time.year, time.month - 1, time.day));
}

function formatoEjeTiempo(time: Time, marco: Marco): string {
  const d = fechaDe(time);
  if (!esMarcoIntradia(marco)) return `${d.getUTCDate()} ${MESES[d.getUTCMonth()]}`;
  const hh = String(d.getUTCHours()).padStart(2, "0");
  const mm = String(d.getUTCMinutes()).padStart(2, "0");
  return `${d.getUTCDate()} ${MESES[d.getUTCMonth()]} ${hh}:${mm}`;
}

function tiempoUnix(time: Time): number | null {
  if (typeof time === "number") return time;
  if (typeof time === "string") return Math.floor(new Date(time).getTime() / 1000);
  return Math.floor(Date.UTC(time.year, time.month - 1, time.day) / 1000);
}

function velaDeTiempo(velas: Vela[], time: Time): Vela | null {
  const unix = tiempoUnix(time);
  if (unix == null) return null;
  return velas.find((v) => v.time === unix) ?? null;
}

function ChartCanvas({ data, marco, encuadre = "setup", loading = false, simbolo }: Props) {
  const wrap = useRef<HTMLDivElement>(null);
  const host = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const primitiveRef = useRef<ZonasPrimitive | null>(null);
  const dataRef = useRef(data);
  const marcoRef = useRef(marco);
  const velasRef = useRef<Vela[]>([]);
  const [ohlc, setOhlc] = useState<OhlcVista | null>(null);
  const [fallo, setFallo] = useState<string | null>(null);
  dataRef.current = data;
  marcoRef.current = marco;

  const velas = normalizarVelas(data?.velas);
  velasRef.current = velas;
  const sinVelas = Boolean(data) && (velas.length === 0 || data?.disponibilidad?.disponible === false);

  useEffect(() => {
    if (!host.current || !wrap.current) return;
    const chart = createChart(host.current, {
      layout: {
        background: { type: ColorType.Solid, color: "#1B1B1B" },
        textColor: "#9A9A9A",
        fontFamily: FONT_CHART,
        fontSize: 12,
        attributionLogo: false,
      },
      localization: {
        locale: "es-ES",
        priceFormatter: (valor: number) => formatoPrecio(valor),
      },
      grid: {
        vertLines: { visible: true, color: "#222222", style: 0 },
        horzLines: { visible: true, color: "#262626", style: 0 },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: "#4A4A4A", width: 1, style: 2, labelBackgroundColor: "#313131" },
        horzLine: { color: "#4A4A4A", width: 1, style: 2, labelBackgroundColor: "#313131" },
      },
      rightPriceScale: {
        visible: true,
        borderVisible: true,
        borderColor: "#323232",
        scaleMargins: { top: 0.08, bottom: 0.08 },
        minimumWidth: 72,
        entireTextOnly: true,
      },
      timeScale: {
        borderColor: "#323232",
        timeVisible: esMarcoIntradia(marcoRef.current),
        secondsVisible: false,
        rightOffset: RIGHT_OFFSET,
        tickMarkFormatter: (time: Time) => formatoEjeTiempo(time, marcoRef.current),
      },
      autoSize: false,
      width: Math.max(1, wrap.current.clientWidth),
      height: Math.max(1, wrap.current.clientHeight),
    });
    const series = chart.addCandlestickSeries({
      upColor: BULL,
      downColor: BEAR,
      wickUpColor: BULL,
      wickDownColor: BEAR,
      borderVisible: true,
      borderUpColor: BULL,
      borderDownColor: BEAR,
      priceLineVisible: false,
      lastValueVisible: false,
    });
    const primitive = new ZonasPrimitive();
    series.attachPrimitive(primitive);
    chartRef.current = chart;
    seriesRef.current = series;
    primitiveRef.current = primitive;

    const onCrosshair = (param: MouseEventParams<Time>) => {
      const payload = dataRef.current;
      if (!payload || param.time == null) {
        setOhlc(null);
        return;
      }
      const vela = velaDeTiempo(velasRef.current, param.time);
      if (!vela) {
        setOhlc(null);
        return;
      }
      setOhlc({
        fecha: formatoEjeTiempo(vela.time as UTCTimestamp, marcoRef.current),
        open: vela.open,
        high: vela.high,
        low: vela.low,
        close: vela.close,
      });
    };
    chart.subscribeCrosshairMove(onCrosshair);
    const ajustar = () => {
      if (!wrap.current || !chartRef.current) return;
      const w = Math.max(1, wrap.current.clientWidth);
      const h = Math.max(1, wrap.current.clientHeight);
      chartRef.current.applyOptions({ width: w, height: h });
    };
    const ro = new ResizeObserver(ajustar);
    ro.observe(wrap.current);
    ro.observe(host.current);
    ajustar();
    return () => {
      ro.disconnect();
      chart.unsubscribeCrosshairMove(onCrosshair);
      series.detachPrimitive(primitive);
      chart.remove();
      chartRef.current = null;
      seriesRef.current = null;
      primitiveRef.current = null;
      setOhlc(null);
    };
  }, []);

  useEffect(() => {
    const series = seriesRef.current;
    const chart = chartRef.current;
    const primitive = primitiveRef.current;
    if (!series || !chart || !primitive) return;
    setFallo(null);
    chart.timeScale().applyOptions({
      timeVisible: esMarcoIntradia(marco),
      secondsVisible: false,
    });
    if (!data) {
      try {
        series.setData([]);
      } catch {
        /* el gráfico vacío no debe tumbar la vista */
      }
      primitive.setVista({ data: null, marco, encuadre, velas: [], formatoPrecio });
      return;
    }
    const limpias = normalizarVelas(data.velas);
    if (!limpias.length || data.disponibilidad?.disponible === false) {
      try {
        series.setData([]);
      } catch {
        /* sin velas locales */
      }
      primitive.setVista({ data: null, marco, encuadre, velas: [], formatoPrecio });
      return;
    }
    try {
      series.setData(limpias.map((v) => ({
        time: v.time as UTCTimestamp,
        open: v.open,
        high: v.high,
        low: v.low,
        close: v.close,
      })));
      const extra = preciosEscala(data, marco, encuadre, limpias);
      series.applyOptions({
        autoscaleInfoProvider: () => {
          if (extra.length === 0) return null;
          const minValue = Math.min(...extra);
          const maxValue = Math.max(...extra);
          const pad = Math.max((maxValue - minValue) * 0.04, 0.2);
          return { priceRange: { minValue: minValue - pad, maxValue: maxValue + pad } };
        },
      });
      const lookback = LOOKBACK[marco] ?? 140;
      const from = Math.max(0, limpias.length - lookback);
      chart.timeScale().setVisibleLogicalRange({ from: from - 2.5, to: limpias.length + RIGHT_OFFSET });
      primitive.setVista({ data, marco, encuadre, velas: limpias, formatoPrecio });
    } catch (e) {
      setFallo(e instanceof Error ? e.message : "No se pudo pintar el gráfico");
      try {
        series.setData([]);
      } catch {
        /* ignore */
      }
    }
  }, [data, marco, encuadre]);

  const vacio = !simbolo && !data;
  const mensaje = fallo
    ?? (sinVelas ? mensajeSinVelas(marco) : null)
    ?? (vacio ? "Sin activo seleccionado" : null);

  return (
    <div className={`chart-wrap ${data && !sinVelas ? "" : "is-empty"}`} data-testid="chart" ref={wrap}>
      <div ref={host} className="chart-host" />
      <div className={`ohlc-legend ${ohlc ? "is-on" : ""}`} aria-hidden={!ohlc}>
        {ohlc ? (
          <>
            <span className="ohlc-date">{ohlc.fecha}</span>
            <span><i>A</i> {formatoPrecio(ohlc.open)}</span>
            <span><i>M</i> {formatoPrecio(ohlc.high)}</span>
            <span><i>m</i> {formatoPrecio(ohlc.low)}</span>
            <span className={ohlc.close >= ohlc.open ? "tone-bull" : "tone-bear"}><i>C</i> {formatoPrecio(ohlc.close)}</span>
          </>
        ) : null}
      </div>
      {loading ? <div className="chart-loading" data-testid="chart-loading">Cargando gráfico…</div> : null}
      {mensaje && !loading ? <div className="chart-empty">{mensaje}</div> : null}
    </div>
  );
}

export default function Chart(props: Props) {
  return (
    <ChartErrorBoundary
      fallback={(
        <div className="chart-wrap is-empty" data-testid="chart">
          <div className="chart-empty">{mensajeSinVelas(props.marco)}</div>
        </div>
      )}
    >
      <ChartCanvas {...props} />
    </ChartErrorBoundary>
  );
}
