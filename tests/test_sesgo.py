"""Sesgo final: reglas de combinación, sin look-ahead de extremo a extremo y divergencias."""
import copy
import gzip
import json
from datetime import date, datetime, timedelta, timezone

import pandas as pd
import pytest

from atlas.calculo import divergencias
from atlas.calculo.cot_casos import construir_casos
from atlas.calculo.cot_indice import tabla_indices
from atlas.config import cargar_catalogo, cargar_reglas
from atlas.datos.cot import CAMPOS_SOCRATA, a_fecha, normalizar
from atlas.sesgo import DatosActivo, _invertir_salida, calcular, combinar

from .conftest import FIXTURES, precios_fixture

REGLAS = cargar_reglas()
# Copia que permite el sesgo bajista sin exigirle más que al alcista (desde la v10, igual que las
# reglas registradas) y copia con el bajista desactivado (como en la v9), para probar el interruptor.
CON_BAJISTA = copy.deepcopy(REGLAS)
CON_BAJISTA["sesgo"]["bajista"] = {"permitido": True, "minimo_para_sesgo": CON_BAJISTA["sesgo"]["minimo_para_sesgo"]}
SIN_BAJISTA = copy.deepcopy(REGLAS)
SIN_BAJISTA["sesgo"]["bajista"] = {"permitido": False, "minimo_para_sesgo": 4}
# Sin el perfil de índices (v9): los índices se calculan como cualquier futuro
SIN_PERFIL = copy.deepcopy(REGLAS)
SIN_PERFIL.get("perfil_indices", {})["activo"] = False
CAT = cargar_catalogo()
SIN_DIV = {"estado": "ok", "alcista": None, "bajista": None}


# ---------------------------------------------------------------- factores fabricados
def _caso(grupo="commercials", direccion="alcista", cuenta=True):
    return {"grupo": grupo, "ventana": "6M", "extremo": "largo", "indice": 90.0, "direccion": direccion,
            "senal_desde": "2026-11-20", "vence": "2026-12-18", "horizonte": "4s", "casos": 10, "acierto": 0.7,
            "mov_medio": 0.02, "valida": cuenta, "caducada": False, "cuenta": cuenta, "motivo": None}


def _cot(direccion=None, reforzado=False, estado=None):
    if direccion is None:
        return {"estado": estado or "sin_extremo", "direccion": None, "vota": False, "reforzado": False, "casos": []}
    casos = [_caso(direccion=direccion)] + ([_caso("minoristas", direccion)] if reforzado else [])
    return {"estado": "con_evidencia", "direccion": direccion, "vota": True, "reforzado": reforzado, "casos": casos}


def _est(direccion=None, estado="valida"):
    vota = direccion is not None and estado == "valida"
    return {"estado": estado if direccion else "neutral", "direccion": direccion, "vota": vota,
            "desde": "2026-11-26", "hasta": "2026-12-24", "anios_a_favor": 11, "anios_total": 15, "media": 0.01}


def _val(direccion=None):
    if direccion is None:
        return {"estado": "en_rango", "direccion": None, "vota": False, "componentes": {}}
    estado = "infravalorado" if direccion == "alcista" else "sobrevalorado"
    return {"estado": estado, "direccion": direccion, "vota": True,
            "componentes": {"DXY": {"valor": -80.0 if direccion == "alcista" else 80.0}},
            "infravalorado_frente_a": ["DXY"] if direccion == "alcista" else [],
            "sobrevalorado_frente_a": ["DXY"] if direccion == "bajista" else []}


def _comb(cot, est, val, grupo="metales", div=SIN_DIV, reglas=REGLAS):
    return combinar(cot, est, val, div, grupo, reglas)


def test_la_estacionalidad_nunca_decide_sola():
    r = _comb(_cot(), _est("alcista"), _val())
    assert r["sesgo"] == "NEUTRAL" and r["motivo_neutral"] == "la_estacionalidad_nunca_decide_sola"
    assert r["fuerza"] is None


def test_sin_ninguna_evidencia_es_neutral():
    r = _comb(_cot(), _est(), _val())
    assert r["sesgo"] == "NEUTRAL" and r["motivo_neutral"] == "sin_evidencia" and r["puntuacion"] == 0


