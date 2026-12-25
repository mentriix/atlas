import type { ChartPayload, Clase, FilaSesgo, Setup, Vela, Zona } from "./types";

export type DemoMode = "off" | "data" | "loading" | "empty" | "error";

export function demoMode(): DemoMode {
  if (typeof window === "undefined") return "off";
  const q = new URLSearchParams(window.location.search);
  if (q.get("demo_loading") === "1") return "loading";
  if (q.get("demo_empty") === "1") return "empty";
  if (q.get("demo_error") === "1") return "error";
  if (q.get("demo") === "1") return "data";
  return "off";
}

function velasDesde(base: number, drift: number, n = 90, start = 1_725_000_000): Vela[] {
  const out: Vela[] = [];
  let close = base;
  for (let i = 0; i < n; i += 1) {
    const wave = Math.sin(i / 5.2) * base * 0.012 + Math.cos(i / 9.4) * base * 0.006;
    const open = close;
    close = Math.max(base * 0.7, open + drift + wave * 0.15);
    const high = Math.max(open, close) + Math.abs(wave) * 0.35 + base * 0.002;
    const low = Math.min(open, close) - Math.abs(wave) * 0.28 - base * 0.002;
    const time = start + i * 86400;
    out.push({
      time,
      tiempo: new Date(time * 1000).toISOString().slice(0, 10),
      open,
      high,
      low,
      close,
    });
  }
  return out;
}

function zona(
  tipo: "demanda" | "oferta",
  proximal: number,
  distal: number,
  entrada: number,
  stop: number,
  objetivo: number,
  unix_inicio: number,
  unix_fin: number,
  fresca: boolean,
  tier: string,
): Zona {
  return {
    tipo,
    patron: tipo === "demanda" ? "DEMANDA" : "OFERTA",
    proximal,
    distal,
    entrada,
    stop,
    objetivo,
    rr: Math.abs(objetivo - entrada) / Math.max(Math.abs(entrada - stop), 0.0001),
    calidad: tier === "A+" ? 86 : 74,
    tier,
    fresca,
    toques: fresca ? 0 : 2,
    rota: false,
    unix_inicio,
    unix_fin,
    tiempo_inicio: new Date(unix_inicio * 1000).toISOString().slice(0, 10),
    tiempo_fin: new Date(unix_fin * 1000).toISOString().slice(0, 10),
  };
}

const GC_VELAS = velasDesde(2620, 1.8);
const CL_VELAS = velasDesde(78.4, -0.08);
const ES_VELAS = velasDesde(5680, 2.4);
const LAST_GC = GC_VELAS[GC_VELAS.length - 1];
const LAST_CL = CL_VELAS[CL_VELAS.length - 1];
const LAST_ES = ES_VELAS[ES_VELAS.length - 1];

export const DEMO_SETUPS: Setup[] = [
  {
    activo: "GC",
    nombre: "Oro",
    clase: "FUT",
    marco: "1D",
    direccion: "ALCISTA",
    entrada: 2684.2,
    stop: 2651.8,
    objetivo: 2781.4,
    rr: 3.0,
    calidad: 88,
    tier: "A+",
    razon: "Demanda fresca alineada con sesgo",
    sesgo: "ALCISTA",
    fuerza: "moderado",
    en_zona: false,
    patron: "DEMANDA",
    fresca: true,
    toques: 0,
    precio_actual: LAST_GC.close,
    distancia_pct: 1.4,
  },
  {
    activo: "ES",
    nombre: "S&P 500 mini",
    clase: "FUT",
    marco: "1D",
    direccion: "ALCISTA",
    entrada: 5712.5,
    stop: 5668.0,
    objetivo: 5846.0,
    rr: 3.0,
    calidad: 79,
    tier: "A",
    razon: "Demanda fresca",
    sesgo: "ALCISTA",
    fuerza: "fuerte",
    en_zona: true,
    patron: "DEMANDA",
    fresca: true,
    toques: 0,
    precio_actual: LAST_ES.close,
    distancia_pct: 0.2,
  },
  {
    activo: "CL",
    nombre: "Petróleo WTI",
    clase: "FUT",
    marco: "1D",
    direccion: "BAJISTA",
    entrada: 71.42,
    stop: 73.18,
    objetivo: 66.14,
    rr: 3.0,
    calidad: 84,
    tier: "A+",
    razon: "Oferta fresca alineada con sesgo",
    sesgo: "BAJISTA",
    fuerza: "moderado",
    en_zona: false,
    patron: "OFERTA",
    fresca: true,
    toques: 0,
    precio_actual: LAST_CL.close,
    distancia_pct: 2.1,
  },
  {
    activo: "SOL",
    nombre: "Solana",
    clase: "HL",
    marco: "1D",
    direccion: "ALCISTA",
    entrada: 178.4,
    stop: 171.2,
    objetivo: 200.0,
    rr: 3.0,
    calidad: 76,
    tier: "A",
    razon: "Demanda fresca",
    sesgo: "ALCISTA",
    fuerza: "debil",
    en_zona: false,
    patron: "DEMANDA",
    fresca: true,
    toques: 0,
    precio_actual: 184.1,
    distancia_pct: 3.2,
  },
];

