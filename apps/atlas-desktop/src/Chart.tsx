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

const BULL = "#089981";
const BEAR = "#F23645";
const NEON_BRIGHT = "#FF7A1A";
const TEXT_2 = "#D1D4DC";
const FONT_CHART = "Plus Jakarta Sans Variable, Plus Jakarta Sans, sans-serif";
const TAG_BG = "rgba(11, 11, 13, 0.88)";
const PILL_H = 18;
const MIN_GAP_Y = 22;

const TV_DEM_FRESH = "rgba(35, 195, 98, 0.30)";
const TV_SUP_FRESH = "rgba(208, 72, 72, 0.30)";
const TV_DEM_SETUP = "rgba(35, 195, 98, 0.34)";
const TV_SUP_SETUP = "rgba(208, 72, 72, 0.34)";
const TV_TESTED = "rgba(58, 58, 58, 0.30)";
const TV_BORDER = "#AA8837";
const TV_BASE_FRESH = "rgba(235, 215, 45, 0.34)";
const TV_BASE_TESTED = "rgba(235, 215, 45, 0.16)";
const TV_TEXT = "#FFE543";
const TV_TEXT_TST = "#D2D2DA";
const TV_SETUP_BRD = "#FF5C1A";
const TV_SETUP_TXT = "#FFAD33";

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

