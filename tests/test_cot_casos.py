"""Casos por extremo: filtros 6 / 60 % / media a favor, caducidad, horizontes y sin solapes."""
import gzip
import json
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from atlas.calculo.cot_casos import construir_casos, estadistica, senales_actuales
from atlas.calculo.cot_indice import tabla_indices
from atlas.config import cargar_reglas
from atlas.datos.cot import CAMPOS_SOCRATA, normalizar
from atlas.datos.publicaciones import publicacion

from .conftest import FIXTURES, precios_fixture

REGLAS = cargar_reglas()
VENTANAS = list(REGLAS["cot"]["ventanas"])


# ---------------------------------------------------------------- utilidades sintéticas
def _tabla(indices_comm_6m: list[float], inicio=date(2015, 1, 6)) -> pd.DataFrame:
    """Tabla semanal (martes) con el índice de commercials|6M dado; el resto, neutro (50)."""
    n = len(indices_comm_6m)
    fechas = [inicio + timedelta(weeks=i) for i in range(n)]
    t = pd.DataFrame({"fecha_informe": fechas, "fecha_publicacion": [publicacion(f)[0] for f in fechas]})
    for grupo in ("commercials", "fondos", "minoristas"):
        for v in VENTANAS:
            t[f"{grupo}|{v}"] = 50.0
    t["commercials|6M"] = indices_comm_6m
    return t


def _precios(inicio: date, dias: int, valor=100.0, pendiente=0.0) -> pd.DataFrame:
    fechas = [d.date() for d in pd.bdate_range(inicio, periods=dias)]
    return pd.DataFrame({"fecha": fechas, "cierre": [valor + pendiente * i for i in range(dias)]})


def _serie_con_extremos(posiciones: list[int], largo: int, total: int) -> list[float]:
    """Índice 50 salvo `largo` semanas a 90 a partir de cada posición."""
    s = [50.0] * total
    for p in posiciones:
        for k in range(largo):
            s[p + k] = 90.0
    return s


# ---------------------------------------------------------------- definición de caso
def test_un_caso_nace_solo_al_entrar_en_el_extremo():
    tabla = _tabla(_serie_con_extremos([10, 40], largo=5, total=80))
    casos = construir_casos(tabla, _precios(date(2015, 1, 1), 700, pendiente=0.1), REGLAS)
    c = casos[(casos.grupo == "commercials") & (casos.ventana == "6M") & (casos.horizonte == "4s")]
    # 2 entradas en extremo (no 10 informes en extremo)
    assert len(c) == 2
    assert list(c.fecha_informe) == [tabla.fecha_informe[10], tabla.fecha_informe[40]]
    assert set(c.extremo) == {"largo"} and set(c.signo) == {1}


def test_entrada_en_el_primer_cierre_posterior_a_la_publicacion():
    tabla = _tabla(_serie_con_extremos([10], largo=3, total=40))
    px = _precios(date(2015, 1, 1), 300, pendiente=0.1)
    c = construir_casos(tabla, px, REGLAS)
    fila = c[(c.horizonte == "4s") & (c.ventana == "6M")].iloc[0]
    pub = tabla.fecha_publicacion[10]                      # viernes
    assert pub.weekday() == 4
    assert fila.fecha_entrada == pub + timedelta(days=3)   # lunes siguiente
    assert fila.fecha_entrada > fila.publicado > fila.fecha_informe


def test_horizontes_4s_8s_3m_en_dias_de_calendario():
    tabla = _tabla(_serie_con_extremos([10], largo=3, total=60))
    px = _precios(date(2015, 1, 1), 400, pendiente=0.1)
    c = construir_casos(tabla, px, REGLAS)
    c = c[c.ventana == "6M"].set_index("horizonte")
    for h, dias in (("4s", 28), ("8s", 56), ("3m", 91)):
        assert 0 <= (c.loc[h, "fecha_entrada"] + timedelta(days=dias) - c.loc[h, "fecha_salida"]).days <= 3
    entrada = px.set_index("fecha").cierre[c.loc["4s", "fecha_entrada"]]
    salida = px.set_index("fecha").cierre[c.loc["4s", "fecha_salida"]]
    assert c.loc["4s", "retorno"] == pytest.approx(salida / entrada - 1)


