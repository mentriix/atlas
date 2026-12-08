"""Ronda 4, punto 1: universo ampliado (universo.yaml), clasificación y modo sin_cot.

Los tests de datos usan la instantánea congelada `tests/fixtures/cache-2026-11-27` (toda la caché
anterior al 27-nov-2026: 42 futuros, referencias de valoración y las series del universo).
"""
import copy
import json
from datetime import date

import pytest

from atlas import cli, config, sesgo
from atlas.config import ActivoDesconocido, cargar_catalogo, cargar_reglas
from atlas.sesgo import calcular, cargar_datos, combinar_sin_cot, fila_resumen
from atlas.universo import UniversoNoValido, cargar_universo, clasificar, validar_universo

from .conftest import FIXTURES

INSTANTANEA = FIXTURES / "cache-2026-11-27"
# cruces de la lista pública de FundedNext (8-dic) con las dos divisas en el catálogo, sin AUDJPY ni EURJPY
CRUCES_FUNDEDNEXT = {"AUDCAD", "AUDCHF", "AUDNZD", "CADCHF", "CADJPY", "CHFJPY", "EURAUD", "EURCAD", "EURCHF",
                     "EURGBP", "EURNZD", "GBPAUD", "GBPCAD", "GBPCHF", "GBPJPY", "GBPNZD", "NZDCAD", "NZDCHF", "NZDJPY"}
REGLAS_V9 = FIXTURES / "reglas_v9.yaml"
ESCANEO_V9 = FIXTURES.parent.parent / "docs" / "resultados" / "escaneo_v9_2026-11-27.json"
BLOQUE_SIN_COT = """
sesgo_sin_cot:
  pesos:
    valoracion: 1
    estacionalidad: 1
  fuerza_maxima: moderado
  aviso: "sin_cot: sesgo de menor convicción (sin COT: solo estacionalidad y valoración)"
"""


@pytest.fixture()
def congelada(monkeypatch):
    monkeypatch.setenv("ATLAS_DATA_DIR", str(INSTANTANEA))
    sesgo._CACHE_REFERENCIAS.clear()
    yield INSTANTANEA
    sesgo._CACHE_REFERENCIAS.clear()


@pytest.fixture()
def reglas_con_sin_cot(tmp_path, monkeypatch):
    """Las reglas actuales con el bloque `sesgo_sin_cot` (si todavía no lo tienen)."""
    texto = config.ruta_reglas().read_text(encoding="utf-8")
    if "\nsesgo_sin_cot:" not in texto:
        texto += BLOQUE_SIN_COT
    ruta = tmp_path / "reglas.yaml"
    ruta.write_text(texto, encoding="utf-8", newline="\n")
    monkeypatch.setenv("ATLAS_REGLAS", str(ruta))
    config.cargar_reglas.cache_clear()
    yield ruta
    config.cargar_reglas.cache_clear()


def _ejecutar(capsys, *args):
    codigo = cli.main(list(args))
    return codigo, json.loads(capsys.readouterr().out)


# ================================================================ clasificación
@pytest.mark.parametrize("nombre,modo,referencia", [
    ("oro", "futuros", "GC"), ("XAUUSD", "futuros", "GC"), ("GC", "futuros", "GC"), ("xyz:GOLD", "futuros", "GC"),
    ("US500", "futuros", "ES"), ("xyz:SP500", "futuros", "ES"), ("BTC", "futuros", "BTC"), ("ETH", "futuros", "ETH"),
    ("AAPL", "sin_cot", None), ("xyz:AAPL", "sin_cot", None), ("SOL", "sin_cot", None), ("sol-usd", "sin_cot", None),
])
def test_clasificacion(nombre, modo, referencia):
    c = clasificar(nombre)
    assert (c["modo"], c["referencia"]) == (modo, referencia)
    assert c["motivo"] and c["estado"] == "confirmado"
    if modo == "sin_cot":
        assert c["serie"].startswith("yahoo:") and c["origen"] == "universo"


