"""Precios diarios: Yahoo Finance (OHLC) y FRED (cierres oficiales de la Reserva Federal).

Reglas de honestidad de datos:
  * Solo se guardan barras CERRADAS: la barra del día en curso (en la zona horaria
    de la bolsa) se descarta al descargar, porque todavía puede cambiar.
  * Cierres nulos, cero o negativos se descartan (no se puede calcular un % sobre ellos)
    y se cuentan en los metadatos.
  * Las barras excluidas por declaración (catalogo.yaml -> exclusiones) se quitan al leer.
  * Nunca se rellenan huecos.
  * Los futuros de Yahoo son el continuo del proveedor SIN ajuste de roll: en cada
    cambio de contrato puede haber un salto. Se declara en `calidad`.

Con fecha de corte C solo se usan barras con fecha < C.
"""
from __future__ import annotations

import io
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests

from ..config import Catalogo, Serie
from . import almacen

URL_YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{simbolo}"
URL_FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv"
CABECERAS = {"User-Agent": "Mozilla/5.0 (atlas; investigacion)"}
COLUMNAS = ["fecha", "apertura", "maximo", "minimo", "cierre"]


class ErrorPrecios(ValueError):
    pass


def descargar_yahoo(simbolo: str, espera: int = 60) -> tuple[pd.DataFrame, dict]:
    r = requests.get(URL_YAHOO.format(simbolo=simbolo),
                     params={"period1": -2208988800, "period2": int(datetime.now(timezone.utc).timestamp()) + 86400,
                             "interval": "1d"},
                     headers=CABECERAS, timeout=espera)
    r.raise_for_status()
    resultado = (r.json().get("chart") or {}).get("result")
    if not resultado or not resultado[0].get("timestamp"):
        raise ErrorPrecios(f"Yahoo no devuelve datos para {simbolo}")
    res = resultado[0]
    meta = res.get("meta", {})
    zona = ZoneInfo(meta.get("exchangeTimezoneName") or "America/New_York")
    q = res["indicators"]["quote"][0]
    marcas = pd.to_datetime(res["timestamp"], unit="s", utc=True).tz_convert(zona)
    df = pd.DataFrame({
        "fecha": [m.date() for m in marcas],
        "apertura": q.get("open"), "maximo": q.get("high"),
        "minimo": q.get("low"), "cierre": q.get("close"),
    })
    hoy_bolsa = datetime.now(zona).date()
    info = {"zona_horaria": str(zona), "moneda": meta.get("currency"),
            "tipo": meta.get("instrumentType"), "bolsa": meta.get("exchangeName")}
    return _limpiar(df, hoy_bolsa, info)


def descargar_fred(serie: str, espera: int = 60) -> tuple[pd.DataFrame, dict]:
    r = requests.get(URL_FRED, params={"id": serie}, headers=CABECERAS, timeout=espera)
    r.raise_for_status()
    crudo = pd.read_csv(io.StringIO(r.text))
    if crudo.shape[1] != 2 or crudo.empty:
        raise ErrorPrecios(f"FRED no devuelve datos para {serie}")
    crudo.columns = ["fecha", "cierre"]
    df = pd.DataFrame({"fecha": pd.to_datetime(crudo["fecha"]).dt.date,
                       "cierre": pd.to_numeric(crudo["cierre"], errors="coerce")})
    for col in ("apertura", "maximo", "minimo"):
        df[col] = np.nan
    hoy = datetime.now(ZoneInfo("America/New_York")).date()
    return _limpiar(df[COLUMNAS], hoy, {"zona_horaria": "America/New_York", "tipo": "FRED",
                                         "nota": "solo cierre (dato oficial de la Reserva Federal)"})


def _limpiar(df: pd.DataFrame, hoy_bolsa: date, info: dict) -> tuple[pd.DataFrame, dict]:
    df = df[COLUMNAS].copy()
    for col in COLUMNAS[1:]:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("float64")
    total = len(df)
    en_curso = int((df["fecha"] >= hoy_bolsa).sum())
    df = df[df["fecha"] < hoy_bolsa]
    validos = np.isfinite(df["cierre"]) & (df["cierre"] > 0)
    info["descartadas_sin_cierre_valido"] = int((~validos).sum())
    info["descartadas_en_curso"] = en_curso
    df = df[validos].drop_duplicates("fecha", keep="last").sort_values("fecha").reset_index(drop=True)
    if df.empty:
        raise ErrorPrecios("Serie sin ninguna barra cerrada válida")
    info.update(filas_recibidas=total, desde=str(df["fecha"].iloc[0]), hasta=str(df["fecha"].iloc[-1]))
    return df, info


DESCARGAS = {"yahoo": descargar_yahoo, "fred": descargar_fred}


def actualizar(serie: Serie) -> dict:
    """Descarga la serie completa y sustituye la caché (si falla, se conserva la anterior)."""
    nombre = f"{serie.proveedor}_{serie.simbolo}"
    try:
        df, info = DESCARGAS[serie.proveedor](serie.simbolo)
    except Exception as exc:
        previo = almacen.metadatos("precios", nombre)
        return {"estado": "error_se_conserva_cache" if previo else "error",
                "detalle": str(exc)[:200], "hasta": previo.get("hasta")}
    calidad = ("contado" if serie.proveedor == "fred" or info.get("tipo") in ("INDEX", "CRYPTOCURRENCY", "CURRENCY")
               else "futuro_continuo_sin_ajuste_de_roll")
    almacen.guardar("precios", nombre, df.assign(fecha=df["fecha"].astype(str)),
                    fuente=f"{serie.proveedor}:{serie.simbolo}", calidad=calidad, **info)
    return {"estado": "ok", "barras": int(len(df)), "desde": info["desde"], "hasta": info["hasta"]}


def cargar(serie: Serie, catalogo: Catalogo | None = None, corte: date | None = None) -> pd.DataFrame | None:
    """Serie desde la caché: columnas fecha, apertura, maximo, minimo, cierre.

    - quita las barras excluidas por declaración,
    - invierte (1/x) si la serie lo pide,
    - con `corte`, deja solo las barras con fecha < corte.
    """
    df = almacen.cargar("precios", f"{serie.proveedor}_{serie.simbolo}")
    if df is None:
        return None
    df["fecha"] = pd.to_datetime(df["fecha"]).dt.date
    if catalogo is not None:
        fuera = {date.fromisoformat(e["fecha"]) for e in catalogo.exclusiones
                 if e["proveedor"] == serie.proveedor and e["simbolo"] == serie.simbolo}
        if fuera:
            df = df[~df["fecha"].isin(fuera)]
    if serie.invertir:
        df = df.assign(apertura=1.0 / df["apertura"], cierre=1.0 / df["cierre"],
                       maximo=1.0 / df["minimo"], minimo=1.0 / df["maximo"])
    if corte is not None:
        df = df[df["fecha"] < corte]
    return df.sort_values("fecha").reset_index(drop=True)


def calidad(serie: Serie) -> dict:
    meta = almacen.metadatos("precios", f"{serie.proveedor}_{serie.simbolo}")
    return {"fuente": serie.clave, "calidad": meta.get("calidad"), "hasta": meta.get("hasta")}
