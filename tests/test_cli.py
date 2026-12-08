"""CLI de extremo a extremo sobre una caché temporal creada con datos reales congelados."""
import gzip
import json

import pandas as pd
import pytest

from atlas import cli
from atlas.datos import almacen
from atlas.datos.cot import CAMPOS_SOCRATA, normalizar

from .conftest import FIXTURES, precios_fixture


@pytest.fixture()
def cache(tmp_path, monkeypatch):
    """Caché con oro (COT + precio) y las referencias de valoración. El resto del catálogo, vacío."""
    monkeypatch.setenv("ATLAS_DATA_DIR", str(tmp_path))
    from atlas import sesgo
    sesgo._CACHE_REFERENCIAS.clear()
    crudo = json.load(gzip.open(FIXTURES / "cot-2026-11-17" / "GC.json.gz", "rt", encoding="utf8"))
    cot = normalizar(pd.DataFrame(crudo["raw"]).rename(columns=CAMPOS_SOCRATA))
    almacen.guardar("cot", "GC", cot.assign(fecha_informe=cot.fecha_informe.astype(str),
                                            fecha_publicacion=cot.fecha_publicacion.astype(str)))
    for fixture, nombre in (("GC", "yahoo_GC=F"), ("DXY", "yahoo_DX-Y.NYB"), ("ZB", "yahoo_ZB=F"),
                            ("DGS10", "fred_DGS10"), ("GSPC", "yahoo_^GSPC")):
        df = precios_fixture(fixture)
        almacen.guardar("precios", nombre, df.assign(fecha=df.fecha.astype(str)), calidad="prueba")
    yield tmp_path
    sesgo._CACHE_REFERENCIAS.clear()


def _ejecutar(capsys, *args):
    codigo = cli.main(list(args))
    return codigo, json.loads(capsys.readouterr().out)


def test_sesgo_por_id_y_por_alias(cache, capsys):
    codigo, por_id = _ejecutar(capsys, "sesgo", "GC", "--fecha", "2026-11-26")
    _, por_alias = _ejecutar(capsys, "sesgo", "xauusd", "--fecha", "2026-11-26")
    assert codigo == 0 and por_id["sesgo"] == "ALCISTA" and por_id["fuerza"] == "fuerte"
    assert por_alias["activo"] == "GC" and por_alias["solicitado"] == "XAUUSD"
    # XAUUSD es además el CFD de FundedNext (universo.yaml): la clasificación lo dice; el resto es idéntico
    assert por_alias["clasificacion"].pop("ejecucion") == ["cfd"] and "ejecucion" not in por_id["clasificacion"]
    assert {k: v for k, v in por_alias.items() if k != "solicitado"} == {k: v for k, v in por_id.items() if k != "solicitado"}
    for campo in ("fecha_corte", "sesgo", "fuerza", "puntuacion", "evidencias_a_favor", "evidencias_en_contra",
                  "avisos", "datos", "cot", "divergencia_fondos", "estacionalidad", "valoracion", "reglas"):
        assert campo in por_id
    assert por_id["datos"]["cot_informe"] == "2026-11-17" and por_id["datos"]["precio_hasta"] == "2026-11-25"


def test_sesgo_con_fecha_pasada(cache, capsys):
    _, r = _ejecutar(capsys, "sesgo", "GC", "--fecha", "2024-03-01")
    assert r["fecha_corte"] == "2024-03-01" and r["es_historico"] is True
    assert r["datos"]["cot_informe"] == "2024-02-20"          # el del 27-feb se publicó el viernes 1-mar por la tarde
    assert r["datos"]["precio_hasta"] == "2024-02-29"


def test_activo_desconocido_devuelve_error_json(cache, capsys):
    codigo, r = _ejecutar(capsys, "sesgo", "NOEXISTE")
    assert codigo == 2 and "error" in r


def test_activo_sin_datos_es_neutral_sin_inventar(cache, capsys):
    """La plata no está en la caché de prueba: todo 'sin_datos' y sesgo NEUTRAL."""
    _, r = _ejecutar(capsys, "sesgo", "XAGUSD", "--fecha", "2026-11-26")
    assert r["activo"] == "SI" and r["sesgo"] == "NEUTRAL" and r["puntuacion"] == 0
    assert r["cot"]["estado"] == "sin_datos" and r["estacionalidad"]["estado"] == "sin_datos"
    assert r["valoracion"]["estado"] == "sin_datos"


