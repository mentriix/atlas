"""Configuración de los tests.

Los tests normales usan instantáneas reales congeladas en tests/fixtures (sin red).
Los marcados con `red` descargan datos oficiales en vivo: `pytest --red`.
"""
import gzip
import json
from pathlib import Path

import pandas as pd
import pytest

FIXTURES = Path(__file__).parent / "fixtures"


def pytest_addoption(parser):
    parser.addoption("--red", action="store_true", default=False,
                     help="ejecuta también los tests que necesitan internet")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--red"):
        return
    saltar = pytest.mark.skip(reason="necesita internet: usar --red")
    for item in items:
        if "red" in item.keywords:
            item.add_marker(saltar)


def cot_oficial(id_: str) -> dict:
    """Instantánea literal de la API de la CFTC (filas crudas + valores esperados)."""
    return json.load(gzip.open(FIXTURES / "cot-oficial" / f"{id_}.json.gz", "rt", encoding="utf8"))


def cot_fixture(id_: str) -> pd.DataFrame:
    from atlas.datos.cot import CAMPOS_SOCRATA, normalizar
    return normalizar(pd.DataFrame(cot_oficial(id_)["raw"]).rename(columns=CAMPOS_SOCRATA))


def precios_fixture(nombre: str) -> pd.DataFrame:
    """Precios reales congelados (tests/fixtures/precios/<nombre>.csv.gz)."""
    df = pd.read_csv(FIXTURES / "precios" / f"{nombre}.csv.gz")
    df["fecha"] = pd.to_datetime(df["fecha"]).dt.date
    return df
