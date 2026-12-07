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
    reglas["sesgo"]["anclas"] = ["cot", "valoracion"]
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
    ("sesgo.anclas", [], "debe incluir `cot`"),
    ("sesgo.anclas", ["valoracion"], "debe incluir `cot`"),
    ("backtest.desde", "enero", "AAAA-MM-DD"),
    ("backtest.horizontes_evaluacion", {"4s": 0}, "enteros positivos"),
    ("sesgo.bajista", {"permitido": "no", "minimo_para_sesgo": 2}, "debe ser true o false"),
    ("sesgo.bajista", {"permitido": True}, "falta la clave"),
    ("sesgo.estacionalidad_puede_restar", "false", "debe ser true o false"),
    ("sesgo.solo_alcista", ["indexes"], "solo admite"),
    ("cot.ventanas", {"6M": 26, "1A": "52"}, "semanas"),
    ("valoracion.referencias", {"DXY": {"vota": "si"}}, "vota: true|false"),
    ("valoracion.grupos_de_voto", [["BONOS", "PLATA"]], "grupos de 2 o más referencias"),
    ("valoracion.grupos_de_voto", [["BONOS"]], "grupos de 2 o más referencias"),
    ("valoracion.grupos_de_voto", [["BONOS", "TIPOS"], ["TIPOS", "DXY"]], "no puede estar en dos grupos"),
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


def test_cli_escanear_no_ordena_por_fuerza(monkeypatch, capsys, cache):
    """Orden: con sesgo antes que neutrales y, dentro, por estadísticas COT válidas. La fuerza no
    ordena: «débil» con 7 estadísticas va antes que «fuerte» con 1."""
    from atlas import sesgo
    falsos = {"GC": ("ALCISTA", "debil", 2, 7), "SI": ("BAJISTA", "fuerte", -4, 1), "PL": ("NEUTRAL", None, 1, 5),
              "PA": ("ALCISTA", "moderado", 3, 3), "HG": ("NEUTRAL", None, 0, 0)}

    def fila(r):
        s, f, p, n = falsos[r["activo"]]
        return {"activo": r["activo"], "cot_estadisticas_validas": n, "sesgo": s, "fuerza": f, "puntuacion": p,
                "cot_informe": "x", "precio_hasta": "x"}
    monkeypatch.setattr(sesgo, "fila_resumen", fila)
    _, r = _ejecutar(capsys, "escanear", "--grupo", "metales", "--fecha", "2026-11-26")
    assert [f["activo"] for f in r["activos"]] == ["GC", "PA", "SI", "PL", "HG"]
    assert "no por fuerza" in r["orden"]


def test_fila_del_escaneo_muestra_primero_el_cot_y_las_evidencias(oro):
    from atlas.sesgo import fila_resumen
    fila = fila_resumen(calcular(oro, "2026-11-26", REGLAS))
    campos = list(fila)
    assert campos.index("cot_estadisticas_validas") < campos.index("evidencias") < campos.index("sesgo") < campos.index("fuerza")
    assert fila["cot_estadisticas_validas"] > 0 and fila["sesgo"] == "ALCISTA"
    assert any(e.startswith("COT alcista: ") and "en extremo" in e and "% de" in e for e in fila["evidencias"])
    assert any(e.startswith("Valoración alcista: infravalorado frente a") for e in fila["evidencias"])
    assert not any("Estacionalidad" in e for e in fila["evidencias"])      # la del oro es frágil: no cuenta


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
    assert r["reglas"]["version"] == REGLAS["version"]
    base = r["tasa_base_por_activo"]["GC"]
    assert set(base) == {"4s", "8s", "3m"} and all(0 <= b["sube"] <= 1 and 0 <= b["baja"] <= 1 for b in base.values())
    assert "ALCISTA" in r["resultado"]
    for direccion, tasa in (("ALCISTA", "sube"), ("BAJISTA", "baja")):
        for h, fila in r["resultado"].get(direccion, {}).items():
            # con un solo activo, lo esperado sin señal es su propia tasa base de subidas (o de bajadas)
            assert fila["acierto_esperado"] == pytest.approx(base[h][tasa], abs=1e-4)
            assert 0 < fila["senales"] <= 32 and fila["error_tipico"] >= 0
            assert fila["exceso"] == pytest.approx(fila["acierto"] - base[h][tasa], abs=2e-4)
    assert any("NO son independientes" in a for a in r["advertencias"])


