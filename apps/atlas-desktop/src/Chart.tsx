import { useEffect, useRef } from "react";
import {
  ColorType,
  CrosshairMode,
  createChart,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from "lightweight-charts";
import type { ChartPayload, Marco, Vela, Zona } from "./types";

interface Props {
  data: ChartPayload | null;
  marco: Marco;
}

const LOOKBACK: Record<Marco, number> = {
  "1W": 78,
  "4D": 110,
  "2D": 130,
  "1D": 140,
  "4H": 180,
  "1H": 200,
  "30m": 220,
  "10m": 240,
  "5m": 260,
};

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
  ctx.fillStyle = sl ? "#3A2422" : entrada ? "#3A2A18" : tp ? "#1C3326" : "#323232";
  ctx.fillRect(x, top, w, h);
  ctx.strokeStyle = sl ? "#FF6F61" : entrada ? "#FF9A1A" : tp ? "#3DDC84" : "#525252";
  ctx.lineWidth = 1;
  ctx.strokeRect(x + 0.5, top + 0.5, w - 1, h - 1);
  ctx.fillStyle = sl ? "#FFD0CC" : entrada ? "#FF9A1A" : color;
  ctx.fillText(texto, x + padX, y + 4);
  return w;
}

function cajaSolapa(
  a: { left: number; right: number; top: number; bottom: number },
  b: { left: number; right: number; top: number; bottom: number },
) {
  return !(a.right < b.left || a.left > b.right || a.bottom < b.top || a.top > b.bottom);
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

  const zonasCajas: Array<{ top: number; bottom: number; left: number; right: number }> = [];
  const escala = chart.priceScale("right").width() || 72;
  const xFin = Math.max(40, w - escala - 2);

  for (const z of visibles) {
    const x1raw = chart.timeScale().timeToCoordinate(z.unix_inicio as UTCTimestamp);
    const x2raw = chart.timeScale().timeToCoordinate(t1 as UTCTimestamp);
    const yP = series.priceToCoordinate(z.proximal);
    const yD = series.priceToCoordinate(z.distal);
    if (yP == null || yD == null) continue;
    const x1 = x1raw == null ? 8 : x1raw;
    const x2 = x2raw == null ? xFin : x2raw;
    const left = Math.max(0, Math.min(x1, x2));
    const right = Math.min(xFin, Math.max(x1, x2));
    const width = Math.max(8, right - left);
    const top = Math.min(yP, yD);
    const rawHeight = Math.max(3, Math.abs(yD - yP));
    const plotBottom = h - 34;
    if (top >= plotBottom) continue;
    const height = Math.min(rawHeight, plotBottom - top);
    zonasCajas.push({ top, bottom: top + height, left, right: left + width });
    ctx.fillStyle = z.tipo === "demanda" ? "rgba(61,220,132,0.34)" : "rgba(255,111,97,0.34)";
    ctx.strokeStyle = z.tipo === "demanda" ? "#3DDC84" : "#FF6F61";
    ctx.lineWidth = 1.5;
    ctx.fillRect(left, top, width, height);
    ctx.strokeRect(left, top, width, height);
    if (etiquetadas.has(z) && width >= 72) {
      ctx.font = "600 10px IBM Plex Sans, sans-serif";
      ctx.fillStyle = z.tipo === "demanda" ? "#C8F5DC" : "#FFD2CC";
      const nombre = z.tipo === "demanda" ? "Demanda" : "Oferta";
      const arriba = top - 6;
      const abajo = top + height + 12;
      const labelY = arriba >= 12 ? arriba : Math.min(h - 36, abajo);
      ctx.fillText(nombre, left + 8, labelY);
    }
  }

  if (!setup) return;
  const yE = series.priceToCoordinate(setup.entrada);
  const yS = series.priceToCoordinate(setup.stop);
  const yT = series.priceToCoordinate(setup.objetivo);
  if (yE == null || yS == null || yT == null) return;

  const marcas = [
    { y: Number(yE), texto: "Entrada", color: "#FF9A1A" },
    { y: Number(yS), texto: "SL", color: "#FF6F61" },
    { y: Number(yT), texto: "TP", color: "#3DDC84" },
  ];
  const ultimo = velas[velas.length - 1];

  ctx.font = "600 11px IBM Plex Mono, IBM Plex Sans, monospace";
  const pillH = 20;
  const colocadas: Array<{ y: number; texto: string; color: string; yy: number; x: number; ancho: number }> = [];

  for (const m of marcas) {
    const ancho = ctx.measureText(m.texto).width + 16;
    const xUltima = ultimo ? chart.timeScale().timeToCoordinate(ultimo.time as UTCTimestamp) : null;
    let x = Math.max(10, xFin - ancho - 14);
    if (m.texto === "TP" && xUltima != null) {
      x = Math.max(10, Number(xUltima) - ancho - 18);
    }
    let yy = Math.max(16, Math.min(h - 40, m.y));

    const caja = () => ({ left: x - 2, right: x + ancho + 2, top: yy - 12, bottom: yy + 12 });
    const zona = zonasCajas.find((z) => cajaSolapa(caja(), { ...z, top: z.top - 8, bottom: z.bottom + 8 }));
    if (zona) {
      const debajo = m.texto === "SL" || m.y > zona.bottom - 2;
      const arriba = zona.top - 18;
      const abajo = zona.bottom + 18;
      if (debajo && abajo <= h - 40) yy = abajo;
      else if (arriba >= 16) yy = arriba;
      else yy = Math.min(h - 40, abajo);
    }

    for (const prev of colocadas) {
      if (Math.abs(yy - prev.yy) < pillH + 6 && Math.abs(x - prev.x) < 90) {
        yy = m.texto === "SL" ? prev.yy + pillH + 8 : prev.yy - (pillH + 8);
      }
    }
    yy = Math.max(16, Math.min(h - 40, yy));

    const sigueDentro = zonasCajas.some((z) => cajaSolapa(caja(), { ...z, top: z.top - 4, bottom: z.bottom + 4 }));
    if (sigueDentro) {
      const zonaCerca = zonasCajas.find((z) => cajaSolapa(caja(), { ...z, top: z.top - 4, bottom: z.bottom + 4 }));
      if (zonaCerca) {
        yy = m.texto === "SL"
          ? Math.min(h - 40, zonaCerca.bottom + 18)
          : Math.max(16, zonaCerca.top - 18);
      }
    }

    colocadas.push({ ...m, yy, x, ancho });
  }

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
    if (Math.abs(m.yy - m.y) > 4) {
      ctx.beginPath();
      ctx.moveTo(m.x + m.ancho / 2, m.yy + (m.yy < m.y ? 10 : -10));
      ctx.lineTo(m.x + m.ancho / 2, m.y);
      ctx.stroke();
    }
  }
  for (const m of colocadas) {
    etiqueta(ctx, m.texto, m.x, m.yy, m.color);
  }
}

