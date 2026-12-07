"""Tests de la revisión independiente de la tercera ronda (commits 04430f5..3541de0).

Cada uno cierra un hueco confirmado por esa revisión: código nuevo que se podía romper sin que
fallara ningún test, o un defecto.
"""
import copy
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from atlas import config, sesgo
from atlas.calculo import valoracion
from atlas.calculo.cot_casos import construir_casos, senales_actuales
from atlas.config import ReglasNoValidas, cargar_reglas, validar_reglas
from atlas.datos.retroajuste import ratio_desde_diferencia
from atlas.sesgo import calcular

from .conftest import precios_fixture
from .test_cli import _ejecutar, cache  # noqa: F401  (fixture de caché temporal)
from .test_cot_casos import _precios, _reglas, _serie_con_extremos, _tabla
from .test_reglas_version import reglas_de_prueba  # noqa: F401
from .test_sesgo import _cot, _cot_real, _datos

REGLAS = cargar_reglas()


@pytest.fixture(scope="module")
def series():
    return {n: precios_fixture(n) for n in ("GC", "DXY", "ZB", "DGS10", "ES_FUT", "GSPC")}


@pytest.fixture(scope="module")
def oro(series):
    return _datos("GC", _cot_real("GC"), series["GC"], series["GC"], series)


# ================================================================ punto 1: lo que ve NEO
def test_la_salida_completa_dice_lo_que_habria_salido_sin_la_restriccion(oro, monkeypatch):
    """`sesgo_sin_restriccion` es el campo con el que NEO ve que el COT apuntaba a la baja. Solo se
    probaba dentro de `combinar`; se podía dejar de emitir en `calcular` sin que fallara nada."""
    reglas = copy.deepcopy(REGLAS)
    reglas["sesgo"]["bajista"] = {"permitido": False, "minimo_para_sesgo": 4}   # el interruptor de la v9
    normal = calcular(oro, "2026-11-26", reglas)
    assert normal["sesgo"] == "ALCISTA" and "sesgo_sin_restriccion" not in normal
    monkeypatch.setattr(sesgo, "_factor_cot", lambda *a, **k: _cot("bajista"))
    monkeypatch.setattr(sesgo, "_factor_valoracion",
                        lambda *a, **k: {"estado": "en_rango", "direccion": None, "vota": False, "componentes": {}})
    r = calcular(oro, "2026-11-26", reglas)
    assert (r["sesgo"], r["motivo_neutral"], r["sesgo_sin_restriccion"]) == ("NEUTRAL", "sesgo_bajista_desactivado", "BAJISTA")
    assert r["factores"]["cot"]["direccion"] == "bajista" and r["evidencias_a_favor"]
    par = calcular(oro, "2026-11-26", reglas, solicitado="USDXAU", invertido=True)
    assert (par["sesgo"], par["sesgo_del_futuro"], par["sesgo_sin_restriccion"]) == ("NEUTRAL", "NEUTRAL", "ALCISTA")


# ================================================================ punto 2: los dos lados del voto
def _valoracion_fabricada(monkeypatch, series, lecturas: dict):
    """`analizar` con el valor de cada referencia fijado a mano (lo que se prueba es el recuento)."""
    def fabricado(activo, referencia, reglas_val, invertir=False):
        return {"estado": "ok", "valor": fabricado.valores.pop(0), "fecha": "2026-11-25"}
    fabricado.valores = list(lecturas.values())
    monkeypatch.setattr(valoracion, "valor_relativo", fabricado)
    refs = {k: {"nombre": k, "datos": series["DXY"], "activo_propio": None} for k in lecturas}
    return valoracion.analizar("XX", series["GC"], refs, date(2026, 11, 26), REGLAS["valoracion"])


