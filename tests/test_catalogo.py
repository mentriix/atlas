import pytest

from atlas.config import cargar_catalogo, cargar_reglas


def test_catalogo_completo_y_sin_duplicados():
    cat = cargar_catalogo()
    ids = [a.id for a in cat.activos]
    assert len(ids) == len(set(ids)) == 42
    grupos = {a.grupo for a in cat.activos}
    assert grupos == {"divisas", "metales", "energia", "indices", "bonos", "agricolas", "cripto"}
    assert all(a.cftc and a.precio.simbolo for a in cat.activos)
    codigos = [a.cftc for a in cat.activos]
    assert len(codigos) == len(set(codigos))


@pytest.mark.parametrize("pedido,esperado,invertido", [
    ("GC", "GC", False), ("XAUUSD", "GC", False), ("xauusd", "GC", False), ("XAGUSD", "SI", False),
    ("EURUSD", "EUR", False), ("EUR/USD", "EUR", False), ("US500", "ES", False), ("NAS100", "NQ", False),
    ("USOIL", "CL", False), ("USDJPY", "JPY", True), ("USDCAD", "CAD", True), ("USDCHF", "CHF", True),
    ("JPY", "JPY", False), ("BTCUSD", "BTC", False), ("US30", "YM", False), ("JP225", "NIY", False),
])
def test_alias(pedido, esperado, invertido):
    activo, inv = cargar_catalogo().resolver(pedido)
    assert (activo.id, inv) == (esperado, invertido)


def test_alias_desconocido():
    with pytest.raises(KeyError):
        cargar_catalogo().resolver("NOEXISTE")


def test_indices_usan_contado_como_referencia():
    cat = cargar_catalogo()
    assert cat.por_id("ES").serie_cierres.simbolo == "^GSPC"
    assert cat.por_id("GC").serie_cierres.simbolo == "GC=F"
    assert cat.por_id("JPY").referencia.invertir is True


def test_reglas_cargan():
    r = cargar_reglas()
    assert list(r["cot"]["ventanas"]) == ["6M", "1A", "2A", "3A", "MAX"]
    assert r["casos"]["min_casos"] == 6 and r["casos"]["min_acierto"] == 0.60
    assert "estacionalidad" not in r["sesgo"]["anclas"]
