"""Ronda 4, punto 4: el sesgo bajista es simétrico al alcista.

1. Prueba espejo con datos congelados: con el COT al revés (largos <-> cortos en los tres grupos) y el
   precio invertido (1/x), cada estadística COT sale con la dirección contraria, el mismo número de
   casos y los mismos aciertos. La media de un caso no es idéntica (r frente a -r/(1+r)), por eso
   `valida` puede cambiar solo por el filtro de la media.
2. Caso sintético: Commercials en extremo corto y minoristas en extremo largo, con un histórico en el
   que esos extremos precedieron caídas, dan BAJISTA reforzado.
"""
import copy
from datetime import date, timedelta

import pandas as pd
import pytest

from atlas import sesgo
from atlas.calculo.cot_casos import construir_casos, senales_actuales
from atlas.calculo.cot_indice import tabla_indices
from atlas.config import cargar_catalogo, cargar_reglas
from atlas.datos import cot as datos_cot
from atlas.datos import precios as datos_precios

from .conftest import FIXTURES
from .test_cot_casos import _precios, _tabla

PAREJAS = [("comm_largo", "comm_corto"), ("nocomm_largo", "nocomm_corto"), ("norep_largo", "norep_corto")]


def _con_bajista(reglas=None):
    r = copy.deepcopy(reglas or cargar_reglas())
    r["sesgo"]["bajista"] = {"permitido": True, "minimo_para_sesgo": r["sesgo"]["minimo_para_sesgo"]}
    return r


@pytest.fixture(scope="module")
def congelada():
    import os
    antes = os.environ.get("ATLAS_DATA_DIR")
    os.environ["ATLAS_DATA_DIR"] = str(FIXTURES / "cache-2026-11-27")
    try:
        yield
    finally:
        if antes is None:
            os.environ.pop("ATLAS_DATA_DIR", None)
        else:
            os.environ["ATLAS_DATA_DIR"] = antes


@pytest.mark.parametrize("activo", ["GC", "ZB", "EUR", "CL", "ZC"])
def test_espejo_el_cot_trata_igual_largos_y_cortos(congelada, activo):
    reglas = cargar_reglas()
    cat = cargar_catalogo()
    a = cat.por_id(activo)
    cot = datos_cot.cargar(a)
    cierres = datos_precios.cargar(a.serie_cierres, cat)
    espejo = cot.copy()
    for largo, corto in PAREJAS:
        espejo[largo], espejo[corto] = cot[corto].to_numpy(), cot[largo].to_numpy()
    t0, t1 = tabla_indices(cot, reglas["cot"]), tabla_indices(espejo, reglas["cot"])
    c0 = construir_casos(t0, cierres, reglas)
    c1 = construir_casos(t1, cierres.assign(cierre=1.0 / cierres["cierre"]), reglas)
    comparadas = 0
    for corte in [date(2014, 3, 2) + timedelta(days=182 * k) for k in range(25)]:
        disp = pd.Timestamp(corte, tz="UTC")
        s0 = {(s["grupo"], s["ventana"], s["horizonte"]): s for s in
              senales_actuales(t0[t0["disponible_utc"] <= disp].reset_index(drop=True), c0, corte, reglas)}
        s1 = {(s["grupo"], s["ventana"], s["horizonte"]): s for s in
              senales_actuales(t1[t1["disponible_utc"] <= disp].reset_index(drop=True), c1, corte, reglas)}
        assert set(s0) == set(s1), corte
        for k, x in s0.items():
            y = s1[k]
            assert x["direccion"] != y["direccion"] and x["extremo"] != y["extremo"], (corte, k)
            assert (x["casos"], x.get("aciertos")) == (y["casos"], y.get("aciertos")), (corte, k)
            assert (x["caducada"], x["inicio_incierto"]) == (y["caducada"], y["inicio_incierto"])
            if x["valida"] != y["valida"]:
                assert "movimiento_medio_en_contra" in (x["motivo"] or "") + (y["motivo"] or ""), (corte, k)
            comparadas += 1
    assert comparadas > 0


