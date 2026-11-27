"""Versión de las reglas: todas las salidas la llevan y no se pueden cambiar las reglas sin subirla."""
import shutil

import pytest
import yaml

from atlas import cli, config
from atlas.config import (RUTA_REGLAS, cargar_reglas, estado_version_reglas, historial_reglas, huella_reglas)

from .test_cli import _ejecutar, cache  # noqa: F401

REGLAS = cargar_reglas()


def test_las_reglas_actuales_son_la_ultima_version_registrada():
    """Si este test falla, has cambiado reglas_sesgo.yaml: sube `version` y ejecuta
    `atlas reglas --registrar "qué ha cambiado"`."""
    historial = historial_reglas()
    assert historial, "falta atlas/reglas_historial.yaml"
    assert estado_version_reglas(REGLAS["version"], REGLAS["_sha256"]) == "registrada"
    assert historial[-1] == {**historial[-1], "version": REGLAS["version"], "sha256": REGLAS["_sha256"]}
    versiones = [e["version"] for e in historial]
    assert len(versiones) == len(set(versiones)), "hay versiones repetidas en el historial"
    assert all(e.get("cambio") and e.get("fecha") for e in historial)


def test_cambiar_las_reglas_sin_subir_la_version_se_detecta():
    historial = historial_reglas()
    texto = RUTA_REGLAS.read_bytes()
    cambiado = texto.replace(b"min_casos: 6", b"min_casos: 5")
    assert cambiado != texto
    assert estado_version_reglas(REGLAS["version"], huella_reglas(cambiado), historial) == "cambiadas_sin_subir_version"
    assert estado_version_reglas("2099-01-01-v99", huella_reglas(cambiado), historial) == "version_sin_registrar"
    if len(historial) > 1:
        assert estado_version_reglas(historial[0]["version"], historial[0]["sha256"], historial) == "version_antigua"


def test_la_huella_no_depende_de_los_finales_de_linea():
    texto = RUTA_REGLAS.read_bytes().replace(b"\r\n", b"\n")
    assert huella_reglas(texto) == huella_reglas(texto.replace(b"\n", b"\r\n")) == REGLAS["_sha256"]


@pytest.fixture()
def reglas_de_prueba(tmp_path, monkeypatch):
    """Copia de las reglas y del historial para poder modificarlas sin tocar el paquete."""
    reglas = tmp_path / "reglas_sesgo.yaml"
    historial = tmp_path / "reglas_historial.yaml"
    shutil.copy(RUTA_REGLAS, reglas)
    shutil.copy(config.RUTA_HISTORIAL, historial)
    monkeypatch.setenv("ATLAS_REGLAS", str(reglas))
    monkeypatch.setattr(config, "RUTA_HISTORIAL", historial)
    config.cargar_reglas.cache_clear()
    yield reglas, historial
    config.cargar_reglas.cache_clear()


def test_comando_reglas_y_registro(reglas_de_prueba, capsys):
    reglas, historial = reglas_de_prueba
    codigo, r = _ejecutar(capsys, "reglas")
    assert codigo == 0 and r["estado"] == "registrada" and r["version"] == REGLAS["version"]
    assert r["historial"][-1]["version"] == REGLAS["version"]

    # 1) se cambia una regla SIN subir la versión: se detecta y no se puede registrar
    texto = reglas.read_text(encoding="utf-8").replace("min_casos: 6", "min_casos: 8")
    reglas.write_text(texto, encoding="utf-8", newline="\n")
    config.cargar_reglas.cache_clear()
    codigo, r = _ejecutar(capsys, "reglas")
    assert codigo == 1 and r["estado"] == "cambiadas_sin_subir_version"
    codigo, r = _ejecutar(capsys, "reglas", "--registrar", "prueba")
    assert codigo == 2 and "sube `version`" in r["error"]

    # 2) se sube la versión: queda sin registrar hasta que se registra
    reglas.write_text(texto.replace(f'version: "{REGLAS["version"]}"', 'version: "2099-01-01-v99"'),
                      encoding="utf-8", newline="\n")
    config.cargar_reglas.cache_clear()
    codigo, r = _ejecutar(capsys, "reglas")
    assert codigo == 1 and r["estado"] == "version_sin_registrar" and r["version"] == "2099-01-01-v99"
    codigo, r = _ejecutar(capsys, "reglas", "--registrar", "min_casos pasa de 6 a 8")
    assert codigo == 0 and r["registro"]["estado"] == "registrada"
    ultima = yaml.safe_load(historial.read_text(encoding="utf-8"))["versiones"][-1]
    assert ultima["version"] == "2099-01-01-v99" and ultima["cambio"] == "min_casos pasa de 6 a 8"
    codigo, r = _ejecutar(capsys, "reglas")
    assert codigo == 0 and r["estado"] == "registrada"


