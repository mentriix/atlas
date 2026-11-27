"""Tests añadidos tras la revisión independiente (2026-11-27): cada uno fija un hallazgo."""
import copy
import json
from datetime import date, timedelta

import pandas as pd
import pytest

from atlas import cli
from atlas.calculo import divergencias, estacional
from atlas.calculo.valoracion import analizar as valorar
from atlas.calculo.valoracion import valor_relativo
from atlas.config import ReglasNoValidas, cargar_catalogo, cargar_reglas, validar_reglas
from atlas.sesgo import calcular, combinar, informe_esperado, instante_de_corte

from .conftest import precios_fixture
from .test_cli import _ejecutar, cache  # noqa: F401  (fixture de caché temporal)
from .test_sesgo import SIN_DIV, _caso, _cot, _cot_real, _datos, _est, _val

REGLAS = cargar_reglas()
RE, RV, RD = REGLAS["estacionalidad"], REGLAS["valoracion"], REGLAS["divergencias"]


@pytest.fixture(scope="module")
def series():
    return {n: precios_fixture(n) for n in ("GC", "DXY", "ZB", "DGS10", "ES_FUT", "GSPC")}


@pytest.fixture(scope="module")
def oro(series):
    return _datos("GC", _cot_real("GC"), series["GC"], series["GC"], series)


# ================================================================ frescura de los datos
def test_precios_atrasados_no_votan_y_se_avisa(oro):
    """Calcular el 20-dic con datos del 25-nov (sin actualizar): nada vota y se dice por qué."""
    r = calcular(oro, "2026-12-20", REGLAS)
    # solo puede quedar la estacionalidad (usa años pasados y admite 30 días de retraso), que nunca decide sola
    assert r["sesgo"] == "NEUTRAL" and set(r["factores"]) <= {"estacionalidad"}
    assert r["valoracion"]["estado"] == "sin_datos" and r["valoracion"]["motivo"] == "precios_atrasados"
    assert r["cot"]["estado"] == "sin_datos" and r["cot"]["motivo"] == "cot_atrasado"
    assert r["cot"]["informe_esperado"] == "2026-12-15" and r["datos"]["cot_informe"] == "2026-11-17"
    assert r["divergencia_fondos"]["estado"] == "sin_datos"
    assert sum("atlas actualizar" in a for a in r["avisos"]) >= 2


def test_datos_de_hace_dos_anios_no_dan_sesgo(oro):
    r = calcular(oro, "2028-11-26", REGLAS)
    assert r["sesgo"] == "NEUTRAL" and not r["factores"]
    assert r["estacionalidad"]["estado"] == "sin_datos" and r["estacionalidad"]["motivo"] == "cierres_atrasados"


def test_durante_el_cierre_del_gobierno_el_cot_no_esta_atrasado(oro):
    """El 10-nov-2025 el último informe publicado era el del 23-sep: es lo esperado, no un fallo."""
    corte_dt, _ = instante_de_corte("2025-11-10")
    assert informe_esperado(corte_dt) == date(2025, 9, 23)
    r = calcular(oro, "2025-11-10", REGLAS)
    assert r["cot"]["estado"] != "sin_datos" and r["datos"]["cot_informe"] == "2025-09-23"


def test_informe_esperado_en_semana_normal_y_con_festivo():
    assert informe_esperado(instante_de_corte("2026-11-21")[0]) == date(2026, 11, 17)   # sábado: ya salió
    assert informe_esperado(instante_de_corte("2026-11-20")[0]) == date(2026, 11, 10)   # viernes 00:00: aún no
    assert informe_esperado(instante_de_corte("2026-11-28")[0]) == date(2026, 11, 17)   # Acción de Gracias: sale el 30


@pytest.mark.parametrize("corte,esperado", [
    ("2025-11-18", date(2025, 9, 23)),    # cierre de 2025: aún no se había publicado nada nuevo
    ("2025-11-21", date(2025, 9, 30)),    # el 19-nov sale el primer informe atrasado (cota: fin del día)
    ("2025-12-12", date(2025, 11, 10)),   # informe fechado en lunes (Veteranos el martes), publicado el 10-dic
    ("2019-01-15", date(2018, 12, 18)),   # cierre de 2018-19
    ("2019-02-07", date(2018, 12, 31)),   # informe del lunes 31-dic (Año Nuevo el martes), publicado el 5-feb
])
def test_informe_esperado_durante_los_cierres_del_gobierno(oro, corte, esperado):
    """El informe esperado sigue la tabla oficial; un martes festivo no crea un informe fantasma."""
    corte_dt, _ = instante_de_corte(corte)
    assert informe_esperado(corte_dt) == esperado
    r = calcular(oro, corte, REGLAS)
    assert r["cot"].get("motivo") != "cot_atrasado" and r["datos"]["cot_informe"] == str(esperado)


