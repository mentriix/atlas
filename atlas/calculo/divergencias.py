"""Divergencias entre el precio y los fondos (Non-Commercials) en los giros.

  ALCISTA  el precio hace un mínimo MÁS BAJO y los fondos un mínimo MÁS ALTO
  BAJISTA  el precio hace un máximo MÁS ALTO y los fondos un máximo MÁS BAJO

Los giros se buscan en los máximos y mínimos DIARIOS reales (no en cierres semanales):
un mínimo es giro si ninguna de las `radio_sesiones` sesiones anteriores ni posteriores
lo perfora. Por eso un giro solo se conoce `radio_sesiones` sesiones después (sin look-ahead).

Qué dos giros se comparan: el último giro confirmado (giro 2) y el giro anterior más
cercano que esté separado al menos `separacion_min_dias` (giro 1). Si entre los dos hay otro
giro más extremo que el giro 2, NO hay «mínimo más bajo / máximo más alto» y no se compara.

Estados de una divergencia
  vigente    el giro 2 es reciente y el precio no lo ha superado desde entonces
  superada   el precio ya ha ido más allá del giro 2 (deja de ser aviso)
  antigua    el giro 2 tiene más de `vigencia_dias`
  pendiente_de_informe  aún no hay informe COT publicado cerca de alguno de los giros

Alineación en el tiempo: a cada giro se le asigna la posición neta de los fondos del
informe COT cuya fecha (martes) esté más cerca, a no más de `alineacion_max_dias` días,
y que ya esté publicado en la fecha de corte.

Si el proveedor no da el rango diario real (demasiadas barras con máximo = mínimo), las
divergencias no se evalúan: estado general "sin_rango_diario".

Una divergencia es un AVISO: por defecto no suma ni resta en el sesgo.
"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd


def _bajos_altos(ohlc: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    bajos = ohlc["minimo"].where(ohlc["minimo"].notna(), ohlc["cierre"]).to_numpy(dtype=float)
    altos = ohlc["maximo"].where(ohlc["maximo"].notna(), ohlc["cierre"]).to_numpy(dtype=float)
    return bajos, altos


def giros(ohlc: pd.DataFrame, radio: int) -> tuple[list[tuple[date, float]], list[tuple[date, float]]]:
    """(mínimos, máximos) confirmados, cada uno como (fecha, precio)."""
    bajos, altos = _bajos_altos(ohlc)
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


def _par(lista: list[tuple[date, float]], separacion: int, es_minimo: bool):
    """(giro 1, giro 2) comparables, o None.

    giro 2 = último giro; giro 1 = el anterior más cercano con la separación mínima.
    Si algún giro intermedio es más extremo que el giro 2, no hay par.
    """
    if len(lista) < 2:
        return None
    g2 = lista[-1]
    for k in range(len(lista) - 2, -1, -1):
        g1 = lista[k]
        if (g2[0] - g1[0]).days < separacion:
            continue
        intermedios = [p for _, p in lista[k + 1:-1]]
        if any((p <= g2[1]) if es_minimo else (p >= g2[1]) for p in intermedios):
            return None
        return g1, g2
    return None


def analizar(ohlc: pd.DataFrame | None, cot: pd.DataFrame | None, corte: date, reglas_div: dict) -> dict:
    """Divergencias en la fecha de corte.

    ohlc  barras diarias (fecha, maximo, minimo, cierre)
    cot   informes YA PUBLICADOS en la fecha de corte
    """
    salida = {"estado": "sin_datos", "alcista": None, "bajista": None}
    if ohlc is None or cot is None or ohlc.empty or cot.empty:
        return salida
    ohlc = ohlc[(ohlc["fecha"] < corte) & (ohlc["fecha"] >= corte - timedelta(days=int(reglas_div["busqueda_dias"])))]
    ohlc = ohlc.reset_index(drop=True)
    radio = int(reglas_div["radio_sesiones"])
    if len(ohlc) < 2 * radio + 2:
        return salida
    planas = float(((ohlc["maximo"] == ohlc["minimo"]) | ohlc["maximo"].isna() | ohlc["minimo"].isna()).mean())
    if planas > float(reglas_div["max_fraccion_barras_planas"]):
        return {"estado": "sin_rango_diario", "alcista": None, "bajista": None,
                "barras_sin_rango": round(planas, 3)}
    minimos, maximos = giros(ohlc, radio)
    bajos, altos = _bajos_altos(ohlc)
    fechas = np.array(ohlc["fecha"].tolist(), dtype=object)
    salida["estado"] = "ok"
    for tipo, lista in (("alcista", minimos), ("bajista", maximos)):
        es_minimo = tipo == "alcista"
        par = _par(lista, int(reglas_div["separacion_min_dias"]), es_minimo)
        if par is None:
            continue
        (f1, p1), (f2, p2) = par
        if not (p2 < p1 if es_minimo else p2 > p1):
            continue
        c1 = _fondos_en(f1, cot, int(reglas_div["alineacion_max_dias"]))
        c2 = _fondos_en(f2, cot, int(reglas_div["alineacion_max_dias"]))
        giro_1 = {"fecha": str(f1), "precio": p1}
        giro_2 = {"fecha": str(f2), "precio": p2}
        if c1 is None or c2 is None:
            salida[tipo] = {"estado": "pendiente_de_informe", "giro_1": giro_1, "giro_2": giro_2}
            continue
        if not (c2[1] > c1[1] if es_minimo else c2[1] < c1[1]):
            continue
        giro_1.update(fondos_neto=int(c1[1]), informe=str(c1[0]))
        giro_2.update(fondos_neto=int(c2[1]), informe=str(c2[0]))
        despues = fechas > f2
        superada = bool((bajos[despues] < p2).any() if es_minimo else (altos[despues] > p2).any())
        if superada:
            estado = "superada"
        elif (corte - f2).days > int(reglas_div["vigencia_dias"]):
            estado = "antigua"
        else:
            estado = "vigente"
        salida[tipo] = {"estado": estado, "giro_1": giro_1, "giro_2": giro_2}
    return salida
