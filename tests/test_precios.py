"""Capa de precios: barras cerradas, limpieza, descargas incompletas, exclusiones, inversión y roll."""
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from atlas.config import Serie, cargar_catalogo
from atlas.datos import almacen, precios, rolls

HOY = date(2026, 11, 26)


def _crudo(filas):
    return pd.DataFrame(filas, columns=["fecha", "apertura", "maximo", "minimo", "cierre"])


# ---------------------------------------------------------------- limpieza
def test_la_barra_en_curso_no_se_guarda():
    df, info = precios._limpiar(_crudo([
        (date(2026, 11, 24), 10, 11, 9, 10.5), (date(2026, 11, 25), 10.5, 12, 10, 11.5),
        (date(2026, 11, 26), 11.5, 12, 11, 11.8)]), HOY, {})
    assert list(df.fecha) == [date(2026, 11, 24), date(2026, 11, 25)]
    assert info["descartadas_en_curso"] == 1 and info["hasta"] == "2026-11-25"


def test_cierres_nulos_cero_o_negativos_se_descartan_y_se_cuentan():
    df, info = precios._limpiar(_crudo([
        (date(2026, 11, 18), 10, 11, 9, 10.5), (date(2026, 11, 19), 10, 11, 9, None),
        (date(2026, 11, 20), 10, 11, 9, 0.0), (date(2026, 11, 23), -14, 5, -17, -3.0),
        (date(2026, 11, 24), 10, 11, 9, 10.0)]), HOY, {})
    assert list(df.fecha) == [date(2026, 11, 18), date(2026, 11, 24)]
    assert info["descartadas_sin_cierre_valido"] == 3


def test_cierre_fuera_del_rango_amplia_el_rango_no_lo_anula():
    """En futuros la liquidación puede quedar fuera del rango de cruces: el rango se amplía.
    (Anularlo dejaba sin ATR al café, el cacao y el algodón y cegaba el ajuste de roll.)"""
    df, info = precios._limpiar(_crudo([
        (date(2026, 5, 4), 173.0, 174.0, 172.0, 175.5),       # cierre por encima del máximo
        (date(2026, 5, 5), 173.0, 174.0, 172.0, 170.0),       # cierre por debajo del mínimo
        (date(2026, 5, 6), 173.0, 174.0, 172.0, 173.5)]), HOY, {})
    assert list(df.maximo) == [175.5, 174.0, 174.0] and list(df.minimo) == [172.0, 170.0, 172.0]
    assert info["barras_con_rango_ampliado"] == 2 and info["barras_con_rango_anulado"] == 0
    assert df.apertura.notna().all()


def test_rango_diario_imposible_se_anula_pero_el_cierre_se_conserva():
    """Caso real del zumo de naranja: máximo = mínimo = 200 con cierre 167,2."""
    df, info = precios._limpiar(_crudo([
        (date(2026, 5, 4), 173.4, 174.0, 172.0, 173.4),
        (date(2026, 5, 5), 200.0, 200.0, 200.0, 167.2),
        (date(2026, 5, 6), 170.4, 171.0, 169.0, 170.4)]), HOY, {})
    mala = df[df.fecha == date(2026, 5, 5)].iloc[0]
    assert np.isnan(mala.maximo) and np.isnan(mala.minimo) and np.isnan(mala.apertura) and mala.cierre == 167.2
    assert info["barras_con_rango_anulado"] == 1
    assert df[df.fecha == date(2026, 5, 4)].iloc[0].maximo == 174.0


def test_fechas_duplicadas_se_funden_y_no_se_rellena_nada():
    df, _ = precios._limpiar(_crudo([
        (date(2026, 11, 20), 10, 11, 9, 10.0), (date(2026, 11, 20), 10, 11, 9, 10.2),
        (date(2026, 11, 24), 10, 11, 9, 10.4)]), HOY, {})
    assert list(df.fecha) == [date(2026, 11, 20), date(2026, 11, 24)]      # el 23 no se inventa
    assert df.cierre.iloc[0] == 10.2


