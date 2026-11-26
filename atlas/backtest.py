"""Backtest del propio sesgo (`atlas probar`).

Para cada fecha de corte (una cada `paso_dias`) se calcula el sesgo EXACTAMENTE igual que
con `atlas sesgo --fecha`, es decir, solo con lo que se conocía ese día, y se mide lo que
hizo el precio después a 4 semanas, 8 semanas y 3 meses:

    entrada = primer cierre con fecha >= fecha de corte
    salida  = último cierre con fecha <= entrada + horizonte
    acierto = el precio fue en la dirección del sesgo

Cómo leer el resultado
  acierto            fracción de señales en las que el precio fue a favor
  acierto_esperado   lo que habría acertado esa misma dirección SIN ninguna señal: la tasa
                     base del mismo activo (cuánto sube o baja de por sí), medida solo en los
                     cortes en los que el activo tenía COT, y ponderada por las señales
  exceso             acierto - acierto_esperado: lo único que aporta el sesgo
  error_tipico       error típico ingenuo de `acierto` (raíz de p(1-p)/n). Es OPTIMISTA: las
                     señales no son independientes (ver advertencias).

Advertencias que el resultado repite:
  * Las señales no son independientes: los horizontes más largos que el paso se solapan, la
    misma señal COT se cuenta en varios cortes seguidos y los activos de un mismo grupo se
    mueven juntos (ES, NQ, YM, RTY). El número real de observaciones es mucho menor.
  * El COT histórico es la versión actual de la CFTC (con sus correcciones), no la que se
    publicó en su día.
  * Los futuros son el continuo del proveedor retroajustado con una heurística de roll.
  * Es una medición descriptiva, no una promesa de rentabilidad.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

import numpy as np

from .config import cargar_catalogo, cargar_reglas
from .sesgo import NUEVA_YORK, calcular, cargar_datos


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


class _Bolsa:
    """Acumula, por clave y horizonte, los retornos con signo y el acierto esperado sin señal."""

    def __init__(self):
        self.datos: dict = {}

    def anotar(self, clave: str, horizonte: str, firmado: float, activo: str, signo: int) -> None:
        self.datos.setdefault(clave, {}).setdefault(horizonte, []).append((firmado, activo, signo))

    def resumir(self, base: dict) -> dict:
        salida = {}
        for clave, horizontes in self.datos.items():
            salida[clave] = {}
            for h, filas in horizontes.items():
                v = np.array([f[0] for f in filas], dtype=float)
                # acierto esperado sin señal: tasa base del mismo activo en la misma dirección
                esperados = [base[a][h]["sube"] if s > 0 else base[a][h]["baja"]
                             for _, a, s in filas if h in base.get(a, {})]
                acierto = float((v > 0).mean())
                esperado = float(np.mean(esperados)) if esperados else None
                salida[clave][h] = {
                    "senales": int(len(v)), "acierto": round(acierto, 4),
                    "acierto_esperado": None if esperado is None else round(esperado, 4),
                    "exceso": None if esperado is None else round(acierto - esperado, 4),
                    "error_tipico": round(float(np.sqrt(acierto * (1 - acierto) / len(v))), 4),
                    "mov_medio": round(float(v.mean()), 5), "mediana": round(float(np.median(v)), 5)}
        return salida


def probar(activos: list[str] | None = None, desde: str | None = None, hasta: str | None = None,
           paso_dias: int | None = None) -> dict:
    """Recorre las fechas de corte y devuelve el % de acierto del sesgo por horizonte."""
    cat, reglas = cargar_catalogo(), cargar_reglas()
    rb = reglas["backtest"]
    inicio = date.fromisoformat(desde or rb["desde"])
    fin = date.fromisoformat(hasta) if hasta else datetime.now(NUEVA_YORK).date()
    paso = int(paso_dias or rb["paso_dias"])
    if paso < 1:
        raise ValueError("paso_dias debe ser mayor que 0")
    horizontes = {h: int(d) for h, d in reglas["casos"]["horizontes"].items()}
    espera = int(reglas["casos"]["max_espera_entrada_dias"])
    tolerancia = int(reglas["casos"]["tolerancia_salida_dias"])
    lista = [cat.resolver(n)[0] for n in activos] if activos else list(cat.activos)

    total, por_fuerza, por_grupo, por_activo = _Bolsa(), _Bolsa(), _Bolsa(), _Bolsa()
    base_cruda: dict = {}                       # activo -> horizonte -> [retornos de todos los cortes con COT]
    senales_por_corte: dict[date, int] = {}
    cortes_n, sin_datos = 0, []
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
            cortes_n += 1
            retornos = {h: retorno_posterior(fechas, px, corte, dias, espera, tolerancia)
                        for h, dias in horizontes.items()}
            if r["cot"]["estado"] != "sin_datos":      # la tasa base solo cuenta donde podía haber sesgo
                for h, ret in retornos.items():
                    if ret is not None:
                        base_cruda.setdefault(a.id, {}).setdefault(h, []).append(ret)
            if r["sesgo"] != "NEUTRAL":
                signo = 1 if r["sesgo"] == "ALCISTA" else -1
                senales_por_corte[corte] = senales_por_corte.get(corte, 0) + 1
                for h, ret in retornos.items():
                    if ret is None:
                        continue
                    for bolsa, clave in ((total, r["sesgo"]), (total, "TODOS"), (por_fuerza, r["fuerza"]),
                                         (por_grupo, a.grupo), (por_activo, a.id)):
                        bolsa.anotar(clave, h, ret * signo, a.id, signo)
            corte += timedelta(days=paso)

    base = {a: {h: {"cortes": len(v), "sube": float((np.array(v) > 0).mean()),
                    "baja": float((np.array(v) < 0).mean()), "mov_medio": float(np.mean(v))}
                for h, v in hs.items()} for a, hs in base_cruda.items()}
    base_res = {a: {h: {"cortes": d["cortes"], "sube": round(d["sube"], 4), "baja": round(d["baja"], 4),
                        "mov_medio": round(d["mov_medio"], 5)} for h, d in hs.items()} for a, hs in base.items()}
    return {
        "desde": str(inicio), "hasta": str(fin), "paso_dias": paso, "activos": len(lista) - len(sin_datos),
        "cortes_evaluados": cortes_n, "fechas_con_alguna_senal": len(senales_por_corte),
        "reglas": reglas.get("version"),
        "resultado": total.resumir(base),
        "por_fuerza": por_fuerza.resumir(base),
        "por_grupo": por_grupo.resumir(base),
        "por_activo": por_activo.resumir(base),
        "tasa_base_por_activo": base_res,
        "sin_datos": sin_datos,
        "advertencias": [
            "Medición descriptiva del pasado; no es una promesa de rentabilidad.",
            "Lo que aporta el sesgo es `exceso` (acierto menos acierto_esperado sin señal), no `acierto`.",
            f"Las señales NO son independientes: cortes cada {paso} días con horizontes más largos que se solapan, "
            "la misma señal COT repetida en cortes seguidos y activos del mismo grupo que se mueven juntos. "
            "`error_tipico` es optimista; las fechas distintas con alguna señal están en `fechas_con_alguna_senal`.",
            "COT histórico = versión actual de la CFTC (incluye correcciones posteriores).",
            "Futuros = continuo del proveedor retroajustado con una heurística de roll.",
        ],
    }
