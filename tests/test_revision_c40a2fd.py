"""Tests de la revisión independiente del commit c40a2fd (tercera ronda, punto 7).

Cada test fija un hallazgo confirmado de esa revisión: un defecto nuevo, una corrección que no
surtía efecto o un test anterior que no protegía lo que decía.
"""
import copy
import json
import threading
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

from atlas import cli, config, sesgo
from atlas.calculo.cot_casos import senales_actuales
from atlas.config import ReglasNoValidas, Serie, cargar_catalogo, cargar_reglas
from atlas.datos import almacen, precios
from atlas.datos.publicaciones import corte_con_retraso, informe_de_la_semana, publicacion
from atlas.estado import proximo_informe
from atlas.sesgo import calcular, informe_esperado, instante_de_corte, resumen

from .conftest import precios_fixture
from .test_cli import _ejecutar, cache  # noqa: F401  (fixture de caché temporal)
from .test_cot_casos import _escenario_extremo_actual
from .test_sesgo import _cot_real, _datos

REGLAS = cargar_reglas()


@pytest.fixture(scope="module")
def series():
    return {n: precios_fixture(n) for n in ("GC", "DXY", "ZB", "DGS10", "ES_FUT", "GSPC")}


@pytest.fixture(scope="module")
def oro(series):
    return _datos("GC", _cot_real("GC"), series["GC"], series["GC"], series)


def _utc(texto: str) -> datetime:
    return datetime.fromisoformat(texto).replace(tzinfo=timezone.utc)


# ================================================================ calendario: informe esperado
def test_informe_esperado_en_las_navidades_con_la_nochebuena_cerrada(oro):
    """La corrección anterior tomaba «la publicación más temprana de lunes y martes». Acertaba en
    2008 y 2020 (informe fechado en lunes) y fallaba en 2014 (fechado en martes): el 30-dic-2014
    daba por atrasado un COT que estaba completo y dejaba todos los activos en NEUTRAL."""
    reales = set(pd.to_datetime(oro.cot["fecha_informe"]).dt.date)
    assert {date(2008, 12, 22), date(2014, 12, 23), date(2020, 12, 21)} <= reales
    assert not {date(2008, 12, 23), date(2014, 12, 22), date(2020, 12, 22)} & reales
    # 2008 y 2020: fechado el lunes y publicado el lunes siguiente a las 15:30 de Nueva York
    assert informe_esperado(_utc("2008-12-29T20:29")) == date(2008, 12, 16)
    assert informe_esperado(_utc("2008-12-29T20:31")) == date(2008, 12, 22)
    assert informe_esperado(_utc("2020-12-28T20:29")) == date(2020, 12, 15)
    assert informe_esperado(_utc("2020-12-28T20:31")) == date(2020, 12, 21)
    # 2014: fechado el martes 23 y publicado el martes 30; el lunes 29 todavía no se espera nada
    assert informe_esperado(_utc("2014-12-29T20:31")) == date(2014, 12, 16)
    assert informe_esperado(_utc("2014-12-30T20:29")) == date(2014, 12, 16)
    assert informe_esperado(_utc("2014-12-30T20:31")) == date(2014, 12, 23)
    r = calcular(oro, "2014-12-30", REGLAS)
    assert r["cot"]["estado"] != "sin_datos", r["cot"]
    # Navidad de 2026 (viernes): lunes y martes dan la misma publicación; se espera el martes
    assert informe_esperado(_utc("2026-12-28T20:29")) == date(2026, 12, 15)
    assert informe_esperado(_utc("2026-12-28T21:31")) == date(2026, 12, 22)


def test_el_informe_esperado_nunca_va_por_delante_de_los_informes_reales(oro):
    """Con la serie real del oro: en ningún instante se espera un informe posterior (más el margen)
    al último que la CFTC tenía publicado, salvo en las correcciones y cierres ya conocidos."""
    margen = timedelta(days=int(REGLAS["frescura"]["tolerancia_informe_dias"]))
    cot = oro.cot[pd.to_datetime(oro.cot["fecha_informe"]).dt.date >= date(2005, 1, 1)]
    informes = list(pd.to_datetime(cot["fecha_informe"]).dt.date)
    conocidas = {2007, 2012, 2013, 2019}        # años con falsas alarmas anteriores a esta revisión
    falsas = set()
    for i in range(1, len(informes)):
        instante = publicacion(informes[i])[1] - timedelta(minutes=1)       # justo antes de publicarse
        esperado = informe_esperado(instante)
        if esperado is not None and informes[i - 1] < esperado - margen:
            falsas.add(instante.year)
    assert falsas <= conocidas, sorted(falsas - conocidas)


