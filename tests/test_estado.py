"""`atlas estado`: ¿falta algún informe COT ya publicado? ¿hay precios atrasados?"""
from datetime import datetime, timezone

import pandas as pd
import pytest

from atlas import cli
from atlas.config import cargar_catalogo
from atlas.datos import almacen
from atlas.estado import estado, proximo_informe

from .test_cli import _ejecutar

VACIO = pd.DataFrame({"x": [1]})


def _llenar(ultimo_informe="2026-11-17", precios_hasta="2026-11-25", fred_hasta="2026-11-20", salvo=()):
    cat = cargar_catalogo()
    for a in cat.activos:
        if a.id not in salvo:
            almacen.guardar("cot", a.id, VACIO, codigo=a.cftc, ultimo_informe=ultimo_informe)
    for s in cat.series():
        hasta = fred_hasta if s.proveedor == "fred" else precios_hasta
        almacen.guardar("precios", f"{s.proveedor}_{s.simbolo}", VACIO, hasta=hasta)


@pytest.fixture()
def cache(tmp_path, monkeypatch):
    monkeypatch.setenv("ATLAS_DATA_DIR", str(tmp_path))
    return tmp_path


def _utc(*args):
    return datetime(*args, tzinfo=timezone.utc)


def test_todo_al_dia_un_sabado(cache):
    """Sábado 21-nov: el informe del martes 17 salió el viernes 20 y está descargado."""
    _llenar()
    r = estado(_utc(2026, 11, 21, 10, 0))
    assert r["al_dia"] is True and r["accion"] == "ninguna"
    cot = r["cot"]
    assert cot["al_dia"] and cot["informe_esperado"] == "2026-11-17" and cot["informe_esperado_publicado"] == "2026-11-20"
    assert cot["ultimo_disponible"] == cot["mas_atrasado"] == "2026-11-17"
    assert cot["faltan"] == [] and cot["sin_descargar"] == [] and cot["activos_al_dia"] == cot["activos"] == 42
    assert r["precios"]["al_dia"] and r["precios"]["ultima_barra"] == "2026-11-25" and r["precios"]["atrasadas"] == []
    assert r["reglas"]["version"]


def test_falta_el_informe_recien_publicado(cache):
    """Sábado 21-nov con la caché de la semana anterior: falta el informe del 17 en los 42 activos."""
    _llenar(ultimo_informe="2026-11-10")
    r = estado(_utc(2026, 11, 21, 10, 0))
    assert r["al_dia"] is False and "2026-11-17" in r["accion"] and "atlas actualizar" in r["accion"]
    assert len(r["cot"]["faltan"]) == 42 and r["cot"]["ultimo_disponible"] == "2026-11-10"


def test_el_viernes_por_la_manana_aun_no_falta_nada(cache):
    """Viernes 20-nov a las 10:00 de Nueva York: el informe del 17 todavía no se ha publicado."""
    _llenar(ultimo_informe="2026-11-10")
    antes = estado(_utc(2026, 11, 20, 15, 0))
    assert antes["cot"]["informe_esperado"] == "2026-11-10" and antes["cot"]["al_dia"] is True
    assert antes["cot"]["proximo_informe"]["informe"] == "2026-11-17"
    assert antes["cot"]["proximo_informe"]["se_publica_utc"].startswith("2026-11-20T20:30")
    despues = estado(_utc(2026, 11, 20, 20, 31))
    assert despues["cot"]["informe_esperado"] == "2026-11-17" and despues["cot"]["al_dia"] is False


def test_semana_de_accion_de_gracias_no_da_falsa_alarma(cache):
    """Sábado 28-nov: el informe del martes 24 no sale hasta el lunes 30 (festivo); no falta nada."""
    _llenar()
    r = estado(_utc(2026, 11, 28, 10, 0))
    assert r["cot"]["al_dia"] is True and r["cot"]["informe_esperado"] == "2026-11-17"
    assert r["cot"]["proximo_informe"] == {"informe": "2026-11-24", "se_publica": "2026-11-30",
                                           "se_publica_utc": "2026-11-30T20:30+00:00", "origen": "regla_festivo"}
    martes = estado(_utc(2026, 12, 1, 10, 0))
    assert martes["cot"]["informe_esperado"] == "2026-11-24" and martes["cot"]["al_dia"] is False


