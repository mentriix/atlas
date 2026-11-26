"""Línea de comandos de ATLAS. Toda la salida es JSON por la salida estándar.

    atlas actualizar [ACTIVO ...]
    atlas sesgo GC [--fecha 2024-03-01]
    atlas escanear [--fecha AAAA-MM-DD] [--grupo metales]
    atlas estacional ES --desde 2026-11-26 --hasta 2026-12-23
    atlas probar [ACTIVO ...] [--desde 2012-01-01] [--paso 28]
    atlas activos
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from .config import cargar_catalogo, cargar_reglas


def _imprimir(obj) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    json.dump(obj, sys.stdout, ensure_ascii=False, indent=2, default=str)
    sys.stdout.write("\n")


def cmd_actualizar(args) -> int:
    from .datos import cot, precios
    cat = cargar_catalogo()
    activos = [cat.resolver(n)[0] for n in args.activos] if args.activos else list(cat.activos)
    series = cat.series()
    if args.activos:
        claves = {f"{s.proveedor}:{s.simbolo}" for a in activos for s in (a.precio, a.referencia) if s}
        claves |= {f"{r['serie'].proveedor}:{r['serie'].simbolo}" for r in cat.referencias_valoracion.values()}
        series = [s for s in series if f"{s.proveedor}:{s.simbolo}" in claves]
    with ThreadPoolExecutor(max_workers=4) as ex:
        res_cot = dict(zip([a.id for a in activos], ex.map(cot.actualizar, activos)))
        res_px = dict(zip([s.clave for s in series], ex.map(precios.actualizar, series)))
    errores = [k for k, v in {**res_cot, **res_px}.items() if v.get("estado") != "ok"]
    _imprimir({"cot": res_cot, "precios": res_px, "errores": errores})
    return 1 if errores else 0


def cmd_activos(args) -> int:
    cat = cargar_catalogo()
    _imprimir([{"id": a.id, "nombre": a.nombre, "grupo": a.grupo, "mercado": a.mercado, "cftc": a.cftc,
                "precio": a.precio.clave, "referencia": a.referencia.clave if a.referencia else None,
                "alias": list(a.alias), "alias_invertidos": list(a.alias_invertidos)} for a in cat.activos])
    return 0


def cmd_sesgo(args) -> int:
    from .sesgo import sesgo_de
    _imprimir(sesgo_de(args.activo, args.fecha))
    return 0


def cmd_escanear(args) -> int:
    from .sesgo import calcular, cargar_datos, fila_resumen, instante_de_corte
    cat, reglas = cargar_catalogo(), cargar_reglas()
    filas, errores = [], {}
    for a in cat.activos:
        if args.grupo and a.grupo != args.grupo:
            continue
        try:
            filas.append(fila_resumen(calcular(cargar_datos(a, cat, reglas), args.fecha, reglas)))
        except Exception as exc:                      # un activo roto no tumba el escaneo
            errores[a.id] = f"{type(exc).__name__}: {exc}"[:200]
    orden_fuerza = {"fuerte": 0, "moderado": 1, "debil": 2, None: 3}
    filas.sort(key=lambda f: (f["sesgo"] == "NEUTRAL", orden_fuerza[f["fuerza"]], -abs(f["puntuacion"]), f["activo"]))
    _, corte = instante_de_corte(args.fecha)
    _imprimir({"fecha_corte": str(corte), "reglas": reglas.get("version"),
               "con_sesgo": sum(f["sesgo"] != "NEUTRAL" for f in filas), "total": len(filas),
               "activos": filas, "errores": errores})
    return 0


def cmd_estacional(args) -> int:
    import numpy as np

    from .calculo import estacional
    from .datos import precios
    from .sesgo import instante_de_corte
    cat, reglas = cargar_catalogo(), cargar_reglas()
    activo, _ = cat.resolver(args.activo)
    _, corte = instante_de_corte(args.fecha)
    desde = date.fromisoformat(args.desde) if args.desde else corte
    hasta = (date.fromisoformat(args.hasta) if args.hasta
             else desde + timedelta(days=int(reglas["estacionalidad"]["ventana_dias"])))
    cierres = precios.cargar(activo.serie_cierres, cat)
    if cierres is None:
        _imprimir({"activo": activo.id, "estado": "sin_datos", "motivo": "precios_no_descargados"})
        return 1
    r = estacional.analizar(cierres, desde, hasta, corte, reglas["estacionalidad"])
    visibles = cierres[cierres["fecha"] < corte]
    fechas = np.array(visibles["fecha"].tolist(), dtype="datetime64[D]")
    anios = [desde.year - k for k in range(1, int(reglas["estacionalidad"]["principal"]) + 1)]
    por_anio = estacional.retornos_ventana(fechas, visibles["cierre"].to_numpy(), desde, hasta, anios, corte,
                                           reglas["estacionalidad"]["tolerancia_dias"])
    _imprimir({"activo": activo.id, "nombre": activo.nombre, "serie": activo.serie_cierres.clave,
               "fecha_corte": str(corte), **r,
               "retorno_por_anio": {str(a): round(v, 5) for a, v in sorted(por_anio.items())}})
    return 0


def cmd_probar(args) -> int:
    from .backtest import probar
    _imprimir(probar(args.activos or None, desde=args.desde, hasta=args.hasta, paso_dias=args.paso))
    return 0


def construir_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="atlas", description="ATLAS: sesgo (Paso 1) con COT, estacionalidad y valoración.")
    sub = p.add_subparsers(dest="comando", required=True)

    a = sub.add_parser("actualizar", help="descarga/actualiza COT y precios (caché local en parquet)")
    a.add_argument("activos", nargs="*", help="ids o alias (por defecto, todo el catálogo)")
    a.set_defaults(func=cmd_actualizar)

    a = sub.add_parser("sesgo", help="sesgo de un activo (id o alias: GC, XAUUSD, US500...)")
    a.add_argument("activo")
    a.add_argument("--fecha", help="AAAA-MM-DD: el sesgo tal como se habría visto ese día")
    a.set_defaults(func=cmd_sesgo)

    a = sub.add_parser("escanear", help="todos los activos, ordenados por fuerza del sesgo")
    a.add_argument("--fecha", help="AAAA-MM-DD")
    a.add_argument("--grupo", help="divisas | metales | energia | indices | bonos | agricolas | cripto")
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

    a = sub.add_parser("activos", help="lista el catálogo con sus alias")
    a.set_defaults(func=cmd_activos)
    return p


def main(argv: list[str] | None = None) -> int:
    args = construir_parser().parse_args(argv)
    try:
        return args.func(args)
    except KeyError as exc:
        _imprimir({"error": str(exc).strip("'\"")})
        return 2
    except ValueError as exc:
        _imprimir({"error": str(exc)})
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