function preciosEscala(data: ChartPayload): number[] {
  if (!data.setup) return [];
  return [data.setup.entrada, data.setup.stop, data.setup.objetivo, data.setup.proximal, data.setup.distal]
    .filter((n) => Number.isFinite(n));
}

export default function Chart({ data, marco }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const overlay = useRef<HTMLCanvasElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);

  useEffect(() => {
    if (!host.current) return;
    const chart = createChart(host.current, {
      layout: {
        background: { type: ColorType.Solid, color: "#1E1E1C" },
        textColor: "#D8D2C6",
        fontFamily: "IBM Plex Mono, IBM Plex Sans, monospace",
        fontSize: 11,
        attributionLogo: false,
      },
      grid: {
        vertLines: { visible: false, color: "#2C2C2C" },
        horzLines: { color: "#2C2C2A" },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: "#6A6A64", width: 1, style: 2, labelBackgroundColor: "#2C2C28" },
        horzLine: { color: "#6A6A64", width: 1, style: 2, labelBackgroundColor: "#2C2C28" },
      },
      rightPriceScale: { borderColor: "#3A3A36", scaleMargins: { top: 0.08, bottom: 0.16 } },
      timeScale: { borderColor: "#3A3A36", timeVisible: true, secondsVisible: false },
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
    const extra = preciosEscala(data);
    series.applyOptions({
      autoscaleInfoProvider: (original: () => { priceRange: { minValue: number; maxValue: number } } | null) => {
        const base = original();
        if (!base || extra.length === 0) return base;
        const minValue = Math.min(base.priceRange.minValue, ...extra);
        const maxValue = Math.max(base.priceRange.maxValue, ...extra);
        const pad = Math.max((maxValue - minValue) * 0.04, 1);
        return { priceRange: { minValue: minValue - pad, maxValue: maxValue + pad } };
      },
    });
    const lookback = LOOKBACK[marco] ?? 140;
    const from = Math.max(0, velas.length - lookback);
    chart.timeScale().setVisibleLogicalRange({ from: from - 0.5, to: velas.length + 2 });
    if (overlay.current) {
      pintarZonas(overlay.current, chart, series, data.zonas, data.setup, data.velas);
    }
  }, [data, marco]);

  return (
    <div className="chart-wrap" data-testid="chart">
      <div ref={host} style={{ position: "absolute", inset: 0 }} />
      <canvas ref={overlay} className="overlay" data-testid="chart-overlay" />
    </div>
  );
}
