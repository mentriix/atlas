"""Capa de datos COT: 0 diferencias con la CFTC, anti look-ahead, revisiones y contraste en vivo."""
from datetime import date, datetime, timezone

import numpy as np
import pandas as pd
import pytest

from atlas.config import cargar_catalogo
from atlas.datos import almacen, cot
from atlas.datos.cot import VALORES, a_fecha, normalizar

from .conftest import cot_crudo, cot_real

CAMPO_CFTC = {
    "interes_abierto": "open_interest_all", "comm_largo": "comm_positions_long_all",
    "comm_corto": "comm_positions_short_all", "nocomm_largo": "noncomm_positions_long_all",
    "nocomm_corto": "noncomm_positions_short_all", "norep_largo": "nonrept_positions_long_all",
    "norep_corto": "nonrept_positions_short_all"}


@pytest.mark.parametrize("id_,codigo,informes", [("GC", "088691", 1943), ("EUR", "099741", 1465), ("ES", "13874A", 1518)])
def test_cero_diferencias_con_las_filas_literales_de_la_cftc(id_, codigo, informes):
    """Todas las celdas de todos los informes (Legacy Futures Only) coinciden con el texto de la CFTC."""
    crudo = cot_crudo(id_)
    assert crudo["url"].endswith("6dca-aqww.json")            # el informe correcto: solo futuros
    df = cot_real(id_)
    assert len(df) == len(crudo["raw"]) == informes and set(df.codigo) == {codigo}
    por_fecha = {f["report_date_as_yyyy_mm_dd"][:10]: f for f in crudo["raw"]}
    diferencias = 0
    for fila in df.itertuples():
        literal = por_fecha[str(fila.fecha_informe)]
        for col, campo in CAMPO_CFTC.items():
            valor = getattr(fila, col)
            texto = literal.get(campo)
            if texto is None:
                diferencias += not np.isnan(valor)
            else:
                diferencias += valor != float(texto)
    assert diferencias == 0
    assert df.fecha_informe.is_monotonic_increasing and not df.fecha_informe.duplicated().any()
    assert (df.disponible_utc.dt.date > df.fecha_informe).all()   # nunca disponible antes del martes
    calendario = df[~df.origen_publicacion.isin(["oficial_revision", "revision_detectada"])]
    assert calendario.disponible_utc.is_monotonic_increasing     # el calendario de publicación no retrocede
    assert df.fecha_informe.iloc[-1] == date(2026, 11, 17)


def test_sin_look_ahead_semana_normal():
    df = cot_real("GC")
    # informe del martes 2026-09-15, publicado el viernes 18 a las 15:30 NY (19:30 UTC)
    antes = a_fecha(df, datetime(2026, 9, 18, 19, 29, tzinfo=timezone.utc))
    despues = a_fecha(df, datetime(2026, 9, 18, 19, 30, tzinfo=timezone.utc))
    assert antes.fecha_informe.iloc[-1] == date(2026, 9, 8)
    assert despues.fecha_informe.iloc[-1] == date(2026, 9, 15)


def test_sin_look_ahead_con_festivo():
    df = cot_real("GC")
    # informe del 2024-11-26 (Acción de Gracias): NO disponible el viernes 29, sí el lunes 2-dic
    viernes = a_fecha(df, datetime(2024, 11, 29, 23, 0, tzinfo=timezone.utc))
    lunes = a_fecha(df, datetime(2024, 12, 2, 21, 0, tzinfo=timezone.utc))
    assert viernes.fecha_informe.iloc[-1] == date(2024, 11, 19)
    assert lunes.fecha_informe.iloc[-1] == date(2024, 11, 26)


def test_sin_look_ahead_navidad_con_cierres_por_orden_ejecutiva():
    """Informes del 23-dic de 2014 y 2025: la CFTC los publicó el 30 y el 31, no el lunes 29."""
    df = cot_real("GC")
    for anio, dia in ((2014, 30), (2025, 31)):
        lunes = a_fecha(df, datetime(anio, 12, 29, 23, 59, tzinfo=timezone.utc))
        publicado = a_fecha(df, datetime(anio, 12, dia, 21, 0, tzinfo=timezone.utc) if anio == 2014
                            else datetime(anio + 1, 1, 1, 6, 0, tzinfo=timezone.utc))
        assert lunes.fecha_informe.iloc[-1] < date(anio, 12, 23)
        assert publicado.fecha_informe.iloc[-1] == date(anio, 12, 23)