# ================================================================ combinación
def test_cot_en_conflicto_no_mezcla_evidencias_a_favor():
    cot = {"estado": "conflicto", "direccion": None, "vota": False, "reforzado": False,
           "casos": [_caso("commercials", "alcista"), _caso("minoristas", "bajista")]}
    r = combinar(cot, _est(), _val(), SIN_DIV, "agricolas", REGLAS)
    assert r["sesgo"] == "NEUTRAL" and r["evidencias_respecto_a"] is None
    assert r["evidencias_a_favor"] == [] and r["evidencias_en_contra"] == []
    assert sorted(e["direccion"] for e in r["evidencias_sin_clasificar"]) == ["alcista", "bajista"]
    assert any("COT en conflicto" in a for a in r["avisos"])


def test_extremo_sin_estadistica_valida_no_aparece_como_evidencia():
    cot = {"estado": "sin_evidencia_valida", "direccion": None, "vota": False, "reforzado": False,
           "casos": [_caso(cuenta=False)]}
    r = combinar(cot, _est("alcista"), _val(), SIN_DIV, "metales", REGLAS)
    todas = r["evidencias_a_favor"] + r["evidencias_en_contra"] + r["evidencias_sin_clasificar"]
    assert r["sesgo"] == "NEUTRAL" and [e["factor"] for e in todas] == ["estacionalidad"]
    assert sum("ninguna estadística pasa los filtros" in a for a in r["avisos"]) == 1


def test_aviso_del_extremo_contrario_no_valido_aunque_el_grupo_tenga_otra_estadistica():
    valido = _caso("commercials", "alcista")
    contrario = {**_caso("commercials", "bajista", cuenta=False), "extremo": "corto", "ventana": "MAX"}
    cot = {"estado": "con_evidencia", "direccion": "alcista", "vota": True, "reforzado": False,
           "casos": [valido, contrario]}
    r = combinar(cot, _est(), _val(), SIN_DIV, "metales", REGLAS)
    assert r["sesgo"] == "ALCISTA" and any("extremo corto (bajista)" in a for a in r["avisos"])


def test_anclas_solo_cot_impide_sesgo_sin_cot():
    reglas = copy.deepcopy(REGLAS)
    assert combinar(_cot(), _est("alcista"), _val("alcista"), SIN_DIV, "metales", reglas)["sesgo"] == "ALCISTA"
    reglas["sesgo"]["anclas"] = ["cot"]
    r = combinar(_cot(), _est("alcista"), _val("alcista"), SIN_DIV, "metales", reglas)
    assert r["sesgo"] == "NEUTRAL" and r["motivo_neutral"] == "la_estacionalidad_nunca_decide_sola"


def test_estacionalidad_que_no_puede_restar():
    reglas = copy.deepcopy(REGLAS)
    con_veto = combinar(_cot("alcista"), _est("bajista"), _val(), SIN_DIV, "metales", reglas)
    assert con_veto["sesgo"] == "NEUTRAL" and con_veto["puntuacion"] == 1
    reglas["sesgo"]["estacionalidad_puede_restar"] = False
    sin_veto = combinar(_cot("alcista"), _est("bajista"), _val(), SIN_DIV, "metales", reglas)
    assert sin_veto["sesgo"] == "ALCISTA" and sin_veto["puntuacion"] == 2
    assert [e["factor"] for e in sin_veto["evidencias_en_contra"]] == ["estacionalidad"]
    a_favor = combinar(_cot("alcista"), _est("alcista"), _val(), SIN_DIV, "metales", reglas)
    assert a_favor["puntuacion"] == 3                         # a favor sigue sumando


