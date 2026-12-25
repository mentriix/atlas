const MOTIVOS: Record<string, string> = {
  sin_evidencia: "sin evidencia",
  sin_evidencia_cot: "sin evidencia COT",
  la_estacionalidad_nunca_decide_sola: "la estacionalidad no decide sola",
  puntuacion_insuficiente: "puntuación insuficiente",
  cot_y_valoracion_se_contradicen: "COT y valoración se contradicen",
  el_metodo_no_vende_indices_en_corto: "el método no vende índices en corto",
  indices_sin_valoracion_a_favor: "índice sin valoración a favor",
  indices_sin_dato_de_valoracion: "índice sin dato de valoración",
  cruce_una_pata_neutral: "cruce con una pata neutral",
  cruce_las_dos_patas_neutrales: "las dos patas neutrales",
  cruce_las_dos_patas_en_la_misma_direccion: "las dos patas en la misma dirección",
  cruce_pata_sin_datos: "una pata sin datos",
  sin_cot_solo_estacionalidad: "solo estacionalidad",
  sin_cot_solo_valoracion: "solo valoración",
  sin_cot_sin_evidencia: "sin COT y sin evidencia",
  sin_cot_estacionalidad_y_valoracion_se_contradicen: "estacionalidad y valoración se contradicen",
  pendiente_de_confirmar: "pendiente de confirmar",
  precios_no_descargados: "faltan precios",
  intradia_no_descargado: "faltan barras intradía",
  cruce_sin_serie_propia: "el cruce no tiene serie propia",
};

const FACTORES: Record<string, string> = {
  alcista: "alcista",
  bajista: "bajista",
  sin_extremo: "sin extremo",
  sin_evidencia_valida: "sin evidencia válida",
  conflicto: "conflicto",
  sin_datos: "sin datos",
  no_aplica: "no aplica",
  valida: "válida",
  fragil: "frágil",
  contradictoria: "contradictoria",
  anulada: "anulada",
  neutral: "neutral",
  infravalorado: "infravalorado",
  sobrevalorado: "sobrevalorado",
  en_rango: "en rango",
};

const PUNTO_MEDIO = "\u00B7";

function vacio(codigo: string | null | undefined): boolean {
  if (codigo == null) return true;
  const t = String(codigo).trim();
  return t === "" || t === "-" || t === "—" || t === "-/-" || t === "- / -";
}

