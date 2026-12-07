"""Estado de los datos (`atlas estado`): ¿falta algún informe COT ya publicado? ¿hay precios atrasados?

Pensado para una actualización automática (por ejemplo, cada sábado):

    atlas estado   ->  código 0: todo al día, no hay nada que hacer
                       código 1: falta algo; ejecutar `atlas actualizar`

No descarga nada: compara lo que hay en la caché local con el calendario de publicación de
la CFTC (atlas/datos/publicaciones.py) y con la fecha de hoy.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .config import cargar_catalogo, cargar_reglas, referencia_reglas
from .datos import almacen
from .datos.publicaciones import informe_de_la_semana, publicacion
from .sesgo import informe_esperado

NUEVA_YORK = ZoneInfo("America/New_York")


def proximo_informe(ahora: datetime) -> dict | None:
    """El siguiente informe que publicará la CFTC después de `ahora` y cuándo."""
    ultimo = informe_esperado(ahora)                 # el último ya publicado; el siguiente va detrás
    d = (ultimo if ultimo else ahora.date() - timedelta(days=120)) + timedelta(days=1)
    for _ in range(200):
        if d.weekday() == 1:
            informe = informe_de_la_semana(d)
            pub, instante, origen = publicacion(informe)
            if instante > ahora:
                return {"informe": str(informe), "se_publica": str(pub),
                        "se_publica_utc": instante.isoformat(timespec="minutes"), "origen": origen}
        d += timedelta(days=1)
    return None


def estado(ahora: datetime | None = None) -> dict:
    """Situación de la caché frente a lo que ya debería estar disponible."""
    ahora = ahora or datetime.now(timezone.utc)
    if ahora.tzinfo is None:
        ahora = ahora.replace(tzinfo=timezone.utc)
    cat, reglas = cargar_catalogo(), cargar_reglas()
    fr = reglas["frescura"]
    hoy = ahora.astimezone(NUEVA_YORK).date()

    # --- COT
    esperado = informe_esperado(ahora)
    margen = timedelta(days=int(fr["tolerancia_informe_dias"]))
    ultimos, faltan, sin_descargar = {}, [], []
    for a in cat.activos:
        meta = almacen.metadatos("cot", a.id)
        ultimo = meta.get("ultimo_informe")
        if not ultimo or meta.get("codigo") not in (None, a.cftc) or not almacen.ruta("cot", a.id).exists():
            sin_descargar.append(a.id)
            continue
        ultimos[a.id] = str(ultimo)[:10]
        if esperado is not None and date.fromisoformat(ultimos[a.id]) < esperado - margen:
            faltan.append(a.id)
    cot_al_dia = not faltan and not sin_descargar
    cot = {
        "al_dia": cot_al_dia,
        "informe_esperado": str(esperado) if esperado else None,
        "informe_esperado_publicado": str(publicacion(esperado)[0]) if esperado else None,
        "ultimo_disponible": max(ultimos.values()) if ultimos else None,
        "mas_atrasado": min(ultimos.values()) if ultimos else None,
        "activos_al_dia": len(ultimos) - len(faltan), "activos": len(cat.activos),
        "faltan": faltan, "sin_descargar": sin_descargar,
        "proximo_informe": proximo_informe(ahora),
    }

    # --- precios: las series de `precio` y de valoración deben ser recientes; las de referencia
    #     (contado, FRED) admiten más retraso porque solo alimentan estadísticas históricas
    recientes = {f"{a.precio.proveedor}_{a.precio.simbolo}" for a in cat.activos}
    recientes |= {f"{r['serie'].proveedor}_{r['serie'].simbolo}" for r in cat.referencias_valoracion.values()}
    atrasadas, sin_precio, hasta = [], [], {}
    for s in cat.series():
        nombre = f"{s.proveedor}_{s.simbolo}"
        ultima = str(almacen.metadatos("precios", nombre).get("hasta") or "")[:10]
        if not ultima or not almacen.ruta("precios", nombre).exists():
            sin_precio.append(s.clave)
            continue
        hasta[s.clave] = ultima
        limite = int(fr["max_dias_sin_precio"] if nombre in recientes else fr["max_dias_sin_cierres"])
        if (hoy - date.fromisoformat(ultima)).days > limite:
            atrasadas.append({"serie": s.clave, "hasta": ultima, "dias": (hoy - date.fromisoformat(ultima)).days})
    precios = {
        "al_dia": not atrasadas and not sin_precio,
        "ultima_barra": max(hasta.values()) if hasta else None,
        "mas_atrasada": min(hasta.values()) if hasta else None,
        "series": len(cat.series()), "atrasadas": atrasadas, "sin_descargar": sin_precio,
    }

    # universo.yaml (acciones, cripto sin COT): informativo, no cambia `al_dia` ni el código de salida;
    # `atlas actualizar` las descarga siempre y `atlas sesgo` dice `precios_atrasados` si lo están
    from .universo import cargar_universo
    uni_atrasadas, uni_sin, uni_hasta = [], [], {}
    for s in cargar_universo().series():
        nombre = f"{s.proveedor}_{s.simbolo}"
        ultima = str(almacen.metadatos("precios", nombre).get("hasta") or "")[:10]
        if not ultima or not almacen.ruta("precios", nombre).exists():
            uni_sin.append(s.clave)
            continue
        uni_hasta[s.clave] = ultima
        if (hoy - date.fromisoformat(ultima)).days > int(fr["max_dias_sin_precio"]):
            uni_atrasadas.append({"serie": s.clave, "hasta": ultima, "dias": (hoy - date.fromisoformat(ultima)).days})
    universo = {"al_dia": not uni_atrasadas and not uni_sin, "series": len(uni_hasta) + len(uni_sin),
                "atrasadas": uni_atrasadas, "sin_descargar": uni_sin,
                "nota": "informativo: no cambia `al_dia` ni el código de salida"}

    al_dia = cot_al_dia and precios["al_dia"]
    if al_dia:
        accion = "ninguna"
    elif sin_descargar or sin_precio:
        accion = "ejecuta `atlas actualizar` (hay datos sin descargar)"
    elif faltan:
        accion = f"ejecuta `atlas actualizar` (falta el informe COT del {esperado})"
    else:
        accion = "ejecuta `atlas actualizar` (hay precios atrasados)"
    return {"ahora_utc": ahora.isoformat(timespec="seconds"), "fecha_nueva_york": str(hoy),
            "al_dia": al_dia, "accion": accion, "cot": cot, "precios": precios, "universo": universo,
            "reglas": referencia_reglas(reglas)}
