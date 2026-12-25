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
import { decimalEs } from "./traducir";
import type { ChartPayload, Marco, Vela, Zona } from "./types";

interface Props {
  data: ChartPayload | null;
  marco: Marco;
  encuadre?: "precio" | "setup";
}

interface OhlcVista {
  fecha: string;
  open: number;
  high: number;
  low: number;
  close: number;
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

const BULL = "#36D6A0";
const BEAR = "#F47185";
const ACCENT = "#8B7CFF";
const TEXT_2 = "#A6AEBE";
const FONT_CHART = "Geist Mono Variable, Geist Mono, ui-monospace, monospace";
const TAG_BG = "rgba(12, 12, 15, 0.92)";
const PILL_H = 18;
const MIN_GAP_Y = 22;
const RIGHT_OFFSET = 26;

const DEM_FRESH = "rgba(54, 214, 160, 0.09)";
const SUP_FRESH = "rgba(244, 113, 133, 0.09)";
const DEM_BRD = "rgba(54, 214, 160, 0.40)";
const SUP_BRD = "rgba(244, 113, 133, 0.40)";
const TEST_FILL_D = "rgba(54, 214, 160, 0.03)";
const TEST_FILL_S = "rgba(244, 113, 133, 0.03)";
const TEST_BRD = "rgba(141, 151, 171, 0.38)";
const SETUP_FILL = "rgba(139, 124, 255, 0.10)";
const SETUP_BRD = "rgba(139, 124, 255, 0.70)";

function pill(
  ctx: CanvasRenderingContext2D,
  texto: string,
  x: number,
  yCenter: number,
  textColor: string,
  borderColor: string,
  anchoFijo?: number,
) {
  ctx.font = `500 10.5px ${FONT_CHART}`;
  const padX = 7;
  const w = anchoFijo ?? (ctx.measureText(texto).width + padX * 2);
  const h = PILL_H;
  const top = Math.round(yCenter - h / 2);
  ctx.beginPath();
  ctx.roundRect(x, top, w, h, 5);
  ctx.fillStyle = TAG_BG;
  ctx.fill();
  ctx.strokeStyle = borderColor;
  ctx.lineWidth = 1;
  ctx.stroke();
  ctx.fillStyle = textColor;
  const textW = ctx.measureText(texto).width;
  const textX = anchoFijo ? x + Math.max(padX, (w - textW) / 2) : x + padX;
  ctx.fillText(texto, textX, top + 12.6);
  return { w, h, top };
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

function tiempoUnix(time: Time): number | null {
  if (typeof time === "number") return time;
  if (typeof time === "string") return Math.floor(new Date(time).getTime() / 1000);
  return Math.floor(Date.UTC(time.year, time.month - 1, time.day) / 1000);
}

function mismaZonaSetup(z: Zona, setup: ChartPayload["setup"]) {
  if (!setup) return false;
  const tipo = (setup.tipo_zona || "").toLowerCase();
  const tipoOk = !tipo || tipo.includes(z.tipo) || z.tipo === tipo;
  return tipoOk
    && Math.abs(z.proximal - setup.proximal) < 1e-4
    && Math.abs(z.distal - setup.distal) < 1e-4;
}

function esTesteada(z: Zona) {
  return !z.fresca || (z.toques ?? 0) >= 1;
}

function centroZona(z: Zona) {
  return (z.proximal + z.distal) / 2;
}

function distPrecio(z: Zona, precio: number) {
  return Math.abs(centroZona(z) - precio);
}

function zonasCandidatas(zonas: Zona[], setup: ChartPayload["setup"], precio: number): Zona[] {
  const pool = zonas.filter((z) => !z.rota);
  const setupZona = pool.find((z) => mismaZonaSetup(z, setup)) ?? zonas.find((z) => mismaZonaSetup(z, setup)) ?? null;
  const tipoSetup = setupZona?.tipo ?? (setup?.direccion === "BAJISTA" ? "oferta" : "demanda");
  const tipoOpuesto = tipoSetup === "demanda" ? "oferta" : "demanda";
  const tp = setup?.objetivo;
  const primeraOpuesta = pool
    .filter((z) => z.tipo === tipoOpuesto && z !== setupZona)
    .sort((a, b) => {
      if (tp != null) return Math.abs(centroZona(a) - tp) - Math.abs(centroZona(b) - tp);
      return distPrecio(a, precio) - distPrecio(b, precio);
    })[0] ?? null;

  const porLado = (tipo: "demanda" | "oferta") => {
    const lado = pool
      .filter((z) => z.tipo === tipo)
      .sort((a, b) => distPrecio(a, precio) - distPrecio(b, precio) || b.calidad - a.calidad);
    const elegidas: Zona[] = [];
    const meter = (z: Zona | null) => {
      if (!z || z.tipo !== tipo || elegidas.includes(z) || elegidas.length >= 4) return;
      elegidas.push(z);
    };
    meter(setupZona);
    meter(primeraOpuesta);
    for (const z of lado) meter(z);
    return elegidas;
  };

  let out = [...porLado("demanda"), ...porLado("oferta")];
  const must = [setupZona, primeraOpuesta].filter((z): z is Zona => Boolean(z));
  for (const z of must) {
    if (!out.includes(z)) out.unshift(z);
  }
  if (out.length > 6) {
    const resto = out
      .filter((z) => !must.includes(z))
      .sort((a, b) => Number(esTesteada(a)) - Number(esTesteada(b)) || distPrecio(a, precio) - distPrecio(b, precio));
    out = [...must, ...resto].slice(0, 6);
  }
  return out;
}

function rangoBase(data: ChartPayload, marco: Marco, encuadre: "precio" | "setup"): { min: number; max: number } | null {
  const lookback = LOOKBACK[marco] ?? 140;
  const velas = data.velas.slice(-lookback);
  const precios: number[] = [];
  for (const vela of velas) precios.push(vela.high, vela.low);
  if (encuadre === "setup" && data.setup) {
    precios.push(data.setup.entrada, data.setup.stop, data.setup.objetivo, data.setup.proximal, data.setup.distal);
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

function zonasVisibles(data: ChartPayload, marco: Marco, encuadre: "precio" | "setup"): Zona[] {
  const rango = rangoBase(data, marco, encuadre);
  const precio = data.velas[data.velas.length - 1]?.close ?? data.setup?.entrada ?? 0;
  const candidatas = zonasCandidatas(data.zonas, data.setup, precio);
  if (!rango) return candidatas;
  const pad = Math.max((rango.max - rango.min) * 0.04, 0.2);
  return candidatas.filter((z) => mismaZonaSetup(z, data.setup) || zonaEnRango(z, rango.min - pad, rango.max + pad));
}

function pintarZonas(
  canvas: HTMLCanvasElement,
  chart: IChartApi,
  series: ISeriesApi<"Candlestick">,
  data: ChartPayload,
  marco: Marco,
  plotW: number,
  encuadre: "precio" | "setup",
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
  if (!velas.length) return;

  const visibles = zonasVisibles(data, marco, encuadre);
  const escalaW = chart.priceScale("right").width() || 72;
  const plotRight = Math.max(40, plotW - escalaW - 1);
  const plotBottom = h - 28;
  const precioRef = velas[velas.length - 1]?.close ?? data.setup?.entrada ?? 0;

  const xLast = chart.timeScale().timeToCoordinate(velas[velas.length - 1].time as UTCTimestamp);
  const xPrev = velas.length > 1
    ? chart.timeScale().timeToCoordinate(velas[velas.length - 2].time as UTCTimestamp)
    : null;
  const barW = Math.max(4, Math.min(18, Math.abs((xLast ?? 0) - (xPrev ?? 0)) || 8));
  const halfBar = Math.round(barW / 2);

  type CajaZona = {
    z: Zona;
    setupZona: boolean;
    demanda: boolean;
    left: number;
    top: number;
    height: number;
    yP: number;
  };
  const cajas: CajaZona[] = [];

  const ordenadas = [...visibles].sort((a, b) => {
    const as = mismaZonaSetup(a, data.setup) ? 2 : (esTesteada(a) ? 0 : 1);
    const bs = mismaZonaSetup(b, data.setup) ? 2 : (esTesteada(b) ? 0 : 1);
    return as - bs;
  });

  for (const z of ordenadas) {
    const setupZona = mismaZonaSetup(z, data.setup);
    const yP = series.priceToCoordinate(z.proximal);
    const yD = series.priceToCoordinate(z.distal);
    if (yP == null || yD == null) continue;
    let top = Math.min(Number(yP), Number(yD));
    let height = Math.abs(Number(yD) - Number(yP));
    if (height < 4) {
      const mid = (Number(yP) + Number(yD)) / 2;
      top = mid - 2;
      height = 4;
    }
    if (top >= plotBottom) continue;
    height = Math.min(height, plotBottom - top);
    const demanda = z.tipo === "demanda";
    const xStartRaw = chart.timeScale().timeToCoordinate(z.unix_inicio as UTCTimestamp);
    const left = xStartRaw != null ? Math.max(0, Math.round(Number(xStartRaw) - halfBar)) : 0;
    cajas.push({ z, setupZona, demanda, left, top, height, yP: Number(yP) });
  }

  for (const caja of cajas) {
    const { z, setupZona, demanda, left, top, height, yP } = caja;
    const testeada = esTesteada(z) && !setupZona;
    ctx.fillStyle = setupZona ? SETUP_FILL : testeada ? (demanda ? TEST_FILL_D : TEST_FILL_S) : (demanda ? DEM_FRESH : SUP_FRESH);
    ctx.fillRect(left, top, Math.max(1, plotRight - left), height);

    ctx.save();
    ctx.strokeStyle = setupZona ? SETUP_BRD : testeada ? TEST_BRD : (demanda ? DEM_BRD : SUP_BRD);
    ctx.lineWidth = setupZona ? 1.4 : 1;
    ctx.setLineDash(testeada ? [3, 3] : []);
    ctx.strokeRect(
      Math.floor(left) + 0.5,
      Math.floor(top) + 0.5,
      Math.max(1, Math.round(plotRight - left) - 1),
      Math.max(1, Math.round(height) - 1),
    );
    ctx.restore();

    if (setupZona) {
      ctx.save();
      ctx.strokeStyle = ACCENT;
      ctx.lineWidth = 1.4;
      ctx.beginPath();
      ctx.moveTo(left, yP);
      ctx.lineTo(plotRight, yP);
      ctx.stroke();
      ctx.restore();
    }
  }

  const niveles: number[] = [];
  if (data.setup) {
    for (const precio of [data.setup.entrada, data.setup.stop, data.setup.objetivo]) {
      const yNivel = series.priceToCoordinate(precio);
      if (yNivel != null) niveles.push(Number(yNivel));
    }
  }
  const alejarDeNiveles = (y: number) => {
    let out = y;
    for (let pass = 0; pass < 6; pass += 1) {
      let moved = false;
      for (const levelY of niveles) {
        if (Math.abs(out - levelY) < 10) {
          out = out <= levelY ? levelY - 10 : levelY + 10;
          moved = true;
        }
      }
      if (!moved) break;
    }
    return out;
  };

  ctx.font = `500 10px ${FONT_CHART}`;
  const etiquetas: Array<{ x: number; y: number; w: number; h: number }> = [];
  const prioridad = [...cajas].sort((a, b) => {
    const pa = a.setupZona ? 0 : (esTesteada(a.z) ? 2 : 1);
    const pb = b.setupZona ? 0 : (esTesteada(b.z) ? 2 : 1);
    return pa - pb || distPrecio(a.z, precioRef) - distPrecio(b.z, precioRef);
  });
  for (const caja of prioridad) {
    const { z, setupZona, demanda, left, top, height } = caja;
    const texto = setupZona
      ? `Zona del setup  ${demanda ? "Demanda" : "Oferta"}`
      : (esTesteada(z)
        ? (demanda ? "Demanda testeada" : "Oferta testeada")
        : (demanda ? "Demanda fresca" : "Oferta fresca"));
    const color = setupZona ? ACCENT : (esTesteada(z) ? "#8D97AB" : (demanda ? BULL : BEAR));
    if (setupZona) {
      const pillW = ctx.measureText(texto).width + 14;
      const zonaLo = Math.min(z.proximal, z.distal);
      const zonaHi = Math.max(z.proximal, z.distal);
      let lastHit = xLast == null ? plotRight : Number(xLast);
      for (const vela of velas) {
        if (vela.high < zonaLo || vela.low > zonaHi) continue;
        const xVela = chart.timeScale().timeToCoordinate(vela.time as UTCTimestamp);
        if (xVela != null) lastHit = Math.max(lastHit, Number(xVela));
      }
      let labelX = left + 12;
      if (labelX + pillW > lastHit - 8) labelX = Math.max(8, lastHit - pillW - 12);
      if (labelX + pillW > plotRight - 10) labelX = Math.max(8, plotRight - pillW - 12);
      let labelY = top - 12;
      if (labelY < 16) labelY = top + height + 14;
      labelY = alejarDeNiveles(labelY);
      pill(ctx, texto, labelX, labelY, color, SETUP_BRD);
      etiquetas.push({ x: labelX, y: labelY - 10, w: pillW, h: 18 });
      continue;
    }
    const textW = ctx.measureText(texto).width;
    let labelX = Math.min(plotRight - textW - 14, left + 12);
    let labelY = height >= 13 ? top + height / 2 + 3.5 : (demanda ? top - 5 : top + height + 12);
    labelY = alejarDeNiveles(labelY);
    const cajaTxt = () => ({ x: labelX, y: labelY - 10, w: textW, h: 13 });
    const choca = () => etiquetas.some((prev) => {
      const cur = cajaTxt();
      return Math.abs((prev.y + prev.h / 2) - (cur.y + cur.h / 2)) < 13
        && cur.x < prev.x + prev.w
        && cur.x + cur.w > prev.x;
    });
    if (choca()) {
      labelX += 120;
      if (labelX + textW > plotRight - 86 || choca()) continue;
    }
    if (labelX + textW > plotRight - 8) continue;
    etiquetas.push(cajaTxt());
    ctx.fillStyle = color;
    ctx.fillText(texto, labelX, labelY);
  }

  const last = velas[velas.length - 1];
  const yC = last ? series.priceToCoordinate(last.close) : null;
  const setup = data.setup;
  const marcas: Array<{ y: number; texto: string; color: string; border: string; locked?: boolean }> = [];
  if (setup) {
    const yE = series.priceToCoordinate(setup.entrada);
    const yS = series.priceToCoordinate(setup.stop);
    const yT = series.priceToCoordinate(setup.objetivo);
    if (yE != null) marcas.push({ y: Number(yE), texto: "Entrada", color: ACCENT, border: "rgba(139, 124, 255, 0.48)" });
    if (yS != null) marcas.push({ y: Number(yS), texto: "SL", color: BEAR, border: "rgba(244, 113, 133, 0.40)" });
    if (yT != null) marcas.push({ y: Number(yT), texto: "TP", color: BULL, border: "rgba(54, 214, 160, 0.40)" });
  }
  if (yC != null && last) {
    marcas.push({
      y: Number(yC),
      texto: formatoPrecio(last.close),
      color: TEXT_2,
      border: "rgba(166, 174, 190, 0.28)",
      locked: true,
    });
  }

  const axisLeft = plotW - escalaW;
  if (yC != null) {
    ctx.strokeStyle = "rgba(166, 174, 190, 0.28)";
    ctx.lineWidth = 1;
    ctx.setLineDash([4, 4]);
    ctx.beginPath();
    ctx.moveTo(0, Number(yC));
    ctx.lineTo(plotRight, Number(yC));
    ctx.stroke();
    ctx.setLineDash([]);
  }

  if (marcas.length) {
    ctx.font = `500 10.5px ${FONT_CHART}`;
    const tagH = PILL_H;
    const minGap = MIN_GAP_Y - tagH;
    const colocadas: Array<{
      y: number;
      labelY: number;
      texto: string;
      color: string;
      border: string;
      x: number;
      w: number;
      locked?: boolean;
    }> = [];
    const orden = [...marcas].sort((a, b) => a.y - b.y);
    for (const m of orden) {
      const precioActual = Boolean(m.locked);
      const wLabel = precioActual ? escalaW : (ctx.measureText(m.texto).width + 14);
      const x = precioActual ? axisLeft : Math.max(8, axisLeft - wLabel - 6);
      colocadas.push({ ...m, labelY: m.y, x, w: wLabel });
    }

    const resolver = () => {
      for (let pass = 0; pass < 8; pass += 1) {
        for (let i = 1; i < colocadas.length; i += 1) {
          const prev = colocadas[i - 1];
          const cur = colocadas[i];
          const need = prev.labelY + tagH / 2 + minGap + tagH / 2;
          if (cur.labelY < need) {
            if (cur.locked && !prev.locked) prev.labelY = cur.labelY - (tagH + minGap);
            else if (!cur.locked) cur.labelY = need;
          }
        }
        for (let i = colocadas.length - 2; i >= 0; i -= 1) {
          const next = colocadas[i + 1];
          const cur = colocadas[i];
          const need = next.labelY - tagH / 2 - minGap - tagH / 2;
          if (cur.labelY > need) {
            if (cur.locked && !next.locked) next.labelY = cur.labelY + (tagH + minGap);
            else if (!cur.locked) cur.labelY = need;
          }
        }
      }
    };
    resolver();

    for (const m of colocadas) {
      if (m.locked) continue;
      ctx.strokeStyle = m.color;
      ctx.lineWidth = 1;
      ctx.setLineDash([4, 4]);
      ctx.beginPath();
      ctx.moveTo(0, m.y);
      ctx.lineTo(plotRight, m.y);
      ctx.stroke();
      ctx.setLineDash([]);
      pill(ctx, m.texto, m.x, m.labelY, m.color, m.border);
    }
  }

  if (yC != null && last) {
    const precioY = Number(yC);
    ctx.fillStyle = "#0C0C0F";
    ctx.fillRect(axisLeft, precioY - 16, escalaW + 2, 32);
    pill(ctx, formatoPrecio(last.close), axisLeft, precioY, TEXT_2, "rgba(166, 174, 190, 0.28)", escalaW);
  }
}

function preciosEscala(data: ChartPayload, marco: Marco, encuadre: "precio" | "setup"): number[] {
  const lookback = LOOKBACK[marco] ?? 140;
  const velas = data.velas.slice(-lookback);
  const precios: number[] = [];
  for (const vela of velas) precios.push(vela.high, vela.low);
  if (encuadre === "setup") {
    for (const zona of zonasVisibles(data, marco, encuadre)) precios.push(zona.proximal, zona.distal);
    if (data.setup) {
      precios.push(data.setup.entrada, data.setup.stop, data.setup.objetivo, data.setup.proximal, data.setup.distal);
    }
  }
  return precios.filter((n) => Number.isFinite(n));
}

function velaDeTiempo(velas: Vela[], time: Time): Vela | null {
  const unix = tiempoUnix(time);
  if (unix == null) return null;
  return velas.find((v) => v.time === unix) ?? null;
}

export default function Chart({ data, marco, encuadre = "setup" }: Props) {
  const wrap = useRef<HTMLDivElement>(null);
  const host = useRef<HTMLDivElement>(null);
  const overlay = useRef<HTMLCanvasElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const dataRef = useRef(data);
  const marcoRef = useRef(marco);
  const encuadreRef = useRef(encuadre);
  const [ohlc, setOhlc] = useState<OhlcVista | null>(null);
  dataRef.current = data;
  marcoRef.current = marco;
  encuadreRef.current = encuadre;

  useEffect(() => {
    if (!host.current || !wrap.current) return;
    const chart = createChart(host.current, {
      layout: {
        background: { type: ColorType.Solid, color: "#0C0C0F" },
        textColor: "#929CAF",
        fontFamily: FONT_CHART,
        fontSize: 12,
        attributionLogo: false,
      },
      localization: {
        locale: "es-ES",
        priceFormatter: (valor: number) => formatoPrecio(valor),
      },
      grid: {
        vertLines: { visible: true, color: "#15151A", style: 0 },
        horzLines: { visible: true, color: "#1A1A20", style: 0 },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: "#596477", width: 1, style: 2, labelBackgroundColor: "#1E1E24" },
        horzLine: { color: "#596477", width: 1, style: 2, labelBackgroundColor: "#1E1E24" },
      },
      rightPriceScale: {
        visible: true,
        borderVisible: true,
        borderColor: "#24242B",
        scaleMargins: { top: 0.06, bottom: 0.08 },
        minimumWidth: 78,
        entireTextOnly: true,
      },
      timeScale: {
        borderColor: "#24242B",
        timeVisible: true,
        secondsVisible: false,
        rightOffset: RIGHT_OFFSET,
        tickMarkFormatter: (time: Time) => formatoEjeTiempo(time),
      },
      autoSize: true,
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
    chartRef.current = chart;
    seriesRef.current = series;

    const redraw = () => {
      const payload = dataRef.current;
      if (!overlay.current || !host.current || !chartRef.current || !seriesRef.current || !payload) return;
      pintarZonas(overlay.current, chartRef.current, seriesRef.current, payload, marcoRef.current, host.current.clientWidth, encuadreRef.current);
    };
    const onCrosshair = (param: MouseEventParams<Time>) => {
      const payload = dataRef.current;
      if (!payload || param.time == null) {
        setOhlc(null);
        return;
      }
      const vela = velaDeTiempo(payload.velas, param.time);
      if (!vela) {
        setOhlc(null);
        return;
      }
      setOhlc({
        fecha: formatoEjeTiempo(vela.time as UTCTimestamp),
        open: vela.open,
        high: vela.high,
        low: vela.low,
        close: vela.close,
      });
    };
    chart.timeScale().subscribeVisibleLogicalRangeChange(redraw);
    chart.subscribeCrosshairMove(onCrosshair);
    const ro = new ResizeObserver(redraw);
    ro.observe(wrap.current);
    ro.observe(host.current);
    return () => {
      ro.disconnect();
      chart.unsubscribeCrosshairMove(onCrosshair);
      chart.remove();
      chartRef.current = null;
      seriesRef.current = null;
      setOhlc(null);
    };
  }, []);

  useEffect(() => {
    const series = seriesRef.current;
    const chart = chartRef.current;
    if (!series || !chart || !host.current) return;
    if (!data) {
      series.setData([]);
      const canvas = overlay.current;
      const ctx = canvas?.getContext("2d");
      if (canvas && ctx) {
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.clearRect(0, 0, canvas.width, canvas.height);
      }
      return;
    }
    const velas = data.velas.map((v) => ({
      time: v.time as UTCTimestamp,
      open: v.open,
      high: v.high,
      low: v.low,
      close: v.close,
    }));
    series.setData(velas);
    const extra = preciosEscala(data, marco, encuadre);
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
    chart.timeScale().setVisibleLogicalRange({ from: from - 2.5, to: velas.length + RIGHT_OFFSET });
    if (overlay.current) {
      pintarZonas(overlay.current, chart, series, data, marco, host.current.clientWidth, encuadre);
    }
    let vivo = true;
    void document.fonts.ready.then(() => {
      if (!vivo || !overlay.current || !chartRef.current || !seriesRef.current || !host.current || !dataRef.current) return;
      pintarZonas(overlay.current, chartRef.current, seriesRef.current, dataRef.current, marcoRef.current, host.current.clientWidth, encuadreRef.current);
    });
    return () => {
      vivo = false;
    };
  }, [data, marco, encuadre]);

  return (
    <div className={`chart-wrap ${data ? "" : "is-empty"}`} data-testid="chart" ref={wrap}>
      <div ref={host} className="chart-host" />
      <canvas ref={overlay} className="overlay" data-testid="chart-overlay" />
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
      {!data ? <div className="chart-empty">Sin activo seleccionado</div> : null}
    </div>
  );
}
