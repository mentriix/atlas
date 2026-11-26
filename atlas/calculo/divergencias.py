"""Divergencias entre el precio y los fondos (Non-Commercials) en los giros.

  ALCISTA  el precio hace un mínimo MÁS BAJO y los fondos un mínimo MÁS ALTO
  BAJISTA  el precio hace un máximo MÁS ALTO y los fondos un máximo MÁS BAJO

Los giros se buscan en los máximos y mínimos DIARIOS reales (no en cierres semanales):
un mínimo es giro si ninguna de las `radio_sesiones` sesiones anteriores ni posteriores
lo perfora. Por eso un giro solo se conoce `radio_sesiones` sesiones después (sin look-ahead).

Alineación en el tiempo: a cada giro se le asigna la posición neta de los fondos del
informe COT cuya fecha (martes) esté más cerca, a no más de `alineacion_max_dias` días,
y que ya esté publicado en la fecha de corte.

Una divergencia es un AVISO: por defecto no suma ni resta en el sesgo.
"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd


def giros(ohlc: pd.DataFrame, radio: int) -> tuple[list[tuple[date, float]], list[tuple[date, float]]]:
    """(mínimos, máximos) confirmados, cada uno como (fecha, precio)."""
    bajos = ohlc["minimo"].where(ohlc["minimo"].notna(), ohlc["cierre"]).to_numpy(dtype=float)
    altos = ohlc["maximo"].where(ohlc["maximo"].notna(), ohlc["cierre"]).to_numpy(dtype=float)
    fechas = ohlc["fecha"].tolist()
    minimos, maximos = [], []
    for i in range(radio, len(fechas) - radio):
        tramo_b = bajos[i - radio:i + radio + 1]
        if bajos[i] == tramo_b.min() and (tramo_b == bajos[i]).sum() == 1:
            minimos.append((fechas[i], float(bajos[i])))
        tramo_a = altos[i - radio:i + radio + 1]
        if altos[i] == tramo_a.max() and (tramo_a == altos[i]).sum() == 1:
            maximos.append((fechas[i], float(altos[i])))
    return minimos, maximos


def _fondos_en(fecha_giro: date, cot: pd.DataFrame, max_dias: int) -> tuple[date, float] | None:
    """Posición neta de los fondos en el informe más cercano al giro (o None si no hay)."""
    fechas = np.array(cot["fecha_informe"].tolist(), dtype="datetime64[D]")
    if len(fechas) == 0:
        return None
    dist = np.abs((fechas - np.datetime64(fecha_giro, "D")).astype(int))
    i = int(dist.argmin())
    if dist[i] > max_dias:
        return None
    neto = float(cot["nocomm_largo"].iloc[i] - cot["nocomm_corto"].iloc[i])
    if not np.isfinite(neto):
        return None
    return cot["fecha_informe"].iloc[i], neto


def _par(lista: list[tuple[date, float]], separacion: int):
    """Último giro y el anterior que esté separado al menos `separacion` días."""
    if len(lista) < 2:
        return None
    g2 = lista[-1]
    for g1 in reversed(lista[:-1]):
        if (g2[0] - g1[0]).days >= separacion:
            return g1, g2
    return None


def analizar(ohlc: pd.DataFrame | None, cot: pd.DataFrame | None, corte: date, reglas_div: dict) -> dict:
    """Divergencias vigentes en la fecha de corte.

    ohlc  barras diarias (fecha, maximo, minimo, cierre)
    cot   informes YA PUBLICADOS en la fecha de corte
    """
    salida = {"estado": "sin_datos", "alcista": None, "bajista": None}
    if ohlc is None or cot is None or ohlc.empty or cot.empty:
        return salida
    ohlc = ohlc[(ohlc["fecha"] < corte) & (ohlc["fecha"] >= corte - timedelta(days=int(reglas_div["busqueda_dias"])))]
    radio = int(reglas_div["radio_sesiones"])
    if len(ohlc) < 2 * radio + 2:
        return salida
    minimos, maximos = giros(ohlc.reset_index(drop=True), radio)
    salida["estado"] = "ok"
    for tipo, lista in (("alcista", minimos), ("bajista", maximos)):
        par = _par(lista, int(reglas_div["separacion_min_dias"]))
        if par is None:
            continue
        (f1, p1), (f2, p2) = par
        precio_diverge = p2 < p1 if tipo == "alcista" else p2 > p1
        if not precio_diverge:
            continue
        c1 = _fondos_en(f1, cot, int(reglas_div["alineacion_max_dias"]))
        c2 = _fondos_en(f2, cot, int(reglas_div["alineacion_max_dias"]))
        if c1 is None or c2 is None:
            salida[tipo] = {"estado": "pendiente_de_informe", "giro_1": str(f1), "giro_2": str(f2)}
            continue
        fondos_divergen = c2[1] > c1[1] if tipo == "alcista" else c2[1] < c1[1]
        if not fondos_divergen:
            continue
        vigente = (corte - f2).days <= int(reglas_div["vigencia_dias"])
        salida[tipo] = {
            "estado": "vigente" if vigente else "antigua",
            "giro_1": {"fecha": str(f1), "precio": p1, "fondos_neto": int(c1[1]), "informe": str(c1[0])},
            "giro_2": {"fecha": str(f2), "precio": p2, "fondos_neto": int(c2[1]), "informe": str(c2[0])},
        }
    return salida