@pytest.mark.parametrize("cot,est,val,sesgo,fuerza,puntos", [
    (_cot("alcista"), _est(), _val(), "ALCISTA", "debil", 2),
    (_cot("alcista"), _est("alcista"), _val(), "ALCISTA", "moderado", 3),
    (_cot("alcista"), _est(), _val("alcista"), "ALCISTA", "moderado", 3),
    (_cot("alcista"), _est("alcista"), _val("alcista"), "ALCISTA", "fuerte", 4),
    (_cot("alcista", reforzado=True), _est("alcista"), _val("alcista"), "ALCISTA", "fuerte", 5),
    (_cot("bajista"), _est("bajista"), _val(), "BAJISTA", "moderado", -3),
    (_cot(), _est("alcista"), _val("alcista"), "NEUTRAL", None, 2),   # sin COT no hay sesgo
    (_cot(), _est(), _val("alcista"), "NEUTRAL", None, 1),
    (_cot("alcista"), _est("bajista"), _val(), "NEUTRAL", None, 1),   # estacionalidad en contra
])
def test_tabla_de_combinaciones(cot, est, val, sesgo, fuerza, puntos):
    r = _comb(cot, est, val, reglas=CON_BAJISTA)
    assert (r["sesgo"], r["fuerza"], r["puntuacion"]) == (sesgo, fuerza, puntos)
    if sesgo != "BAJISTA":            # con las reglas registradas solo cambia el bajista
        r = _comb(cot, est, val)
        assert (r["sesgo"], r["fuerza"], r["puntuacion"]) == (sesgo, fuerza, puntos)


def test_con_las_reglas_registradas_el_bajista_tiene_la_misma_barra_que_el_alcista():
    """Ronda 4, punto 4 (decisión de Dan): el bajista vuelve, con el mismo mínimo que el alcista."""
    assert REGLAS["sesgo"]["bajista"] == {"permitido": True, "minimo_para_sesgo": REGLAS["sesgo"]["minimo_para_sesgo"]}
    assert (_comb(_cot("bajista"), _est(), _val())["sesgo"], _comb(_cot("alcista"), _est(), _val())["sesgo"]) == \
        ("BAJISTA", "ALCISTA")


def test_con_el_bajista_desactivado_queda_neutral_con_sus_evidencias():
    """El interruptor de la tercera ronda sigue funcionando (`permitido: false`)."""
    for factores in ((_cot("bajista"), _est(), _val()),
                     (_cot("bajista", reforzado=True), _est("bajista"), _val("bajista"))):
        r = _comb(*factores, reglas=SIN_BAJISTA)
        assert (r["sesgo"], r["fuerza"], r["motivo_neutral"]) == ("NEUTRAL", None, "sesgo_bajista_desactivado")
        assert r["sesgo_sin_restriccion"] == "BAJISTA" and r["puntuacion"] < 0
        assert r["evidencias_respecto_a"] == "bajista" and r["evidencias_a_favor"]
    assert _comb(_cot("alcista"), _est(), _val(), reglas=SIN_BAJISTA)["sesgo"] == "ALCISTA"


def test_bajista_desactivado_en_un_par_que_va_al_reves_que_su_futuro():
    """USDJPY alcista = futuro del yen bajista: también queda NEUTRAL, y lo que habría salido se da ya invertido."""
    salida = dict(_comb(_cot("bajista"), _est(), _val(), reglas=SIN_BAJISTA))
    _invertir_salida(salida, "USDJPY", "6J")
    assert (salida["sesgo"], salida["sesgo_del_futuro"], salida["sesgo_sin_restriccion"]) == ("NEUTRAL", "NEUTRAL", "ALCISTA")
    assert salida["puntuacion"] == 2 and salida["evidencias_respecto_a"] == "alcista"
    # con las reglas registradas (bajista permitido), el par sale ALCISTA
    salida = dict(_comb(_cot("bajista"), _est(), _val()))
    _invertir_salida(salida, "USDJPY", "6J")
    assert (salida["sesgo"], salida["sesgo_del_futuro"]) == ("ALCISTA", "BAJISTA")
    # el sentido contrario (futuro alcista = par bajista) sigue permitido
    salida = dict(_comb(_cot("alcista"), _est(), _val(), reglas=SIN_BAJISTA))
    _invertir_salida(salida, "USDJPY", "6J")
    assert (salida["sesgo"], salida["sesgo_del_futuro"]) == ("BAJISTA", "ALCISTA")


