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

const GUTTER = 96;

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
  ctx.fillStyle = sl ? "#4A3430" : entrada ? "#403C37" : tp ? "#2F3D34" : "#403C37";
  ctx.fillRect(x, top, w, h);
  ctx.strokeStyle = sl ? "#FF6F61" : entrada ? "#FF9A1A" : tp ? "#3DDC84" : "#5C564E";
  ctx.lineWidth = 1;
  ctx.strokeRect(x + 0.5, top + 0.5, w - 1, h - 1);
  ctx.fillStyle = sl ? "#FFD0CC" : entrada ? "#FF9A1A" : color;
  ctx.fillText(texto, x + padX, y + 4);
  return w;
}

type Caja = { l: number; t: number; r: number; b: number };

function solapa(a: Caja, b: Caja, pad = 3) {
  return a.l < b.r + pad && a.r > b.l - pad && a.t < b.b + pad && a.b > b.t - pad;
}

function cajasVelas(
  chart: IChartApi,
  series: ISeriesApi<"Candlestick">,
  velas: Vela[],
): Caja[] {
  const cajas: Caja[] = [];
  let paso = 6;
  for (let i = 1; i < velas.length; i += 1) {
    const a = chart.timeScale().timeToCoordinate(velas[i - 1].time as UTCTimestamp);
    const b = chart.timeScale().timeToCoordinate(velas[i].time as UTCTimestamp);
    if (a != null && b != null) {
      paso = Math.max(3, Math.abs(b - a));
      break;
    }
  }
  const mitad = Math.max(2, paso * 0.42);
  for (const vela of velas) {
    const x = chart.timeScale().timeToCoordinate(vela.time as UTCTimestamp);
    const yH = series.priceToCoordinate(vela.high);
    const yL = series.priceToCoordinate(vela.low);
    if (x == null || yH == null || yL == null) continue;
    cajas.push({
      l: x - mitad,
      r: x + mitad,
      t: Math.min(yH, yL) - 1,
      b: Math.max(yH, yL) + 1,
    });
  }
  return cajas;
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

  ctx.fillStyle = "#262422";
  ctx.fillRect(plotW, 0, w - plotW, h);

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

  const escala = chart.priceScale("right").width() || 72;
  const xFin = Math.max(40, plotW - escala - 2);
  const plotBottom = h - 36;
  const zonasCaja: Caja[] = [];
  const pendientes: Array<{ nombre: string; tipo: Zona["tipo"]; left: number; right: number; top: number; height: number }> = [];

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
    if (top >= plotBottom) continue;
    const height = Math.min(rawHeight, plotBottom - top);
    ctx.fillStyle = z.tipo === "demanda" ? "rgba(61,220,132,0.34)" : "rgba(255,111,97,0.34)";
    ctx.strokeStyle = z.tipo === "demanda" ? "#3DDC84" : "#FF6F61";
    ctx.lineWidth = 1.5;
    ctx.fillRect(left, top, width, height);
    ctx.strokeRect(left, top, width, height);
    zonasCaja.push({ l: left, t: top, r: left + width, b: top + height });
    if (etiquetadas.has(z) && width >= 72) {
      pendientes.push({
        nombre: z.tipo === "demanda" ? "Demanda" : "Oferta",
        tipo: z.tipo,
        left,
        right: left + width,
        top,
        height,
      });
    }
  }

  const nivelesY: number[] = [];
  const gutterOcupado: Caja[] = [];
  if (setup) {
    const yE = series.priceToCoordinate(setup.entrada);
    const yS = series.priceToCoordinate(setup.stop);
    const yT = series.priceToCoordinate(setup.objetivo);
    if (yE != null && yS != null && yT != null) {
      const marcas = [
        { y: Number(yE), texto: "Entrada", color: "#FF9A1A" },
        { y: Number(yS), texto: "SL", color: "#FF6F61" },
        { y: Number(yT), texto: "TP", color: "#3DDC84" },
      ];
      nivelesY.push(Number(yE), Number(yS), Number(yT));

      ctx.font = "600 11px IBM Plex Mono, IBM Plex Sans, monospace";
      const colocadas = marcas.map((m) => {
        const ancho = ctx.measureText(m.texto).width + 16;
        return {
          ...m,
          ancho,
          x: plotW + 8,
          yy: Math.max(16, Math.min(h - 40, m.y)),
        };
      });

      colocadas.sort((a, b) => a.yy - b.yy);
      for (let i = 1; i < colocadas.length; i += 1) {
        if (colocadas[i].yy - colocadas[i - 1].yy < 34) {
          colocadas[i].yy = colocadas[i - 1].yy + 34;
        }
      }
      for (let i = colocadas.length - 1; i >= 0; i -= 1) {
        colocadas[i].yy = Math.max(16, Math.min(h - 40, colocadas[i].yy));
        if (i < colocadas.length - 1 && colocadas[i + 1].yy - colocadas[i].yy < 34) {
          colocadas[i].yy = colocadas[i + 1].yy - 34;
        }
      }

      for (const m of colocadas) {
        ctx.strokeStyle = m.color;
        ctx.lineWidth = 1;
        ctx.setLineDash([5, 4]);
        ctx.beginPath();
        ctx.moveTo(0, m.y);
        ctx.lineTo(xFin, m.y);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.beginPath();
        ctx.moveTo(plotW, m.y);
        ctx.lineTo(m.x, m.yy);
        ctx.stroke();
        etiqueta(ctx, m.texto, m.x, m.yy, m.color);
        gutterOcupado.push({ l: m.x, t: m.yy - 10, r: m.x + m.ancho, b: m.yy + 10 });
      }
    }
  }

  const velasCaja = cajasVelas(chart, series, velas);
  const ocupadas: Caja[] = [...zonasCaja];
  ctx.font = "600 10px IBM Plex Sans, sans-serif";

  const libre = (caja: Caja) => {
    if (caja.l < 4 || caja.r > xFin - 2 || caja.t < 4 || caja.b > plotBottom - 2) return false;
    if (ocupadas.some((otra) => solapa(caja, otra))) return false;
    if (velasCaja.some((vela) => solapa(caja, vela, 2))) return false;
    if (nivelesY.some((y) => caja.t - 2 < y && caja.b + 2 > y)) return false;
    return true;
  };

  for (const zona of pendientes) {
    const ancho = ctx.measureText(zona.nombre).width + 12;
    const alto = 16;
    const candidatos: Caja[] = [];
    const ys = [zona.top - alto - 5, zona.top + zona.height + 5];
    for (const y of ys) {
      for (let x = zona.left + 6; x + ancho <= Math.min(zona.right - 4, xFin - 4); x += 10) {
        candidatos.push({ l: x, t: y, r: x + ancho, b: y + alto });
      }
    }
    let elegida = candidatos.find(libre);
    if (!elegida) {
      const base = Math.max(8, Math.min(plotBottom - alto - 4, zona.top + zona.height / 2 - alto / 2));
      for (let delta = 0; delta < 80; delta += 4) {
        for (const y of [base + delta, base - delta]) {
          const caja = { l: plotW + 8, t: y, r: plotW + 8 + ancho, b: y + alto };
          if (caja.t < 8 || caja.b > h - 28) continue;
          if (gutterOcupado.some((otra) => solapa(caja, otra, 2))) continue;
          elegida = caja;
          break;
        }
        if (elegida) break;
      }
    }
    if (!elegida) {
      elegida = {
        l: plotW + 8,
        t: Math.max(8, zona.top),
        r: plotW + 8 + ancho,
        b: Math.max(8, zona.top) + alto,
      };
    }
    if (elegida.l >= plotW) gutterOcupado.push(elegida);
    ocupadas.push(elegida);
    ctx.fillStyle = "#403C37";
    ctx.fillRect(elegida.l, elegida.t, ancho, alto);
    ctx.strokeStyle = zona.tipo === "demanda" ? "#3DDC84" : "#FF6F61";
    ctx.lineWidth = 1;
    ctx.strokeRect(elegida.l + 0.5, elegida.t + 0.5, ancho - 1, alto - 1);
    ctx.fillStyle = zona.tipo === "demanda" ? "#C8F5DC" : "#FFD2CC";
    ctx.fillText(zona.nombre, elegida.l + 6, elegida.t + 12);
  }
}

