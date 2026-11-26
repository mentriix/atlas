"""Línea de comandos de ATLAS. Toda la salida es JSON por la salida estándar."""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor

from .config import cargar_catalogo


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


def construir_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="atlas", description="ATLAS: sesgo (Paso 1) con COT, estacionalidad y valoración.")
    sub = p.add_subparsers(dest="comando", required=True)
    a = sub.add_parser("actualizar", help="descarga/actualiza COT y precios")
    a.add_argument("activos", nargs="*", help="ids o alias (por defecto, todo el catálogo)")
    a.set_defaults(func=cmd_actualizar)
    a = sub.add_parser("activos", help="lista el catálogo")
    a.set_defaults(func=cmd_activos)
    return p


def main(argv: list[str] | None = None) -> int:
    args = construir_parser().parse_args(argv)
    try:
        return args.func(args)
    except KeyError as exc:
        _imprimir({"error": str(exc).strip("'\"")})
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
