"""Fechas de publicación del COT: regla de festivos frente a fechas oficiales de la CFTC.

Fechas oficiales usadas como prueba (OFICIAL_REGLA): calendario de publicación de 2026 de la
CFTC (6 aplazamientos) y anuncios especiales de 2014, 2020, 2021 y 2025.
`test_festivos_historicos` NO es una fuente externa: fija el comportamiento de la regla en
festivos típicos (es una prueba de regresión).
"""
from datetime import date, datetime, timedelta, timezone

import pytest

from atlas.datos.publicaciones import OFICIAL_ESPECIAL, OFICIAL_REGLA, festivos_federales, publicacion


def test_martes_normal_se_publica_el_viernes_1530_ny():
    pub, instante, origen = publicacion(date(2026, 11, 17))
    assert pub == date(2026, 11, 20) and origen == "regla_viernes"
    assert instante == datetime(2026, 11, 20, 20, 30, tzinfo=timezone.utc)   # 15:30 EST
    _, verano, _ = publicacion(date(2026, 7, 14))
    assert verano == datetime(2026, 7, 17, 19, 30, tzinfo=timezone.utc)      # 15:30 EDT


@pytest.mark.parametrize("informe,oficial", sorted(OFICIAL_REGLA.items()))
def test_la_regla_reproduce_los_aplazamientos_oficiales(informe, oficial):
    pub, _, origen = publicacion(informe)
    assert pub == oficial
    assert origen == "regla_festivo"


def test_calendario_oficial_2026_completo():
    """En 2026 la CFTC anuncia exactamente 6 aplazamientos; la regla no debe añadir otros."""
    martes = date(2025, 12, 30)
    aplazados = {}
    while martes <= date(2026, 12, 22):   # el informe del 29-dic ya se publica en 2027
        pub, _, _ = publicacion(martes)
        if pub.weekday() != 4:
            aplazados[martes] = pub
        martes += timedelta(days=7)
    esperados = {k: v for k, v in OFICIAL_REGLA.items() if date(2025, 12, 30) <= k <= date(2026, 12, 29)}
    assert aplazados == esperados and len(aplazados) == 6


@pytest.mark.parametrize("informe,esperada", [
    (date(2024, 11, 26), date(2024, 12, 2)),   # Acción de Gracias
    (date(2024, 12, 24), date(2024, 12, 30)),  # Navidad en miércoles
    (date(2023, 7, 3), date(2023, 7, 10)),     # 4 de julio en martes: informe del lunes
    (date(2019, 11, 26), date(2019, 12, 2)),
    (date(2022, 11, 22), date(2022, 11, 28)),
    (date(2015, 12, 22), date(2015, 12, 28)),
])
def test_festivos_historicos(informe, esperada):
    assert publicacion(informe)[0] == esperada


def test_lunes_festivo_no_aplaza():
    # Martin Luther King (lunes 19-ene-2026): el informe del martes 20 sale el viernes 23
    assert publicacion(date(2026, 1, 20))[0] == date(2026, 1, 23)


def test_cierres_del_gobierno_usan_la_tabla_oficial():
    pub, instante, origen = publicacion(date(2025, 10, 7))
    assert pub == OFICIAL_ESPECIAL[date(2025, 10, 7)] == date(2025, 11, 21)
    assert origen == "oficial_especial"
    assert instante > datetime(2025, 11, 21, 20, 30, tzinfo=timezone.utc)   # cota conservadora: fin del día


def test_antes_de_2000_estimacion_conservadora():
    pub, _, origen = publicacion(date(1995, 3, 21))
    assert (pub - date(1995, 3, 21)).days == 14 and origen == "estimacion_conservadora"
    pub, _, origen = publicacion(date(1988, 6, 30))
    assert (pub - date(1988, 6, 30)).days == 21 and origen == "estimacion_conservadora"


def test_navidad_2025_usa_el_anuncio_especial_del_19_de_diciembre():
    # cierre de oficinas federales el 24 y el 26 de diciembre: publicado el miércoles 31
    assert publicacion(date(2025, 12, 23))[0] == date(2025, 12, 31)


def test_la_regla_nunca_publica_antes_del_tercer_dia_habil():
    from datetime import timedelta as td
    from atlas.datos.publicaciones import es_habil
    martes = date(2000, 1, 4)
    while martes < date(2027, 12, 31):
        pub = publicacion(martes)[0]
        habiles = sum(es_habil(martes + td(days=k)) for k in range(1, (pub - martes).days + 1))
        assert habiles >= 3 and es_habil(pub), martes
        martes += td(days=7)


def test_festivos_federales_2026():
    f = festivos_federales(2026)
    assert {date(2026, 1, 1), date(2026, 1, 19), date(2026, 6, 19), date(2026, 7, 3),
            date(2026, 11, 11), date(2026, 11, 26), date(2026, 12, 25)} <= f
    assert date(2020, 6, 19) not in festivos_federales(2020)   # Juneteenth es festivo desde 2021
