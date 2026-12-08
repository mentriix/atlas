"""Corrección de la ronda 4: símbolos nuevos, cruces de divisas y dos variantes apagadas por defecto.

Datos congelados: tests/fixtures/cache-2026-11-27 (con ^GDAXI, TSLA y HYPE32196-USD añadidos).
"""
import copy
import json

import pytest

from atlas import config, sesgo
from atlas.config import ReglasNoValidas, cargar_catalogo, cargar_reglas, validar_reglas
from atlas.sesgo import calcular, calcular_cruce, cargar_datos
from atlas.universo import UniversoNoValido, cargar_universo, clasificar, validar_universo

from .test_universo import CRUCES_FUNDEDNEXT, _ejecutar, congelada  # noqa: F401  (datos congelados)


# ================================================================ 1. símbolos nuevos
@pytest.mark.parametrize("nombre,modo,referencia,invertido", [
    ("xyz:SILVER", "futuros", "SI", False), ("xyz:EUR", "futuros", "EUR", False), ("xyz:JPY", "futuros", "JPY", True),
    ("xyz:XYZ100", "futuros", "NQ", False), ("xyz:TSLA", "sin_cot", None, False), ("TSLA", "sin_cot", None, False),
    ("GER40", "sin_cot", None, False), ("DAX", "sin_cot", None, False), ("HYPE", "sin_cot", None, False),
    ("AUDJPY", "cruce", None, False), ("eurjpy", "cruce", None, False),
])
def test_los_simbolos_que_usa_dan_ya_no_son_desconocidos(nombre, modo, referencia, invertido):
    c = clasificar(nombre)
    assert (c["modo"], c["referencia"], c["invertido"], c["estado"]) == (modo, referencia, invertido, "confirmado")


def test_ger40_es_un_indice_sin_cot_con_la_serie_del_dax_y_las_cruces_tienen_sus_patas():
    u = cargar_universo()
    ger = u.buscar("GER40")
    assert (ger.modo, ger.grupo, ger.serie.clave) == ("sin_cot", "indices", "yahoo:^GDAXI")
    assert clasificar("AUDJPY")["patas"] == {"base": "AUD", "cotizada": "JPY"}
    assert clasificar("EURJPY")["patas"] == {"base": "EUR", "cotizada": "JPY"}
    assert u.buscar("HYPE").serie.clave == "yahoo:HYPE32196-USD"


def test_xyz_jpy_da_el_sesgo_de_usdjpy(congelada, capsys):  # noqa: F811
    """xyz:JPY cotiza USDJPY: va al revés que el futuro JPY, como el alias USDJPY del catálogo."""
    _, hl = _ejecutar(capsys, "sesgo", "xyz:JPY", "--fecha", "2026-11-26")
    _, par = _ejecutar(capsys, "sesgo", "USDJPY", "--fecha", "2026-11-26")
    quitar = ("solicitado", "clasificacion", "par_invertido", "evidencias_a_favor", "evidencias_en_contra",
              "evidencias_sin_clasificar")
    assert {k: v for k, v in hl.items() if k not in quitar} == {k: v for k, v in par.items() if k not in quitar}
    assert "sesgo_del_futuro" in hl and hl["clasificacion"]["invertido"] is True


@pytest.mark.parametrize("entrada,texto", [
    ({"simbolo": "AUDGLD", "nombre": "x", "grupo": "divisas", "modo": "cruce", "patas": {"base": "AUD", "cotizada": "GC"},
      "estado": "confirmado"}, "no es un futuro de divisas"),
    ({"simbolo": "AUDAUD", "nombre": "x", "grupo": "divisas", "modo": "cruce", "patas": {"base": "AUD", "cotizada": "AUD"},
      "estado": "confirmado"}, "el mismo futuro"),
    ({"simbolo": "AUDXXX", "nombre": "x", "grupo": "divisas", "modo": "cruce", "patas": {"base": "AUD"},
      "estado": "confirmado"}, "patas: \\{base, cotizada\\}"),
    ({"simbolo": "TSLA2", "nombre": "x", "grupo": "acciones", "modo": "sin_cot", "invertido": True,
      "serie": {"proveedor": "yahoo", "simbolo": "TSLA"}, "estado": "confirmado"}, "solo vale en modo futuros"),
    ({"simbolo": "EURUSD", "nombre": "x", "grupo": "divisas", "modo": "futuros", "referencia": "EUR", "invertido": True,
      "estado": "confirmado"}, "no puede apuntar a EUR invertido"),
])
def test_universo_mal_escrito_con_cruces_o_inversion(entrada, texto):
    with pytest.raises(UniversoNoValido, match=texto):
        validar_universo({"activos": [entrada]}, cargar_catalogo())