def test_divergencias_con_peso():
    reglas = copy.deepcopy(REGLAS)
    reglas["divergencias"]["peso"] = 1
    giro = {"estado": "vigente", "giro_1": {"fecha": "2026-08-13"}, "giro_2": {"fecha": "2026-10-06"}}
    una = combinar(_cot("alcista"), _est(), _val(), {"estado": "ok", "alcista": None, "bajista": giro}, "metales", reglas)
    assert una["puntuacion"] == 1 and una["sesgo"] == "NEUTRAL"
    assert [e["factor"] for e in una["evidencias_en_contra"]] == ["divergencia"]
    assert not any("no cancela" in a for a in una["avisos"])     # con peso sí puede cancelar: no se dice lo contrario
    dos = combinar(_cot("alcista"), _est(), _val(), {"estado": "ok", "alcista": giro, "bajista": giro}, "metales", reglas)
    assert dos["puntuacion"] == 2 and "divergencia" not in dos["factores"]   # las dos a la vez se anulan


def test_minimo_bajo_no_deja_la_fuerza_vacia():
    reglas = copy.deepcopy(REGLAS)
    reglas["sesgo"]["minimo_para_sesgo"] = 1
    r = combinar(_cot(), _est(), _val("alcista"), SIN_DIV, "metales", reglas)
    assert r["sesgo"] == "ALCISTA" and r["fuerza"] == "debil"


def test_par_invertido_invierte_todo_lo_que_expresa_direccion(oro):
    normal = calcular(oro, "2026-11-26", REGLAS)
    inv = calcular(oro, "2026-11-26", REGLAS, solicitado="USDXAU", invertido=True)
    assert (normal["sesgo"], inv["sesgo"], inv["sesgo_del_futuro"]) == ("ALCISTA", "BAJISTA", "ALCISTA")
    assert inv["puntuacion"] == -normal["puntuacion"] and inv["puntuacion_del_futuro"] == normal["puntuacion"]
    assert inv["evidencias_respecto_a"] == "bajista"
    assert all(f["direccion"] == "bajista" and f["puntos"] < 0 for f in inv["factores"].values())
    assert all(e["direccion"] == "bajista" and e["texto"].startswith("[sobre el futuro GC]")
               for e in inv["evidencias_a_favor"])
    assert "cot, estacionalidad, valoracion" in inv["par_invertido"]
    assert inv["cot"] == normal["cot"]                         # los bloques describen el futuro, sin tocar


# ================================================================ reglas: validación
def test_reglas_por_defecto_son_validas():
    validar_reglas(copy.deepcopy(REGLAS))


@pytest.mark.parametrize("ruta,valor,texto", [
    ("sesgo.anclas", "cot", "debe ser una lista"),
    ("sesgo.anclas", ["estacionalidad"], "solo admite"),
    ("casos.min_acierto", 60, "fuera de"),
    ("cot.extremo_bajo", 90, "menor que"),
    ("sesgo.fuerza.moderado", 9, "debil <= moderado <= fuerte"),
    ("estacionalidad.principal", 20, "debe estar en"),
    ("cot.lectura.fondos", "al_reves", "a_favor, contraria o ninguna"),
    ("backtest.paso_dias", 0, "fuera de"),
    ("backtest.desde", "enero", "AAAA-MM-DD"),
    ("sesgo.estacionalidad_puede_restar", "false", "debe ser true o false"),
    ("sesgo.solo_alcista", ["indexes"], "solo admite"),
    ("cot.ventanas", {"6M": 26, "1A": "52"}, "semanas"),
    ("valoracion.referencias", {"DXY": {"vota": "si"}}, "vota: true|false"),
    ("estacionalidad.min_anios", {5: 5}, "mínimo de años de cada histórico"),
])
def test_regla_mal_escrita_da_un_error_claro(ruta, valor, texto):
    reglas = copy.deepcopy(REGLAS)
    nodo = reglas
    *padres, hoja = ruta.split(".")
    for parte in padres:
        nodo = nodo[parte]
    nodo[hoja] = valor
    with pytest.raises(ReglasNoValidas, match=texto):
        validar_reglas(reglas)


@pytest.mark.parametrize("ruta", ["sesgo.fuerza.moderado", "estacionalidad.min_anios", "backtest.desde",
                                  "casos.tolerancia_salida_dias", "frescura.max_dias_sin_precio"])
def test_clave_que_falta_da_un_error_claro(ruta):
    reglas = copy.deepcopy(REGLAS)
    nodo = reglas
    *padres, hoja = ruta.split(".")
    for parte in padres:
        nodo = nodo[parte]
    del nodo[hoja]
    with pytest.raises(ReglasNoValidas, match=f"falta la clave `{ruta}`"):
        validar_reglas(reglas)