def test_escanear_pone_primero_los_activos_con_sesgo(cache, capsys):
    codigo, r = _ejecutar(capsys, "escanear", "--grupo", "metales", "--fecha", "2026-11-26")
    assert codigo == 0 and r["total"] == 5 and r["con_sesgo"] == 1 and not r["errores"]
    assert r["activos"][0]["activo"] == "GC" and r["activos"][0]["sesgo"] == "ALCISTA"
    assert all(f["sesgo"] == "NEUTRAL" for f in r["activos"][1:])
    assert len(json.dumps(r)) < 6000


def test_estacional_con_fechas(cache, capsys):
    codigo, r = _ejecutar(capsys, "estacional", "ES", "--desde", "2026-11-26", "--hasta", "2026-12-23",
                          "--fecha", "2026-11-26")
    assert codigo == 0 and r["serie"] == "yahoo:^GSPC"
    assert r["direccion"] == "alcista" and (r["anios_a_favor"], r["anios_total"]) == (11, 15)
    assert len(r["retorno_por_anio"]) == 15 and sum(v > 0 for v in r["retorno_por_anio"].values()) == 11


def test_activos_lista_el_catalogo(capsys):
    codigo, r = _ejecutar(capsys, "activos")
    assert codigo == 0 and r["total"] == len(r["activos"]) == 42
    assert {"id", "cftc", "alias", "alias_invertidos"} <= set(r["activos"][0])


# ---------------------------------------------------------------- atlas sesgo --resumen
def test_resumen_ocupa_menos_de_1_kb_y_lleva_lo_esencial(cache, capsys):
    cli.main(["sesgo", "XAUUSD", "--fecha", "2026-11-26", "--resumen"])
    texto = capsys.readouterr().out
    assert len(texto.encode("utf-8")) < 1000 and texto.count("\n") == 1          # una línea
    r = json.loads(texto)
    _, completo = _ejecutar(capsys, "sesgo", "XAUUSD", "--fecha", "2026-11-26")
    assert (r["activo"], r["solicitado"], r["fecha_corte"]) == ("GC", "XAUUSD", "2026-11-26")
    assert (r["sesgo"], r["fuerza"], r["puntuacion"]) == (completo["sesgo"], completo["fuerza"], completo["puntuacion"])
    assert r["factores"] == {n: f["direccion"] for n, f in completo["factores"].items()}
    assert r["cot_estadisticas_validas"] == sum(c["cuenta"] for c in completo["cot"]["casos"]) > 0
    assert r["datos"] == {"cot_informe": "2026-11-17", "cot_publicado": "2026-11-20",
                          "precio_hasta": "2026-11-25", "cierres_hasta": "2026-11-25"}
    assert r["reglas"] == completo["reglas"]["version"]
    assert r["avisos_total"] == len(completo["avisos"]) and len(r["avisos"]) <= r["avisos_total"]
    assert set(r) <= {"activo", "solicitado", "fecha_corte", "sesgo", "fuerza", "puntuacion", "motivo_neutral",
                      "sesgo_del_futuro", "factores", "cot_estadisticas_validas", "datos", "reglas",
                      "reglas_sha", "avisos_total", "avisos"}
    assert r["reglas_sha"] == completo["reglas"]["sha256"][:8] and "reglas_estado" not in r


def test_resumen_de_un_activo_sin_datos(cache, capsys):
    cli.main(["sesgo", "XAGUSD", "--fecha", "2026-11-26", "--resumen"])
    texto = capsys.readouterr().out
    r = json.loads(texto)
    assert len(texto.encode("utf-8")) < 1000
    assert r["sesgo"] == "NEUTRAL" and r["motivo_neutral"] == "sin_evidencia" and r["factores"] == {}
    assert r["datos"]["cot_informe"] is None and r["avisos_total"] == 3


