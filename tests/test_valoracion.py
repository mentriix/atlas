"""Valoración ROC(10) min-max: recálculo a mano con precios reales (oro, EUR, S&P 500)."""
import copy
from datetime import date, timedelta

import pandas as pd
import pytest

from atlas.calculo.valoracion import analizar, valor_relativo
from atlas.config import cargar_reglas

from .conftest import precios_fixture

R = cargar_reglas()["valoracion"]
R100 = {**R, "barras_normalizacion": 100}          # ventana del indicador original (auditoría)
CORTE = date(2026, 11, 26)


@pytest.fixture(scope="module")
def series():
    return {n: precios_fixture(n) for n in ("GC", "EUR_FUT", "ES_FUT", "DXY", "ZB", "DGS10")}


def _a_mano(activo: pd.DataFrame, referencia: pd.DataFrame, barras: int, invertir: bool = False) -> float:
    """ROC(10) del activo menos (o más, si la referencia va invertida) ROC(10) de la referencia;
    min-max de las últimas `barras` a -100..+100. Aritmética con listas, sin usar el motor."""
    a = dict(zip(activo.fecha, activo.cierre))
    r = dict(zip(referencia.fecha, referencia.cierre))
    fechas = sorted(f for f in a if f in r and f < CORTE)
    dif = []
    for i in range(10, len(fechas)):
        roc_a = (a[fechas[i]] / a[fechas[i - 10]] - 1) * 100
        roc_r = (r[fechas[i]] / r[fechas[i - 10]] - 1) * 100
        dif.append(roc_a + roc_r if invertir else roc_a - roc_r)
    ult = dif[-barras:]
    return 200 * (ult[-1] - min(ult)) / (max(ult) - min(ult)) - 100


def _recortar(df):
    return df[df.fecha < CORTE]


# ---------------------------------------------------------------- recálculo a mano
# Valores de la auditoría del 2026-11-26, calculados entonces con 100 barras sobre los mismos precios
@pytest.mark.parametrize("activo,referencia,auditado", [
    ("GC", "DXY", -78.64), ("GC", "ZB", -100.0),
    ("EUR_FUT", "DXY", -16.23), ("EUR_FUT", "GC", 85.81), ("EUR_FUT", "ZB", -49.84),
])
def test_regresion_de_la_auditoria_con_100_barras(series, activo, referencia, auditado):
    comp = valor_relativo(_recortar(series[activo]), _recortar(series[referencia]), R100)
    assert comp["estado"] == "ok" and comp["fecha"] == "2026-11-25"
    assert comp["valor"] == pytest.approx(_a_mano(series[activo], series[referencia], 100), abs=0.01)
    assert comp["valor"] == pytest.approx(auditado, abs=0.01)


@pytest.mark.parametrize("activo,referencia,invertir", [
    ("GC", "DXY", False), ("GC", "ZB", False), ("GC", "DGS10", True),
    ("EUR_FUT", "DXY", False), ("EUR_FUT", "GC", False), ("EUR_FUT", "ZB", False), ("EUR_FUT", "DGS10", True),
    ("ES_FUT", "DXY", False), ("ES_FUT", "DGS10", True),
])
def test_valoracion_recalculada_a_mano_con_las_reglas_actuales(series, activo, referencia, invertir):
    """250 barras (regla actual) y referencia invertida para el tipo a 10 años."""
    assert R["barras_normalizacion"] == 250
    comp = valor_relativo(_recortar(series[activo]), _recortar(series[referencia]), R, invertir=invertir)
    assert comp["estado"] == "ok"
    assert comp["valor"] == pytest.approx(_a_mano(series[activo], series[referencia], 250, invertir), abs=0.01)
    assert -100 <= comp["valor"] <= 100