def test_clave_mal_escrita_no_se_ignora_en_silencio(oro):
    """Una errata (referencas) no puede cambiar el resultado sin avisar."""
    reglas = copy.deepcopy(REGLAS)
    reglas["valoracion"]["referencas"] = reglas["valoracion"]["referencias"]
    with pytest.raises(ReglasNoValidas, match="clave desconocida en `valoracion`"):
        validar_reglas(reglas)
    reglas = copy.deepcopy(REGLAS)
    reglas["valoracion"]["referencias"]["PLATA"] = {"vota": True}
    validar_reglas(reglas)                                       # el fichero es coherente...
    with pytest.raises(ReglasNoValidas, match="no están en el catálogo"):
        calcular(oro, "2026-11-26", reglas)                      # ...pero esa referencia no existe


def test_catalogo_rechaza_un_alias_que_esta_en_los_dos_sentidos(tmp_path):
    from atlas.config import RUTA_CATALOGO
    texto = RUTA_CATALOGO.read_text(encoding="utf-8").replace("    alias: [6J, JPYUSD]", "    alias: [6J, JPYUSD, USDJPY]")
    ruta = tmp_path / "catalogo.yaml"
    ruta.write_text(texto, encoding="utf-8")
    with pytest.raises(ValueError, match="a la vez en alias y en alias_invertidos"):
        cargar_catalogo(str(ruta))


@pytest.mark.parametrize("pedido,esperado", [("GC=F", "GC"), ("XAUUSD.m", "GC"), ("es=f", "ES"), ("EURUSD.pro", "EUR")])
def test_nombres_con_sufijo(pedido, esperado):
    assert cargar_catalogo().resolver(pedido)[0].id == esperado


def test_tickers_de_rentabilidad_no_son_alias_de_bonos():
    from atlas.config import ActivoDesconocido
    for nombre in ("US10Y", "US30Y", "US5Y"):
        with pytest.raises(ActivoDesconocido):
            cargar_catalogo().resolver(nombre)


# ================================================================ estacionalidad
def test_estacional_sin_look_ahead_de_verdad(series):
    """Ventana de 2027 vista el 26-nov-2026: la ventana de 2026 (26-nov -> 23-dic) NO ha terminado
    y no puede entrar, aunque la serie tuviera esos precios. Se fabrican precios futuros absurdos
    para comprobar que no se leen."""
    sp = series["GSPC"]
    corte = date(2026, 11, 26)
    futuros = pd.DataFrame({"fecha": [d.date() for d in pd.bdate_range("2026-11-26", "2026-12-31")]})
    futuros["cierre"] = [10_000.0 + 500 * i for i in range(len(futuros))]
    contaminada = pd.concat([sp[["fecha", "cierre"]], futuros], ignore_index=True)
    limpio = estacional.analizar(sp, date(2027, 11, 26), date(2027, 12, 23), corte, RE)
    con_futuro = estacional.analizar(contaminada, date(2027, 11, 26), date(2027, 12, 23), corte, RE)
    assert limpio == con_futuro
    assert limpio["anios_usados"] == list(range(2011, 2026))     # 2026 se salta y se repone con 2011
    assert (limpio["anios_a_favor"], limpio["anios_total"]) == (11, 15)


def test_quince_anios_son_las_quince_ultimas_ventanas_terminadas(series):
    r = estacional.analizar(series["GSPC"], date(2025, 11, 26), date(2025, 12, 23), date(2025, 6, 1), RE)
    assert r["anios_usados"] == list(range(2010, 2025)) and r["historicos"]["5"]["anios"] == 5
    assert estacional.anios_terminados(date(2026, 11, 26), date(2026, 12, 23), date(2026, 11, 26), 5) == \
        [2025, 2024, 2023, 2022, 2021]
    assert estacional.anios_terminados(date(2026, 1, 5), date(2026, 2, 2), date(2026, 11, 26), 3) == [2025, 2024, 2023]


def test_29_de_febrero_y_direccion_exige_media_a_favor(series):
    r = estacional.analizar(series["GSPC"], date(2028, 2, 29), date(2028, 3, 28), date(2026, 11, 26), RE)
    assert r["anios_total"] == 15                              # el 29-feb se lee como 28-feb en años normales
    # 1-mar -> 29-mar: sube 10 de 15 años pero con media negativa -> sin dirección
    marzo = estacional.analizar(series["GSPC"], date(2026, 3, 1), date(2026, 3, 29), date(2026, 11, 26), RE)
    assert marzo["historicos"]["15"]["subidas"] == 10 and marzo["media"] < 0
    assert marzo["direccion"] is None and marzo["estado"] == "neutral"


