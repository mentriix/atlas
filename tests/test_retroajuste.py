"""Futuros retroajustados de un proveedor de pago: conversión de diferencia a ratio y proveedor `norgate`.

Todo aquí es SINTÉTICO a propósito: comprueba la aritmética y el recorrido dentro de ATLAS.
No hay ninguna prueba contra Norgate o Databento reales (no había acceso al escribirlo).
"""
import sys
import types
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from atlas.config import Serie
from atlas.datos import precios
from atlas.datos.retroajuste import ErrorRetroajuste, ratio_desde_diferencia


def _contratos(n=90, rolls=(30, 60), semilla=7):
    """Tres contratos con precios distintos (contango) y sus dos continuos.

    Devuelve (sin_ajustar, por_diferencia, retornos_del_contrato_en_cartera, fechas_de_roll, saltos).
    El día de roll t el continuo ya es el contrato nuevo; el salto es nuevo(t-1) - viejo(t-1).
    """
    rng = np.random.default_rng(semilla)
    fechas, d = [], date(2024, 1, 2)
    while len(fechas) < n:
        if d.weekday() < 5:
            fechas.append(d)
        d += timedelta(days=1)
    base = 70 * np.cumprod(1 + rng.normal(0, 0.012, n))
    contratos = [base * prima for prima in (1.00, 1.03, 1.07)]           # cada vencimiento, más caro
    tramo = np.searchsorted(np.array(rolls), np.arange(n), side="right")  # contrato en cartera cada día
    cierre = np.array([contratos[k][i] for i, k in enumerate(tramo)])
    saltos = [contratos[k + 1][r - 1] - contratos[k][r - 1] for k, r in enumerate(rolls)]
    # ajuste por diferencia: a cada día se le suman los saltos de los rolls posteriores
    desplazamiento = np.array([sum(s for s, r in zip(saltos, rolls) if r > i) for i in range(n)])
    retornos = np.array([np.nan] + [contratos[tramo[i]][i] / contratos[tramo[i]][i - 1] - 1 for i in range(1, n)])

    def barras(c):
        return pd.DataFrame({"fecha": fechas, "apertura": c - 0.2, "maximo": c + 0.5, "minimo": c - 0.6, "cierre": c})
    return barras(cierre), barras(cierre + desplazamiento), retornos, [fechas[r] for r in rolls], saltos


def test_el_ajuste_por_ratio_conserva_el_porcentaje_diario_del_contrato_en_cartera():
    sin_ajustar, por_diferencia, retornos, fechas_roll, saltos = _contratos()
    ratio, cambios = ratio_desde_diferencia(sin_ajustar, por_diferencia)
    assert [c["fecha"] for c in cambios] == fechas_roll
    assert np.allclose([c["salto"] for c in cambios], saltos)
    assert np.allclose(ratio["cierre"].pct_change().to_numpy()[1:], retornos[1:])       # también el día del roll
    # el último tramo no se toca y los anteriores se multiplican (precios siempre positivos)
    assert np.allclose(ratio["cierre"].iloc[60:], sin_ajustar["cierre"].iloc[60:])
    assert (ratio[["apertura", "maximo", "minimo", "cierre"]] > 0).all().all()
    factor = ratio["cierre"].iloc[0] / sin_ajustar["cierre"].iloc[0]
    assert np.isclose(factor, cambios[0]["factor"] * cambios[1]["factor"])
    assert np.allclose(ratio["maximo"].iloc[:30] / sin_ajustar["maximo"].iloc[:30], factor)
    # la serie por diferencia NO conserva el %: por eso no vale tal cual para ATLAS
    assert not np.allclose(por_diferencia["cierre"].pct_change().to_numpy()[1:31], retornos[1:31])


def test_sin_cambios_de_contrato_la_serie_no_cambia_y_el_ruido_de_coma_flotante_no_es_un_roll():
    sin_ajustar, _, _, _, _ = _contratos(rolls=())
    ruido = sin_ajustar.assign(cierre=sin_ajustar["cierre"].astype("float32").astype("float64"))
    ratio, cambios = ratio_desde_diferencia(sin_ajustar, ruido[["fecha", "cierre"]])
    assert cambios == [] and np.allclose(ratio["cierre"], sin_ajustar["cierre"])


def test_series_que_no_casan_se_rechazan_sin_rellenar():
    sin_ajustar, por_diferencia, _, _, _ = _contratos()
    with pytest.raises(ErrorRetroajuste, match="no tienen las mismas fechas"):
        ratio_desde_diferencia(sin_ajustar, por_diferencia.drop(index=10))
    otra = por_diferencia.assign(apertura=por_diferencia["apertura"] * 1.01)
    with pytest.raises(ErrorRetroajuste, match="no son el mismo continuo"):
        ratio_desde_diferencia(sin_ajustar, otra)
    with pytest.raises(ErrorRetroajuste, match="fecha y cierre"):
        ratio_desde_diferencia(sin_ajustar.drop(columns="cierre"), por_diferencia)
    # la víspera de un roll el contrato viejo cierra en negativo (como el CL de abril de 2020)
    caida = -37.63 - sin_ajustar.loc[29, "cierre"]
    negativo, desplazado = sin_ajustar.copy(), por_diferencia.copy()
    negativo.loc[29, ["apertura", "maximo", "minimo", "cierre"]] += caida
    desplazado.loc[29, ["apertura", "maximo", "minimo", "cierre"]] += caida
    with pytest.raises(ErrorRetroajuste, match="precio no positivo"):
        ratio_desde_diferencia(negativo, desplazado)