# ================================================================ cruces
def _pata(sesgo_, fuerza=None, puntos=0):
    return {"sesgo": sesgo_, "fuerza": fuerza, "puntuacion": puntos, "motivo_neutral": None if fuerza else "x",
            "cot": {"casos": []}, "datos": {"cot_informe": "2026-11-17", "precio_hasta": "2026-11-25"},
            "avisos": [], "fecha_corte": "2026-11-26"}


@pytest.mark.parametrize("base,cotizada,esperado,motivo,fuerza,puntos", [
    (_pata("ALCISTA", "moderado", 3), _pata("BAJISTA", "debil", -2), "ALCISTA", None, "debil", 2),
    (_pata("BAJISTA", "fuerte", -4), _pata("ALCISTA", "moderado", 3), "BAJISTA", None, "moderado", -3),
    (_pata("ALCISTA", "debil", 2), _pata("ALCISTA", "debil", 2), "NEUTRAL", "cruce_las_dos_patas_en_la_misma_direccion", None, 0),
    (_pata("ALCISTA", "debil", 2), _pata("NEUTRAL"), "NEUTRAL", "cruce_una_pata_neutral", None, 0),
    (_pata("NEUTRAL"), _pata("NEUTRAL"), "NEUTRAL", "cruce_las_dos_patas_neutrales", None, 0),
])
def test_regla_del_cruce(monkeypatch, base, cotizada, esperado, motivo, fuerza, puntos):
    patas = {"AUD": base, "JPY": cotizada}
    monkeypatch.setattr(sesgo, "cargar_datos", lambda activo, *a, **k: activo.id)
    monkeypatch.setattr(sesgo, "calcular", lambda datos, *a, **k: copy.deepcopy(patas[datos]))
    r = calcular_cruce(cargar_universo().buscar("AUDJPY"), "2026-11-26", cargar_reglas(), cargar_catalogo())
    assert (r["sesgo"], r["motivo_neutral"], r["fuerza"], r["puntuacion"]) == (esperado, motivo, fuerza, puntos)
    assert r["modo"] == "cruce" and r["cot"] == "ver_patas" and set(r["patas"]) == {"base", "cotizada"}


def test_cruce_con_datos_congelados(congelada, capsys):  # noqa: F811
    """AUDJPY el 16-feb-2025: futuro AUD alcista y futuro JPY bajista -> cruce ALCISTA."""
    _, r = _ejecutar(capsys, "sesgo", "AUDJPY", "--fecha", "2025-02-16")
    assert (r["patas"]["base"]["sesgo"], r["patas"]["cotizada"]["sesgo"], r["sesgo"]) == ("ALCISTA", "BAJISTA", "ALCISTA")
    _, aud = _ejecutar(capsys, "sesgo", "AUD", "--fecha", "2025-02-16")
    _, jpy = _ejecutar(capsys, "sesgo", "JPY", "--fecha", "2025-02-16")
    assert (aud["sesgo"], jpy["sesgo"]) == ("ALCISTA", "BAJISTA")
    _, neutral = _ejecutar(capsys, "sesgo", "AUDJPY", "--fecha", "2026-09-27")
    assert (neutral["sesgo"], neutral["motivo_neutral"]) == ("NEUTRAL", "cruce_las_dos_patas_en_la_misma_direccion")
    codigo, corto = _ejecutar(capsys, "sesgo", "AUDJPY", "--fecha", "2025-02-16", "--resumen")
    assert codigo == 0 and corto["modo"] == "cruce" and corto["sesgo"] == "ALCISTA"
    assert corto["factores"] == {"pata_base": "AUD ALCISTA", "pata_cotizada": "JPY BAJISTA"}
    codigo, est = _ejecutar(capsys, "estacional", "AUDJPY")
    assert codigo == 1 and est["estado"] == "sin_datos" and "cruce_sin_serie_propia" in est["motivo"]


