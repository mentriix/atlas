"""Cuándo se PUBLICÓ cada informe COT (para no usar datos antes de tiempo).

El informe recoge posiciones del martes y la CFTC lo publica el viernes a las
15:30 (hora de Nueva York). Cuando hay un festivo federal entre el martes y el
viernes de esa semana, la publicación pasa al siguiente día hábil (lunes).

Fuentes de las fechas, por orden de prioridad:

1. TABLA OFICIAL: fechas publicadas por la CFTC que no siguen la regla
   (cierres del gobierno de 2013, 2018-19 y 2025, y los anuncios especiales).
   Origen: CFTC "Historical Special Announcements" y calendario de publicación
   de 2026, recogidos en la app auditada (terminal/data/publications.py).
2. REGLA DE FESTIVOS: la más tardía de estas dos fechas:
     a) viernes de la semana del informe; si hay festivo federal de martes a
        viernes, el siguiente día hábil;
     b) tercer día hábil federal posterior a la fecha del informe.
   Los «festivos» incluyen los cierres de oficinas federales por orden ejecutiva
   (Nochebuena, 26 de diciembre) y los días de luto nacional. La regla reproduce
   las 6 fechas aplazadas del calendario oficial de 2026 y los aplazamientos
   oficiales de 2014, 2020, 2021 y 2025 (ver tests/test_publicaciones.py).
3. ESTIMACIÓN CONSERVADORA para antes del año 2000, cuando la CFTC publicaba
   cada dos semanas o con menos frecuencia: +14 días (1990-1999) y +21 días
   (antes de 1990).

LIMITACIÓN DECLARADA: la CFTC no ofrece una lista descargable con la fecha real
de publicación de cada informe de 1992 a 2025. Lo que no está en la tabla
oficial se obtiene con la regla (2), no con una fecha observada.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo

NUEVA_YORK = ZoneInfo("America/New_York")
HORA_PUBLICACION = time(15, 30)
INICIO_REGLA_VIERNES = date(2000, 1, 1)
INICIO_QUINCENAL = date(1990, 1, 1)


def _tabla(texto: str) -> dict[date, date]:
    return {date.fromisoformat(a): date.fromisoformat(b)
            for a, b in (linea.split() for linea in texto.strip().splitlines())}


# Fechas oficiales que NO siguen la regla. informe -> publicación.
# Cierre del gobierno de 2025 (calendario revisado el 2025-12-09) y otros anuncios.
OFICIAL_ESPECIAL = _tabla("""
2025-09-30 2025-11-19
2025-10-07 2025-11-21
2025-10-14 2025-11-25
2025-10-21 2025-12-02
2025-10-28 2025-12-05
2025-11-04 2025-12-09
2025-11-10 2025-12-10
2025-11-18 2025-12-12
2025-11-25 2025-12-15
2025-12-02 2025-12-17
2025-12-09 2025-12-19
2025-12-16 2025-12-23
2025-12-23 2025-12-31
2023-01-31 2023-02-24
2023-02-07 2023-03-03
2023-02-14 2023-03-08
2023-02-21 2023-03-10
2023-02-28 2023-03-14
2023-03-07 2023-03-16
2023-03-14 2023-03-21
2013-10-01 2013-10-25
2013-10-08 2013-11-08
2013-10-15 2013-11-08
2013-10-22 2013-11-08
2013-10-29 2013-11-08
2018-12-24 2019-02-01
2018-12-31 2019-02-05
2019-01-08 2019-02-08
2019-01-15 2019-02-12
2019-01-22 2019-02-15
2019-01-29 2019-02-19
2019-02-05 2019-02-22
2019-02-12 2019-02-26
2019-02-19 2019-03-01
2019-02-26 2019-03-05
""")

# Fechas oficiales que la regla debe reproducir (se usan como prueba, no como dato).
OFICIAL_REGLA = _tabla("""
2025-12-30 2026-01-05
2026-06-16 2026-06-22
2026-06-30 2026-07-06
2026-11-10 2026-11-16
2026-11-24 2026-11-30
2026-12-22 2026-12-28
2025-01-07 2025-01-13
2021-06-15 2021-06-21
2020-12-21 2020-12-28
2014-12-23 2014-12-30
""")

# Informes corregidos por la CFTC: el dato actual no se conocía hasta la corrección.
# (informe, fecha de corrección, códigos afectados o None = todos)
REVISIONES_CONOCIDAS = [
    (date(2012, 11, 27), date(2012, 12, 5), None),
    (date(2019, 3, 26), date(2019, 4, 3), frozenset(
        "001602 001612 002602 005602 007601 026603 043602 1170E1 054642 095741 13874A "
        "209742 025608 06665G 075651 076651 084691 088691 033661 073732 080732 083731".split())),
    (date(2019, 10, 15), date(2019, 10, 24), frozenset("002602 005602 007601 026603 135731".split())),
    (date(2017, 3, 28), date(2017, 4, 4), frozenset(
        "001602 002602 005602 020601 043602 044601 080732 098662 13874A".split())),
]

# Cierres federales extraordinarios que no salen de ninguna fórmula: días de luto nacional
# y cierres de oficinas por orden ejecutiva alrededor de Navidad. Añadir un día aquí solo
# puede RETRASAR la disponibilidad de un informe (dirección conservadora).
CIERRES_EXTRAORDINARIOS = {
    date(1994, 4, 27),   # Nixon
    date(2004, 6, 11),   # Reagan
    date(2007, 1, 2),    # Ford
    date(2018, 12, 5),   # G. H. W. Bush
    date(2025, 1, 9),    # Carter
    date(2007, 12, 24), date(2008, 12, 26), date(2012, 12, 24), date(2014, 12, 26),
    date(2018, 12, 24), date(2019, 12, 24), date(2020, 12, 24), date(2024, 12, 24),
    date(2025, 12, 24), date(2025, 12, 26),
}


def _observado(d: date) -> date:
    """Festivo en sábado se observa el viernes; en domingo, el lunes."""
    if d.weekday() == 5:
        return d - timedelta(days=1)
    if d.weekday() == 6:
        return d + timedelta(days=1)
    return d


def _n_esimo(anio: int, mes: int, dia_semana: int, n: int) -> date:
    d = date(anio, mes, 1)
    d += timedelta(days=(dia_semana - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def _ultimo(anio: int, mes: int, dia_semana: int) -> date:
    d = date(anio + (mes == 12), mes % 12 + 1, 1) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - dia_semana) % 7)


@lru_cache(maxsize=None)
def festivos_federales(anio: int) -> frozenset[date]:
    """Festivos federales de EE. UU. observados en ese año natural."""
    fiestas = {
        _observado(date(anio, 1, 1)),             # Año Nuevo
        _n_esimo(anio, 2, 0, 3),                  # Washington
        _ultimo(anio, 5, 0),                      # Memorial Day
        _observado(date(anio, 7, 4)),             # Independencia
        _n_esimo(anio, 9, 0, 1),                  # Labor Day
        _n_esimo(anio, 10, 0, 2),                 # Columbus
        _observado(date(anio, 11, 11)),           # Veteranos
        _n_esimo(anio, 11, 3, 4),                 # Acción de Gracias
        _observado(date(anio, 12, 25)),           # Navidad
    }
    if anio >= 1986:
        fiestas.add(_n_esimo(anio, 1, 0, 3))      # Martin Luther King
    if anio >= 2021:
        fiestas.add(_observado(date(anio, 6, 19)))  # Juneteenth
    # Año Nuevo del año siguiente observado el 31 de diciembre (cuando cae en sábado)
    siguiente = _observado(date(anio + 1, 1, 1))
    if siguiente.year == anio:
        fiestas.add(siguiente)
    fiestas |= {d for d in CIERRES_EXTRAORDINARIOS if d.year == anio}
    return frozenset(d for d in fiestas if d.year == anio)


def es_festivo(d: date) -> bool:
    return d in festivos_federales(d.year)


def es_habil(d: date) -> bool:
    return d.weekday() < 5 and not es_festivo(d)


def _tercer_habil(informe: date) -> date:
    d, n = informe, 0
    while n < 3:
        d += timedelta(days=1)
        n += es_habil(d)
    return d


def _regla_festivos(informe: date) -> date:
    """La más tardía de: (a) viernes de la semana del informe o, con festivo de martes a
    viernes, el siguiente día hábil; (b) tercer día hábil posterior al informe."""
    lunes = informe - timedelta(days=informe.weekday())
    viernes = lunes + timedelta(days=4)
    d = viernes
    if any(es_festivo(lunes + timedelta(days=i)) for i in (1, 2, 3, 4)):
        d = viernes + timedelta(days=1)
        while not es_habil(d):
            d += timedelta(days=1)
    return max(d, _tercer_habil(informe))


# Informes que la CFTC fechó en lunes SIN que el martes fuera festivo y que por eso salieron un
# día antes de lo que da la regla para el martes (semanas de Navidad con la Nochebuena cerrada
# por orden ejecutiva). Son fechas reales de la serie de la CFTC, no una regla: en 2014, con el
# mismo tipo de semana, el informe llevó fecha de martes. Solo sirven para saber qué informe
# hay que esperar; la fecha de publicación de cada informe sale de `publicacion`.
INFORMES_FECHADOS_EN_LUNES = frozenset({date(2008, 12, 22), date(2020, 12, 21)})


def informe_de_la_semana(martes: date) -> date:
    """Fecha del informe de la semana de ese martes: el lunes si el martes es festivo federal
    (o si la CFTC lo fechó en lunes, ver INFORMES_FECHADOS_EN_LUNES); si no, el propio martes.

    Es una aproximación: con el martes festivo la CFTC ha fechado a veces el informe en el propio
    martes (11-nov de 1997, 2003, 2008 y 2014; 24-dic de 2019 y 2024). La diferencia es de un día
    en la etiqueta del informe esperado, dentro del margen `frescura.tolerancia_informe_dias`; la
    fecha de publicación es la misma.
    """
    lunes = martes - timedelta(days=1)
    return lunes if es_festivo(martes) or lunes in INFORMES_FECHADOS_EN_LUNES else martes


def corte_con_retraso(corte: date, dias: int = 0, habiles: int = 0) -> date:
    """Primera fecha cuyas barras NO se dan por conocidas en `corte` para una serie que su
    proveedor publica tarde: se conocen las barras con fecha < resultado.

    `dias` son días naturales. `habiles` son días hábiles (sin fines de semana ni festivos
    federales): con 1, el dato de un viernes no se da por conocido hasta el martes, porque
    quien publica al día hábil siguiente lo saca el lunes por la tarde.
    """
    d = corte - timedelta(days=int(dias))
    for _ in range(int(habiles)):
        d -= timedelta(days=1)
        while not es_habil(d):
            d -= timedelta(days=1)
    return d


def publicacion(informe: date) -> tuple[date, datetime, str]:
    """(fecha de publicación, instante UTC desde el que se puede usar, origen de la fecha)."""
    if informe in OFICIAL_ESPECIAL:
        pub = OFICIAL_ESPECIAL[informe]
        # sin hora oficial conocida: se usa el final del día de publicación (cota superior)
        instante = datetime.combine(pub + timedelta(days=1), time(0, 0), NUEVA_YORK)
        return pub, instante.astimezone(timezone.utc), "oficial_especial"
    if informe >= INICIO_REGLA_VIERNES and informe.weekday() in (0, 1):
        pub = _regla_festivos(informe)
        origen = "regla_viernes" if pub.weekday() == 4 and (pub - informe).days <= 4 else "regla_festivo"
    elif informe >= INICIO_REGLA_VIERNES:
        pub, origen = informe + timedelta(days=7), "estimacion_conservadora"
    elif informe >= INICIO_QUINCENAL:
        pub, origen = informe + timedelta(days=14), "estimacion_conservadora"
    else:
        pub, origen = informe + timedelta(days=21), "estimacion_conservadora"
    instante = datetime.combine(pub, HORA_PUBLICACION, NUEVA_YORK)
    return pub, instante.astimezone(timezone.utc), origen


def cota_revision(informe: date, codigo: str) -> datetime | None:
    """Si el informe fue corregido por la CFTC, instante desde el que vale el dato corregido."""
    for fecha, corregido, codigos in REVISIONES_CONOCIDAS:
        if informe == fecha and (codigos is None or codigo in codigos):
            return datetime.combine(corregido + timedelta(days=1), time(0, 0), NUEVA_YORK).astimezone(timezone.utc)
    return None