def test_fred_puntos_y_vacios_no_son_datos(monkeypatch):
    class Respuesta:
        text = "observation_date,DGS10\n2026-11-18,4.10\n2026-11-19,.\n2026-11-20,\n2026-11-23,4.20\n"

        def raise_for_status(self):
            pass
    monkeypatch.setattr(precios.requests, "get", lambda *a, **k: Respuesta())
    df, info = precios.descargar_fred("DGS10")
    assert list(df.cierre) == [4.10, 4.20] and info["descartadas_sin_cierre_valido"] == 2
    assert df.maximo.isna().all()


# ---------------------------------------------------------------- caché
@pytest.fixture()
def cache(tmp_path, monkeypatch):
    monkeypatch.setenv("ATLAS_DATA_DIR", str(tmp_path))
    return tmp_path


def _serie_larga(n=300, inicio=date(2025, 1, 1)):
    fechas = [d.date() for d in pd.bdate_range(inicio, periods=n)]
    return pd.DataFrame({"fecha": fechas, "apertura": 100.0, "maximo": 101.0, "minimo": 99.0, "cierre": 100.0})


def _descarga(df):
    return lambda simbolo: (df.copy(), {"desde": str(df.fecha.iloc[0]), "hasta": str(df.fecha.iloc[-1]), "tipo": "FUTURE"})


def test_una_descarga_incompleta_no_sustituye_la_cache(cache, monkeypatch):
    serie, completa = Serie("prueba", "XX=F"), _serie_larga()
    precios.registrar_proveedor("prueba", _descarga(completa), "futuro")
    assert precios.actualizar(serie)["barras"] == 300
    precios.registrar_proveedor("prueba", _descarga(completa.tail(2)), "futuro")
    r = precios.actualizar(serie)
    assert r["estado"] == "error_se_conserva_cache" and "incompleta" in r["detalle"]
    assert len(precios.cargar(serie)) == 300
    precios.registrar_proveedor("prueba", _descarga(completa.iloc[50:]), "futuro")     # historia recortada
    assert precios.actualizar(serie)["estado"] == "error_se_conserva_cache"


def test_si_falla_la_descarga_se_conserva_la_cache(cache, monkeypatch):
    serie = Serie("prueba", "XX=F")
    precios.registrar_proveedor("prueba", _descarga(_serie_larga()), "futuro")
    precios.actualizar(serie)

    def falla(simbolo):
        raise ConnectionError("sin red")
    precios.registrar_proveedor("prueba", falla, "futuro")
    r = precios.actualizar(serie)
    assert r["estado"] == "error_se_conserva_cache" and r["hasta"] == str(_serie_larga().fecha.iloc[-1])
    assert len(precios.cargar(serie)) == 300
    assert precios.actualizar(Serie("prueba", "NUNCA=F"))["estado"] == "error"           # sin caché previa


def test_leer_no_crea_la_carpeta_de_datos(tmp_path, monkeypatch):
    destino = tmp_path / "no_existe"
    monkeypatch.setenv("ATLAS_DATA_DIR", str(destino))
    assert precios.cargar(Serie("yahoo", "GC=F")) is None and not destino.exists()


def test_exclusiones_declaradas_y_corte(cache):
    cat = cargar_catalogo()
    df = _serie_larga(10, date(2020, 4, 15))                 # incluye el 2020-04-21, excluido para CL=F
    almacen.guardar("precios", "yahoo_CL=F", df.assign(fecha=df.fecha.astype(str)))
    leida = precios.cargar(Serie("yahoo", "CL=F"), cat, ajustar_roll=False)
    assert date(2020, 4, 21) not in set(leida.fecha) and len(leida) == 9
    assert date(2020, 4, 21) in set(precios.cargar(Serie("yahoo", "CL=F"), None, ajustar_roll=False).fecha)
    cortada = precios.cargar(Serie("yahoo", "CL=F"), cat, corte=date(2020, 4, 20), ajustar_roll=False)
    assert cortada.fecha.max() == date(2020, 4, 17)          # solo barras anteriores al corte


