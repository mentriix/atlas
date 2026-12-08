"""Ronda 4, punto 2: perfil de índices de Bernd (valoración frente a bonos como ancla; COT como aviso).

Datos congelados: tests/fixtures/cache-2026-11-27. Las reglas del perfil se añaden en el test si el
archivo de reglas todavía no las tiene, con los valores del encargo de Dan.
"""
import copy
from datetime import date

import pytest
import yaml

from atlas import config, sesgo
from atlas.calculo import valoracion
from atlas.calculo.ciclo import ciclo_electoral, fase
from atlas.config import ReglasNoValidas, cargar_catalogo, cargar_reglas, validar_reglas
from atlas.sesgo import calcular, cargar_datos

from .conftest import FIXTURES

INDICES = ("ES", "NQ", "YM", "RTY", "NIY")
PERFIL = yaml.safe_load("""
activo: true
grupos: [indices]
valoracion: {periodo_roc: 13, referencias: [BONOS, TIPOS]}
anclas: [valoracion]
pesos: {valoracion: 2, estacionalidad: 1, ciclo_electoral: 1}
estacionalidad_puede_restar: false
ciclo_electoral:
  vota: false
  ventanas:
    - {nombre: compra, fase: midterm, desde: "10-08", hasta: "12-31", direccion: alcista, dato: "+16,8 %", fuente: "CRbZl9gGfLk"}
    - {nombre: noviembre, fase: midterm, desde: "11-01", hasta: "11-30", direccion: alcista, dato: "+4,6 %", fuente: "CRbZl9gGfLk"}
    - {nombre: venta, fase: midterm, desde: "12-10", hasta: "12-17", direccion: bajista, dato: "-1,4 %", fuente: "CRbZl9gGfLk"}
""")


def _reglas(activo=True, **cambios):
    r = copy.deepcopy(cargar_reglas())
    r["perfil_indices"] = copy.deepcopy(r.get("perfil_indices") or PERFIL)
    r["perfil_indices"]["activo"] = activo
    for k, v in cambios.items():
        r["perfil_indices"][k] = v
    validar_reglas(r)
    return r


@pytest.fixture(scope="module")
def datos():
    import os
    antes = os.environ.get("ATLAS_DATA_DIR")
    os.environ["ATLAS_DATA_DIR"] = str(FIXTURES / "cache-2026-11-27")
    sesgo._CACHE_REFERENCIAS.clear()
    try:
        cat, r = cargar_catalogo(), _reglas()
        yield {a: cargar_datos(cat.por_id(a), cat, r) for a in (*INDICES, "GC")}
    finally:
        sesgo._CACHE_REFERENCIAS.clear()
        if antes is None:
            os.environ.pop("ATLAS_DATA_DIR", None)
        else:
            os.environ["ATLAS_DATA_DIR"] = antes


CORTES = [str(date(2024, m, 15)) for m in range(1, 13)] + [str(date(2025, m, 15)) for m in range(1, 13)] + \
         ["2026-04-19", "2026-11-15", "2026-11-22", "2026-11-26"]


def test_con_el_interruptor_apagado_el_resultado_es_el_de_hoy(datos):
    """Perfil apagado = como si no existiera (reglas v9) en los índices y en cualquier otro futuro."""
    apagado, sin_perfil = _reglas(activo=False), copy.deepcopy(cargar_reglas())
    sin_perfil.pop("perfil_indices", None)
    for a, d in datos.items():
        for corte in ("2025-04-06", "2026-11-22", "2026-11-26"):
            x, y = calcular(d, corte, apagado), calcular(d, corte, sin_perfil)
            assert "perfil" not in x and {k: v for k, v in x.items() if k != "reglas"} == \
                {k: v for k, v in y.items() if k != "reglas"}, (a, corte)


def test_con_el_perfil_los_indices_solo_dan_alcista_o_neutral(datos):
    r = _reglas()
    vistos = set()
    for a in INDICES:
        for corte in CORTES:
            s = calcular(datos[a], corte, r)
            assert s["sesgo"] in ("ALCISTA", "NEUTRAL"), (a, corte)
            assert "cot" not in s["factores"] and s["perfil"]["cot"] == "aviso"
            vistos.add((s["sesgo"], s["motivo_neutral"]))
    # en esas fechas aparecen las tres situaciones: alcista, sin infravaloración y sobrevalorado
    assert {("ALCISTA", None), ("NEUTRAL", "indices_sin_valoracion_a_favor"),
            ("NEUTRAL", "el_metodo_no_vende_indices_en_corto")} <= vistos


