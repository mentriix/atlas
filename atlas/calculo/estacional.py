"""Estacionalidad: rentabilidad en % por fecha de calendario.

Para una ventana desde-hasta (por defecto las próximas 4 semanas) y cada año pasado:

    entrada  = primer cierre con fecha >= «desde» de ese año
    salida   = último cierre con fecha <= «hasta» de ese año
    retorno  = salida / entrada - 1

Se mira con 5, 10 y 15 años. El año en curso (o cualquier ventana que no haya terminado
antes de la fecha de corte) NUNCA entra en la estadística.

Estados posibles
  valida          el histórico principal da dirección, es robusto y nada lo contradice (vota)
  fragil          deja de funcionar al mover las fechas ±3 / ±6 días (no vota)
  contradictoria  otro histórico (5/10 años) da la dirección contraria (no vota)
  anulada         la ventana corta que empieza el mismo día da la dirección contraria (no vota)
  neutral         el histórico principal no da dirección
  sin_datos       no hay años suficientes
"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd


def _con_anio(d: date, anio: int) -> date:
    try:
        return d.replace(year=anio)
    except ValueError:            # 29 de febrero en año no bisiesto
        return date(anio, 2, 28)


def retornos_ventana(fechas: np.ndarray, cierres: np.ndarray, desde: date, hasta: date,
                     anios: list[int], corte: date, tolerancia: int) -> dict[int, float]:
    """Retorno de la ventana en cada año pedido. Un año sin datos suficientes se omite."""
    salida = {}
    salto = hasta.year - desde.year
    for anio in anios:
        ini = _con_anio(desde, anio)
        fin = _con_anio(hasta, anio + salto)
        if fin >= corte:
            continue                      # ventana sin terminar: sería mirar al futuro
        e = int(np.searchsorted(fechas, np.datetime64(ini, "D"), side="left"))
        s = int(np.searchsorted(fechas, np.datetime64(fin, "D"), side="right")) - 1
        if e >= len(fechas) or s <= e:
            continue
        if (fechas[e] - np.datetime64(ini, "D")).astype(int) > tolerancia:
            continue
        if (np.datetime64(fin, "D") - fechas[s]).astype(int) > tolerancia:
            continue
        salida[anio] = float(cierres[s] / cierres[e] - 1.0)
    return salida


def _resumen(retornos: dict[int, float], pedido: int, reglas_est: dict) -> dict:
    n = len(retornos)
    minimo = int(reglas_est["min_anios"].get(pedido, pedido))
    if n < minimo:
        return {"anios": n, "pedidos": pedido, "estado": "sin_datos", "direccion": None,
                "subidas": None, "bajadas": None, "media": None}
    r = np.array(list(retornos.values()), dtype=float)
    subidas, bajadas = int((r > 0).sum()), int((r < 0).sum())
    media = float(r.mean())
    umbral = reglas_est["min_acierto"]
    if subidas / n >= umbral and media > 0:
        direccion = "alcista"
    elif bajadas / n >= umbral and media < 0:
        direccion = "bajista"
    else:
        direccion = None
    return {"anios": n, "pedidos": pedido, "estado": "ok", "direccion": direccion,
            "subidas": subidas, "bajadas": bajadas, "media": round(media, 5),
            "mediana": round(float(np.median(r)), 5)}


def anios_terminados(desde: date, hasta: date, corte: date, pedido: int) -> list[int]:
    """Los `pedido` años más recientes cuya ventana ya había terminado en la fecha de corte.

    Un año cuya ventana no ha terminado se salta y se sustituye por uno más antiguo: «15 años»
    son siempre las 15 últimas ventanas completas. (Un año terminado pero sin precios NO se
    sustituye: simplemente falta.)
    """
    salto = hasta.year - desde.year
    anios, anio = [], desde.year - 1
    while len(anios) < pedido and anio > desde.year - pedido - 6:
        if _con_anio(hasta, anio + salto) < corte:
            anios.append(anio)
        anio -= 1
    return anios


def _calcular(fechas, cierres, desde, hasta, corte, pedido, reglas_est) -> tuple[dict, dict[int, float]]:
    anios = anios_terminados(desde, hasta, corte, pedido)
    ret = retornos_ventana(fechas, cierres, desde, hasta, anios, corte, reglas_est["tolerancia_dias"])
    return _resumen(ret, pedido, reglas_est), ret


def analizar(cierres: pd.DataFrame, desde: date, hasta: date, corte: date, reglas_est: dict) -> dict:
    """Estacionalidad de la ventana desde-hasta vista en la fecha de corte.

    cierres: DataFrame con columnas fecha y cierre (ya recortado a fecha < corte o no:
    aquí se vuelve a exigir que cada ventana histórica haya terminado antes del corte).
    """
    base = {"desde": str(desde), "hasta": str(hasta), "estado": "sin_datos", "direccion": None, "vota": False}
    if cierres is None or cierres.empty or hasta <= desde:
        return base
    cierres = cierres[cierres["fecha"] < corte]
    fechas = np.array(cierres["fecha"].tolist(), dtype="datetime64[D]")
    px = cierres["cierre"].to_numpy(dtype=float)

    historicos = {}
    for pedido in reglas_est["historicos"]:
        historicos[pedido], _ = _calcular(fechas, px, desde, hasta, corte, pedido, reglas_est)
    principal = int(reglas_est["principal"])
    p, ret_p = _calcular(fechas, px, desde, hasta, corte, principal, reglas_est)
    salida = {**base, "principal_anios": principal,
              "historicos": {str(k): v for k, v in historicos.items()}}
    if p["estado"] != "ok":
        return salida
    direccion = p["direccion"]
    a_favor = p["subidas"] if direccion != "bajista" else p["bajadas"]
    salida.update(direccion=direccion, anios_a_favor=a_favor, anios_total=p["anios"], media=p["media"],
                  anios_usados=sorted(ret_p))
    if direccion is None:
        salida["estado"] = "neutral"
        return salida
    signo = 1 if direccion == "alcista" else -1

    # Robustez: mover las fechas unos días
    robustez, fallos = [], 0
    for d in reglas_est["desplazamientos"]:
        r, _ = _calcular(fechas, px, desde + timedelta(days=d), hasta + timedelta(days=d), corte, principal, reglas_est)
        if r["estado"] != "ok":
            robustez.append({"dias": d, "funciona": False, "motivo": "sin_datos"})
            fallos += 1
            continue
        favor = r["subidas"] if signo > 0 else r["bajadas"]
        funciona = bool(r["media"] * signo > 0 and favor / r["anios"] >= reglas_est["min_acierto_robustez"])
        fallos += not funciona
        robustez.append({"dias": d, "anios_a_favor": favor, "anios_total": r["anios"],
                         "media": r["media"], "funciona": funciona})
    salida["robustez"] = robustez

    # Contradicción entre históricos
    contrarios = [k for k, v in historicos.items()
                  if v["estado"] == "ok" and v["direccion"] not in (None, direccion)]
    # Ventana corta que empieza el mismo día
    sub = None
    dias_sub = reglas_est.get("subventana_dias")
    if dias_sub and (hasta - desde).days > dias_sub:
        sub, _ = _calcular(fechas, px, desde, desde + timedelta(days=int(dias_sub)), corte, principal, reglas_est)
        salida["subventana"] = {"hasta": str(desde + timedelta(days=int(dias_sub))),
                                **{k: sub[k] for k in ("direccion", "subidas", "bajadas", "anios", "media", "estado")}}

    if fallos > reglas_est["fallos_permitidos"]:
        salida["estado"] = "fragil"
    elif contrarios and reglas_est.get("contradiccion_anula", True):
        salida.update(estado="contradictoria", historicos_en_contra=contrarios)
    elif sub is not None and sub["estado"] == "ok" and sub["direccion"] not in (None, direccion):
        salida["estado"] = "anulada"
    else:
        salida.update(estado="valida", vota=True)
    return salida
