"""Configuración de ATLAS: carpeta de datos, catálogo de activos y reglas.

La carpeta de datos se toma de la variable de entorno ATLAS_DATA_DIR
(por defecto ./data, relativa al directorio de trabajo).
"""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path

import yaml

RAIZ_PAQUETE = Path(__file__).parent
RUTA_CATALOGO = RAIZ_PAQUETE / "catalogo.yaml"
RUTA_REGLAS = RAIZ_PAQUETE / "reglas_sesgo.yaml"


class ActivoDesconocido(KeyError):
    """El nombre pedido no es un id ni un alias del catálogo."""


class ReglasNoValidas(ValueError):
    """reglas_sesgo.yaml tiene una clave que falta o un valor imposible."""


def dir_datos() -> Path:
    """Carpeta de la caché local (parquet). No se crea al leer; solo al guardar."""
    return Path(os.environ.get("ATLAS_DATA_DIR") or "data")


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
    cot_desde: date | None = None     # se ignoran los informes COT anteriores (p. ej. otro contrato)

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
            if clave in {_normalizar_nombre(x) for x in (a.id, a.precio.simbolo, *a.alias)}:
                return a, False
        for a in self.activos:
            if clave in {_normalizar_nombre(x) for x in a.alias_invertidos}:
                return a, True
        raise ActivoDesconocido(f"Activo desconocido: {nombre!r}. Usa `atlas activos` para ver el catálogo.")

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
    """Mayúsculas, sin separadores, sin sufijo de bróker (XAUUSD.m) ni de futuro (GC=F)."""
    texto = str(nombre).upper().strip()
    if "." in texto and not texto.startswith("^"):
        texto = texto.split(".")[0]
    if texto.endswith("=F"):
        texto = texto[:-2]
    return "".join(ch for ch in texto if ch.isalnum() or ch == "^")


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
            nota=str(d.get("nota", "")),
            cot_desde=date.fromisoformat(str(d["cot_desde"])) if d.get("cot_desde") else None))
    refs = {k: {**v, "serie": _serie(v["serie"])} for k, v in (doc.get("referencias_valoracion") or {}).items()}
    cat = Catalogo(tuple(activos), refs, tuple(doc.get("exclusiones") or ()))
    _validar_catalogo(cat)
    return cat


def _validar_catalogo(cat: Catalogo) -> None:
    nombres: dict[str, str] = {}
    for a in cat.activos:
        directos = {_normalizar_nombre(n) for n in (a.id, a.precio.simbolo, *a.alias)}
        invertidos = {_normalizar_nombre(n) for n in a.alias_invertidos}
        if directos & invertidos:
            raise ValueError(f"{a.id}: {sorted(directos & invertidos)} está a la vez en alias y en alias_invertidos")
        for clave in directos | invertidos:
            if clave in nombres and nombres[clave] != a.id:
                raise ValueError(f"Nombre duplicado en el catálogo: {clave} ({nombres[clave]} y {a.id})")
            nombres[clave] = a.id
        if not a.cftc:
            raise ValueError(f"{a.id}: falta el código CFTC")


@lru_cache(maxsize=4)
def cargar_reglas(ruta: str | None = None) -> dict:
    """Reglas de cálculo y de combinación del sesgo (reglas_sesgo.yaml)."""
    contenido = Path(ruta or os.environ.get("ATLAS_REGLAS") or RUTA_REGLAS).read_bytes()
    reglas = yaml.safe_load(contenido)
    validar_reglas(reglas)
    reglas["_sha256"] = hashlib.sha256(contenido).hexdigest()[:16]
    return reglas


def _clave(reglas: dict, ruta: str):
    nodo = reglas
    for parte in ruta.split("."):
        if not isinstance(nodo, dict) or parte not in nodo:
            raise ReglasNoValidas(f"reglas_sesgo.yaml: falta la clave `{ruta}`")
        nodo = nodo[parte]
    return nodo


