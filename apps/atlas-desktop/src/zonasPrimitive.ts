import type { CanvasRenderingTarget2D } from "fancy-canvas";
import type {
  IChartApi,
  ISeriesApi,
  ISeriesPrimitive,
  ISeriesPrimitivePaneRenderer,
  ISeriesPrimitivePaneView,
  SeriesAttachedParameter,
  Time,
  UTCTimestamp,
} from "lightweight-charts";
import { clampXInicio } from "./chartMath";
import type { ChartPayload, Marco, Vela, Zona } from "./types";

const BULL = "#089981";
const BEAR = "#F23645";
const ACCENT = "#C06BFF";
const TEXT_2 = "#B0B0B0";
const FONT_CHART = "Geist Mono Variable, Geist Mono, ui-monospace, monospace";
const TAG_BG = "rgba(27, 27, 27, 0.94)";
const PILL_H = 18;
const MIN_GAP_Y = 22;

const DEM_FILL = "rgba(8, 153, 129, 0.22)";
const SUP_FILL = "rgba(242, 54, 69, 0.22)";
const DEM_BRD = "rgba(8, 153, 129, 0.80)";
const SUP_BRD = "rgba(242, 54, 69, 0.80)";
const TEST_FILL_D = "rgba(8, 153, 129, 0.08)";
const TEST_FILL_S = "rgba(242, 54, 69, 0.08)";
const TEST_BRD = "rgba(154, 154, 154, 0.42)";