def test_un_simbolo_desconocido_da_error_y_nunca_un_sesgo(capsys):
    with pytest.raises(ActivoDesconocido, match="No está en el catálogo de futuros ni en universo.yaml"):
        clasificar("NO-EXISTE")
    codigo, r = _ejecutar(capsys, "clasificar", "NO-EXISTE")
    assert codigo == 2 and "error" in r and "sesgo" not in r
    codigo, r = _ejecutar(capsys, "sesgo", "NO-EXISTE")
    assert codigo == 2 and "error" in r and "sesgo" not in r


def test_un_simbolo_pendiente_de_confirmar_no_se_calcula(capsys, monkeypatch):
    """Desde el 8-dic no queda ningún pendiente en universo.yaml (HYPE se confirmó): se prueba con uno de prueba."""
    from atlas import universo
    real = cargar_universo()
    pendiente = {"simbolo": "NUEVO", "nombre": "x", "grupo": "cripto", "modo": "sin_cot", "serie": None,
                 "ejecucion": ["hyperliquid"], "estado": "pendiente_de_confirmar", "nota": "sin serie comprobada"}
    uni = universo.validar_universo({"activos": [pendiente]}, cargar_catalogo())
    monkeypatch.setattr(universo, "cargar_universo", lambda *a, **k: uni)
    c = clasificar("NUEVO", universo=uni)
    assert (c["modo"], c["estado"], c["serie"]) == ("sin_cot", "pendiente_de_confirmar", None)
    _, r = _ejecutar(capsys, "sesgo", "NUEVO")
    assert (r["sesgo"], r["estado"], r["motivo"]) == ("NEUTRAL", "sin_datos", "pendiente_de_confirmar")
    assert real.buscar("NUEVO") is None


def test_todos_los_futuros_del_catalogo_se_clasifican_en_modo_futuros_con_su_propio_futuro():
    """Todos los nombres de un futuro salen por el modo futuros con su propio futuro. (Dar prioridad al
    universo sobre el catálogo hoy es equivalente: el validador impide que un nombre esté en los dos.)"""
    cat = cargar_catalogo()
    for a in cat.activos:
        for nombre in (a.id, a.precio.simbolo, *a.alias):
            c = clasificar(nombre)
            assert (c["modo"], c["referencia"], c["invertido"]) == ("futuros", a.id, False), nombre
        for nombre in a.alias_invertidos:
            c = clasificar(nombre)
            assert (c["modo"], c["referencia"], c["invertido"]) == ("futuros", a.id, True), nombre


@pytest.mark.parametrize("entrada,texto", [
    ({"simbolo": "XAUUSD", "nombre": "x", "grupo": "metales", "modo": "sin_cot",
      "serie": {"proveedor": "yahoo", "simbolo": "GC=F"}, "estado": "confirmado"}, "debe ir en modo futuros"),
    ({"simbolo": "MIORO", "nombre": "x", "grupo": "metales", "alias": ["GC"], "modo": "sin_cot",
      "serie": {"proveedor": "yahoo", "simbolo": "X"}, "estado": "confirmado"}, "debe ir en modo futuros"),
    ({"simbolo": "xyz:GOLD", "nombre": "x", "grupo": "metales", "modo": "futuros", "referencia": "ORO",
      "estado": "confirmado"}, "no es un futuro del catálogo"),
    ({"simbolo": "XAUUSD", "nombre": "x", "grupo": "metales", "modo": "futuros", "referencia": "SI",
      "estado": "confirmado"}, "no puede apuntar a SI"),
    ({"simbolo": "AAPL", "nombre": "x", "grupo": "acciones", "modo": "sin_cot", "estado": "confirmado"},
     "sin `serie`"),
    ({"simbolo": "AAPL", "nombre": "x", "grupo": "acciones", "modo": "acciones", "estado": "confirmado"},
     "`modo` debe ser"),
    ({"simbolo": "AAPL", "nombre": "x", "grupo": "acciones", "modo": "sin_cot", "estado": "quizas",
      "serie": {"proveedor": "yahoo", "simbolo": "AAPL"}}, "`estado` debe ser"),
    ({"simbolo": "AAPL", "nombre": "x", "grupo": "acciones", "modo": "sin_cot", "estado": "confirmado",
      "serie": {"proveedor": "yahoo", "simbolo": "AAPL"}, "ejecucion": ["binance"]}, "`ejecucion` solo admite"),
])
def test_universo_mal_escrito_o_en_contradiccion_con_el_catalogo(entrada, texto):
    with pytest.raises(UniversoNoValido, match=texto):
        validar_universo({"activos": [entrada]}, cargar_catalogo())


