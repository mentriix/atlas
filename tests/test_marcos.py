"""Remuestreo 2D / 4D / 1W / 10m / 4H sin inventar barras."""
from datetime import date, datetime, timedelta, timezone

import pandas as pd
import pytest

from atlas.marcos import (MarcoNoValido, normalizar_marco, resample_diario,
                          resample_intradia)


def _diario(n=10, inicio=date(2026, 1, 5)):
    filas = []
    d = inicio
    px = 100.0
    while len(filas) < n:
        if d.weekday() < 5:
            filas.append({"fecha": d, "apertura": px, "maximo": px + 1, "minimo": px - 1, "cierre": px + 0.5})
            px += 0.5
        d += timedelta(days=1)
    return pd.DataFrame(filas)


def test_normalizar_marcos():
    assert normalizar_marco("1d") == "1D"
    assert normalizar_marco("4h") == "4H"
    assert normalizar_marco(None) == "1D"
    with pytest.raises(MarcoNoValido):
        normalizar_marco("3D")


def test_resample_2d_agrupa_sesiones_consecutivas():
    df = _diario(6)
    out = resample_diario(df, "2D")
    assert len(out) == 3
    assert out.iloc[0]["apertura"] == df.iloc[0]["apertura"]
    assert out.iloc[0]["cierre"] == df.iloc[1]["cierre"]
    assert out.iloc[0]["maximo"] == max(df.iloc[0]["maximo"], df.iloc[1]["maximo"])
    assert out.iloc[0]["minimo"] == min(df.iloc[0]["minimo"], df.iloc[1]["minimo"])
    assert out.iloc[0]["tiempo"] == df.iloc[1]["fecha"]


def test_resample_4d_no_inventa_sesion():
    df = _diario(5)
    out = resample_diario(df, "4D")
    assert len(out) == 2
    assert out.iloc[0]["barras_origen"] == 4
    assert out.iloc[1]["barras_origen"] == 1
    assert out.iloc[1]["cierre"] == df.iloc[4]["cierre"]


def test_resample_1w_usa_semana_iso():
    df = _diario(10, inicio=date(2026, 1, 5))  # lunes
    out = resample_diario(df, "1W")
    assert len(out) == 2
    assert out.iloc[0]["barras_origen"] == 5
    assert out.iloc[1]["barras_origen"] == 5


def test_resample_10m_desde_5m():
    t0 = datetime(2026, 12, 1, 14, 0, tzinfo=timezone.utc)
    filas = []
    for i in range(6):
        filas.append({
            "tiempo": t0 + timedelta(minutes=5 * i),
            "apertura": 10 + i, "maximo": 11 + i, "minimo": 9 + i, "cierre": 10.5 + i,
        })
    out = resample_intradia(pd.DataFrame(filas), "10m")
    assert len(out) >= 2
    assert out.iloc[0]["apertura"] == 10
    assert out.iloc[0]["cierre"] == 11.5


def test_resample_4h_desde_1h():
    t0 = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
    filas = []
    for i in range(8):
        filas.append({
            "tiempo": t0 + timedelta(hours=i),
            "apertura": 50 + i, "maximo": 51 + i, "minimo": 49 + i, "cierre": 50.5 + i,
        })
    out = resample_intradia(pd.DataFrame(filas), "4H")
    assert len(out) >= 2
    assert out.iloc[0]["maximo"] >= out.iloc[0]["apertura"]
