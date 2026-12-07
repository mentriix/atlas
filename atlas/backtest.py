"""Backtest del propio sesgo (`atlas probar`).

Para cada fecha de corte (una cada `paso_dias`) se calcula el sesgo EXACTAMENTE igual que
con `atlas sesgo --fecha`, es decir, solo con lo que se conocía ese día, y se mide lo que
hizo el precio después a 4 semanas, 8 semanas y 3 meses:

    entrada = primer cierre con fecha >= fecha de corte
    salida  = último cierre con fecha <= entrada + horizonte
    acierto = el precio fue en la dirección del sesgo

PERIODOS (reglas_sesgo.yaml -> backtest.periodos)
  El resultado se da para todo el intervalo y, por separado, para cada periodo declarado.
  Por defecto: «ajuste» (2012-2019) y «validacion» (2020 en adelante). Cualquier decisión
  sobre pesos, umbrales o etiquetas debe tomarse mirando SOLO el periodo de ajuste; la
  validación sirve para comprobar después si se sostiene. Un corte pertenece al periodo de
  su fecha (su resultado puede terminar unas semanas dentro del periodo siguiente).

Cómo leer cada celda
  acierto            fracción de señales en las que el precio fue a favor
  acierto_esperado   lo que habría acertado esa misma dirección SIN ninguna señal: la tasa
                     base del mismo activo en ese mismo periodo (cuánto sube o baja de por
                     sí), medida solo en los cortes en los que el activo tenía COT, y
                     ponderada por las señales
  exceso             acierto - acierto_esperado: lo único que aporta el sesgo
  error_tipico       error típico ingenuo de `acierto` (raíz de p(1-p)/n). Es OPTIMISTA: las
                     señales no son independientes (ver advertencias).

Desgloses: por dirección (`resultado`), por fuerza, por grupo, por activo, por factores que
votaron (`por_composicion`), por número de estadísticas COT válidas (`por_estadisticas_cot`) y
cruces con la dirección: puntuación acumulada (`por_direccion_y_puntos`: «BAJISTA_3+» son
los bajistas con 3 puntos o más), grupo, composición, activo, año del corte, tipo de serie de
precios con que se mide (`por_direccion_y_serie`) y qué grupos del COT sostienen la señal
(`por_direccion_y_grupo_cot`: commercials, minoristas o ambos). Los cuatro últimos sirven para
diagnosticar de dónde viene el resultado de una dirección (ronda 4, sesgo bajista).

Los horizontes de evaluación son los de `backtest.horizontes_evaluacion`, fijos e independientes
de `casos.horizontes`, para poder comparar variantes de reglas con la misma vara de medir.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

import numpy as np

from .config import cargar_catalogo, cargar_reglas, referencia_reglas
from .sesgo import NUEVA_YORK, calcular, cargar_datos

DESGLOSES = ("resultado", "por_fuerza", "por_grupo", "por_activo", "por_composicion", "por_estadisticas_cot",
             "por_direccion_y_puntos", "por_direccion_y_grupo", "por_direccion_y_composicion",
             "por_direccion_y_activo", "por_direccion_y_anio", "por_direccion_y_serie", "por_direccion_y_grupo_cot")


def retorno_posterior(fechas: np.ndarray, px: np.ndarray, corte: date, dias: int,
                      espera: int = 10, tolerancia: int = 7) -> float | None:
    """Retorno desde el primer cierre >= corte hasta el último cierre <= entrada + días.

    None si no hay cierre cerca del corte, si el horizonte no ha terminado o si hay un hueco
    de precios al final del horizonte.
    """
    e = int(np.searchsorted(fechas, np.datetime64(corte, "D"), side="left"))
    if e >= len(px) or (fechas[e] - np.datetime64(corte, "D")).astype(int) > espera:
        return None
    objetivo = fechas[e] + np.timedelta64(dias, "D")
    if fechas[-1] < objetivo:
        return None
    s = int(np.searchsorted(fechas, objetivo, side="right")) - 1
    if s <= e or (objetivo - fechas[s]).astype(int) > tolerancia:
        return None
    return float(px[s] / px[e] - 1.0)


def composicion(r: dict) -> str:
    """Qué factores votaron a favor del sesgo, p. ej. 'cot_reforzado+valoracion'."""
    signo = 1 if r["sesgo"] == "ALCISTA" else -1
    partes = []
    for nombre in ("cot", "valoracion", "estacionalidad", "divergencia"):
        f = r["factores"].get(nombre)
        if f and f["puntos"] * signo > 0:
            partes.append("cot_reforzado" if nombre == "cot" and r["cot"].get("reforzado") else nombre)
    return "+".join(partes) or "ninguno"


def grupos_cot(r: dict) -> str:
    """Qué grupos del COT tienen estadística válida a favor: commercials, minoristas, ambos o ninguno."""
    casos = r["cot"].get("casos", []) if isinstance(r.get("cot"), dict) else []
    grupos = sorted({c.get("grupo", "?") for c in casos if c.get("cuenta")})
    return "ambos" if len(grupos) > 1 else grupos[0] if grupos else "ninguno"


def tramo_estadisticas(n: int) -> str:
    return "1" if n <= 1 else "2-3" if n <= 3 else "4-6" if n <= 6 else "7_o_mas"


class Acumulador:
    """Señales y tasa base de un intervalo (todo el backtest o un periodo)."""

    def __init__(self):
        self.senales: dict = {d: {} for d in DESGLOSES}
        self.base: dict = {}                    # activo -> horizonte -> [retornos de los cortes con COT]
        self.cortes = 0
        self.fechas_con_senal: set = set()

    def corte(self, activo: str, retornos: dict, con_cot: bool) -> None:
        self.cortes += 1
        if con_cot:                             # la tasa base solo cuenta donde podía haber sesgo
            for h, ret in retornos.items():
                if ret is not None:
                    self.base.setdefault(activo, {}).setdefault(h, []).append(ret)

    def senal(self, fecha: date, activo: str, grupo: str, r: dict, retornos: dict) -> None:
        signo = 1 if r["sesgo"] == "ALCISTA" else -1
        self.fechas_con_senal.add(fecha)
        n_cot = sum(1 for c in r["cot"].get("casos", []) if c["cuenta"])
        d = r["sesgo"]
        claves = {"resultado": (d, "TODOS"), "por_fuerza": (r["fuerza"],), "por_grupo": (grupo,),
                  "por_activo": (activo,), "por_composicion": (composicion(r),),
                  "por_estadisticas_cot": (tramo_estadisticas(n_cot),),
                  # puntuación ACUMULADA: «BAJISTA_3+» = bajistas con 3 puntos o más
                  "por_direccion_y_puntos": tuple(f"{d}_{k}+" for k in range(2, abs(int(r["puntuacion"])) + 1)),
                  "por_direccion_y_grupo": (f"{d}_{grupo}",),
                  "por_direccion_y_composicion": (f"{d}_{composicion(r)}",),
                  "por_direccion_y_activo": (f"{d}_{activo}",),
                  "por_direccion_y_anio": (f"{d}_{fecha.year}",),
                  "por_direccion_y_serie": (f"{d}_{(r.get('datos') or {}).get('calidad_cierres')}",),
                  "por_direccion_y_grupo_cot": (f"{d}_{grupos_cot(r)}",)}
        for h, ret in retornos.items():
            if ret is None:
                continue
            for desglose, nombres in claves.items():
                for nombre in nombres:
                    self.senales[desglose].setdefault(nombre, {}).setdefault(h, []).append((ret * signo, activo, signo))

    def resumir(self) -> dict:
        base = {a: {h: {"cortes": len(v), "sube": float((np.array(v) > 0).mean()),
                        "baja": float((np.array(v) < 0).mean()), "mov_medio": float(np.mean(v))}
                    for h, v in hs.items()} for a, hs in self.base.items()}
        salida = {"cortes_evaluados": self.cortes, "fechas_con_alguna_senal": len(self.fechas_con_senal)}
        for desglose in DESGLOSES:
            salida[desglose] = {}
            for clave, horizontes in self.senales[desglose].items():
                salida[desglose][clave] = {}
                for h, filas in horizontes.items():
                    v = np.array([f[0] for f in filas], dtype=float)
                    esperados = [base[a][h]["sube"] if s > 0 else base[a][h]["baja"]
                                 for _, a, s in filas if h in base.get(a, {})]
                    acierto = float((v > 0).mean())
                    esperado = float(np.mean(esperados)) if esperados else None
                    salida[desglose][clave][h] = {
                        "senales": int(len(v)), "acierto": round(acierto, 4),
                        "acierto_esperado": None if esperado is None else round(esperado, 4),
                        "exceso": None if esperado is None else round(acierto - esperado, 4),
                        "error_tipico": round(float(np.sqrt(acierto * (1 - acierto) / len(v))), 4),
                        "mov_medio": round(float(v.mean()), 5), "mediana": round(float(np.median(v)), 5)}
        salida["tasa_base_por_activo"] = {
            a: {h: {"cortes": d["cortes"], "sube": round(d["sube"], 4), "baja": round(d["baja"], 4),
                    "mov_medio": round(d["mov_medio"], 5)} for h, d in hs.items()} for a, hs in base.items()}
        return salida


def _periodos(reglas_bt: dict, inicio: date, fin: date) -> dict[str, tuple[date, date]]:
    salida = {}
    for nombre, (desde, hasta) in (reglas_bt.get("periodos") or {}).items():
        d = date.fromisoformat(str(desde))
        h = date.fromisoformat(str(hasta)) if hasta else fin
        salida[nombre] = (max(d, inicio), min(h, fin))
    return salida


def probar(activos: list[str] | None = None, desde: str | None = None, hasta: str | None = None,
           paso_dias: int | None = None) -> dict:
    """Recorre las fechas de corte y devuelve el % de acierto del sesgo por horizonte y periodo."""
    cat, reglas = cargar_catalogo(), cargar_reglas()
    rb = reglas["backtest"]
    inicio = date.fromisoformat(desde or rb["desde"])
    fin = date.fromisoformat(hasta) if hasta else datetime.now(NUEVA_YORK).date()
    paso = int(paso_dias or rb["paso_dias"])
    if paso < 1:
        raise ValueError("paso_dias debe ser mayor que 0")
    horizontes = {h: int(d) for h, d in rb["horizontes_evaluacion"].items()}
    espera = int(reglas["casos"]["max_espera_entrada_dias"])
    tolerancia = int(reglas["casos"]["tolerancia_salida_dias"])
    lista = [cat.resolver(n)[0] for n in activos] if activos else list(cat.activos)
    periodos = _periodos(rb, inicio, fin)

    total = Acumulador()
    por_periodo = {nombre: Acumulador() for nombre in periodos}
    sin_datos = []
    for a in lista:
        datos = cargar_datos(a, cat, reglas)
        if datos.cierres is None or datos.cierres.empty or datos.cot is None:
            sin_datos.append(a.id)
            continue
        fechas = np.array(datos.cierres["fecha"].tolist(), dtype="datetime64[D]")
        px = datos.cierres["cierre"].to_numpy(dtype=float)
        corte = inicio
        while corte <= fin:
            r = calcular(datos, corte, reglas)
            retornos = {h: retorno_posterior(fechas, px, corte, dias, espera, tolerancia)
                        for h, dias in horizontes.items()}
            destinos = [total] + [por_periodo[n] for n, (d, h) in periodos.items() if d <= corte <= h]
            for acumulador in destinos:
                acumulador.corte(a.id, retornos, r["cot"]["estado"] != "sin_datos")
                if r["sesgo"] != "NEUTRAL":
                    acumulador.senal(corte, a.id, a.grupo, r, retornos)
            corte += timedelta(days=paso)

    return {
        "desde": str(inicio), "hasta": str(fin), "paso_dias": paso, "activos": len(lista) - len(sin_datos),
        "reglas": referencia_reglas(reglas),
        **total.resumir(),
        "periodos": {nombre: {"desde": str(periodos[nombre][0]), "hasta": str(periodos[nombre][1]),
                              **acumulador.resumir()} for nombre, acumulador in por_periodo.items()},
        "sin_datos": sin_datos,
        "advertencias": [
            "Medición descriptiva del pasado; no es una promesa de rentabilidad.",
            "Lo que aporta el sesgo es `exceso` (acierto menos acierto_esperado sin señal), no `acierto`.",
            "Las decisiones sobre reglas deben tomarse mirando solo el periodo de ajuste; la validación "
            "sirve para comprobar después si se sostienen.",
            f"Las señales NO son independientes: cortes cada {paso} días con horizontes más largos que se solapan, "
            "la misma señal COT repetida en cortes seguidos y activos del mismo grupo que se mueven juntos. "
            "`error_tipico` es optimista; las fechas distintas con alguna señal están en `fechas_con_alguna_senal`.",
            "COT histórico = versión actual de la CFTC (incluye correcciones posteriores).",
            "Futuros = continuo del proveedor retroajustado con una heurística de roll (ajuste parcial).",
        ],
    }
