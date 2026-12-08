"""Ronda 5: contraste de las citas del método, supuesto de xyz:XYZ100 y variantes apagadas."""
import re
from pathlib import Path

from atlas.config import cargar_catalogo, cargar_reglas
from atlas.universo import cargar_universo, clasificar

RAIZ = Path(__file__).resolve().parent.parent
TABLA = RAIZ / "docs" / "resultados" / "ronda5_contraste_referencias.md"
REGLAS = RAIZ / "atlas" / "reglas_sesgo.yaml"


def _refs_p(texto: str) -> set[str]:
    return set(re.findall(r"\bp(\d{1,2})\b", texto))


def test_cada_referencia_p_de_las_reglas_esta_en_la_tabla_de_contraste():
    tabla = TABLA.read_text(encoding="utf-8")
    citadas = _refs_p(REGLAS.read_text(encoding="utf-8"))
    assert {"13", "14", "15", "49", "59", "81", "4", "5", "6"} <= citadas
    en_tabla = _refs_p(tabla)
    assert citadas <= en_tabla, sorted(citadas - en_tabla, key=int)


def test_las_referencias_p_del_readme_estan_en_la_tabla():
    readme = (RAIZ / "README.md").read_text(encoding="utf-8")
    assert _refs_p(readme) <= _refs_p(TABLA.read_text(encoding="utf-8"))


def test_las_citas_corregidas_no_vuelven():
    reglas = REGLAS.read_text(encoding="utf-8")
    assert "p59 [B16]" not in reglas
    assert "«Frente a bonos primero, luego tipos»" not in reglas
    assert "p13, p14, p49 del encargo" not in (RAIZ / "README.md").read_text(encoding="utf-8")


def test_las_variantes_siguen_apagadas():
    r = cargar_reglas()
    assert r["sesgo"]["cot_exige_commercials"] is False
    assert r["sesgo_sin_cot"]["estacionalidad_con_menos_anios"]["activo"] is False
    assert r["sesgo"]["estacionalidad_puede_restar"] is True          # P1: propuesta, sin aplicar
    assert r["sesgo"]["pesos"]["valoracion"] == 1                      # P2: propuesta, sin aplicar
    assert r["sesgo"]["cot_contra_valoracion_neutral"] is True


def test_mini_ventana_de_venta_con_el_dato_de_p15():
    r = cargar_reglas()
    venta = [v for v in r["perfil_indices"]["ciclo_electoral"]["ventanas"] if v["direccion"] == "bajista"]
    assert [(v["desde"], v["hasta"], v["dato"]) for v in venta] == [("12-10", "12-17", "-1,4 %")]
    assert r["perfil_indices"]["ciclo_electoral"]["vota"] is False


def _puntos(x):
    v = round(100 * x, 1)
    return ("+" if v > 0 else "−" if v < 0 else "") + f"{abs(v):.1f}".replace(".", ",")


def _celdas(informe: str, prefijo: str) -> list[str]:
    filas = [l for l in informe.splitlines() if l.startswith(prefijo)]
    assert len(filas) == 1, (prefijo, filas)
    return [c.strip() for c in filas[0].strip().strip("|").split("|")]


def _cifras(bt: dict, periodo: str, direccion: str) -> str:
    fila = bt["periodos"][periodo]["resultado"][direccion]
    return f"{fila['4s']['senales']}: " + " / ".join(_puntos(fila[h]["exceso"]) for h in ("4s", "8s", "3m"))