def test_commercials_corto_y_minoristas_largo_dan_bajista():
    """Histórico: 7 veces Commercials se pusieron en extremo corto y minoristas en extremo largo, y el
    precio cayó después. Ahora vuelve a pasar: BAJISTA reforzado (los dos grupos)."""
    total = 200
    serie = [50.0] * total
    for p in (10, 30, 50, 70, 90, 110, 130, total - 1):
        serie[p] = 10.0                                     # Commercials en extremo corto (índice <= 20)
    tabla = _tabla(serie)
    tabla["minoristas|6M"] = [90.0 if v == 10.0 else 50.0 for v in serie]   # minoristas en extremo largo
    px = _precios(date(2015, 1, 1), 1100, valor=500.0, pendiente=-0.2)      # cae de forma sostenida
    reglas = _con_bajista()
    casos = construir_casos(tabla, px, reglas)
    corte = tabla.fecha_publicacion.iloc[-1] + timedelta(days=1)
    senales = [s for s in senales_actuales(tabla, casos, corte, reglas) if s["ventana"] == "6M"]
    cuentan = [s for s in senales if s["cuenta"]]
    assert {s["grupo"] for s in cuentan} == {"commercials", "minoristas"}
    assert {s["direccion"] for s in cuentan} == {"bajista"}
    cot = {"estado": "con_evidencia", "direccion": "bajista", "vota": True, "reforzado": True, "casos": senales}
    sin = {"estado": "neutral", "direccion": None, "vota": False}
    val = {"estado": "en_rango", "direccion": None, "vota": False, "componentes": {}}
    div = {"estado": "ok", "alcista": None, "bajista": None}
    r = sesgo.combinar(cot, sin, val, div, "metales", reglas)
    assert (r["sesgo"], r["puntuacion"], r["fuerza"]) == ("BAJISTA", -3, "moderado")
    assert {e["factor"] for e in r["evidencias_a_favor"]} == {"cot"}
    # mismas barras que el alcista: el espejo exacto da ALCISTA con los mismos puntos
    espejo = sesgo.combinar({**cot, "direccion": "alcista"}, sin, val, div, "metales", reglas)
    assert (espejo["sesgo"], espejo["puntuacion"], espejo["fuerza"]) == ("ALCISTA", 3, "moderado")
    # y en índices nunca sale BAJISTA
    indice = sesgo.combinar(cot, sin, val, div, "indices", reglas)
    assert (indice["sesgo"], indice["motivo_neutral"]) == ("NEUTRAL", "el_metodo_no_vende_indices_en_corto")


@pytest.mark.parametrize("puntos", [2, 3, 4])
def test_el_bajista_exige_lo_mismo_que_el_alcista(puntos):
    """Con `bajista.minimo_para_sesgo` igual al mínimo general, un bajista sale con los mismos puntos
    que necesita un alcista: ni más ni menos."""
    reglas = _con_bajista()
    reglas["sesgo"]["minimo_para_sesgo"] = reglas["sesgo"]["bajista"]["minimo_para_sesgo"] = puntos
    cot = lambda d: {"estado": "con_evidencia", "direccion": d, "vota": True, "reforzado": False, "casos": []}
    est = lambda d: {"estado": "valida", "direccion": d, "vota": True, "desde": "x", "hasta": "y",
                     "anios_a_favor": 11, "anios_total": 15, "media": 0.01}
    val = {"estado": "en_rango", "direccion": None, "vota": False, "componentes": {}}
    div = {"estado": "ok", "alcista": None, "bajista": None}
    for e in (None, "a_favor"):
        al = sesgo.combinar(cot("alcista"), est("alcista") if e else {"vota": False, "estado": "neutral"}, val, div, "metales", reglas)
        ba = sesgo.combinar(cot("bajista"), est("bajista") if e else {"vota": False, "estado": "neutral"}, val, div, "metales", reglas)
        assert (al["sesgo"] == "ALCISTA") == (ba["sesgo"] == "BAJISTA")
        assert al["puntuacion"] == -ba["puntuacion"] and al["fuerza"] == ba["fuerza"]
