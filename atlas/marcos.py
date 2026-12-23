"""Marcos temporales de ATLAS: 1W, 4D, 2D, 1D, 4H, 1H, 30m, 10m, 5m.

Los marcos diarios y superiores se construyen SOLO con barras diarias reales de la caché.
2D y 4D agrupan sesiones consecutivas (no se inventan días). 1W agrupa por semana ISO.

Los marcos intradía exigen barras intradía reales (Yahoo 60m / 30m / 5m). 4H se
remuestrea desde 1H; 10m desde 5m. Si falta la fuente, se declara y no se fabrica nada.
"""
from __future__ import annotations

from datetime import date, datetime, timezone

import pandas as pd

MARCOS = ("1W", "4D", "2D", "1D", "4H", "1H", "30m", "10m", "5m")
MARCOS_DIARIOS = ("1W", "4D", "2D", "1D")
MARCOS_INTRADIA = ("4H", "1H", "30m", "10m", "5m")

# Fuente mínima que hay que tener en caché para construir cada marco.
FUENTE_DE = {
    "1W": "1D", "4D": "1D", "2D": "1D", "1D": "1D",
    "4H": "1H", "1H": "1H", "30m": "30m", "10m": "5m", "5m": "5m",
}

# Location (big brother) para cada marco de entrada.
HTF_DE = {
    "5m": "30m", "10m": "1H", "30m": "4H", "1H": "4H",
    "4H": "1D", "1D": "1W", "2D": "1W", "4D": "1W", "1W": None,
}

COLUMNAS_OHLC = ("apertura", "maximo", "minimo", "cierre")


class MarcoNoValido(ValueError):
    pass


def normalizar_marco(tf: str | None) -> str:
    if tf is None or str(tf).strip() == "":
        return "1D"
    crudo = str(tf).strip()
    alias = {
        "1w": "1W", "w": "1W", "1wk": "1W",
        "4d": "4D", "2d": "2D",
        "1d": "1D", "d": "1D", "d1": "1D",
        "4h": "4H", "1h": "1H", "60m": "1H",
        "30m": "30m", "30min": "30m",
        "10m": "10m", "10min": "10m",
        "5m": "5m", "5min": "5m",
    }
    clave = alias.get(crudo.lower(), crudo)
    if clave not in MARCOS:
        raise MarcoNoValido(f"marco no válido: {tf!r}. Usa uno de: {', '.join(MARCOS)}")
    return clave


def es_intradia(tf: str) -> bool:
    return normalizar_marco(tf) in MARCOS_INTRADIA


def _ohlc_ok(df: pd.DataFrame) -> pd.DataFrame:
    faltan = [c for c in ("apertura", "maximo", "minimo", "cierre") if c not in df.columns]
    if faltan:
        raise ValueError(f"faltan columnas OHLC: {faltan}")
    return df


def _agregar(grupo: pd.DataFrame, marca) -> dict | None:
    g = grupo.dropna(subset=["cierre"])
    if g.empty:
        return None
    apertura = g["apertura"].iloc[0]
    cierre = g["cierre"].iloc[-1]
    maximo = g["maximo"].max()
    minimo = g["minimo"].min()
    if pd.isna(apertura):
        apertura = g["cierre"].iloc[0]
    if pd.isna(maximo):
        maximo = max(float(apertura), float(cierre), float(g["cierre"].max()))
    if pd.isna(minimo):
        minimo = min(float(apertura), float(cierre), float(g["cierre"].min()))
    return {
        "tiempo": marca,
        "apertura": float(apertura),
        "maximo": float(maximo),
        "minimo": float(minimo),
        "cierre": float(cierre),
        "barras_origen": int(len(g)),
    }


def _a_diario(df: pd.DataFrame) -> pd.DataFrame:
    out = _ohlc_ok(df.copy())
    if "fecha" in out.columns:
        out["tiempo"] = pd.to_datetime(out["fecha"]).dt.date
    elif "tiempo" in out.columns:
        out["tiempo"] = pd.to_datetime(out["tiempo"]).dt.date
    else:
        raise ValueError("la serie diaria necesita columna fecha o tiempo")
    return out.sort_values("tiempo").reset_index(drop=True)


