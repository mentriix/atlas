"""Tests de la revisión independiente de la ronda 4: cada uno cierra un hallazgo o un mutante superviviente."""
import copy
from datetime import date, timedelta

import pandas as pd
import pytest

from atlas import sesgo
from atlas.calculo import valoracion
from atlas.calculo.cot_casos import COLUMNAS, estadistica, inicio_ventana_casos
from atlas.config import cargar_catalogo, cargar_reglas
from atlas.universo import UniversoNoValido, validar_universo

from .test_perfil_indices import _reglas as reglas_perfil
from .test_perfil_indices import datos  # noqa: F401  (fixture con datos congelados)


# ================================================================ universo: también por serie
@pytest.mark.parametrize("simbolo,serie,futuro", [
    ("xyz:GOLD", "GC=F", "GC"), ("xyz:SILVER", "SI=F", "SI"), ("xyz:CL", "CL=F", "CL"),
    ("xyz:XYZ100", "^NDX", "NQ"), ("MIBTC", "BTC-USD", "BTC"),
])
def test_un_activo_con_la_serie_de_un_futuro_no_puede_ir_sin_cot(simbolo, serie, futuro):
    """Antes solo se miraba el nombre: los de Hyperliquid (`xyz:...`) nunca coinciden con un alias del
    catálogo y pasaban como sin COT aunque su serie fuera la del propio futuro."""
    entrada = {"simbolo": simbolo, "nombre": "x", "grupo": "metales", "modo": "sin_cot",
               "serie": {"proveedor": "yahoo", "simbolo": serie}, "estado": "confirmado"}
    with pytest.raises(UniversoNoValido, match=f"es la del futuro {futuro}"):
        validar_universo({"activos": [entrada]}, cargar_catalogo())


def test_un_par_invertido_no_puede_ir_en_modo_futuros_sin_invertir():
    """USDJPY va al revés que el futuro JPY: una entrada en modo futuros con referencia JPY perdería la inversión."""
    entrada = {"simbolo": "USDJPY", "nombre": "x", "grupo": "divisas", "modo": "futuros", "referencia": "JPY",
               "estado": "confirmado"}
    with pytest.raises(UniversoNoValido, match="par invertido de JPY"):
        validar_universo({"activos": [entrada]}, cargar_catalogo())


# ================================================================ ventana de 15 años: bordes y solapes
def _caso(pub, entrada=None, objetivo=None, retorno=0.02):
    entrada = entrada or pub
    objetivo = objetivo or entrada + timedelta(days=28)
    return {"grupo": "commercials", "ventana": "6M", "extremo": "largo", "signo": 1, "fecha_informe": pub - timedelta(days=3),
            "publicado": pub, "indice": 90.0, "horizonte": "4s", "fecha_entrada": entrada, "fecha_objetivo": objetivo,
            "fecha_confirmacion": objetivo, "fecha_salida": objetivo, "retorno": retorno, "solapado": False}


def _r15():
    r = copy.deepcopy(cargar_reglas())
    r["casos"]["anios_historia"] = 15
    return r


CORTE = date(2026, 1, 15)
DESDE = date(2011, 1, 15)


def test_el_primer_dia_de_la_ventana_cuenta():
    casos = pd.DataFrame([_caso(DESDE), _caso(DESDE - timedelta(days=1))], columns=COLUMNAS)
    assert inicio_ventana_casos(CORTE, _r15()["casos"]) == DESDE
    assert estadistica(casos, "commercials", "6M", "largo", "4s", CORTE, _r15(), desde=DESDE)["casos"] == 1


def test_la_ventana_se_mide_por_la_publicacion_no_por_la_confirmacion():
    """Un caso publicado antes de la ventana y confirmado dentro de ella no cuenta."""
    casos = pd.DataFrame([_caso(DESDE - timedelta(days=5), objetivo=DESDE + timedelta(days=30))], columns=COLUMNAS)
    assert estadistica(casos, "commercials", "6M", "largo", "4s", CORTE, _r15(), desde=DESDE)["casos"] == 0


def test_un_caso_de_dentro_no_se_pierde_por_solaparse_con_uno_de_fuera():
    """A nace 10 días antes de la ventana y termina 20 días dentro; B nace 5 días dentro. En el
    histórico completo B se solapa con A, pero A ya no cuenta: dentro de la ventana B es el primero."""
    a = _caso(DESDE - timedelta(days=10), objetivo=DESDE + timedelta(days=20))
    b = {**_caso(DESDE + timedelta(days=5)), "solapado": True}
    c = {**_caso(DESDE + timedelta(days=15)), "solapado": False}        # se solapa con B
    casos = pd.DataFrame([a, b, c], columns=COLUMNAS)
    r = estadistica(casos, "commercials", "6M", "largo", "4s", CORTE, _r15(), desde=DESDE)
    assert r["casos"] == 1
    sin_ventana = estadistica(casos, "commercials", "6M", "largo", "4s", CORTE, _r15())
    assert sin_ventana["casos"] == 2                                     # A y C, como antes


# ================================================================ perfil de índices
def test_con_el_perfil_solo_vota_la_referencia_que_decide(datos):  # noqa: F811
    s = sesgo.calcular(datos["NQ"], "2026-11-22", reglas_perfil())
    votan = {k for k, c in s["valoracion"]["componentes"].items() if c.get("vota")}
    assert votan == {"BONOS"} and s["valoracion"]["decide"] == "BONOS"


def test_decide_por_respeta_una_referencia_que_no_vota(datos):  # noqa: F811
    r = reglas_perfil()
    r["valoracion"]["referencias"]["BONOS"] = {"vota": False}
    s = sesgo.calcular(datos["NQ"], "2026-11-22", r)
    assert s["valoracion"]["decide"] == "TIPOS"


def test_con_el_perfil_sin_dato_de_valoracion_el_motivo_lo_dice(datos):  # noqa: F811
    d = copy.copy(datos["NQ"])
    d.referencias = {k: (dict(v, datos=None) if k in ("BONOS", "TIPOS") else v) for k, v in d.referencias.items()}
    s = sesgo.calcular(d, "2026-11-22", reglas_perfil())
    assert (s["sesgo"], s["motivo_neutral"]) == ("NEUTRAL", "indices_sin_dato_de_valoracion")


def test_con_el_perfil_las_divergencias_no_votan_aunque_tengan_peso():
    r = reglas_perfil()
    r["divergencias"]["peso"] = 1
    giro = {"estado": "vigente", "giro_1": {"fecha": "2026-10-01"}, "giro_2": {"fecha": "2026-11-01"}}
    val = {"estado": "en_rango", "direccion": None, "vota": False, "componentes": {}}
    cot = {"estado": "sin_extremo", "direccion": None, "vota": False, "reforzado": False, "casos": []}
    div = {"estado": "ok", "alcista": giro, "bajista": None}
    con_perfil = sesgo.combinar(cot, {"vota": False, "estado": "neutral"}, val, div, "indices", r, perfil=r["perfil_indices"])
    assert "divergencia" not in con_perfil["factores"]
    sin_perfil = sesgo.combinar(cot, {"vota": False, "estado": "neutral"}, val, div, "metales", r)
    assert "divergencia" in sin_perfil["factores"]


def test_las_filas_del_escaneo_llevan_su_clasificacion(datos):  # noqa: F811
    fila = sesgo.fila_resumen(sesgo.calcular(datos["GC"], "2026-11-26", reglas_perfil()))
    assert fila["clasificacion"] == {"modo": "futuros", "referencia": "GC", "serie": "yahoo:GC=F"}