def test_inversion_1_x_intercambia_maximo_y_minimo(cache):
    df = pd.DataFrame({"fecha": ["2026-11-20", "2026-11-23"], "apertura": [np.nan, np.nan],
                       "maximo": [160.0, np.nan], "minimo": [0.0, np.nan], "cierre": [158.0, 160.0]})
    almacen.guardar("precios", "fred_DEXJPUS", df)
    inv = precios.cargar(Serie("fred", "DEXJPUS", invertir=True))
    assert inv.cierre.iloc[0] == pytest.approx(1 / 158.0) and inv.cierre.iloc[1] == pytest.approx(1 / 160.0)
    assert inv.minimo.iloc[0] == pytest.approx(1 / 160.0)     # el mínimo invertido es 1/máximo
    assert np.isnan(inv.maximo.iloc[0])                       # 1/0 no es infinito: es «sin dato»
    assert not np.isinf(inv[["apertura", "maximo", "minimo", "cierre"]].to_numpy(dtype=float)).any()


# ---------------------------------------------------------------- ajuste de roll
def _continuo(saltos: dict[date, float], inicio=date(2024, 1, 2), dias=400, ruido=0.004, semilla=7):
    """Serie continua fabricada: paseo suave y, en las fechas dadas, un hueco de apertura (roll)."""
    rng = np.random.default_rng(semilla)          # semilla fija: el test es determinista
    fechas = [d.date() for d in pd.bdate_range(inicio, periods=dias)]
    filas, cierre = [], 100.0
    for f in fechas:
        apertura = cierre * (1 + saltos.get(f, 0.0))
        nuevo = apertura * (1 + rng.normal(0, ruido))
        filas.append((f, apertura, max(apertura, nuevo) * 1.002, min(apertura, nuevo) * 0.998, nuevo))
        cierre = nuevo
    return _crudo(filas)


def test_un_roll_dentro_de_su_ventana_se_detecta_y_se_retroajusta():
    roll = date(2024, 9, 26)                                   # NG: ventana del 24 del mes anterior al 2
    df = _continuo({roll: 0.08})
    ajustada, lista = rolls.ajustar(df, "NG=F")
    assert [r["fecha"] for r in lista] == [roll] and lista[0]["hueco_pct"] == pytest.approx(8.0, abs=0.01)
    antes, despues = df.fecha < roll, df.fecha >= roll
    # el contrato actual conserva sus precios; la historia se multiplica por el ratio
    assert (ajustada.cierre[despues] == df.cierre[despues]).all()
    assert np.allclose(ajustada.cierre[antes], df.cierre[antes] * 1.08)
    # el salto desaparece del rendimiento y los demás rendimientos no cambian
    r_crudo, r_ajustado = df.cierre.pct_change(), ajustada.cierre.pct_change()
    i = df.index[df.fecha == roll][0]
    assert abs(r_crudo[i]) > 0.06 and abs(r_ajustado[i]) < 0.02
    otros = df.index != i
    assert np.allclose(r_crudo[otros][1:], r_ajustado[otros][1:])


def test_un_hueco_fuera_de_la_ventana_es_un_movimiento_real():
    df = _continuo({date(2024, 9, 12): 0.08})                 # día 12: fuera de la ventana de NG
    ajustada, lista = rolls.ajustar(df, "NG=F")
    assert lista == [] and ajustada.equals(df)


def test_curva_plana_exige_tres_atr():
    roll = date(2024, 5, 29)                                   # ventana de metales: del 22 al 4
    pequeno = _continuo({roll: 0.012})                         # ~1,5 ATR: en el oro no se ajusta
    assert rolls.ajustar(pequeno, "GC=F")[1] == []
    assert len(rolls.ajustar(_continuo({roll: 0.05}), "GC=F")[1]) == 1


