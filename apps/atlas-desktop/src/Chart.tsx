import { useEffect, useRef } from "react";
import {
  ColorType,
  CrosshairMode,
  createChart,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from "lightweight-charts";
import type { ChartPayload, Vela, Zona } from "./types";

interface Props {
  data: ChartPayload | null;
}

function etiqueta(
  ctx: CanvasRenderingContext2D,
  texto: string,
  x: number,
  y: number,
  color: string,
) {
  ctx.font = "600 12px IBM Plex Sans, Segoe UI, sans-serif";
  const padX = 8;
  const w = ctx.measureText(texto).width + padX * 2;
  const h = 22;
  const top = y - h / 2;
  const sl = texto === "SL";
  ctx.fillStyle = sl ? "#3A2426" : "#33373C";
  roundRect(ctx, x, top, w, h, 6);
  ctx.fill();
  if (sl) {
    ctx.strokeStyle = "#FF6B6B";
    ctx.lineWidth = 1;
    roundRect(ctx, x + 0.5, top + 0.5, w - 1, h - 1, 6);
    ctx.stroke();
  }
  ctx.fillStyle = sl ? "#FFD0D0" : color;
  ctx.fillText(texto, x + padX, y + 4);
  return w;
}

function roundRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

function pintarZonas(
  canvas: HTMLCanvasElement,
  chart: IChartApi,
  series: ISeriesApi<"Candlestick">,
  zonas: Zona[],
  setup: ChartPayload["setup"],
  velas: Vela[],
) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const parent = canvas.parentElement;
  if (!parent) return;
  const w = parent.clientWidth;
  const h = parent.clientHeight;
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.floor(w * dpr);
  canvas.height = Math.floor(h * dpr);
  canvas.style.width = `${w}px`;
  canvas.style.height = `${h}px`;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);

  const t1 = velas[velas.length - 1]?.time;
  if (t1 == null) return;

  const visibles = zonas
    .filter((z) => !z.rota && z.toques <= 1 && (z.tier === "A+" || z.tier === "A" || z.tier === "B"))
    .sort((a, b) => b.calidad - a.calidad)
    .slice(0, 8);

  for (const z of visibles) {
    const x1 = chart.timeScale().timeToCoordinate(z.unix_inicio as UTCTimestamp);
    const x2 = chart.timeScale().timeToCoordinate(t1 as UTCTimestamp);
    const yP = series.priceToCoordinate(z.proximal);
    const yD = series.priceToCoordinate(z.distal);
    if (x1 == null || x2 == null || yP == null || yD == null) continue;
    const left = Math.min(x1, x2);
    const width = Math.max(8, Math.abs(x2 - x1));
    const top = Math.min(yP, yD);
    const height = Math.max(3, Math.abs(yD - yP));
    ctx.fillStyle = z.tipo === "demanda" ? "rgba(61,220,132,0.20)" : "rgba(255,107,107,0.20)";
    ctx.strokeStyle = z.tipo === "demanda" ? "#3DDC84" : "#FF6B6B";
    ctx.lineWidth = 1.5;
    ctx.fillRect(left, top, width, height);
    ctx.strokeRect(left, top, width, height);
  }

  if (!setup) return;
  const yE = series.priceToCoordinate(setup.entrada);
  const yS = series.priceToCoordinate(setup.stop);
  const yT = series.priceToCoordinate(setup.objetivo);
  if (yE == null || yS == null || yT == null) return;

  const escala = chart.priceScale("right").width() || 72;
  const xFin = Math.max(40, w - escala - 2);
  const marcas = [
    { y: Number(yE), texto: "Entrada", color: "#F7F4EF" },
    { y: Number(yS), texto: "SL", color: "#FF6B6B" },
    { y: Number(yT), texto: "TP", color: "#3DDC84" },
  ];
  const ultimo = velas[velas.length - 1];
  const yPrecio = ultimo ? series.priceToCoordinate(ultimo.close) : null;

  ctx.font = "600 12px IBM Plex Sans, Segoe UI, sans-serif";
  const pillH = 20;
  const minSep = pillH + 6;
  const entrada = marcas.find((m) => m.texto === "Entrada")!;
  const sl = marcas.find((m) => m.texto === "SL")!;
  const slALaIzquierda = Math.abs(sl.y - entrada.y) < minSep;
  const colocadas = marcas.map((m) => {
    const yy = Math.max(12, Math.min(h - 12, m.y));
    const ancho = ctx.measureText(m.texto).width + 16;
    const cercaDelPrecio = yPrecio != null && Math.abs(m.y - Number(yPrecio)) < 20;
    const derecha = Math.max(10, xFin - ancho - (cercaDelPrecio ? 86 : 14));
    const x = m.texto === "SL" && slALaIzquierda ? 10 : derecha;
    return { ...m, yy, x, ancho };
  });

  for (const m of colocadas) {
    ctx.strokeStyle = m.color;
    ctx.lineWidth = 1;
    ctx.setLineDash([5, 4]);
    ctx.beginPath();
    if (m.x <= 20) {
      ctx.moveTo(m.x + m.ancho + 6, m.y);
      ctx.lineTo(xFin, m.y);
    } else {
      ctx.moveTo(0, m.y);
      ctx.lineTo(Math.max(12, m.x - 6), m.y);
    }
    ctx.stroke();
    ctx.setLineDash([]);
  }
  for (const m of colocadas) {
    etiqueta(ctx, m.texto, m.x, m.yy, m.color);
  }
}