export function motivo(codigo: string | null | undefined): string {
  if (vacio(codigo)) return "Sin dato";
  const texto = MOTIVOS[codigo!] ?? codigo!.replaceAll("_", " ");
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

export function factorCorto(codigo: string | null | undefined): string {
  const texto = factor(codigo);
  if (texto === "sin evidencia válida") return "sin evidencia";
  return texto;
}

export function factorCot(codigo: string | null | undefined): string {
  const texto = factorCorto(codigo);
  if (texto === "sin evidencia" || texto === "sin evidencia válida" || texto === "sin evidencia valida") {
    return "sin extremo";
  }
  return texto;
}

export function tickerCorto(simbolo: string | null | undefined): string {
  if (!simbolo || simbolo.includes(":")) return "";
  return simbolo;
}

export function p1Numero(
  fuerzaTxt: string | null | undefined,
  direccion: string | null | undefined,
  puntuacion?: number | null,
): number | null {
  if (puntuacion != null && Number.isFinite(puntuacion)) return puntuacion;
  const clave = (fuerzaTxt ?? "").trim().toLowerCase();
  const n = clave === "fuerte" ? 4 : clave === "moderado" || clave === "moderada" ? 3 : clave === "debil" || clave === "débil" ? 2 : null;
  if (n == null) return null;
  return direccion === "BAJISTA" ? -n : n;
}

export function etiquetaP1(
  fuerzaTxt: string | null | undefined,
  direccion: string | null | undefined,
  puntuacion?: number | null,
): string {
  const signed = p1Numero(fuerzaTxt, direccion, puntuacion);
  if (signed == null) return "";
  return `P1 ${signed > 0 ? "+" : ""}${signed}`;
}

export function sesgoDebil(fuerzaTxt: string | null | undefined, direccion: string | null | undefined, puntuacion?: number | null): boolean {
  const signed = p1Numero(fuerzaTxt, direccion, puntuacion);
  return signed != null && Math.abs(signed) <= 2;
}

export function factor(codigo: string | null | undefined): string {
  if (vacio(codigo)) return "sin dato";
  const raw = String(codigo).trim();
  if (FACTORES[raw]) return FACTORES[raw];
  if (raw.includes(" / ")) {
    const [a, b] = raw.split(" / ").map((p) => p.trim());
    if (!vacio(a) && ["alcista", "bajista", "neutral"].includes(a)) return factor(a);
    const partes = [a, b].filter((p) => !vacio(p)).map((p) => factor(p)).filter((p) => p !== "sin dato" && p !== "válida");
    return partes.length ? partes.join(", ") : "sin dato";
  }
  if (raw.includes(PUNTO_MEDIO)) {
    const partes = raw.split(PUNTO_MEDIO).map((p) => p.trim()).filter((p) => !vacio(p) && p !== "-");
    return partes.length ? partes.map((p) => factor(p)).join(", ") : "sin dato";
  }
  return raw.replaceAll("_", " ");
}

export function razonSesgo(f: {
  cot?: string | null;
  estacionalidad?: string | null;
  valoracion?: string | null;
  motivo_neutral?: string | null;
  sesgo?: string;
}): string {
  if (f.sesgo === "NEUTRAL" || (!f.cot && !f.estacionalidad && !f.valoracion)) {
    if (f.motivo_neutral) return motivo(f.motivo_neutral);
  }
  const partes = [
    !vacio(f.cot) ? `COT ${factor(f.cot)}` : null,
    !vacio(f.estacionalidad) ? `estacionalidad ${factor(f.estacionalidad)}` : null,
    !vacio(f.valoracion) ? `valoración ${factor(f.valoracion)}` : null,
  ].filter(Boolean);
  return partes.length ? partes.join(", ") : motivo(f.motivo_neutral);
}

const FUERZAS: Record<string, string> = {
  fuerte: "Fuerte",
  moderado: "Moderado",
  moderada: "Moderado",
  debil: "Débil",
  débil: "Débil",
};

export function fuerza(txt: string | null | undefined): string {
  if (!txt) return "";
  const clave = txt.trim().toLowerCase();
  return FUERZAS[clave] ?? (txt.charAt(0).toUpperCase() + txt.slice(1));
}

export function decimalEs(n: number, dec: number): string {
  const valor = typeof n === "number" ? n : Number(String(n).replace(",", "."));
  if (!Number.isFinite(valor)) return String(n).replace(".", ",");
  return valor.toFixed(dec).replace(".", ",");
}

export function precio(n: number | null | undefined): string {
  if (n == null || Number.isNaN(n)) return "Sin dato";
  const abs = Math.abs(n);
  const dec = abs >= 1000 ? 2 : abs >= 100 ? 2 : abs >= 1 ? 4 : 5;
  return decimalEs(n, dec);
}

export function etiquetaDir(d: string): string {
  if (d === "ALCISTA") return "Alcista";
  if (d === "BAJISTA") return "Bajista";
  return "Neutral";
}

const NOMBRES: Record<string, string> = {
  HO: "Gasóleo ULSD",
  GF: "Ganado de engorde",
  AAPL: "Apple",
  BTC: "Bitcoin CME",
  ETH: "Ether CME",
  LE: "Ganado vivo",
  HE: "Cerdo magro",
  RB: "Gasolina RBOB",
  NG: "Gas natural",
};

export function nombreCorto(simbolo: string, nombre?: string | null): string {
  if (NOMBRES[simbolo]) return NOMBRES[simbolo];
  if (simbolo === "xyz:GOLD") return "Oro perpetuo";
  if (simbolo.startsWith("xyz:")) {
    const base = (nombre || "").split("(")[0].replace(/perpetuo.*/i, "").trim();
    return base ? `${base} perpetuo` : "Perpetuo";
  }
  const bruto = (nombre || "").trim();
  if (/heating oil/i.test(bruto)) return "Gasóleo ULSD";
  if (/feeder cattle/i.test(bruto)) return "Ganado de engorde";
  const limpio = bruto.replace(/\s*\((CFD|CME|[A-Z]{3})\)\s*/gi, "").trim();
  return limpio || simbolo;
}

export function etiquetaClase(c: string): string {
  if (c === "FUT") return "Futuros";
  if (c === "HL") return "Hyperliquid";
  if (c === "CRZ") return "Cruces";
  if (c === "CFD") return "CFD";
  if (c === "S/COT") return "Sin COT";
  return c;
}

const GRUPOS: Record<string, string> = {
  acciones: "Acciones",
  agricolas: "Agrícolas",
  bonos: "Bonos",
  cripto: "Cripto",
  divisas: "Divisas",
  energia: "Energía",
  indices: "Índices",
  metales: "Metales",
};

export function etiquetaGrupo(g: string): string {
  if (!g) return g;
  return GRUPOS[g] ?? g.charAt(0).toUpperCase() + g.slice(1);
}

export function rr(n: number | null | undefined): string {
  if (n == null || Number.isNaN(n)) return "Sin dato";
  return `${decimalEs(n, 2)}R`;
}

export function etiquetaPatron(patron?: string | null): string {
  if (!patron) return "";
  const clave = patron.toUpperCase();
  if (clave === "D" + "BR" || clave === "R" + "BR") return "Demanda";
  if (clave === "R" + "BD" || clave === "D" + "BD") return "Oferta";
  if (clave === "DEMANDA") return "Demanda";
  if (clave === "OFERTA") return "Oferta";
  return "";
}

export function contextoSetup(s: {
  patron?: string;
  fresca?: boolean;
  toques?: number;
  en_zona?: boolean;
  distancia_pct?: number | null;
}): string {
  const zona = etiquetaPatron(s.patron);
  const frescura = s.fresca || !s.toques ? "fresca" : `${s.toques} toque${s.toques === 1 ? "" : "s"}`;
  const dist = s.en_zona
    ? "en zona"
    : s.distancia_pct != null
      ? `a ${decimalEs(Number(s.distancia_pct), 1)} % de entrada`
      : "distancia no disponible";
  return [zona, frescura, dist].filter(Boolean).join("  ");
}

export function frase(texto: string) {
  return texto ? texto.charAt(0).toUpperCase() + texto.slice(1) : texto;
}

export function tonoFactor(valor: string): "bull" | "bear" | "flat" | "mute" {
  const v = valor.toLowerCase();
  if (v.includes("alcista") || v.includes("infravalorado")) return "bull";
  if (v.includes("bajista") || v.includes("sobrevalorado")) return "bear";
  if (v.includes("sin ") || v.includes("no aplica") || v.includes("conflicto")) return "mute";
  return "flat";
}

export function claseTono(tono: "bull" | "bear" | "flat" | "mute"): string {
  if (tono === "bull") return "tone-bull";
  if (tono === "bear") return "tone-bear";
  if (tono === "mute") return "tone-3";
  return "tone-2";
}
