"""Valoración relativa: ¿está el activo caro o barato frente a una referencia?

    diferencia = ROC(n) del activo - ROC(n) de la referencia        (ROC = variación % en n barras)
    valor      = min-max de la diferencia sobre las últimas B barras, escalado a -100..+100

  valor <= infravalorado (-75)  -> el activo está barato frente a la referencia (alcista)
  valor >= sobrevalorado (+75)  -> caro (bajista)

Referencia INVERTIDA (`invertir: true`): se compara con el inverso de la referencia, es decir,
diferencia = ROC(n) del activo + ROC(n) de la referencia. Es una APROXIMACIÓN del inverso (el ROC
de 1/x es -ROC/(1+ROC), casi -ROC cuando el ROC es pequeño). Sirve para un tipo de interés: el
tipo sube cuando el bono baja, así que «barato frente al tipo invertido» va en el mismo sentido
que «barato frente al bono» y las dos referencias no se anulan entre sí. Limitación: el ROC de
un tipo es mucho más volátil que el de un precio, así que este componente refleja sobre todo
el movimiento del tipo.

Las barras son las sesiones que tienen dato en las DOS series (nunca se rellena una sesión
que falta). Si la referencia va más de `desfase_max_dias` por detrás del activo, o no hay
barras suficientes, el componente es "sin_datos" y no vota.
"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd


def valor_relativo(activo: pd.DataFrame, referencia: pd.DataFrame, reglas_val: dict,
                   invertir: bool = False) -> dict:
    """Componente de valoración frente a una referencia. DataFrames con columnas fecha y cierre.

    invertir=True compara con el inverso de la referencia (se suma su ROC en vez de restarlo).
    """
    n, barras = int(reglas_val["periodo_roc"]), int(reglas_val["barras_normalizacion"])
    if activo is None or referencia is None or activo.empty or referencia.empty:
        return {"estado": "sin_datos", "motivo": "serie_no_disponible", "valor": None}
    cruce = (activo[["fecha", "cierre"]].drop_duplicates("fecha", keep="last")
             .merge(referencia[["fecha", "cierre"]].drop_duplicates("fecha", keep="last"),
                    on="fecha", suffixes=("_a", "_r")))
    cruce = cruce.sort_values("fecha").reset_index(drop=True)
    if len(cruce) < n + barras:
        return {"estado": "sin_datos", "motivo": "barras_insuficientes", "valor": None}
    tramo = cruce.tail(n + barras)
    if not ((tramo["cierre_a"] > 0) & (tramo["cierre_r"] > 0)).all():
        return {"estado": "sin_datos", "motivo": "precio_no_positivo", "valor": None}
    ultima_activo, ultima_comun = activo["fecha"].iloc[-1], cruce["fecha"].iloc[-1]
    if (ultima_activo - ultima_comun).days > int(reglas_val["desfase_max_dias"]):
        return {"estado": "sin_datos", "motivo": "referencia_atrasada", "valor": None,
                "fecha": str(ultima_comun)}
    roc_a = (cruce["cierre_a"] / cruce["cierre_a"].shift(n) - 1.0) * 100.0
    roc_r = (cruce["cierre_r"] / cruce["cierre_r"].shift(n) - 1.0) * 100.0
    muestra = ((roc_a + roc_r) if invertir else (roc_a - roc_r)).tail(barras).to_numpy(dtype=float)
    if not np.isfinite(muestra).all():
        return {"estado": "sin_datos", "motivo": "valores_no_validos", "valor": None}
    lo, hi = float(muestra.min()), float(muestra.max())
    if hi == lo:
        return {"estado": "sin_datos", "motivo": "serie_constante", "valor": None}
    valor = 200.0 * (muestra[-1] - lo) / (hi - lo) - 100.0
    return {"estado": "ok", "valor": round(float(valor), 2), "fecha": str(ultima_comun),
            "diferencia_roc": round(float(muestra[-1]), 4), "minimo": round(lo, 4), "maximo": round(hi, 4)}


def _lectura(valor: float | None, reglas_val: dict) -> str | None:
    if valor is None:
        return None
    if valor <= reglas_val["infravalorado"]:
        return "infravalorado"
    if valor >= reglas_val["sobrevalorado"]:
        return "sobrevalorado"
    return "en_rango"


def analizar(activo_id: str, activo: pd.DataFrame | None, referencias: dict[str, dict],
             corte: date, reglas_val: dict, max_dias_sin_precio: int | None = None) -> dict:
    """Valoración del activo frente a todas las referencias, vista en la fecha de corte.

    referencias: {clave: {"nombre": str, "datos": DataFrame | None, "activo_propio": id | None}}
    max_dias_sin_precio: si la última barra del activo es más antigua, "sin_datos" (precios_atrasados).
    """
    salida = {"estado": "sin_datos", "direccion": None, "vota": False, "componentes": {}}
    if activo is None or activo.empty:
        return salida
    activo = activo[activo["fecha"] < corte]
    if activo.empty:
        return salida
    salida["precio_hasta"] = str(activo["fecha"].iloc[-1])
    if max_dias_sin_precio is not None and (corte - activo["fecha"].iloc[-1]).days > max_dias_sin_precio:
        salida["motivo"] = "precios_atrasados"
        return salida
    infra, sobre = [], []
    for clave, ref in referencias.items():
        regla = (reglas_val.get("referencias") or {}).get(clave, {"vota": False})
        if ref.get("activo_propio") == activo_id:
            salida["componentes"][clave] = {"estado": "no_aplica", "motivo": "es_el_propio_activo", "valor": None,
                                            "vota": False}
            continue
        datos = ref.get("datos")
        visto = corte - timedelta(days=int(ref.get("retraso_dias", 0)))     # el proveedor publica con retraso
        comp = valor_relativo(activo, None if datos is None else datos[datos["fecha"] < visto], reglas_val,
                              invertir=bool(regla.get("invertir", False)))
        if regla.get("invertir"):
            comp["invertida"] = True
        comp["lectura"] = _lectura(comp["valor"], reglas_val)
        comp["vota"] = bool(regla.get("vota", False))
        comp["nombre"] = ref.get("nombre", clave)
        salida["componentes"][clave] = comp
        if comp["estado"] == "ok" and comp["vota"]:
            if comp["lectura"] == "infravalorado":
                infra.append(clave)
            elif comp["lectura"] == "sobrevalorado":
                sobre.append(clave)
    disponibles = [c for c in salida["componentes"].values() if c["estado"] == "ok"]
    if not disponibles:
        return salida
    minimo = int(reglas_val.get("min_referencias", 1))
    salida.update(infravalorado_frente_a=infra, sobrevalorado_frente_a=sobre)
    if infra and sobre:
        salida["estado"] = "conflicto"
    elif len(infra) >= minimo:
        salida.update(estado="infravalorado", direccion="alcista", vota=True)
    elif len(sobre) >= minimo:
        salida.update(estado="sobrevalorado", direccion="bajista", vota=True)
    else:
        salida["estado"] = "en_rango"
    return salida