def test_proximo_informe_y_informe_esperado_usan_el_mismo_calendario():
    """Antes, tras publicarse el informe del lunes 21-dic-2020 se anunciaba como «próximo» uno del
    martes 22 que nunca existió."""
    assert informe_de_la_semana(date(2020, 12, 22)) == date(2020, 12, 21)
    assert informe_de_la_semana(date(2014, 12, 23)) == date(2014, 12, 23)
    assert informe_de_la_semana(date(2023, 7, 4)) == date(2023, 7, 3)            # martes festivo
    proximo = proximo_informe(_utc("2020-12-28T21:00"))
    assert (proximo["informe"], proximo["se_publica"]) == ("2020-12-29", "2021-01-04")
    antes = proximo_informe(_utc("2020-12-28T20:00"))
    assert (antes["informe"], antes["se_publica"]) == ("2020-12-21", "2020-12-28")


def test_un_informe_corregido_despues_por_la_cftc_se_distingue_de_una_cache_atrasada(oro):
    """El informe del 27-nov-2012 se publicó el 30 y la CFTC lo corrigió el 5-dic. El dato original
    no se conserva, así que el 2-dic ATLAS no puede usarlo: lo dice, en vez de parecer un olvido."""
    corte_dt, corte = instante_de_corte("2012-12-02")
    cot = sesgo._factor_cot(oro, corte_dt, corte, REGLAS)
    assert (cot["estado"], cot["motivo"]) == ("sin_datos", "cot_atrasado")
    assert cot["detalle"] == "informe_corregido_despues_por_la_cftc" and cot["informe_esperado"] == "2012-11-27"
    corte_dt, corte = instante_de_corte("2012-12-07")                              # ya corregido
    assert sesgo._factor_cot(oro, corte_dt, corte, REGLAS).get("motivo") != "cot_atrasado"


# ================================================================ retraso de publicación de FRED
@pytest.mark.parametrize("corte,visto", [
    ("2026-11-21", "2026-11-20"),    # sábado: el dato del viernes sale el lunes
    ("2026-11-22", "2026-11-20"),    # domingo (todos los cortes del backtest por defecto lo son)
    ("2026-11-23", "2026-11-20"),    # lunes: sale hoy por la tarde, aún no se da por conocido
    ("2026-11-24", "2026-11-23"),    # martes: el del viernes ya se conoce; el del lunes, no
    ("2026-11-25", "2026-11-24"),
    ("2026-11-27", "2026-11-25"),    # viernes tras Acción de Gracias (jueves festivo)
    ("2026-01-20", "2026-01-16"),    # martes tras un lunes festivo: el del viernes sale hoy
])
def test_retraso_en_dias_habiles(corte, visto):
    """`visto` es la primera fecha cuyas barras NO se conocen: se usan las anteriores."""
    assert corte_con_retraso(date.fromisoformat(corte), habiles=1) == date.fromisoformat(visto)


def test_retraso_en_dias_naturales_y_series_sin_retraso():
    corte = date(2026, 11, 23)
    assert corte_con_retraso(corte) == corte and corte_con_retraso(corte, dias=7) == date(2026, 11, 16)
    assert corte_con_retraso(corte, dias=7, habiles=1) == date(2026, 11, 13)
    assert Serie("yahoo", "GC=F").corte_de_datos(corte) == corte
    assert Serie("fred", "DGS10", retraso_habiles=1).corte_de_datos(corte) == date(2026, 11, 20)
    assert Serie("fred", "DEXUSEU", retraso_dias=7).corte_de_datos(corte) == date(2026, 11, 16)