function chartDe(setup: Setup, velas: Vela[], extra: Zona[]): ChartPayload {
  const last = velas[velas.length - 1];
  const demanda = setup.direccion === "ALCISTA";
  const setupZona = zona(
    demanda ? "demanda" : "oferta",
    setup.entrada,
    demanda ? setup.stop + (setup.entrada - setup.stop) * 0.25 : setup.stop - (setup.stop - setup.entrada) * 0.25,
    setup.entrada,
    setup.stop,
    setup.objetivo,
    velas[Math.max(0, velas.length - 28)].time,
    last.time,
    true,
    setup.tier,
  );
  return {
    activo: setup.activo,
    nombre: setup.nombre,
    clase: setup.clase,
    marco: setup.marco,
    disponibilidad: { disponible: true, barras: velas.length },
    sesgo: setup.sesgo,
    fuerza: setup.fuerza,
    paso1: {
      sesgo: setup.sesgo,
      fuerza: setup.fuerza,
      puntuacion: setup.direccion === "ALCISTA" ? 3 : -3,
      cot: setup.direccion === "ALCISTA" ? "alcista" : "bajista",
      estacionalidad: "alcista / valida",
      valoracion: "en_rango",
      avisos: [],
      cot_informe: "2026-12-16",
      precio_hasta: last.tiempo,
    },
    velas,
    zonas: [setupZona, ...extra],
    setup: {
      direccion: setup.direccion,
      entrada: setup.entrada,
      stop: setup.stop,
      objetivo: setup.objetivo,
      rr: setup.rr,
      calidad: setup.calidad,
      tier: setup.tier,
      proximal: setupZona.proximal,
      distal: setupZona.distal,
      unix_inicio: setupZona.unix_inicio,
      unix_fin: setupZona.unix_fin,
      razon: setup.razon,
      tipo_zona: setupZona.tipo,
    },
  };
}

export const DEMO_CHARTS: Record<string, ChartPayload> = {
  GC: chartDe(DEMO_SETUPS[0], GC_VELAS, [
    zona("oferta", 2768, 2794, 2768, 2802, 2688, GC_VELAS[40].time, LAST_GC.time, false, "B"),
    zona("demanda", 2610, 2588, 2610, 2574, 2702, GC_VELAS[18].time, LAST_GC.time, true, "A"),
  ]),
  ES: chartDe(DEMO_SETUPS[1], ES_VELAS, [
    zona("oferta", 5820, 5864, 5820, 5888, 5680, ES_VELAS[44].time, LAST_ES.time, true, "A"),
  ]),
  CL: chartDe(DEMO_SETUPS[2], CL_VELAS, [
    zona("demanda", 67.1, 66.2, 67.1, 65.7, 71.8, CL_VELAS[36].time, LAST_CL.time, false, "B"),
    zona("oferta", 74.8, 75.6, 74.8, 76.2, 70.1, CL_VELAS[22].time, LAST_CL.time, true, "A"),
  ]),
  SOL: chartDe(DEMO_SETUPS[3], velasDesde(168, 0.18), []),
};

export const DEMO_SESGOS = {
  alcistas: 8,
  bajistas: 5,
  neutrales: 11,
  activos: [
    fila("GC", "Oro", "FUT", "ALCISTA", "moderado", 3, "alcista", "alcista / fragil", "en_rango"),
    fila("ES", "S&P 500 mini", "FUT", "ALCISTA", "fuerte", 4, "alcista", "alcista / valida", "en_rango"),
    fila("YM", "Dow Jones mini", "FUT", "ALCISTA", "fuerte", 4, "alcista", "alcista / valida", "infravalorado"),
    fila("NQ", "Nasdaq 100 mini", "FUT", "ALCISTA", "moderado", 3, "alcista", "neutral", "en_rango"),
    fila("CL", "Petróleo WTI", "FUT", "BAJISTA", "moderado", -3, "bajista", "bajista / valida", "sobrevalorado"),
    fila("NG", "Gas natural", "FUT", "BAJISTA", "debil", -2, "bajista", "neutral", "en_rango"),
    fila("SI", "Plata", "FUT", "ALCISTA", "moderado", 3, "alcista", "alcista / fragil", "en_rango"),
    fila("HG", "Cobre", "FUT", "BAJISTA", "moderado", -3, "bajista", "bajista / fragil", "en_rango"),
    fila("ZC", "Maíz", "FUT", "ALCISTA", "debil", 2, "alcista", "neutral", "infravalorado"),
    fila("ZW", "Trigo", "FUT", "BAJISTA", "moderado", -3, "bajista", "neutral", "en_rango"),
    fila("6E", "Euro FX", "FUT", "ALCISTA", "debil", 2, "sin_extremo", "alcista / valida", "en_rango"),
    fila("SOL", "Solana", "HL", "ALCISTA", "debil", 2, "sin_datos", "alcista / fragil", "en_rango"),
    fila("BTC", "Bitcoin CME", "FUT", "BAJISTA", "debil", -2, "bajista", "neutral", "sobrevalorado"),
  ] as FilaSesgo[],
  neutrales_filas: [
    fila("ZN", "Nota 10 años", "FUT", "NEUTRAL", null, 0, "sin_extremo", "neutral", "en_rango", "sin evidencia"),
    fila("ZB", "Bono 30 años", "FUT", "NEUTRAL", null, 1, "alcista", "bajista / valida", "en_rango", "COT y valoración se contradicen"),
    fila("EURUSD", "Euro dólar", "CRZ", "NEUTRAL", null, 0, "sin_datos", "neutral", "no_aplica", "cruce con una pata neutral"),
    fila("AAPL", "Apple", "S/COT", "NEUTRAL", null, 0, "no_aplica", "neutral", "en_rango", "solo estacionalidad"),
    fila("GER40", "DAX CFD", "CFD", "NEUTRAL", null, 1, "sin_datos", "alcista / fragil", "en_rango", "puntuación insuficiente"),
    fila("HE", "Cerdo magro", "FUT", "NEUTRAL", null, 0, "sin_extremo", "neutral", "en_rango", "sin evidencia"),
    fila("LE", "Ganado vivo", "FUT", "NEUTRAL", null, -1, "bajista", "alcista / fragil", "en_rango", "puntuación insuficiente"),
    fila("KC", "Café", "FUT", "NEUTRAL", null, 0, "sin_extremo", "neutral", "en_rango", "sin evidencia"),
    fila("SB", "Azúcar", "FUT", "NEUTRAL", null, 1, "alcista", "neutral", "en_rango", "la estacionalidad no decide sola"),
    fila("CT", "Algodón", "FUT", "NEUTRAL", null, 0, "sin_extremo", "neutral", "en_rango", "sin evidencia"),
    fila("PA", "Paladio", "FUT", "NEUTRAL", null, 0, "conflicto", "neutral", "en_rango", "sin evidencia"),
  ] as FilaSesgo[],
};