def test_backtest_separa_ajuste_y_validacion(cache, capsys):
    """Los cortes hasta 2019 van al periodo de ajuste y los de 2020 en adelante a la validación;
    cada periodo lleva su propia tasa base y juntos suman el total."""
    _, r = _ejecutar(capsys, "probar", "GC", "--desde", "2018-01-01", "--hasta", "2022-01-01", "--paso", "28")
    aj, va = r["periodos"]["ajuste"], r["periodos"]["validacion"]
    assert (aj["desde"], aj["hasta"]) == ("2018-01-01", "2019-12-31")
    assert (va["desde"], va["hasta"]) == ("2020-01-01", "2022-01-01")
    assert aj["cortes_evaluados"] + va["cortes_evaluados"] == r["cortes_evaluados"] == 53
    assert aj["cortes_evaluados"] == 27                       # del 2018-01-01 al 2019-12-30, cada 28 días

    def senales(bloque, h="4s"):
        return bloque["resultado"].get("TODOS", {}).get(h, {}).get("senales", 0)
    assert senales(aj) + senales(va) == senales(r) > 0
    # la tasa base de cada periodo sale solo de sus cortes
    assert aj["tasa_base_por_activo"]["GC"]["4s"]["cortes"] + va["tasa_base_por_activo"]["GC"]["4s"]["cortes"] \
        == r["tasa_base_por_activo"]["GC"]["4s"]["cortes"]
    for bloque in (aj, va):
        assert set(bloque) >= {"resultado", "por_fuerza", "por_grupo", "por_composicion", "por_estadisticas_cot"}
    assert any("periodo de ajuste" in a for a in r["advertencias"])


def test_backtest_composicion_y_tramos():
    from atlas.backtest import composicion, tramo_estadisticas
    r = {"sesgo": "ALCISTA", "cot": {"reforzado": True},
         "factores": {"cot": {"puntos": 3}, "valoracion": {"puntos": 1}, "estacionalidad": {"puntos": -1}}}
    assert composicion(r) == "cot_reforzado+valoracion"       # la estacionalidad va en contra: no cuenta
    r = {"sesgo": "BAJISTA", "cot": {"reforzado": False},
         "factores": {"cot": {"puntos": -2}, "estacionalidad": {"puntos": -1}}}
    assert composicion(r) == "cot+estacionalidad"
    assert [tramo_estadisticas(n) for n in (1, 2, 3, 4, 6, 7, 15)] == ["1", "2-3", "2-3", "4-6", "4-6", "7_o_mas", "7_o_mas"]


def test_backtest_desglose_por_direccion_y_puntos_es_acumulado():
    """«BAJISTA_3+» contiene las señales bajistas con 3 puntos o más: sirve para ver qué pasaría
    al exigirle más al sesgo bajista sin repetir el backtest."""
    from atlas.backtest import Acumulador
    ac = Acumulador()

    def senal(sesgo, puntos, ret):
        r = {"sesgo": sesgo, "fuerza": "debil", "puntuacion": puntos, "factores": {"cot": {"puntos": puntos}},
             "cot": {"reforzado": False, "casos": [{"cuenta": True}]}}
        ac.corte("X", {"4s": ret}, con_cot=True)
        ac.senal(date(2015, 1, 5), "X", "metales", r, {"4s": ret})
    senal("BAJISTA", -2, -0.01)
    senal("BAJISTA", -3, 0.02)
    senal("BAJISTA", -4, -0.03)
    senal("ALCISTA", 5, 0.01)
    d = ac.resumir()["por_direccion_y_puntos"]
    assert {k: v["4s"]["senales"] for k, v in d.items()} == {
        "BAJISTA_2+": 3, "BAJISTA_3+": 2, "BAJISTA_4+": 1,
        "ALCISTA_2+": 1, "ALCISTA_3+": 1, "ALCISTA_4+": 1, "ALCISTA_5+": 1}
    assert d["BAJISTA_3+"]["4s"]["acierto"] == 0.5 and d["BAJISTA_4+"]["4s"]["acierto"] == 1.0
    g = ac.resumir()["por_direccion_y_grupo"]
    assert set(g) == {"BAJISTA_metales", "ALCISTA_metales"}


@pytest.mark.parametrize("periodos,texto", [
    ({"ajuste": ["2012-01-01"]}, "AAAA-MM-DD"),
    ({"ajuste": ["2020-01-01", "2012-01-01"]}, "termina antes de empezar"),
    ({"ajuste": ["enero", None]}, "AAAA-MM-DD"),
])
def test_periodos_del_backtest_mal_escritos(periodos, texto):
    reglas = copy.deepcopy(REGLAS)
    reglas["backtest"]["periodos"] = periodos
    with pytest.raises(ReglasNoValidas, match=texto):
        validar_reglas(reglas)