@pytest.mark.parametrize("lecturas,estado,votos", [
    ({"DXY": 10.0, "ORO": 0.0, "BONOS": 90.0, "TIPOS": 85.0}, "en_rango", 1),          # bono y tipo: un voto
    ({"DXY": 90.0, "ORO": 0.0, "BONOS": 90.0, "TIPOS": 85.0}, "sobrevalorado", 2),     # con el dólar, dos
    ({"DXY": 90.0, "ORO": 80.0, "BONOS": 0.0, "TIPOS": 0.0}, "sobrevalorado", 2),
])
def test_bonos_y_tipos_tambien_son_un_solo_voto_en_el_lado_sobrevalorado(monkeypatch, series, lecturas, estado, votos):
    """El lado sobrevalorado sigue actuando aunque el sesgo bajista esté desactivado: neutraliza un
    COT alcista (`cot_contra_valoracion_neutral`). Solo estaba probado el lado infravalorado."""
    v = _valoracion_fabricada(monkeypatch, series, lecturas)
    assert (v["estado"], v["votos"]["sobrevalorado"], v["votos"]["necesarios"]) == (estado, votos, 2)
    assert v["vota"] is (estado == "sobrevalorado")
    espejo = _valoracion_fabricada(monkeypatch, series, {k: -x for k, x in lecturas.items()})
    assert espejo["estado"] == {"sobrevalorado": "infravalorado"}.get(estado, estado)
    assert espejo["votos"]["infravalorado"] == votos


# ================================================================ punto 3: la vara de medir y las variantes
def test_el_backtest_mide_con_sus_propios_horizontes_no_con_los_de_los_casos(cache, capsys, reglas_de_prueba):  # noqa: F811
    """Las variantes del punto 3 se comparan a los mismos horizontes aunque cambien los de los casos.
    Si el backtest volviera a medir con `casos.horizontes`, la comparación dejaría de valer."""
    reglas, _ = reglas_de_prueba
    texto = reglas.read_text(encoding="utf-8")
    viejo = "  horizontes_evaluacion:\n    4s: 28\n    8s: 56\n    3m: 91\n"
    assert texto.count(viejo) == 1
    reglas.write_text(texto.replace(viejo, "  horizontes_evaluacion:\n    2s: 14\n    6s: 42\n"), encoding="utf-8", newline="\n")
    config.cargar_reglas.cache_clear()
    assert list(cargar_reglas()["casos"]["horizontes"]) == ["4s", "8s", "3m"]
    _, r = _ejecutar(capsys, "probar", "GC", "--desde", "2024-01-01", "--hasta", "2026-06-01", "--paso", "28")
    assert set(r["resultado"]["ALCISTA"]) == {"2s", "6s"} and set(r["tasa_base_por_activo"]["GC"]) == {"2s", "6s"}
    assert r["resultado"]["ALCISTA"]["2s"]["senales"] >= r["resultado"]["ALCISTA"]["6s"]["senales"] > 0


@pytest.mark.parametrize("clave,valor,texto", [
    ("nace", "siempre", "entrada o cada_informe"),
    ("nace", "cada informe", "entrada o cada_informe"),
    ("unidad_horizonte", "semanas", "dias o sesiones"),
    ("unidad_horizonte", "días", "dias o sesiones"),
])
def test_una_errata_en_una_variante_no_se_ejecuta_como_la_regla_por_defecto(clave, valor, texto):
    reglas = copy.deepcopy(REGLAS)
    reglas["casos"][clave] = valor
    with pytest.raises(ReglasNoValidas, match=texto):
        validar_reglas(reglas)
    for bueno in {"nace": ("entrada", "cada_informe"), "unidad_horizonte": ("dias", "sesiones")}[clave]:
        reglas["casos"][clave] = bueno
        validar_reglas(reglas)


def test_con_horizontes_en_sesiones_un_hueco_de_precios_descarta_el_caso():
    """20 sesiones que abarcan dos meses de calendario no miden «4 semanas»: el caso no cuenta."""
    reglas = _reglas(unidad_horizonte="sesiones", horizontes={"4s": 20, "8s": 40, "3m": 65})
    tabla = _tabla(_serie_con_extremos([10], largo=3, total=60))
    px = _precios(date(2015, 1, 1), 400, pendiente=0.1)

    def casos_de(precios):
        c = construir_casos(tabla, precios, reglas)
        return set(c[c.ventana == "6M"].horizonte)
    assert casos_de(px) == {"4s", "8s", "3m"}
    entrada = construir_casos(tabla, px, reglas).query("ventana == '6M'").fecha_entrada.iloc[0]
    e = list(px.fecha).index(entrada)
    con_hueco = px.drop(index=range(e + 5, e + 35)).reset_index(drop=True)      # faltan 30 sesiones (6 semanas)
    assert "4s" not in casos_de(con_hueco)