def test_simbolo_sin_regla_queda_sin_ajustar():
    df = _continuo({date(2024, 9, 26): 0.08})
    ajustada, lista = rolls.ajustar(df, "XX=F")
    assert rolls.regla_de("XX=F") is None and lista == [] and ajustada is df


def test_la_deteccion_no_depende_del_futuro():
    """Sin look-ahead: dentro de una ventana se toma el PRIMER hueco que cumple, no el mayor.
    Con dos huecos en la misma ventana (6 % el día 25 y 9 % el día 30), elegir el mayor haría
    que la decisión sobre el día 25 dependiera de lo que ocurre el 30."""
    df = _continuo({date(2024, 3, 26): 0.06, date(2024, 9, 25): 0.06, date(2024, 9, 30): 0.09,
                    date(2025, 2, 25): 0.09}, dias=420)
    completos = rolls.detectar(df, rolls.regla_de("NG=F"))
    assert [r["fecha"] for r in completos] == [date(2024, 3, 26), date(2024, 9, 25), date(2025, 2, 25)]
    for corte in (date(2024, 3, 27), date(2024, 9, 26), date(2024, 9, 27), date(2024, 10, 3), date(2025, 1, 15)):
        parcial = rolls.detectar(df[df.fecha < corte], rolls.regla_de("NG=F"))
        assert parcial == [r for r in completos if r["fecha"] < corte], corte


def test_una_barra_de_suceso_no_es_un_roll():
    """Un hueco con una sesión de rango enorme (noticia) dentro de la ventana no se ajusta."""
    roll = date(2024, 9, 26)
    df = _continuo({roll: 0.08})
    i = df.index[df.fecha == roll][0]
    df.loc[i, "maximo"] = df.loc[i, "apertura"] * 1.10          # rango del día: ~10 % (muchos ATR)
    df.loc[i, "minimo"] = df.loc[i, "apertura"] * 0.99
    assert rolls.detectar(df, rolls.regla_de("NG=F")) == []
    assert len(rolls.detectar(_continuo({roll: 0.08}), rolls.regla_de("NG=F"))) == 1


def test_un_hueco_de_datos_no_es_un_roll():
    """Caso real del paladio (2008): un mes sin barras y una caída del 23 % no es un cambio de contrato."""
    roll = date(2024, 9, 26)
    df = _continuo({roll: -0.20})
    con_hueco = df[(df.fecha < roll - timedelta(days=20)) | (df.fecha >= roll)].reset_index(drop=True)
    assert rolls.detectar(con_hueco, rolls.regla_de("NG=F")) == []
    assert len(rolls.detectar(df, rolls.regla_de("NG=F"))) == 1


def test_exclusion_mas_roll_no_borra_un_movimiento_real(cache):
    """Caso real del petróleo (abril de 2020): al excluir la barra del 21-abr, el hueco entre el
    17 y el 22 no puede tomarse por un roll (borraba el desplome)."""
    cat = cargar_catalogo()
    df = _continuo({date(2020, 4, 22): -0.28}, inicio=date(2019, 6, 3), dias=260)
    assert date(2020, 4, 21) in set(df.fecha) and date(2020, 4, 22) in set(df.fecha)
    sin_lunes = df[df.fecha != date(2020, 4, 20)]              # la barra de cierre negativo ya se descartó al descargar
    almacen.guardar("precios", "yahoo_CL=F", sin_lunes.assign(fecha=sin_lunes.fecha.astype(str)), tipo_serie="futuro")
    cruda = precios.cargar(Serie("yahoo", "CL=F"), cat, ajustar_roll=False)
    ajustada = precios.cargar(Serie("yahoo", "CL=F"), cat)
    assert date(2020, 4, 21) not in set(ajustada.fecha)

    def caida(serie):
        s = serie.set_index("fecha").cierre
        return s[date(2020, 4, 22)] / s[date(2020, 4, 17)] - 1
    assert caida(cruda) < -0.2 and caida(ajustada) == pytest.approx(caida(cruda))