def test_los_numeros_del_informe_v6_salen_de_los_backtests_guardados():
    """Antes/después de P1, P2 y P4: cada celda de las tablas del informe es la del JSON que le toca, en su
    columna; y la v12 da en el backtest exactamente lo mismo que la v11."""
    import json
    carpeta = RAIZ / "docs" / "resultados"
    informe = (RAIZ / "docs" / "INFORME_CAMBIOS_v6.md").read_text(encoding="utf-8")
    assert "PENDIENTE" not in informe
    cargar = lambda n: json.loads((carpeta / f"{n}.json").read_text(encoding="utf-8"))
    v11, v12 = cargar("backtest_v11_periodos"), cargar("backtest_v12_periodos")
    assert v12["reglas"]["version"] == "2026-12-08-v12" and v12["reglas"]["estado"] == "registrada"
    assert all(v12["periodos"][p]["resultado"] == v11["periodos"][p]["resultado"] for p in ("ajuste", "validacion"))
    columnas = [("ajuste", "ALCISTA"), ("ajuste", "BAJISTA"), ("validacion", "ALCISTA"), ("validacion", "BAJISTA")]
    for prefijo, nombre in (("| Ahora (v12", "backtest_v12_periodos"),
                            ("| P1 (", "backtest_v11_variante_estacionalidad_no_resta_periodos"),
                            ("| P2 (", "backtest_v11_variante_valoracion_solo_indices_periodos")):
        bt = cargar(nombre)
        assert _celdas(informe, prefijo)[2:6] == [_cifras(bt, p, d) for p, d in columnas], prefijo
    # P4 solo afecta a los índices (solo alcistas): su tabla compara ajuste y validación del ALCISTA.
    for prefijo, nombre in (("| Índices ahora (v12)", "backtest_v12_indices_periodos"),
                            ("| P4 (", "backtest_v12_variante_tipos_primero_indices_periodos")):
        bt = cargar(nombre)
        assert _celdas(informe, prefijo)[2:4] == [_cifras(bt, "ajuste", "ALCISTA"), _cifras(bt, "validacion", "ALCISTA")], prefijo
        assert bt["activos"] == 5 and set(bt["por_activo"]) <= {"ES", "NQ", "YM", "RTY", "NIY"}


def test_las_variantes_de_la_ronda_5_cambian_solo_lo_que_dicen():
    """Cada YAML de docs/resultados/ronda5_variantes es la v11 con solo el cambio de su propuesta."""
    import yaml
    carpeta = RAIZ / "docs" / "resultados" / "ronda5_variantes"
    base = cargar_reglas()
    p1 = yaml.safe_load((carpeta / "estacionalidad_no_resta.yaml").read_text(encoding="utf-8"))
    p2 = yaml.safe_load((carpeta / "valoracion_solo_indices.yaml").read_text(encoding="utf-8"))
    for v in (p1, p2):
        v["version"] = base["version"]
        v["perfil_indices"]["ciclo_electoral"] = base["perfil_indices"]["ciclo_electoral"]   # dato -1,4 % (v12)
        v.pop("_sha256", None)
    b = {k: v for k, v in base.items() if k != "_sha256"}
    assert p1["sesgo"].pop("estacionalidad_puede_restar") is False
    assert p2["sesgo"].pop("cot_contra_valoracion_neutral") is False and p2["sesgo"]["pesos"].pop("valoracion") == 0
    sin = {**b, "sesgo": {k: v for k, v in b["sesgo"].items() if k != "estacionalidad_puede_restar"}}
    assert p1 == sin
    sin2 = {**b, "sesgo": {**{k: v for k, v in b["sesgo"].items() if k != "cot_contra_valoracion_neutral"},
                           "pesos": {k: v for k, v in b["sesgo"]["pesos"].items() if k != "valoracion"}}}
    assert p2 == sin2
    # P4: la v12 vigente con solo el orden de referencias del perfil de índices cambiado
    p4 = yaml.safe_load((carpeta / "tipos_primero.yaml").read_text(encoding="utf-8"))
    assert p4["perfil_indices"]["valoracion"].pop("referencias") == ["TIPOS", "BONOS"]
    vig = {**b, "perfil_indices": {**b["perfil_indices"], "valoracion": {
        k: v for k, v in b["perfil_indices"]["valoracion"].items() if k != "referencias"}}}
    assert p4 == vig


def test_xyz100_documentado_como_supuesto():
    clas = clasificar("xyz:XYZ100", cargar_catalogo(), cargar_universo())
    assert (clas["modo"], clas["referencia"]) == ("futuros", "NQ")
    assert clas["nota"].startswith("SUPUESTO:") and "nivel de precio" in clas["nota"]