export default function Chart({ data }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const overlay = useRef<HTMLCanvasElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);

  useEffect(() => {
    if (!host.current) return;
    const chart = createChart(host.current, {
      layout: {
        background: { type: ColorType.Solid, color: "#23262A" },
        textColor: "#C8CCD1",
        fontFamily: "IBM Plex Sans, Segoe UI, sans-serif",
        fontSize: 12,
        attributionLogo: false,
      },
      grid: {
        vertLines: { color: "#2E3237" },
        horzLines: { color: "#2E3237" },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: "#636A73", width: 1, style: 2, labelBackgroundColor: "#33373C" },
        horzLine: { color: "#636A73", width: 1, style: 2, labelBackgroundColor: "#33373C" },
      },
      rightPriceScale: { borderColor: "#4A5058" },
      timeScale: { borderColor: "#4A5058", timeVisible: true, secondsVisible: false },
      autoSize: true,
    });
    const series = chart.addCandlestickSeries({
      upColor: "#3DDC84",
      downColor: "#FF6B6B",
      wickUpColor: "#3DDC84",
      wickDownColor: "#FF6B6B",
      borderVisible: false,
      priceLineVisible: false,
      lastValueVisible: true,
    });
    chartRef.current = chart;
    seriesRef.current = series;

    const redraw = () => {
      if (!overlay.current || !chartRef.current || !seriesRef.current || !data) return;
      pintarZonas(overlay.current, chartRef.current, seriesRef.current, data.zonas, data.setup, data.velas);
    };
    chart.timeScale().subscribeVisibleLogicalRangeChange(redraw);
    const ro = new ResizeObserver(redraw);
    ro.observe(host.current);
    return () => {
      ro.disconnect();
      chart.remove();
      chartRef.current = null;
      seriesRef.current = null;
    };
  }, [data]);

  useEffect(() => {
    const series = seriesRef.current;
    const chart = chartRef.current;
    if (!series || !chart || !data) return;
    const velas = data.velas.map((v) => ({
      time: v.time as UTCTimestamp,
      open: v.open,
      high: v.high,
      low: v.low,
      close: v.close,
    }));
    series.setData(velas);
    chart.timeScale().fitContent();
    if (overlay.current) {
      pintarZonas(overlay.current, chart, series, data.zonas, data.setup, data.velas);
    }
  }, [data]);

  return (
    <div className="chart-wrap" data-testid="chart">
      <div ref={host} style={{ position: "absolute", inset: 0 }} />
      <canvas ref={overlay} className="overlay" data-testid="chart-overlay" />
    </div>
  );
}