def test_minoristas_se_leen_a_la_contra():
    tabla = _tabla([50.0] * 40)
    tabla["minoristas|6M"] = _serie_con_extremos([10], largo=3, total=40)
    c = construir_casos(tabla, _precios(date(2015, 1, 1), 300, pendiente=0.1), REGLAS)
    fila = c[(c.grupo == "minoristas") & (c.horizonte == "4s")].iloc[0]
    assert fila.extremo == "largo" and fila.signo == -1
    assert fila.retorno < 0          # el precio subió: para la lectura contraria es un fallo


def test_sin_solapes():
    # entradas en extremo cada 6 semanas: los casos a 3 meses (13 semanas) se solapan
    tabla = _tabla(_serie_con_extremos([10, 16, 22, 28, 34, 40], largo=2, total=80))
    c = construir_casos(tabla, _precios(date(2015, 1, 1), 700, pendiente=0.1), REGLAS)
    c = c[(c.ventana == "6M") & (c.grupo == "commercials")]
    tres_meses = c[c.horizonte == "3m"].sort_values("fecha_entrada")
    validos = tres_meses[~tres_meses.solapado]
    assert len(tres_meses) == 6 and len(validos) == 2
    entradas, salidas = list(validos.fecha_entrada), list(validos.fecha_salida)
    assert all(entradas[i + 1] > salidas[i] for i in range(len(validos) - 1))
    # a 4 semanas no se solapan: cuentan los 6
    assert int((~c[c.horizonte == "4s"].solapado).sum()) == 6


def test_caso_incompleto_no_se_cuenta():
    tabla = _tabla(_serie_con_extremos([10], largo=3, total=40))
    px = _precios(date(2015, 1, 1), 300, pendiente=0.1)
    entrada = publicacion(tabla.fecha_informe[10])[0] + timedelta(days=3)
    recortado = px[px.fecha <= entrada + timedelta(days=40)]     # hay 4 semanas, no 8
    c = construir_casos(tabla, recortado, REGLAS)
    assert set(c[c.ventana == "6M"].horizonte) == {"4s"}


# ---------------------------------------------------------------- filtros 6 / 60 % / media
def _casos_fabricados(retornos: list[float]) -> pd.DataFrame:
    base = date(2010, 1, 4)
    return pd.DataFrame([{
        "grupo": "commercials", "ventana": "6M", "extremo": "largo", "signo": 1,
        "fecha_informe": base + timedelta(days=200 * i), "publicado": base + timedelta(days=200 * i + 3),
        "indice": 90.0, "horizonte": "4s", "fecha_entrada": base + timedelta(days=200 * i + 6),
        "fecha_objetivo": base + timedelta(days=200 * i + 34),
        "fecha_confirmacion": base + timedelta(days=200 * i + 34),
        "fecha_salida": base + timedelta(days=200 * i + 34), "retorno": r, "solapado": False,
    } for i, r in enumerate(retornos)])


def _est(retornos, corte=date(2030, 1, 1)):
    return estadistica(_casos_fabricados(retornos), "commercials", "6M", "largo", "4s", corte, REGLAS)


def test_100_por_cien_con_4_casos_no_cuenta():
    e = _est([0.05, 0.03, 0.02, 0.04])
    assert e["casos"] == 4 and e["acierto"] == 1.0 and e["valida"] is False
    assert "menos_de_6_casos" in e["motivo"]


def test_6_casos_60_por_cien_y_media_positiva_cuenta():
    e = _est([0.05, 0.03, 0.02, 0.04, -0.01, -0.02])        # 4 de 6 = 66,7 %
    assert e == {"casos": 6, "aciertos": 4, "acierto": pytest.approx(0.6667, abs=1e-4),
                 "mov_medio": pytest.approx(0.01833, abs=1e-5), "valida": True, "motivo": None}


