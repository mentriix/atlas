"""Universo ampliado (universo.yaml) y clasificación de un símbolo en modo `futuros` o `sin_cot`.

Regla (decisión de Dan; Bernd analiza en el futuro y ejecuta en el CFD):
  1. Si el nombre está en el catálogo de futuros (id, alias o par invertido): modo `futuros`.
  2. Si está en universo.yaml:
       modo futuros -> se analiza con su futuro de referencia (Hyperliquid solo es ejecución)
       modo sin_cot -> estacionalidad + valoración sobre su serie de precios
       modo cruce   -> cruce de divisas sin futuro (AUDJPY): sesgo a partir de los futuros de sus
                       dos patas (reglas `sesgo_cruce`)
  3. Si no está en ninguno: error claro (`ActivoDesconocido`), nunca un sesgo inventado.

Al cargar universo.yaml se comprueba que ningún símbolo con futuro COT esté en modo sin_cot.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from .config import (Activo, ActivoDesconocido, Catalogo, Serie, _normalizar_nombre, cargar_catalogo)

RUTA_UNIVERSO = Path(__file__).with_name("universo.yaml")
MODOS = ("futuros", "sin_cot", "cruce")
ESTADOS = ("confirmado", "pendiente_de_confirmar")
EJECUCION = ("hyperliquid", "cfd")


class UniversoNoValido(ValueError):
    """universo.yaml mal escrito o en contradicción con el catálogo (se dice qué y dónde)."""


@dataclass(frozen=True)
class EntradaUniverso:
    simbolo: str
    nombre: str
    grupo: str
    alias: tuple[str, ...]
    modo: str
    referencia: str | None
    serie: Serie | None
    ejecucion: tuple[str, ...]
    estado: str
    nota: str = ""
    invertido: bool = False                 # modo futuros: va al revés que su futuro (xyz:JPY = USDJPY)
    patas: tuple[str, str] | None = None    # modo cruce: (futuro de la base, futuro de la cotizada)

    def nombres(self) -> set[str]:
        """Formas aceptadas: tal cual (en mayúsculas) y normalizadas como en el catálogo."""
        crudos = {x.strip().upper() for x in (self.simbolo, *self.alias)}
        return crudos | {_normalizar_nombre(x) for x in crudos}

    def activo(self) -> Activo:
        """El activo «sin COT» con el que calcula el sesgo (solo modo sin_cot y confirmado)."""
        return Activo(id=self.simbolo, nombre=self.nombre, grupo=self.grupo, mercado="", cftc="",
                      precio=self.serie, alias=self.alias, nota=self.nota, modo="sin_cot")


@dataclass(frozen=True)
class Universo:
    entradas: tuple[EntradaUniverso, ...]
    comprobado: str | None = None

    def buscar(self, nombre: str) -> EntradaUniverso | None:
        crudo = str(nombre).strip().upper()
        claves = {crudo, _normalizar_nombre(crudo)}
        for e in self.entradas:
            if claves & e.nombres():
                return e
        return None

    def sin_cot(self, solo_confirmados: bool = True) -> list[EntradaUniverso]:
        return [e for e in self.entradas if e.modo == "sin_cot" and (e.estado == "confirmado" or not solo_confirmados)]

    def cruces(self, solo_confirmados: bool = True) -> list[EntradaUniverso]:
        return [e for e in self.entradas if e.modo == "cruce" and (e.estado == "confirmado" or not solo_confirmados)]

    def series(self) -> list[Serie]:
        """Series de precios que hay que descargar (solo de entradas sin_cot confirmadas)."""
        vistas: dict[str, Serie] = {}
        for e in self.sin_cot():
            vistas.setdefault(e.serie.clave, e.serie)
        return list(vistas.values())


def _resuelve_en_catalogo(catalogo: Catalogo, nombre: str):
    try:
        return catalogo.resolver(nombre)
    except ActivoDesconocido:
        return None


def validar_universo(datos: dict, catalogo: Catalogo) -> Universo:
    if not isinstance(datos, dict) or not isinstance(datos.get("activos"), list):
        raise UniversoNoValido("universo.yaml: falta la lista `activos`")
    entradas, vistos = [], {}
    # series de los futuros del catálogo (precio y referencia): un activo sin COT no puede usarlas,
    # porque entonces es ese futuro con otro nombre (p. ej. `xyz:SILVER` con la serie de SI)
    series_cot = {}
    for a in catalogo.activos:
        for s in (a.precio, a.referencia):
            if s is not None:
                series_cot.setdefault(f"{s.proveedor}:{s.simbolo}".upper(), a.id)
    for i, d in enumerate(datos["activos"]):
        donde = f"universo.yaml, entrada {i + 1}"
        if not isinstance(d, dict):
            raise UniversoNoValido(f"{donde}: debe ser un diccionario")
        sobran = set(d) - {"simbolo", "nombre", "grupo", "alias", "modo", "referencia", "serie", "ejecucion",
                           "estado", "nota", "invertido", "patas"}
        if sobran:
            raise UniversoNoValido(f"{donde}: clave desconocida {sorted(sobran)}")
        for clave in ("simbolo", "nombre", "grupo", "modo", "estado"):
            if not d.get(clave) or not isinstance(d[clave], str):
                raise UniversoNoValido(f"{donde}: falta `{clave}` (texto)")
        simbolo = d["simbolo"]
        donde = f"universo.yaml, {simbolo}"
        if d["modo"] not in MODOS:
            raise UniversoNoValido(f"{donde}: `modo` debe ser futuros, sin_cot o cruce (es {d['modo']!r})")
        if "invertido" in d and (d["modo"] != "futuros" or not isinstance(d["invertido"], bool)):
            raise UniversoNoValido(f"{donde}: `invertido` (true|false) solo vale en modo futuros")
        if "patas" in d and d["modo"] != "cruce":
            raise UniversoNoValido(f"{donde}: `patas` solo vale en modo cruce")
        if d["estado"] not in ESTADOS:
            raise UniversoNoValido(f"{donde}: `estado` debe ser confirmado o pendiente_de_confirmar")
        alias = d.get("alias") or []
        ejecucion = d.get("ejecucion") or []
        if not isinstance(alias, list) or not all(isinstance(x, str) for x in alias):
            raise UniversoNoValido(f"{donde}: `alias` debe ser una lista de textos")
        if not isinstance(ejecucion, list) or not set(ejecucion) <= set(EJECUCION):
            raise UniversoNoValido(f"{donde}: `ejecucion` solo admite {list(EJECUCION)}")
        serie = None
        if d["modo"] == "futuros":
            ref = d.get("referencia")
            try:
                catalogo.por_id(ref)
            except KeyError:
                raise UniversoNoValido(f"{donde}: modo futuros con `referencia` {ref!r}, que no es un futuro del catálogo") from None
            if d.get("serie"):
                raise UniversoNoValido(f"{donde}: en modo futuros se analiza con el futuro {ref}: sin `serie` propia")
            for nombre in (simbolo, *alias):
                r = _resuelve_en_catalogo(catalogo, nombre)
                if r and (r[0].id != ref or r[1] != bool(d.get("invertido", False))):
                    raise UniversoNoValido(f"{donde}: {nombre!r} ya es {'par invertido de ' if r[1] else ''}{r[0].id} "
                                           f"en el catálogo; no puede apuntar a {ref}"
                                           + (" invertido" if d.get("invertido") else ""))
        elif d["modo"] == "cruce":
            patas = d.get("patas")
            if not isinstance(patas, dict) or set(patas) != {"base", "cotizada"}:
                raise UniversoNoValido(f"{donde}: modo cruce con `patas: {{base, cotizada}}` (futuros del catálogo)")
            for lado in ("base", "cotizada"):
                try:
                    if catalogo.por_id(patas[lado]).grupo != "divisas":
                        raise UniversoNoValido(f"{donde}: la pata {lado} ({patas[lado]}) no es un futuro de divisas")
                except KeyError:
                    raise UniversoNoValido(f"{donde}: la pata {lado} ({patas[lado]!r}) no es un futuro del catálogo") from None
            if patas["base"] == patas["cotizada"]:
                raise UniversoNoValido(f"{donde}: las dos patas son el mismo futuro")
            if d.get("referencia") or d.get("serie"):
                raise UniversoNoValido(f"{donde}: un cruce se analiza con sus dos patas: sin `referencia` ni `serie`")
            for nombre in (simbolo, *alias):
                if _resuelve_en_catalogo(catalogo, nombre):
                    raise UniversoNoValido(f"{donde}: {nombre!r} ya está en el catálogo")
        else:
            if d.get("referencia"):
                raise UniversoNoValido(f"{donde}: en modo sin_cot no hay futuro de referencia")
            for nombre in (simbolo, *alias):
                r = _resuelve_en_catalogo(catalogo, nombre)
                if r:
                    raise UniversoNoValido(f"{donde}: {nombre!r} tiene futuro con COT en el catálogo ({r[0].id}): "
                                           f"debe ir en modo futuros, nunca sin COT")
            s = d.get("serie")
            if s is None:
                if d["estado"] == "confirmado":
                    raise UniversoNoValido(f"{donde}: modo sin_cot confirmado sin `serie` de precios")
            else:
                if not isinstance(s, dict) or not s.get("proveedor") or not s.get("simbolo") or set(s) - {"proveedor", "simbolo"}:
                    raise UniversoNoValido(f"{donde}: `serie` debe ser {{proveedor, simbolo}}")
                serie = Serie(str(s["proveedor"]), str(s["simbolo"]))
                futuro = series_cot.get(f"{serie.proveedor}:{serie.simbolo}".upper())
                if futuro:
                    raise UniversoNoValido(f"{donde}: su serie {serie.clave} es la del futuro {futuro} del catálogo: "
                                           f"tiene COT y debe ir en modo futuros con referencia {futuro}")
        e = EntradaUniverso(simbolo=simbolo, nombre=d["nombre"], grupo=d["grupo"], alias=tuple(alias),
                            modo=d["modo"], referencia=d.get("referencia") if d["modo"] == "futuros" else None,
                            serie=serie, ejecucion=tuple(ejecucion), estado=d["estado"], nota=d.get("nota") or "",
                            invertido=bool(d.get("invertido", False)),
                            patas=(d["patas"]["base"], d["patas"]["cotizada"]) if d["modo"] == "cruce" else None)
        for n in e.nombres():
            if n in vistos:
                raise UniversoNoValido(f"{donde}: el nombre {n!r} ya lo usa {vistos[n]}")
            vistos[n] = simbolo
        entradas.append(e)
    return Universo(tuple(entradas), str(datos.get("comprobado")) if datos.get("comprobado") else None)


@lru_cache(maxsize=4)
def cargar_universo(ruta: str | None = None) -> Universo:
    texto = Path(ruta or RUTA_UNIVERSO).read_text(encoding="utf-8")
    return validar_universo(yaml.safe_load(texto), cargar_catalogo())


def clasificar(nombre: str, catalogo: Catalogo | None = None, universo: Universo | None = None) -> dict:
    """Modo de análisis, referencia y serie de un símbolo. Error claro si no se conoce."""
    catalogo = catalogo or cargar_catalogo()
    universo = universo or cargar_universo()
    pedido = str(nombre).strip()
    entrada = universo.buscar(pedido)
    en_catalogo = _resuelve_en_catalogo(catalogo, pedido)
    if en_catalogo:
        activo, invertido = en_catalogo
        salida = {"solicitado": pedido.upper(), "modo": "futuros", "referencia": activo.id,
                  "serie": activo.serie_cierres.clave, "invertido": invertido, "estado": "confirmado",
                  "motivo": f"tiene futuro con informe COT en el catálogo ({activo.id})"
                            + (": par que va al revés que el futuro" if invertido else ""),
                  "origen": "catalogo"}
        if entrada:                      # el mismo nombre es también un símbolo de ejecución (p. ej. BTC en Hyperliquid)
            salida["ejecucion"] = list(entrada.ejecucion)
        return salida
    if entrada is None:
        raise ActivoDesconocido(f"Activo desconocido: {nombre!r}. No está en el catálogo de futuros ni en "
                                f"universo.yaml. Usa `atlas activos` para ver la lista.")
    if entrada.modo == "futuros":
        ref = catalogo.por_id(entrada.referencia)
        return {"solicitado": pedido.upper(), "simbolo": entrada.simbolo, "modo": "futuros",
                "referencia": ref.id, "serie": ref.serie_cierres.clave, "invertido": entrada.invertido,
                "estado": entrada.estado, "ejecucion": list(entrada.ejecucion),
                "motivo": f"se ejecuta en {', '.join(entrada.ejecucion) or 'otro sitio'} y se analiza con el futuro "
                          f"{ref.id}, que tiene informe COT y más historia"
                          + ("; va al revés que el futuro: el sesgo se da invertido" if entrada.invertido else ""),
                "origen": "universo", "nota": entrada.nota}
    if entrada.modo == "cruce":
        base, cotizada = entrada.patas
        return {"solicitado": pedido.upper(), "simbolo": entrada.simbolo, "modo": "cruce", "referencia": None,
                "patas": {"base": base, "cotizada": cotizada}, "serie": None, "invertido": False,
                "estado": entrada.estado, "ejecucion": list(entrada.ejecucion),
                "motivo": f"cruce sin futuro propio: sesgo a partir de los futuros {base} y {cotizada} "
                          f"(hace falta que vayan en direcciones contrarias)",
                "origen": "universo", "nota": entrada.nota}
    return {"solicitado": pedido.upper(), "simbolo": entrada.simbolo, "modo": "sin_cot", "referencia": None,
            "serie": entrada.serie.clave if entrada.serie else None, "invertido": False,
            "estado": entrada.estado, "ejecucion": list(entrada.ejecucion),
            "motivo": "sin futuro con informe COT: estacionalidad + valoración (sin COT)"
                      + ("; pendiente de confirmar: no se calcula" if entrada.estado != "confirmado" else ""),
            "origen": "universo", "nota": entrada.nota}
