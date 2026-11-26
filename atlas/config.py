"""Configuración de ATLAS: carpeta de datos, catálogo de activos y reglas.

La carpeta de datos se toma de la variable de entorno ATLAS_DATA_DIR
(por defecto ./data, relativa al directorio de trabajo).
"""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml

RAIZ_PAQUETE = Path(__file__).parent
RUTA_CATALOGO = RAIZ_PAQUETE / "catalogo.yaml"
RUTA_REGLAS = RAIZ_PAQUETE / "reglas_sesgo.yaml"


def dir_datos() -> Path:
    """Carpeta de la caché local (parquet). Se crea si no existe."""
    ruta = Path(os.environ.get("ATLAS_DATA_DIR") or "data")
    ruta.mkdir(parents=True, exist_ok=True)
    return ruta


@dataclass(frozen=True)
class Serie:
    """Una serie de precios de un proveedor (yahoo | fred)."""
    proveedor: str
    simbolo: str
    invertir: bool = False

    @property
    def clave(self) -> str:
        return f"{self.proveedor}:{self.simbolo}" + (":inv" if self.invertir else "")


@dataclass(frozen=True)
class Activo:
    id: str
    nombre: str
    grupo: str
    mercado: str
    cftc: str
    precio: Serie
    referencia: Serie | None = None
    alias: tuple[str, ...] = ()
    alias_invertidos: tuple[str, ...] = ()
    nota: str = ""

    @property
    def serie_cierres(self) -> Serie:
        """Serie para estacionalidad y casos: la de referencia si existe (sin roll)."""
        return self.referencia or self.precio


@dataclass(frozen=True)
class Catalogo:
    activos: tuple[Activo, ...]
    referencias_valoracion: dict = field(default_factory=dict)
    exclusiones: tuple[dict, ...] = ()

    def por_id(self, id_: str) -> Activo:
        for a in self.activos:
            if a.id == id_:
                return a
        raise KeyError(id_)

    def resolver(self, nombre: str) -> tuple[Activo, bool]:
        """Devuelve (activo, invertido) a partir de un id o un alias.

        invertido=True cuando el nombre pedido es un par que va al revés que el
        futuro (p. ej. USDJPY frente al futuro JPY).
        """
        clave = _normalizar_nombre(nombre)
        for a in self.activos:
            if clave == _normalizar_nombre(a.id) or clave in {_normalizar_nombre(x) for x in a.alias}:
                return a, False
        for a in self.activos:
            if clave in {_normalizar_nombre(x) for x in a.alias_invertidos}:
                return a, True
        raise KeyError(f"Activo desconocido: {nombre!r}. Usa `atlas activos` para ver el catálogo.")

    def series(self) -> list[Serie]:
        """Todas las series de precios que hay que descargar (sin duplicados)."""
        vistas: dict[str, Serie] = {}
        for a in self.activos:
            for s in (a.precio, a.referencia):
                if s is not None:
                    vistas.setdefault(f"{s.proveedor}:{s.simbolo}", Serie(s.proveedor, s.simbolo))
        for ref in self.referencias_valoracion.values():
            s = ref["serie"]
            vistas.setdefault(f"{s.proveedor}:{s.simbolo}", Serie(s.proveedor, s.simbolo))
        return list(vistas.values())


def _normalizar_nombre(nombre: str) -> str:
    return "".join(ch for ch in str(nombre).upper() if ch.isalnum() or ch in "^=")


def _serie(d: dict | None) -> Serie | None:
    if not d:
        return None
    return Serie(str(d["proveedor"]), str(d["simbolo"]), bool(d.get("invertir", False)))


@lru_cache(maxsize=4)
def cargar_catalogo(ruta: str | None = None) -> Catalogo:
    doc = yaml.safe_load(Path(ruta or RUTA_CATALOGO).read_text(encoding="utf-8"))
    activos = []
    for d in doc["activos"]:
        activos.append(Activo(
            id=str(d["id"]), nombre=str(d["nombre"]), grupo=str(d["grupo"]),
            mercado=str(d.get("mercado", "")), cftc=str(d["cftc"]),
            precio=_serie(d["precio"]), referencia=_serie(d.get("referencia")),
            alias=tuple(str(x) for x in d.get("alias", [])),
            alias_invertidos=tuple(str(x) for x in d.get("alias_invertidos", [])),
            nota=str(d.get("nota", ""))))
    refs = {k: {**v, "serie": _serie(v["serie"])} for k, v in (doc.get("referencias_valoracion") or {}).items()}
    cat = Catalogo(tuple(activos), refs, tuple(doc.get("exclusiones") or ()))
    _validar_catalogo(cat)
    return cat


def _validar_catalogo(cat: Catalogo) -> None:
    nombres: dict[str, str] = {}
    for a in cat.activos:
        for n in (a.id, *a.alias, *a.alias_invertidos):
            clave = _normalizar_nombre(n)
            if clave in nombres and nombres[clave] != a.id:
                raise ValueError(f"Nombre duplicado en el catálogo: {n} ({nombres[clave]} y {a.id})")
            nombres[clave] = a.id
        if not a.cftc:
            raise ValueError(f"{a.id}: falta el código CFTC")


@lru_cache(maxsize=4)
def cargar_reglas(ruta: str | None = None) -> dict:
    """Reglas de cálculo y de combinación del sesgo (reglas_sesgo.yaml)."""
    contenido = Path(ruta or os.environ.get("ATLAS_REGLAS") or RUTA_REGLAS).read_bytes()
    reglas = yaml.safe_load(contenido)
    reglas["_sha256"] = hashlib.sha256(contenido).hexdigest()[:16]
    return reglas