def test_todas_las_salidas_json_llevan_la_version_de_reglas(cache, capsys, monkeypatch):  # noqa: F811
    from atlas import sesgo
    sesgo._CACHE_REFERENCIAS.clear()
    esperado = {"version": REGLAS["version"], "sha256": REGLAS["_sha256"], "estado": "registrada",
                "catalogo_sha256": config.huella_reglas(config.RUTA_CATALOGO.read_bytes())}
    ordenes = [
        ["sesgo", "GC", "--fecha", "2026-11-26"],
        ["escanear", "--grupo", "bonos", "--fecha", "2026-11-26"],
        ["estacional", "ES", "--desde", "2026-11-26", "--hasta", "2026-12-23", "--fecha", "2026-11-26"],
        ["probar", "ZN", "--desde", "2026-01-01", "--hasta", "2026-03-01"],
        ["estado"], ["activos"], ["reglas"],
        ["sesgo", "NOEXISTE"],                     # también los errores
    ]
    for orden in ordenes:
        _, r = _ejecutar(capsys, *orden)
        assert r["reglas"] == esperado if orden[0] != "reglas" else r["version"] == esperado["version"], orden
    _, corto = _ejecutar(capsys, "sesgo", "GC", "--fecha", "2026-11-26", "--resumen")
    assert corto["reglas"] == esperado["version"]  # el resumen lleva solo la versión, para no pasar de 1 KB


def test_reglas_modificadas_sin_subir_la_version_se_ven_en_todas_las_salidas(cache, capsys, reglas_de_prueba):  # noqa: F811
    """Caso real de la revisión: min_casos 3 y min_acierto 0,50 con la MISMA versión. Antes el
    resumen era indistinguible del original; ahora lo delatan la huella, el estado y un aviso."""
    from atlas import sesgo
    reglas, _ = reglas_de_prueba
    sesgo._CACHE_REFERENCIAS.clear()
    _, original = _ejecutar(capsys, "sesgo", "GC", "--fecha", "2026-11-26", "--resumen")
    assert "reglas_estado" not in original
    texto = reglas.read_text(encoding="utf-8").replace("min_casos: 6", "min_casos: 3").replace("min_acierto: 0.60          #", "min_acierto: 0.50          #")
    reglas.write_text(texto, encoding="utf-8", newline="\n")
    config.cargar_reglas.cache_clear()
    _, corto = _ejecutar(capsys, "sesgo", "GC", "--fecha", "2026-11-26", "--resumen")
    assert corto["reglas"] == original["reglas"]                       # misma versión...
    assert corto["reglas_sha"] != original["reglas_sha"]               # ...pero otra huella
    assert corto["reglas_estado"] == "cambiadas_sin_subir_version"
    assert corto["avisos"][0].startswith("REGLAS MODIFICADAS")
    _, completo = _ejecutar(capsys, "sesgo", "GC", "--fecha", "2026-11-26")
    assert completo["reglas"]["estado"] == "cambiadas_sin_subir_version"
    assert completo["avisos"][0].startswith("REGLAS MODIFICADAS sin subir la versión")
    _, escaneo = _ejecutar(capsys, "escanear", "--grupo", "bonos", "--fecha", "2026-11-26")
    assert escaneo["aviso_reglas"].startswith("REGLAS MODIFICADAS")        # también fuera de `atlas sesgo`
    assert "aviso_reglas" not in completo                                   # ahí ya va en `avisos`
    assert escaneo["reglas"]["estado"] == "cambiadas_sin_subir_version"