def test_acierto_por_debajo_del_60_no_cuenta():
    e = _est([0.05, 0.03, 0.02, -0.01, -0.01, -0.01, 0.2, -0.01, -0.01, -0.01])   # 4 de 10
    assert e["valida"] is False and "acierto_menor_de_60" in e["motivo"]


def test_media_en_contra_no_cuenta_aunque_acierte_mucho():
    e = _est([0.01, 0.01, 0.01, 0.01, 0.01, -0.30])          # 83 % de acierto, media negativa
    assert e["acierto"] > 0.8 and e["mov_medio"] < 0 and e["valida"] is False
    assert e["motivo"] == "movimiento_medio_en_contra"


def test_el_60_exacto_cuenta():
    e = _est([0.02] * 6 + [-0.01] * 4)                       # 6 de 10
    assert e["acierto"] == 0.6 and e["valida"] is True


def test_estadistica_sin_look_ahead():
    """Con una fecha de corte solo cuentan los casos cuyo objetivo es anterior a ella."""
    retornos = [0.02] * 8
    casos = _casos_fabricados(retornos)
    corte = casos.fecha_confirmacion.iloc[4]                     # el objetivo del 5.º caso es ese mismo día
    e = estadistica(casos, "commercials", "6M", "largo", "4s", corte, REGLAS)
    assert e["casos"] == 4 and e["valida"] is False
    assert estadistica(casos, "commercials", "6M", "largo", "4s", corte + timedelta(days=1), REGLAS)["casos"] == 5


# ---------------------------------------------------------------- caducidad
def _escenario_extremo_actual(semanas_en_extremo: int):
    """7 casos históricos ganadores y, al final, un extremo que dura `semanas_en_extremo`."""
    total = 200
    serie = _serie_con_extremos([10, 30, 50, 70, 90, 110, 130], largo=2, total=total)
    for k in range(semanas_en_extremo):
        serie[total - 1 - k] = 90.0
    tabla = _tabla(serie, inicio=date(2015, 1, 6))
    px = _precios(date(2015, 1, 1), 1100, pendiente=0.05)
    return tabla, construir_casos(tabla, px, REGLAS)


def test_senal_reciente_vigente_y_valida():
    tabla, casos = _escenario_extremo_actual(1)
    pub = tabla.fecha_publicacion.iloc[-1]
    senales = senales_actuales(tabla, casos, pub + timedelta(days=1), REGLAS)
    s = {x["horizonte"]: x for x in senales if x["ventana"] == "6M" and x["grupo"] == "commercials"}
    assert set(s) == {"4s", "8s", "3m"}
    for h in s.values():
        assert h["casos"] == 7 and h["acierto"] == 1.0 and h["valida"] and not h["caducada"] and h["cuenta"]
        assert h["direccion"] == "alcista" and h["senal_desde"] == str(pub) and h["semanas_en_extremo"] == 1


def test_caducidad_por_horizonte():
    """Extremo que dura 6 semanas: la estadística a 4 semanas ya caducó; 8 semanas y 3 meses siguen vivas."""
    tabla, casos = _escenario_extremo_actual(6)
    corte = tabla.fecha_publicacion.iloc[-1] + timedelta(days=1)
    senales = senales_actuales(tabla, casos, corte, REGLAS)
    s = {x["horizonte"]: x for x in senales if x["ventana"] == "6M" and x["grupo"] == "commercials"}
    inicio = tabla.fecha_publicacion.iloc[-6]
    assert s["4s"]["senal_desde"] == str(inicio) and s["4s"]["semanas_en_extremo"] == 6
    assert s["4s"]["caducada"] and not s["4s"]["cuenta"] and s["4s"]["valida"]
    assert not s["8s"]["caducada"] and s["8s"]["cuenta"]
    assert not s["3m"]["caducada"] and s["3m"]["cuenta"]
    assert s["4s"]["vence"] == str(inicio + timedelta(days=28))


