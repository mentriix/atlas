"""El README no puede quedarse atrás respecto a las reglas: los valores que cita la lista de
interpretaciones se comprueban contra reglas_sesgo.yaml."""
import re
from pathlib import Path

import pytest

from atlas import cli
from atlas.config import RUTA_REGLAS, cargar_reglas

README = (Path(__file__).parent.parent / "README.md").read_text(encoding="utf-8")
R = cargar_reglas()
INICIO = "## Interpretaciones pendientes de validar"
SECCION = README[README.index(INICIO):README.index("## Qué significa cada campo del JSON")]


def test_la_seccion_de_interpretaciones_existe_y_esta_numerada():
    filas = re.findall(r"^\| (\d+) \|", SECCION, flags=re.M)      # las filas «23b» no se cuentan
    assert [int(n) for n in filas] == list(range(1, len(filas) + 1)) and len(filas) >= 25
    for bloque in ("### COT", "### Divergencias de fondos", "### Estacionalidad", "### Valoración", "### Sesgo final"):
        assert bloque in SECCION


def test_cada_clave_citada_existe_en_las_reglas():
    """Toda clave entre comillas invertidas de la lista debe existir en reglas_sesgo.yaml."""
    texto_reglas = RUTA_REGLAS.read_text(encoding="utf-8")
    citadas = set(re.findall(r"`([a-z_]+(?:\.[a-zA-Z_]+)*)`", SECCION))
    citadas -= {"reglas_sesgo.yaml", "false"}
    assert len(citadas) >= 25
    for clave in citadas:
        hoja = clave.split(".")[-1]
        patron = r"(^|[\s{,])" + re.escape(hoja) + ":"
        assert re.search(patron, texto_reglas, flags=re.M), f"`{clave}` no está en reglas_sesgo.yaml"


def test_los_valores_citados_coinciden_con_las_reglas():
    assert list(R["casos"]["horizontes"].values()) == [28, 56, 91] and "28, 56 y 91 días" in SECCION
    assert R["divergencias"]["radio_sesiones"] == 10 and "10 sesiones anteriores ni posteriores" in SECCION
    assert (R["divergencias"]["separacion_min_dias"], R["divergencias"]["busqueda_dias"]) == (21, 270)
    assert "al menos 21 días, dentro de los últimos 270" in SECCION
    assert R["divergencias"]["alineacion_max_dias"] == 4 and R["divergencias"]["vigencia_dias"] == 56
    assert R["divergencias"]["peso"] == 0
    assert R["estacionalidad"]["subventana_dias"] == 14 and "**14 días**" in SECCION
    assert R["estacionalidad"]["ventana_dias"] == 28 and R["estacionalidad"]["principal"] == 15
    assert R["estacionalidad"]["min_acierto"] == 0.60 and "al menos el 60 % de los 15 años" in SECCION
    assert R["estacionalidad"]["desplazamientos"] == [-6, -3, 3, 6] and R["estacionalidad"]["min_acierto_robustez"] == 0.5
    assert R["estacionalidad"]["fallos_permitidos"] == 0 and "Con un solo fallo es frágil" in SECCION
    assert R["estacionalidad"]["min_anios"] == {5: 5, 10: 8, 15: 12} and "5 de 5, 8 de 10 y 12 de 15" in SECCION
    assert R["valoracion"]["barras_normalizacion"] == 250 and R["valoracion"]["min_referencias"] == 2
    assert R["valoracion"]["referencias"]["TIPOS"] == {"vota": True, "invertir": True}
    assert R["sesgo"]["pesos"] == {"cot": 2, "cot_refuerzo": 1, "valoracion": 1, "estacionalidad": 1}
    assert "COT 2, refuerzo +1, valoración 1, estacionalidad 1" in SECCION
    assert R["sesgo"]["anclas"] == ["cot"] and R["sesgo"]["estacionalidad_puede_restar"] is True
    assert R["sesgo"]["cot_contra_valoracion_neutral"] is True
    assert (R["sesgo"]["minimo_para_sesgo"], R["sesgo"]["fuerza"]) == (2, {"fuerte": 4, "moderado": 3, "debil": 2})
    assert R["casos"]["hueco_max_dias"] == 21 and "Más de 21 días sin informe" in SECCION
    assert (R["casos"]["max_espera_entrada_dias"], R["casos"]["tolerancia_salida_dias"]) == (10, 7)
    assert list(R["cot"]["ventanas"].values()) == [26, 52, 104, 156, None] and R["cot"]["fraccion_minima_muestra"] == 0.8
    assert R["frescura"]["max_dias_sin_precio"] == 10