def test_el_catalogo_declara_el_retraso_de_todas_las_series_de_fred():
    cat = cargar_catalogo()
    tipos = cat.referencias_valoracion["TIPOS"]["serie"]
    assert (tipos.proveedor, tipos.retraso_dias, tipos.retraso_habiles) == ("fred", 0, 1)
    de_fred = {a.id: a.referencia for a in cat.activos if a.referencia and a.referencia.proveedor == "fred"}
    assert set(de_fred) == {"EUR", "GBP", "JPY", "AUD", "NZD", "CAD", "CHF", "MXN"}
    assert all(s.retraso_dias == 7 for s in de_fred.values())
    sin_retraso = [s for s in cat.series() if s.proveedor != "fred"]
    assert sin_retraso and all(s.retraso_dias == 0 and s.retraso_habiles == 0 for s in sin_retraso)


@pytest.mark.parametrize("corte,ultima_barra_de_tipos", [
    ("2026-11-23", "2026-11-19"),    # lunes: con el retraso de 1 día natural se usaba el viernes 20
    ("2026-11-22", "2026-11-19"),    # domingo: ídem
    ("2026-11-24", "2026-11-20"),
    ("2026-11-25", "2026-11-23"),
])
def test_la_valoracion_real_aplica_el_retraso_del_catalogo(cache, capsys, corte, ultima_barra_de_tipos):  # noqa: F811
    """De punta a punta por el CLI: si alguien quita el retraso del cableado (catálogo ->
    cargar_referencias -> valoración), este test falla. Antes solo se probaba la función suelta."""
    _, r = _ejecutar(capsys, "sesgo", "GC", "--fecha", corte)
    assert r["valoracion"]["componentes"]["TIPOS"]["fecha"] == ultima_barra_de_tipos
    assert r["valoracion"]["componentes"]["DXY"]["fecha"] >= ultima_barra_de_tipos       # Yahoo no lleva retraso


def test_los_casos_cot_reales_aplican_el_retraso_de_la_serie_de_cierres(series, monkeypatch):
    """EUR mide sus casos con el tipo de cambio de FRED (7 días de retraso): el corte de datos
    llega a `senales_actuales` y `datos.cierres_hasta` solo cuenta lo que ya se conocía."""
    eur = _datos("EUR", _cot_real("EUR"), precios_fixture("EUR_FUT"), precios_fixture("DEXUSEU"), series)
    assert eur.activo.serie_cierres.retraso_dias == 7
    recibido = {}
    original = sesgo.senales_actuales

    def espia(tabla, casos, corte, reglas, corte_datos=None):
        recibido["corte_datos"] = corte_datos
        return original(tabla, casos, corte, reglas, corte_datos=corte_datos)
    monkeypatch.setattr(sesgo, "senales_actuales", espia)
    r = calcular(eur, "2026-11-20", REGLAS)
    assert recibido["corte_datos"] == date(2026, 11, 13)
    assert r["datos"]["cierres_hasta"] < "2026-11-13" <= r["datos"]["precio_hasta"]


def test_la_caducidad_usa_el_corte_real_aunque_los_precios_lleguen_tarde():
    """El test anterior comparaba dos listas sin ninguna señal caducada. Aquí la de 4 semanas
    caduca: con un corte de datos muy anterior sigue caducada (la caducidad mira el calendario,
    no los precios)."""
    tabla, casos = _escenario_extremo_actual(6)
    corte = tabla.fecha_publicacion.iloc[-1] + timedelta(days=1)
    for corte_datos in (None, corte, corte - timedelta(days=400)):
        senales = senales_actuales(tabla, casos, corte, REGLAS, corte_datos=corte_datos)
        s = {x["horizonte"]: x for x in senales if x["ventana"] == "6M" and x["grupo"] == "commercials"}
        assert s["4s"]["caducada"] and not s["8s"]["caducada"] and not s["3m"]["caducada"], corte_datos


# ================================================================ proveedores externos
@pytest.fixture()
def proveedores_limpios():
    antes = dict(precios.PROVEEDORES)
    yield
    precios.PROVEEDORES.clear()
    precios.PROVEEDORES.update(antes)
    precios._complementos_cargados, precios._error_complementos = True, None


def _barras(n=30, hasta=None):
    hasta = hasta or (datetime.now(ZoneInfo("America/New_York")).date() - timedelta(days=3))
    fechas = [d.date() for d in pd.bdate_range(end=hasta, periods=n)]
    return pd.DataFrame({"fecha": fechas, "apertura": 50.0, "maximo": 51.0, "minimo": 49.0, "cierre": 50.5})