def test_extremo_muy_antiguo_caduca_en_todos_los_horizontes():
    tabla, casos = _escenario_extremo_actual(20)
    corte = tabla.fecha_publicacion.iloc[-1] + timedelta(days=1)
    senales = [x for x in senales_actuales(tabla, casos, corte, REGLAS) if x["ventana"] == "6M"]
    assert senales and all(x["caducada"] and not x["cuenta"] for x in senales)


def test_sin_extremo_no_hay_senales():
    tabla = _tabla([50.0] * 60)
    casos = construir_casos(tabla, _precios(date(2015, 1, 1), 500), REGLAS)
    assert senales_actuales(tabla, casos, date(2016, 6, 1), REGLAS) == []


# ---------------------------------------------------------------- datos reales (oro)
@pytest.fixture(scope="module")
def oro():
    crudo = json.load(gzip.open(FIXTURES / "cot-2026-11-17" / "GC.json.gz", "rt", encoding="utf8"))
    df = normalizar(pd.DataFrame(crudo["raw"]).rename(columns=CAMPOS_SOCRATA))
    px = precios_fixture("GC")
    tabla = tabla_indices(df, REGLAS["cot"])
    return df, px, tabla, construir_casos(tabla, px, REGLAS)


def test_oro_real_invariantes(oro):
    _, px, _, casos = oro
    assert len(casos) > 500
    assert (casos.fecha_entrada > casos.publicado).all() and (casos.publicado > casos.fecha_informe).all()
    assert (casos.fecha_salida > casos.fecha_entrada).all()
    dias = {"4s": 28, "8s": 56, "3m": 91}
    for h, d in dias.items():
        sel = casos[casos.horizonte == h]
        duracion = (pd.to_datetime(sel.fecha_salida) - pd.to_datetime(sel.fecha_entrada)).dt.days
        assert duracion.max() <= d and duracion.min() >= d - 7
        assert ((pd.to_datetime(sel.fecha_objetivo) - pd.to_datetime(sel.fecha_entrada)).dt.days == d).all()
    # sin solapes dentro de cada grupo/ventana/extremo/horizonte
    for _, g in casos[~casos.solapado].groupby(["grupo", "ventana", "extremo", "horizonte"]):
        g = g.sort_values("fecha_entrada")
        assert (g.fecha_entrada.iloc[1:].to_numpy() > g.fecha_salida.iloc[:-1].to_numpy()).all()
    assert set(casos.fecha_entrada) <= set(px.fecha)


def test_oro_real_estadistica_recalculada_a_mano(oro):
    """Recalcula con los precios crudos el % de acierto y la media de una cohorte y la compara."""
    df, px, tabla, casos = oro
    corte = date(2026, 11, 26)
    cierre = px.set_index("fecha").cierre
    fechas = list(cierre.index)
    for grupo, signo in (("commercials", 1), ("minoristas", -1)):
        sel = casos[(casos.grupo == grupo) & (casos.ventana == "1A") & (casos.extremo == "largo")
                    & (casos.horizonte == "8s") & ~casos.solapado & (casos.fecha_confirmacion < corte)]
        assert len(sel) >= 6
        a_mano = []
        for _, c in sel.iterrows():
            entrada = next(f for f in fechas if f > c.publicado)
            salida = max(f for f in fechas if f <= entrada + timedelta(days=56))
            a_mano.append((cierre[salida] / cierre[entrada] - 1) * signo)
        e = estadistica(casos, grupo, "1A", "largo", "8s", corte, REGLAS)
        assert e["casos"] == len(a_mano)
        assert e["acierto"] == pytest.approx(np.mean([r > 0 for r in a_mano]), abs=1e-4)
        assert e["mov_medio"] == pytest.approx(np.mean(a_mano), abs=1e-5)


