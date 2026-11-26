"""Índice COT: contraste con instantáneas oficiales y recálculo a mano (oro, EUR, ES)."""
import gzip
import json
from datetime import datetime, timezone

import pandas as pd
import pytest

from atlas.calculo.cot_indice import lectura_actual, tabla_indices
from atlas.config import cargar_reglas
from atlas.datos.cot import CAMPOS_SOCRATA, a_fecha, normalizar

from .conftest import FIXTURES, cot_combinado, cot_combinado_df

REGLAS = cargar_reglas()
GRUPO = {"Commercial": "commercials", "Non-Commercial": "fondos", "Non-Reportable": "minoristas"}
VENTANA = {"6M": "6M", "1Y": "1A", "2Y": "2A", "3Y": "3A", "MAX": "MAX"}
EXTREMO = {"LONG_EXTREME": "largo", "SHORT_EXTREME": "corto", "NONE": None}


@pytest.mark.parametrize("id_", ["RTY", "YM", "NQ", "ES", "NG", "RB", "EUR", "JPY", "GC", "CL", "ZC"])
def test_regresion_aritmetica_frente_al_motor_auditado(id_):
    """11 mercados x 3 grupos x 5 ventanas: índice, mínimo, máximo, nº de informes y extremo
    coinciden con lo que calculaba el motor auditado sobre las mismas filas.
    (Filas del informe COMBINADO: es una regresión de la aritmética, no un contraste de datos.)"""
    esperado = cot_combinado(id_)["expected"]
    df = a_fecha(cot_combinado_df(id_), datetime(2026, 9, 29, tzinfo=timezone.utc))
    lectura = lectura_actual(df, REGLAS["cot"])
    for grupo_cftc, valores in esperado.items():
        g = lectura["grupos"][GRUPO[grupo_cftc]]
        assert (g["largos"], g["cortos"], g["neto"]) == (valores["long"], valores["short"], valores["net"])
        assert g["cambio_neto"] == valores["delta"]
        for w_cftc, e in valores["windows"].items():
            w = g["ventanas"][VENTANA[w_cftc]]
            if e["index"] is None:
                assert w["indice"] is None
            else:
                assert w["indice"] == pytest.approx(e["index"], abs=0.05)
            assert (w["minimo"], w["maximo"], w["n"]) == (e["minimum"], e["maximum"], e["n"])
            assert w["extremo"] == EXTREMO[e["extreme"]]


def _cot_17nov(id_):
    crudo = json.load(gzip.open(FIXTURES / "cot-2026-11-17" / f"{id_}.json.gz", "rt", encoding="utf8"))
    return crudo, normalizar(pd.DataFrame(crudo["raw"]).rename(columns=CAMPOS_SOCRATA))


# Valores de la auditoría del 2026-11-26 (recalculados entonces de forma independiente
# desde la API de la CFTC). Orden: 6M, 1A, 2A, 3A, MAX.
AUDITORIA = {
    "GC": {"netos": {"commercials": -193750, "fondos": 166132, "minoristas": 27618},
           "commercials": [91.5, 92.8, 94.4, 78.2, 40.2], "minoristas": [24.9, 16.3, 46.7, 46.7, 62.0],
           "fondos": [13.3, 12.2, 8.0, 19.0, 57.6]},
    "EUR": {"netos": {"commercials": 109292, "fondos": -142710, "minoristas": 33418},
            "commercials": [92.0, 95.7, 95.7, 95.7, 69.5], "minoristas": [82.8, 36.9, 45.1, 45.1, 68.6],
            "fondos": [7.3, 4.5, 4.5, 4.5, 19.1]},
    "ES": {"netos": {"commercials": -33512, "fondos": -93966, "minoristas": 127478},
           "commercials": [43.1, 43.1, 52.4, 50.5, 50.6], "minoristas": [85.2, 85.2, 76.1, 76.1, 59.0],
           "fondos": [54.6, 54.6, 42.9, 41.3, 41.0]},
}
CAMPOS = {"commercials": ("comm_positions_long_all", "comm_positions_short_all"),
          "fondos": ("noncomm_positions_long_all", "noncomm_positions_short_all"),
          "minoristas": ("nonrept_positions_long_all", "nonrept_positions_short_all")}