def test_cargar_aplica_el_ajuste_y_declara_la_calidad(cache):
    roll = date(2024, 9, 26)
    df = _continuo({roll: 0.08})
    for simbolo in ("NG=F", "XX=F", "GC=F"):
        almacen.guardar("precios", f"yahoo_{simbolo}", df.assign(fecha=df.fecha.astype(str)), tipo_serie="futuro")
    cruda = precios.cargar(Serie("yahoo", "NG=F"), ajustar_roll=False)
    ajustada = precios.cargar(Serie("yahoo", "NG=F"))
    assert ajustada.cierre.iloc[0] == pytest.approx(cruda.cierre.iloc[0] * 1.08)
    assert precios.calidad(Serie("yahoo", "NG=F"))["calidad"] == "futuro_continuo_ajuste_parcial_de_roll"
    assert precios.calidad(Serie("yahoo", "XX=F"))["calidad"] == "futuro_continuo_sin_ajuste_de_roll"
    assert precios.calidad(Serie("yahoo", "GC=F"))["calidad"] == "futuro_continuo_curva_plana_casi_sin_ajuste_de_roll"


def test_todos_los_futuros_usados_para_estadisticas_tienen_regla_de_roll():
    cat = cargar_catalogo()
    sin_regla = sorted(a.id for a in cat.activos
                       if a.serie_cierres.simbolo.endswith("=F") and rolls.regla_de(a.serie_cierres.simbolo) is None)
    assert sin_regla == []


# ---------------------------------------------------------------- proveedores enchufables
@pytest.fixture()
def proveedores_limpios():
    antes = dict(precios.PROVEEDORES)
    yield
    precios.PROVEEDORES.clear()
    precios.PROVEEDORES.update(antes)
    precios._complementos_cargados, precios._error_complementos = True, None


def test_proveedores_incluidos_cubren_el_catalogo():
    cat = cargar_catalogo()
    assert {s.proveedor for s in cat.series()} <= set(precios.PROVEEDORES)
    assert {"yahoo", "fred", "csv"} <= set(precios.PROVEEDORES)


def test_proveedor_registrado_de_futuros_retroajustados(cache, proveedores_limpios):
    """Un proveedor nuevo se usa sin tocar nada más: se descarga, se guarda, NO recibe el ajuste
    de roll local y se declara como retroajustado por el proveedor."""
    roll = date(2024, 9, 26)
    df = _continuo({roll: 0.08})                    # con un «salto» que ATLAS ajustaría si fuera Yahoo
    precios.registrar_proveedor("databento_prueba", lambda simbolo: (df.copy(), {"nota": simbolo}),
                                tipo_serie="futuro_retroajustado")
    serie = Serie("databento_prueba", "NG=F")
    assert precios.actualizar(serie) == {"estado": "ok", "barras": len(df), "desde": str(df.fecha.iloc[0]),
                                         "hasta": str(df.fecha.iloc[-1])}
    leida = precios.cargar(serie)
    assert np.allclose(leida.cierre, df.cierre)      # intacta: el proveedor ya la entrega ajustada
    assert precios.calidad(serie)["calidad"] == "futuro_retroajustado_por_el_proveedor"
    # el mismo dato servido como futuro sin ajustar sí recibe el ajuste local
    precios.registrar_proveedor("crudo_prueba", lambda simbolo: (df.copy(), {}), tipo_serie="futuro")
    precios.actualizar(Serie("crudo_prueba", "NG=F"))
    assert precios.cargar(Serie("crudo_prueba", "NG=F")).cierre.iloc[0] == pytest.approx(df.cierre.iloc[0] * 1.08)
    assert precios.calidad(Serie("crudo_prueba", "NG=F"))["calidad"] == "futuro_continuo_ajuste_parcial_de_roll"


