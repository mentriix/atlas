"""Barras intradía reales (Yahoo). Caché aparte: no toca el pipeline diario de Paso 1.

Yahoo limita la historia: ~730 días en 60m, ~60 días en 30m y 5m. Si la descarga
falla o el símbolo no tiene intradía, se declara y no se inventan barras.
"""
from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests

from ..config import Serie, dir_datos
from . import almacen
from .precios import CABECERAS, URL_YAHOO, ErrorPrecios

# intervalo Yahoo y rango máximo honesto
FUENTES = {
    "1H": {"intervalo": "60m", "rango": "730d"},
    "30m": {"intervalo": "30m", "rango": "60d"},
    "5m": {"intervalo": "5m", "rango": "60d"},
}

COLUMNAS = ["tiempo", "apertura", "maximo", "minimo", "cierre"]


def _nombre(serie: Serie, fuente: str) -> str:
    return f"{serie.proveedor}_{serie.simbolo}_{fuente}"


def descargar_yahoo_intradia(simbolo: str, fuente: str, espera: int = 60) -> tuple[pd.DataFrame, dict]:
    if fuente not in FUENTES:
        raise ErrorPrecios(f"fuente intradía desconocida: {fuente}")
    spec = FUENTES[fuente]
    r = requests.get(
        URL_YAHOO.format(simbolo=simbolo),
        params={"interval": spec["intervalo"], "range": spec["rango"]},
        headers=CABECERAS, timeout=espera,
    )
    r.raise_for_status()
    resultado = (r.json().get("chart") or {}).get("result")
    if not resultado or not resultado[0].get("timestamp"):
        raise ErrorPrecios(f"Yahoo no devuelve intradía {fuente} para {simbolo}")
    res = resultado[0]
    meta = res.get("meta", {})
    zona = ZoneInfo(meta.get("exchangeTimezoneName") or "America/New_York")
    q = res["indicators"]["quote"][0]
    marcas = pd.to_datetime(res["timestamp"], unit="s", utc=True)
    df = pd.DataFrame({
        "tiempo": marcas,
        "apertura": q.get("open"), "maximo": q.get("high"),
        "minimo": q.get("low"), "cierre": q.get("close"),
    })
    df = _limpiar_intradia(df)
    info = {
        "zona_horaria": str(zona),
        "intervalo": spec["intervalo"],
        "rango": spec["rango"],
        "fuente": f"yahoo:{simbolo}:{fuente}",
        "limite": ("Yahoo entrega ~730 días de 60m" if fuente == "1H"
                   else "Yahoo entrega ~60 días de este intervalo"),
    }
    return df, info


def _limpiar_intradia(df: pd.DataFrame) -> pd.DataFrame:
    out = df[COLUMNAS].copy()
    out["tiempo"] = pd.to_datetime(out["tiempo"], utc=True)
    for col in COLUMNAS[1:]:
        out[col] = pd.to_numeric(out[col], errors="coerce").astype("float64")
    ahora = datetime.now(timezone.utc)
    # la barra en curso todavía puede cambiar: se descarta
    out = out[out["tiempo"] < ahora]
    validos = np.isfinite(out["cierre"]) & (out["cierre"] > 0)
    out = out[validos].drop_duplicates("tiempo", keep="last").sort_values("tiempo")
    con_rango = out["maximo"].notna() & out["minimo"].notna()
    imposible = con_rango & ~((out["minimo"] > 0) & (out["minimo"] <= out["maximo"]))
    out.loc[imposible, ["apertura", "maximo", "minimo"]] = np.nan
    fuera = out["maximo"].notna() & ((out["cierre"] > out["maximo"]) | (out["cierre"] < out["minimo"]))
    out.loc[fuera, "maximo"] = out.loc[fuera, ["maximo", "cierre"]].max(axis=1)
    out.loc[fuera, "minimo"] = out.loc[fuera, ["minimo", "cierre"]].min(axis=1)
    if out.empty:
        raise ErrorPrecios("serie intradía sin ninguna barra cerrada válida")
    return out.reset_index(drop=True)


def actualizar(serie: Serie, fuente: str) -> dict:
    if serie.proveedor != "yahoo":
        return {"estado": "sin_datos", "motivo": f"intradía solo está disponible para Yahoo (serie {serie.clave})"}
    nombre = _nombre(serie, fuente)
    previo = almacen.metadatos("intradia", nombre)
    try:
        df, info = descargar_yahoo_intradia(serie.simbolo, fuente)
        guardar_df = df.copy()
        guardar_df["tiempo"] = guardar_df["tiempo"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        almacen.guardar("intradia", nombre, guardar_df, **info,
                        desde=str(df["tiempo"].iloc[0]), hasta=str(df["tiempo"].iloc[-1]))
    except Exception as exc:
        return {"estado": "error_se_conserva_cache" if previo else "error",
                "detalle": f"{type(exc).__name__}: {exc}"[:200], "hasta": previo.get("hasta")}
    return {"estado": "ok", "barras": int(len(df)),
            "desde": str(df["tiempo"].iloc[0]), "hasta": str(df["tiempo"].iloc[-1]),
            "limite": info["limite"]}


def cargar(serie: Serie, fuente: str) -> pd.DataFrame | None:
    df = almacen.cargar("intradia", _nombre(serie, fuente))
    if df is None:
        return None
    df = df.copy()
    df["tiempo"] = pd.to_datetime(df["tiempo"], utc=True)
    if serie.invertir:
        def inv(col):
            return 1.0 / col.where(col > 0)
        df = df.assign(apertura=inv(df["apertura"]), cierre=inv(df["cierre"]),
                       maximo=inv(df["minimo"]), minimo=inv(df["maximo"]))
    return df.sort_values("tiempo").reset_index(drop=True)


def disponibilidad(serie: Serie, fuente: str) -> dict:
    meta = almacen.metadatos("intradia", _nombre(serie, fuente))
    if not meta:
        return {"disponible": False, "motivo": "intradia_no_descargado",
                "accion": "atlas actualizar --intradia"}
    return {"disponible": True, "hasta": meta.get("hasta"), "desde": meta.get("desde"),
            "barras": meta.get("filas"), "limite": meta.get("limite")}


def ruta_cache():
    return dir_datos() / "intradia"
