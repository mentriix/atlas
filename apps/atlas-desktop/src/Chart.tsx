import { useEffect, useRef } from "react";
import {
  ColorType,
  CrosshairMode,
  createChart,
  type IChartApi,
  type ISeriesApi,
  type Time,
  type UTCTimestamp,
} from "lightweight-charts";
import { decimalEs } from "./traducir";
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
  anchoFijo?: number,
) {
  ctx.font = "500 11px IBM Plex Sans, sans-serif";
  const padX = 5;
  const w = anchoFijo ?? (ctx.measureText(texto).width + padX * 2);
  const h = 16;
  const top = y - h / 2;
  ctx.fillStyle = "#1B1B1B";
  ctx.fillRect(x, top, w, h);
  ctx.strokeStyle = color;
  ctx.lineWidth = 1;
  ctx.strokeRect(x + 0.5, top + 0.5, w - 1, h - 1);
  ctx.fillStyle = color;
  const textX = anchoFijo ? x + Math.max(padX, (w - ctx.measureText(texto).width) / 2) : x + padX;
  ctx.fillText(texto, textX, y + 3.5);
  return w;
}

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

function formatoEjeTiempo(time: Time): string {
  const d = fechaDe(time);
  return `${d.getUTCDate()} ${MESES[d.getUTCMonth()]}`;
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
    ctx.fillStyle = demanda ? "#1B3626" : "#3A201E";
    ctx.fillRect(left, top, width, height);

    const entradaEnProximal = Boolean(
      setupZona
      && data.setup
      && Math.abs(data.setup.entrada - z.proximal) < 1e-4,
    );
    if (!entradaEnProximal) {
      ctx.strokeStyle = demanda ? "#3DDC84" : "#FF7A6E";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(left, yP);
      ctx.lineTo(left + width, yP);
      ctx.stroke();
    }

    const nombre = setupZona ? "Zona del setup" : (demanda ? "Demanda" : "Oferta");
    ctx.font = "500 11px IBM Plex Sans, sans-serif";
    const tw = ctx.measureText(nombre).width + 12;
    const th = 16;
    const lx = left + 4;
    let ly: number;
    if (height >= 22) {
      ly = top + 4;
      if (ly + th > top + height - 2) ly = Math.max(top + 2, top + height - th - 2);
    } else {
      ly = top - th - 4;
      if (ly < 4) ly = Math.min(plotBottom - th, top + height + 4);
    }
    const caja = { x: lx, y: ly, w: tw, h: th };
    if (ocupadas.some((prev) => cajasSolapan(caja, prev))) {
      const alternativa = height >= 22 ? top + height + 4 : top - th - 4;
      if (alternativa >= 4 && alternativa + th <= plotBottom && !ocupadas.some((prev) => cajasSolapan({ ...caja, y: alternativa }, prev))) {
        ly = alternativa;
      } else {
        continue;
      }
    }
    if (ly < 2 || ly + th > plotBottom || lx + tw > xFin) continue;
    ocupadas.push({ x: lx, y: ly, w: tw, h: th });
    ctx.fillStyle = "#1B1B1B";
    ctx.fillRect(lx, ly, tw, th);
    ctx.strokeStyle = demanda ? "#3DDC84" : "#FF7A6E";
    ctx.lineWidth = 1;
    ctx.strokeRect(lx + 0.5, ly + 0.5, tw - 1, th - 1);
    ctx.fillStyle = demanda ? "#3DDC84" : "#FF7A6E";
    ctx.fillText(nombre, lx + 6, ly + 12);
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
    if (yS != null) marcas.push({ y: Number(yS), texto: "SL", color: "#FF7A6E" });
    if (yT != null) marcas.push({ y: Number(yT), texto: "TP", color: "#3DDC84" });
  }
  if (yC != null && last) {
    marcas.push({ y: Number(yC), texto: formatoPrecio(last.close), color: "#CFCFCF" });
  }
  if (marcas.length) {
    ctx.font = "500 11px IBM Plex Sans, sans-serif";
    const axisLeft = plotW - escala;
    const tagH = 16;
    const colocadas: Array<{ y: number; labelY: number; texto: string; color: string; x: number; w: number }> = [];
    const orden = [...marcas].sort((a, b) => a.y - b.y);
    const minGap = tagH + 6;
    for (const m of orden) {
      const precioActual = m.texto !== "Entrada" && m.texto !== "SL" && m.texto !== "TP";
      const wLabel = precioActual ? escala : (ctx.measureText(m.texto).width + 10);
      const x = precioActual ? axisLeft : Math.max(8, axisLeft - wLabel - 6);
      let labelY = m.y;
      if (colocadas.length) {
        const prev = colocadas[colocadas.length - 1];
        if (labelY < prev.labelY + minGap) labelY = prev.labelY + minGap;
      }
      colocadas.push({ ...m, labelY, x, w: wLabel });
    }
    const overflow = colocadas.length ? colocadas[colocadas.length - 1].labelY - plotBottom : 0;
    if (overflow > 0) {
      for (const m of colocadas) m.labelY -= overflow;
    }
    for (let i = colocadas.length - 2; i >= 0; i -= 1) {
      if (colocadas[i].labelY > colocadas[i + 1].labelY - minGap) {
        colocadas[i].labelY = colocadas[i + 1].labelY - minGap;
      }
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
      const precioActual = m.texto !== "Entrada" && m.texto !== "SL" && m.texto !== "TP";
      etiqueta(ctx, m.texto, m.x, m.labelY, m.color, precioActual ? m.w : undefined);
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
        background: { type: ColorType.Solid, color: "#161616" },
        textColor: "#CFCFCF",
        fontFamily: "IBM Plex Mono, IBM Plex Sans, monospace",
        fontSize: 12,
        attributionLogo: false,
      },
      localization: {
        locale: "es-ES",
        priceFormatter: (valor: number) => formatoPrecio(valor),
      },
      grid: {
        vertLines: { visible: false, color: "#202020" },
        horzLines: { color: "#202020" },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: "#525252", width: 1, style: 2, labelBackgroundColor: "#1B1B1B" },
        horzLine: { color: "#525252", width: 1, style: 2, labelBackgroundColor: "#1B1B1B" },
      },
      rightPriceScale: { borderColor: "#2C2C2C", scaleMargins: { top: 0.04, bottom: 0.06 }, minimumWidth: 78 },
      timeScale: {
        borderColor: "#2C2C2C",
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 14,
        tickMarkFormatter: (time: Time) => formatoEjeTiempo(time),
      },
      autoSize: true,
    });
    const series = chart.addCandlestickSeries({
      upColor: "#3DDC84",
      downColor: "#FF7A6E",
      wickUpColor: "#3DDC84",
      wickDownColor: "#FF7A6E",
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
    chart.timeScale().setVisibleLogicalRange({ from: from - 2.5, to: velas.length + 14 });
    if (overlay.current) {
      pintarZonas(overlay.current, chart, series, data, marco, host.current.clientWidth);
    }
  }, [data, marco]);

  return (
    <div className="chart-wrap" data-testid="chart" ref={wrap}>
      <div ref={host} className="chart-host" />
      <canvas ref={overlay} className="overlay" data-testid="chart-overlay" />
      {!data ? <div className="chart-empty">Selecciona un setup para ver el gráfico</div> : null}
    </div>
  );
}