def test_sin_evidencia_cot_no_hay_sesgo_aunque_coincidan_valoracion_y_estacionalidad():
    """Regla principal: solo el COT puede sostener un sesgo."""
    r = _comb(_cot(), _est("alcista"), _val("alcista"))
    assert (r["sesgo"], r["fuerza"], r["motivo_neutral"]) == ("NEUTRAL", None, "sin_evidencia_cot")
    assert set(r["factores"]) == {"valoracion", "estacionalidad"} and r["puntuacion"] == 2
    # las evidencias siguen listadas, clasificadas respecto a la dirección que apuntan
    assert r["evidencias_respecto_a"] == "alcista" and len(r["evidencias_a_favor"]) == 2
    solo_valoracion = _comb(_cot(), _est(), _val("bajista"))
    assert solo_valoracion["sesgo"] == "NEUTRAL" and solo_valoracion["motivo_neutral"] == "sin_evidencia_cot"
    # con extremo COT pero sin estadística válida tampoco
    sin_valida = {"estado": "sin_evidencia_valida", "direccion": None, "vota": False, "reforzado": False,
                  "casos": [_caso(cuenta=False)]}
    assert _comb(sin_valida, _est("alcista"), _val("alcista"))["sesgo"] == "NEUTRAL"


def test_modo_permisivo_con_valoracion_como_ancla():
    reglas = copy.deepcopy(REGLAS)
    reglas["sesgo"]["anclas"] = ["cot", "valoracion"]
    r = _comb(_cot(), _est("alcista"), _val("alcista"), reglas=reglas)
    assert (r["sesgo"], r["fuerza"], r["puntuacion"]) == ("ALCISTA", "debil", 2)
    sola = _comb(_cot(), _est("alcista"), _val(), reglas=reglas)
    assert sola["sesgo"] == "NEUTRAL" and sola["motivo_neutral"] == "la_estacionalidad_nunca_decide_sola"


def test_cot_reforzado_contra_valoracion():
    """COT reforzado (3) con valoración en contra (-1): NEUTRAL por contradicción; si la regla se
    desactiva, la valoración solo resta y queda ALCISTA débil."""
    reglas = copy.deepcopy(REGLAS)
    r = _comb(_cot("alcista", reforzado=True), _est(), _val("bajista"), reglas=reglas)
    assert r["sesgo"] == "NEUTRAL" and r["motivo_neutral"] == "cot_y_valoracion_se_contradicen"
    reglas["sesgo"]["cot_contra_valoracion_neutral"] = False
    r = _comb(_cot("alcista", reforzado=True), _est(), _val("bajista"), reglas=reglas)
    assert (r["sesgo"], r["fuerza"], r["puntuacion"]) == ("ALCISTA", "debil", 2)


def test_cot_y_valoracion_enfrentados_es_neutral():
    r = _comb(_cot("alcista", reforzado=True), _est("alcista"), _val("bajista"))
    assert r["sesgo"] == "NEUTRAL" and r["motivo_neutral"] == "cot_y_valoracion_se_contradicen"
    assert [e["factor"] for e in r["evidencias_en_contra"]] == ["valoracion"]
    assert {e["factor"] for e in r["evidencias_a_favor"]} == {"cot", "estacionalidad"}


def test_indices_nunca_bajistas():
    bajista = (_cot("bajista"), _est("bajista"), _val("bajista"))
    en_indices = _comb(*bajista, grupo="indices")
    assert en_indices["sesgo"] == "NEUTRAL" and en_indices["sesgo_sin_restriccion"] == "BAJISTA"
    assert en_indices["motivo_neutral"] == "el_metodo_no_vende_indices_en_corto" and en_indices["fuerza"] is None
    assert _comb(*bajista, grupo="metales", reglas=CON_BAJISTA)["sesgo"] == "BAJISTA"
    assert _comb(*bajista, grupo="indices", reglas=CON_BAJISTA)["motivo_neutral"] == "el_metodo_no_vende_indices_en_corto"
    assert _comb(_cot("alcista"), _est("alcista"), _val(), grupo="indices")["sesgo"] == "ALCISTA"