def test_con_cada_informe_no_hay_inicio_incierto():
    """Con `nace: cada_informe` no hace falta saber cuándo empezó el extremo: cualquier informe en
    extremo vale. La misma situación, con la regla por defecto, deja la señal sin contar."""
    total = 200
    serie = _serie_con_extremos([10, 30, 50, 70, 90, 110, 130], largo=2, total=total)
    for k in range(3):
        serie[total - 1 - k] = 90.0
    tabla = _tabla(serie).drop(index=[total - 7, total - 6, total - 5, total - 4]).reset_index(drop=True)
    px = _precios(date(2015, 1, 1), 1100, pendiente=0.05)
    corte = tabla.fecha_publicacion.iloc[-1] + timedelta(days=1)
    normal = [x for x in senales_actuales(tabla, construir_casos(tabla, px, REGLAS), corte, REGLAS) if x["ventana"] == "6M"]
    assert normal and all(x["inicio_incierto"] and not x["cuenta"] for x in normal)
    renovable = _reglas(nace="cada_informe")
    senales = [x for x in senales_actuales(tabla, construir_casos(tabla, px, renovable), corte, renovable)
               if x["ventana"] == "6M"]
    assert senales and not any(x["inicio_incierto"] for x in senales) and all(x["cuenta"] for x in senales)


# ================================================================ punto 5: retroajuste con precios menores que 1
def test_el_retroajuste_detecta_los_cambios_de_contrato_con_precios_menores_que_uno():
    """La tolerancia era absoluta por debajo de 1: en una serie como el yen (0,0065) un salto de
    roll de 1,3e-6 (un 0,02 % del precio) se ignoraba en silencio."""
    fechas = [d.date() for d in pd.bdate_range("2024-01-02", periods=60)]
    base = 0.0065 * np.cumprod(1 + np.random.default_rng(3).normal(0, 0.004, 60))
    salto = 1.3e-6
    sin_ajustar = pd.DataFrame({"fecha": fechas, "cierre": base + np.where(np.arange(60) >= 30, salto, 0.0)})
    por_diferencia = pd.DataFrame({"fecha": fechas, "cierre": base + salto})      # todo lo anterior al roll, desplazado
    ratio, cambios = ratio_desde_diferencia(sin_ajustar, por_diferencia)
    assert [c["fecha"] for c in cambios] == [fechas[30]] and cambios[0]["salto"] == pytest.approx(salto, rel=1e-6)
    # el % del día del roll es el del contrato nuevo, sin el salto
    assert ratio["cierre"].iloc[30] / ratio["cierre"].iloc[29] == pytest.approx((base[30] + salto) / (base[29] + salto))
    # y el ruido de float32 sigue sin contarse como cambio de contrato
    ruido = por_diferencia.assign(cierre=por_diferencia["cierre"].astype("float32").astype("float64"))
    _, cambios = ratio_desde_diferencia(sin_ajustar.assign(cierre=sin_ajustar["cierre"].astype("float32").astype("float64")), ruido)
    assert len(cambios) == 1


# ================================================================ punto 7: el detalle llega a la salida
def test_el_informe_corregido_por_la_cftc_se_explica_en_el_json(oro):
    """El `detalle` se calculaba pero no salía en el JSON, y el aviso mandaba ejecutar
    `atlas actualizar`, que no puede arreglarlo."""
    r = calcular(oro, "2012-12-02", REGLAS)
    assert (r["cot"]["motivo"], r["cot"]["detalle"]) == ("cot_atrasado", "informe_corregido_despues_por_la_cftc")
    aviso = next(a for a in r["avisos"] if a.startswith("Sin datos de COT"))
    assert "corrigió después la CFTC" in aviso and "atlas actualizar" not in aviso
    normal = calcular(oro, "2026-11-26", REGLAS)
    assert "detalle" not in normal["cot"]