def test_sin_look_ahead_cierre_del_gobierno_2025():
    df = cot_real("GC")
    # el informe del 2025-10-07 no se publicó hasta el 2025-11-21
    corte = a_fecha(df, datetime(2025, 11, 1, tzinfo=timezone.utc))
    assert corte.fecha_informe.iloc[-1] == date(2025, 9, 23)


def test_cierre_de_2013_la_disponibilidad_no_retrocede():
    """Los informes atrasados de octubre de 2013 no dejan un hueco: nunca se ve uno posterior
    sin ver los anteriores."""
    df = cot_real("GC")
    for hora in range(0, 48, 3):
        visible = a_fecha(df, datetime(2013, 11, 8, tzinfo=timezone.utc) + pd.Timedelta(hours=hora))
        fechas = [f for f in visible.fecha_informe if f >= date(2013, 9, 24)]
        todas = [f for f in df.fecha_informe if date(2013, 9, 24) <= f <= fechas[-1]]
        assert fechas == todas


def test_informe_corregido_por_la_cftc_no_se_usa_antes_de_la_correccion():
    df = cot_real("GC")                                    # 088691 está en la revisión del 2019-03-26
    fila = df[df.fecha_informe == date(2019, 3, 26)].iloc[0]
    assert fila.origen_publicacion == "oficial_revision" and fila.fecha_publicacion == date(2019, 4, 3)
    assert a_fecha(df, datetime(2019, 4, 1, tzinfo=timezone.utc)).fecha_informe.iloc[-1] == date(2019, 3, 19)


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


# ---------------------------------------------------------------- actualizar: fusión y revisiones
@pytest.fixture()
def cache(tmp_path, monkeypatch):
    monkeypatch.setenv("ATLAS_DATA_DIR", str(tmp_path))
    return tmp_path


def _oro():
    return cargar_catalogo().por_id("GC")


def test_una_descarga_corta_no_recorta_el_historico(cache, monkeypatch):
    completo = cot_real("GC")
    monkeypatch.setattr(cot, "descargar_socrata", lambda codigo: completo.copy())
    assert cot.actualizar(_oro())["informes"] == 1943
    monkeypatch.setattr(cot, "descargar_socrata", lambda codigo: completo.tail(10).copy())
    r = cot.actualizar(_oro())
    assert r == {"estado": "ok", "informes": 1943, "revisadas": 0, "ultimo_informe": "2026-11-17"}
    assert len(cot.cargar(_oro())) == 1943


def test_si_falla_la_descarga_se_conserva_la_cache(cache, monkeypatch):
    completo = cot_real("GC")
    monkeypatch.setattr(cot, "descargar_socrata", lambda codigo: completo.copy())
    cot.actualizar(_oro())

    def falla(codigo):
        raise ConnectionError("sin red")
    monkeypatch.setattr(cot, "descargar_socrata", falla)
    r = cot.actualizar(_oro())
    assert r["estado"] == "error_se_conserva_cache" and r["ultimo_informe"] == "2026-11-17"
    assert len(cot.cargar(_oro())) == 1943


def test_revision_detectada_no_se_usa_antes_de_detectarla(cache, monkeypatch):
    """Si la CFTC cambia un informe ya descargado, el valor nuevo solo vale desde que se detecta."""
    original = cot_real("GC")
    monkeypatch.setattr(cot, "descargar_socrata", lambda codigo: original.copy())
    cot.actualizar(_oro())
    revisado = original.copy()
    fila = revisado.index[revisado.fecha_informe == date(2026, 10, 27)][0]
    revisado.loc[fila, "comm_largo"] += 50_000
    monkeypatch.setattr(cot, "descargar_socrata", lambda codigo: revisado.copy())
    r = cot.actualizar(_oro())
    assert r["revisadas"] == 1
    df = cot.cargar(_oro())
    nueva = df[df.fecha_informe == date(2026, 10, 27)].iloc[0]
    assert nueva.comm_largo == original.comm_largo[fila] + 50_000
    assert nueva.origen_publicacion == "revision_detectada"
    assert nueva.disponible_utc > pd.Timestamp("2026-11-26", tz="UTC")       # desde la detección, no desde octubre
    visto_en_octubre = a_fecha(df, datetime(2026, 10, 31, tzinfo=timezone.utc))
    assert visto_en_octubre.fecha_informe.iloc[-1] == date(2026, 10, 20)     # el dato corregido aún no existía
    assert (cache / "cot_revisiones" / "GC.jsonl").exists()
    # una segunda actualización sin cambios conserva la marca
    assert cot.actualizar(_oro())["revisadas"] == 0
    assert cot.cargar(_oro()).origen_publicacion.eq("revision_detectada").sum() == 1