def test_todo_lo_marcado_interpretacion_en_las_reglas_esta_en_el_readme():
    """Cada [INTERPRETACIÓN] del YAML tiene su clave en la lista del README."""
    lineas = RUTA_REGLAS.read_text(encoding="utf-8").splitlines()
    for i, linea in enumerate(lineas):
        if "[INTERPRETACIÓN]" not in linea:
            continue
        siguiente = next(x for x in lineas[i + 1:] if x.strip() and not x.strip().startswith("#"))
        clave = siguiente.strip().split(":")[0]
        if clave == "version":            # la cabecera del archivo solo explica qué significa la marca
            continue
        assert f"`{clave}" in SECCION or f".{clave}`" in SECCION, f"`{clave}` está marcado [INTERPRETACIÓN] en las reglas y falta en el README"


@pytest.mark.parametrize("orden", ["actualizar", "estado", "sesgo", "escanear", "estacional", "probar", "reglas", "activos", "clasificar", "serve"])
def test_todos_los_comandos_estan_documentados(orden):
    comandos = cli.construir_parser()._subparsers._group_actions[0].choices
    assert orden in comandos and f"`atlas {orden}" in README
    assert set(comandos) == {"actualizar", "estado", "sesgo", "escanear", "estacional", "probar", "reglas", "activos", "clasificar", "serve"}


def test_opciones_nuevas_documentadas():
    for texto in ("--resumen", "--solo-con-cot", "--minimo-fuerza", "ATLAS_PROVEEDORES", "registrar_proveedor",
                  "sin_evidencia_cot", "cot_estadisticas_validas", "futuro_retroajustado_por_el_proveedor"):
        assert texto in README, texto


# ---------------------------------------------------------------- rutina diaria (docs/RUTINA_DIARIA.md)
RAIZ = RUTA_REGLAS.parent.parent
RUTINA = (RAIZ / "docs" / "RUTINA_DIARIA.md").read_text(encoding="utf-8")


def test_los_guiones_de_la_rutina_diaria_ejecutan_los_tres_pasos_en_orden():
    for nombre in ("rutina_diaria.ps1", "rutina_diaria.sh"):
        guion = (RAIZ / "scripts" / nombre).read_text(encoding="utf-8")
        codigo = "\n".join(x for x in guion.splitlines() if not x.lstrip().startswith("#"))
        pasos = [codigo.index(p) for p in ("actualizar", "estado", "escanear")]
        assert pasos == sorted(pasos), nombre
        assert "--solo-con-cot" in codigo and "exit 1" in codigo and "ultimo" in codigo
        assert f"scripts/{nombre}" in RUTINA and f"scripts/{nombre}" in README
    assert "docs/RUTINA_DIARIA.md" in README


def test_los_informes_retrasados_de_la_rutina_diaria_salen_del_calendario_de_atlas():
    """La tabla de semanas con festivo del documento es la que da `publicaciones.publicacion`."""
    from datetime import date, timedelta

    from atlas.datos.publicaciones import publicacion
    retrasados, martes = {}, date(2026, 1, 6)
    while martes.year == 2026:
        dia = publicacion(martes)[0]
        if dia != martes + timedelta(days=3):
            retrasados[martes.isoformat()] = dia.isoformat()
        martes += timedelta(days=7)
    tabla = dict(re.findall(r"^\| (2026-\d\d-\d\d) \| lunes (\d{4}-\d\d-\d\d) \|", RUTINA, flags=re.M))
    assert tabla == retrasados and len(tabla) == 6
    assert "les pasa a seis informes" in RUTINA and "6 informes con el calendario de 2026" in README


def test_el_ejemplo_de_accion_de_gracias_de_la_rutina_diaria_es_lo_que_dice_atlas_estado():
    from datetime import datetime, timezone

    from atlas.estado import proximo_informe
    antes = proximo_informe(datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc))        # sábado
    assert (antes["informe"], antes["se_publica"]) == ("2026-11-24", "2026-11-30")
    assert "`cot.proximo_informe.se_publica` = 2026-11-30" in RUTINA
    despues = proximo_informe(datetime(2026, 11, 30, 21, 0, tzinfo=timezone.utc))      # lunes, ya publicado
    assert despues["informe"] == "2026-12-01"


