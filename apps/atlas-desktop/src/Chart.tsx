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

const GUTTER = 132;

function etiqueta(
  ctx: CanvasRenderingContext2D,
  texto: string,
  x: number,
  y: number,
  color: string,
) {
  ctx.font = "600 10px IBM Plex Mono, IBM Plex Sans, monospace";
  const padX = 6;
  const w = ctx.measureText(texto).width + padX * 2;
  const h = 16;
  const top = y - h / 2;
  const sl = texto === "SL";
  const entrada = texto === "Entrada";
  const tp = texto === "TP";
  ctx.fillStyle = sl ? "#3F302C" : entrada ? "#3A3733" : tp ? "#2C3830" : "#3A3733";
  ctx.fillRect(x, top, w, h);
  ctx.strokeStyle = sl ? "#FF6F61" : entrada ? "#FF9A1A" : tp ? "#3DDC84" : "#6F675C";
  ctx.lineWidth = 1;
  ctx.strokeRect(x + 0.5, top + 0.5, w - 1, h - 1);
  ctx.fillStyle = sl ? "#FFD0CC" : entrada ? "#FF9A1A" : color;
  ctx.fillText(texto, x + padX, y + 3.5);
  return w;
}

function mismaZonaSetup(z: Zona, setup: ChartPayload["setup"]) {
  if (!setup) return false;
  const tipo = (setup.tipo_zona || "").toLowerCase();
  const tipoOk = !tipo || tipo.includes(z.tipo) || z.tipo === tipo;
  return tipoOk
    && Math.abs(z.proximal - setup.proximal) < 1e-4
    && Math.abs(z.distal - setup.distal) < 1e-4;
}

function zonasVisibles(zonas: Zona[], setup: ChartPayload["setup"]): Zona[] {
  const base = zonas
    .filter((z) => !z.rota && z.toques <= 1 && (z.tier === "A+" || z.tier === "A" || z.tier === "B"))
    .sort((a, b) => b.calidad - a.calidad)
    .slice(0, 8);
  const setupZona = zonas.find((z) => mismaZonaSetup(z, setup));
  if (setupZona && !base.includes(setupZona)) return [setupZona, ...base.slice(0, 7)];
  return base;
}

function pintarZonas(
  canvas: HTMLCanvasElement,
  chart: IChartApi,
  series: ISeriesApi<"Candlestick">,
  zonas: Zona[],
  setup: ChartPayload["setup"],
  velas: Vela[],
  plotW: number,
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

  ctx.fillStyle = "#232120";
  ctx.fillRect(plotW, 0, w - plotW, h);

  const t1 = velas[velas.length - 1]?.time;
  if (t1 == null) return;

  const visibles = zonasVisibles(zonas, setup);
  const escala = chart.priceScale("right").width() || 72;
  const xFin = Math.max(40, plotW - escala - 2);
  const plotBottom = h - 28;

  for (const z of visibles) {
    const setupZona = mismaZonaSetup(z, setup);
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
    if (top >= plotBottom) continue;
    const height = Math.min(rawHeight, plotBottom - top);
    const demanda = z.tipo === "demanda";
    ctx.fillStyle = demanda
      ? (setupZona ? "rgba(61,220,132,0.42)" : "rgba(61,220,132,0.22)")
      : (setupZona ? "rgba(255,111,97,0.42)" : "rgba(255,111,97,0.22)");
    ctx.strokeStyle = demanda ? "#3DDC84" : "#FF6F61";
    ctx.lineWidth = setupZona ? 2 : 1;
    ctx.fillRect(left, top, width, height);
    ctx.strokeRect(left + 0.5, top + 0.5, width - 1, height - 1);

    const nombre = setupZona ? "Zona del setup" : (demanda ? "Demanda" : "Oferta");
    ctx.font = setupZona
      ? "700 10px IBM Plex Sans, sans-serif"
      : "600 10px IBM Plex Sans, sans-serif";
    const tw = ctx.measureText(nombre).width + 12;
    const th = 16;
    let lx = left + 6;
    let ly = top + 4;
    if (ly + th > top + height - 2) ly = Math.max(4, top - th - 3);
    if (lx + tw > xFin - 4) lx = Math.max(4, xFin - tw - 4);
    ctx.fillStyle = "#3A3733";
    ctx.fillRect(lx, ly, tw, th);
    ctx.strokeStyle = demanda ? "#3DDC84" : "#FF6F61";
    ctx.lineWidth = 1;
    ctx.strokeRect(lx + 0.5, ly + 0.5, tw - 1, th - 1);
    ctx.fillStyle = demanda ? "#C8F5DC" : "#FFD2CC";
    ctx.fillText(nombre, lx + 6, ly + 12);
  }

  if (setup) {
    const yE = series.priceToCoordinate(setup.entrada);
    const yS = series.priceToCoordinate(setup.stop);
    const yT = series.priceToCoordinate(setup.objetivo);
    if (yE != null && yS != null && yT != null) {
      const marcas = [
        { y: Number(yE), texto: "Entrada", color: "#FF9A1A" },
        { y: Number(yS), texto: "SL", color: "#FF6F61" },
        { y: Number(yT), texto: "TP", color: "#3DDC84" },
      ].sort((a, b) => a.y - b.y);
      ctx.font = "600 10px IBM Plex Mono, IBM Plex Sans, monospace";
      const colocadas: Array<{ y: number; texto: string; color: string; x: number; w: number }> = [];
      for (const m of marcas) {
        const wLabel = ctx.measureText(m.texto).width + 12;
        let x = plotW + 8;
        for (const prev of colocadas) {
          if (Math.abs(prev.y - m.y) < 16 && x < prev.x + prev.w + 4) {
            x = prev.x + prev.w + 4;
          }
        }
        colocadas.push({ ...m, x, w: wLabel });
      }
      for (const m of colocadas) {
        ctx.strokeStyle = m.color;
        ctx.lineWidth = 1;
        ctx.setLineDash([5, 4]);
        ctx.beginPath();
        ctx.moveTo(0, m.y);
        ctx.lineTo(plotW, m.y);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.beginPath();
        ctx.moveTo(plotW, m.y);
        ctx.lineTo(m.x, m.y);
        ctx.stroke();
        etiqueta(ctx, m.texto, m.x, m.y, m.color);
      }
    }
  }
}