def test_proveedor_desconocido_da_error_claro(cache):
    r = precios.actualizar(Serie("norgate", "CL"))
    assert r["estado"] == "error" and "proveedor de precios desconocido" in r["detalle"] and "csv" in r["detalle"]
    with pytest.raises(ValueError):
        precios.registrar_proveedor("x", lambda s: None, tipo_serie="inventado")


@pytest.mark.parametrize("cabecera", ["fecha,apertura,maximo,minimo,cierre", "Date,Open,High,Low,Close"])
def test_proveedor_csv_importa_un_archivo_propio(cache, cabecera):
    carpeta = cache / "importados"
    carpeta.mkdir()
    lineas = [cabecera] + [f"2026-0{m}-1{d},70.1,71.5,69.8,70.{d}" for m in (1, 2, 3) for d in range(0, 9)]
    (carpeta / "CL_retro.csv").write_text("\n".join(lineas), encoding="utf-8")
    serie = Serie("csv", "CL_retro")
    r = precios.actualizar(serie)
    assert r["estado"] == "ok" and r["barras"] == 27 and r["desde"] == "2026-01-10"
    leida = precios.cargar(serie)
    assert list(leida.columns) == ["fecha", "apertura", "maximo", "minimo", "cierre"]
    assert leida.maximo.iloc[0] == 71.5 and leida.cierre.iloc[3] == 70.3
    assert precios.calidad(serie)["calidad"] == "futuro_retroajustado_por_el_proveedor"


def test_proveedor_csv_sin_archivo_o_sin_columnas(cache):
    assert "no existe" in precios.actualizar(Serie("csv", "FALTA"))["detalle"]
    (cache / "importados").mkdir()
    (cache / "importados" / "MAL.csv").write_text("dia,precio\n2026-01-02,70\n", encoding="utf-8")
    assert "columnas fecha y cierre" in precios.actualizar(Serie("csv", "MAL"))["detalle"]


