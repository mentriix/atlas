"""Backtest del propio sesgo (`atlas probar`).

Para cada fecha de corte (una cada `paso_dias`) se calcula el sesgo EXACTAMENTE igual que
con `atlas sesgo --fecha`, es decir, solo con lo que se conocía ese día, y se mide lo que
hizo el precio después a 4 semanas, 8 semanas y 3 meses:

    entrada = primer cierre con fecha >= fecha de corte
    salida  = último cierre con fecha <= entrada + horizonte
    acierto = el precio fue en la dirección del sesgo

Advertencias que el resultado repite:
  * Con paso de 28 días, las mediciones a 8 semanas y 3 meses se solapan entre cortes
    consecutivos: no son observaciones independientes.
  * El COT histórico es la versión actual de la CFTC (con sus correcciones), no la que se
    publicó en su día.
  * Los futuros son el continuo del proveedor sin ajuste de roll.
  * Es una medición descriptiva, no una promesa de rentabilidad.
"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np

from .config import cargar_catalogo, cargar_reglas
from .sesgo import calcular, cargar_datos


def _retorno(fechas: np.ndarray, px: np.ndarray, corte: date, dias: int) -> float | None:
    e = int(np.searchsorted(fechas, np.datetime64(corte, "D"), side="left"))
    if e >= len(px) or (fechas[e] - np.datetime64(corte, "D")).astype(int) > 10:
        return None
    objetivo = fechas[e] + np.timedelta64(dias, "D")
    if fechas[-1] < objetivo:
        return None
    s = int(np.searchsorted(fechas, objetivo, side="right")) - 1
    if s <= e:
        return None
    return float(px[s] / px[e] - 1.0)


def _acumular(bolsa: dict, clave: str, horizonte: str, retorno_firmado: float) -> None:
    celda = bolsa.setdefault(clave, {}).setdefault(horizonte, [])
    celda.append(retorno_firmado)


def _resumir(bolsa: dict) -> dict:
    salida = {}
    for clave, horizontes in bolsa.items():
        salida[clave] = {}
        for h, valores in horizontes.items():
            v = np.array(valores, dtype=float)
            salida[clave][h] = {"senales": int(len(v)), "acierto": round(float((v > 0).mean()), 4),
                                "mov_medio": round(float(v.mean()), 5), "mediana": round(float(np.median(v)), 5)}
    return salida


def probar(activos: list[str] | None = None, desde: str | None = None, hasta: str | None = None,
           paso_dias: int | None = None) -> dict:
    """Recorre las fechas de corte y devuelve el % de acierto del sesgo por horizonte."""
    cat, reglas = cargar_catalogo(), cargar_reglas()
    rb = reglas["backtest"]
    inicio = date.fromisoformat(desde or rb["desde"])
    fin = date.fromisoformat(hasta) if hasta else date.today()
    paso = int(paso_dias or rb["paso_dias"])
    horizontes = {h: int(d) for h, d in reglas["casos"]["horizontes"].items()}
    lista = [cat.resolver(n)[0] for n in activos] if activos else list(cat.activos)

    total, por_fuerza, por_grupo, por_activo, base = {}, {}, {}, {}, {}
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
            # tasa base: lo que hizo el activo en todos los cortes, con o sin sesgo
            for h, dias in horizontes.items():
                ret = _retorno(fechas, px, corte, dias)
                if ret is not None:
                    _acumular(base, a.grupo, h, ret)
            if r["sesgo"] != "NEUTRAL":
                signo = 1 if r["sesgo"] == "ALCISTA" else -1
                for h, dias in horizontes.items():
                    ret = _retorno(fechas, px, corte, dias)
                    if ret is None:
                        continue
                    firmado = ret * signo
                    _acumular(total, r["sesgo"], h, firmado)
                    _acumular(total, "TODOS", h, firmado)
                    _acumular(por_fuerza, r["fuerza"], h, firmado)
                    _acumular(por_grupo, a.grupo, h, firmado)
                    _acumular(por_activo, a.id, h, firmado)
            corte += timedelta(days=paso)

    base_res = {}
    for grupo, hs in base.items():
        base_res[grupo] = {h: {"cortes": len(v), "sube": round(float((np.array(v) > 0).mean()), 4),
                               "mov_medio": round(float(np.mean(v)), 5)} for h, v in hs.items()}
    return {
        "desde": str(inicio), "hasta": str(fin), "paso_dias": paso, "activos": len(lista) - len(sin_datos),
        "cortes_evaluados": cortes_n, "reglas": reglas.get("version"),
        "resultado": _resumir(total),
        "por_fuerza": _resumir(por_fuerza),
        "por_grupo": _resumir(por_grupo),
        "por_activo": _resumir(por_activo),
        "tasa_base_por_grupo": base_res,
        "sin_datos": sin_datos,
        "advertencias": [
            "Medición descriptiva del pasado; no es una promesa de rentabilidad.",
            f"Cortes cada {paso} días: los horizontes más largos que el paso se solapan (no son independientes).",
            "COT histórico = versión actual de la CFTC (incluye correcciones posteriores).",
            "Futuros = continuo del proveedor sin ajuste de roll.",
            "Comparar el acierto con `tasa_base_por_grupo` (lo que sube el activo sin ninguna señal).",
        ],
    }