def validar_reglas(reglas: dict) -> None:
    """Comprueba que están todas las claves que usa el código y que los valores son posibles.

    Una regla mal escrita debe dar un error claro, no un resultado silenciosamente distinto.
    """
    def numero(ruta, minimo=None, maximo=None, entero=False):
        v = _clave(reglas, ruta)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or (entero and not isinstance(v, int)):
            raise ReglasNoValidas(f"reglas_sesgo.yaml: `{ruta}` debe ser un número{' entero' if entero else ''} (es {v!r})")
        if (minimo is not None and v < minimo) or (maximo is not None and v > maximo):
            raise ReglasNoValidas(f"reglas_sesgo.yaml: `{ruta}` = {v} está fuera de [{minimo}, {maximo}]")
        return v

    def lista(ruta, permitidos=None):
        v = _clave(reglas, ruta)
        if not isinstance(v, list):
            raise ReglasNoValidas(f"reglas_sesgo.yaml: `{ruta}` debe ser una lista (es {v!r})")
        if permitidos is not None and not set(v) <= set(permitidos):
            raise ReglasNoValidas(f"reglas_sesgo.yaml: `{ruta}` solo admite {sorted(permitidos)}")
        return v

    ventanas = _clave(reglas, "cot.ventanas")
    if not isinstance(ventanas, dict) or not any(ventanas.values()):
        raise ReglasNoValidas("reglas_sesgo.yaml: `cot.ventanas` debe tener al menos una ventana en semanas")
    alto, bajo = numero("cot.extremo_alto", 0, 100), numero("cot.extremo_bajo", 0, 100)
    if bajo >= alto:
        raise ReglasNoValidas("reglas_sesgo.yaml: `cot.extremo_bajo` debe ser menor que `cot.extremo_alto`")
    numero("cot.fraccion_minima_muestra", 0, 1)
    for grupo in ("commercials", "minoristas", "fondos"):
        if _clave(reglas, f"cot.lectura.{grupo}") not in ("a_favor", "contraria", "ninguna"):
            raise ReglasNoValidas(f"reglas_sesgo.yaml: `cot.lectura.{grupo}` debe ser a_favor, contraria o ninguna")
    horizontes = _clave(reglas, "casos.horizontes")
    if not isinstance(horizontes, dict) or not horizontes or any(not isinstance(d, int) or d <= 0 for d in horizontes.values()):
        raise ReglasNoValidas("reglas_sesgo.yaml: `casos.horizontes` debe ser nombre: días (enteros positivos)")
    numero("casos.min_casos", 1, entero=True)
    numero("casos.min_acierto", 0, 1)
    numero("casos.hueco_max_dias", 7, entero=True)
    numero("casos.tolerancia_salida_dias", 0, entero=True)
    numero("casos.max_espera_entrada_dias", 1, entero=True)
    for ruta in ("divergencias.radio_sesiones", "divergencias.busqueda_dias", "divergencias.separacion_min_dias",
                 "divergencias.vigencia_dias", "divergencias.alineacion_max_dias"):
        numero(ruta, 1, entero=True)
    numero("divergencias.peso", 0)
    numero("divergencias.max_fraccion_barras_planas", 0, 1)
    numero("estacionalidad.ventana_dias", 2, entero=True)
    historicos = lista("estacionalidad.historicos")
    if numero("estacionalidad.principal", 1, entero=True) not in historicos:
        raise ReglasNoValidas("reglas_sesgo.yaml: `estacionalidad.principal` debe estar en `estacionalidad.historicos`")
    numero("estacionalidad.min_acierto", 0.5, 1)
    numero("estacionalidad.min_acierto_robustez", 0, 1)
    numero("estacionalidad.tolerancia_dias", 0, entero=True)
    numero("estacionalidad.fallos_permitidos", 0, entero=True)
    lista("estacionalidad.desplazamientos")
    numero("valoracion.periodo_roc", 1, entero=True)
    numero("valoracion.barras_normalizacion", 2, entero=True)
    if numero("valoracion.infravalorado", -100, 100) >= numero("valoracion.sobrevalorado", -100, 100):
        raise ReglasNoValidas("reglas_sesgo.yaml: `valoracion.infravalorado` debe ser menor que `valoracion.sobrevalorado`")
    numero("valoracion.desfase_max_dias", 0, entero=True)
    numero("valoracion.min_referencias", 1, entero=True)
    for ruta in ("frescura.max_dias_sin_precio", "frescura.max_dias_sin_cierres", "frescura.tolerancia_informe_dias"):
        numero(ruta, 0, entero=True)
    for nombre in ("cot", "cot_refuerzo", "valoracion", "estacionalidad"):
        numero(f"sesgo.pesos.{nombre}", 0)
    lista("sesgo.anclas", permitidos=("cot", "valoracion"))
    lista("sesgo.solo_alcista")
    numero("sesgo.minimo_para_sesgo", 0)
    f = [numero(f"sesgo.fuerza.{n}", 0) for n in ("debil", "moderado", "fuerte")]
    if not f[0] <= f[1] <= f[2]:
        raise ReglasNoValidas("reglas_sesgo.yaml: `sesgo.fuerza` debe cumplir debil <= moderado <= fuerte")
    numero("backtest.paso_dias", 1, entero=True)