def test_la_ventana_larga_hace_el_extremo_mas_raro(series):
    """Con 250 barras el valor está en un extremo (|valor| >= 75) menos veces que con 100."""
    gc, dxy = series["GC"], series["DXY"]
    cortes = [date(2026, 11, 26) - timedelta(days=7 * k) for k in range(150)]

    def extremos(reglas):
        n = 0
        for c in cortes:
            v = valor_relativo(gc[gc.fecha < c], dxy[dxy.fecha < c], reglas)["valor"]
            n += abs(v) >= 75
        return n
    assert extremos(R) < extremos(R100)


# ---------------------------------------------------------------- referencia invertida (tipo a 10 años)
def test_tipos_invertido_no_se_anula_con_los_bonos(series):
    """El tipo sube cuando el bono baja. Sin invertir, «barato frente al bono» y «barato frente al
    tipo» tirarían en sentidos opuestos; invertido, van en el mismo sentido."""
    gc = _recortar(series["GC"])
    bono = valor_relativo(gc, _recortar(series["ZB"]), R)["valor"]
    tipo_invertido = valor_relativo(gc, _recortar(series["DGS10"]), R, invertir=True)["valor"]
    tipo_directo = valor_relativo(gc, _recortar(series["DGS10"]), R, invertir=False)["valor"]
    assert bono <= -75 and tipo_invertido <= -75          # los dos dicen «infravalorado»
    assert tipo_directo > tipo_invertido                  # sin invertir no lo diría
    # semana a semana, el tipo invertido se parece mucho más al bono que el tipo directo
    cortes = [CORTE - timedelta(days=7 * k) for k in range(120)]
    b, ti, td = [], [], []
    for c in cortes:
        g = series["GC"][series["GC"].fecha < c]
        b.append(valor_relativo(g, series["ZB"][series["ZB"].fecha < c], R)["valor"])
        ti.append(valor_relativo(g, series["DGS10"][series["DGS10"].fecha < c], R, invertir=True)["valor"])
        td.append(valor_relativo(g, series["DGS10"][series["DGS10"].fecha < c], R, invertir=False)["valor"])
    corr = pd.DataFrame({"b": b, "ti": ti, "td": td}).corr()
    assert corr.loc["b", "ti"] > 0.6 > corr.loc["b", "td"]


def test_las_reglas_por_defecto_hacen_votar_a_tipos_invertido():
    assert R["referencias"]["TIPOS"] == {"vota": True, "invertir": True}
    assert R["min_referencias"] == 2


# ---------------------------------------------------------------- combinación de referencias
def _referencias(series):
    return {
        "DXY": {"nombre": "DXY", "datos": series["DXY"], "activo_propio": "DXY"},
        "ORO": {"nombre": "Oro", "datos": series["GC"], "activo_propio": "GC"},
        "BONOS": {"nombre": "ZB", "datos": series["ZB"], "activo_propio": "ZB"},
        "TIPOS": {"nombre": "DGS10", "datos": series["DGS10"], "activo_propio": None},
    }


def test_oro_infravalorado_frente_a_tres_referencias(series):
    v = analizar("GC", series["GC"], _referencias(series), CORTE, R)
    c = v["componentes"]
    assert c["ORO"]["estado"] == "no_aplica"                     # el oro no se compara consigo mismo
    assert sorted(v["infravalorado_frente_a"]) == ["BONOS", "DXY", "TIPOS"] and v["sobrevalorado_frente_a"] == []
    assert v["estado"] == "infravalorado" and v["direccion"] == "alcista" and v["vota"] is True
    assert c["TIPOS"]["invertida"] is True and c["TIPOS"]["vota"] is True
    assert c["TIPOS"]["valor"] == pytest.approx(_a_mano(series["GC"], series["DGS10"], 250, invertir=True), abs=0.01)