def test_estacionalidad_sobre_futuro_sin_ajuste_de_roll_no_vota(oro):
    """Serie fabricada que sube todos los años en la ventana: válida si la serie es fiable,
    bloqueada (y avisada) si es un futuro continuo sin ajuste de roll."""
    from atlas.sesgo import SIN_AJUSTE, factor_estacional
    filas, precio = [], 100.0
    for d in pd.bdate_range("2009-01-01", "2026-02-27"):
        if d.month == 3 and 5 <= d.day <= 25:
            precio *= 1.003
        filas.append({"fecha": d.date(), "apertura": precio, "maximo": precio, "minimo": precio, "cierre": precio})
    fiable = copy.copy(oro)
    fiable.cierres = pd.DataFrame(filas)
    corte = date(2026, 3, 2)
    normal = factor_estacional(fiable, corte, REGLAS)
    assert normal["estado"] == "valida" and normal["vota"] is True and normal["direccion"] == "alcista"
    sin_ajuste = copy.copy(fiable)
    sin_ajuste.calidad_cierres = SIN_AJUSTE
    bloqueada = factor_estacional(sin_ajuste, corte, REGLAS)
    assert bloqueada["estado"] == "sin_ajuste_de_roll" and bloqueada["vota"] is False
    permisivas = copy.deepcopy(REGLAS)
    permisivas["estacionalidad"]["vota_sin_ajuste_de_roll"] = True
    assert factor_estacional(sin_ajuste, corte, permisivas)["vota"] is True
    r = calcular(sin_ajuste, "2026-03-02", REGLAS)
    assert "estacionalidad" not in r["factores"] and any("sin ajuste de roll" in a for a in r["avisos"])


def test_robustez_cuenta_como_fallo_un_desplazamiento_sin_datos():
    filas = []
    for anio in range(2010, 2026):
        for d in pd.bdate_range(f"{anio}-03-01", f"{anio}-03-31"):
            filas.append({"fecha": d.date(), "cierre": 100.0 + (d.day if anio else 0)})
    serie = pd.DataFrame(filas)                                 # solo hay datos en marzo
    r = estacional.analizar(serie, date(2026, 3, 2), date(2026, 3, 30), date(2026, 2, 1),
                            {**RE, "desplazamientos": [-45]})
    assert r["direccion"] == "alcista" and r["robustez"][0]["funciona"] is False and r["estado"] == "fragil"


# ================================================================ valoración
def test_valoracion_no_acepta_precios_no_positivos_ni_fechas_duplicadas(series):
    corte = date(2026, 11, 26)
    gc, dxy = series["GC"][series["GC"].fecha < corte], series["DXY"][series["DXY"].fecha < corte]
    bueno = valor_relativo(gc, dxy, RV)["valor"]
    malo = gc.copy()
    malo.loc[malo.index[-5], "cierre"] = 0.0
    assert valor_relativo(malo, dxy, RV) == {"estado": "sin_datos", "motivo": "precio_no_positivo", "valor": None}
    duplicado = pd.concat([gc, gc.tail(3)], ignore_index=True)
    assert valor_relativo(duplicado, dxy, RV)["valor"] == bueno


def test_min_referencias_e_invertir(series):
    corte = date(2026, 11, 26)
    refs = {"DXY": {"nombre": "DXY", "datos": series["DXY"], "activo_propio": "DXY"},
            "BONOS": {"nombre": "ZB", "datos": series["ZB"], "activo_propio": "ZB"},
            "TIPOS": {"nombre": "DGS10", "datos": series["DGS10"], "activo_propio": None}}
    base = valorar("GC", series["GC"], refs, corte, RV)
    assert base["estado"] == "infravalorado" and len(base["infravalorado_frente_a"]) == 2
    exigente = valorar("GC", series["GC"], refs, corte, {**RV, "min_referencias": 3})
    assert exigente["estado"] == "en_rango" and exigente["vota"] is False
    reglas = copy.deepcopy(RV)
    reglas["referencias"]["TIPOS"] = {"vota": True, "invertir": True}
    invertido = valorar("GC", series["GC"], refs, corte, reglas)
    assert invertido["componentes"]["TIPOS"]["valor"] == -base["componentes"]["TIPOS"]["valor"]
    assert invertido["componentes"]["TIPOS"]["invertido"] is True


