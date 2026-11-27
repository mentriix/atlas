"""Ajuste de roll de los futuros continuos del proveedor.

Las series `=F` de Yahoo son el contrato más cercano, cambiado al vencimiento y SIN ajustar:
el día que cambia el contrato la serie salta por la diferencia de precio entre los dos
contratos. Nadie que tuviera el futuro ganó ni perdió ese salto. Si se deja en la serie,
aparece como rentabilidad: una «estacionalidad» que se repite cada año en la fecha del roll
y casos COT con ganancias o pérdidas que no existieron.

Corrección (la habitual de un continuo retroajustado por ratio): en el día de roll, todas
las barras ANTERIORES se multiplican por apertura(día de roll) / cierre(día anterior). El
contrato actual conserva sus precios y la historia queda expresada en sus términos. Los
rendimientos en % no cambian salvo el del salto, que desaparece (el movimiento real de esa
noche se pierde con él: no hay forma pública de separarlo).

Detección (heredada de la app auditada, terminal/data/rolls.py, con un cambio):
  * solo se busca dentro de la ventana de calendario en la que el proveedor cambia de
    contrato (por símbolo, según los meses de contrato y el día de vencimiento);
  * solo cuenta un hueco apertura/cierre que supere el umbral del perfil: 1 x ATR en
    mercados con curva marcada (carnes, energía, granos, softs) y 3 x ATR en curvas planas
    (metales, divisas, bonos), donde el salto queda dentro del ruido diario y ajustar
    añadiría error;
  * una barra con un rango de varios ATR es un suceso real y no se toca;
  * CAMBIO: dentro de cada ventana se toma el PRIMER hueco que cumple (no el mayor), para
    que la decisión sobre un día no dependa de lo que ocurra después (sin look-ahead).

  * la barra anterior debe ser la sesión anterior (como mucho `MAX_DIAS_ENTRE_BARRAS` días
    naturales): un hueco de datos o una barra excluida no es un cambio de contrato.

LIMITACIONES DECLARADAS (el ajuste es PARCIAL)
  * Es una heurística: un movimiento real dentro de una ventana de roll y por encima del
    umbral también se elimina (p. ej. un hueco por una noticia), y un roll por debajo del
    umbral se queda. En petróleo (CL, HO) y granos (ZW, ZC) queda un residuo sistemático
    medido de +0,5 a +0,9 % por roll; en NG, HE, LE, SB y RB el ajuste es bueno.
  * En curvas planas (oro, divisas, bonos) casi nunca se ajusta: el pequeño salto de cada
    roll permanece en la serie.
  * Un símbolo sin regla queda sin ajustar y así se declara.
  * Sin precios por contrato (no hay fuente gratuita) no se puede hacer mejor: para una
    estadística de futuros fiable al 100 % haría falta una serie retroajustada de pago.
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

VERSION = 1
ATR_SESIONES = 14
MIN_HUECO_ATR = {"curva_marcada": 1.0, "curva_plana": 3.0}
MIN_HUECO_PCT = 0.002
MAX_RANGO_ATR = 2.5       # una barra con más rango que esto es un suceso, no un cambio de contrato
MAX_DIAS_ENTRE_BARRAS = 4  # la barra previa debe ser la sesión anterior (fin de semana largo incluido)
ATR_MIN_SESIONES = 10     # sesiones con rango válido que bastan para calcular el ATR de 14


@dataclass(frozen=True)
class ReglaRoll:
    meses: tuple[int, ...]          # meses de contrato (1-12)
    inicio: tuple[int, int]         # (desfase de mes respecto al mes de contrato, día)
    fin: tuple[int, int]            # inclusive
    perfil: str                     # curva_marcada | curva_plana


_MENSUAL = tuple(range(1, 13))
_GRANOS = (3, 5, 7, 9, 12)
_SOJA = (1, 3, 5, 7, 8, 9, 11)
_DERIVADOS_SOJA = (1, 3, 5, 7, 8, 9, 10, 12)
_TRIMESTRAL = (3, 6, 9, 12)


def _divisa() -> ReglaRoll:
    return ReglaRoll(_TRIMESTRAL, (0, 12), (0, 20), "curva_plana")


def _metal(meses) -> ReglaRoll:
    return ReglaRoll(meses, (-1, 22), (0, 4), "curva_plana")


def _grano(meses) -> ReglaRoll:
    return ReglaRoll(meses, (0, 13), (0, 18), "curva_marcada")


_BONO = ReglaRoll(_TRIMESTRAL, (0, 15), (0, 25), "curva_plana")

# Dónde cambia de contrato el proveedor, por símbolo (especificaciones de cada bolsa,
# contrastadas en la app auditada con los saltos medidos el 2026-09-08).
REGLAS: dict[str, ReglaRoll] = {
    "HE=F": ReglaRoll((2, 4, 5, 6, 7, 8, 10, 12), (0, 12), (0, 20), "curva_marcada"),
    "LE=F": ReglaRoll((2, 4, 6, 8, 10, 12), (1, 1), (1, 5), "curva_marcada"),
    "NG=F": ReglaRoll(_MENSUAL, (-1, 24), (0, 2), "curva_marcada"),
    "CL=F": ReglaRoll(_MENSUAL, (-1, 17), (-1, 24), "curva_marcada"),
    "RB=F": ReglaRoll(_MENSUAL, (-1, 28), (0, 4), "curva_marcada"),
    "HO=F": ReglaRoll(_MENSUAL, (-1, 28), (0, 4), "curva_marcada"),
    "BZ=F": ReglaRoll(_MENSUAL, (-2, 28), (-1, 4), "curva_marcada"),
    "ZC=F": _grano(_GRANOS), "ZW=F": _grano(_GRANOS), "ZS=F": _grano(_SOJA),
    "ZM=F": _grano(_DERIVADOS_SOJA), "ZL=F": _grano(_DERIVADOS_SOJA),
    "KC=F": ReglaRoll(_GRANOS, (0, 12), (0, 22), "curva_marcada"),
    "CC=F": ReglaRoll(_GRANOS, (0, 9), (0, 19), "curva_marcada"),
    "SB=F": ReglaRoll((3, 5, 7, 10), (-1, 28), (0, 4), "curva_marcada"),
    "CT=F": ReglaRoll((3, 5, 7, 10, 12), (0, 1), (0, 12), "curva_marcada"),
    "GC=F": _metal((2, 4, 6, 8, 10, 12)), "SI=F": _metal(_GRANOS),
    "HG=F": _metal(_GRANOS), "PL=F": _metal((1, 4, 7, 10)), "PA=F": _metal(_TRIMESTRAL),
    "ZB=F": _BONO, "ZN=F": _BONO, "ZF=F": _BONO,
    "6E=F": _divisa(), "6B=F": _divisa(), "6J=F": _divisa(), "6S=F": _divisa(),
    "6C=F": _divisa(), "6A=F": _divisa(), "6N=F": _divisa(), "6M=F": _divisa(),
    "ES=F": _divisa(), "NQ=F": _divisa(), "YM=F": _divisa(), "RTY=F": _divisa(), "NIY=F": _divisa(),
    # Añadidas en ATLAS y medidas sobre los datos el 2026-11-27 (no vienen de la app auditada):
    #   OJ: los 40 mayores huecos caen del día 6 al 12 de enero, marzo, mayo, julio, septiembre y
    #       noviembre (meses de contrato); hueco medio 1,21 % dentro de la ventana y 0,52 % fuera.
    #   GF: caen del día 24 al 3 del mes siguiente en los meses de contrato (vence el último jueves);
    #       hueco medio 0,46 % dentro y 0,31 % fuera.
    "OJ=F": ReglaRoll((1, 3, 5, 7, 9, 11), (0, 5), (0, 16), "curva_marcada"),
    "GF=F": ReglaRoll((1, 3, 4, 5, 8, 9, 10, 11), (0, 22), (1, 3), "curva_marcada"),
}


def regla_de(simbolo: str) -> ReglaRoll | None:
    return REGLAS.get(str(simbolo).upper())


def _mover_mes(anio: int, mes: int, desfase: int) -> tuple[int, int]:
    m = mes + desfase
    while m < 1:
        m += 12
        anio -= 1
    while m > 12:
        m -= 12
        anio += 1
    return anio, m


def _dia(anio: int, mes: int, dia: int) -> date:
    return date(anio, mes, min(dia, calendar.monthrange(anio, mes)[1]))


def ventanas_de_roll(regla: ReglaRoll, primera: date, ultima: date) -> list[tuple[date, date]]:
    """Todas las ventanas (inicio, fin) entre dos fechas: una por mes de contrato."""
    salida = []
    for anio in range(primera.year - 1, ultima.year + 2):
        for mc in regla.meses:
            a0, m0 = _mover_mes(anio, mc, regla.inicio[0])
            a1, m1 = _mover_mes(anio, mc, regla.fin[0])
            ini, fin = _dia(a0, m0, regla.inicio[1]), _dia(a1, m1, regla.fin[1])
            if fin < primera or ini > ultima:
                continue
            salida.append((ini, fin))
    salida.sort()
    return salida


def detectar(df: pd.DataFrame, regla: ReglaRoll) -> list[dict]:
    """Días de roll de una serie continua sin ajustar (columnas fecha, apertura, maximo, minimo, cierre)."""
    if len(df) < ATR_SESIONES + 2:
        return []
    fechas = np.array(df["fecha"].tolist(), dtype=object)
    o = df["apertura"].to_numpy(dtype=float)
    h = df["maximo"].to_numpy(dtype=float)
    lo = df["minimo"].to_numpy(dtype=float)
    c = df["cierre"].to_numpy(dtype=float)
    c_prev = np.roll(c, 1)
    c_prev[0] = np.nan
    with np.errstate(invalid="ignore", divide="ignore"):
        # rango verdadero; si faltan máximo o mínimo, al menos el movimiento de cierre a cierre
        rango = np.fmax.reduce([h - lo, np.abs(h - c_prev), np.abs(lo - c_prev), np.abs(c - c_prev)])
        atr = pd.Series(rango).rolling(ATR_SESIONES, min_periods=ATR_MIN_SESIONES).mean().shift(1).to_numpy()
        hueco = o / c_prev - 1.0
        hueco = np.where(np.isfinite(hueco), hueco, np.nan)
    multiplo = MIN_HUECO_ATR[regla.perfil]
    rolls, vistos = [], set()
    for ini, fin in ventanas_de_roll(regla, fechas[0], fechas[-1]):
        idx = np.where((fechas >= ini) & (fechas <= fin))[0]
        idx = idx[idx >= 1]
        for i in idx:                                   # en orden cronológico: el primero que cumple
            if not np.isfinite(hueco[i]) or not c_prev[i] > 0 or not o[i] > 0:
                continue
            if (fechas[i] - fechas[i - 1]).days > MAX_DIAS_ENTRE_BARRAS:
                continue                                 # hueco de datos: no es un cambio de contrato
            a = atr[i]
            if not (a == a and a > 0):
                continue
            atr_pct = a / c_prev[i]
            if abs(hueco[i]) < max(multiplo * atr_pct, MIN_HUECO_PCT):
                continue
            if np.isfinite(h[i] - lo[i]) and (h[i] - lo[i]) > MAX_RANGO_ATR * a:
                continue                                 # suceso real, no cambio de contrato
            if fechas[i] not in vistos:
                vistos.add(fechas[i])
                rolls.append({"fecha": fechas[i], "hueco_pct": round(float(hueco[i]) * 100, 3),
                              "ratio": float(o[i] / c_prev[i])})
            break
    return rolls


def ajustar(df: pd.DataFrame, simbolo: str) -> tuple[pd.DataFrame, list[dict]]:
    """Retroajusta por ratio. Devuelve (serie ajustada, lista de rolls aplicados)."""
    regla = regla_de(simbolo)
    if regla is None or df.empty:
        return df, []
    rolls = detectar(df, regla)
    if not rolls:
        return df, []
    fechas = np.array(df["fecha"].tolist(), dtype=object)
    factor = np.ones(len(df))
    for r in rolls:
        factor[fechas < r["fecha"]] *= r["ratio"]
    salida = df.copy()
    for col in ("apertura", "maximo", "minimo", "cierre"):
        salida[col] = salida[col].to_numpy(dtype=float) * factor
    return salida, rolls
