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
    ctx.fillStyle = z.tipo === "demanda" ? "rgba(74,222,128,0.38)" : "rgba(255,122,122,0.38)";
    ctx.strokeStyle = z.tipo === "demanda" ? "#4ADE80" : "#FF7A7A";
    ctx.lineWidth = 2;
    ctx.fillRect(left, top, width, height);
    ctx.strokeRect(left, top, width, height);
  }

  if (!setup) return;
  const yE = series.priceToCoordinate(setup.entrada);
  const yS = series.priceToCoordinate(setup.stop);
  const yT = series.priceToCoordinate(setup.objetivo);
  const xL = chart.timeScale().timeToCoordinate(setup.unix_inicio as UTCTimestamp);
  const xR = chart.timeScale().timeToCoordinate(t1 as UTCTimestamp);
  if (yE == null || yS == null || yT == null) return;

  const line = (y: number, color: string, label: string) => {
    ctx.strokeStyle = color;
    ctx.lineWidth = 1;
    ctx.setLineDash([4, 3]);
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(w, y);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = color;
    ctx.font = "11px Inter, sans-serif";
    ctx.fillText(label, 8, y - 4);
  };
  line(yE, "#F5F5F7", "Entrada");
  line(yS, "#FF7A7A", "SL");
  line(yT, "#4ADE80", "TP");

  if (xL != null && xR != null) {
    const left = Math.min(xL, xR);
    const width = Math.max(12, Math.abs(xR - xL));
    const top = Math.min(yE, yT);
    const height = Math.abs(yT - yE);
    ctx.fillStyle = setup.direccion === "ALCISTA" ? "rgba(74,222,128,0.08)" : "rgba(255,122,122,0.08)";
    ctx.fillRect(left, top, width, height);
    const riskTop = Math.min(yE, yS);
    ctx.fillStyle = "rgba(255,122,122,0.10)";
    ctx.fillRect(left, riskTop, width, Math.abs(yS - yE));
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
        background: { type: ColorType.Solid, color: "#0A0A0C" },
        textColor: "#B4B4BE",
        fontFamily: "Inter, sans-serif",
      },
      grid: {
        vertLines: { color: "#1B1B21" },
        horzLines: { color: "#1B1B21" },
      },
      crosshair: { mode: CrosshairMode.Normal },
      rightPriceScale: { borderColor: "#32323C" },
      timeScale: { borderColor: "#32323C", timeVisible: true, secondsVisible: false },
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