def test_nombres_repetidos_en_el_universo():
    e = {"simbolo": "AAPL", "nombre": "x", "grupo": "acciones", "modo": "sin_cot", "estado": "confirmado",
         "serie": {"proveedor": "yahoo", "simbolo": "AAPL"}}
    with pytest.raises(UniversoNoValido, match="ya lo usa"):
        validar_universo({"activos": [e, {**e, "simbolo": "APPLE", "alias": ["aapl"]}]}, cargar_catalogo())


def test_el_universo_real_es_valido():
    u = cargar_universo()
    assert {e.simbolo for e in u.sin_cot()} == {"AAPL", "SOL", "XRP", "BNB", "DOGE", "ADA", "TRX", "HYPE",
                                                 "GER40", "xyz:TSLA"}
    assert all(e.serie is not None for e in u.sin_cot())
    assert {e.simbolo for e in u.cruces()} == {"AUDJPY", "EURJPY", *CRUCES_FUNDEDNEXT}
    assert [e.simbolo for e in u.entradas if e.estado == "pendiente_de_confirmar"] == []
    assert all(e.ejecucion for e in u.entradas) and u.comprobado == "2026-12-08"


# ================================================================ combinación sin COT
def _est(direccion=None, estado="valida"):
    return {"estado": estado if direccion else "neutral", "direccion": direccion,
            "vota": direccion is not None and estado == "valida", "desde": "2026-06-15", "hasta": "2026-07-13",
            "anios_a_favor": 11, "anios_total": 15, "media": 0.02}


def _val(direccion=None):
    if direccion is None:
        return {"estado": "en_rango", "direccion": None, "vota": False, "componentes": {}}
    estado = "infravalorado" if direccion == "alcista" else "sobrevalorado"
    return {"estado": estado, "direccion": direccion, "vota": True, "componentes": {"DXY": {"valor": -80.0}},
            "infravalorado_frente_a": ["DXY"], "sobrevalorado_frente_a": ["DXY"]}


def _reglas(**cambios):
    r = copy.deepcopy(cargar_reglas())
    r.setdefault("sesgo_sin_cot", {"pesos": {"valoracion": 1, "estacionalidad": 1}, "fuerza_maxima": "moderado",
                                   "aviso": "sin_cot: sesgo de menor convicción"})
    r["sesgo"]["bajista"] = cambios.get("bajista", {"permitido": True, "minimo_para_sesgo": 2})
    if "pesos" in cambios:
        r["sesgo_sin_cot"]["pesos"] = cambios["pesos"]
    return r


