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
  ctx.font = "11px Inter, sans-serif";
  const padX = 6;
  const w = ctx.measureText(texto).width + padX * 2;
  const h = 16;
  const top = y - h / 2;
  ctx.fillStyle = "rgba(8,9,12,0.82)";
  ctx.strokeStyle = color;
  ctx.lineWidth = 1;
  roundRect(ctx, x, top, w, h, 6);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = color;
  ctx.fillText(texto, x + padX, y + 3.5);
  return h;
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
    ctx.fillStyle = z.tipo === "demanda" ? "rgba(74,222,128,0.28)" : "rgba(255,122,122,0.28)";
    ctx.strokeStyle = z.tipo === "demanda" ? "#4ADE80" : "#FF7A7A";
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
  const line = (y: number, color: string) => {
    ctx.strokeStyle = color;
    ctx.lineWidth = 1;
    ctx.setLineDash([5, 4]);
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(xFin, y);
    ctx.stroke();
    ctx.setLineDash([]);
  };
  line(Number(yE), "#F5F5F7");
  line(Number(yS), "#FF7A7A");
  line(Number(yT), "#4ADE80");

  const marcas = [
    { y: Number(yE), texto: "Entrada", color: "#F5F5F7" },
    { y: Number(yS), texto: "SL", color: "#FF7A7A" },
    { y: Number(yT), texto: "TP", color: "#4ADE80" },
  ].sort((a, b) => a.y - b.y);

  const last = velas[velas.length - 1];
  const yLast = last ? series.priceToCoordinate(last.close) : null;
  const minSep = 26;
  const gap = 8;
  for (let i = 1; i < marcas.length; i++) {
    if (marcas[i].y - marcas[i - 1].y < minSep) {
      marcas[i].y = marcas[i - 1].y + minSep;
    }
  }
  if (yLast != null) {
    for (const m of marcas) {
      if (Math.abs(m.y - Number(yLast)) < 14) {
        m.y = Number(yLast) + 14 + gap;
      }
    }
    marcas.sort((a, b) => a.y - b.y);
    for (let i = 1; i < marcas.length; i++) {
      if (marcas[i].y - marcas[i - 1].y < minSep) {
        marcas[i].y = marcas[i - 1].y + minSep;
      }
    }
  }
  for (const m of marcas) {
    const yy = Math.max(12, Math.min(h - 12, m.y));
    etiqueta(ctx, m.texto, 10, yy, m.color);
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
        background: { type: ColorType.Solid, color: "#111318" },
        textColor: "#B4B4BE",
        fontFamily: "Inter, sans-serif",
      },
      grid: {
        vertLines: { color: "rgba(255,255,255,0.018)" },
        horzLines: { color: "rgba(255,255,255,0.018)" },
      },
      crosshair: { mode: CrosshairMode.Normal },
      rightPriceScale: { borderColor: "rgba(255,255,255,0.07)" },
      timeScale: { borderColor: "rgba(255,255,255,0.07)", timeVisible: true, secondsVisible: false },
      autoSize: true,
    });
    const series = chart.addCandlestickSeries({
      upColor: "#4ADE80",
      downColor: "#FF7A7A",
      wickUpColor: "#4ADE80",
      wickDownColor: "#FF7A7A",
      borderVisible: false,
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
