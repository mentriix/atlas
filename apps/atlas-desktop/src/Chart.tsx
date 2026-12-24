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
  ctx.font = "600 11px IBM Plex Mono, IBM Plex Sans, monospace";
  const padX = 7;
  const w = ctx.measureText(texto).width + padX * 2;
  const h = 20;
  const top = y - h / 2;
  const sl = texto === "SL";
  const entrada = texto === "Entrada";
  const tp = texto === "TP";
  ctx.fillStyle = sl ? "#3A2422" : entrada ? "#3A2A18" : tp ? "#1C3326" : "#383633";
  ctx.fillRect(x, top, w, h);
  ctx.strokeStyle = sl ? "#FF6F61" : entrada ? "#FF8A00" : tp ? "#3DDC84" : "#4C4A46";
  ctx.lineWidth = 1;
  ctx.strokeRect(x + 0.5, top + 0.5, w - 1, h - 1);
  ctx.fillStyle = sl ? "#FFD0CC" : entrada ? "#FF8A00" : color;
  ctx.fillText(texto, x + padX, y + 4);
  return w;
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
  const etiquetadas = new Set(
    ["demanda", "oferta"]
      .map((tipo) => visibles.find((z) => z.tipo === tipo))
      .filter(Boolean),
  );

  const zonasCajas: Array<{ top: number; bottom: number }> = [];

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
    zonasCajas.push({ top, bottom: top + height });
    ctx.fillStyle = z.tipo === "demanda" ? "rgba(61,220,132,0.34)" : "rgba(255,111,97,0.34)";
    ctx.strokeStyle = z.tipo === "demanda" ? "#3DDC84" : "#FF6F61";
    ctx.lineWidth = 1.5;
    ctx.fillRect(left, top, width, height);
    ctx.strokeRect(left, top, width, height);
    if (etiquetadas.has(z) && width >= 72) {
      ctx.font = "600 10px IBM Plex Sans, sans-serif";
      ctx.fillStyle = z.tipo === "demanda" ? "#C8F5DC" : "#FFD2CC";
      const labelY = height >= 16 ? top + 13 : Math.max(12, top - 4);
      ctx.fillText(z.tipo === "demanda" ? "Demanda" : "Oferta", left + 8, labelY);
    }
  }

  if (!setup) return;
  const yE = series.priceToCoordinate(setup.entrada);
  const yS = series.priceToCoordinate(setup.stop);
  const yT = series.priceToCoordinate(setup.objetivo);
  if (yE == null || yS == null || yT == null) return;

  const escala = chart.priceScale("right").width() || 72;
  const xFin = Math.max(40, w - escala - 2);
  const marcas = [
    { y: Number(yE), texto: "Entrada", color: "#FF8A00" },
    { y: Number(yS), texto: "SL", color: "#FF6F61" },
    { y: Number(yT), texto: "TP", color: "#3DDC84" },
  ];
  const ultimo = velas[velas.length - 1];
  const yPrecio = ultimo ? series.priceToCoordinate(ultimo.close) : null;

  ctx.font = "600 11px IBM Plex Mono, IBM Plex Sans, monospace";
  const pillH = 20;
  const minSep = pillH + 6;
  const entrada = marcas.find((m) => m.texto === "Entrada")!;
  const sl = marcas.find((m) => m.texto === "SL")!;
  const slALaIzquierda = Math.abs(sl.y - entrada.y) < minSep;
  const colocadas = marcas.map((m) => {
    let yy = Math.max(12, Math.min(h - 12, m.y));
    const zona = zonasCajas.find((z) => m.y >= z.top - 8 && m.y <= z.bottom + 8);
    if (zona) yy = Math.max(12, Math.min(h - 12, zona.top - 14));
    const ancho = ctx.measureText(m.texto).width + 16;
    const cercaDelPrecio = yPrecio != null && Math.abs(m.y - Number(yPrecio)) < 20;
    const derecha = Math.max(10, xFin - ancho - (cercaDelPrecio ? 86 : 14));
    const x = m.texto === "SL" && slALaIzquierda ? 10 : derecha;
    return { ...m, yy, x, ancho };
  });

  const cajas = colocadas.map((m) => ({
    left: m.x - 3,
    right: m.x + m.ancho + 3,
    top: m.yy - 12,
    bottom: m.yy + 12,
  }));

  const tramos = (x0: number, x1: number, y: number) => {
    let partes: Array<[number, number]> = [[Math.min(x0, x1), Math.max(x0, x1)]];
    for (const caja of cajas) {
      if (y < caja.top || y > caja.bottom) continue;
      const siguientes: Array<[number, number]> = [];
      for (const [a, b] of partes) {
        if (caja.right <= a || caja.left >= b) {
          siguientes.push([a, b]);
          continue;
        }
        if (caja.left > a) siguientes.push([a, caja.left]);
        if (caja.right < b) siguientes.push([caja.right, b]);
      }
      partes = siguientes;
    }
    return partes.filter(([a, b]) => b - a > 2);
  };

  for (const m of colocadas) {
    ctx.strokeStyle = m.color;
    ctx.lineWidth = 1;
    ctx.setLineDash([5, 4]);
    const x0 = m.x <= 20 ? m.x + m.ancho + 6 : 0;
    const x1 = m.x <= 20 ? xFin : Math.max(12, m.x - 6);
    for (const [a, b] of tramos(x0, x1, m.y)) {
      ctx.beginPath();
      ctx.moveTo(a, m.y);
      ctx.lineTo(b, m.y);
      ctx.stroke();
    }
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
        background: { type: ColorType.Solid, color: "#302F2C" },
        textColor: "#D0CBC2",
        fontFamily: "IBM Plex Mono, IBM Plex Sans, monospace",
        fontSize: 11,
        attributionLogo: false,
      },
      grid: {
        vertLines: { visible: false, color: "#3A3834" },
        horzLines: { color: "#3A3834" },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: "#5E5B56", width: 1, style: 2, labelBackgroundColor: "#383633" },
        horzLine: { color: "#5E5B56", width: 1, style: 2, labelBackgroundColor: "#383633" },
      },
      rightPriceScale: { borderColor: "#4C4A46", scaleMargins: { top: 0.06, bottom: 0.08 } },
      timeScale: { borderColor: "#4C4A46", timeVisible: true, secondsVisible: false },
      autoSize: true,
    });
    const series = chart.addCandlestickSeries({
      upColor: "#3DDC84",
      downColor: "#FF6F61",
      wickUpColor: "#3DDC84",
      wickDownColor: "#FF6F61",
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
