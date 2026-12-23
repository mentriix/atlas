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

export function motivo(codigo: string | null | undefined): string {
  if (!codigo) return "—";
  return MOTIVOS[codigo] ?? codigo.replaceAll("_", " ");
}

export function factor(codigo: string | null | undefined): string {
  if (!codigo) return "—";
  if (FACTORES[codigo]) return FACTORES[codigo];
  if (codigo.includes(" / ")) {
    const [a, b] = codigo.split(" / ");
    return `${factor(a)} · ${factor(b)}`;
  }
  return codigo.replaceAll("_", " ");
}

export function fuerza(txt: string | null | undefined): string {
  if (!txt) return "";
  return txt;
}

export function precio(n: number | null | undefined): string {
  if (n == null || Number.isNaN(n)) return "—";
  const abs = Math.abs(n);
  const dec = abs >= 1000 ? 2 : abs >= 100 ? 2 : abs >= 1 ? 4 : 5;
  return n.toLocaleString("es-ES", { minimumFractionDigits: dec, maximumFractionDigits: dec });
}
