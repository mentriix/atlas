"""Estacionalidad: prueba de aceptación del S&P 500, robustez y coherencia entre históricos."""
import copy
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from atlas.calculo.estacional import analizar, retornos_ventana
from atlas.config import cargar_reglas

from .conftest import precios_fixture

R = cargar_reglas()["estacionalidad"]
CORTE = date(2026, 11, 26)


@pytest.fixture(scope="module")
def sp500():
    return precios_fixture("GSPC")           # ^GSPC real, 1995 -> 2026-11-25


def test_aceptacion_es_26nov_23dic_alcista_11_de_15(sp500):
    """PRUEBA DE ACEPTACIÓN: S&P 500 del 26-nov al 23-dic = ALCISTA con 11 de 15 años."""
    r = analizar(sp500, date(2026, 11, 26), date(2026, 12, 23), CORTE, R)
    assert r["direccion"] == "alcista"
    assert (r["anios_a_favor"], r["anios_total"]) == (11, 15)
    assert r["media"] == pytest.approx(0.0092, abs=0.0002)        # +0,92 % (auditoría)
    assert r["anios_usados"] == list(range(2011, 2026))
    assert r["estado"] == "valida" and r["vota"] is True
    h = r["historicos"]
    assert (h["5"]["subidas"], h["5"]["anios"]) == (3, 5)
    assert (h["10"]["subidas"], h["10"]["anios"]) == (7, 10)
    assert (h["15"]["subidas"], h["15"]["anios"]) == (11, 15)
    assert h["5"]["media"] == pytest.approx(0.0099, abs=0.0002)
    assert h["10"]["media"] == pytest.approx(0.0054, abs=0.0002)


def test_es_recalculado_a_mano(sp500):
    """Mismo cálculo con pandas puro, año a año."""
    serie = sp500.set_index(pd.to_datetime(sp500.fecha)).cierre
    a_mano = []
    for anio in range(2011, 2026):
        entrada = serie[serie.index >= f"{anio}-11-26"].iloc[0]
        salida = serie[serie.index <= f"{anio}-12-23"].iloc[-1]
        a_mano.append(salida / entrada - 1)
    r = analizar(sp500, date(2026, 11, 26), date(2026, 12, 23), CORTE, R)
    assert r["anios_a_favor"] == sum(x > 0 for x in a_mano) == 11
    assert r["media"] == pytest.approx(np.mean(a_mano), abs=1e-5)


def test_es_robustez_desplazando_fechas(sp500):
    r = analizar(sp500, date(2026, 11, 26), date(2026, 12, 23), CORTE, R)
    por_dias = {x["dias"]: x for x in r["robustez"]}
    assert set(por_dias) == {-6, -3, 3, 6}
    # valores de la auditoría: 9, 10, 12 y 10 años al alza de 15
    assert [por_dias[d]["anios_a_favor"] for d in (-6, -3, 3, 6)] == [9, 10, 12, 10]
    assert all(x["funciona"] and x["media"] > 0 for x in r["robustez"])


def test_oro_misma_ventana_es_fragil():
    """El oro (GC=F real) sube 9 de 15 años en esa ventana, pero 6 días antes la media es negativa."""
    oro = precios_fixture("GC")
    r = analizar(oro, date(2026, 11, 26), date(2026, 12, 23), CORTE, R)
    assert (r["anios_a_favor"], r["anios_total"]) == (9, 15) and r["direccion"] == "alcista"
    menos6 = next(x for x in r["robustez"] if x["dias"] == -6)
    assert menos6["media"] < 0 and menos6["funciona"] is False
    assert r["estado"] == "fragil" and r["vota"] is False


def test_sin_look_ahead_el_anio_en_curso_no_cuenta(sp500):
    """Vista el 1-dic-2025, la ventana 26-nov -> 23-dic de 2025 no ha terminado: no entra,
    y el resultado no cambia aunque la serie contenga datos posteriores."""
    corte = date(2025, 12, 1)
    con_futuro = analizar(sp500, date(2025, 11, 26), date(2025, 12, 23), corte, R)
    sin_futuro = analizar(sp500[sp500.fecha < corte], date(2025, 11, 26), date(2025, 12, 23), corte, R)
    assert con_futuro == sin_futuro
    assert con_futuro["anios_usados"] == list(range(2010, 2025))
    # y la ventana de una fecha futura tampoco usa el año de la propia ventana
    r = analizar(sp500, date(2026, 11, 26), date(2026, 12, 23), CORTE, R)
    assert 2026 not in r["anios_usados"]