function preciosEscala(data: ChartPayload, marco: Marco): number[] {
  const lookback = LOOKBACK[marco] ?? 140;
  const velas = data.velas.slice(-lookback);
  const desde = velas[0]?.time ?? 0;
  const precios: number[] = [];
  for (const vela of velas) {
    precios.push(vela.high, vela.low);
  }
  for (const zona of zonasVisibles(data.zonas, data.setup)) {
    if (zona.unix_fin < desde) continue;
    precios.push(zona.proximal, zona.distal);
  }
  if (data.setup) {
    precios.push(
      data.setup.entrada,
      data.setup.stop,
      data.setup.objetivo,
      data.setup.proximal,
      data.setup.distal,
    );
  }
  return precios.filter((n) => Number.isFinite(n));
}

export default function Chart({ data, marco }: Props) {
  const wrap = useRef<HTMLDivElement>(null);
  const host = useRef<HTMLDivElement>(null);
  const overlay = useRef<HTMLCanvasElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);

  useEffect(() => {
    if (!host.current || !wrap.current) return;
    const chart = createChart(host.current, {
      layout: {
        background: { type: ColorType.Solid, color: "#282624" },
        textColor: "#DDD6CB",
        fontFamily: "IBM Plex Mono, IBM Plex Sans, monospace",
        fontSize: 12,
        attributionLogo: false,
      },
      grid: {
        vertLines: { visible: false, color: "#3A3733" },
        horzLines: { color: "#3A3733" },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: "#9A9184", width: 1, style: 2, labelBackgroundColor: "#3A3733" },
        horzLine: { color: "#9A9184", width: 1, style: 2, labelBackgroundColor: "#3A3733" },
      },
      rightPriceScale: { borderColor: "#6F675C", scaleMargins: { top: 0.02, bottom: 0.04 } },
      timeScale: { borderColor: "#6F675C", timeVisible: true, secondsVisible: false },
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
      if (!overlay.current || !host.current || !chartRef.current || !seriesRef.current || !data) return;
      pintarZonas(overlay.current, chartRef.current, seriesRef.current, data.zonas, data.setup, data.velas, host.current.clientWidth);
    };
    chart.timeScale().subscribeVisibleLogicalRangeChange(redraw);
    const ro = new ResizeObserver(redraw);
    ro.observe(wrap.current);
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
    if (!series || !chart || !data || !host.current) return;
    const velas = data.velas.map((v) => ({
      time: v.time as UTCTimestamp,
      open: v.open,
      high: v.high,
      low: v.low,
      close: v.close,
    }));
    series.setData(velas);
    const extra = preciosEscala(data, marco);
    series.applyOptions({
      autoscaleInfoProvider: () => {
        if (extra.length === 0) return null;
        const minValue = Math.min(...extra);
        const maxValue = Math.max(...extra);
        const pad = Math.max((maxValue - minValue) * 0.08, 0.5);
        return { priceRange: { minValue: minValue - pad, maxValue: maxValue + pad } };
      },
    });
    const lookback = LOOKBACK[marco] ?? 140;
    const from = Math.max(0, velas.length - lookback);
    chart.timeScale().setVisibleLogicalRange({ from: from - 0.5, to: velas.length + 2 });
    if (overlay.current) {
      pintarZonas(overlay.current, chart, series, data.zonas, data.setup, data.velas, host.current.clientWidth);
    }
  }, [data, marco]);

  return (
    <div className="chart-wrap" data-testid="chart" ref={wrap}>
      <div ref={host} className="chart-host" />
      <canvas ref={overlay} className="overlay" data-testid="chart-overlay" />
      <span className="chart-gutter-mark" aria-hidden style={{ width: GUTTER }} />
    </div>
  );
}
