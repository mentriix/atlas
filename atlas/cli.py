"""Línea de comandos de ATLAS. Toda la salida es JSON por la salida estándar.

    atlas actualizar [ACTIVO ...]
    atlas sesgo GC [--fecha 2024-03-01] [--resumen]
    atlas escanear [--fecha AAAA-MM-DD] [--grupo metales] [--solo-con-cot] [--minimo-fuerza moderado]
    atlas estacional ES --desde 2026-11-26 --hasta 2026-12-23
    atlas probar [ACTIVO ...] [--desde 2012-01-01] [--paso 28]
    atlas estado
    atlas reglas [--registrar "qué ha cambiado"]
    atlas activos
    atlas serve [--host 127.0.0.1] [--puerto 8765]

Todas las salidas llevan `reglas` (versión y huella de reglas_sesgo.yaml).

Códigos de salida: 0 correcto; 1 hubo errores de datos; 2 petición no válida.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from .config import ActivoDesconocido, ReglasNoValidas, cargar_catalogo, cargar_reglas, referencia_reglas

GRUPOS = ("divisas", "metales", "energia", "indices", "bonos", "agricolas", "cripto", "acciones")
MODOS = ("futuros", "sin_cot", "cruce")
NIVELES_FUERZA = ("debil", "moderado", "fuerte")


class PeticionNoValida(ValueError):
    pass


def _imprimir(obj, ascii_: bool | None = None, compacto: bool = False) -> None:
    """JSON por la salida estándar.

    En una terminal se escribe en UTF-8 legible. Si la salida va a un archivo o a otra
    orden (tubería), los caracteres no ASCII se escapan (\\u00ed): así ningún intérprete de
    órdenes de Windows puede estropear los acentos y cualquier lector de JSON los recupera.
    """
    if ascii_ is None:
        ascii_ = not sys.stdout.isatty()
    if isinstance(obj, dict) and "reglas" not in obj:
        try:
            obj = {**obj, "reglas": referencia_reglas(cargar_reglas())}
        except Exception as exc:                # reglas ilegibles o no válidas: se dice, no se calla
            obj = {**obj, "reglas": {"estado": "no_validas", "error": str(exc)[:200]}}
    if (isinstance(obj, dict) and isinstance(obj.get("reglas"), dict) and "avisos" not in obj
            and obj["reglas"].get("estado") == "cambiadas_sin_subir_version"):
        # `atlas sesgo` ya lo dice en su lista de avisos; el resto de salidas, aquí
        obj = {**obj, "aviso_reglas": "REGLAS MODIFICADAS sin subir la versión: este resultado no corresponde "
                                      "a las reglas registradas (ver `atlas reglas`)"}
    formato = {"separators": (",", ":")} if compacto else {"indent": 2}
    texto = json.dumps(obj, ensure_ascii=ascii_, default=str, allow_nan=False, **formato)   # antes de escribir nada
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(texto + "\n")


def _fecha(texto: str | None, nombre: str) -> date | None:
    if texto is None:
        return None
    try:
        return date.fromisoformat(texto)
    except ValueError:
        raise PeticionNoValida(f"--{nombre} debe tener el formato AAAA-MM-DD (recibido: {texto!r})") from None


def _seguro(funcion):
    def envoltura(x):
        try:
            return funcion(x)
        except Exception as exc:                  # un fallo no tumba el resto de la actualización
            return {"estado": "error", "detalle": f"{type(exc).__name__}: {exc}"[:200]}
    return envoltura


def cmd_actualizar(args) -> int:
    from .datos import cot, precios
    from .datos import intradia as datos_intradia
    from .universo import cargar_universo, clasificar
    cat, uni = cargar_catalogo(), cargar_universo()
    series = cat.series() + [s for s in uni.series() if s.clave not in {x.clave for x in cat.series()}]
    if args.activos:
        clases = [clasificar(n, cat, uni) for n in args.activos]
        activos = [cat.por_id(c["referencia"]) for c in clases if c["modo"] == "futuros"]
        activos += [cat.por_id(p) for c in clases if c["modo"] == "cruce" for p in c["patas"].values()]
        claves = {f"{s.proveedor}:{s.simbolo}" for a in activos for s in (a.precio, a.referencia) if s}
        claves |= {c["serie"] for c in clases if c["modo"] == "sin_cot" and c["serie"]}
        claves |= {f"{r['serie'].proveedor}:{r['serie'].simbolo}" for r in cat.referencias_valoracion.values()}
        series = [s for s in series if f"{s.proveedor}:{s.simbolo}" in claves]
    else:
        activos = list(cat.activos)
    with ThreadPoolExecutor(max_workers=4) as ex:
        res_cot = dict(zip([a.id for a in activos], ex.map(_seguro(cot.actualizar), activos)))
        res_px = dict(zip([s.clave for s in series], ex.map(_seguro(precios.actualizar), series)))
    res_intra = {}
    if getattr(args, "intradia", False):
        yahoo = [s for s in series if s.proveedor == "yahoo"]
        trabajos = [(s, fuente) for s in yahoo for fuente in ("1H", "30m", "5m")]

        def _bajar(par):
            serie, fuente = par
            return datos_intradia.actualizar(serie, fuente)

        with ThreadPoolExecutor(max_workers=4) as ex:
            res_intra = {f"{s.clave}:{fuente}": r
                         for (s, fuente), r in zip(trabajos, ex.map(_seguro(_bajar), trabajos))}
    errores = [k for k, v in {**res_cot, **res_px, **res_intra}.items()
               if isinstance(v, dict) and v.get("estado") not in ("ok", "sin_datos")]
    salida = {"cot": res_cot, "precios": res_px, "errores": errores}
    if res_intra:
        salida["intradia"] = res_intra
    _imprimir(salida)
    return 1 if errores else 0


def cmd_activos(args) -> int:
    from .universo import cargar_universo
    cat, uni = cargar_catalogo(), cargar_universo()
    _imprimir({"total": len(cat.activos), "activos": [
        {"id": a.id, "nombre": a.nombre, "grupo": a.grupo, "mercado": a.mercado, "cftc": a.cftc,
         "precio": a.precio.clave, "referencia": a.referencia.clave if a.referencia else None,
         "alias": list(a.alias), "alias_invertidos": list(a.alias_invertidos)} for a in cat.activos],
        "universo": {"comprobado": uni.comprobado, "total": len(uni.entradas), "activos": [
            {"simbolo": e.simbolo, "nombre": e.nombre, "grupo": e.grupo, "modo": e.modo, "referencia": e.referencia,
             "serie": e.serie.clave if e.serie else None, "alias": list(e.alias), "ejecucion": list(e.ejecucion),
             "estado": e.estado, "nota": e.nota} for e in uni.entradas]}})
    return 0


def cmd_clasificar(args) -> int:
    from .universo import clasificar
    _imprimir(clasificar(args.activo))
    return 0


def cmd_reglas(args) -> int:
    from .config import (estado_version_reglas, historial_reglas, registrar_version_reglas, ruta_reglas)
    if args.registrar:
        r = registrar_version_reglas(args.registrar)
        _imprimir({"registro": r})
        return 0
    reglas = cargar_reglas()
    situacion = estado_version_reglas(reglas["version"], reglas["_sha256"])
    _imprimir({"version": reglas["version"], "sha256": reglas["_sha256"], "archivo": str(ruta_reglas()),
               "estado": situacion, "historial": historial_reglas()})
    return 0 if situacion in ("registrada", "version_antigua") else 1


def cmd_sesgo(args) -> int:
    from .sesgo import resumen, sesgo_de
    _fecha(args.fecha, "fecha")
    r = sesgo_de(args.activo, args.fecha)
    if args.resumen:
        _imprimir(resumen(r), compacto=True)      # una sola línea de menos de 1 KB
    else:
        _imprimir(r)
    return 0


def cmd_escanear(args) -> int:
    from .sesgo import calcular, calcular_cruce, cargar_datos, fila_cruce, fila_resumen, instante_de_corte
    _fecha(args.fecha, "fecha")
    if args.grupo and args.grupo not in GRUPOS:
        raise PeticionNoValida(f"--grupo debe ser uno de: {', '.join(GRUPOS)}")
    if args.modo and args.modo not in MODOS:
        raise PeticionNoValida(f"--modo debe ser uno de: {', '.join(MODOS)}")
    from .universo import cargar_universo
    cat, reglas, uni = cargar_catalogo(), cargar_reglas(), cargar_universo()
    filas, errores = [], {}
    ejecucion, ejecucion_inv = {}, {}                 # futuro -> símbolos de Hyperliquid/CFD que se analizan con él
    for e in uni.entradas:
        if e.modo == "futuros" and e.simbolo != e.referencia:
            # los que van al revés (xyz:JPY cotiza USDJPY) van aparte: su sesgo es el contrario
            (ejecucion_inv if e.invertido else ejecucion).setdefault(e.referencia, []).append(e.simbolo)
    for a in (cat.activos if args.modo in (None, "futuros") else ()):
        if args.grupo and a.grupo != args.grupo:
            continue
        try:
            fila = fila_resumen(calcular(cargar_datos(a, cat, reglas), args.fecha, reglas))
            if a.alias_invertidos:
                fila["pares_invertidos"] = list(a.alias_invertidos)
            if a.id in ejecucion:
                fila["tambien_como"] = ejecucion[a.id]
            if a.id in ejecucion_inv:
                fila["tambien_como_invertido"] = ejecucion_inv[a.id]
            filas.append(fila)
        except Exception as exc:                      # un activo roto no tumba el escaneo
            errores[a.id] = f"{type(exc).__name__}: {exc}"[:200]
    # unas reglas sin bloque `sesgo_sin_cot` (anteriores a la ronda 4) no saben analizar activos sin COT:
    # se dejan fuera y se dice, en vez de dar un error por cada uno
    con_sin_cot = "sesgo_sin_cot" in reglas
    for e in (uni.sin_cot(solo_confirmados=False) if args.modo in (None, "sin_cot") and con_sin_cot else ()):
        if args.grupo and e.grupo != args.grupo:
            continue
        if e.estado != "confirmado":
            filas.append({"activo": e.simbolo, "nombre": e.nombre, "grupo": e.grupo, "modo": "sin_cot",
                          "clasificacion": {"modo": "sin_cot", "referencia": None, "serie": None,
                                            "estado": "pendiente_de_confirmar"},
                          "cot_estadisticas_validas": 0, "cot": "no_aplica", "evidencias": [],
                          "estacionalidad": "-", "valoracion": "-", "sesgo": "NEUTRAL", "puntuacion": 0,
                          "fuerza": None, "motivo_neutral": "pendiente_de_confirmar", "avisos": 1,
                          "cot_informe": None, "precio_hasta": None})
            continue
        try:
            filas.append(fila_resumen(calcular(cargar_datos(e.activo(), cat, reglas), args.fecha, reglas)))
        except Exception as exc:
            errores[e.simbolo] = f"{type(exc).__name__}: {exc}"[:200]
    for e in (uni.cruces() if args.modo in (None, "cruce") and "sesgo_cruce" in reglas else ()):
        if args.grupo and e.grupo != args.grupo:
            continue
        try:
            filas.append(fila_cruce(calcular_cruce(e, args.fecha, reglas, cat)))
        except Exception as exc:
            errores[e.simbolo] = f"{type(exc).__name__}: {exc}"[:200]
    # Orden: con sesgo primero y, dentro, por número de estadísticas COT válidas. NO se ordena por
    # fuerza: el backtest no respalda que más fuerza acierte más (docs/INFORME_CAMBIOS_v2.md).
    filas.sort(key=lambda f: (f["sesgo"] == "NEUTRAL", -f["cot_estadisticas_validas"], f["activo"]))
    _, corte = instante_de_corte(args.fecha)
    analizados = len(filas)
    cache_vacia = bool(filas) and all(f["cot_informe"] is None and f["precio_hasta"] is None for f in filas)
    filtros = {"modo": args.modo} if args.modo else {}
    if args.solo_con_cot:
        filtros["solo_con_cot"] = True
        filas = [f for f in filas if f["cot_estadisticas_validas"] > 0]
    if args.minimo_fuerza:
        filtros["minimo_fuerza"] = args.minimo_fuerza
        minimo = NIVELES_FUERZA.index(args.minimo_fuerza)
        filas = [f for f in filas if f["fuerza"] in NIVELES_FUERZA and NIVELES_FUERZA.index(f["fuerza"]) >= minimo]
    salida = {"fecha_corte": str(corte),
              "reglas": referencia_reglas(reglas),
              "con_sesgo": sum(f["sesgo"] != "NEUTRAL" for f in filas), "total": len(filas),
              "analizados": analizados, "filtros": filtros,
              "orden": "con sesgo primero; dentro, por estadísticas COT válidas (no por fuerza). Es un orden "
                       "de lectura, no de fiabilidad: el backtest no respalda ninguna clasificación",
              "activos": filas, "errores": errores}
    if cache_vacia:
        salida["aviso"] = "La caché de datos está vacía: ejecuta `atlas actualizar`."
    if not con_sin_cot and args.modo in (None, "sin_cot"):
        salida["aviso_universo"] = ("Las reglas no tienen el bloque `sesgo_sin_cot`: los activos sin COT de "
                                    "universo.yaml no se han analizado")
    _imprimir(salida)
    return 1 if errores else 0


def cmd_estacional(args) -> int:
    import numpy as np

    from .calculo import estacional
    from .datos import precios
    from .sesgo import CONTRARIO, cargar_datos, factor_estacional, instante_de_corte
    from .universo import cargar_universo, clasificar
    cat, reglas, uni = cargar_catalogo(), cargar_reglas(), cargar_universo()
    clas = clasificar(args.activo, cat, uni)
    for nombre in ("fecha", "desde", "hasta"):
        _fecha(getattr(args, nombre), nombre)
    if clas["modo"] == "futuros":
        activo, invertido = cat.por_id(clas["referencia"]), clas["invertido"]
    elif clas["modo"] == "cruce":
        _imprimir({"activo": clas["simbolo"], "estado": "sin_datos", "motivo": "cruce_sin_serie_propia: pide la "
                   "estacionalidad de cada pata (" + ", ".join(clas["patas"].values()) + ")", "clasificacion": clas})
        return 1
    elif clas["estado"] != "confirmado":
        _imprimir({"activo": clas["simbolo"], "estado": "sin_datos", "motivo": "pendiente_de_confirmar",
                   "clasificacion": clas})
        return 1
    else:
        activo, invertido = uni.buscar(clas["simbolo"]).activo(), False
    _fecha(args.fecha, "fecha")
    _, corte = instante_de_corte(args.fecha)
    desde = _fecha(args.desde, "desde") or corte
    hasta = _fecha(args.hasta, "hasta") or desde + timedelta(days=int(reglas["estacionalidad"]["ventana_dias"]))
    if hasta <= desde:
        raise PeticionNoValida("--hasta debe ser posterior a --desde")
    cierres = precios.cargar(activo.serie_cierres, cat)
    if cierres is None:
        _imprimir({"activo": activo.id, "estado": "sin_datos",
                   "motivo": "precios_no_descargados: ejecuta `atlas actualizar`"})
        return 1
    # el mismo cálculo que usa `atlas sesgo` (con frescura de datos y control de roll; en sin_cot,
    # también la variante de menos años si está encendida)
    datos = cargar_datos(activo, cat, reglas)
    r = factor_estacional(datos, corte, reglas, desde, hasta)
    if activo.modo == "sin_cot" and r.get("estado") == "sin_datos" and not r.get("motivo"):
        from .sesgo import estacional_con_menos_anios
        r = estacional_con_menos_anios(datos, corte, reglas, desde, hasta) or r
    visibles = cierres[cierres["fecha"] < corte]
    fechas = np.array(visibles["fecha"].tolist(), dtype="datetime64[D]")
    anios = estacional.anios_terminados(desde, hasta, corte, int(reglas["estacionalidad"]["principal"]))
    por_anio = estacional.retornos_ventana(fechas, visibles["cierre"].to_numpy(), desde, hasta, anios, corte,
                                           reglas["estacionalidad"]["tolerancia_dias"])
    salida = {"activo": activo.id, "nombre": activo.nombre, "solicitado": args.activo.upper(),
              "serie": activo.serie_cierres.clave, "calidad_serie": precios.calidad(activo.serie_cierres)["calidad"],
              "fecha_corte": str(corte), **r,
              "retorno_por_anio": {str(a): round(v, 5) for a, v in sorted(por_anio.items())}}
    if invertido:
        salida["direccion_del_par"] = CONTRARIO.get(r.get("direccion"))
        salida["par_invertido"] = (f"{args.activo.upper()} va al revés que el futuro {activo.id}: todo lo anterior "
                                   f"(dirección, años, medias y retornos) describe el futuro {activo.id}; "
                                   f"`direccion_del_par` es la dirección para {args.activo.upper()}.")
    _imprimir(salida)
    return 0


def cmd_estado(args) -> int:
    from .estado import estado
    r = estado()
    _imprimir(r)
    return 0 if r["al_dia"] else 1


def cmd_serve(args) -> int:
    try:
        from .api import servir
    except ImportError as exc:
        _imprimir({"error": f"faltan FastAPI/uvicorn: pip install 'atlas-sesgo[api]'. {exc}"})
        return 2
    servir(host=args.host, puerto=args.puerto)
    return 0


def cmd_probar(args) -> int:
    from .backtest import probar
    if args.paso is not None and args.paso < 1:
        raise PeticionNoValida("--paso debe ser un número de días mayor que 0")
    desde, hasta = _fecha(args.desde, "desde"), _fecha(args.hasta, "hasta")
    if desde and hasta and hasta < desde:
        raise PeticionNoValida("--hasta debe ser posterior a --desde")
    _imprimir(probar(args.activos or None, desde=args.desde, hasta=args.hasta, paso_dias=args.paso))
    return 0


class _Parser(argparse.ArgumentParser):
    """Los errores de argumentos también salen como JSON (código 2), no como texto de uso."""

    def error(self, message):
        _imprimir({"error": message, "uso": self.format_usage().strip()})
        raise SystemExit(2)


def construir_parser() -> argparse.ArgumentParser:
    p = _Parser(prog="atlas", description="ATLAS: sesgo (Paso 1) con COT, estacionalidad y valoración.")
    sub = p.add_subparsers(dest="comando", required=True, parser_class=_Parser)

    a = sub.add_parser("actualizar", help="descarga/actualiza COT y precios (caché local en parquet)")
    a.add_argument("activos", nargs="*", help="ids o alias (por defecto, todo el catálogo)")
    a.add_argument("--intradia", action="store_true",
                   help="además descarga barras 1H, 30m y 5m de Yahoo (historia limitada; no inventa datos)")
    a.set_defaults(func=cmd_actualizar)

    a = sub.add_parser("sesgo", help="sesgo de un activo (id o alias: GC, XAUUSD, US500; o de universo.yaml: AAPL, SOL...)")
    a.add_argument("activo")
    a.add_argument("--fecha", help="AAAA-MM-DD: el sesgo tal como se habría visto ese día")
    a.add_argument("--resumen", action="store_true",
                   help="salida mínima en una línea (< 1 KB): sesgo, fuerza, factores, avisos y fechas de los datos")
    a.set_defaults(func=cmd_sesgo)

    a = sub.add_parser("escanear", help="todos los activos: primero los que tienen sesgo y, dentro, "
                                        "por estadísticas COT válidas")
    a.add_argument("--fecha", help="AAAA-MM-DD")
    a.add_argument("--grupo", help=" | ".join(GRUPOS))
    a.add_argument("--solo-con-cot", action="store_true", dest="solo_con_cot",
                   help="solo activos con alguna estadística COT válida y vigente")
    a.add_argument("--minimo-fuerza", choices=NIVELES_FUERZA, dest="minimo_fuerza",
                   help="solo activos con sesgo de esta fuerza o mayor (deja fuera los neutrales)")
    a.add_argument("--modo", help="futuros (los 42 del catálogo) | sin_cot (acciones, cripto... de universo.yaml) | cruce (AUDJPY...)")
    a.set_defaults(func=cmd_escanear)

    a = sub.add_parser("estacional", help="estacionalidad de una ventana concreta")
    a.add_argument("activo")
    a.add_argument("--desde", help="AAAA-MM-DD (por defecto, hoy)")
    a.add_argument("--hasta", help="AAAA-MM-DD (por defecto, desde + 4 semanas)")
    a.add_argument("--fecha", help="fecha de corte AAAA-MM-DD (por defecto, hoy)")
    a.set_defaults(func=cmd_estacional)

    a = sub.add_parser("probar", help="backtest del propio sesgo con cortes de fecha")
    a.add_argument("activos", nargs="*", help="ids o alias (por defecto, todo el catálogo)")
    a.add_argument("--desde", help="AAAA-MM-DD (por defecto, el de reglas_sesgo.yaml)")
    a.add_argument("--hasta", help="AAAA-MM-DD (por defecto, hoy)")
    a.add_argument("--paso", type=int, help="días entre cortes (por defecto, el de reglas_sesgo.yaml)")
    a.set_defaults(func=cmd_probar)

    a = sub.add_parser("estado", help="¿falta algún informe COT ya publicado o hay precios atrasados? "
                                      "(código 0 = al día, 1 = hay que actualizar)")
    a.set_defaults(func=cmd_estado)

    a = sub.add_parser("reglas", help="versión y huella de reglas_sesgo.yaml, y su historial")
    a.add_argument("--registrar", metavar="CAMBIO",
                   help="añade la versión actual al historial, con una frase que diga qué ha cambiado")
    a.set_defaults(func=cmd_reglas)

    a = sub.add_parser("clasificar", help="modo (futuros o sin_cot), referencia y serie con que se analiza un símbolo")
    a.add_argument("activo")
    a.set_defaults(func=cmd_clasificar)

    a = sub.add_parser("activos", help="lista el catálogo con sus alias y el universo ampliado (universo.yaml)")
    a.set_defaults(func=cmd_activos)

    a = sub.add_parser("serve", help="API local FastAPI (Paso 1 + zonas S&D) para la aplicación de escritorio")
    a.add_argument("--host", default="127.0.0.1")
    a.add_argument("--puerto", type=int, default=8765)
    a.set_defaults(func=cmd_serve)
    return p


def main(argv: list[str] | None = None) -> int:
    args = construir_parser().parse_args(argv)
    try:
        return args.func(args)
    except ActivoDesconocido as exc:
        _imprimir({"error": str(exc).strip("'\"")})
        return 2
    except (PeticionNoValida, ReglasNoValidas) as exc:
        _imprimir({"error": str(exc)})
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