@pytest.mark.parametrize("cot_falso", [
    {"estado": "con_evidencia", "direccion": "bajista", "vota": True, "reforzado": True, "casos": []},
    {"estado": "con_evidencia", "direccion": "alcista", "vota": True, "reforzado": True, "casos": []},
    {"estado": "conflicto", "direccion": None, "vota": False, "reforzado": False, "casos": []},
    {"estado": "sin_datos", "motivo": "cot_atrasado", "direccion": None, "vota": False, "reforzado": False, "casos": []},
])
def test_con_el_perfil_el_cot_no_cambia_el_sesgo_de_un_indice(datos, monkeypatch, cot_falso):
    r = _reglas()
    originales = {(a, c): calcular(datos[a], c, r) for a in ("NQ", "ES") for c in ("2026-04-19", "2026-11-15", "2026-11-22")}
    monkeypatch.setattr(sesgo, "_factor_cot", lambda *args, **kw: dict(cot_falso))
    for (a, c), o in originales.items():
        s = calcular(datos[a], c, r)
        assert (s["sesgo"], s["fuerza"], s["puntuacion"], s["factores"]) == \
            (o["sesgo"], o["fuerza"], o["puntuacion"], o["factores"]), (a, c)
        assert any(x.startswith("Perfil de índices: el COT es solo un aviso") for x in s["avisos"])


def test_nasdaq_el_20_de_noviembre_infravalorado_frente_a_los_bonos(datos):
    """Bernd abrió un largo en NQ el 20-nov-2026. Con el perfil, ATLAS lo ve ALCISTA esa semana por
    infravaloración frente a los bonos (sin el perfil salía NEUTRAL: el COT no daba evidencia)."""
    s = calcular(datos["NQ"], "2026-11-22", _reglas())
    assert (s["sesgo"], s["perfil"]["valoracion_decide"], s["valoracion"]["estado"]) == ("ALCISTA", "BONOS", "infravalorado")
    assert s["factores"]["valoracion"]["puntos"] == 2
    assert calcular(datos["NQ"], "2026-11-22", _reglas(activo=False))["sesgo"] == "NEUTRAL"


def test_nasdaq_el_20_de_noviembre_lo_retrasa_la_valoracion_frente_a_los_bonos(datos):
    """Ronda 5, punto 4 (diagnóstico). Con corte del 20-nov, ATLAS solo ve cierres hasta el 19-nov
    (sin mirar al futuro): BONOS en rango y NEUTRAL. La caída del propio 20-nov lleva la valoración
    frente a los bonos a infravalorado, y desde el corte del 21-nov sale ALCISTA. La estacionalidad
    (alcista) y el COT (sin evidencia) son los mismos los dos días: lo que cambia es la valoración."""
    antes, despues = (calcular(datos["NQ"], c, _reglas()) for c in ("2026-11-20", "2026-11-21"))
    assert antes["datos"]["precio_hasta"] == "2026-11-19" and despues["datos"]["precio_hasta"] == "2026-11-20"
    assert (antes["sesgo"], antes["motivo_neutral"]) == ("NEUTRAL", "indices_sin_valoracion_a_favor")
    assert antes["valoracion"]["componentes"]["BONOS"]["estado"] == "ok"
    assert -75 < antes["valoracion"]["componentes"]["BONOS"]["valor"]
    assert (despues["sesgo"], despues["valoracion"]["estado"]) == ("ALCISTA", "infravalorado")
    assert despues["valoracion"]["componentes"]["BONOS"]["valor"] <= -75
    for s in (antes, despues):
        assert s["perfil"]["valoracion_decide"] == "BONOS"
        assert s["estacionalidad"]["direccion"] == "alcista" and s["factores"]["estacionalidad"]["puntos"] == 1
        assert s["cot"]["estado"] == "sin_evidencia_valida"          # informes distintos (10 y 17-nov), los dos sin evidencia
    assert (antes["datos"]["cot_informe"], despues["datos"]["cot_informe"]) == ("2026-11-10", "2026-11-17")
    # Con TIPOS primero (propuesta P4) el NQ no habría salido ALCISTA: frente al tipo no está infravalorado.
    assert despues["valoracion"]["componentes"]["TIPOS"]["valor"] > -75


def test_el_periodo_de_valoracion_del_perfil_es_13(datos):
    r = _reglas()
    assert r["perfil_indices"]["valoracion"]["periodo_roc"] == 13
    s = calcular(datos["NQ"], "2026-11-22", r)
    assert s["perfil"]["periodo_roc"] == 13
    d = datos["NQ"]
    corte = date(2026, 11, 22)
    bonos = d.referencias["BONOS"]["datos"]
    activo = d.ohlc[d.ohlc["fecha"] < corte]
    reglas13 = {**r["valoracion"], "periodo_roc": 13}
    esperado = valoracion.valor_relativo(activo, bonos[bonos["fecha"] < corte], reglas13)["valor"]
    assert s["valoracion"]["componentes"]["BONOS"]["valor"] == esperado
    con10 = valoracion.valor_relativo(activo, bonos[bonos["fecha"] < corte], {**r["valoracion"], "periodo_roc": 10})["valor"]
    assert con10 != esperado