@pytest.mark.parametrize("est,val,sesgo_esperado,motivo", [
    (_est("alcista"), _val("alcista"), "ALCISTA", None),
    (_est("bajista"), _val("bajista"), "BAJISTA", None),
    (_est("alcista"), _val(), "NEUTRAL", "sin_cot_solo_estacionalidad"),
    (_est(), _val("alcista"), "NEUTRAL", "sin_cot_solo_valoracion"),
    (_est(), _val(), "NEUTRAL", "sin_cot_sin_evidencia"),
    (_est("alcista"), _val("bajista"), "NEUTRAL", "sin_cot_estacionalidad_y_valoracion_se_contradicen"),
    (_est("alcista", estado="fragil"), _val("alcista"), "NEUTRAL", "sin_cot_solo_valoracion"),
])
def test_sin_cot_hay_sesgo_solo_si_estacionalidad_y_valoracion_coinciden(est, val, sesgo_esperado, motivo):
    r = combinar_sin_cot(est, val, "acciones", _reglas())
    assert (r["sesgo"], r["motivo_neutral"]) == (sesgo_esperado, motivo)
    assert "cot" not in r["factores"] and r["avisos"][0].startswith("sin_cot: sesgo de menor convicción")
    if sesgo_esperado != "NEUTRAL":
        assert r["fuerza"] == "debil" and abs(r["puntuacion"]) == 2
        assert {e["factor"] for e in r["evidencias_a_favor"]} == {"estacionalidad", "valoracion"}


def test_sin_cot_la_fuerza_nunca_pasa_de_moderado():
    r = combinar_sin_cot(_est("alcista"), _val("alcista"), "acciones", _reglas(pesos={"valoracion": 3, "estacionalidad": 3}))
    assert r["sesgo"] == "ALCISTA" and r["puntuacion"] == 6 and r["fuerza"] == "moderado"


def test_sin_cot_el_bajista_sigue_las_reglas_del_bajista():
    r = combinar_sin_cot(_est("bajista"), _val("bajista"), "acciones",
                         _reglas(bajista={"permitido": False, "minimo_para_sesgo": 2}))
    assert (r["sesgo"], r["motivo_neutral"], r["sesgo_sin_restriccion"]) == ("NEUTRAL", "sesgo_bajista_desactivado", "BAJISTA")
    assert combinar_sin_cot(_est("bajista"), _val("bajista"), "indices", _reglas())["motivo_neutral"] == \
        "el_metodo_no_vende_indices_en_corto"


def test_sin_el_bloque_sesgo_sin_cot_no_se_calcula():
    r = copy.deepcopy(cargar_reglas())
    r.pop("sesgo_sin_cot", None)
    with pytest.raises(config.ReglasNoValidas, match="sesgo_sin_cot"):
        combinar_sin_cot(_est("alcista"), _val("alcista"), "acciones", r)


# ================================================================ Apple con datos congelados
@pytest.mark.parametrize("fecha,sesgo_esperado,motivo,factores", [
    ("2026-06-15", "ALCISTA", None, {"estacionalidad", "valoracion"}),
    ("2026-08-10", "NEUTRAL", "sin_cot_solo_valoracion", {"valoracion"}),
    ("2026-11-16", "NEUTRAL", "sin_cot_solo_estacionalidad", {"estacionalidad"}),
])
def test_apple_con_datos_congelados(congelada, reglas_con_sin_cot, capsys, fecha, sesgo_esperado, motivo, factores):
    codigo, r = _ejecutar(capsys, "sesgo", "AAPL", "--fecha", fecha)
    assert codigo == 0
    assert (r["sesgo"], r["motivo_neutral"], set(r["factores"])) == (sesgo_esperado, motivo, factores)
    assert r["modo"] == "sin_cot" and r["cot"] == "no_aplica" and r["divergencia_fondos"] == "no_aplica"
    assert r["clasificacion"]["modo"] == "sin_cot" and r["clasificacion"]["serie"] == "yahoo:AAPL"
    assert any(a.startswith("sin_cot: sesgo de menor convicción") for a in r["avisos"])
    assert r["datos"]["calidad_cierres"] == "contado" and r["datos"]["cot_informe"] is None
    if sesgo_esperado == "ALCISTA":
        assert r["fuerza"] in ("debil", "moderado")
    _, corto = _ejecutar(capsys, "sesgo", "xyz:AAPL", "--fecha", fecha, "--resumen")
    assert corto["modo"] == "sin_cot" and corto["sesgo"] == r["sesgo"] and corto["cot_estadisticas_validas"] == 0