def test_regla_del_sesgo_bajista():
    """`sesgo.bajista`: se puede desactivar o exigirle más puntos que al alcista."""
    bajista_debil = (_cot("bajista"), _est(), _val())                      # -2
    bajista_moderado = (_cot("bajista"), _est("bajista"), _val())          # -3
    reglas = copy.deepcopy(REGLAS)
    reglas["sesgo"]["bajista"] = {"permitido": True, "minimo_para_sesgo": 3}
    r = _comb(*bajista_debil, reglas=reglas)
    assert (r["sesgo"], r["motivo_neutral"], r["sesgo_sin_restriccion"]) == ("NEUTRAL", "bajista_exige_mas_evidencia", "BAJISTA")
    assert r["puntuacion"] == -2 and r["fuerza"] is None
    assert _comb(*bajista_moderado, reglas=reglas)["sesgo"] == "BAJISTA"
    assert _comb(_cot("alcista"), _est(), _val(), reglas=reglas)["sesgo"] == "ALCISTA"     # al alcista no le afecta
    reglas["sesgo"]["bajista"] = {"permitido": False, "minimo_para_sesgo": 2}
    for factores in (bajista_debil, bajista_moderado, (_cot("bajista", reforzado=True), _est("bajista"), _val("bajista"))):
        r = _comb(*factores, reglas=reglas)
        assert (r["sesgo"], r["motivo_neutral"], r["sesgo_sin_restriccion"]) == ("NEUTRAL", "sesgo_bajista_desactivado", "BAJISTA")
        assert r["evidencias_respecto_a"] == "bajista" and r["evidencias_a_favor"]       # las evidencias siguen a la vista
    assert _comb(_cot("alcista"), _est(), _val(), reglas=reglas)["sesgo"] == "ALCISTA"
    # en índices manda la regla propia de los índices
    assert _comb(*bajista_moderado, grupo="indices", reglas=reglas)["motivo_neutral"] == "el_metodo_no_vende_indices_en_corto"


def test_estacionalidad_fragil_no_vota_y_avisa():
    r = _comb(_cot("alcista"), _est("alcista", estado="fragil"), _val())
    assert r["puntuacion"] == 2 and "estacionalidad" not in r["factores"]
    assert any("fragil" in a for a in r["avisos"])


def test_extremo_sin_estadistica_valida_no_cuenta_y_avisa():
    cot = {"estado": "sin_evidencia_valida", "direccion": None, "vota": False, "reforzado": False,
           "casos": [_caso(cuenta=False)]}
    r = _comb(cot, _est("alcista"), _val())
    assert r["sesgo"] == "NEUTRAL" and not r["evidencias_a_favor"][0]["factor"] == "cot"
    assert any("ninguna estadística pasa los filtros" in a for a in r["avisos"])


def test_divergencia_en_contra_es_aviso_y_no_cancela():
    div = {"estado": "ok", "alcista": None,
           "bajista": {"estado": "vigente", "giro_1": {"fecha": "2026-08-13"}, "giro_2": {"fecha": "2026-10-06"}}}
    con = _comb(_cot("alcista"), _est("alcista"), _val(), div=div)
    sin = _comb(_cot("alcista"), _est("alcista"), _val())
    assert (con["sesgo"], con["fuerza"], con["puntuacion"]) == (sin["sesgo"], sin["fuerza"], sin["puntuacion"])
    assert any("Divergencia bajista" in a and "no cancela" in a for a in con["avisos"])