def test_sin_bloque_sesgo_cruce_no_se_calcula_ni_se_escanea(congelada, monkeypatch, capsys):  # noqa: F811
    r = copy.deepcopy(cargar_reglas())
    r.pop("sesgo_cruce")
    with pytest.raises(ReglasNoValidas, match="sesgo_cruce"):
        calcular_cruce(cargar_universo().buscar("AUDJPY"), "2026-11-26", r, cargar_catalogo())
    monkeypatch.setenv("ATLAS_REGLAS", str(config.ruta_reglas().parent.parent / "tests" / "fixtures" / "reglas_v9.yaml"))
    config.cargar_reglas.cache_clear()
    try:
        _, esc = _ejecutar(capsys, "escanear", "--fecha", "2026-11-27", "--modo", "cruce")
        assert esc["activos"] == [] and not esc["errores"]
    finally:
        config.cargar_reglas.cache_clear()


def test_escanear_con_los_cruces(congelada, capsys):  # noqa: F811
    _, esc = _ejecutar(capsys, "escanear", "--fecha", "2026-11-27", "--modo", "cruce")
    assert {f["activo"] for f in esc["activos"]} == {"AUDJPY", "EURJPY", *CRUCES_FUNDEDNEXT} and not esc["errores"]
    assert all(f["modo"] == "cruce" and f["clasificacion"]["patas"] for f in esc["activos"])


def test_ger40_nunca_bajista():
    r = copy.deepcopy(cargar_reglas())
    est = {"estado": "valida", "direccion": "bajista", "vota": True, "desde": "x", "hasta": "y", "anios_a_favor": 11,
           "anios_total": 15, "media": -0.02}
    val = {"estado": "sobrevalorado", "direccion": "bajista", "vota": True, "componentes": {"DXY": {"valor": 80.0}},
           "sobrevalorado_frente_a": ["DXY"]}
    x = sesgo.combinar_sin_cot(est, val, cargar_universo().buscar("GER40").grupo, r)
    assert (x["sesgo"], x["motivo_neutral"]) == ("NEUTRAL", "el_metodo_no_vende_indices_en_corto")


# ================================================================ 2. variante: estacionalidad con menos años
def _con(clave_ruta, valor):
    r = copy.deepcopy(cargar_reglas())
    nodo = r
    *ruta, ultima = clave_ruta.split(".")
    for k in ruta:
        nodo = nodo[k]
    nodo[ultima] = valor
    validar_reglas(r)
    return r


def test_variante_cripto_apagada_por_defecto():
    assert cargar_reglas()["sesgo_sin_cot"]["estacionalidad_con_menos_anios"] == {"activo": False, "min_anios": 4}
    assert cargar_reglas()["sesgo"]["cot_exige_commercials"] is False


def test_variante_cripto_usa_los_anios_que_hay_y_lo_marca(congelada):  # noqa: F811
    cat, u = cargar_catalogo(), cargar_universo()
    on = _con("sesgo_sin_cot.estacionalidad_con_menos_anios.activo", True)
    sol = cargar_datos(u.buscar("SOL").activo(), cat, on)
    apagada = calcular(sol, "2026-11-20", cargar_reglas())
    assert apagada["estacionalidad"]["estado"] == "sin_datos" and "menor_robustez" not in apagada["estacionalidad"]
    encendida = calcular(sol, "2026-11-20", on)
    e = encendida["estacionalidad"]
    assert e["menor_robustez"] is True and e["anios_disponibles"] == 6 and e["estado"] != "sin_datos"
    assert e["principal_anios"] == 6
    hype = calcular(cargar_datos(u.buscar("HYPE").activo(), cat, on), "2026-11-20", on)
    assert hype["estacionalidad"]["estado"] == "sin_datos" and "la variante pide al menos 4" in hype["estacionalidad"]["motivo"]
    # una serie con 15 años no cambia
    tsla = cargar_datos(u.buscar("TSLA").activo(), cat, on)
    assert calcular(tsla, "2026-11-20", on)["estacionalidad"] == calcular(tsla, "2026-11-20", cargar_reglas())["estacionalidad"]


def test_variante_cripto_aviso_de_menor_robustez():
    on = _con("sesgo_sin_cot.estacionalidad_con_menos_anios.activo", True)
    est = {"estado": "valida", "direccion": "alcista", "vota": True, "desde": "x", "hasta": "y", "anios_a_favor": 5,
           "anios_total": 6, "media": 0.03, "menor_robustez": True, "anios_disponibles": 6}
    val = {"estado": "infravalorado", "direccion": "alcista", "vota": True, "componentes": {"DXY": {"valor": -90.0}},
           "infravalorado_frente_a": ["DXY"]}
    x = sesgo.combinar_sin_cot(est, val, "cripto", on)
    assert x["sesgo"] == "ALCISTA" and any("solo 6 años" in a and "menor robustez" in a for a in x["avisos"])


