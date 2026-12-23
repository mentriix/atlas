"""Detector de zonas S&D sobre series sintéticas con patrón conocido."""
from datetime import date, timedelta

import pandas as pd

from atlas.zonas_sd import detectar_zonas, zona_operable


def _barra(d, o, h, l, c):
    return {"fecha": d, "tiempo": d, "apertura": o, "maximo": h, "minimo": l, "cierre": c}


def serie_rbr():
    """Rally, base de 2 velas, salida explosiva, recorrido amplio y sin retest."""
    filas = []
    d = date(2025, 1, 2)
    px = 100.0
    # historia previa para ATR
    for i in range(20):
        o = px
        c = px + 0.4
        filas.append(_barra(d, o, c + 0.2, o - 0.2, c))
        px = c
        d += timedelta(days=1)
        while d.weekday() >= 5:
            d += timedelta(days=1)
    # pata de rally
    for _ in range(3):
        o = px
        c = px + 2.0
        filas.append(_barra(d, o, c + 0.3, o - 0.2, c))
        px = c
        d += timedelta(days=1)
        while d.weekday() >= 5:
            d += timedelta(days=1)
    # base indecisa (2 velas)
    base_low = px - 0.4
    for _ in range(2):
        o = px
        c = px + 0.05
        filas.append(_barra(d, o, px + 0.25, base_low, c))
        d += timedelta(days=1)
        while d.weekday() >= 5:
            d += timedelta(days=1)
    # salida explosiva
    o = px
    c = px + 6.0
    filas.append(_barra(d, o, c + 0.4, o - 0.1, c))
    px = c
    d += timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    # continuación: no vuelve a la base; deja margen > 3R
    for _ in range(8):
        o = px
        c = px + 1.2
        filas.append(_barra(d, o, c + 0.2, o - 0.15, c))
        px = c
        d += timedelta(days=1)
        while d.weekday() >= 5:
            d += timedelta(days=1)
    return pd.DataFrame(filas)


def serie_dbd():
    filas = []
    d = date(2025, 1, 2)
    px = 200.0
    for i in range(20):
        o = px
        c = px - 0.4
        filas.append(_barra(d, o, o + 0.2, c - 0.2, c))
        px = c
        d += timedelta(days=1)
        while d.weekday() >= 5:
            d += timedelta(days=1)
    for _ in range(3):
        o = px
        c = px - 2.0
        filas.append(_barra(d, o, o + 0.2, c - 0.3, c))
        px = c
        d += timedelta(days=1)
        while d.weekday() >= 5:
            d += timedelta(days=1)
    base_high = px + 0.4
    for _ in range(2):
        o = px
        c = px - 0.05
        filas.append(_barra(d, o, base_high, px - 0.25, c))
        d += timedelta(days=1)
        while d.weekday() >= 5:
            d += timedelta(days=1)
    o = px
    c = px - 6.0
    filas.append(_barra(d, o, o + 0.1, c - 0.4, c))
    px = c
    d += timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    for _ in range(8):
        o = px
        c = px - 1.2
        filas.append(_barra(d, o, o + 0.15, c - 0.2, c))
        px = c
        d += timedelta(days=1)
        while d.weekday() >= 5:
            d += timedelta(days=1)
    return pd.DataFrame(filas)


def test_detecta_rbr_demanda_fresca():
    zonas = detectar_zonas(serie_rbr(), tendencia_htf="alcista")
    demandas = [z for z in zonas if z.tipo == "demanda" and z.patron in ("RBR", "DBR")]
    assert demandas, "debía detectar al menos una zona de demanda"
    z = max(demandas, key=lambda x: x.calidad)
    assert z.base_velas <= 6
    assert z.proximal > z.distal
    assert z.entrada == z.proximal
    assert z.stop < z.distal
    assert z.tiempo_inicio and z.tiempo_fin
    assert 0 <= z.calidad <= 100
    assert z.tier in ("A+", "A", "B", "C")


def test_detecta_dbd_oferta():
    zonas = detectar_zonas(serie_dbd(), tendencia_htf="bajista")
    ofertas = [z for z in zonas if z.tipo == "oferta"]
    assert ofertas
    z = max(ofertas, key=lambda x: x.calidad)
    assert z.distal > z.proximal
    assert z.stop > z.distal
    assert z.patron in ("RBD", "DBD")


def test_margen_minimo_3r_para_operable():
    zonas = detectar_zonas(serie_rbr(), tendencia_htf="alcista")
    operables = [z for z in zonas if zona_operable(z)]
    for z in operables:
        assert z.rr >= 3.0
        assert z.margen_ok
        riesgo = abs(z.entrada - z.stop)
        recompensa = abs(z.objetivo - z.entrada)
        assert recompensa / riesgo >= 2.99


def test_serie_corta_no_inventa_zonas():
    df = pd.DataFrame([_barra(date(2026, 1, 2), 1, 1.1, 0.9, 1.05)])
    assert detectar_zonas(df) == []