def test_las_reglas_se_ajustan_sin_tocar_codigo():
    reglas = copy.deepcopy(REGLAS)
    reglas["sesgo"]["minimo_para_sesgo"] = 3
    assert _comb(_cot("alcista"), _est(), _val(), reglas=reglas)["sesgo"] == "NEUTRAL"
    reglas["sesgo"]["pesos"]["cot"] = 3
    assert _comb(_cot("alcista"), _est(), _val(), reglas=reglas)["sesgo"] == "ALCISTA"
    reglas["sesgo"]["solo_alcista"] = []
    reglas["sesgo"]["bajista"] = {"permitido": False, "minimo_para_sesgo": 2}
    assert _comb(_cot("bajista"), _est("bajista"), _val(), grupo="indices", reglas=reglas)["motivo_neutral"] == "sesgo_bajista_desactivado"
    reglas["sesgo"]["bajista"] = {"permitido": True, "minimo_para_sesgo": 5}          # la puntuación es -4
    assert _comb(_cot("bajista"), _est("bajista"), _val(), grupo="indices", reglas=reglas)["motivo_neutral"] == "bajista_exige_mas_evidencia"
    reglas["sesgo"]["bajista"]["minimo_para_sesgo"] = 4
    assert _comb(_cot("bajista"), _est("bajista"), _val(), grupo="indices", reglas=reglas)["sesgo"] == "BAJISTA"


# ---------------------------------------------------------------- datos reales
def _cot_real(id_):
    crudo = json.load(gzip.open(FIXTURES / "cot-2026-11-17" / f"{id_}.json.gz", "rt", encoding="utf8"))
    return normalizar(pd.DataFrame(crudo["raw"]).rename(columns=CAMPOS_SOCRATA))


def _datos(id_, cot, ohlc, cierres, series):
    tabla = tabla_indices(cot, REGLAS["cot"])
    refs = {"DXY": {"nombre": "DXY", "datos": series["DXY"], "activo_propio": "DXY"},
            "ORO": {"nombre": "Oro", "datos": series["GC"], "activo_propio": "GC"},
            "BONOS": {"nombre": "ZB", "datos": series["ZB"], "activo_propio": "ZB"},
            "TIPOS": {"nombre": "DGS10", "datos": series["DGS10"], "activo_propio": None}}
    return DatosActivo(CAT.por_id(id_), cot, tabla, construir_casos(tabla, cierres, REGLAS), ohlc, cierres, refs)


@pytest.fixture(scope="module")
def series():
    return {n: precios_fixture(n) for n in ("GC", "DXY", "ZB", "DGS10", "ES_FUT", "GSPC")}


@pytest.fixture(scope="module")
def oro(series):
    return _datos("GC", _cot_real("GC"), series["GC"], series["GC"], series)


def test_oro_real_26_nov_2026(oro):
    r = calcular(oro, "2026-11-26", REGLAS)
    assert r["sesgo"] == "ALCISTA" and r["fuerza"] == "fuerte" and r["puntuacion"] == 4
    assert r["datos"]["cot_informe"] == "2026-11-17" and r["datos"]["cot_publicado"] == "2026-11-20"
    assert r["datos"]["precio_hasta"] == "2026-11-25"
    assert r["factores"]["cot"] == {"direccion": "alcista", "puntos": 3}        # Commercials + minoristas
    assert r["cot"]["grupos"]["commercials"]["ventanas_en_extremo"]["largo"] == 3
    assert r["estacionalidad"]["estado"] == "fragil" and "estacionalidad" not in r["factores"]
    assert r["valoracion"]["estado"] == "infravalorado"
    assert all(e["factor"] in ("cot", "valoracion") for e in r["evidencias_a_favor"])
    assert not r["evidencias_en_contra"]
    assert len(json.dumps(r, ensure_ascii=False, default=str)) < 20_000         # JSON pequeño


@pytest.mark.parametrize("fecha", ["2024-03-01", "2021-06-15", "2018-12-28", "2025-11-10"])
def test_sin_look_ahead_de_extremo_a_extremo(oro, series, fecha):
    """El sesgo de una fecha pasada es IDÉNTICO se calcule con todos los datos de hoy
    o solo con los que existían ese día (COT publicado antes y precios anteriores)."""
    corte = date.fromisoformat(fecha)
    corte_dt = datetime(corte.year, corte.month, corte.day, tzinfo=timezone.utc)
    cot_entonces = a_fecha(oro.cot, corte_dt)
    series_entonces = {k: v[v.fecha < corte] for k, v in series.items()}
    entonces = _datos("GC", cot_entonces, series_entonces["GC"], series_entonces["GC"], series_entonces)
    con_todo = calcular(oro, fecha, REGLAS)
    con_lo_de_entonces = calcular(entonces, fecha, REGLAS)
    assert con_todo == con_lo_de_entonces
    assert con_todo["datos"]["cot_publicado"] < fecha and con_todo["datos"]["precio_hasta"] < fecha
    assert con_todo["es_historico"] is True