def test_proveedores_de_la_variable_de_entorno(cache, proveedores_limpios, tmp_path, monkeypatch):
    """ATLAS_PROVEEDORES=modulo carga un módulo propio que registra su proveedor."""
    (tmp_path / "mi_proveedor_atlas.py").write_text(
        "import pandas as pd\n"
        "from datetime import date\n"
        "from atlas.datos import precios\n"
        "def descargar(simbolo):\n"
        "    fechas = [d.date() for d in pd.bdate_range('2026-01-05', periods=30)]\n"
        "    return pd.DataFrame({'fecha': fechas, 'apertura': 50.0, 'maximo': 51.0, 'minimo': 49.0, 'cierre': 50.5}), {}\n"
        "precios.registrar_proveedor('mio', descargar, tipo_serie='futuro_retroajustado')\n", encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setenv("ATLAS_PROVEEDORES", "mi_proveedor_atlas")
    precios._complementos_cargados = False
    assert precios.actualizar(Serie("mio", "ZC"))["barras"] == 30
    assert precios.cargar(Serie("mio", "ZC")).cierre.iloc[-1] == 50.5


# ---------------------------------------------------------------- revisión de la versión 2
def test_un_proveedor_externo_pasa_por_las_mismas_reglas_de_limpieza(cache, proveedores_limpios):
    """Barra de hoy, cierre negativo, filas desordenadas, duplicado y fechas como Timestamp: nada de
    eso se guarda, y `desde`/`hasta` son la primera y la última fecha reales."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    hoy = datetime.now(ZoneInfo("America/New_York")).date()
    fechas = [hoy - timedelta(days=d) for d in (3, 9, 6, 0, 6, 12)]          # desordenadas, hoy y un duplicado
    crudo = pd.DataFrame({"fecha": pd.to_datetime(fechas), "apertura": 50.0, "maximo": 51.0, "minimo": 49.0,
                          "cierre": [50.5, 50.1, -3.0, 50.9, 50.3, 50.0]})
    precios.registrar_proveedor("sucio", lambda simbolo: (crudo.copy(), {}), tipo_serie="futuro_retroajustado")
    r = precios.actualizar(Serie("sucio", "X"))
    assert r["estado"] == "ok" and r["barras"] == 4
    assert r["desde"] == str(hoy - timedelta(days=12)) and r["hasta"] == str(hoy - timedelta(days=3))
    leida = precios.cargar(Serie("sucio", "X"))
    assert list(leida.fecha) == sorted(leida.fecha) and not leida.fecha.duplicated().any()
    assert hoy not in set(leida.fecha) and (leida.cierre > 0).all()
    assert leida[leida.fecha == hoy - timedelta(days=6)].cierre.iloc[0] == 50.3   # del duplicado queda el válido


def test_un_proveedor_externo_puede_dar_solo_cierres(cache, proveedores_limpios):
    df = pd.DataFrame({"fecha": [d.date() for d in pd.bdate_range("2026-01-05", periods=20)], "cierre": 10.0})
    precios.registrar_proveedor("solo_cierre", lambda simbolo: (df.copy(), None), tipo_serie="contado")
    assert precios.actualizar(Serie("solo_cierre", "X"))["barras"] == 20
    leida = precios.cargar(Serie("solo_cierre", "X"))
    assert leida.maximo.isna().all() and (leida.cierre == 10.0).all()
    precios.registrar_proveedor("roto", lambda simbolo: (pd.DataFrame({"dia": [1]}), {}))
    assert "columnas fecha y cierre" in precios.actualizar(Serie("roto", "X"))["detalle"]


def test_aviso_si_el_proveedor_trae_cierres_no_positivos(cache):
    """Una serie retroajustada por DIFERENCIA puede tener precios negativos: se descartan y se dice."""
    carpeta = cache / "importados"
    carpeta.mkdir()
    lineas = ["fecha,cierre"] + [f"2026-01-{d:02d},{-5 if d < 8 else 40}" for d in range(5, 25)]
    (carpeta / "DIF.csv").write_text("\n".join(lineas), encoding="utf-8")
    r = precios.actualizar(Serie("csv", "DIF"))
    assert r["estado"] == "ok" and r["barras"] == 17 and "3 barras descartadas" in r["aviso"]


def test_los_proveedores_de_la_variable_de_entorno_se_cargan_bien_con_varios_hilos(cache, proveedores_limpios,
                                                                                    tmp_path, monkeypatch):
    """`atlas actualizar` usa 4 hilos: un módulo que tarda en importarse no puede dejar a los demás
    hilos sin proveedor."""
    from concurrent.futures import ThreadPoolExecutor
    (tmp_path / "proveedor_lento_atlas.py").write_text(
        "import time\nimport pandas as pd\nfrom atlas.datos import precios\ntime.sleep(0.4)\n"
        "def descargar(simbolo):\n"
        "    fechas = [d.date() for d in pd.bdate_range('2026-01-05', periods=30)]\n"
        "    return pd.DataFrame({'fecha': fechas, 'cierre': 50.5}), {}\n"
        "precios.registrar_proveedor('lento', descargar, tipo_serie='contado')\n", encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setenv("ATLAS_PROVEEDORES", "proveedor_lento_atlas")
    precios._complementos_cargados = False
    with ThreadPoolExecutor(max_workers=4) as ex:
        resultados = list(ex.map(precios.actualizar, [Serie("lento", f"S{i}") for i in range(4)]))
    assert [r["estado"] for r in resultados] == ["ok"] * 4


def test_modulo_de_proveedores_inexistente_da_error_claro(cache, proveedores_limpios, monkeypatch):
    monkeypatch.setenv("ATLAS_PROVEEDORES", "no_existe_este_modulo_atlas")
    precios._complementos_cargados = False
    for _ in range(2):                                   # el error se repite en cada serie, no solo en la primera
        r = precios.actualizar(Serie("yahoo", "GC=F"))
        assert r["estado"] == "error" and "ATLAS_PROVEEDORES" in r["detalle"] and "no_existe_este_modulo_atlas" in r["detalle"]
