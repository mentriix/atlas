"""CLI de extremo a extremo sobre una caché temporal creada con datos reales congelados."""
import gzip
import json

import pandas as pd
import pytest

from atlas import cli
from atlas.datos import almacen
from atlas.datos.cot import CAMPOS_SOCRATA, normalizar

from .conftest import FIXTURES, precios_fixture


@pytest.fixture()
def cache(tmp_path, monkeypatch):
    """Caché con oro (COT + precio) y las referencias de valoración. El resto del catálogo, vacío."""
    monkeypatch.setenv("ATLAS_DATA_DIR", str(tmp_path))
    from atlas import sesgo
    sesgo._CACHE_REFERENCIAS.clear()
    crudo = json.load(gzip.open(FIXTURES / "cot-2026-11-17" / "GC.json.gz", "rt", encoding="utf8"))
    cot = normalizar(pd.DataFrame(crudo["raw"]).rename(columns=CAMPOS_SOCRATA))
    almacen.guardar("cot", "GC", cot.assign(fecha_informe=cot.fecha_informe.astype(str),
                                            fecha_publicacion=cot.fecha_publicacion.astype(str)))
    for fixture, nombre in (("GC", "yahoo_GC=F"), ("DXY", "yahoo_DX-Y.NYB"), ("ZB", "yahoo_ZB=F"),
                            ("DGS10", "fred_DGS10"), ("GSPC", "yahoo_^GSPC")):
        df = precios_fixture(fixture)
        almacen.guardar("precios", nombre, df.assign(fecha=df.fecha.astype(str)), calidad="prueba")
    yield tmp_path
    sesgo._CACHE_REFERENCIAS.clear()


def _ejecutar(capsys, *args):
    codigo = cli.main(list(args))
    return codigo, json.loads(capsys.readouterr().out)


def test_sesgo_por_id_y_por_alias(cache, capsys):
    codigo, por_id = _ejecutar(capsys, "sesgo", "GC", "--fecha", "2026-11-26")
    _, por_alias = _ejecutar(capsys, "sesgo", "xauusd", "--fecha", "2026-11-26")
    assert codigo == 0 and por_id["sesgo"] == "ALCISTA" and por_id["fuerza"] == "fuerte"
    assert por_alias["activo"] == "GC" and por_alias["solicitado"] == "XAUUSD"
    assert {k: v for k, v in por_alias.items() if k != "solicitado"} == {k: v for k, v in por_id.items() if k != "solicitado"}
    for campo in ("fecha_corte", "sesgo", "fuerza", "puntuacion", "evidencias_a_favor", "evidencias_en_contra",
                  "avisos", "datos", "cot", "divergencia_fondos", "estacionalidad", "valoracion", "reglas"):
        assert campo in por_id
    assert por_id["datos"]["cot_informe"] == "2026-11-17" and por_id["datos"]["precio_hasta"] == "2026-11-25"


def test_sesgo_con_fecha_pasada(cache, capsys):
    _, r = _ejecutar(capsys, "sesgo", "GC", "--fecha", "2024-03-01")
    assert r["fecha_corte"] == "2024-03-01" and r["es_historico"] is True
    assert r["datos"]["cot_informe"] == "2024-02-20"          # el del 27-feb se publicó el viernes 1-mar por la tarde
    assert r["datos"]["precio_hasta"] == "2024-02-29"


def test_activo_desconocido_devuelve_error_json(cache, capsys):
    codigo, r = _ejecutar(capsys, "sesgo", "NOEXISTE")
    assert codigo == 2 and "error" in r


def test_activo_sin_datos_es_neutral_sin_inventar(cache, capsys):
    """La plata no está en la caché de prueba: todo 'sin_datos' y sesgo NEUTRAL."""
    _, r = _ejecutar(capsys, "sesgo", "XAGUSD", "--fecha", "2026-11-26")
    assert r["activo"] == "SI" and r["sesgo"] == "NEUTRAL" and r["puntuacion"] == 0
    assert r["cot"]["estado"] == "sin_datos" and r["estacionalidad"]["estado"] == "sin_datos"
    assert r["valoracion"]["estado"] == "sin_datos"


def test_escanear_ordena_por_fuerza(cache, capsys):
    codigo, r = _ejecutar(capsys, "escanear", "--grupo", "metales", "--fecha", "2026-11-26")
    assert codigo == 0 and r["total"] == 5 and r["con_sesgo"] == 1 and not r["errores"]
    assert r["activos"][0]["activo"] == "GC" and r["activos"][0]["sesgo"] == "ALCISTA"
    assert all(f["sesgo"] == "NEUTRAL" for f in r["activos"][1:])
    assert len(json.dumps(r)) < 6000


def test_estacional_con_fechas(cache, capsys):
    codigo, r = _ejecutar(capsys, "estacional", "ES", "--desde", "2026-11-26", "--hasta", "2026-12-23",
                          "--fecha", "2026-11-26")
    assert codigo == 0 and r["serie"] == "yahoo:^GSPC"
    assert r["direccion"] == "alcista" and (r["anios_a_favor"], r["anios_total"]) == (11, 15)
    assert len(r["retorno_por_anio"]) == 15 and sum(v > 0 for v in r["retorno_por_anio"].values()) == 11


def test_probar_un_activo(cache, capsys):
    codigo, r = _ejecutar(capsys, "probar", "GC", "--desde", "2024-01-01", "--hasta", "2026-06-01", "--paso", "28")
    assert codigo == 0 and r["activos"] == 1 and r["cortes_evaluados"] == 32
    assert set(r["tasa_base_por_grupo"]["metales"]) == {"4s", "8s", "3m"}
    for bloque in r["resultado"].values():
        for h in bloque.values():
            assert 0 <= h["acierto"] <= 1 and h["senales"] <= 32
    assert r["advertencias"]


def test_activos_lista_el_catalogo(capsys):
    codigo, r = _ejecutar(capsys, "activos")
    assert codigo == 0 and len(r) == 42 and {"id", "cftc", "alias", "alias_invertidos"} <= set(r[0])