def test_cierre_del_gobierno_el_sesgo_usa_el_ultimo_informe_publicado(oro):
    r = calcular(oro, "2025-11-10", REGLAS)
    assert r["datos"]["cot_informe"] == "2025-09-23"          # los de octubre aún no se habían publicado


def test_sp500_real_sin_cot_queda_neutral(series):
    """ES el 26-nov-2026: valoración infravalorada y estacionalidad alcista válida, pero ninguna
    estadística COT válida -> NEUTRAL (antes salía ALCISTA débil)."""
    es = _datos("ES", _cot_real("ES"), series["ES_FUT"], series["GSPC"], series)
    r = calcular(es, "2026-11-26", SIN_PERFIL)
    assert r["cot"]["estado"] in ("sin_evidencia_valida", "sin_extremo") and "cot" not in r["factores"]
    assert r["estacionalidad"]["vota"] is True and r["estacionalidad"]["direccion"] == "alcista"
    assert r["sesgo"] == "NEUTRAL" and r["fuerza"] is None and r["motivo_neutral"] == "sin_evidencia_cot"
    # con el perfil de índices (v10) decide la valoración frente a bonos, que ese día no está en extremo
    r = calcular(es, "2026-11-26", REGLAS)
    assert r["sesgo"] == "NEUTRAL" and r["motivo_neutral"] == "indices_sin_valoracion_a_favor"


def test_sin_datos_no_se_inventa_nada(series):
    vacio = DatosActivo(CAT.por_id("GC"), None, None, None, None, None,
                        {k: {"nombre": k, "datos": None, "activo_propio": None} for k in ("DXY", "ORO", "BONOS", "TIPOS")})
    r = calcular(vacio, "2026-11-26", REGLAS)
    assert r["sesgo"] == "NEUTRAL" and r["motivo_neutral"] == "sin_evidencia" and r["puntuacion"] == 0
    assert r["cot"]["estado"] == r["estacionalidad"]["estado"] == r["valoracion"]["estado"] == "sin_datos"
    assert r["datos"]["cot_informe"] is None and r["datos"]["precio_hasta"] is None
    assert sum("Sin datos" in a for a in r["avisos"]) == 3


def test_par_invertido_da_la_vuelta_al_sesgo(oro):
    normal = calcular(oro, "2026-11-26", REGLAS)
    invertido = calcular(oro, "2026-11-26", REGLAS, solicitado="USDXAU", invertido=True)
    assert normal["sesgo"] == "ALCISTA" and invertido["sesgo"] == "BAJISTA"
    assert invertido["sesgo_del_futuro"] == "ALCISTA" and "par_invertido" in invertido


# ---------------------------------------------------------------- divergencias
RD = REGLAS["divergencias"]


def _ohlc_con_minimos(minimos: dict[date, float], inicio=date(2026, 1, 5), dias=160) -> pd.DataFrame:
    fechas = [d.date() for d in pd.bdate_range(inicio, periods=dias)]
    filas = []
    for f in fechas:
        bajo = 100.0
        for fm, pm in minimos.items():
            lejos = abs((f - fm).days)
            bajo = min(bajo, pm + lejos * 0.5)
        filas.append({"fecha": f, "apertura": bajo + 1, "maximo": bajo + 2, "minimo": bajo, "cierre": bajo + 1})
    return pd.DataFrame(filas)