def test_resumen_recorta_los_avisos_para_no_pasar_de_1_kb():
    from atlas.sesgo import RESUMEN_MAX_BYTES, _bytes_json, resumen
    completo = {"activo": "ZZ", "solicitado": "ZZUSD", "fecha_corte": "2026-11-26", "sesgo": "NEUTRAL", "fuerza": None,
                "puntuacion": 0, "motivo_neutral": "sin_evidencia_cot",
                "factores": {"valoracion": {"direccion": "alcista", "puntos": 1}},
                "cot": {"casos": []}, "reglas": {"version": "v"},
                "datos": {"cot_informe": "2026-11-17", "cot_publicado": "2026-11-20", "precio_hasta": "2026-11-25",
                          "cierres_hasta": "2026-11-25"},
                "avisos": [f"Aviso número {i} con muchísimo texto explicativo, acentos y eñes " * 4 for i in range(12)]}
    r = resumen(completo)
    assert _bytes_json(r) < RESUMEN_MAX_BYTES
    assert r["avisos_total"] == 12 and 0 < len(r["avisos"]) < 12            # se quedan los primeros, recortados
    assert all(a.endswith("…") for a in r["avisos"]) and r["avisos"][0].startswith("Aviso número 0")
    corto = resumen({**completo, "avisos": ["uno", "dos"]})
    assert corto["avisos"] == ["uno", "dos"]                                 # si cabe, no se toca


# ---------------------------------------------------------------- filtros de atlas escanear
@pytest.fixture()
def escaneo_fabricado(monkeypatch, cache):
    """Cinco metales con resultados fijos para probar filtros y orden sin depender de los datos."""
    from atlas import sesgo
    falsos = {"GC": ("ALCISTA", "debil", 2, 1), "SI": ("BAJISTA", "fuerte", -4, 6), "PL": ("NEUTRAL", None, 1, 0),
              "PA": ("ALCISTA", "moderado", 3, 2), "HG": ("NEUTRAL", None, 1, 3)}

    def fila(r):
        s, f, p, n = falsos[r["activo"]]
        return {"activo": r["activo"], "sesgo": s, "fuerza": f, "puntuacion": p, "cot_estadisticas_validas": n,
                "cot_informe": "2026-11-17", "precio_hasta": "2026-11-25"}
    monkeypatch.setattr(sesgo, "fila_resumen", fila)


def _ids(r):
    return [f["activo"] for f in r["activos"]]


def test_escanear_solo_con_cot(escaneo_fabricado, capsys):
    _, r = _ejecutar(capsys, "escanear", "--grupo", "metales", "--solo-con-cot")
    assert sorted(_ids(r)) == ["GC", "HG", "PA", "SI"]           # PL no tiene ninguna estadística COT válida
    assert r["filtros"] == {"solo_con_cot": True} and r["analizados"] == 5 and r["total"] == 4
    assert r["con_sesgo"] == 3


@pytest.mark.parametrize("nivel,esperados", [("debil", ["GC", "PA", "SI"]), ("moderado", ["PA", "SI"]), ("fuerte", ["SI"])])
def test_escanear_minimo_fuerza(escaneo_fabricado, capsys, nivel, esperados):
    _, r = _ejecutar(capsys, "escanear", "--grupo", "metales", "--minimo-fuerza", nivel)
    assert sorted(_ids(r)) == esperados and r["filtros"] == {"minimo_fuerza": nivel}
    assert all(f["sesgo"] != "NEUTRAL" for f in r["activos"])   # los neutrales quedan fuera


def test_escanear_filtros_combinados_y_sin_filtros(escaneo_fabricado, capsys):
    _, r = _ejecutar(capsys, "escanear", "--grupo", "metales", "--solo-con-cot", "--minimo-fuerza", "moderado")
    assert sorted(_ids(r)) == ["PA", "SI"] and r["filtros"] == {"solo_con_cot": True, "minimo_fuerza": "moderado"}
    _, todo = _ejecutar(capsys, "escanear", "--grupo", "metales")
    assert len(todo["activos"]) == todo["analizados"] == 5 and todo["filtros"] == {}


@pytest.mark.parametrize("argumentos,texto", [
    (["escanear", "--minimo-fuerza", "enorme"], "invalid choice"),
    (["sesgo"], "activo"),
    (["inventado"], "invalid choice"),
    (["probar", "--paso", "mucho"], "invalid int"),
])
def test_los_errores_de_argumentos_tambien_salen_en_json(cache, capsys, argumentos, texto):
    """Código 2 y un JSON con `error`, igual que el resto de peticiones no válidas."""
    with pytest.raises(SystemExit) as salida:
        cli.main(argumentos)
    assert salida.value.code == 2
    r = json.loads(capsys.readouterr().out)
    assert texto in r["error"] and r["uso"].startswith("usage: atlas")


def test_la_ayuda_no_dice_que_se_ordena_por_fuerza():
    ayuda = cli.construir_parser().format_help()
    assert "ordenados por fuerza" not in ayuda and "estadísticas COT" in ayuda