def test_fechas_con_hora_se_rechazan_en_vez_de_adivinar_la_sesion(cache, proveedores_limpios):  # noqa: F811
    """Un proveedor que sella cada sesión con su apertura (17:00 de la víspera en Chicago) hacía
    que la barra EN CURSO se guardara como el cierre de ayer."""
    hoy = datetime.now(ZoneInfo("America/New_York")).date()
    chicago = ZoneInfo("America/Chicago")
    marcas = [datetime(d.year, d.month, d.day, 17, 0, tzinfo=chicago)
              for d in (hoy - timedelta(days=k) for k in range(40, 0, -1))]       # la última es la sesión de hoy
    df = pd.DataFrame({"fecha": marcas, "cierre": [50.0] * 39 + [999.0]})
    precios.registrar_proveedor("con_hora", lambda s: (df.copy(), {"zona_horaria": "America/Chicago"}), "futuro")
    r = precios.actualizar(Serie("con_hora", "X"))
    assert r["estado"] == "error" and "fechas con hora" in r["detalle"]
    assert precios.cargar(Serie("con_hora", "X")) is None
    # marcas a medianoche (con o sin zona) sí son fechas de sesión
    medianoche = _barras()
    medianoche["fecha"] = pd.to_datetime(medianoche["fecha"]).dt.tz_localize("UTC")
    precios.registrar_proveedor("medianoche", lambda s: (medianoche.copy(), {}), "contado")
    assert precios.actualizar(Serie("medianoche", "X"))["barras"] == 30


def test_la_zona_horaria_del_proveedor_decide_que_dia_es_hoy(cache, proveedores_limpios):  # noqa: F811
    """Kiritimati (UTC+14) va siempre al menos un día por delante de Pago Pago (UTC-11): la barra
    de «ayer en Kiritimati» está cerrada allí y todavía en curso en Pago Pago."""
    ayer_k = datetime.now(ZoneInfo("Pacific/Kiritimati")).date() - timedelta(days=1)
    df = pd.DataFrame({"fecha": [ayer_k - timedelta(days=k) for k in range(9, -1, -1)], "cierre": 10.0})
    precios.registrar_proveedor("este", lambda s: (df.copy(), {"zona_horaria": "Pacific/Kiritimati"}), "contado")
    precios.registrar_proveedor("oeste", lambda s: (df.copy(), {"zona_horaria": "Pacific/Pago_Pago"}), "contado")
    este, oeste = precios.actualizar(Serie("este", "X")), precios.actualizar(Serie("oeste", "X"))
    assert este["barras"] == 10 and este["hasta"] == str(ayer_k)
    assert oeste["barras"] < 10 and oeste["hasta"] < str(ayer_k)
    precios.registrar_proveedor("zona_rara", lambda s: (df.copy(), {"zona_horaria": "Marte/Olympus"}), "contado")
    assert "zona_horaria no válida" in precios.actualizar(Serie("zona_rara", "X"))["detalle"]


def test_entradas_mal_formadas_de_un_proveedor_no_pasan_en_silencio(cache, proveedores_limpios):  # noqa: F811
    enteras = pd.DataFrame({"fecha": [20260105, 20260106], "cierre": [1.0, 2.0]})
    precios.registrar_proveedor("enteras", lambda s: (enteras.copy(), {}), "contado")
    r = precios.actualizar(Serie("enteras", "X"))
    assert r["estado"] == "error" and "fechas numéricas" in r["detalle"]            # antes: 1970-01-01
    con_huecos = _barras()
    con_huecos["fecha"] = con_huecos["fecha"].astype(object)
    con_huecos.loc[[3, 7], "fecha"] = None
    precios.registrar_proveedor("sin_fecha", lambda s: (con_huecos.copy(), {}), "contado")
    assert precios.actualizar(Serie("sin_fecha", "X"))["barras"] == 28
    meta = almacen.metadatos("precios", "sin_fecha_X")
    assert (meta["descartadas_sin_fecha"], meta["filas_recibidas"], meta["filas"]) == (2, 30, 28)