function conAlpha(color: string, alpha: number) {
  return color.replace(/[\d.]+\)$/, `${alpha})`);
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
  const escalaW = chart.priceScale("right").width() || 72;
  const escala = escalaW;
  const plotRight = Math.max(40, plotW - escalaW - 1);
  const plotBottom = h - 28;
  const precioRef = data.velas[data.velas.length - 1]?.close ?? data.setup?.entrada ?? 0;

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
    baseW: number;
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
    let left = 0;
    let baseW = 4;
    if (xStartRaw != null) {
      left = Math.max(0, Math.round(Number(xStartRaw) - halfBar));
      baseW = Math.min(22, Math.max(8, Math.round(barW * 2)));
    } else {
      left = 0;
      baseW = 4;
    }

    cajas.push({ z, setupZona, demanda, left, top, height, baseW, yP: Number(yP) });
  }

  const secundariasSolapan = (caja: CajaZona) =>
    !caja.setupZona && cajas.some((otra) => {
      if (otra === caja || otra.setupZona) return false;
      return caja.top < otra.top + otra.height && otra.top < caja.top + caja.height;
    });

  for (const caja of cajas) {
    const { z, setupZona, demanda, left, top, height, baseW, yP } = caja;
    let fill = setupZona
      ? (demanda ? TV_DEM_SETUP : TV_SUP_SETUP)
      : (esTesteada(z) ? TV_TESTED : (demanda ? TV_DEM_FRESH : TV_SUP_FRESH));
    if (secundariasSolapan(caja)) fill = conAlpha(fill, 0.20);
    ctx.fillStyle = fill;
    ctx.fillRect(left, top, Math.max(1, plotRight - left), height);

    ctx.fillStyle = esTesteada(z) && !setupZona ? TV_BASE_TESTED : TV_BASE_FRESH;
    ctx.fillRect(left, top, baseW, height);

    ctx.save();
    ctx.strokeStyle = setupZona ? TV_SETUP_BRD : TV_BORDER;
    ctx.lineWidth = 1;
    ctx.setLineDash(setupZona ? [2.5, 2] : [1.5, 2.5]);
    ctx.strokeRect(
      Math.floor(left) + 0.5,
      Math.floor(top) + 0.5,
      Math.max(1, Math.round(plotRight - left) - 1),
      Math.max(1, Math.round(height) - 1),
    );
    ctx.restore();

    if (setupZona) {
      ctx.save();
      ctx.strokeStyle = TV_SETUP_BRD;
      ctx.lineWidth = 1.5;
      ctx.shadowColor = "rgba(255, 92, 26, 0.28)";
      ctx.shadowBlur = 3;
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
        if (Math.abs(out - levelY) < 9) {
          out = out <= levelY ? levelY - 9 : levelY + 9;
          moved = true;
        }
      }
      if (!moved) break;
    }
    return out;
  };

  ctx.font = `600 10px ${FONT_CHART}`;
  const etiquetas: Array<{ x: number; y: number; w: number; h: number }> = [];
  const prioridad = [...cajas].sort((a, b) => {
    const pa = a.setupZona ? 0 : (esTesteada(a.z) ? 2 : 1);
    const pb = b.setupZona ? 0 : (esTesteada(b.z) ? 2 : 1);
    return pa - pb || distPrecio(a.z, precioRef) - distPrecio(b.z, precioRef);
  });
  const reservaDerecha = plotRight - 78;
  for (const caja of prioridad) {
    const { z, setupZona, demanda, left, top, height, baseW } = caja;
    const texto = setupZona
      ? "ZONA DEL SETUP"
      : (esTesteada(z)
        ? (demanda ? "DEMANDA TESTEADA" : "OFERTA TESTEADA")
        : (demanda ? "DEMANDA FRESCA" : "OFERTA FRESCA"));
    const color = setupZona ? TV_SETUP_TXT : (esTesteada(z) ? TV_TEXT_TST : TV_TEXT);
    const textW = ctx.measureText(texto).width;
    const zonaLo = Math.min(z.proximal, z.distal);
    const zonaHi = Math.max(z.proximal, z.distal);
    let lastIntersectX: number | null = null;
    for (const vela of velas) {
      if (vela.high < zonaLo || vela.low > zonaHi) continue;
      const xVela = chart.timeScale().timeToCoordinate(vela.time as UTCTimestamp);
      if (xVela == null) continue;
      const x = Number(xVela);
      if (lastIntersectX == null || x > lastIntersectX) lastIntersectX = x;
    }
    const baseLabelX = left + baseW + 14;
    const clearX = lastIntersectX == null
      ? baseLabelX
      : Math.max(baseLabelX, lastIntersectX + Math.ceil(barW / 2) + 8);
    let labelX = Math.min(plotRight - textW - 14, clearX);
    const bottom = top + height;
    let labelY = height >= 13
      ? top + height / 2 + 3.5
      : (demanda ? top - 5 : bottom + 12);
    labelY = alejarDeNiveles(labelY);
    const cajaTxt = () => ({ x: labelX, y: labelY - 10, w: textW, h: 13 });
    const choca = () => etiquetas.some((prev) => {
      const cur = cajaTxt();
      const prevMid = prev.y + prev.h / 2;
      const curMid = cur.y + cur.h / 2;
      return Math.abs(prevMid - curMid) < 13
        && cur.x < prev.x + prev.w
        && cur.x + cur.w > prev.x;
    });
    if (choca()) {
      labelX += 130;
      if (labelX + textW > reservaDerecha || choca()) continue;
    }
    if (labelX + textW > plotRight - 8) continue;
    etiquetas.push(cajaTxt());
    ctx.save();
    ctx.shadowColor = "rgba(11, 11, 13, 0.95)";
    ctx.shadowBlur = 4;
    ctx.fillStyle = color;
    ctx.fillText(texto, labelX, labelY);
    ctx.restore();
  }

  const last = velas[velas.length - 1];
  const yC = last ? series.priceToCoordinate(last.close) : null;
  const setup = data.setup;
  const marcas: Array<{ y: number; texto: string; color: string; border: string; locked?: boolean }> = [];
  if (setup) {
    const yE = series.priceToCoordinate(setup.entrada);
    const yS = series.priceToCoordinate(setup.stop);
    const yT = series.priceToCoordinate(setup.objetivo);
    if (yE != null) marcas.push({ y: Number(yE), texto: "Entrada", color: NEON_BRIGHT, border: "rgba(255, 122, 0, 0.48)" });
    if (yS != null) marcas.push({ y: Number(yS), texto: "SL", color: BEAR, border: "rgba(255, 104, 110, 0.38)" });
    if (yT != null) marcas.push({ y: Number(yT), texto: "TP", color: BULL, border: "rgba(30, 232, 139, 0.38)" });
  }
  if (yC != null && last) {
    marcas.push({
      y: Number(yC),
      texto: formatoPrecio(last.close),
      color: TEXT_2,
      border: "rgba(255, 255, 255, 0.11)",
      locked: true,
    });
  }

  const axisLeft = plotW - escala;
  if (yC != null) {
    ctx.strokeStyle = "rgba(255, 255, 255, 0.12)";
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
      const wLabel = precioActual ? escala : (ctx.measureText(m.texto).width + 14);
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

    const entrada = colocadas.find((m) => m.texto === "Entrada");
    const sl = colocadas.find((m) => m.texto === "SL");
    if (entrada && sl && Math.abs(sl.labelY - entrada.labelY) < tagH + minGap) {
      sl.x = Math.max(8, entrada.x - sl.w - 8);
    }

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
    ctx.fillStyle = "#0B0B0D";
    ctx.fillRect(axisLeft, precioY - 16, escala + 2, 32);
    pill(
      ctx,
      formatoPrecio(last.close),
      axisLeft,
      precioY,
      TEXT_2,
      "rgba(255, 255, 255, 0.11)",
      escala,
    );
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

function velaDeTiempo(velas: Vela[], time: Time): Vela | null {
  const unix = tiempoUnix(time);
  if (unix == null) return null;
  return velas.find((v) => v.time === unix) ?? null;
}

export default function Chart({ data, marco }: Props) {
  const wrap = useRef<HTMLDivElement>(null);
  const host = useRef<HTMLDivElement>(null);
  const overlay = useRef<HTMLCanvasElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const [ohlc, setOhlc] = useState<OhlcVista | null>(null);

  useEffect(() => {
    if (!host.current || !wrap.current) return;
    const chart = createChart(host.current, {
      layout: {
        background: { type: ColorType.Solid, color: "#0B0B0D" },
        textColor: "#D1D4DC",
        fontFamily: FONT_CHART,
        fontSize: 12,
        attributionLogo: false,
      },
      localization: {
        locale: "es-ES",
        priceFormatter: (valor: number) => formatoPrecio(valor),
      },
      grid: {
        vertLines: { visible: true, color: "rgba(255, 255, 255, 0.045)", style: 0 },
        horzLines: { visible: true, color: "rgba(255, 255, 255, 0.045)", style: 0 },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: "rgba(255, 255, 255, 0.22)", width: 1, style: 2, labelBackgroundColor: "#16161A" },
        horzLine: { color: "rgba(255, 255, 255, 0.22)", width: 1, style: 2, labelBackgroundColor: "#16161A" },
      },
      rightPriceScale: {
        visible: Boolean(data),
        borderVisible: Boolean(data),
        borderColor: "rgba(255, 255, 255, 0.08)",
        scaleMargins: { top: 0.04, bottom: 0.06 },
        minimumWidth: 78,
        entireTextOnly: true,
      },
      timeScale: {
        borderColor: "rgba(255, 255, 255, 0.08)",
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 14,
        tickMarkFormatter: (time: Time) => formatoEjeTiempo(time),
      },
      autoSize: true,
    });
    const series = chart.addCandlestickSeries({
      upColor: "#089981",
      downColor: "#F23645",
      wickUpColor: "#089981",
      wickDownColor: "#F23645",
      borderVisible: true,
      borderUpColor: "#089981",
      borderDownColor: "#F23645",
      priceLineVisible: false,
      lastValueVisible: false,
    });
    chartRef.current = chart;
    seriesRef.current = series;

    const redraw = () => {
      if (!overlay.current || !host.current || !chartRef.current || !seriesRef.current || !data) return;
      pintarZonas(overlay.current, chartRef.current, seriesRef.current, data, marco, host.current.clientWidth);
    };
    const onCrosshair = (param: MouseEventParams<Time>) => {
      if (!data || param.time == null) {
        setOhlc(null);
        return;
      }
      const vela = velaDeTiempo(data.velas, param.time);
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
  }, [data, marco]);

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
    let vivo = true;
    void document.fonts.ready.then(() => {
      if (!vivo || !overlay.current || !chartRef.current || !seriesRef.current || !host.current) return;
      pintarZonas(overlay.current, chartRef.current, seriesRef.current, data, marco, host.current.clientWidth);
    });
    return () => {
      vivo = false;
    };
  }, [data, marco]);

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