# ================================================================ divergencias
def _ohlc(puntos: dict[date, float], tipo="max", inicio=date(2026, 1, 5), dias=170, caida=0.5) -> pd.DataFrame:
    fechas = [d.date() for d in pd.bdate_range(inicio, periods=dias)]
    filas = []
    for f in fechas:
        if tipo == "max":
            alto = max(pm - abs((f - fm).days) * caida for fm, pm in puntos.items())
            alto = max(alto, 50.0)
            filas.append({"fecha": f, "apertura": alto - 1, "maximo": alto, "minimo": alto - 2, "cierre": alto - 1})
        else:
            bajo = min(pm + abs((f - fm).days) * 0.5 for fm, pm in puntos.items())
            bajo = min(bajo, 150.0)
            filas.append({"fecha": f, "apertura": bajo + 1, "maximo": bajo + 2, "minimo": bajo, "cierre": bajo + 1})
    return pd.DataFrame(filas)


def _fondos(netos: dict[date, float], inicio=date(2026, 1, 6), semanas=40) -> pd.DataFrame:
    fechas = [inicio + timedelta(weeks=i) for i in range(semanas)]

    def neto(f):
        cerca = min(netos, key=lambda k: abs((k - f).days))
        return netos[cerca] if abs((cerca - f).days) <= 3 else 50_000.0
    return pd.DataFrame({"fecha_informe": fechas, "nocomm_largo": [100_000 + neto(f) for f in fechas],
                         "nocomm_corto": [100_000.0] * semanas})


def test_un_giro_intermedio_mas_alto_impide_la_divergencia():
    """Caso real del oro (2025): feb 2974, abr 3510, may 3448. El último máximo NO es «más alto»:
    comparar feb con may saltándose abril sería una divergencia falsa."""
    feb, abr, may = date(2026, 2, 24), date(2026, 4, 22), date(2026, 5, 7)
    ohlc = _ohlc({feb: 100.0, abr: 120.0, may: 115.0}, caida=6.0)      # tres máximos bien separados por caídas
    cot = _fondos({feb: 60_000.0, abr: 40_000.0, may: 20_000.0})
    maximos = divergencias.giros(ohlc[ohlc.fecha < date(2026, 6, 20)].reset_index(drop=True), RD["radio_sesiones"])[1]
    assert [f for f, _ in maximos][-3:] == [feb, abr, may]              # los tres son giros confirmados
    assert (may - abr).days < RD["separacion_min_dias"]                 # abril queda demasiado cerca de mayo
    r = divergencias.analizar(ohlc, cot, date(2026, 6, 20), RD)
    assert r["estado"] == "ok" and r["bajista"] is None
    # sin el máximo de abril sí hay divergencia bajista entre febrero y mayo
    sin_abril = divergencias.analizar(_ohlc({feb: 100.0, may: 115.0}, caida=6.0), cot, date(2026, 6, 20), RD)["bajista"]
    assert sin_abril["estado"] == "vigente" and sin_abril["giro_1"]["fecha"] == str(feb)


def test_divergencia_bajista_y_superada():
    g1, g2 = date(2026, 3, 10), date(2026, 5, 19)
    cot = _fondos({g1: 60_000.0, g2: 20_000.0})
    vigente = divergencias.analizar(_ohlc({g1: 100.0, g2: 110.0}), cot, date(2026, 6, 15), RD)["bajista"]
    assert vigente["estado"] == "vigente" and vigente["giro_2"]["precio"] == 110.0
    # el precio supera el giro 2 antes del corte (el nuevo máximo aún no está confirmado como giro)
    superado = _ohlc({g1: 100.0, g2: 110.0, date(2026, 6, 12): 112.0})
    r = divergencias.analizar(superado, cot, date(2026, 6, 16), RD)["bajista"]
    assert r["estado"] == "superada" and r["giro_2"]["fecha"] == str(g2)