# ================================================================ aviso de ajuste de roll parcial
def test_aviso_cuando_los_futuros_solo_tienen_ajuste_parcial(oro):
    """Energía, granos, softs y carnes: el JSON avisa de que la serie está ajustada solo en parte."""
    parcial = copy.copy(oro)
    parcial.calidad_cierres = "futuro_continuo_ajuste_parcial_de_roll"
    r = calcular(parcial, "2026-11-26", REGLAS)
    assert sum("ajuste de roll solo parcial" in a for a in r["avisos"]) == 1
    assert r["datos"]["calidad_cierres"] == "futuro_continuo_ajuste_parcial_de_roll"
    for limpia in ("contado", "futuro_retroajustado_por_el_proveedor", "futuro_continuo_curva_plana_casi_sin_ajuste_de_roll"):
        otra = copy.copy(oro)
        otra.calidad_cierres = limpia
        assert not any("ajuste de roll solo parcial" in a for a in calcular(otra, "2026-11-26", REGLAS)["avisos"])


def test_que_activos_del_catalogo_llevan_el_aviso_de_roll_parcial():
    from atlas.datos import rolls
    cat = cargar_catalogo()
    parciales = sorted(a.id for a in cat.activos if a.serie_cierres.proveedor == "yahoo"
                       and a.serie_cierres.simbolo.endswith("=F")
                       and rolls.regla_de(a.serie_cierres.simbolo).perfil == "curva_marcada")
    assert parciales == sorted(["CL", "BZ", "NG", "HO", "RB", "ZW", "ZC", "ZS", "ZM", "ZL",
                                "KC", "CC", "SB", "CT", "OJ", "LE", "GF", "HE"])


# ================================================================ revisión de la versión 2
def test_informe_esperado_cuando_la_cftc_fecha_el_informe_en_lunes():
    """Navidad de 2020: informe fechado el lunes 21 y publicado el lunes 28 a las 15:30. Esperar al
    martes «teórico» (publicación el 29) daba por bueno un día entero un COT atrasado."""
    antes = informe_esperado(instante_de_corte("2020-12-28")[0])
    despues = informe_esperado(instante_de_corte("2020-12-29")[0])
    assert antes == date(2020, 12, 15) and despues == date(2020, 12, 21)
    # semana normal: lunes y martes dan la misma publicación; se espera el martes
    assert informe_esperado(instante_de_corte("2026-11-21")[0]) == date(2026, 11, 17)


def test_dgs10_no_se_usa_el_dia_en_que_aun_no_se_ha_publicado(series):
    """FRED publica el tipo de un día al día hábil siguiente: con retraso, el corte del miércoles 25
    no puede usar la barra del martes 24. (El cableado real y los fines de semana se prueban en
    test_revision_c40a2fd.py.)"""
    corte = date(2026, 11, 25)                      # DGS10 del fixture llega hasta el 24
    refs = {"TIPOS": {"nombre": "DGS10", "datos": series["DGS10"], "activo_propio": None}}
    reglas = {**RV, "min_referencias": 1}
    sin_retraso = valorar("GC", series["GC"], refs, corte, reglas)
    con_retraso = valorar("GC", series["GC"], {"TIPOS": {**refs["TIPOS"], "retraso_dias": 1}}, corte, reglas)
    habiles = valorar("GC", series["GC"], {"TIPOS": {**refs["TIPOS"], "retraso_habiles": 1}}, corte, reglas)
    assert sin_retraso["componentes"]["TIPOS"]["fecha"] == "2026-11-24"
    assert con_retraso["componentes"]["TIPOS"]["fecha"] == "2026-11-23"
    assert habiles["componentes"]["TIPOS"]["fecha"] == "2026-11-23"
    cat = cargar_catalogo()
    assert cat.referencias_valoracion["TIPOS"]["serie"].retraso_habiles == 1
    assert cat.por_id("EUR").referencia.retraso_dias == 7 and cat.por_id("JPY").referencia.retraso_dias == 7
    assert cat.por_id("ES").referencia.retraso_dias == 0 and cat.por_id("GC").precio.retraso_dias == 0