@pytest.mark.parametrize("id_", ["GC", "EUR", "ES"])
def test_indice_recalculado_a_mano(id_):
    """Recalcula el índice con aritmética simple sobre las filas literales de la CFTC
    (sin usar el motor) y lo compara con el motor y con los valores de la auditoría."""
    crudo, df = _cot_17nov(id_)
    lectura = lectura_actual(df, REGLAS["cot"])
    assert lectura["informe"] == "2026-11-17" and lectura["publicado"] == "2026-11-20"
    filas = sorted(crudo["raw"], key=lambda f: f["report_date_as_yyyy_mm_dd"])
    for grupo, (largo, corto) in CAMPOS.items():
        netos = [int(f[largo]) - int(f[corto]) for f in filas]
        assert lectura["grupos"][grupo]["neto"] == netos[-1] == AUDITORIA[id_]["netos"][grupo]
        for (ventana, n), auditado in zip([("6M", 26), ("1A", 52), ("2A", 104), ("3A", 156), ("MAX", None)],
                                          AUDITORIA[id_][grupo]):
            tramo = netos if n is None else netos[-n:]
            a_mano = (netos[-1] - min(tramo)) / (max(tramo) - min(tramo)) * 100
            motor = lectura["grupos"][grupo]["ventanas"][ventana]
            assert motor["indice"] == pytest.approx(a_mano, abs=0.05)
            assert motor["indice"] == pytest.approx(auditado, abs=0.051)
            assert motor["n"] == len(tramo)


def test_ventanas_en_extremo_se_cuentan_sobre_las_cinco():
    _, df = _cot_17nov("GC")
    g = lectura_actual(df, REGLAS["cot"])["grupos"]
    assert g["commercials"]["ventanas_en_extremo"] == {"largo": 3, "corto": 0, "de": 5}
    assert g["fondos"]["ventanas_en_extremo"] == {"largo": 0, "corto": 4, "de": 5}
    assert g["minoristas"]["ventanas_en_extremo"] == {"largo": 0, "corto": 1, "de": 5}
    _, eur = _cot_17nov("EUR")
    assert lectura_actual(eur, REGLAS["cot"])["grupos"]["commercials"]["ventanas_en_extremo"]["largo"] == 4


def test_el_indice_historico_es_causal():
    """El índice de un informe pasado no cambia al añadir informes posteriores."""
    _, df = _cot_17nov("GC")
    completa = tabla_indices(df, REGLAS["cot"])
    for corte in (1500, 1800, 1900):
        parcial = tabla_indices(df.iloc[:corte], REGLAS["cot"])
        for col in ("commercials|6M", "minoristas|3A", "fondos|MAX"):
            a, b = parcial[col].iloc[-1], completa[col].iloc[corte - 1]
            assert a == pytest.approx(b, nan_ok=True)


def test_muestra_insuficiente_no_da_indice():
    """Umbral del 80 %: la ventana de 1 año necesita 42 informes; con 41 no hay índice."""
    _, df = _cot_17nov("GC")
    semanal = df[df.fecha_informe >= __import__("datetime").date(2020, 1, 1)].reset_index(drop=True)
    con_41 = lectura_actual(semanal.iloc[:41], REGLAS["cot"])["grupos"]["commercials"]["ventanas"]
    con_42 = lectura_actual(semanal.iloc[:42], REGLAS["cot"])["grupos"]["commercials"]["ventanas"]
    assert con_41["1A"]["estado"] == "sin_datos" and con_41["1A"]["indice"] is None and con_41["1A"]["extremo"] is None
    assert con_42["1A"]["estado"] == "ok" and con_42["1A"]["indice"] is not None
    assert con_41["6M"]["estado"] == "ok" and con_42["MAX"]["estado"] == "sin_datos"   # MAX pide 125


def test_la_ventana_tiene_exactamente_n_informes_tambien_en_informes_de_lunes():
    """Un informe adelantado a lunes por un festivo no mete un informe de más en la ventana."""
    from datetime import date
    from atlas.calculo.cot_indice import indice_historico, netos
    _, df = _cot_17nov("GC")
    nt = netos(df)
    desde = df.fecha_informe >= date(2010, 1, 1)
    lunes = [f for f in df.fecha_informe[desde] if f.weekday() == 0]
    assert len(lunes) >= 5                                   # 2012-12-24, 2018-12-31, 2023-07-03...
    for semanas in (26, 52, 104, 156):
        n = indice_historico(df.fecha_informe, nt["commercials"], semanas, REGLAS["cot"])["n"]
        assert set(n[desde.to_numpy()]) == {float(semanas)}, semanas
    # y el valor coincide con «los últimos 26 informes» en un informe de lunes
    i = df.index[df.fecha_informe == date(2023, 7, 3)][0]
    tramo = nt["commercials"].iloc[i - 25:i + 1]
    a_mano = (tramo.iloc[-1] - tramo.min()) / (tramo.max() - tramo.min()) * 100
    motor = indice_historico(df.fecha_informe, nt["commercials"], 26, REGLAS["cot"])["indice"].iloc[i]
    assert motor == pytest.approx(a_mano)
