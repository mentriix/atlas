"""Precios diarios: Yahoo Finance (OHLC) y FRED (cierres oficiales de la Reserva Federal).

Reglas de honestidad de datos:
  * Solo se guardan barras CERRADAS: la barra del día en curso (en la zona horaria
    de la bolsa) se descarta al descargar, porque todavía puede cambiar.
  * Cierres nulos, cero o negativos se descartan (no se puede calcular un % sobre ellos)
    y se cuentan en los metadatos.
  * Las barras excluidas por declaración (catalogo.yaml -> exclusiones) se quitan al leer.
  * Nunca se rellenan huecos.
  * Rango diario: en futuros es normal que el cierre (liquidación) quede fuera del rango de
    cruces del día; en ese caso el rango se AMPLÍA para incluirlo. Solo se anula (NaN) un
    rango imposible: valores <= 0, mínimo > máximo, o una barra plana (máximo = mínimo) cuyo
    cierre es otro precio. El cierre siempre se conserva; todo se cuenta en los metadatos.
  * Una descarga más corta que la caché (menos historia o muchas menos barras) se rechaza
    y se conserva la caché.
  * Los futuros de Yahoo son el continuo del proveedor sin ajustar. Al LEER se retroajustan
    por ratio los saltos de roll detectados (ver rolls.py); la caché guarda el dato crudo.
    El tipo de serie se declara en `calidad`.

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
from . import almacen, rolls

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
    con_rango = df["maximo"].notna() | df["minimo"].notna() | df["apertura"].notna()
    plana_incoherente = (df["maximo"] == df["minimo"]) & (df["cierre"] != df["maximo"])
    imposible = con_rango & ~((df["minimo"] > 0) & (df["apertura"] > 0) & (df["minimo"] <= df["maximo"])
                             & (df["minimo"] <= df["apertura"]) & (df["apertura"] <= df["maximo"])
                             & ~plana_incoherente)
    df.loc[imposible, ["apertura", "maximo", "minimo"]] = np.nan
    info["barras_con_rango_anulado"] = int(imposible.sum())
    # cierre (liquidación) fuera del rango de cruces: se amplía el rango para incluirlo
    fuera = df["maximo"].notna() & ((df["cierre"] > df["maximo"]) | (df["cierre"] < df["minimo"]))
    df.loc[fuera, "maximo"] = df.loc[fuera, ["maximo", "cierre"]].max(axis=1)
    df.loc[fuera, "minimo"] = df.loc[fuera, ["minimo", "cierre"]].min(axis=1)
    info["barras_con_rango_ampliado"] = int(fuera.sum())
    info["barras_planas"] = int((df["maximo"] == df["minimo"]).sum())
    if df.empty:
        raise ErrorPrecios("Serie sin ninguna barra cerrada válida")
    info.update(filas_recibidas=total, desde=str(df["fecha"].iloc[0]), hasta=str(df["fecha"].iloc[-1]))
    return df, info


DESCARGAS = {"yahoo": descargar_yahoo, "fred": descargar_fred}
MIN_FRACCION_HISTORIA = 0.9      # una descarga con menos del 90 % de las barras de la caché se rechaza


def actualizar(serie: Serie) -> dict:
    """Descarga la serie completa y sustituye la caché (si falla, se conserva la anterior)."""
    nombre = f"{serie.proveedor}_{serie.simbolo}"
    previo = almacen.metadatos("precios", nombre)
    try:
        df, info = DESCARGAS[serie.proveedor](serie.simbolo)
        if previo.get("desde") and previo.get("filas"):
            if info["desde"] > previo["desde"] or len(df) < MIN_FRACCION_HISTORIA * previo["filas"]:
                raise ErrorPrecios(f"descarga incompleta ({len(df)} barras desde {info['desde']}; "
                                   f"la caché tiene {previo['filas']} desde {previo['desde']})")
        tipo = ("contado" if serie.proveedor == "fred" or info.get("tipo") in ("INDEX", "CRYPTOCURRENCY", "CURRENCY")
                else "futuro")
        almacen.guardar("precios", nombre, df.assign(fecha=df["fecha"].astype(str)),
                        fuente=f"{serie.proveedor}:{serie.simbolo}", tipo_serie=tipo, **info)
    except Exception as exc:
        return {"estado": "error_se_conserva_cache" if previo else "error",
                "detalle": f"{type(exc).__name__}: {exc}"[:200], "hasta": previo.get("hasta")}
    return {"estado": "ok", "barras": int(len(df)), "desde": info["desde"], "hasta": info["hasta"]}


def cargar(serie: Serie, catalogo: Catalogo | None = None, corte: date | None = None,
           ajustar_roll: bool = True) -> pd.DataFrame | None:
    """Serie desde la caché: columnas fecha, apertura, maximo, minimo, cierre.

    - quita las barras excluidas por declaración,
    - retroajusta por ratio los saltos de roll de los futuros continuos (rolls.py),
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
    df = df.sort_values("fecha").reset_index(drop=True)
    if ajustar_roll and serie.proveedor == "yahoo" and rolls.regla_de(serie.simbolo) is not None:
        df, _ = rolls.ajustar(df, serie.simbolo)
    if serie.invertir:
        def inv(col):
            return 1.0 / col.where(col > 0)
        df = df.assign(apertura=inv(df["apertura"]), cierre=inv(df["cierre"]),
                       maximo=inv(df["minimo"]), minimo=inv(df["maximo"]))
    if corte is not None:
        df = df[df["fecha"] < corte]
    return df.reset_index(drop=True)


def calidad(serie: Serie) -> dict:
    """Tipo de serie, para declararlo en el resultado."""
    meta = almacen.metadatos("precios", f"{serie.proveedor}_{serie.simbolo}")
    tipo = meta.get("tipo_serie")
    if tipo == "futuro" or (tipo is None and serie.simbolo.upper().endswith("=F")):
        regla = rolls.regla_de(serie.simbolo) if serie.proveedor == "yahoo" else None
        if regla is None:
            tipo = "futuro_continuo_sin_ajuste_de_roll"
        elif regla.perfil == "curva_plana":
            tipo = "futuro_continuo_curva_plana_casi_sin_ajuste_de_roll"
        else:
            tipo = "futuro_continuo_ajuste_parcial_de_roll"
    return {"fuente": serie.clave, "calidad": tipo, "hasta": meta.get("hasta")}