function fila(
  activo: string,
  nombre: string,
  clase: Clase,
  sesgo: FilaSesgo["sesgo"],
  fuerza: string | null,
  puntuacion: number,
  cot: string,
  estacionalidad: string,
  valoracion: string,
  motivo_neutral?: string,
): FilaSesgo {
  return {
    activo,
    nombre,
    clase,
    sesgo,
    fuerza,
    puntuacion,
    cot,
    estacionalidad,
    valoracion,
    motivo_neutral: motivo_neutral ?? null,
    cot_informe: "2026-12-16",
    avisos: 0,
  };
}

export const DEMO_UNIVERSO: Array<{ simbolo: string; nombre: string; clase: Clase; grupo: string; modo: string }> = [
  { simbolo: "GC", nombre: "Oro", clase: "FUT", grupo: "metales", modo: "futuros" },
  { simbolo: "SI", nombre: "Plata", clase: "FUT", grupo: "metales", modo: "futuros" },
  { simbolo: "HG", nombre: "Cobre", clase: "FUT", grupo: "metales", modo: "futuros" },
  { simbolo: "CL", nombre: "Petróleo WTI", clase: "FUT", grupo: "energia", modo: "futuros" },
  { simbolo: "NG", nombre: "Gas natural", clase: "FUT", grupo: "energia", modo: "futuros" },
  { simbolo: "ES", nombre: "S&P 500 mini", clase: "FUT", grupo: "indices", modo: "futuros" },
  { simbolo: "NQ", nombre: "Nasdaq 100 mini", clase: "FUT", grupo: "indices", modo: "futuros" },
  { simbolo: "YM", nombre: "Dow Jones mini", clase: "FUT", grupo: "indices", modo: "futuros" },
  { simbolo: "ZC", nombre: "Maíz", clase: "FUT", grupo: "agricolas", modo: "futuros" },
  { simbolo: "ZW", nombre: "Trigo", clase: "FUT", grupo: "agricolas", modo: "futuros" },
  { simbolo: "ZN", nombre: "Nota 10 años", clase: "FUT", grupo: "bonos", modo: "futuros" },
  { simbolo: "6E", nombre: "Euro FX", clase: "FUT", grupo: "divisas", modo: "futuros" },
  { simbolo: "BTC", nombre: "Bitcoin CME", clase: "FUT", grupo: "cripto", modo: "futuros" },
  { simbolo: "SOL", nombre: "Solana", clase: "HL", grupo: "cripto", modo: "sin_cot" },
  { simbolo: "EURUSD", nombre: "Euro dólar", clase: "CRZ", grupo: "divisas", modo: "cruce" },
  { simbolo: "GER40", nombre: "DAX CFD", clase: "CFD", grupo: "indices", modo: "cfd" },
  { simbolo: "AAPL", nombre: "Apple", clase: "S/COT", grupo: "acciones", modo: "sin_cot" },
];

export const DEMO_SALUD = {
  ok: true,
  al_dia: true,
  conectado: true,
  datos_cargados: true,
  cot_hasta: "2026-12-16",
  precios_hasta: "2026-12-24",
  estado: {
    cot: { ultimo_disponible: "2026-12-16" },
    precios: { ultima_barra: "2026-12-24" },
    accion: "al día",
  },
};