def _cot_fondos(netos: dict[date, float], inicio=date(2026, 1, 6), semanas=40) -> pd.DataFrame:
    fechas = [inicio + timedelta(weeks=i) for i in range(semanas)]
    def neto(f):
        cerca = min(netos, key=lambda k: abs((k - f).days))
        return netos[cerca] if abs((cerca - f).days) <= 3 else 50_000.0
    return pd.DataFrame({"fecha_informe": fechas, "nocomm_largo": [100_000 + neto(f) for f in fechas],
                         "nocomm_corto": [100_000.0] * semanas})


def test_divergencia_alcista_minimo_mas_bajo_y_fondos_mas_altos():
    g1, g2 = date(2026, 3, 10), date(2026, 5, 19)
    ohlc = _ohlc_con_minimos({g1: 80.0, g2: 75.0})
    cot = _cot_fondos({g1: -20_000.0, g2: 5_000.0})
    r = divergencias.analizar(ohlc, cot, date(2026, 6, 15), RD)
    d = r["alcista"]
    assert d["estado"] == "vigente" and r["bajista"] is None
    assert (d["giro_1"]["fecha"], d["giro_2"]["fecha"]) == (str(g1), str(g2))
    assert d["giro_2"]["precio"] < d["giro_1"]["precio"] and d["giro_2"]["fondos_neto"] > d["giro_1"]["fondos_neto"]
    # alineados en el tiempo: el informe de cada giro está a menos de 4 días
    for g in (d["giro_1"], d["giro_2"]):
        assert abs((date.fromisoformat(g["informe"]) - date.fromisoformat(g["fecha"])).days) <= 4


def test_sin_divergencia_si_los_fondos_tambien_hacen_minimo_mas_bajo():
    g1, g2 = date(2026, 3, 10), date(2026, 5, 19)
    r = divergencias.analizar(_ohlc_con_minimos({g1: 80.0, g2: 75.0}), _cot_fondos({g1: -20_000.0, g2: -30_000.0}),
                              date(2026, 6, 15), RD)
    assert r["alcista"] is None


def test_un_giro_no_se_conoce_hasta_que_se_confirma():
    """Sin look-ahead: el mínimo del 19-may no cuenta como giro hasta 10 sesiones después."""
    g1, g2 = date(2026, 3, 10), date(2026, 5, 19)
    ohlc, cot = _ohlc_con_minimos({g1: 80.0, g2: 75.0}), _cot_fondos({g1: -20_000.0, g2: 5_000.0})
    assert divergencias.analizar(ohlc, cot, g2 + timedelta(days=5), RD)["alcista"] is None
    assert divergencias.analizar(ohlc, cot, g2 + timedelta(days=20), RD)["alcista"] is not None


def test_divergencia_antigua_deja_de_estar_vigente():
    g1, g2 = date(2026, 3, 10), date(2026, 5, 19)
    r = divergencias.analizar(_ohlc_con_minimos({g1: 80.0, g2: 75.0}, dias=200), _cot_fondos({g1: -20_000.0, g2: 5_000.0}),
                              g2 + timedelta(days=90), RD)
    assert r["alcista"]["estado"] == "antigua"


def test_divergencia_real_del_sp500(series):
    """ES real (otoño de 2026): máximo diario más alto con los fondos más vendidos."""
    cot = _cot_real("ES")
    r = divergencias.analizar(series["ES_FUT"], cot, date(2026, 11, 26), RD)
    d = r["bajista"]
    assert d is not None and d["estado"] == "vigente"
    ohlc = series["ES_FUT"].set_index("fecha")
    for g in (d["giro_1"], d["giro_2"]):
        f = date.fromisoformat(g["fecha"])
        assert ohlc.maximo[f] == g["precio"]                       # es un máximo diario real
        vecinos = series["ES_FUT"][(series["ES_FUT"].fecha >= f - timedelta(days=14)) &
                                   (series["ES_FUT"].fecha <= f + timedelta(days=14))]
        assert g["precio"] == vecinos.maximo.max()
        fila = cot[cot.fecha_informe == date.fromisoformat(g["informe"])].iloc[0]
        assert g["fondos_neto"] == fila.nocomm_largo - fila.nocomm_corto
    assert d["giro_2"]["precio"] > d["giro_1"]["precio"] and d["giro_2"]["fondos_neto"] < d["giro_1"]["fondos_neto"]
