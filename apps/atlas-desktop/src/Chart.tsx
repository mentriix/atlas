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

const BULL = "#1EE88B";
const BEAR = "#FF686E";
const NEON = "#FF7A00";
const NEON_BRIGHT = "#FFAD33";
const TEXT_2 = "#C6C6CC";
const TAG_BG = "rgba(11, 11, 13, 0.88)";
const PILL_H = 18;
const SAFE_PAD = 6;

function pill(
  ctx: CanvasRenderingContext2D,
  texto: string,
  x: number,
  yCenter: number,
  textColor: string,
  borderColor: string,
  anchoFijo?: number,
) {
  ctx.font = "500 10.5px IBM Plex Mono, monospace";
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

  const lineasZona: number[] = [];
  for (const z of ordenadas) {
    const yP0 = series.priceToCoordinate(z.proximal);
    const yD0 = series.priceToCoordinate(z.distal);
    if (yP0 != null) lineasZona.push(Number(yP0));
    if (yD0 != null) lineasZona.push(Number(yD0));
  }
  if (data.setup) {
    const yE0 = series.priceToCoordinate(data.setup.entrada);
    if (yE0 != null) lineasZona.push(Number(yE0));
  }

  const cruzaLinea = (top: number, th: number) =>
    lineasZona.some((yLine) => yLine >= top - 1 && yLine <= top + th + 1);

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

    const grad = ctx.createLinearGradient(0, yP, 0, yD);
    if (demanda) {
      if (setupZona) {
        grad.addColorStop(0, "rgba(30, 232, 139, 0.20)");
        grad.addColorStop(1, "rgba(30, 232, 139, 0.03)");
      } else {
        grad.addColorStop(0, "rgba(30, 232, 139, 0.10)");
        grad.addColorStop(1, "rgba(30, 232, 139, 0.015)");
      }
    } else if (setupZona) {
      grad.addColorStop(0, "rgba(255, 104, 110, 0.20)");
      grad.addColorStop(1, "rgba(255, 104, 110, 0.03)");
    } else {
      grad.addColorStop(0, "rgba(255, 104, 110, 0.10)");
      grad.addColorStop(1, "rgba(255, 104, 110, 0.015)");
    }
    ctx.fillStyle = grad;
    ctx.fillRect(left, top, width, height);

    ctx.save();
    ctx.strokeStyle = demanda ? "rgba(30, 232, 139, 0.22)" : "rgba(255, 104, 110, 0.22)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(left, yD);
    ctx.lineTo(left + width, yD);
    ctx.stroke();
    ctx.restore();

    ctx.save();
    if (setupZona) {
      ctx.strokeStyle = NEON;
      ctx.lineWidth = 1.5;
      ctx.shadowColor = "rgba(255, 122, 0, 0.45)";
      ctx.shadowBlur = 6;
    } else {
      ctx.strokeStyle = demanda ? BULL : BEAR;
      ctx.lineWidth = 1;
    }
    ctx.beginPath();
    ctx.moveTo(left, yP);
    ctx.lineTo(left + width, yP);
    ctx.stroke();
    ctx.restore();

    const nombre = setupZona ? "Zona del setup" : (demanda ? "Demanda" : "Oferta");
    const textColor = setupZona ? NEON_BRIGHT : (demanda ? BULL : BEAR);
    const borderColor = setupZona
      ? "rgba(255, 122, 0, 0.48)"
      : (demanda ? "rgba(30, 232, 139, 0.38)" : "rgba(255, 104, 110, 0.38)");
    ctx.font = "500 10.5px IBM Plex Mono, monospace";
    const tw = ctx.measureText(nombre).width + 14;
    const th = PILL_H;
    let lx = left + 4;
    if (lx + tw > xFin) lx = Math.max(4, xFin - tw);

    const candidatos: number[] = [];
    if (setupZona) {
      candidatos.push(demanda ? yP - th - SAFE_PAD : yP + SAFE_PAD);
      candidatos.push(demanda ? Math.max(yP, yD) + SAFE_PAD : Math.min(yP, yD) - th - SAFE_PAD);
      candidatos.push(demanda ? yP + SAFE_PAD : yP - th - SAFE_PAD);
    } else if (demanda) {
      if (height >= th + SAFE_PAD * 2) candidatos.push(yP + SAFE_PAD);
      candidatos.push(yP - th - SAFE_PAD);
      candidatos.push(Math.max(yP, yD) + SAFE_PAD);
      candidatos.push(yP + SAFE_PAD);
      candidatos.push(Math.min(yP, yD) - th - SAFE_PAD);
    } else {
      if (height >= th + SAFE_PAD * 2) candidatos.push(yP - th - SAFE_PAD);
      candidatos.push(yP - th - SAFE_PAD);
      candidatos.push(Math.min(yP, yD) - th - SAFE_PAD);
      candidatos.push(yP + SAFE_PAD);
      candidatos.push(Math.max(yP, yD) + SAFE_PAD);
    }
    for (let extra = 1; extra <= 6; extra += 1) {
      candidatos.push(yP + SAFE_PAD + extra * (th + 4));
      candidatos.push(yP - th - SAFE_PAD - extra * (th + 4));
    }

    let ly: number | null = null;
    for (const cand of candidatos) {
      if (cand < 2 || cand + th > plotBottom) continue;
      if (cruzaLinea(cand, th)) continue;
      const caja = { x: lx, y: cand, w: tw, h: th };
      if (ocupadas.some((prev) => cajasSolapan(caja, prev))) continue;
      ly = cand;
      break;
    }
    if (ly == null) continue;
    ocupadas.push({ x: lx, y: ly, w: tw, h: th });
    pill(ctx, nombre, lx, ly + th / 2, textColor, borderColor);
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
    ctx.lineTo(axisLeft, Number(yC));
    ctx.stroke();
    ctx.setLineDash([]);
  }

  if (marcas.length) {
    ctx.font = "500 10.5px IBM Plex Mono, monospace";
    const tagH = PILL_H;
    const minGap = 4;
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
      ctx.setLineDash([5, 4]);
      ctx.beginPath();
      ctx.moveTo(0, m.y);
      ctx.lineTo(axisLeft, m.y);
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
        textColor: "#C6C6CC",
        fontFamily: "IBM Plex Mono, IBM Plex Sans, monospace",
        fontSize: 11,
        attributionLogo: false,
      },
      localization: {
        locale: "es-ES",
        priceFormatter: (valor: number) => formatoPrecio(valor),
      },
      grid: {
        vertLines: { visible: false, color: "rgba(255, 255, 255, 0.035)" },
        horzLines: { color: "rgba(255, 255, 255, 0.035)" },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: "rgba(255, 255, 255, 0.16)", width: 1, style: 2, labelBackgroundColor: "#141416" },
        horzLine: { color: "rgba(255, 255, 255, 0.16)", width: 1, style: 2, labelBackgroundColor: "#141416" },
      },
      rightPriceScale: {
        borderColor: "rgba(255, 255, 255, 0.05)",
        scaleMargins: { top: 0.04, bottom: 0.06 },
        minimumWidth: 78,
      },
      timeScale: {
        borderColor: "rgba(255, 255, 255, 0.05)",
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 14,
        tickMarkFormatter: (time: Time) => formatoEjeTiempo(time),
      },
      autoSize: true,
    });
    const series = chart.addCandlestickSeries({
      upColor: "#1EE88B",
      downColor: "#FF686E",
      wickUpColor: "#1EE88B",
      wickDownColor: "#FF686E",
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
  }, [data, marco]);

  return (
    <div className="chart-wrap" data-testid="chart" ref={wrap}>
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
      {!data ? <div className="chart-empty">Selecciona un setup para ver el gráfico</div> : null}
    </div>
  );
}