def test_los_casos_no_usan_precios_aun_no_publicados(oro):
    """Con una serie que se publica con retraso, un caso confirmado en los últimos días aún no se conoce."""
    from atlas.calculo.cot_casos import senales_actuales
    corte = date(2026, 11, 26)
    tabla = oro.tabla
    normal = senales_actuales(tabla, oro.casos, corte, REGLAS)
    atrasada = senales_actuales(tabla, oro.casos, corte, REGLAS, corte_datos=corte - timedelta(days=400))
    assert [s["caducada"] for s in normal] == [s["caducada"] for s in atrasada]     # la caducidad usa el corte real
    assert sum(s["casos"] for s in atrasada) < sum(s["casos"] for s in normal)       # menos casos conocidos
    igual = senales_actuales(tabla, oro.casos, corte, REGLAS, corte_datos=corte)
    assert igual == normal


def test_resumen_con_un_nombre_larguisimo_sigue_por_debajo_de_1_kb(oro):
    from atlas.sesgo import RESUMEN_MAX_BYTES, _bytes_json, resumen
    r = calcular(oro, "2026-11-26", REGLAS, solicitado="XAUUSD." + "m" * 1200)
    corto = resumen(r)
    assert _bytes_json(corto) < RESUMEN_MAX_BYTES and len(corto["solicitado"]) <= 24
    assert corto["sesgo"] == r["sesgo"] and corto["reglas_sha"] == r["reglas"]["sha256"][:8]


def test_precios_de_giros_retroajustados_tambien_con_serie_del_proveedor(series):
    cot = _cot_real("ES")
    for calidad, esperado in (("futuro_retroajustado_por_el_proveedor", True),
                              ("futuro_continuo_ajuste_parcial_de_roll", True),
                              ("futuro_continuo_sin_ajuste_de_roll", None), ("contado", None)):
        datos = _datos("ES", cot, series["ES_FUT"], series["GSPC"], series)
        datos.calidad_precio = calidad
        div = calcular(datos, "2026-11-26", REGLAS)["divergencia_fondos"]
        assert div.get("precios_retroajustados_por_roll") is esperado, calidad


def test_backtest_la_tasa_base_es_la_del_periodo_y_solo_de_cortes_con_cot():
    """Propiedad central del cambio 3: `acierto_esperado` de un periodo sale de la tasa base de ESE
    periodo, y la tasa base solo cuenta los cortes en los que el activo podía tener sesgo."""
    from atlas.backtest import Acumulador
    r = {"sesgo": "ALCISTA", "fuerza": "debil", "puntuacion": 2, "factores": {"cot": {"puntos": 2}},
         "cot": {"reforzado": False, "casos": [{"cuenta": True}]}}
    ajuste, validacion, total = Acumulador(), Acumulador(), Acumulador()
    # ajuste: 4 cortes con COT, sube en 3; validación: 4 cortes con COT, sube en 1; y 6 cortes SIN COT que suben
    for i, ret in enumerate([0.01, 0.02, 0.03, -0.01]):
        for ac in (ajuste, total):
            ac.corte("X", {"4s": ret}, con_cot=True)
    for i, ret in enumerate([0.01, -0.02, -0.03, -0.01]):
        for ac in (validacion, total):
            ac.corte("X", {"4s": ret}, con_cot=True)
    for _ in range(6):
        for ac in (ajuste, validacion, total):
            ac.corte("X", {"4s": 0.05}, con_cot=False)
    for ac in (ajuste, total):
        ac.senal(date(2015, 1, 5), "X", "metales", r, {"4s": 0.01})
    for ac in (validacion, total):
        ac.senal(date(2021, 1, 4), "X", "metales", r, {"4s": -0.02})
    a, v, t_ = (x.resumir() for x in (ajuste, validacion, total))
    assert a["tasa_base_por_activo"]["X"]["4s"] == {"cortes": 4, "sube": 0.75, "baja": 0.25, "mov_medio": 0.0125}
    assert v["tasa_base_por_activo"]["X"]["4s"]["cortes"] == 4 and v["tasa_base_por_activo"]["X"]["4s"]["sube"] == 0.25
    assert t_["tasa_base_por_activo"]["X"]["4s"]["cortes"] == 8 and t_["tasa_base_por_activo"]["X"]["4s"]["sube"] == 0.5
    assert a["resultado"]["ALCISTA"]["4s"]["acierto_esperado"] == 0.75 and a["resultado"]["ALCISTA"]["4s"]["exceso"] == 0.25
    assert v["resultado"]["ALCISTA"]["4s"]["acierto_esperado"] == 0.25 and v["resultado"]["ALCISTA"]["4s"]["exceso"] == -0.25
    assert t_["resultado"]["ALCISTA"]["4s"]["acierto_esperado"] == 0.5
    assert a["cortes_evaluados"] == 10 and a["fechas_con_alguna_senal"] == 1