def test_el_documento_de_futuros_retroajustados_dice_que_no_esta_conectado():
    """Punto 5 de la tercera ronda: sin acceso a Norgate ni a Databento no se pudo conectar ni
    repetir el backtest. La documentación no puede dar a entender otra cosa."""
    doc = (RAIZ / "docs" / "FUTUROS_RETROAJUSTADOS.md").read_text(encoding="utf-8")
    assert "## Estado: NO CONECTADO" in doc and "el backtest NO se ha repetido" in doc
    assert "Sin probar contra Norgate real" in doc
    assert "docs/FUTUROS_RETROAJUSTADOS.md" in README and "sin probar contra Norgate real" in README
    assert "SIN PROBAR CONTRA NORGATE REAL" in (RAIZ / "atlas" / "datos" / "norgate.py").read_text(encoding="utf-8")
    # el catálogo sigue usando Yahoo para energía y granos: nada apunta a un proveedor sin conectar
    from atlas.config import cargar_catalogo
    assert {s.proveedor for s in cargar_catalogo().series()} <= {"yahoo", "fred"}


def test_los_numeros_del_informe_de_la_tercera_ronda_salen_del_backtest_guardado():
    """Las cifras principales del informe y del aviso del README son las del JSON del backtest."""
    import json
    informe = (RAIZ / "docs" / "INFORME_CAMBIOS_v3.md").read_text(encoding="utf-8")
    bt = json.loads((RAIZ / "docs" / "resultados" / "backtest_v9_periodos.json").read_text(encoding="utf-8"))
    assert bt["reglas"]["version"] == "2026-11-27-v9" and bt["reglas"]["estado"] == "registrada"

    def puntos(x):
        v = round(100 * x, 1)
        return ("+" if v > 0 else "−" if v < 0 else "") + f"{abs(v):.1f}".replace(".", ",")
    for periodo in ("ajuste", "validacion"):
        resultado = bt["periodos"][periodo]["resultado"]
        assert set(resultado) == {"ALCISTA", "TODOS"}                 # el sesgo bajista está desactivado
        alcista = resultado["ALCISTA"]
        cifras = " / ".join(puntos(alcista[h]["exceso"]) for h in ("4s", "8s", "3m"))
        assert cifras in informe, (periodo, cifras)
        assert f"{alcista['4s']['senales']:,}".replace(",", ".") in informe
    assert "## 7. Punto 5: futuros retroajustados — NO HECHO" in informe
    assert "docs/INFORME_CAMBIOS_v3.md" in README


def test_la_tabla_de_variantes_del_informe_sale_del_json_y_las_reglas_de_cada_una_estan_guardadas():
    """Punto 3: cada fila de la tabla es la del JSON, cada pasada lleva la huella de sus reglas y
    el YAML de cada variante está en el repositorio (y difiere de las reglas v9 en lo que dice)."""
    import json

    from atlas.config import huella_reglas, validar_reglas
    import yaml
    informe = (RAIZ / "docs" / "INFORME_CAMBIOS_v3.md").read_text(encoding="utf-8")
    carpeta = RAIZ / "docs" / "resultados"
    datos = json.loads((carpeta / "ronda3_ajuste_2012_2019_variantes_cot.json").read_text(encoding="utf-8"))
    bt = json.loads((carpeta / "backtest_v9_periodos.json").read_text(encoding="utf-8"))

    def puntos(x):
        v = round(100 * x, 1)
        return ("+" if v > 0 else "−" if v < 0 else "") + f"{abs(v):.1f}".replace(".", ",")
    assert set(datos["variantes"]) == {"actual", "nace_cada_informe", "sin_caducidad", "sesiones_20_40_65", "dias_30_60_90"}
    for nombre, v in datos["variantes"].items():
        alcista = v["ALCISTA"]
        fila = (f"| {alcista['4s']['senales']:,} | ".replace(",", ".")
                + " | ".join(puntos(alcista[h]["exceso"]) for h in ("4s", "8s", "3m")) + " | ")
        assert fila in informe, (nombre, fila)
        assert puntos(alcista["media_exceso"]) in informe
        ruta = carpeta / "ronda3_variantes" / f"{nombre}.yaml"
        contenido = ruta.read_bytes()
        assert huella_reglas(contenido) == v["reglas_sha256"], nombre
        assert v["catalogo_sha256"] == bt["reglas"]["catalogo_sha256"]            # mismo catálogo que el backtest final
        reglas = yaml.safe_load(contenido)
        validar_reglas(reglas)
        distintas = {k for k in ("nace", "caducidad", "unidad_horizonte", "horizontes") if reglas["casos"][k] != R["casos"][k]}
        assert len(distintas) == (0 if nombre == "actual" else 2 if nombre == "sesiones_20_40_65" else 1), (nombre, distintas)
        assert reglas["backtest"] == R["backtest"] and reglas["sesgo"]["bajista"] == {"permitido": True, "minimo_para_sesgo": 2}
    # la variante «actual» da para el alcista lo mismo que el backtest final en el periodo de ajuste
    final = bt["periodos"]["ajuste"]["resultado"]["ALCISTA"]
    actual = datos["variantes"]["actual"]["ALCISTA"]
    assert all(actual[h]["senales"] == final[h]["senales"] and actual[h]["exceso"] == final[h]["exceso"] for h in ("4s", "8s", "3m"))
    mejor_alternativa = max(v["ALCISTA"]["media_exceso"] for k, v in datos["variantes"].items() if k != "actual")
    assert mejor_alternativa < actual["media_exceso"]                              # ninguna mejora a la actual


