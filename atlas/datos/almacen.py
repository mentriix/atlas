"""Caché local en parquet con un .meta.json al lado de cada archivo."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from ..config import dir_datos


def _nombre_seguro(nombre: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", nombre)


def ruta(categoria: str, nombre: str) -> Path:
    carpeta = dir_datos() / categoria
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta / f"{_nombre_seguro(nombre)}.parquet"


def guardar(categoria: str, nombre: str, df: pd.DataFrame, **meta) -> None:
    destino = ruta(categoria, nombre)
    temporal = destino.with_suffix(".tmp")
    df.to_parquet(temporal, index=False)
    temporal.replace(destino)
    meta = {"filas": int(len(df)), "actualizado_utc": datetime.now(timezone.utc).isoformat(), **meta}
    destino.with_suffix(".meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def cargar(categoria: str, nombre: str) -> pd.DataFrame | None:
    origen = ruta(categoria, nombre)
    if not origen.exists():
        return None
    return pd.read_parquet(origen)


def metadatos(categoria: str, nombre: str) -> dict:
    origen = ruta(categoria, nombre).with_suffix(".meta.json")
    if not origen.exists():
        return {}
    return json.loads(origen.read_text(encoding="utf-8"))