def test_oro_real_senales_del_17_nov(oro):
    """El 2026-11-26 los Commercials del oro están en extremo largo en 6M, 1A y 2A."""
    df, _, tabla, casos = oro
    senales = senales_actuales(tabla, casos, date(2026, 11, 26), REGLAS)
    comm = {(s["ventana"], s["horizonte"]): s for s in senales if s["grupo"] == "commercials"}
    assert {v for v, _ in comm} == {"6M", "1A", "2A"}
    assert all(s["extremo"] == "largo" and s["direccion"] == "alcista" for s in comm.values())
    for s in comm.values():
        assert s["cuenta"] == (s["valida"] and not s["caducada"])
        assert s["valida"] == (s["casos"] >= 6 and s["acierto"] >= 0.6 and s["mov_medio"] > 0)


# ---------------------------------------------------------------- hallazgos de la revisión
def test_hueco_de_precios_al_final_del_horizonte_descarta_el_caso():
    """Si no hay cierres cerca del final del horizonte, un retorno de pocos días no cuenta
    como «caso a 8 semanas»."""
    tabla = _tabla(_serie_con_extremos([10], largo=3, total=60))
    px = _precios(date(2015, 1, 1), 400, pendiente=0.1)
    entrada = publicacion(tabla.fecha_informe[10])[0] + timedelta(days=3)
    con_hueco = px[(px.fecha <= entrada + timedelta(days=5)) | (px.fecha > entrada + timedelta(days=120))]
    c = construir_casos(tabla, con_hueco, REGLAS)
    assert c[c.ventana == "6M"].empty
    sin_hueco = construir_casos(tabla, px, REGLAS)
    assert set(sin_hueco[sin_hueco.ventana == "6M"].horizonte) == {"4s", "8s", "3m"}


def test_hueco_de_precios_en_la_entrada_descarta_el_caso():
    tabla = _tabla(_serie_con_extremos([10], largo=3, total=60))
    px = _precios(date(2015, 1, 1), 400, pendiente=0.1)
    pub = publicacion(tabla.fecha_informe[10])[0]
    tardio = px[(px.fecha < pub) | (px.fecha > pub + timedelta(days=15))]      # primer cierre 16 días después
    assert construir_casos(tabla, tardio, REGLAS).query("ventana == '6M'").empty


def test_tras_un_hueco_de_informes_no_nace_un_caso():
    """Extremo que ya dura semanas con un hueco de informes en medio: no es una entrada nueva."""
    tabla = _tabla(_serie_con_extremos([10], largo=20, total=60))
    con_hueco = tabla.drop(index=[15, 16, 17, 18]).reset_index(drop=True)      # 5 semanas sin informe
    c = construir_casos(con_hueco, _precios(date(2015, 1, 1), 500, pendiente=0.1), REGLAS)
    assert len(c[(c.ventana == "6M") & (c.horizonte == "4s")]) == 1            # solo la entrada original


def test_un_parpadeo_no_reinicia_la_caducidad():
    """Extremo de 10 semanas que sale una semana y vuelve a entrar 8 semanas después del inicio.
    Igual que en la muestra histórica (sin solapes), la reentrada solo es señal nueva para los
    horizontes que ya habían terminado; para los demás sigue contando la fecha de la primera."""
    total = 200
    serie = _serie_con_extremos([10, 30, 50, 70, 90, 110, 130], largo=2, total=total)
    for k in range(10):
        serie[total - 1 - k] = 90.0
    serie[total - 3] = 79.0                                   # parpadeo: una semana fuera del extremo
    tabla = _tabla(serie)
    casos = construir_casos(tabla, _precios(date(2015, 1, 1), 1100, pendiente=0.05), REGLAS)
    primera = tabla.fecha_publicacion.iloc[total - 10]        # inicio del extremo
    reentrada = tabla.fecha_publicacion.iloc[total - 2]       # 56 días después
    assert (reentrada - primera).days == 56
    corte = tabla.fecha_publicacion.iloc[-1] + timedelta(days=1)
    s = {x["horizonte"]: x for x in senales_actuales(tabla, casos, corte, REGLAS) if x["ventana"] == "6M"}
    # 4 semanas: el horizonte de la primera señal ya había terminado -> la reentrada es señal nueva
    assert s["4s"]["reentrada"] is False and s["4s"]["senal_desde"] == str(reentrada) and s["4s"]["cuenta"]
    # 8 semanas: la reentrada cae dentro del horizonte de la primera -> cuenta la primera, ya caducada
    assert s["8s"]["reentrada"] is True and s["8s"]["senal_desde"] == str(primera)
    assert s["8s"]["caducada"] and not s["8s"]["cuenta"]
    # 3 meses: también cuenta la primera, que sigue viva (vence a los 91 días de la primera)
    assert s["3m"]["reentrada"] is True and s["3m"]["senal_desde"] == str(primera)
    assert s["3m"]["vence"] == str(primera + timedelta(days=91)) and not s["3m"]["caducada"] and s["3m"]["cuenta"]
    assert all(x["semanas_en_extremo"] == 2 for x in s.values())