def test_ventana_que_cruza_fin_de_anio(sp500):
    r = analizar(sp500, date(2026, 12, 20), date(2027, 1, 6), CORTE, R)
    assert r["anios_total"] == 15 and r["anios_usados"][-1] == 2025     # 20-dic-2025 -> 6-ene-2026
    serie = sp500.set_index(pd.to_datetime(sp500.fecha)).cierre
    esperado = serie[serie.index <= "2026-01-06"].iloc[-1] / serie[serie.index >= "2025-12-20"].iloc[0] - 1
    fechas = np.array(sp500.fecha.tolist(), dtype="datetime64[D]")
    ret = retornos_ventana(fechas, sp500.cierre.to_numpy(), date(2026, 12, 20), date(2027, 1, 6), [2025], CORTE, 7)
    assert ret[2025] == pytest.approx(esperado)


# ---------------------------------------------------------------- series fabricadas
def _serie(retorno_por_anio: dict[int, float], desde=(3, 1), hasta=(3, 29), extra=None, salto_dias=10) -> pd.DataFrame:
    """Precio plano salvo un salto del % indicado dentro de la ventana de cada año."""
    filas, precio = [], 100.0
    for anio in sorted(retorno_por_anio):
        for d in pd.bdate_range(f"{anio}-01-01", f"{anio}-12-31"):
            dia = d.date()
            if dia == _primer_habil(date(anio, desde[0], desde[1]) + timedelta(days=salto_dias)):
                precio *= 1 + retorno_por_anio[anio]
            if extra and dia == _primer_habil(date(anio, extra[0], extra[1])):
                precio *= 1 + extra[2]
            filas.append({"fecha": dia, "cierre": precio})
    return pd.DataFrame(filas)


def _primer_habil(d: date) -> date:
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def test_historicos_que_se_contradicen_se_ignoran():
    # 10 años antiguos al alza y los 5 últimos a la baja: 15 años alcista (10/15), 5 años bajista
    ret = {a: 0.03 for a in range(2011, 2021)} | {a: -0.02 for a in range(2021, 2026)}
    r = analizar(_serie(ret), date(2026, 3, 1), date(2026, 3, 29), date(2026, 2, 20), R)
    assert r["direccion"] == "alcista" and r["historicos"]["5"]["direccion"] == "bajista"
    assert r["estado"] == "contradictoria" and r["vota"] is False and r["historicos_en_contra"] == [5]


def test_sin_direccion_es_neutral():
    ret = {a: (0.02 if a % 2 else -0.02) for a in range(2011, 2026)}
    r = analizar(_serie(ret), date(2026, 3, 1), date(2026, 3, 29), date(2026, 2, 20), R)
    assert r["estado"] == "neutral" and r["direccion"] is None and r["vota"] is False


def test_pocos_anios_es_sin_datos():
    ret = {a: 0.03 for a in range(2020, 2026)}        # 6 años: no llegan a los 12 que pide el de 15
    r = analizar(_serie(ret), date(2026, 3, 1), date(2026, 3, 29), date(2026, 2, 20), R)
    assert r["estado"] == "sin_datos" and r["vota"] is False
    assert r["historicos"]["5"]["estado"] == "ok" and r["historicos"]["15"]["estado"] == "sin_datos"


def test_dos_ventanas_de_la_misma_semana_que_se_anulan():
    # Sube un 4 % en la tercera semana, pero cae un 2 % en los primeros días (ventana corta bajista)
    ret = {a: 0.04 for a in range(2011, 2026)}
    serie = _serie(ret, desde=(3, 1), hasta=(3, 29), extra=(3, 4, -0.02), salto_dias=20)
    sin_sub = copy.deepcopy(R)
    sin_sub["subventana_dias"] = None
    sin_robustez = {**R, "desplazamientos": []}
    r = analizar(serie, date(2026, 3, 1), date(2026, 3, 29), date(2026, 2, 20), sin_robustez)
    assert r["direccion"] == "alcista" and r["subventana"]["direccion"] == "bajista"
    assert r["estado"] == "anulada" and r["vota"] is False
    libre = analizar(serie, date(2026, 3, 1), date(2026, 3, 29), date(2026, 2, 20), {**sin_sub, "desplazamientos": []})
    assert libre["estado"] == "valida"
