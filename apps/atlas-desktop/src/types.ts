export type Marco = "1W" | "4D" | "2D" | "1D" | "4H" | "1H" | "30m" | "10m" | "5m";
export type Clase = "FUT" | "HL" | "CRZ" | "CFD" | "S/COT";
export type Direccion = "ALCISTA" | "BAJISTA" | "NEUTRAL";
export type Vista = "setups" | "sesgos" | "activos" | "avanzado";

export const MARCOS: Marco[] = ["1W", "4D", "2D", "1D", "4H", "1H", "30m", "10m", "5m"];
export const CLASES: Array<Clase | "Todos"> = ["Todos", "FUT", "HL", "CRZ", "S/COT"];

export interface Vela {
  time: number;
  tiempo: string;
  open: number;
  high: number;
  low: number;
  close: number;
}

export interface Zona {
  tipo: "demanda" | "oferta";
  patron: string;
  proximal: number;
  distal: number;
  entrada: number;
  stop: number;
  objetivo: number;
  rr: number;
  calidad: number;
  tier: string;
  fresca: boolean;
  toques: number;
  rota: boolean;
  unix_inicio: number;
  unix_fin: number;
  tiempo_inicio: string;
  tiempo_fin: string;
}

export interface Setup {
  activo: string;
  nombre: string;
  clase: Clase;
  marco: Marco;
  direccion: "ALCISTA" | "BAJISTA";
  entrada: number;
  stop: number;
  objetivo: number;
  rr: number;
  calidad: number;
  tier: "A+" | "A" | "B";
  razon: string;
  sesgo: Direccion;
  fuerza: string | null;
  en_zona: boolean;
  patron: string;
  fresca?: boolean;
  toques?: number;
  precio_actual?: number | null;
  distancia_pct?: number | null;
  referencia?: string | null;
}

export interface Paso1 {
  sesgo: Direccion;
  fuerza: string | null;
  puntuacion: number;
  cot: string | null;
  estacionalidad: string | null;
  valoracion: string | null;
  avisos: string[];
  cot_informe: string | null;
  precio_hasta: string | null;
  modo?: string;
}

export interface ChartPayload {
  activo: string;
  nombre: string;
  clase: Clase;
  marco: Marco;
  disponibilidad: {
    disponible: boolean;
    motivo?: string | null;
    accion?: string | null;
    limite?: string | null;
    barras?: number;
  };
  sesgo: Direccion;
  fuerza: string | null;
  paso1: Paso1;
  velas: Vela[];
  zonas: Zona[];
  setup: {
    direccion: "ALCISTA" | "BAJISTA";
    entrada: number;
    stop: number;
    objetivo: number;
    rr: number;
    calidad: number;
    tier: string;
    proximal: number;
    distal: number;
    unix_inicio: number;
    unix_fin: number;
    razon: string;
    tipo_zona: string;
  } | null;
}

export interface FilaSesgo {
  activo: string;
  nombre?: string;
  clase: Clase;
  sesgo: Direccion;
  fuerza?: string | null;
  puntuacion?: number;
  motivo_neutral?: string | null;
  cot?: string | null;
  estacionalidad?: string | null;
  valoracion?: string | null;
  cot_informe?: string | null;
  avisos?: number;
}

export interface Salud {
  ok: boolean;
  al_dia: boolean;
  conectado?: boolean;
  datos_cargados?: boolean;
  cot_hasta?: string | null;
  precios_hasta?: string | null;
  estado?: {
    cot?: { ultimo_disponible?: string | null };
    precios?: { ultima_barra?: string | null };
    accion?: string;
  };
}
