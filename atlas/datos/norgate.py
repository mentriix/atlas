"""Proveedor `norgate`: futuros continuos de Norgate Data, retroajustados por ratio.

ESTADO: SIN PROBAR CONTRA NORGATE REAL. Este módulo se escribió sin acceso a una suscripción
de Norgate. Lo que SÍ está probado (tests/test_retroajuste.py): la conversión de diferencia a
ratio y todo el recorrido dentro de ATLAS con un `norgatedata` simulado. Lo que NO: que la
llamada `norgatedata.price_timeseries` y los nombres de símbolo y de columna sean exactamente
los de tu instalación. La primera vez, compara un tramo con el gráfico de Norgate
(docs/FUTUROS_RETROAJUSTADOS.md explica cómo).

Requisitos (todos del usuario; ATLAS no gestiona credenciales):
  * Suscripción de Norgate Data con el paquete de futuros, y su programa Norgate Data Updater
    instalado, con la sesión iniciada y la base de datos al día (solo Windows).
  * `pip install norgatedata` en el entorno de ATLAS.

Uso:
  * Variable de entorno  ATLAS_PROVEEDORES=atlas.datos.norgate
  * En catalogo.yaml:    precio: {proveedor: norgate, simbolo: CL}
    El símbolo es la raíz del mercado en Norgate, sin `&` ni sufijo.

Qué hace: pide el continuo sin ajustar (`&CL`) y el retroajustado por diferencia (`&CL_CCB`) y
los convierte en una serie retroajustada por ratio (ver retroajuste.py). Norgate ajusta por
diferencia, y ATLAS mide en porcentaje: usar `&CL_CCB` tal cual falsearía los % antiguos.
"""
from __future__ import annotations

import pandas as pd

from . import precios
from .retroajuste import ErrorRetroajuste, ratio_desde_diferencia

SIN_AJUSTAR = "&{raiz}"
POR_DIFERENCIA = "&{raiz}_CCB"


def _serie(nd, simbolo: str) -> pd.DataFrame:
    try:
        crudo = nd.price_timeseries(simbolo, timeseriesformat="pandas-dataframe")
    except Exception as exc:
        raise precios.ErrorPrecios(f"Norgate no devuelve {simbolo}: {type(exc).__name__}: {exc}") from None
    if crudo is None or len(crudo) == 0:
        raise precios.ErrorPrecios(f"Norgate no tiene datos de {simbolo} (¿símbolo correcto? ¿base al día?)")
    crudo = crudo.reset_index()
    crudo.columns = [precios.ALIAS_COLUMNAS.get(str(c).strip().lower(), str(c).strip().lower())
                     for c in crudo.columns]
    if "fecha" not in crudo.columns or "cierre" not in crudo.columns:
        raise precios.ErrorPrecios(f"Norgate {simbolo}: no encuentro las columnas de fecha y cierre "
                                   f"(llegan {list(crudo.columns)})")
    return crudo


def descargar(raiz: str) -> tuple[pd.DataFrame, dict]:
    try:
        import norgatedata as nd
    except ImportError:
        raise precios.ErrorPrecios(
            "falta el paquete `norgatedata` (pip install norgatedata) o Norgate Data Updater no está "
            "instalado: ver docs/FUTUROS_RETROAJUSTADOS.md") from None
    sin_ajustar = _serie(nd, SIN_AJUSTAR.format(raiz=raiz))
    por_diferencia = _serie(nd, POR_DIFERENCIA.format(raiz=raiz))
    try:
        barras, cambios = ratio_desde_diferencia(sin_ajustar, por_diferencia)
    except ErrorRetroajuste as exc:
        raise precios.ErrorPrecios(f"Norgate {raiz}: {exc}") from None
    return barras, {"nota": "Norgate: continuo retroajustado por ratio a partir de sus series sin ajustar y _CCB",
                    "cambios_de_contrato": len(cambios)}


precios.registrar_proveedor("norgate", descargar, tipo_serie="futuro_retroajustado",
                            descripcion="Norgate Data (continuo retroajustado por ratio; requiere suscripción)")