function pill(
  ctx: CanvasRenderingContext2D,
  texto: string,
  x: number,
  yCenter: number,
  textColor: string,
  borderColor: string,
  fill = TAG_BG,
  anchoFijo?: number,
) {
  ctx.font = `600 10.5px ${FONT_CHART}`;
  const padX = 7;
  const w = anchoFijo ?? (ctx.measureText(texto).width + padX * 2);
  const h = PILL_H;
  const top = Math.round(yCenter - h / 2);
  ctx.beginPath();
  ctx.roundRect(x, top, w, h, 5);
  ctx.fillStyle = fill;
  ctx.fill();
  ctx.strokeStyle = borderColor;
  ctx.lineWidth = 1;
  ctx.stroke();
  ctx.fillStyle = textColor;
  const textW = ctx.measureText(texto).width;
  const textX = anchoFijo ? x + Math.max(padX, (w - textW) / 2) : x + padX;
  ctx.fillText(texto, textX, top + 12.6);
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

function zonaEnRango(z: Zona, min: number, max: number) {
  const lo = Math.min(z.proximal, z.distal);
  const hi = Math.max(z.proximal, z.distal);
  return hi >= min && lo <= max;
}

export function zonasVisibles(data: ChartPayload, marco: Marco, encuadre: "precio" | "setup", velas: Vela[]): Zona[] {
  const lookback = LOOKBACK[marco] ?? 140;
  const recientes = velas.slice(-lookback);
  const precios: number[] = [];
  for (const vela of recientes) precios.push(vela.high, vela.low);
  if (encuadre === "setup" && data.setup) {
    precios.push(data.setup.entrada, data.setup.stop, data.setup.objetivo, data.setup.proximal, data.setup.distal);
  }
  const finitos = precios.filter((n) => Number.isFinite(n));
  const precio = velas[velas.length - 1]?.close ?? data.setup?.entrada ?? 0;
  const candidatas = zonasCandidatas(data.zonas ?? [], data.setup, precio);
  if (!finitos.length) return candidatas;
  const min = Math.min(...finitos);
  const max = Math.max(...finitos);
  const pad = Math.max((max - min) * 0.04, 0.2);
  return candidatas.filter((z) => mismaZonaSetup(z, data.setup) || zonaEnRango(z, min - pad, max + pad));
}

export function preciosEscala(data: ChartPayload, marco: Marco, encuadre: "precio" | "setup", velas: Vela[]): number[] {
  const lookback = LOOKBACK[marco] ?? 140;
  const recientes = velas.slice(-lookback);
  const precios: number[] = [];
  for (const vela of recientes) precios.push(vela.high, vela.low);
  if (encuadre === "setup") {
    for (const zona of zonasVisibles(data, marco, encuadre, velas)) precios.push(zona.proximal, zona.distal);
    if (data.setup) {
      precios.push(data.setup.entrada, data.setup.stop, data.setup.objetivo, data.setup.proximal, data.setup.distal);
    }
  }
  return precios.filter((n) => Number.isFinite(n));
}

export { LOOKBACK };

type VistaZonas = {
  data: ChartPayload | null;
  marco: Marco;
  encuadre: "precio" | "setup";
  velas: Vela[];
  formatoPrecio: (n: number) => string;
};

class ZonasRenderer implements ISeriesPrimitivePaneRenderer {
  constructor(private readonly fuente: ZonasPrimitive) {}

  draw(target: CanvasRenderingTarget2D): void {
    target.useMediaCoordinateSpace(({ context: ctx, mediaSize }) => {
      this.fuente.pintar(ctx, mediaSize.width, mediaSize.height);
    });
  }
}

class ZonasPaneView implements ISeriesPrimitivePaneView {
  private readonly _renderer: ZonasRenderer;
  constructor(fuente: ZonasPrimitive) {
    this._renderer = new ZonasRenderer(fuente);
  }
  zOrder() {
    return "top" as const;
  }
  renderer() {
    return this._renderer;
  }
}

export class ZonasPrimitive implements ISeriesPrimitive<Time> {
  private chart: IChartApi | null = null;
  private series: ISeriesApi<"Candlestick"> | null = null;
  private requestUpdate: (() => void) | null = null;
  private vista: VistaZonas = {
    data: null,
    marco: "1D",
    encuadre: "setup",
    velas: [],
    formatoPrecio: (n) => String(n),
  };
  private readonly pane = new ZonasPaneView(this);

  attached(param: SeriesAttachedParameter<Time, "Candlestick">): void {
    this.chart = param.chart;
    this.series = param.series as ISeriesApi<"Candlestick">;
    this.requestUpdate = param.requestUpdate;
  }

  detached(): void {
    this.chart = null;
    this.series = null;
    this.requestUpdate = null;
  }

  setVista(vista: VistaZonas): void {
    this.vista = vista;
    this.requestUpdate?.();
  }

  paneViews() {
    return [this.pane];
  }

  pintar(ctx: CanvasRenderingContext2D, w: number, h: number): void {
    const chart = this.chart;
    const series = this.series;
    const { data, marco, encuadre, velas, formatoPrecio } = this.vista;
    if (!chart || !series || !data || !velas.length) return;

    const visibles = zonasVisibles(data, marco, encuadre, velas);
    const escalaW = chart.priceScale("right").width() || 72;
    const plotRight = Math.max(40, w - escalaW - 1);
    const plotBottom = h - 28;
    const rango = chart.timeScale().getVisibleLogicalRange();
    const timeToCoordinate = (time: number) => {
      const x = chart.timeScale().timeToCoordinate(time as UTCTimestamp);
      return x == null ? null : Number(x);
    };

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
      const left = clampXInicio({
        unixInicio: z.unix_inicio,
        velas,
        timeToCoordinate,
        visibleFrom: rango?.from ?? null,
        visibleTo: rango?.to ?? null,
        plotWidth: plotRight,
      });
      if (left == null) continue;
      cajas.push({ z, setupZona, demanda: z.tipo === "demanda", left, top, height, yP: Number(yP) });
    }

    for (const caja of cajas) {
      const { z, setupZona, demanda, left, top, height, yP } = caja;
      const testeada = esTesteada(z) && !setupZona;
      ctx.fillStyle = testeada ? (demanda ? TEST_FILL_D : TEST_FILL_S) : (demanda ? DEM_FILL : SUP_FILL);
      ctx.fillRect(left, top, Math.max(1, plotRight - left), height);
      ctx.save();
      ctx.strokeStyle = testeada ? TEST_BRD : (demanda ? DEM_BRD : SUP_BRD);
      ctx.lineWidth = 1.5;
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

    ctx.font = `600 10px ${FONT_CHART}`;
    for (const caja of cajas) {
      const { demanda, left, top, height } = caja;
      const texto = demanda ? "Demanda" : "Oferta";
      const fill = demanda ? BULL : BEAR;
      const pillW = ctx.measureText(texto).width + 14;
      let labelX = Math.min(plotRight - pillW - 10, Math.max(8, left + 10));
      let labelY = height >= 16 ? top + height / 2 : (demanda ? top - 12 : top + height + 12);
      labelY = alejarDeNiveles(labelY);
      pill(ctx, texto, labelX, labelY, "#FFFFFF", fill, fill);
    }

    const last = velas[velas.length - 1];
    const yC = last ? series.priceToCoordinate(last.close) : null;
    const setup = data.setup;
    const marcas: Array<{ y: number; texto: string; color: string; border: string; locked?: boolean }> = [];
    if (setup) {
      const yE = series.priceToCoordinate(setup.entrada);
      const yS = series.priceToCoordinate(setup.stop);
      const yT = series.priceToCoordinate(setup.objetivo);
      if (yE != null) marcas.push({ y: Number(yE), texto: "Entrada", color: ACCENT, border: "rgba(192, 107, 255, 0.70)" });
      if (yS != null) marcas.push({ y: Number(yS), texto: "SL", color: BEAR, border: "rgba(242, 54, 69, 0.70)" });
      if (yT != null) marcas.push({ y: Number(yT), texto: "TP", color: BULL, border: "rgba(8, 153, 129, 0.70)" });
    }
    if (yC != null && last) {
      marcas.push({
        y: Number(yC),
        texto: formatoPrecio(last.close),
        color: TEXT_2,
        border: "rgba(154, 154, 154, 0.32)",
        locked: true,
      });
    }

    const axisLeft = w - escalaW;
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
      for (const m of [...marcas].sort((a, b) => a.y - b.y)) {
        const precioActual = Boolean(m.locked);
        const wLabel = precioActual ? escalaW : (ctx.measureText(m.texto).width + 14);
        const x = precioActual ? axisLeft : Math.max(8, axisLeft - wLabel - 6);
        colocadas.push({ ...m, labelY: m.y, x, w: wLabel });
      }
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
      ctx.fillStyle = "#1B1B1B";
      ctx.fillRect(axisLeft, precioY - 16, escalaW + 2, 32);
      pill(ctx, formatoPrecio(last.close), axisLeft, precioY, TEXT_2, "rgba(154, 154, 154, 0.32)", TAG_BG, escalaW);
    }
  }
}