def test_la_cripto_con_menos_de_15_anos_no_tiene_estacionalidad(congelada, reglas_con_sin_cot, capsys):
    _, r = _ejecutar(capsys, "sesgo", "SOL", "--fecha", "2026-11-20")
    assert r["modo"] == "sin_cot" and r["estacionalidad"]["estado"] == "sin_datos" and r["sesgo"] == "NEUTRAL"
    assert r["motivo_neutral"] in ("sin_cot_sin_evidencia", "sin_cot_solo_valoracion")
    assert any("menos años de historia" in a for a in r["avisos"])


# ================================================================ regresión: los 42 futuros no cambian
def _filas_futuros(reglas):
    cat = cargar_catalogo()
    return {a.id: fila_resumen(calcular(cargar_datos(a, cat, reglas), "2026-11-27", reglas)) for a in cat.activos}


def _v9_equivalente(reglas):
    """Las reglas actuales con los tres interruptores de la ronda 4 en la posición de la v9."""
    r = copy.deepcopy(reglas)
    r["sesgo"]["bajista"] = {"permitido": False, "minimo_para_sesgo": 4}
    r["casos"]["anios_historia"] = None
    if "perfil_indices" in r:
        r["perfil_indices"]["activo"] = False
    return r


def test_los_42_futuros_dan_lo_mismo_que_el_escaneo_v9(congelada):
    """Con datos congelados: las reglas v9 tal cual, y las actuales con los interruptores de la ronda 4
    apagados, reproducen fila a fila `docs/resultados/escaneo_v9_2026-11-27.json`."""
    v9 = json.loads(ESCANEO_V9.read_text(encoding="utf-8"))
    esperado = {f["activo"]: f for f in v9["activos"]}
    assert len(esperado) == 42
    for reglas in (cargar_reglas(str(REGLAS_V9)), _v9_equivalente(cargar_reglas())):
        filas = _filas_futuros(reglas)
        assert set(filas) == set(esperado)
        for activo, fila in esperado.items():
            obtenida = {k: filas[activo].get(k) for k in fila if k != "pares_invertidos"}
            assert obtenida == {k: v for k, v in fila.items() if k != "pares_invertidos"}, activo
            assert filas[activo]["modo"] == "futuros"


def test_escanear_con_el_universo_no_rompe_el_orden_ni_los_filtros(congelada, reglas_con_sin_cot, capsys):
    _, todo = _ejecutar(capsys, "escanear", "--fecha", "2026-11-27")
    filas = todo["activos"]
    assert len(filas) == 42 + 10 + 21 and todo["analizados"] == 73 and not todo["errores"]
    clave = [(f["sesgo"] == "NEUTRAL", -f["cot_estadisticas_validas"], f["activo"]) for f in filas]
    assert clave == sorted(clave)
    sin_cot = [f for f in filas if f["modo"] == "sin_cot"]
    assert {f["activo"] for f in sin_cot} == {"AAPL", "SOL", "XRP", "BNB", "DOGE", "ADA", "TRX", "HYPE", "GER40", "xyz:TSLA"}
    assert all(f["cot"] == "no_aplica" and f["cot_estadisticas_validas"] == 0 for f in sin_cot)
    assert {f["activo"] for f in filas if f["modo"] == "cruce"} == {"AUDJPY", "EURJPY", *CRUCES_FUNDEDNEXT}
    assert next(f for f in filas if f["activo"] == "GC")["tambien_como"] == ["xyz:GOLD", "XAUUSD"]
    _, solo_cot = _ejecutar(capsys, "escanear", "--fecha", "2026-11-27", "--solo-con-cot", "--grupo", "cripto")
    assert solo_cot["activos"] and all(f["modo"] == "futuros" and f["cot_estadisticas_validas"] > 0
                                       for f in solo_cot["activos"])
    _, futuros = _ejecutar(capsys, "escanear", "--fecha", "2026-11-27", "--modo", "futuros", "--grupo", "cripto")
    assert [f["activo"] for f in futuros["activos"]] == sorted(["BTC", "ETH"], key=lambda a: [f["activo"] for f in filas].index(a))
    assert futuros["filtros"] == {"modo": "futuros"}
    _, sin_cot_filtro = _ejecutar(capsys, "escanear", "--fecha", "2026-11-27", "--modo", "sin_cot")
    assert len(sin_cot_filtro["activos"]) == 10
    _, acciones = _ejecutar(capsys, "escanear", "--fecha", "2026-11-27", "--grupo", "acciones")
    assert sorted(f["activo"] for f in acciones["activos"]) == ["AAPL", "xyz:TSLA"]
    codigo, r = _ejecutar(capsys, "escanear", "--modo", "opciones")
    assert codigo == 2 and "--modo" in r["error"]