def test_hacen_falta_dos_referencias(series):
    """EUR el 26-nov-2026: ninguna referencia en extremo con 250 barras -> en rango, no vota.
    Y una sola referencia en extremo tampoco basta."""
    v = analizar("EUR", series["EUR_FUT"], _referencias(series), CORTE, R)
    assert set(v["componentes"]) == {"DXY", "ORO", "BONOS", "TIPOS"}
    assert all(c["estado"] == "ok" for c in v["componentes"].values())
    assert v["estado"] == "en_rango" and v["vota"] is False and v["direccion"] is None
    # con la ventana de 100 barras el EUR sale sobrevalorado frente al oro (+85,81), pero es UNA referencia
    con_100 = analizar("EUR", series["EUR_FUT"], _referencias(series), CORTE, R100)
    assert con_100["sobrevalorado_frente_a"] == ["ORO"] and con_100["estado"] == "en_rango" and con_100["vota"] is False
    una_basta = analizar("EUR", series["EUR_FUT"], _referencias(series), CORTE, {**R100, "min_referencias": 1})
    assert una_basta["estado"] == "sobrevalorado" and una_basta["direccion"] == "bajista"


def test_sp500_infravalorado_frente_a_dos_referencias(series):
    v = analizar("ES", series["ES_FUT"], _referencias(series), CORTE, R)
    assert sorted(v["infravalorado_frente_a"]) == ["BONOS", "DXY"] and v["estado"] == "infravalorado"
    assert v["componentes"]["TIPOS"]["lectura"] == "en_rango"


def test_conflicto_entre_referencias_no_vota(series):
    reglas = {**R, "infravalorado": -10, "sobrevalorado": 10}     # umbrales forzados para provocarlo
    v = analizar("EUR", series["EUR_FUT"], _referencias(series), CORTE, reglas)
    assert v["infravalorado_frente_a"] and v["sobrevalorado_frente_a"]
    assert v["estado"] == "conflicto" and v["vota"] is False and v["direccion"] is None


def test_referencia_que_no_vota_no_cuenta(series):
    reglas = copy.deepcopy(R)
    reglas["referencias"]["TIPOS"] = {"vota": False, "invertir": True}
    reglas["referencias"]["BONOS"] = {"vota": False}
    v = analizar("GC", series["GC"], _referencias(series), CORTE, reglas)
    assert v["infravalorado_frente_a"] == ["DXY"] and v["estado"] == "en_rango"       # solo queda una que vota
    assert v["componentes"]["TIPOS"]["lectura"] == "infravalorado" and v["componentes"]["TIPOS"]["vota"] is False


# ---------------------------------------------------------------- datos
def test_sin_look_ahead(series):
    """El valor en un corte pasado no cambia aunque existan barras posteriores."""
    corte = date(2025, 6, 2)
    con = analizar("GC", series["GC"], _referencias(series), corte, R)
    recortadas = {k: v[v.fecha < corte] for k, v in series.items()}
    sin = analizar("GC", recortadas["GC"], _referencias(recortadas), corte, R)
    assert con == sin and con["precio_hasta"] < "2025-06-02"


def test_referencia_atrasada_o_ausente_es_sin_datos(series):
    vieja = series["DXY"][series["DXY"].fecha < CORTE - timedelta(days=30)]
    comp = valor_relativo(_recortar(series["GC"]), vieja, R)
    assert comp["estado"] == "sin_datos" and comp["motivo"] == "referencia_atrasada" and comp["valor"] is None
    refs = _referencias(series)
    refs["DXY"]["datos"] = None
    v = analizar("GC", series["GC"], refs, CORTE, R)
    assert v["componentes"]["DXY"]["estado"] == "sin_datos" and v["componentes"]["DXY"]["valor"] is None
    assert sorted(v["infravalorado_frente_a"]) == ["BONOS", "TIPOS"]     # sigue con lo que sí hay, sin inventar


def test_pocas_barras_es_sin_datos(series):
    corto = series["GC"].tail(200)                                # hacen falta 260 barras comunes
    assert valor_relativo(corto, series["DXY"], R)["motivo"] == "barras_insuficientes"