# ---------------------------------------------------------------- dentro de ATLAS
@pytest.fixture()
def cache(tmp_path, monkeypatch):
    monkeypatch.setenv("ATLAS_DATA_DIR", str(tmp_path))
    return tmp_path


@pytest.fixture()
def proveedores_limpios():
    antes = dict(precios.PROVEEDORES)
    yield
    precios.PROVEEDORES.clear()
    precios.PROVEEDORES.update(antes)
    precios._complementos_cargados, precios._error_complementos = True, None
    sys.modules.pop("atlas.datos.norgate", None)


def _a_csv(df, ruta, cabecera=("Date", "Open", "High", "Low", "Close")):
    df.set_axis(list(cabecera), axis=1).to_csv(ruta, index=False)


def test_proveedor_csv_con_la_pareja_sin_ajustar_y_por_diferencia(cache):
    sin_ajustar, por_diferencia, retornos, _, _ = _contratos()
    (cache / "importados").mkdir()
    _a_csv(sin_ajustar, cache / "importados" / "CL_n.sin_ajustar.csv")
    _a_csv(por_diferencia, cache / "importados" / "CL_n.por_diferencia.csv")
    serie = Serie("csv", "CL_n")
    r = precios.actualizar(serie)
    assert r["estado"] == "ok" and r["barras"] == 90
    leida = precios.cargar(serie)
    assert np.allclose(leida["cierre"].pct_change().to_numpy()[1:], retornos[1:])
    assert precios.calidad(serie)["calidad"] == "futuro_retroajustado_por_el_proveedor"
    # solo uno de los dos archivos: no se adivina nada
    (cache / "importados" / "CL_n.por_diferencia.csv").unlink()
    assert "no existe" in precios.actualizar(Serie("csv", "CL_x"))["detalle"]


def _norgate_simulado(series: dict):
    """Módulo con la forma que se ESPERA de `norgatedata` (índice Date; Open, High, Low, Close...)."""
    modulo = types.ModuleType("norgatedata")
    pedidos = []

    def price_timeseries(simbolo, timeseriesformat=None, **_):
        pedidos.append((simbolo, timeseriesformat))
        if simbolo not in series:
            raise ValueError(f"symbol {simbolo} not found")
        df = series[simbolo]
        return pd.DataFrame({"Open": df["apertura"].to_numpy(), "High": df["maximo"].to_numpy(),
                             "Low": df["minimo"].to_numpy(), "Close": df["cierre"].to_numpy(),
                             "Volume": 1000.0, "Open Interest": 5000.0},
                            index=pd.DatetimeIndex(pd.to_datetime(df["fecha"]), name="Date"))
    modulo.price_timeseries = price_timeseries
    modulo.pedidos = pedidos
    return modulo


def test_proveedor_norgate_con_un_norgatedata_simulado(cache, proveedores_limpios, monkeypatch):
    sin_ajustar, por_diferencia, retornos, _, _ = _contratos()
    simulado = _norgate_simulado({"&CL": sin_ajustar, "&CL_CCB": por_diferencia})
    monkeypatch.setitem(sys.modules, "norgatedata", simulado)
    import atlas.datos.norgate  # noqa: F401  (al importarse registra el proveedor)
    assert precios.PROVEEDORES["norgate"].tipo_serie == "futuro_retroajustado"
    serie = Serie("norgate", "CL")
    r = precios.actualizar(serie)
    assert r["estado"] == "ok" and r["barras"] == 90
    assert simulado.pedidos == [("&CL", "pandas-dataframe"), ("&CL_CCB", "pandas-dataframe")]
    leida = precios.cargar(serie)
    assert np.allclose(leida["cierre"].pct_change().to_numpy()[1:], retornos[1:])
    assert precios.calidad(serie)["calidad"] == "futuro_retroajustado_por_el_proveedor"
    # símbolo que Norgate no tiene: error legible y sin caché inventada
    r = precios.actualizar(Serie("norgate", "XX"))
    assert r["estado"] == "error" and "Norgate no devuelve &XX" in r["detalle"]
    assert precios.cargar(Serie("norgate", "XX")) is None


def test_proveedor_norgate_sin_el_paquete_instalado_lo_dice(cache, proveedores_limpios, monkeypatch):
    monkeypatch.setitem(sys.modules, "norgatedata", None)          # import norgatedata -> ImportError
    import atlas.datos.norgate  # noqa: F401
    r = precios.actualizar(Serie("norgate", "CL"))
    assert r["estado"] == "error" and "norgatedata" in r["detalle"]