def test_sin_dato_de_bonos_decide_el_tipo(datos):
    d = copy.copy(datos["NQ"])
    d.referencias = {k: (dict(v, datos=None) if k == "BONOS" else v) for k, v in d.referencias.items()}
    s = calcular(d, "2026-11-22", _reglas())
    assert s["perfil"]["valoracion_decide"] == "TIPOS" and s["valoracion"]["componentes"]["BONOS"]["estado"] == "sin_datos"
    d.referencias = {k: (dict(v, datos=None) if k in ("BONOS", "TIPOS") else v) for k, v in d.referencias.items()}
    s = calcular(d, "2026-11-22", _reglas())
    assert s["valoracion"]["estado"] == "sin_datos" and s["sesgo"] == "NEUTRAL"


def test_la_estacionalidad_suma_pero_no_resta_y_sola_no_decide():
    r = _reglas()
    val = {"estado": "infravalorado", "direccion": "alcista", "vota": True, "decide": "BONOS",
           "componentes": {"BONOS": {"valor": -90.0}}, "infravalorado_frente_a": ["BONOS"]}
    en_rango = {"estado": "en_rango", "direccion": None, "vota": False, "componentes": {}}
    est = lambda d: {"estado": "valida", "direccion": d, "vota": True, "desde": "x", "hasta": "y",
                     "anios_a_favor": 11, "anios_total": 15, "media": 0.01}
    cot = {"estado": "con_evidencia", "direccion": "bajista", "vota": True, "reforzado": True, "casos": []}
    div = {"estado": "ok", "alcista": None, "bajista": None}
    p = r["perfil_indices"]
    solo_val = sesgo.combinar(cot, {"vota": False, "estado": "neutral"}, val, div, "indices", r, perfil=p)
    assert (solo_val["sesgo"], solo_val["fuerza"], solo_val["puntuacion"]) == ("ALCISTA", "debil", 2)
    con_est = sesgo.combinar(cot, est("alcista"), val, div, "indices", r, perfil=p)
    assert (con_est["sesgo"], con_est["fuerza"], con_est["puntuacion"]) == ("ALCISTA", "moderado", 3)
    contra = sesgo.combinar(cot, est("bajista"), val, div, "indices", r, perfil=p)
    assert (contra["sesgo"], contra["puntuacion"]) == ("ALCISTA", 2)
    sola = sesgo.combinar(cot, est("alcista"), en_rango, div, "indices", r, perfil=p)
    assert (sola["sesgo"], sola["motivo_neutral"]) == ("NEUTRAL", "indices_sin_valoracion_a_favor")


def test_ciclo_electoral():
    assert [fase(a) for a in (2024, 2025, 2026, 2027)] == ["presidencial", "postelectoral", "midterm", "preelectoral"]
    c = ciclo_electoral(date(2026, 11, 15), PERFIL["ciclo_electoral"])
    assert [v["nombre"] for v in c["ventanas_activas"]] == ["compra", "noviembre"] and c["direccion"] == "alcista"
    c = ciclo_electoral(date(2026, 12, 12), PERFIL["ciclo_electoral"])
    assert c["conflicto"] and c["direccion"] is None
    assert ciclo_electoral(date(2027, 11, 15), PERFIL["ciclo_electoral"])["ventanas_activas"] == []
    assert ciclo_electoral(date(2026, 10, 7), PERFIL["ciclo_electoral"])["ventanas_activas"] == []


def test_el_ciclo_electoral_solo_vota_si_se_activa(datos):
    apagado = calcular(datos["NQ"], "2026-11-15", _reglas())
    assert "ciclo_electoral" not in apagado["factores"] and apagado["ciclo_electoral"]["fase"] == "midterm"
    assert any("Ciclo electoral (midterm 2026), solo informativo" in a for a in apagado["avisos"])
    ciclo = copy.deepcopy(PERFIL["ciclo_electoral"])
    ciclo["vota"] = True
    encendido = calcular(datos["NQ"], "2026-11-15", _reglas(ciclo_electoral=ciclo))
    assert encendido["factores"].get("ciclo_electoral") == {"direccion": "alcista", "puntos": 1}
    # sin valoración a favor sigue sin haber sesgo: el ciclo, como la estacionalidad, solo suma
    assert encendido["sesgo"] == "NEUTRAL" and encendido["motivo_neutral"] == "indices_sin_valoracion_a_favor"


@pytest.mark.parametrize("ruta,valor,texto", [
    ("anclas", ["cot"], "solo admite"),
    ("grupos", ["acciones2"], "solo admite"),
    ("valoracion", {"periodo_roc": 13, "referencias": ["PLATA"]}, "lista ordenada de referencias"),
    ("valoracion", {"periodo_roc": 0, "referencias": ["BONOS"]}, "fuera de"),
    ("activo", "si", "true o false"),
])
def test_perfil_mal_escrito(ruta, valor, texto):
    r = copy.deepcopy(cargar_reglas())
    r["perfil_indices"] = copy.deepcopy(PERFIL)
    r["perfil_indices"][ruta] = valor
    with pytest.raises(ReglasNoValidas, match=texto):
        validar_reglas(r)