function zonasVisibles(zonas: Zona[]): Zona[] {
  return zonas
    .filter((z) => !z.rota && z.toques <= 1 && (z.tier === "A+" || z.tier === "A" || z.tier === "B"))
    .sort((a, b) => b.calidad - a.calidad)
    .slice(0, 8);
}

function preciosEscala(data: ChartPayload, marco: Marco): number[] {
  const lookback = LOOKBACK[marco] ?? 140;
  const velas = data.velas.slice(-lookback);
  const desde = velas[0]?.time ?? 0;
  const precios: number[] = [];
  for (const vela of velas) {
    precios.push(vela.high, vela.low);
  }
  for (const zona of zonasVisibles(data.zonas)) {
    if (zona.unix_fin < desde) continue;
    precios.push(zona.proximal, zona.distal);
  }
  if (data.setup) {
    precios.push(data.setup.entrada, data.setup.stop, data.setup.objetivo, data.setup.proximal, data.setup.distal);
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
        background: { type: ColorType.Solid, color: "#2C2926" },
        textColor: "#DDD6CB",
        fontFamily: "IBM Plex Mono, IBM Plex Sans, monospace",
        fontSize: 12,
        attributionLogo: false,
      },
      grid: {
        vertLines: { visible: false, color: "#3A3632" },
        horzLines: { color: "#3A3632" },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: "#8A8378", width: 1, style: 2, labelBackgroundColor: "#403C37" },
        horzLine: { color: "#8A8378", width: 1, style: 2, labelBackgroundColor: "#403C37" },
      },
      rightPriceScale: { borderColor: "#5C564E", scaleMargins: { top: 0.03, bottom: 0.06 } },
      timeScale: { borderColor: "#5C564E", timeVisible: true, secondsVisible: false },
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
        const pad = Math.max((maxValue - minValue) * 0.015, 0.5);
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
