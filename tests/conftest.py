"""Configuración de los tests.

Los tests normales usan instantáneas reales congeladas en tests/fixtures (sin red).
Los marcados con `red` descargan datos oficiales en vivo: `pytest --red`.

Instantáneas COT:
  cot-2026-11-17/           filas literales de la CFTC, Legacy Futures Only (6dca-aqww): el
                            informe que usa ATLAS. Oro, EUR y S&P 500.
  cot-combinado-regresion/  heredadas de la app auditada; son del informe COMBINADO (futuros +
                            opciones) y solo sirven de regresión aritmética del índice.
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


def cot_crudo(id_: str) -> dict:
    """Filas literales de la CFTC (Legacy Futures Only) a 2026-11-17: GC, EUR o ES."""
    return json.load(gzip.open(FIXTURES / "cot-2026-11-17" / f"{id_}.json.gz", "rt", encoding="utf8"))


def cot_real(id_: str) -> pd.DataFrame:
    from atlas.datos.cot import CAMPOS_SOCRATA, normalizar
    return normalizar(pd.DataFrame(cot_crudo(id_)["raw"]).rename(columns=CAMPOS_SOCRATA))


def cot_combinado(id_: str) -> dict:
    """Instantánea heredada (informe combinado) con los valores que calculó el motor auditado."""
    return json.load(gzip.open(FIXTURES / "cot-combinado-regresion" / f"{id_}.json.gz", "rt", encoding="utf8"))


def cot_combinado_df(id_: str) -> pd.DataFrame:
    from atlas.datos.cot import CAMPOS_SOCRATA, normalizar
    return normalizar(pd.DataFrame(cot_combinado(id_)["raw"]).rename(columns=CAMPOS_SOCRATA))


def precios_fixture(nombre: str) -> pd.DataFrame:
    """Precios reales congelados (tests/fixtures/precios/<nombre>.csv.gz)."""
    df = pd.read_csv(FIXTURES / "precios" / f"{nombre}.csv.gz")
    df["fecha"] = pd.to_datetime(df["fecha"]).dt.date
    return df
