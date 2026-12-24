import { useEffect, useRef } from "react";
import {
  ColorType,
  CrosshairMode,
  createChart,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from "lightweight-charts";
import type { ChartPayload, Marco, Zona } from "./types";

interface Props {
  data: ChartPayload | null;
  marco: Marco;
}

const LOOKBACK: Record<Marco, number> = {
  "1W": 78,
  "4D": 110,
  "2D": 130,
  "1D": 72,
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
  ctx.font = "650 10px IBM Plex Sans, sans-serif";
  const padX = 5;
  const w = ctx.measureText(texto).width + padX * 2;
  const h = 16;
  const top = y - h / 2;
  const sl = texto === "SL";
  const entrada = texto === "Entrada";
  const tp = texto === "TP";
  const precio = texto !== "SL" && texto !== "Entrada" && texto !== "TP";
  ctx.fillStyle = "#3F3F3F";
  ctx.fillRect(x, top, w, h);
  ctx.strokeStyle = sl ? "#FF6F61" : entrada ? "#FF9A1A" : tp ? "#3DDC84" : "#7A7A7A";
  ctx.lineWidth = 1;
  ctx.strokeRect(x + 0.5, top + 0.5, w - 1, h - 1);
  ctx.fillStyle = sl ? "#FFD0CC" : entrada ? "#FF9A1A" : precio ? "#F2F2F2" : color;
  ctx.fillText(texto, x + padX, y + 3.5);
  return w;
}

function formatoPrecio(n: number) {
  const abs = Math.abs(n);
  const dec = abs >= 1000 ? 2 : abs >= 100 ? 2 : abs >= 1 ? 4 : 5;
  return n.toLocaleString("es-ES", { minimumFractionDigits: dec, maximumFractionDigits: dec });
}

function mismaZonaSetup(z: Zona, setup: ChartPayload["setup"]) {
  if (!setup) return false;
  const tipo = (setup.tipo_zona || "").toLowerCase();
  const tipoOk = !tipo || tipo.includes(z.tipo) || z.tipo === tipo;
  return tipoOk
    && Math.abs(z.proximal - setup.proximal) < 1e-4
    && Math.abs(z.distal - setup.distal) < 1e-4;
}

function zonasCandidatas(zonas: Zona[], setup: ChartPayload["setup"]): Zona[] {
  const base = zonas
    .filter((z) => !z.rota && z.toques <= 1 && (z.tier === "A+" || z.tier === "A" || z.tier === "B"))
    .sort((a, b) => b.calidad - a.calidad)
    .slice(0, 10);
  const setupZona = zonas.find((z) => mismaZonaSetup(z, setup));
  if (setupZona && !base.includes(setupZona)) return [setupZona, ...base.slice(0, 9)];
  return base;
}

function rangoBase(data: ChartPayload, marco: Marco): { min: number; max: number } | null {
  const lookback = LOOKBACK[marco] ?? 140;
  const velas = data.velas.slice(-lookback);
  const precios: number[] = [];
  for (const vela of velas) precios.push(vela.high, vela.low);
  if (data.setup) {
    precios.push(
      data.setup.entrada,
      data.setup.stop,
      data.setup.objetivo,
      data.setup.proximal,
      data.setup.distal,
    );
  }
  const finitos = precios.filter((n) => Number.isFinite(n));
  if (!finitos.length) return null;
  return { min: Math.min(...finitos), max: Math.max(...finitos) };
}

function zonaEnRango(z: Zona, min: number, max: number) {
  const lo = Math.min(z.proximal, z.distal);
  const hi = Math.max(z.proximal, z.distal);
  return hi >= min && lo <= max;
}

function zonasVisibles(data: ChartPayload, marco: Marco): Zona[] {
  const rango = rangoBase(data, marco);
  const candidatas = zonasCandidatas(data.zonas, data.setup);
  if (!rango) return candidatas;
  const pad = Math.max((rango.max - rango.min) * 0.04, 0.2);
  return candidatas.filter((z) => mismaZonaSetup(z, data.setup) || zonaEnRango(z, rango.min - pad, rango.max + pad));
}

function cajasSolapan(
  a: { x: number; y: number; w: number; h: number },
  b: { x: number; y: number; w: number; h: number },
) {
  return a.x < b.x + b.w + 4 && a.x + a.w + 4 > b.x && a.y < b.y + b.h + 3 && a.y + a.h + 3 > b.y;
}

function pintarZonas(
  canvas: HTMLCanvasElement,
  chart: IChartApi,
  series: ISeriesApi<"Candlestick">,
  data: ChartPayload,
  marco: Marco,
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

  const velas = data.velas;
  const t1 = velas[velas.length - 1]?.time;
  if (t1 == null) return;

  const visibles = zonasVisibles(data, marco);
  const escala = chart.priceScale("right").width() || 72;
  const xFin = Math.max(40, plotW - escala - 2);
  const plotBottom = h - 28;
  const ocupadas: Array<{ x: number; y: number; w: number; h: number }> = [];

  const ordenadas = [...visibles].sort((a, b) => {
    const as = mismaZonaSetup(a, data.setup) ? 1 : 0;
    const bs = mismaZonaSetup(b, data.setup) ? 1 : 0;
    return bs - as || b.calidad - a.calidad;
  });

  for (const z of ordenadas) {
    const setupZona = mismaZonaSetup(z, data.setup);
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
    const th = 15;
    const lx = left + 8;
    let ly = Math.max(4, Math.min(top + (height - th) / 2, plotBottom - th));
    const choca = () => ocupadas.some((caja) => cajasSolapan({ x: lx, y: ly, w: tw, h: th }, caja));
    if (choca()) {
      const abajo = Math.min(plotBottom - th, top + height + 2);
      const arriba = Math.max(4, top - th - 2);
      if (!ocupadas.some((caja) => cajasSolapan({ x: lx, y: abajo, w: tw, h: th }, caja)) && abajo >= top - 2) ly = abajo;
      else if (!ocupadas.some((caja) => cajasSolapan({ x: lx, y: arriba, w: tw, h: th }, caja))) ly = arriba;
      else continue;
    }
    if (ly + th > plotBottom) continue;
    ocupadas.push({ x: lx, y: ly, w: tw, h: th });
    ctx.fillStyle = "#3F3F3F";
    ctx.fillRect(lx, ly, tw, th);
    ctx.strokeStyle = demanda ? "#3DDC84" : "#FF6F61";
    ctx.lineWidth = 1;
    ctx.strokeRect(lx + 0.5, ly + 0.5, tw - 1, th - 1);
    ctx.fillStyle = demanda ? "#C8F5DC" : "#FFD2CC";
    ctx.fillText(nombre, lx + 6, ly + 11);
  }

  const last = velas[velas.length - 1];
  const yC = last ? series.priceToCoordinate(last.close) : null;
  const setup = data.setup;
  const marcas: Array<{ y: number; texto: string; color: string }> = [];
  if (setup) {
    const yE = series.priceToCoordinate(setup.entrada);
    const yS = series.priceToCoordinate(setup.stop);
    const yT = series.priceToCoordinate(setup.objetivo);
    if (yE != null) marcas.push({ y: Number(yE), texto: "Entrada", color: "#FF9A1A" });
    if (yS != null) marcas.push({ y: Number(yS), texto: "SL", color: "#FF6F61" });
    if (yT != null) marcas.push({ y: Number(yT), texto: "TP", color: "#3DDC84" });
  }
  if (yC != null && last) {
    marcas.push({ y: Number(yC), texto: formatoPrecio(last.close), color: "#D2D2D2" });
  }
  if (marcas.length) {
    ctx.font = "650 10px IBM Plex Sans, sans-serif";
    const axisLeft = plotW - escala;
    const tagH = 16;
    const gap = 10;
    const colocadas: Array<{ y: number; texto: string; color: string; x: number; w: number }> = [];
    const orden = [...marcas].sort((a, b) => {
      const rank = (t: string) => (t === "Entrada" ? 0 : t === "SL" ? 1 : t === "TP" ? 2 : 3);
      return rank(a.texto) - rank(b.texto);
    });
    const entrada = orden.find((m) => m.texto === "Entrada");
    for (const m of orden) {
      const wLabel = ctx.measureText(m.texto).width + 10;
      let x = axisLeft - wLabel - 8;
      if (m.texto === "SL" && entrada && Math.abs(m.y - entrada.y) < tagH + 12) {
        const entradaW = ctx.measureText("Entrada").width + 10;
        const entradaX = axisLeft - entradaW - 8;
        x = entradaX - wLabel - gap;
      }
      const choca = () => colocadas.some((prev) => {
        const cerca = Math.abs(prev.y - m.y) < tagH + 4;
        return cerca && x < prev.x + prev.w + gap && x + wLabel > prev.x - gap;
      });
      while (choca() && x > 8) {
        const prev = colocadas.find((p) => {
          const cerca = Math.abs(p.y - m.y) < tagH + 4;
          return cerca && x < p.x + p.w + gap && x + wLabel > p.x - gap;
        });
        x = prev ? prev.x - wLabel - gap : x - 8;
      }
      if (x < 8) x = 8;
      colocadas.push({ ...m, x, w: wLabel });
    }
    for (const m of colocadas) {
      ctx.strokeStyle = m.color;
      ctx.lineWidth = 1;
      ctx.setLineDash([5, 4]);
      ctx.beginPath();
      ctx.moveTo(0, m.y);
      ctx.lineTo(axisLeft, m.y);
      ctx.stroke();
      ctx.setLineDash([]);
      etiqueta(ctx, m.texto, m.x, m.y, m.color);
    }
  }
}

function preciosEscala(data: ChartPayload, marco: Marco): number[] {
  const lookback = LOOKBACK[marco] ?? 140;
  const velas = data.velas.slice(-lookback);
  const precios: number[] = [];
  for (const vela of velas) {
    precios.push(vela.high, vela.low);
  }
  for (const zona of zonasVisibles(data, marco)) {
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
        background: { type: ColorType.Solid, color: "#2C2C2C" },
        textColor: "#D2D2D2",
        fontFamily: "IBM Plex Mono, IBM Plex Sans, monospace",
        fontSize: 12,
        attributionLogo: false,
      },
      grid: {
        vertLines: { visible: false, color: "#3F3F3F" },
        horzLines: { color: "#3A3A3A" },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: "#7A7A7A", width: 1, style: 2, labelBackgroundColor: "#3F3F3F" },
        horzLine: { color: "#7A7A7A", width: 1, style: 2, labelBackgroundColor: "#3F3F3F" },
      },
      rightPriceScale: { borderColor: "#5C5C5C", scaleMargins: { top: 0.04, bottom: 0.06 } },
      timeScale: { borderColor: "#5C5C5C", timeVisible: true, secondsVisible: false },
      autoSize: true,
    });
    const series = chart.addCandlestickSeries({
      upColor: "#3DDC84",
      downColor: "#FF6F61",
      wickUpColor: "#3DDC84",
      wickDownColor: "#FF6F61",
      borderVisible: false,
      priceLineVisible: false,
      lastValueVisible: false,
    });
    chartRef.current = chart;
    seriesRef.current = series;

    const redraw = () => {
      if (!overlay.current || !host.current || !chartRef.current || !seriesRef.current || !data) return;
      pintarZonas(overlay.current, chartRef.current, seriesRef.current, data, marco, host.current.clientWidth);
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
  }, [data, marco]);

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
        const pad = Math.max((maxValue - minValue) * 0.04, 0.2);
        return { priceRange: { minValue: minValue - pad, maxValue: maxValue + pad } };
      },
    });
    const lookback = LOOKBACK[marco] ?? 140;
    const from = Math.max(0, velas.length - lookback);
    chart.timeScale().setVisibleLogicalRange({ from: from - 0.5, to: velas.length + 2 });
    if (overlay.current) {
      pintarZonas(overlay.current, chart, series, data, marco, host.current.clientWidth);
    }
  }, [data, marco]);

  return (
    <div className="chart-wrap" data-testid="chart" ref={wrap}>
      <div ref={host} className="chart-host" />
      <canvas ref={overlay} className="overlay" data-testid="chart-overlay" />
    </div>
  );
}
