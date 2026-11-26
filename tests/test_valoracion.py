"""Valoración ROC(10) min-max: recálculo a mano con precios reales (oro y EUR)."""
from datetime import date, timedelta

import pandas as pd
import pytest

from atlas.calculo.valoracion import analizar, valor_relativo
from atlas.config import cargar_reglas

from .conftest import precios_fixture

R = cargar_reglas()["valoracion"]
CORTE = date(2026, 11, 26)


@pytest.fixture(scope="module")
def series():
    return {n: precios_fixture(n) for n in ("GC", "EUR_FUT", "DXY", "ZB", "DGS10")}


def _a_mano(activo: pd.DataFrame, referencia: pd.DataFrame) -> float:
    """ROC(10) del activo menos ROC(10) de la referencia, min-max de las 100 últimas barras a -100..+100.
    Aritmética con listas, sin usar el motor."""
    a = dict(zip(activo.fecha, activo.cierre))
    r = dict(zip(referencia.fecha, referencia.cierre))
    fechas = sorted(f for f in a if f in r and f < CORTE)
    dif = []
    for i in range(10, len(fechas)):
        roc_a = (a[fechas[i]] / a[fechas[i - 10]] - 1) * 100
        roc_r = (r[fechas[i]] / r[fechas[i - 10]] - 1) * 100
        dif.append(roc_a - roc_r)
    ult = dif[-100:]
    return 200 * (ult[-1] - min(ult)) / (max(ult) - min(ult)) - 100


# Valores de la auditoría del 2026-11-26 (calculados entonces sobre los mismos precios)
@pytest.mark.parametrize("activo,referencia,auditado", [
    ("GC", "DXY", -78.64), ("GC", "ZB", -100.0),
    ("EUR_FUT", "DXY", -16.23), ("EUR_FUT", "GC", 85.81), ("EUR_FUT", "ZB", -49.84),
])
def test_valoracion_recalculada_a_mano(series, activo, referencia, auditado):
    a = series[activo][series[activo].fecha < CORTE]
    r = series[referencia][series[referencia].fecha < CORTE]
    comp = valor_relativo(a, r, R)
    assert comp["estado"] == "ok" and comp["fecha"] == "2026-11-25"
    assert comp["valor"] == pytest.approx(_a_mano(series[activo], series[referencia]), abs=0.01)
    assert comp["valor"] == pytest.approx(auditado, abs=0.01)


def _referencias(series, propio=None):
    return {
        "DXY": {"nombre": "DXY", "datos": series["DXY"], "activo_propio": "DXY"},
        "ORO": {"nombre": "Oro", "datos": series["GC"], "activo_propio": "GC"},
        "BONOS": {"nombre": "ZB", "datos": series["ZB"], "activo_propio": "ZB"},
        "TIPOS": {"nombre": "DGS10", "datos": series["DGS10"], "activo_propio": None},
    }


def test_oro_infravalorado_frente_a_dxy_y_bonos(series):
    v = analizar("GC", series["GC"], _referencias(series), CORTE, R)
    c = v["componentes"]
    assert c["ORO"]["estado"] == "no_aplica"                     # el oro no se compara consigo mismo
    assert c["DXY"]["lectura"] == "infravalorado" and c["BONOS"]["lectura"] == "infravalorado"
    assert v["estado"] == "infravalorado" and v["direccion"] == "alcista" and v["vota"] is True
    assert sorted(v["infravalorado_frente_a"]) == ["BONOS", "DXY"]
    # el tipo a 10 años se calcula y se muestra, pero no vota (regla por defecto)
    assert c["TIPOS"]["estado"] == "ok" and c["TIPOS"]["vota"] is False
    assert c["TIPOS"]["valor"] == pytest.approx(_a_mano(series["GC"], series["DGS10"]), abs=0.01)


def test_eur_se_calcula_frente_a_las_cuatro_referencias(series):
    v = analizar("EUR", series["EUR_FUT"], _referencias(series), CORTE, R)
    assert set(v["componentes"]) == {"DXY", "ORO", "BONOS", "TIPOS"}
    assert all(c["estado"] == "ok" for c in v["componentes"].values())
    assert v["componentes"]["ORO"]["lectura"] == "sobrevalorado"   # +85,81 frente al oro
    assert v["estado"] == "sobrevalorado" and v["direccion"] == "bajista"


def test_conflicto_entre_referencias_no_vota(series):
    reglas = {**R, "infravalorado": -10, "sobrevalorado": 10}     # umbrales forzados para provocarlo
    v = analizar("EUR", series["EUR_FUT"], _referencias(series), CORTE, reglas)
    assert v["infravalorado_frente_a"] and v["sobrevalorado_frente_a"]
    assert v["estado"] == "conflicto" and v["vota"] is False and v["direccion"] is None


def test_sin_look_ahead(series):
    """El valor en un corte pasado no cambia aunque existan barras posteriores."""
    corte = date(2025, 6, 2)
    con = analizar("GC", series["GC"], _referencias(series), corte, R)
    recortadas = {k: v[v.fecha < corte] for k, v in series.items()}
    sin = analizar("GC", recortadas["GC"], _referencias(recortadas), corte, R)
    assert con == sin and con["precio_hasta"] < "2025-06-02"


def test_referencia_atrasada_o_ausente_es_sin_datos(series):
    vieja = series["DXY"][series["DXY"].fecha < CORTE - timedelta(days=30)]
    comp = valor_relativo(series["GC"][series["GC"].fecha < CORTE], vieja, R)
    assert comp["estado"] == "sin_datos" and comp["motivo"] == "referencia_atrasada" and comp["valor"] is None
    refs = _referencias(series)
    refs["DXY"]["datos"] = None
    v = analizar("GC", series["GC"], refs, CORTE, R)
    assert v["componentes"]["DXY"]["estado"] == "sin_datos" and v["componentes"]["DXY"]["valor"] is None
    assert v["infravalorado_frente_a"] == ["BONOS"]              # sigue con lo que sí hay, sin inventar


def test_pocas_barras_es_sin_datos(series):
    corto = series["GC"].tail(60)
    assert valor_relativo(corto, series["DXY"], R)["motivo"] == "barras_insuficientes"