def test_inicio_incierto_no_cuenta():
    """Si no se sabe cuándo empezó el extremo (hueco de informes justo antes), la señal no cuenta."""
    total = 200
    serie = _serie_con_extremos([10, 30, 50, 70, 90, 110, 130], largo=2, total=total)
    for k in range(3):
        serie[total - 1 - k] = 90.0
    tabla = _tabla(serie).drop(index=[total - 7, total - 6, total - 5, total - 4]).reset_index(drop=True)
    casos = construir_casos(tabla, _precios(date(2015, 1, 1), 1100, pendiente=0.05), REGLAS)
    corte = tabla.fecha_publicacion.iloc[-1] + timedelta(days=1)
    senales = [x for x in senales_actuales(tabla, casos, corte, REGLAS) if x["ventana"] == "6M"]
    assert senales and all(x["inicio_incierto"] and x["valida"] and not x["cuenta"] for x in senales)
    assert all("inicio_incierto" in x["motivo"] for x in senales)


def test_grupo_sin_lectura_no_da_senales():
    import copy
    reglas = copy.deepcopy(REGLAS)
    reglas["cot"]["lectura"]["commercials"] = "ninguna"
    tabla, casos = _escenario_extremo_actual(1)
    corte = tabla.fecha_publicacion.iloc[-1] + timedelta(days=1)
    assert senales_actuales(tabla, casos, corte, reglas) == []


def test_casos_identicos_con_todo_el_historico_o_solo_con_lo_conocido(oro):
    """Causalidad de extremo a extremo de los casos: la estadística en una fecha de corte es la
    misma calculada con todo el histórico o solo con el COT y los precios de entonces
    (se prueban cortes pegados a festivos de mercado, donde el objetivo cae en día sin sesión)."""
    df, px, tabla, casos = oro
    for corte in (date(2016, 7, 5), date(2019, 5, 28), date(2015, 1, 20), date(2025, 10, 14), date(2021, 11, 26)):
        tabla_c = tabla_indices(df[df.fecha_publicacion < corte], REGLAS["cot"])
        casos_c = construir_casos(tabla_c, px[px.fecha < corte], REGLAS)
        for grupo in ("commercials", "minoristas"):
            for ventana in VENTANAS:
                for extremo in ("largo", "corto"):
                    for h in ("4s", "8s", "3m"):
                        a = estadistica(casos, grupo, ventana, extremo, h, corte, REGLAS)
                        b = estadistica(casos_c, grupo, ventana, extremo, h, corte, REGLAS)
                        assert a == b, (corte, grupo, ventana, extremo, h)


# ---------------------------------------------------------------- variantes de las reglas (interpretaciones 2 y 4)
def _reglas(**casos):
    import copy
    r = copy.deepcopy(REGLAS)
    r["casos"].update(casos)
    return r