def test_frontera_de_confirmacion_de_un_giro():
    """Un giro se conoce exactamente `radio_sesiones` sesiones después, ni una antes."""
    g1, g2 = date(2026, 3, 10), date(2026, 5, 19)
    ohlc, cot = _ohlc({g1: 100.0, g2: 110.0}), _fondos({g1: 60_000.0, g2: 20_000.0})
    sesiones = [f for f in ohlc.fecha if f > g2]
    radio = RD["radio_sesiones"]
    con_9 = sesiones[radio - 1]              # corte = décima sesión posterior: solo se ven 9 barras después
    con_10 = sesiones[radio]                 # corte = undécima: ya se ven las 10
    assert divergencias.analizar(ohlc, cot, con_9, RD)["bajista"] is None
    assert divergencias.analizar(ohlc, cot, con_10, RD)["bajista"]["estado"] == "vigente"


def test_pendiente_de_informe_tiene_el_mismo_esquema():
    g1, g2 = date(2026, 3, 10), date(2026, 5, 19)
    cot = _fondos({g1: 60_000.0, g2: 20_000.0})
    visible = cot[cot.fecha_informe < date(2026, 5, 10)]        # aún no hay informe cerca del giro 2
    r = divergencias.analizar(_ohlc({g1: 100.0, g2: 110.0}), visible, date(2026, 6, 15), RD)["bajista"]
    assert r["estado"] == "pendiente_de_informe"
    assert r["giro_1"] == {"fecha": str(g1), "precio": 100.0} and r["giro_2"]["fecha"] == str(g2)


def test_sin_rango_diario_real_no_se_evaluan_divergencias():
    g1, g2 = date(2026, 3, 10), date(2026, 5, 19)
    ohlc = _ohlc({g1: 100.0, g2: 110.0})
    plano = ohlc.assign(maximo=ohlc.cierre, minimo=ohlc.cierre)     # proveedor que solo da cierres
    r = divergencias.analizar(plano, _fondos({g1: 60_000.0, g2: 20_000.0}), date(2026, 6, 15), RD)
    assert r["estado"] == "sin_rango_diario" and r["bajista"] is None and r["barras_sin_rango"] == 1.0


# ================================================================ CLI
def test_cli_json_estricto_y_ascii_en_tuberia(cache, capsys):
    """Salida canalizada: JSON estricto (sin NaN) y solo ASCII, para que ningún intérprete de
    órdenes estropee los acentos."""
    cli.main(["sesgo", "GC", "--fecha", "2026-11-26"])
    texto = capsys.readouterr().out
    assert texto.isascii() and "NaN" not in texto and "Infinity" not in texto

    def prohibido(c):
        raise AssertionError(f"constante no permitida en JSON: {c}")
    r = json.loads(texto, parse_constant=prohibido)
    assert "índice" in r["evidencias_a_favor"][0]["texto"]     # los acentos se recuperan al leer
    assert len(texto) < 14_000                                   # tamaño tal como se imprime


def test_cli_par_invertido_en_sesgo_y_en_estacional(cache, capsys):
    from atlas.datos import almacen
    df = precios_fixture("DEXUSEU")                              # serie real como sustituto de DEXCAUS
    almacen.guardar("precios", "fred_DEXCAUS", df.assign(fecha=df.fecha.astype(str)))
    _, directo = _ejecutar(capsys, "estacional", "CAD", "--desde", "2026-11-26", "--hasta", "2026-12-23",
                           "--fecha", "2026-11-26")
    _, par = _ejecutar(capsys, "estacional", "USDCAD", "--desde", "2026-11-26", "--hasta", "2026-12-23",
                       "--fecha", "2026-11-26")
    assert par["activo"] == "CAD" and par["solicitado"] == "USDCAD" and "par_invertido" in par
    assert par["direccion"] == directo["direccion"]
    contrario = {"alcista": "bajista", "bajista": "alcista", None: None}
    assert par["direccion_del_par"] == contrario[directo["direccion"]]
    assert "direccion_del_par" not in directo
    _, sesgo = _ejecutar(capsys, "sesgo", "USDCAD", "--fecha", "2026-11-26")
    assert sesgo["activo"] == "CAD" and "par_invertido" in sesgo and "sesgo_del_futuro" in sesgo


@pytest.mark.parametrize("argumentos,texto", [
    (["sesgo", "GC", "--fecha", "26-11-2026"], "AAAA-MM-DD"),
    (["escanear", "--grupo", "metals"], "--grupo debe ser uno de"),
    (["estacional", "ES", "--desde", "2026-12-23", "--hasta", "2026-11-26"], "posterior"),
    (["probar", "GC", "--paso", "-5"], "mayor que 0"),
    (["probar", "GC", "--desde", "2026-01-01", "--hasta", "2025-01-01"], "posterior"),
    (["sesgo", "NOEXISTE"], "Activo desconocido"),
])
def test_cli_peticion_no_valida_devuelve_error_y_codigo_2(cache, capsys, argumentos, texto):
    codigo, r = _ejecutar(capsys, *argumentos)
    assert codigo == 2 and texto in r["error"]