def test_un_activo_atrasado_y_otro_sin_descargar(cache):
    _llenar(salvo=("ZW",))
    cat = cargar_catalogo()
    almacen.guardar("cot", "GC", VACIO, codigo=cat.por_id("GC").cftc, ultimo_informe="2026-11-03")
    r = estado(_utc(2026, 11, 21, 10, 0))
    assert r["al_dia"] is False and r["cot"]["faltan"] == ["GC"] and r["cot"]["sin_descargar"] == ["ZW"]
    assert r["cot"]["mas_atrasado"] == "2026-11-03" and r["cot"]["activos_al_dia"] == 40
    assert "sin descargar" in r["accion"]


def test_precios_atrasados(cache):
    """Los futuros no pueden ir más de 10 días por detrás; las series de contado de FRED, hasta 30."""
    _llenar(precios_hasta="2026-11-05", fred_hasta="2026-10-30")
    r = estado(_utc(2026, 11, 21, 10, 0))
    assert r["cot"]["al_dia"] is True and r["precios"]["al_dia"] is False and r["al_dia"] is False
    series = {a["serie"]: a["dias"] for a in r["precios"]["atrasadas"]}
    assert series["yahoo:GC=F"] == 16 and "fred:DEXUSEU" not in series      # 22 días < 30: aún vale
    assert "fred:DGS10" in series                                           # referencia de valoración: límite de 10
    assert "precios atrasados" in r["accion"]


def test_cache_vacia(cache):
    r = estado(_utc(2026, 11, 21, 10, 0))
    assert r["al_dia"] is False and len(r["cot"]["sin_descargar"]) == 42 and r["cot"]["ultimo_disponible"] is None
    assert len(r["precios"]["sin_descargar"]) == r["precios"]["series"] and "sin descargar" in r["accion"]


def test_proximo_informe_durante_un_cierre_del_gobierno():
    p = proximo_informe(_utc(2025, 11, 10, 12, 0))
    assert p["informe"] == "2025-09-30" and p["se_publica"] == "2025-11-19" and p["origen"] == "oficial_especial"


def test_comando_estado_y_su_codigo_de_salida(cache, capsys, monkeypatch):
    from atlas import estado as modulo
    _llenar()
    real = modulo.estado
    monkeypatch.setattr(modulo, "estado", lambda: real(_utc(2026, 11, 21, 10, 0)))
    codigo, r = _ejecutar(capsys, "estado")
    assert codigo == 0 and r["al_dia"] is True
    monkeypatch.setattr(modulo, "estado", lambda: real(_utc(2026, 12, 5, 10, 0)))
    codigo, r = _ejecutar(capsys, "estado")
    assert codigo == 1 and r["al_dia"] is False and r["cot"]["informe_esperado"] == "2026-12-01"


def test_metadatos_sin_su_archivo_de_datos_no_cuentan(cache):
    """Si alguien borra el parquet y queda el .meta.json, no se puede decir «al día»."""
    _llenar()
    almacen.ruta("cot", "SI").unlink()
    almacen.ruta("precios", "yahoo_GC=F").unlink()
    r = estado(_utc(2026, 11, 21, 10, 0))
    assert r["al_dia"] is False and r["cot"]["sin_descargar"] == ["SI"]
    assert "yahoo:GC=F" in r["precios"]["sin_descargar"]


def test_estado_no_revienta_con_una_fecha_con_hora_en_los_metadatos(cache):
    _llenar()
    almacen.guardar("precios", "yahoo_GC=F", VACIO, hasta="2026-11-25 00:00:00")
    r = estado(_utc(2026, 11, 21, 10, 0))
    assert r["precios"]["al_dia"] is True