def test_variante_cada_informe_la_senal_se_renueva_mientras_dura_el_extremo():
    """casos.nace = cada_informe: en un extremo de 20 semanas nace un caso cada vez que termina el
    horizonte del anterior, y la señal actual no caduca aunque el extremo empezara hace meses."""
    total = 200
    serie = [50.0] * total
    for k in range(20):
        serie[total - 1 - k] = 90.0
    for inicio in (10, 60, 110):                       # tres extremos largos anteriores, de 20 semanas
        for k in range(20):
            serie[inicio + k] = 90.0
    tabla = _tabla(serie)
    px = _precios(date(2015, 1, 1), 1100, pendiente=0.05)
    normal = construir_casos(tabla, px, REGLAS)
    renovable = construir_casos(tabla, px, _reglas(nace="cada_informe"))

    def validos(casos, h):
        c = casos[(casos.grupo == "commercials") & (casos.ventana == "6M") & (casos.horizonte == h) & ~casos.solapado]
        return len(c)
    assert validos(normal, "4s") == 4                  # una entrada por extremo (3 anteriores + el actual)
    assert validos(renovable, "4s") == 4 * 4           # en 20 semanas caben 4 casos de 4 semanas sin solaparse
    assert validos(renovable, "3m") == 4 * 2           # y 2 de 3 meses
    corte = tabla.fecha_publicacion.iloc[-1] + timedelta(days=1)
    s_normal = {x["horizonte"]: x for x in senales_actuales(tabla, normal, corte, REGLAS) if x["ventana"] == "6M"}
    s_renov = {x["horizonte"]: x for x in senales_actuales(tabla, renovable, corte, _reglas(nace="cada_informe"))
               if x["ventana"] == "6M"}
    assert all(x["caducada"] for x in s_normal.values())                 # 20 semanas después, todo caducado
    assert not s_renov["4s"]["caducada"] and not s_renov["8s"]["caducada"] and not s_renov["3m"]["caducada"]
    assert s_renov["4s"]["senal_desde"] > s_normal["4s"]["senal_desde"]
    assert not s_renov["4s"]["inicio_incierto"]


def test_variante_horizontes_en_sesiones():
    """casos.unidad_horizonte = sesiones: la salida es exactamente N sesiones después de la entrada."""
    reglas = _reglas(unidad_horizonte="sesiones", horizontes={"4s": 20, "8s": 40, "3m": 65})
    tabla = _tabla(_serie_con_extremos([10], largo=3, total=60))
    px = _precios(date(2015, 1, 1), 400, pendiente=0.1)
    c = construir_casos(tabla, px, reglas)
    c = c[c.ventana == "6M"].set_index("horizonte")
    fechas = list(px.fecha)
    for h, n in (("4s", 20), ("8s", 40), ("3m", 65)):
        e = fechas.index(c.loc[h, "fecha_entrada"])
        assert fechas.index(c.loc[h, "fecha_salida"]) == e + n
        assert c.loc[h, "fecha_objetivo"] == c.loc[h, "fecha_confirmacion"] == c.loc[h, "fecha_salida"]
        assert c.loc[h, "retorno"] == pytest.approx(px.cierre[e + n] / px.cierre[e] - 1)
    senales = senales_actuales(tabla.iloc[:11], c.reset_index(), tabla.fecha_publicacion[10] + timedelta(days=1), reglas)
    por_h = {x["horizonte"]: x for x in senales if x["ventana"] == "6M"}
    pub = tabla.fecha_publicacion[10]
    assert por_h["4s"]["vence"] == str(pub + timedelta(days=28))           # 20 sesiones = 28 días de calendario
    assert por_h["3m"]["vence"] == str(pub + timedelta(days=91))           # 65 sesiones = 91 días


def test_variante_sin_caducidad():
    tabla, casos = _escenario_extremo_actual(20)
    corte = tabla.fecha_publicacion.iloc[-1] + timedelta(days=1)
    senales = [x for x in senales_actuales(tabla, casos, corte, _reglas(caducidad=False)) if x["ventana"] == "6M"]
    assert senales and all(not x["caducada"] and x["cuenta"] for x in senales)