def resample_diario(df: pd.DataFrame, tf: str) -> pd.DataFrame:
    """1D / 2D / 4D / 1W a partir de barras diarias reales. No rellena huecos."""
    tf = normalizar_marco(tf)
    if tf not in MARCOS_DIARIOS:
        raise MarcoNoValido(f"{tf} no es un marco diario")
    base = _a_diario(df)
    if tf == "1D":
        filas = []
        for _, r in base.iterrows():
            filas.append({
                "tiempo": r["tiempo"],
                "apertura": float(r["apertura"]) if pd.notna(r["apertura"]) else float(r["cierre"]),
                "maximo": float(r["maximo"]) if pd.notna(r["maximo"]) else float(r["cierre"]),
                "minimo": float(r["minimo"]) if pd.notna(r["minimo"]) else float(r["cierre"]),
                "cierre": float(r["cierre"]),
                "barras_origen": 1,
            })
        return pd.DataFrame(filas)

    if tf == "1W":
        marcas = pd.to_datetime(base["tiempo"])
        base = base.assign(_semana=marcas.dt.isocalendar().week.astype(int),
                           _anio=marcas.dt.isocalendar().year.astype(int))
        filas = []
        for (_, _), g in base.groupby(["_anio", "_semana"], sort=True):
            fila = _agregar(g, g["tiempo"].iloc[-1])
            if fila:
                filas.append(fila)
        return pd.DataFrame(filas)

    n = 2 if tf == "2D" else 4
    filas = []
    for i in range(0, len(base), n):
        g = base.iloc[i:i + n]
        if g.empty:
            continue
        fila = _agregar(g, g["tiempo"].iloc[-1])
        if fila:
            filas.append(fila)
    return pd.DataFrame(filas)


def _a_intradia(df: pd.DataFrame) -> pd.DataFrame:
    out = _ohlc_ok(df.copy())
    if "tiempo" not in out.columns:
        if "fecha" in out.columns:
            out["tiempo"] = pd.to_datetime(out["fecha"], utc=True)
        else:
            raise ValueError("la serie intradía necesita columna tiempo")
    out["tiempo"] = pd.to_datetime(out["tiempo"], utc=True)
    return out.sort_values("tiempo").reset_index(drop=True)


def resample_intradia(df: pd.DataFrame, tf: str) -> pd.DataFrame:
    """4H desde 1H, 10m desde 5m; 1H / 30m / 5m se dejan tal cual (ya son la fuente)."""
    tf = normalizar_marco(tf)
    if tf not in MARCOS_INTRADIA:
        raise MarcoNoValido(f"{tf} no es un marco intradía")
    base = _a_intradia(df)
    if tf in ("1H", "30m", "5m"):
        filas = []
        for _, r in base.iterrows():
            filas.append({
                "tiempo": r["tiempo"].to_pydatetime(),
                "apertura": float(r["apertura"]) if pd.notna(r["apertura"]) else float(r["cierre"]),
                "maximo": float(r["maximo"]) if pd.notna(r["maximo"]) else float(r["cierre"]),
                "minimo": float(r["minimo"]) if pd.notna(r["minimo"]) else float(r["cierre"]),
                "cierre": float(r["cierre"]),
                "barras_origen": 1,
            })
        return pd.DataFrame(filas)

    regla = "4h" if tf == "4H" else "10min"
    base = base.set_index("tiempo")
    agg = base.resample(regla, label="left", closed="left").agg({
        "apertura": "first", "maximo": "max", "minimo": "min", "cierre": "last",
    })
    agg = agg.dropna(subset=["cierre"]).reset_index()
    agg["barras_origen"] = 1
    agg["tiempo"] = agg["tiempo"].dt.tz_convert("UTC")
    return agg[["tiempo", "apertura", "maximo", "minimo", "cierre", "barras_origen"]]


def marca_json(valor) -> str:
    """Marca temporal estable para el frontend (fecha o ISO UTC)."""
    if isinstance(valor, datetime):
        if valor.tzinfo is None:
            valor = valor.replace(tzinfo=timezone.utc)
        return valor.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, pd.Timestamp):
        if valor.tzinfo is None and valor.hour == 0 and valor.minute == 0 and valor.second == 0:
            return valor.date().isoformat()
        ts = valor.tz_convert("UTC") if valor.tzinfo else valor.tz_localize("UTC")
        return ts.strftime("%Y-%m-%dT%H:%M:%SZ")
    return str(valor)


def unix_de(valor) -> int:
    """Segundos UNIX para Lightweight Charts."""
    if isinstance(valor, datetime):
        if valor.tzinfo is None:
            valor = valor.replace(tzinfo=timezone.utc)
        return int(valor.timestamp())
    if isinstance(valor, date):
        return int(datetime(valor.year, valor.month, valor.day, tzinfo=timezone.utc).timestamp())
    if isinstance(valor, pd.Timestamp):
        ts = valor.tz_convert("UTC") if valor.tzinfo else valor.tz_localize("UTC")
        return int(ts.timestamp())
    if isinstance(valor, str) and "T" in valor:
        return int(datetime.fromisoformat(valor.replace("Z", "+00:00")).timestamp())
    if isinstance(valor, str):
        d = date.fromisoformat(valor[:10])
        return int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())
    raise TypeError(f"no se puede convertir a unix: {valor!r}")