def test_escanear_con_reglas_sin_bloque_sin_cot_deja_fuera_el_universo_y_lo_dice(congelada, monkeypatch, capsys):
    monkeypatch.setenv("ATLAS_REGLAS", str(REGLAS_V9))
    config.cargar_reglas.cache_clear()
    try:
        codigo, r = _ejecutar(capsys, "escanear", "--fecha", "2026-11-27", "--modo", "sin_cot")
        assert codigo == 0 and r["activos"] == [] and "sesgo_sin_cot" in r["aviso_universo"] and not r["errores"]
    finally:
        config.cargar_reglas.cache_clear()


def test_las_acciones_de_yahoo_se_guardan_como_contado():
    from atlas.datos.precios import Proveedor, _tipo_de_serie
    yahoo = Proveedor("yahoo", lambda s: None)
    assert _tipo_de_serie(yahoo, {"tipo": "EQUITY"}) == _tipo_de_serie(yahoo, {"tipo": "ETF"}) == "contado"
    assert _tipo_de_serie(yahoo, {"tipo": "FUTURE"}) == _tipo_de_serie(yahoo, {"tipo": "ALTSYMBOL"}) == "futuro"


def test_activos_y_clasificar_por_el_cli(capsys):
    _, r = _ejecutar(capsys, "activos")
    assert r["total"] == 42 and r["universo"]["total"] == 59
    _, c = _ejecutar(capsys, "clasificar", "xyz:GOLD")
    assert (c["modo"], c["referencia"], c["ejecucion"]) == ("futuros", "GC", ["hyperliquid"])


@pytest.mark.parametrize("simbolo,modo,referencia,invertido", [
    ("EURUSD", "futuros", "EUR", False), ("USDJPY", "futuros", "JPY", True), ("USDCAD", "futuros", "CAD", True),
    ("SPX500", "futuros", "ES", False), ("NDX100", "futuros", "NQ", False), ("JPN225", "futuros", "NIY", False),
    ("XAUUSD", "futuros", "GC", False), ("USOUSD", "futuros", "CL", False), ("UKOUSD", "futuros", "BZ", False),
    ("BTCUSD", "futuros", "BTC", False), ("GER30", "sin_cot", None, False), ("DOGUSD", "sin_cot", None, False),
    ("GBPJPY", "cruce", None, False),
])
def test_los_cfd_de_fundednext_se_analizan_con_su_futuro(simbolo, modo, referencia, invertido):
    c = clasificar(simbolo)
    assert (c["modo"], c["referencia"], c["invertido"]) == (modo, referencia, invertido)
    assert "cfd" in c["ejecucion"]


def test_cada_cruce_cfd_tiene_dos_patas_de_divisas_distintas():
    u, cat = cargar_universo(), cargar_catalogo()
    for e in u.cruces():
        base, cotizada = e.patas
        assert e.simbolo == base + cotizada and "cfd" in e.ejecucion
        assert cat.por_id(base).grupo == cat.por_id(cotizada).grupo == "divisas"