# ================================================================ 3. variante: el retail solo no sostiene un sesgo
def _senal(grupo, direccion, cuenta=True):
    return {"grupo": grupo, "ventana": "6M", "extremo": "largo" if (direccion == "alcista") == (grupo == "commercials") else "corto",
            "indice": 90.0, "direccion": direccion, "senal_desde": "2026-11-20", "vence": "2026-12-18", "horizonte": "4s",
            "casos": 10, "aciertos": 7, "acierto": 0.7, "mov_medio": 0.02, "valida": cuenta, "caducada": False,
            "cuenta": cuenta, "motivo": None, "inicio_incierto": False}


@pytest.fixture()
def oro_congelado(congelada):  # noqa: F811
    cat = cargar_catalogo()
    return cargar_datos(cat.por_id("GC"), cat, cargar_reglas())


@pytest.mark.parametrize("direccion", ["alcista", "bajista"])
def test_variante_retail_solo_minoristas_no_vota(oro_congelado, monkeypatch, direccion):
    from datetime import date, datetime, timezone
    monkeypatch.setattr(sesgo, "senales_actuales", lambda *a, **k: [_senal("minoristas", direccion)])
    corte_dt, corte = datetime(2026, 11, 26, tzinfo=timezone.utc), date(2026, 11, 26)
    apagada = sesgo._factor_cot(oro_congelado, corte_dt, corte, cargar_reglas())
    assert (apagada["estado"], apagada["direccion"], apagada["vota"]) == ("con_evidencia", direccion, True)
    on = _con("sesgo.cot_exige_commercials", True)
    encendida = sesgo._factor_cot(oro_congelado, corte_dt, corte, on)
    assert (encendida["estado"], encendida["vota"]) == ("sin_evidencia_valida", False)
    assert encendida["casos"][0]["cuenta"] is False and "sin_commercials" in encendida["casos"][0]["motivo"]
    comb = sesgo.combinar(encendida, {"vota": False, "estado": "neutral"},
                          {"estado": "en_rango", "direccion": None, "vota": False, "componentes": {}},
                          {"estado": "ok", "alcista": None, "bajista": None}, "metales", on)
    assert comb["sesgo"] == "NEUTRAL" and any("el retail solo no sostiene" in a for a in comb["avisos"])


@pytest.mark.parametrize("direccion", ["alcista", "bajista"])
def test_variante_retail_con_commercials_todo_sigue_igual(oro_congelado, monkeypatch, direccion):
    from datetime import date, datetime, timezone
    senales = [_senal("commercials", direccion), _senal("minoristas", direccion)]
    monkeypatch.setattr(sesgo, "senales_actuales", lambda *a, **k: copy.deepcopy(senales))
    corte_dt, corte = datetime(2026, 11, 26, tzinfo=timezone.utc), date(2026, 11, 26)
    on = _con("sesgo.cot_exige_commercials", True)
    a = sesgo._factor_cot(oro_congelado, corte_dt, corte, cargar_reglas())
    b = sesgo._factor_cot(oro_congelado, corte_dt, corte, on)
    assert (a["estado"], a["direccion"], a["reforzado"]) == (b["estado"], b["direccion"], b["reforzado"]) == \
        ("con_evidencia", direccion, True)


def test_variantes_mal_escritas():
    for ruta, valor, texto in (("sesgo.cot_exige_commercials", "si", "true o false"),
                               ("sesgo_sin_cot.estacionalidad_con_menos_anios.min_anios", 1, "fuera de"),
                               ("sesgo_cruce.fuerza", "la_mayor", "la_menor")):
        r = copy.deepcopy(cargar_reglas())
        nodo = r
        *camino, ultima = ruta.split(".")
        for k in camino:
            nodo = nodo[k]
        nodo[ultima] = valor
        with pytest.raises(ReglasNoValidas, match=texto):
            validar_reglas(r)


# ================================================================ revisión independiente de la corrección
def test_variante_retail_commercials_en_extremo_que_no_cuenta_no_basta(oro_congelado, monkeypatch):
    """Hace falta una estadística de Commercials que CUENTE: una que no pasa los filtros no sostiene a
    los minoristas (el mutante que solo miraba el grupo sobrevivía a toda la suite)."""
    from datetime import date, datetime, timezone
    senales = [_senal("commercials", "alcista", cuenta=False), _senal("minoristas", "alcista")]
    monkeypatch.setattr(sesgo, "senales_actuales", lambda *a, **k: copy.deepcopy(senales))
    corte_dt, corte = datetime(2026, 11, 26, tzinfo=timezone.utc), date(2026, 11, 26)
    on = _con("sesgo.cot_exige_commercials", True)
    r = sesgo._factor_cot(oro_congelado, corte_dt, corte, on)
    assert (r["estado"], r["vota"]) == ("sin_evidencia_valida", False)


