"""Ronda 4, punto 3: solo cuentan los casos COT de los últimos `casos.anios_historia` años (Bernd: 15)."""
import copy
from datetime import date, timedelta

import pandas as pd
import pytest

from atlas.calculo.cot_casos import COLUMNAS, estadistica, inicio_ventana_casos, senales_actuales
from atlas.config import ReglasNoValidas, cargar_reglas, validar_reglas

from .test_cot_casos import _escenario_extremo_actual


def _reglas(anios):
    r = copy.deepcopy(cargar_reglas())
    r["casos"]["anios_historia"] = anios
    validar_reglas(r)
    return r


def _casos(publicados, retorno=0.02):
    filas = [{"grupo": "commercials", "ventana": "6M", "extremo": "largo", "signo": 1, "fecha_informe": p - timedelta(days=3),
              "publicado": p, "indice": 90.0, "horizonte": "4s", "fecha_entrada": p, "fecha_objetivo": p + timedelta(days=28),
              "fecha_confirmacion": p + timedelta(days=28), "fecha_salida": p + timedelta(days=28),
              "retorno": retorno, "solapado": False} for p in publicados]
    return pd.DataFrame(filas, columns=COLUMNAS)


CORTE = date(2026, 1, 15)
HACE_16 = date(2010, 1, 8)            # 16 años antes del corte
HACE_14 = date(2012, 1, 6)            # 14 años antes del corte
RECIENTES = [date(2014 + k, 3, 1) for k in range(6)]


def test_un_caso_de_hace_16_anos_no_cuenta_y_uno_de_hace_14_si():
    casos = _casos([HACE_16, HACE_14, *RECIENTES])
    r15 = _reglas(15)
    desde = inicio_ventana_casos(CORTE, r15["casos"])
    assert desde == date(2011, 1, 15)
    con15 = estadistica(casos, "commercials", "6M", "largo", "4s", CORTE, r15, desde=desde)
    todo = estadistica(casos, "commercials", "6M", "largo", "4s", CORTE, _reglas(None),
                       desde=inicio_ventana_casos(CORTE, _reglas(None)["casos"]))
    assert (con15["casos"], todo["casos"]) == (7, 8)
    # el de hace 14 años sí cuenta: sin él quedan 6
    sin_14 = estadistica(_casos([HACE_16, *RECIENTES]), "commercials", "6M", "largo", "4s", CORTE, r15, desde=desde)
    assert sin_14["casos"] == 6


def test_la_ventana_se_mueve_con_la_fecha_de_corte():
    casos = _casos([HACE_16, HACE_14, *RECIENTES])
    r15 = _reglas(15)
    for corte, esperados in ((date(2024, 12, 15), 8), (date(2026, 1, 15), 7), (date(2028, 1, 15), 6)):
        desde = inicio_ventana_casos(corte, r15["casos"])
        assert estadistica(casos, "commercials", "6M", "largo", "4s", corte, r15, desde=desde)["casos"] == esperados, corte


def test_la_ventana_puede_dejar_una_estadistica_sin_el_minimo_de_casos():
    """Con 15 años, una estadística que solo pasaba el mínimo de 6 casos gracias a casos viejos deja de valer."""
    casos = _casos([date(2005, 3, 1), date(2007, 3, 1), *RECIENTES[:4]])
    r15, todo = _reglas(15), _reglas(None)
    a = estadistica(casos, "commercials", "6M", "largo", "4s", CORTE, todo)
    b = estadistica(casos, "commercials", "6M", "largo", "4s", CORTE, r15, desde=inicio_ventana_casos(CORTE, r15["casos"]))
    assert (a["casos"], a["valida"]) == (6, True)
    assert (b["casos"], b["valida"], b["motivo"]) == (4, False, "menos_de_6_casos")


def test_sin_ventana_el_resultado_es_el_de_antes():
    tabla, casos = _escenario_extremo_actual(1)
    corte = tabla.fecha_publicacion.iloc[-1] + timedelta(days=1)
    base = copy.deepcopy(cargar_reglas())
    base["casos"].pop("anios_historia", None)
    assert senales_actuales(tabla, casos, corte, base) == senales_actuales(tabla, casos, corte, _reglas(None))
    con15 = senales_actuales(tabla, casos, corte, _reglas(15))
    assert all(s["casos_desde"] == str(inicio_ventana_casos(corte, {"anios_historia": 15})) for s in con15)


def test_29_de_febrero():
    assert inicio_ventana_casos(date(2024, 2, 29), {"anios_historia": 15}) == date(2009, 2, 28)


@pytest.mark.parametrize("valor", [0, -3, 2.5, "15", True])
def test_anios_historia_mal_escrito(valor):
    r = copy.deepcopy(cargar_reglas())
    r["casos"]["anios_historia"] = valor
    with pytest.raises(ReglasNoValidas, match="anios_historia"):
        validar_reglas(r)