def test_cli_cache_vacia_lo_dice(tmp_path, monkeypatch, capsys):
    from atlas import sesgo
    monkeypatch.setenv("ATLAS_DATA_DIR", str(tmp_path / "vacia"))
    sesgo._CACHE_REFERENCIAS.clear()
    codigo, r = _ejecutar(capsys, "escanear", "--grupo", "bonos")
    sesgo._CACHE_REFERENCIAS.clear()
    assert codigo == 0 and r["con_sesgo"] == 0 and "atlas actualizar" in r["aviso"]
    assert not (tmp_path / "vacia").exists()                     # leer no crea la carpeta


def test_cli_escanear_ordena_por_fuerza(monkeypatch, capsys, cache):
    """Orden: con sesgo antes que neutrales; fuerte > moderado > débil; a igualdad, más puntuación."""
    from atlas import sesgo
    falsos = {"GC": ("ALCISTA", "debil", 2), "SI": ("BAJISTA", "fuerte", -4), "PL": ("NEUTRAL", None, 1),
              "PA": ("ALCISTA", "moderado", 3), "HG": ("ALCISTA", "fuerte", 5)}

    def fila(r):
        s, f, p = falsos[r["activo"]]
        return {"activo": r["activo"], "sesgo": s, "fuerza": f, "puntuacion": p, "cot_informe": "x", "precio_hasta": "x"}
    monkeypatch.setattr(sesgo, "fila_resumen", fila)
    _, r = _ejecutar(capsys, "escanear", "--grupo", "metales", "--fecha", "2026-11-26")
    assert [f["activo"] for f in r["activos"]] == ["HG", "SI", "PA", "GC", "PL"]


# ================================================================ backtest
def test_retorno_posterior_del_backtest():
    import numpy as np
    from atlas.backtest import retorno_posterior
    fechas = np.array([d.date() for d in pd.bdate_range("2026-01-05", periods=60)], dtype="datetime64[D]")
    px = np.linspace(100.0, 159.0, 60)
    corte = date(2026, 1, 10)                                    # sábado: la entrada es el lunes 12
    r = retorno_posterior(fechas, px, corte, 28)
    entrada = px[list(fechas).index(np.datetime64("2026-01-12"))]
    salida = px[list(fechas).index(np.datetime64("2026-02-09"))]
    assert r == pytest.approx(salida / entrada - 1)
    assert retorno_posterior(fechas, px, date(2026, 3, 20), 28) is None        # el horizonte no ha terminado
    assert retorno_posterior(fechas, px, date(2025, 11, 1), 28) is None        # no hay cierre cerca del corte
    con_hueco = np.delete(fechas, np.s_[10:40]), np.delete(px, np.s_[10:40])
    assert retorno_posterior(*con_hueco, corte, 28) is None                    # hueco al final del horizonte


def test_backtest_da_acierto_esperado_y_exceso(cache, capsys):
    codigo, r = _ejecutar(capsys, "probar", "GC", "--desde", "2024-01-01", "--hasta", "2026-06-01", "--paso", "28")
    assert codigo == 0 and r["cortes_evaluados"] == 32
    base = r["tasa_base_por_activo"]["GC"]
    assert set(base) == {"4s", "8s", "3m"} and all(0 <= b["sube"] <= 1 and 0 <= b["baja"] <= 1 for b in base.values())
    assert "ALCISTA" in r["resultado"] and "BAJISTA" not in r["resultado"]      # el oro de 2024-26 solo dio alcistas
    for h, fila in r["resultado"]["ALCISTA"].items():
        # con un solo activo, lo esperado sin señal es su propia tasa base de subidas
        assert fila["acierto_esperado"] == pytest.approx(base[h]["sube"], abs=1e-4)
        assert 0 < fila["senales"] <= 32 and fila["error_tipico"] > 0
        assert fila["exceso"] == pytest.approx(fila["acierto"] - base[h]["sube"], abs=2e-4)
    assert any("NO son independientes" in a for a in r["advertencias"])
