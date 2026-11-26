"""Capa de datos COT: normalización, anti look-ahead y contraste con la CFTC."""
from datetime import date, datetime, timezone

import numpy as np
import pandas as pd
import pytest

from atlas.config import cargar_catalogo
from atlas.datos import cot
from atlas.datos.cot import VALORES, a_fecha, normalizar

from .conftest import cot_fixture, cot_oficial

MERCADOS = ["CL", "ES", "EUR", "GC", "JPY", "NG", "NQ", "RB", "RTY", "YM", "ZC"]


@pytest.mark.parametrize("id_", MERCADOS)
def test_normalizar_conserva_los_valores_literales_de_la_cftc(id_):
    crudo = cot_oficial(id_)
    df = cot_fixture(id_)
    ultima = crudo["raw"][-1]
    fila = df.iloc[-1]
    assert str(fila.fecha_informe) == ultima["report_date_as_yyyy_mm_dd"][:10]
    assert fila.comm_largo == float(ultima["comm_positions_long_all"])
    assert fila.norep_corto == float(ultima["nonrept_positions_short_all"])
    assert fila.interes_abierto == float(ultima["open_interest_all"])
    assert df.fecha_informe.is_monotonic_increasing and not df.fecha_informe.duplicated().any()
    assert (df.disponible_utc.dt.date > df.fecha_informe).all()   # nunca disponible antes del martes


def test_sin_look_ahead_semana_normal():
    df = cot_fixture("GC")
    # informe del martes 2026-09-15, publicado el viernes 18 a las 15:30 NY (19:30 UTC)
    antes = a_fecha(df, datetime(2026, 9, 18, 19, 29, tzinfo=timezone.utc))
    despues = a_fecha(df, datetime(2026, 9, 18, 19, 30, tzinfo=timezone.utc))
    assert antes.fecha_informe.iloc[-1] == date(2026, 9, 8)
    assert despues.fecha_informe.iloc[-1] == date(2026, 9, 15)


def test_sin_look_ahead_con_festivo():
    df = cot_fixture("GC")
    # informe del 2024-11-26 (Acción de Gracias): NO disponible el viernes 29, sí el lunes 2-dic
    viernes = a_fecha(df, datetime(2024, 11, 29, 23, 0, tzinfo=timezone.utc))
    lunes = a_fecha(df, datetime(2024, 12, 2, 21, 0, tzinfo=timezone.utc))
    assert viernes.fecha_informe.iloc[-1] == date(2024, 11, 19)
    assert lunes.fecha_informe.iloc[-1] == date(2024, 11, 26)


def test_sin_look_ahead_cierre_del_gobierno_2025():
    df = cot_fixture("GC")
    # el informe del 2025-10-07 no se publicó hasta el 2025-11-21
    corte = a_fecha(df, datetime(2025, 11, 1, tzinfo=timezone.utc))
    assert corte.fecha_informe.iloc[-1] == date(2025, 9, 23)


def _filas(**cambios):
    base = {
        "fecha_informe": ["2024-01-02", "2024-01-09", "2024-01-16"], "codigo": "088691", "mercado": "X",
        "interes_abierto": ["100", "110", "120"], "comm_largo": ["10", "11", "12"], "comm_corto": ["1", "2", "3"],
        "nocomm_largo": ["1", "2", "3"], "nocomm_corto": ["1", "2", "3"],
        "norep_largo": ["1", "2", "3"], "norep_corto": ["1", "2", "3"]}
    base.update(cambios)
    return pd.DataFrame(base)


def test_valor_historico_invalido_queda_nan_nunca_cero():
    df = normalizar(_filas(comm_largo=["10", "-5", "12"], nocomm_largo=["1", "x", "3"]))
    assert np.isnan(df.comm_largo.iloc[1]) and np.isnan(df.nocomm_largo.iloc[1])
    assert df.comm_largo.iloc[0] == 10


def test_ultimo_informe_invalido_se_rechaza():
    with pytest.raises(cot.ErrorCOT):
        normalizar(_filas(comm_largo=["10", "11", ""]))


def test_fechas_duplicadas_en_conflicto_se_rechazan():
    with pytest.raises(cot.ErrorCOT):
        normalizar(_filas(fecha_informe=["2024-01-02", "2024-01-02", "2024-01-16"]))


# --------------------------------------------------------------------------- en vivo
@pytest.mark.red
def test_red_api_frente_a_ficheros_anuales_todos_los_futuros():
    """0 diferencias entre las DOS distribuciones oficiales de la CFTC (API Socrata y
    ficheros anuales deacot) para todos los futuros del catálogo, en los 3 últimos años."""
    cat = cargar_catalogo()
    hoy = date.today()
    anios = [hoy.year - 2, hoy.year - 1, hoy.year]
    anual = pd.concat([cot.leer_anual(a) for a in anios], ignore_index=True)
    for col in VALORES:
        anual[col] = pd.to_numeric(anual[col], errors="coerce")
    resumen = {}
    for activo in cat.activos:
        api = cot.descargar_socrata(activo.cftc)
        api = api[api.fecha_informe >= date(anios[0], 1, 1)]
        ref = anual[anual.codigo == activo.cftc].drop_duplicates("fecha_informe")
        cruce = api.merge(ref, on="fecha_informe", suffixes=("", "_anual"))
        # el fichero anual del año en curso puede ir algún informe por detrás de la API
        assert len(cruce) >= len(api) - 2 and len(cruce) >= len(ref) - 2, activo.id
        assert len(cruce) > 40, activo.id
        distintas = sum(int((cruce[c] != cruce[f"{c}_anual"]).sum()) for c in VALORES)
        resumen[activo.id] = (len(cruce), distintas)
    malos = {k: v for k, v in resumen.items() if v[1]}
    print("informes comparados por activo:", resumen)
    assert not malos, f"diferencias API vs ficheros anuales: {malos}"
    assert len(resumen) == 42


@pytest.mark.red
def test_red_cache_local_frente_a_la_api():
    """La caché local de cada activo coincide celda a celda con la API oficial."""
    cat = cargar_catalogo()
    comprobados = 0
    for activo in cat.activos:
        local = cot.cargar(activo)
        if local is None:
            continue
        api = cot.descargar_socrata(activo.cftc)
        cruce = local.merge(api, on="fecha_informe", suffixes=("", "_api"))
        assert len(cruce) == len(local) <= len(api), activo.id
        for c in VALORES:
            iguales = (cruce[c] == cruce[f"{c}_api"]) | (cruce[c].isna() & cruce[f"{c}_api"].isna())
            assert iguales.all(), f"{activo.id}:{c}"
        comprobados += 1
    if comprobados == 0:
        pytest.skip("no hay caché local: ejecutar `atlas actualizar` antes")