def test_los_numeros_del_informe_de_la_cuarta_ronda_salen_del_backtest_guardado():
    """Cifras del backtest v10 por periodo y dirección: las del JSON, en el informe; las de validación,
    también en el aviso del README."""
    import json
    informe = (RAIZ / "docs" / "INFORME_CAMBIOS_v4.md").read_text(encoding="utf-8")
    bt = json.loads((RAIZ / "docs" / "resultados" / "backtest_v10_periodos.json").read_text(encoding="utf-8"))
    assert bt["reglas"]["version"] == "2026-12-07-v10" and bt["reglas"]["estado"] == "registrada"

    def puntos(x):
        v = round(100 * x, 1)
        return ("+" if v > 0 else "−" if v < 0 else "") + f"{abs(v):.1f}".replace(".", ",")
    for periodo in ("ajuste", "validacion"):
        for direccion in ("ALCISTA", "BAJISTA"):
            fila = bt["periodos"][periodo]["resultado"][direccion]
            cifras = " / ".join(puntos(fila[h]["exceso"]) for h in ("4s", "8s", "3m"))
            assert cifras in informe, (periodo, direccion, cifras)
            assert f"| {fila['4s']['senales']:,} |".replace(",", ".") in informe
            if periodo == "validacion":
                assert cifras in README, (direccion, cifras)
    assert "docs/INFORME_CAMBIOS_v4.md" in README and "## 9. Lo que no he hecho o no he podido comprobar" in informe


def test_los_numeros_del_informe_v5_salen_de_los_backtests_guardados():
    """Variante «el retail solo no sostiene un sesgo»: cifras del backtest encendida (su JSON) y apagada
    (el de la v10, idéntico) en el informe v5; y la variante sigue apagada en las reglas vigentes."""
    import json
    informe = (RAIZ / "docs" / "INFORME_CAMBIOS_v5.md").read_text(encoding="utf-8")
    carpeta = RAIZ / "docs" / "resultados"
    encendida = json.loads((carpeta / "backtest_v11_variante_retail_periodos.json").read_text(encoding="utf-8"))
    apagada = json.loads((carpeta / "backtest_v11_periodos.json").read_text(encoding="utf-8"))
    v10 = json.loads((carpeta / "backtest_v10_periodos.json").read_text(encoding="utf-8"))
    assert all(apagada["periodos"][p]["resultado"] == v10["periodos"][p]["resultado"] for p in ("ajuste", "validacion"))
    assert apagada["reglas"]["version"] == "2026-12-08-v11" and apagada["reglas"]["estado"] == "registrada"
    assert R["sesgo"]["cot_exige_commercials"] is False
    assert R["sesgo_sin_cot"]["estacionalidad_con_menos_anios"]["activo"] is False

    def puntos(x):
        v = round(100 * x, 1)
        return ("+" if v > 0 else "−" if v < 0 else "") + f"{abs(v):.1f}".replace(".", ",")
    for bt in (encendida, apagada):
        for periodo in ("ajuste", "validacion"):
            for direccion in ("ALCISTA", "BAJISTA"):
                fila = bt["periodos"][periodo]["resultado"][direccion]
                cifras = f"{fila['4s']['senales']}: " + " / ".join(puntos(fila[h]["exceso"]) for h in ("4s", "8s", "3m"))
                assert cifras in informe, (periodo, direccion, cifras)
    assert "docs/INFORME_CAMBIOS_v5.md" in README
