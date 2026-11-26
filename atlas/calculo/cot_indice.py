"""Índice COT 0-100 (min-max de la posición neta) por grupo y por ventana.

    índice = (neto_actual - mínimo_ventana) / (máximo_ventana - mínimo_ventana) * 100

La ventana de N semanas contiene los informes de las últimas N semanas: los de fecha en
(fecha_actual - (N*7 - 3) días, fecha_actual]. Los 3 días de margen hacen que un informe
adelantado a lunes por un festivo no meta un informe de más. MAX usa todo el histórico. Cada valor histórico del
índice se calcula solo con informes anteriores o iguales a él (causal): sirve tal cual
para medir casos pasados sin mirar al futuro.

Solo entran datos COT; aquí no hay precios.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

GRUPOS = {
    "commercials": ("comm_largo", "comm_corto"),
    "fondos": ("nocomm_largo", "nocomm_corto"),
    "minoristas": ("norep_largo", "norep_corto"),
}


def netos(df: pd.DataFrame) -> pd.DataFrame:
    """Posición neta (largos - cortos) de cada grupo, una fila por informe."""
    out = pd.DataFrame({"fecha_informe": df["fecha_informe"].to_numpy()})
    for grupo, (largo, corto) in GRUPOS.items():
        out[grupo] = (df[largo] - df[corto]).to_numpy(dtype=float)
    return out


def _minimo_muestra(semanas: int | None, reglas_cot: dict) -> int:
    largas = [v for v in reglas_cot["ventanas"].values() if v]
    base = semanas if semanas else max(largas)
    return math.ceil(reglas_cot["fraccion_minima_muestra"] * base)


def indice_historico(fechas, neto, semanas: int | None, reglas_cot: dict) -> pd.DataFrame:
    """Índice, mínimo, máximo y nº de informes válidos de la ventana, para cada informe."""
    serie = pd.Series(np.asarray(neto, dtype=float), index=pd.DatetimeIndex(pd.to_datetime(list(fechas))))
    minimo_n = _minimo_muestra(semanas, reglas_cot)
    dias = f"{semanas * 7 - 3}D" if semanas else None
    ventana = (serie.expanding(min_periods=minimo_n) if not semanas
               else serie.rolling(dias, min_periods=minimo_n))
    lo, hi = ventana.min(), ventana.max()
    n = (serie.expanding().count() if not semanas else serie.rolling(dias).count())
    indice = (serie - lo) / (hi - lo).where(hi > lo) * 100.0
    return pd.DataFrame({"indice": indice.to_numpy(), "minimo": lo.to_numpy(),
                         "maximo": hi.to_numpy(), "n": n.to_numpy()})


def clasificar(indice: float | None, reglas_cot: dict) -> str | None:
    """'largo' si el índice está en el extremo alto, 'corto' en el bajo, None si no hay extremo."""
    if indice is None or not np.isfinite(indice):
        return None
    if indice >= reglas_cot["extremo_alto"]:
        return "largo"
    if indice <= reglas_cot["extremo_bajo"]:
        return "corto"
    return None


def tabla_indices(df: pd.DataFrame, reglas_cot: dict) -> pd.DataFrame:
    """Histórico completo: una fila por informe y una columna '<grupo>|<ventana>' con el índice."""
    nt = netos(df)
    tabla = pd.DataFrame({
        "fecha_informe": df["fecha_informe"].to_numpy(),
        "fecha_publicacion": df["fecha_publicacion"].to_numpy(),
        "disponible_utc": df["disponible_utc"].to_numpy(),
    })
    for grupo in GRUPOS:
        tabla[f"neto|{grupo}"] = nt[grupo].to_numpy()
        for nombre, semanas in reglas_cot["ventanas"].items():
            tabla[f"{grupo}|{nombre}"] = indice_historico(df["fecha_informe"], nt[grupo], semanas, reglas_cot)["indice"].to_numpy()
    return tabla


def lectura_actual(df: pd.DataFrame, reglas_cot: dict) -> dict:
    """Foto del último informe de `df`: netos, índices por ventana y nº de ventanas en extremo."""
    if df.empty:
        return {"estado": "sin_datos"}
    nt = netos(df)
    ultima = df.iloc[-1]
    salida = {
        "estado": "ok",
        "informe": str(ultima["fecha_informe"]),
        "publicado": str(ultima["fecha_publicacion"]),
        "origen_publicacion": str(ultima["origen_publicacion"]),
        "interes_abierto": _num(ultima["interes_abierto"]),
        "grupos": {},
    }
    for grupo, (largo, corto) in GRUPOS.items():
        serie = nt[grupo]
        ventanas = {}
        for nombre, semanas in reglas_cot["ventanas"].items():
            h = indice_historico(df["fecha_informe"], serie, semanas, reglas_cot).iloc[-1]
            valido = bool(np.isfinite(h["indice"]))
            ventanas[nombre] = {
                "indice": round(float(h["indice"]), 1) if valido else None,
                "extremo": clasificar(h["indice"], reglas_cot) if valido else None,
                "minimo": _num(h["minimo"]), "maximo": _num(h["maximo"]), "n": int(h["n"]),
                "estado": "ok" if valido else "sin_datos",
            }
        cambio = serie.iloc[-1] - serie.iloc[-2] if len(serie) > 1 else np.nan
        salida["grupos"][grupo] = {
            "largos": _num(ultima[largo]), "cortos": _num(ultima[corto]),
            "neto": _num(serie.iloc[-1]), "cambio_neto": _num(cambio),
            "lectura": reglas_cot["lectura"][grupo],
            "ventanas": ventanas,
            "ventanas_en_extremo": {
                "largo": sum(v["extremo"] == "largo" for v in ventanas.values()),
                "corto": sum(v["extremo"] == "corto" for v in ventanas.values()),
                "de": sum(v["estado"] == "ok" for v in ventanas.values()),
            },
        }
    return salida


def direccion_lectura(grupo: str, extremo: str | None, reglas_cot: dict) -> int:
    """+1 alcista, -1 bajista, 0 sin dirección, según cómo se lee el grupo."""
    modo = reglas_cot["lectura"].get(grupo, "ninguna")
    if extremo not in ("largo", "corto") or modo == "ninguna":
        return 0
    signo = 1 if extremo == "largo" else -1
    return signo if modo == "a_favor" else -signo


def _num(x):
    if x is None or (isinstance(x, float) and not np.isfinite(x)) or pd.isna(x):
        return None
    x = float(x)
    return int(x) if x.is_integer() else x
