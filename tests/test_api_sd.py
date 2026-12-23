"""API local y confluencia Paso 1 + Paso 2 sobre caché de fixtures."""
import gzip
import json

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from atlas.datos import almacen
from atlas.datos.cot import CAMPOS_SOCRATA, normalizar
from atlas.escaner_sd import clase_de
from atlas.marcos import resample_diario

from .conftest import FIXTURES, precios_fixture


@pytest.fixture()
def cache(tmp_path, monkeypatch):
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


@pytest.fixture()
def client(cache):
    from atlas.api import app
    return TestClient(app)


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert "1D" in body["marcos"]
    assert "reglas" in body


def test_chart_gc_1d_tiene_velas(client):
    r = client.get("/api/chart/GC", params={"tf": "1D"})
    assert r.status_code == 200
    body = r.json()
    assert body["disponibilidad"]["disponible"] is True
    assert len(body["velas"]) > 50
    v = body["velas"][-1]
    assert {"time", "open", "high", "low", "close"} <= set(v)
    assert "zonas" in body
    assert body["clase"] == "FUT"


def test_chart_2d_remuestrea(client):
    d1 = client.get("/api/chart/GC", params={"tf": "1D"}).json()
    d2 = client.get("/api/chart/GC", params={"tf": "2D"}).json()
    assert d2["disponibilidad"]["disponible"] is True
    assert len(d2["velas"]) < len(d1["velas"])
    assert len(d2["velas"]) >= len(d1["velas"]) // 2 - 2


def test_intradia_sin_cache_no_inventa(client):
    r = client.get("/api/chart/GC", params={"tf": "5m"})
    assert r.status_code == 200
    body = r.json()
    assert body["disponibilidad"]["disponible"] is False
    assert body["velas"] == []
    assert body["disponibilidad"]["motivo"]


def test_setups_y_sesgos_y_activos(client):
    s = client.get("/api/sesgos")
    assert s.status_code == 200
    body = s.json()
    assert "activos" in body and "neutrales_filas" in body
    a = client.get("/api/activos")
    assert a.status_code == 200
    assert a.json()["total_catalogo"] == 42
    st = client.get("/api/setups", params={"tf": "1D", "clase": "FUT"})
    assert st.status_code == 200
    payload = st.json()
    assert payload["marco"] == "1D"
    assert "setups" in payload
    for setup in payload["setups"]:
        assert setup["clase"] == "FUT"
        assert setup["rr"] >= 3.0
        assert setup["tier"] in ("A+", "A", "B")
        assert setup["direccion"] in ("ALCISTA", "BAJISTA")


def test_activo_detalle(client):
    r = client.get("/api/activo/GC")
    assert r.status_code == 200
    body = r.json()
    assert body["sesgo"]["activo"] == "GC"
    assert "tecnico" in body


def test_marco_invalido(client):
    r = client.get("/api/setups", params={"tf": "3D"})
    assert r.status_code == 400


def test_clase_hl_y_cruce():
    assert clase_de("xyz:GOLD", {"modo": "futuros", "ejecucion": ["hyperliquid"]}) == "HL"
    assert clase_de("AUDJPY", {"modo": "cruce"}) == "CRZ"
    assert clase_de("GER40", {"modo": "sin_cot", "ejecucion": ["cfd"]}) == "CFD"
    assert clase_de("SOLO_SIN_COT", {"modo": "sin_cot", "ejecucion": []}) == "S/COT"
    assert clase_de("GC", {"modo": "futuros"}) == "FUT"
    assert clase_de("XAUUSD", {"modo": "futuros", "ejecucion": ["cfd"]}) == "CFD"
    assert clase_de("USOUSD", {"modo": "futuros", "ejecucion": ["cfd"]}) == "CFD"


def test_resample_fixture_gc_2d():
    df = precios_fixture("GC")
    out = resample_diario(df, "2D")
    assert len(out) < len(df)
    assert out.iloc[0]["maximo"] >= out.iloc[0]["cierre"]