def test_una_revision_antigua_no_inutiliza_los_informes_posteriores():
    """Si la CFTC corrige hoy un informe de 2015, solo ESE informe queda retrasado: los
    posteriores se publicaron en su día y siguen visibles para cualquier corte histórico."""
    df = cot_real("GC")
    marca = pd.Timestamp("2026-11-20", tz="UTC")
    df["revisado_utc"] = pd.to_datetime([marca if f == date(2015, 6, 2) else pd.NaT for f in df.fecha_informe], utc=True)
    fechado = cot.fechar(df)
    assert (fechado.origen_publicacion == "revision_detectada").sum() == 1
    assert (fechado.disponible_utc >= pd.Timestamp("2026-11-20", tz="UTC")).sum() == 1
    en_2020 = a_fecha(fechado, datetime(2020, 1, 1, tzinfo=timezone.utc))
    assert en_2020.fecha_informe.iloc[-1] == date(2019, 12, 24)
    assert date(2015, 6, 2) not in set(en_2020.fecha_informe) and date(2015, 6, 9) in set(en_2020.fecha_informe)
    assert date(2015, 6, 2) in set(a_fecha(fechado, datetime(2026, 11, 21, tzinfo=timezone.utc)).fecha_informe)


def test_las_fechas_de_publicacion_se_recalculan_al_leer(cache):
    """Una caché guardada con fechas antiguas se corrige al leerla, sin volver a descargar."""
    df = cot_real("GC")
    viejo = df.assign(fecha_informe=df.fecha_informe.astype(str), fecha_publicacion="1999-01-01",
                      disponible_utc=pd.Timestamp("1999-01-01", tz="UTC"), origen_publicacion="antiguo")
    almacen.guardar("cot", "GC", viejo)
    leido = cot.cargar(_oro())
    fila = leido[leido.fecha_informe == date(2025, 12, 23)].iloc[0]
    assert fila.fecha_publicacion == date(2025, 12, 31) and fila.origen_publicacion == "oficial_especial"


def test_cache_de_otro_contrato_no_se_usa(cache):
    df = cot_real("EUR")
    almacen.guardar("cot", "GC", df.assign(fecha_informe=df.fecha_informe.astype(str),
                                           fecha_publicacion=df.fecha_publicacion.astype(str)))
    assert cot.cargar(_oro()) is None


def test_cot_desde_ignora_el_contrato_antiguo(cache):
    """RTY: el código 239742 mezcla el mini Russell de 2002-2008 con el actual; solo cuenta desde 2017."""
    rty = cargar_catalogo().por_id("RTY")
    assert rty.cot_desde == date(2017, 7, 1)
    df = cot_real("GC").assign(codigo=rty.cftc)
    almacen.guardar("cot", "RTY", df.assign(fecha_informe=df.fecha_informe.astype(str),
                                            fecha_publicacion=df.fecha_publicacion.astype(str)))
    assert cot.cargar(rty).fecha_informe.min() >= date(2017, 7, 1)


def test_respaldo_anual_no_guarda_un_historico_con_huecos(monkeypatch):
    bueno = pd.DataFrame({"fecha_informe": [date(2024, 1, 2)], "codigo": ["088691"], "mercado": ["X"],
                          **{c: [1.0] for c in VALORES}})
    monkeypatch.setattr(cot, "leer_anual", lambda anio: bueno if anio == 2024 else None)
    with pytest.raises(cot.ErrorCOT, match="2025"):
        cot.descargar_anual("088691", [2024, 2025])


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