def test_lo_que_diga_el_proveedor_no_pisa_los_metadatos_de_atlas(cache, proveedores_limpios):  # noqa: F811
    df = _barras()
    precios.registrar_proveedor("charlatan", lambda s: (df.copy(), {"fuente": "otra", "filas": 99999, "nota": "ok"}),
                                "contado")
    assert precios.actualizar(Serie("charlatan", "X"))["estado"] == "ok"             # antes: TypeError
    meta = almacen.metadatos("precios", "charlatan_X")
    assert (meta["filas"], meta["fuente"], meta["nota"]) == (30, "charlatan:X", "ok")
    with pytest.raises(TypeError):                                                   # ya no es una opción pública
        precios.registrar_proveedor("tramposo", lambda s: (df.copy(), {}), "contado", ya_limpio=True)


def test_de_dos_barras_validas_con_la_misma_fecha_queda_la_ultima(cache, proveedores_limpios):  # noqa: F811
    df = _barras(5)
    doble = pd.concat([df, df.tail(1).assign(cierre=77.0)], ignore_index=True)
    precios.registrar_proveedor("doble", lambda s: (doble.copy(), {}), "contado")
    assert precios.actualizar(Serie("doble", "X"))["barras"] == 5
    assert precios.cargar(Serie("doble", "X")).cierre.iloc[-1] == 77.0


def test_el_aviso_es_para_cierres_no_positivos_no_para_los_festivos(cache):  # noqa: F811
    """El aviso nuevo saltaba en casi todas las descargas normales: contaba también los cierres
    vacíos de los festivos de Yahoo y de FRED."""
    carpeta = cache / "importados"
    carpeta.mkdir()
    (carpeta / "FEST.csv").write_text(
        "\n".join(["fecha,cierre"] + [f"2026-01-{d:02d},{'' if d in (6, 7) else 40}" for d in range(5, 25)]),
        encoding="utf-8")
    r = precios.actualizar(Serie("csv", "FEST"))
    assert r["estado"] == "ok" and r["barras"] == 18 and "aviso" not in r
    meta = almacen.metadatos("precios", "csv_FEST")
    assert (meta["descartadas_sin_cierre_valido"], meta["descartadas_cierre_no_positivo"]) == (2, 0)
    (carpeta / "NEG.csv").write_text(
        "\n".join(["fecha,cierre"] + [f"2026-01-{d:02d},{-5 if d == 6 else 40}" for d in range(5, 25)]),
        encoding="utf-8")
    assert "1 barras descartadas por cierre cero o negativo" in precios.actualizar(Serie("csv", "NEG"))["aviso"]


def test_un_modulo_que_envuelve_a_un_proveedor_incluido_no_bloquea_la_carga(cache, proveedores_limpios,  # noqa: F811
                                                                           tmp_path, monkeypatch):
    """El cerrojo de la carga no era reentrante: un módulo que al importarse pedía `proveedor("csv")`
    se quedaba esperándose a sí mismo y `atlas actualizar` se colgaba sin decir nada."""
    (tmp_path / "envoltorio_atlas.py").write_text(
        "from atlas.datos import precios\n"
        "base = precios.proveedor('csv')\n"
        "def descargar(simbolo):\n"
        "    return base.descargar(simbolo)\n"
        "precios.registrar_proveedor('envuelto', descargar, tipo_serie='futuro_retroajustado')\n", encoding="utf-8")
    (cache / "importados").mkdir()
    _barras().to_csv(cache / "importados" / "Z.csv", index=False)
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setenv("ATLAS_PROVEEDORES", "envoltorio_atlas")
    precios._complementos_cargados = False
    resultado = {}
    hilo = threading.Thread(target=lambda: resultado.update(precios.actualizar(Serie("envuelto", "Z"))), daemon=True)
    hilo.start()
    hilo.join(timeout=20)
    assert not hilo.is_alive(), "la carga de ATLAS_PROVEEDORES se ha quedado bloqueada"
    assert resultado["estado"] == "ok" and resultado["barras"] == 30