def test_un_cruce_no_puede_llamarse_como_un_activo_del_catalogo():
    entrada = {"simbolo": "AUDUSD", "nombre": "x", "grupo": "divisas", "modo": "cruce",
               "patas": {"base": "AUD", "cotizada": "JPY"}, "estado": "confirmado"}
    with pytest.raises(UniversoNoValido, match="ya está en el catálogo"):
        validar_universo({"activos": [entrada]}, cargar_catalogo())


def test_actualizar_un_cruce_descarga_sus_dos_patas(monkeypatch, capsys):
    from atlas.datos import cot, precios
    pedidos_cot, pedidos_px = [], []
    monkeypatch.setattr(cot, "actualizar", lambda activo: pedidos_cot.append(activo.id) or {"estado": "ok"})
    monkeypatch.setattr(precios, "actualizar", lambda serie: pedidos_px.append(serie.clave) or {"estado": "ok"})
    codigo, r = _ejecutar(capsys, "actualizar", "AUDJPY")
    assert codigo == 0 and sorted(pedidos_cot) == ["AUD", "JPY"]
    cat = cargar_catalogo()
    for futuro in ("AUD", "JPY"):
        a = cat.por_id(futuro)
        assert f"{a.precio.proveedor}:{a.precio.simbolo}" in pedidos_px


def test_un_cruce_con_una_pata_sin_datos_sale_sin_datos(congelada, capsys):  # noqa: F811
    _, r = _ejecutar(capsys, "sesgo", "EURJPY", "--fecha", "1990-01-05")
    assert (r["sesgo"], r["estado"], r["motivo_neutral"]) == ("NEUTRAL", "sin_datos", "cruce_pata_sin_datos")
    assert r["avisos"][0].startswith("Sin datos de EUR")


def test_en_el_escaneo_un_simbolo_invertido_va_aparte(congelada, capsys):  # noqa: F811
    """xyz:JPY cotiza USDJPY: no puede aparecer como «también como» del futuro JPY, que da el sesgo contrario."""
    _, esc = _ejecutar(capsys, "escanear", "--fecha", "2026-11-27", "--grupo", "divisas", "--modo", "futuros")
    jpy = next(f for f in esc["activos"] if f["activo"] == "JPY")
    eur = next(f for f in esc["activos"] if f["activo"] == "EUR")
    assert "tambien_como" not in jpy and jpy["tambien_como_invertido"] == ["xyz:JPY", "USDJPY"]
    assert eur["tambien_como"] == ["xyz:EUR", "EURUSD"]


def test_estacional_de_un_activo_sin_cot_usa_la_variante_si_esta_encendida(congelada, capsys, tmp_path, monkeypatch):  # noqa: F811
    texto = config.ruta_reglas().read_text(encoding="utf-8").replace(
        "estacionalidad_con_menos_anios:" + chr(10) + "    activo: false", "estacionalidad_con_menos_anios:" + chr(10) + "    activo: true")
    ruta = tmp_path / "reglas.yaml"
    ruta.write_text(texto, encoding="utf-8")
    monkeypatch.setenv("ATLAS_REGLAS", str(ruta))
    config.cargar_reglas.cache_clear()
    try:
        _, est = _ejecutar(capsys, "estacional", "SOL", "--fecha", "2026-11-20")
        _, ses = _ejecutar(capsys, "sesgo", "SOL", "--fecha", "2026-11-20")
        assert est["menor_robustez"] is True and est["anios_disponibles"] == 6
        assert est["estado"] == ses["estacionalidad"]["estado"]
        _, fila = _ejecutar(capsys, "escanear", "--fecha", "2026-11-20", "--modo", "sin_cot", "--grupo", "cripto")
        sol = next(f for f in fila["activos"] if f["activo"] == "SOL")
        assert "menor robustez: 6 años" in sol["estacionalidad"]
    finally:
        config.cargar_reglas.cache_clear()
    codigo, mal = _ejecutar(capsys, "estacional", "AUDJPY", "--fecha", "2015-13-45")
    assert codigo == 2 and "--fecha" in mal["error"]