def test_al_reentrar_no_se_adelanta_la_carga_de_los_modulos_siguientes(cache, proveedores_limpios,  # noqa: F811
                                                                        tmp_path, monkeypatch):
    """Con dos módulos, si el primero pide un proveedor mientras se importa, el segundo no se carga
    por adelantado desde esa llamada: se respeta el orden de ATLAS_PROVEEDORES."""
    testigo = tmp_path / "orden.txt"
    lineas = ["import sys", "from pathlib import Path", "from atlas.datos import precios",
              "precios.proveedor('csv')",
              f"Path({str(testigo)!r}).write_text(str('segundo_atlas' in sys.modules))"]
    (tmp_path / "primero_atlas.py").write_text(chr(10).join(lineas) + chr(10), encoding="utf-8")
    lineas = ["from atlas.datos import precios",
              "precios.registrar_proveedor('segundo', lambda s: None, tipo_serie='contado')"]
    (tmp_path / "segundo_atlas.py").write_text(chr(10).join(lineas) + chr(10), encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setenv("ATLAS_PROVEEDORES", "primero_atlas, segundo_atlas")
    precios._complementos_cargados = False
    assert precios.proveedor("segundo").nombre == "segundo"
    assert testigo.read_text() == "False"


def test_un_modulo_de_proveedores_que_falla_se_importa_una_sola_vez(cache, proveedores_limpios,  # noqa: F811
                                                                    tmp_path, monkeypatch):
    contador = tmp_path / "importaciones.txt"
    (tmp_path / "roto_atlas.py").write_text(
        f"from pathlib import Path\np = Path({str(contador)!r})\n"
        "p.write_text(p.read_text() + 'x' if p.exists() else 'x')\nraise RuntimeError('clave caducada')\n",
        encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setenv("ATLAS_PROVEEDORES", "roto_atlas")
    precios._complementos_cargados = False
    detalles = [precios.actualizar(Serie("yahoo", f"S{i}"))["detalle"] for i in range(3)]
    assert all("roto_atlas" in d and "clave caducada" in d for d in detalles)       # el error se repite...
    assert contador.read_text() == "x"                                               # ...pero no la importación


# ================================================================ resumen y reglas ilegibles
def test_el_ultimo_recurso_del_resumen_no_tira_lo_que_cambia_el_significado(oro):
    """Si ni recortando avisos cabe (inalcanzable con datos reales), antes se perdían en silencio
    `solicitado` y `sesgo_del_futuro` (en un par invertido quedaba el sesgo del par junto al id
    del futuro) y `reglas_estado`."""
    r = copy.deepcopy(calcular(oro, "2026-11-26", REGLAS, solicitado="XAUUSD"))
    r.update(solicitado="USDXAU", sesgo_del_futuro=r["sesgo"], sesgo="BAJISTA")
    r["reglas"] = {**r["reglas"], "estado": "cambiadas_sin_subir_version", "version": "v" * 500}
    normal = resumen(r)
    assert len(normal["reglas"]) == 32 and "recortado" not in normal                # la versión no desborda el KB
    minimo = resumen(r, max_bytes=420)
    assert minimo["recortado"] is True and "avisos" not in minimo
    assert (minimo["solicitado"], minimo["sesgo"], minimo["sesgo_del_futuro"]) == ("USDXAU", "BAJISTA", "ALCISTA")
    assert minimo["reglas_estado"] == "cambiadas_sin_subir_version" and minimo["reglas_sha"]


@pytest.mark.parametrize("contenido,texto", [
    (None, "no se puede leer el archivo de reglas"),
    ("cot: [sin cerrar\n", "no es YAML válido"),
    ("", "está vacío"),
])
def test_reglas_ilegibles_dan_un_error_json_y_no_una_traza(cache, capsys, tmp_path, monkeypatch, contenido, texto):  # noqa: F811
    ruta = tmp_path / "reglas_rotas.yaml"
    if contenido is not None:
        ruta.write_text(contenido, encoding="utf-8")
    monkeypatch.setenv("ATLAS_REGLAS", str(ruta))
    config.cargar_reglas.cache_clear()
    try:
        with pytest.raises(ReglasNoValidas, match=texto):
            cargar_reglas()
        codigo, r = _ejecutar(capsys, "sesgo", "GC", "--fecha", "2026-11-26")
        assert codigo == 2 and texto in r["error"] and r["reglas"]["estado"] == "no_validas"
        codigo, r = _ejecutar(capsys, "activos")                 # no necesita las reglas, pero lo dice
        assert codigo == 0 and r["total"] == 42 and r["reglas"]["estado"] == "no_validas"
    finally:
        config.cargar_reglas.cache_clear()
