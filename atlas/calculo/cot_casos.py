"""¿Ha funcionado antes ese mismo extremo? Casos históricos por grupo, ventana y horizonte.

Definiciones
  CASO     primer informe en el que el índice de un grupo entra en un extremo en una
           ventana (el informe anterior no estaba en ese extremo, o hubo un hueco de
           informes). Mientras el extremo persiste no nacen casos nuevos.
  ENTRADA  primer cierre con fecha POSTERIOR al día de publicación del informe.
  SALIDA   último cierre con fecha <= entrada + horizonte (días de calendario).
  RETORNO  salida/entrada - 1, con el signo de la dirección esperada
           (Commercials a favor, minoristas a la contra): > 0 = acierto.
  SIN SOLAPES  dentro de un mismo grupo/ventana/extremo/horizonte, un caso que empieza
           antes de que termine el anterior se descarta.

Una estadística SOLO es evidencia si pasa los tres filtros de reglas_sesgo.yaml
(mínimo de casos, mínimo de acierto y movimiento medio a favor) y no está caducada.

Sin look-ahead: con fecha de corte C solo cuentan los casos cuya salida es anterior a C.
"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd

from .cot_indice import clasificar, direccion_lectura

GRUPOS_CON_CASOS = ("commercials", "minoristas")
MAX_ESPERA_ENTRADA = 10   # días máximos entre publicación y primer cierre (si no, hueco de precios)


def _estados(indices: np.ndarray, reglas_cot: dict) -> list[str | None]:
    return [clasificar(v, reglas_cot) for v in indices]


def _es_inicio(i: int, estados: list, indices: np.ndarray, fechas: list[date], hueco_max: int) -> bool:
    """¿El informe i inicia un extremo nuevo?"""
    if estados[i] is None or i == 0:
        return False
    if (fechas[i] - fechas[i - 1]).days > hueco_max:
        return True
    if not np.isfinite(indices[i - 1]):
        return False          # no se sabe si ya estaba en extremo: no se cuenta
    return estados[i - 1] != estados[i]


def construir_casos(tabla: pd.DataFrame, cierres: pd.DataFrame, reglas: dict) -> pd.DataFrame:
    """Todos los casos históricos con su resultado, para todos los grupos, ventanas y horizontes.

    tabla    salida de cot_indice.tabla_indices (histórico completo)
    cierres  DataFrame con columnas fecha y cierre (ordenado por fecha)
    """
    rc, rk = reglas["cot"], reglas["casos"]
    fechas_px = np.array(cierres["fecha"].tolist(), dtype="datetime64[D]")
    px = cierres["cierre"].to_numpy(dtype=float)
    fechas_inf = tabla["fecha_informe"].tolist()
    publicados = tabla["fecha_publicacion"].tolist()
    filas = []
    if len(px) == 0:
        return _vacio()
    ultima_px = fechas_px[-1]
    for grupo in GRUPOS_CON_CASOS:
        for ventana in rc["ventanas"]:
            indices = tabla[f"{grupo}|{ventana}"].to_numpy(dtype=float)
            estados = _estados(indices, rc)
            ultima_salida: dict[tuple, np.datetime64] = {}
            for i in range(len(estados)):
                if not _es_inicio(i, estados, indices, fechas_inf, rk["hueco_max_dias"]):
                    continue
                extremo = estados[i]
                signo = direccion_lectura(grupo, extremo, rc)
                if signo == 0:
                    continue
                pub = np.datetime64(publicados[i], "D")
                e = int(np.searchsorted(fechas_px, pub, side="right"))
                if e >= len(px) or (fechas_px[e] - pub).astype(int) > MAX_ESPERA_ENTRADA:
                    continue
                for horizonte, dias in rk["horizontes"].items():
                    objetivo = fechas_px[e] + np.timedelta64(int(dias), "D")
                    if ultima_px < objetivo:
                        continue          # el horizonte aún no ha terminado: caso incompleto
                    s = int(np.searchsorted(fechas_px, objetivo, side="right")) - 1
                    if s <= e:
                        continue
                    clave = (extremo, horizonte)
                    solapado = clave in ultima_salida and fechas_px[e] <= ultima_salida[clave]
                    if not solapado:
                        ultima_salida[clave] = fechas_px[s]
                    filas.append({
                        "grupo": grupo, "ventana": ventana, "extremo": extremo, "signo": signo,
                        "fecha_informe": fechas_inf[i], "publicado": publicados[i],
                        "indice": float(indices[i]), "horizonte": horizonte,
                        "fecha_entrada": fechas_px[e].astype(object), "fecha_salida": fechas_px[s].astype(object),
                        "retorno": float((px[s] / px[e] - 1.0) * signo), "solapado": bool(solapado),
                    })
    return pd.DataFrame(filas) if filas else _vacio()


def _vacio() -> pd.DataFrame:
    return pd.DataFrame(columns=["grupo", "ventana", "extremo", "signo", "fecha_informe", "publicado", "indice",
                                 "horizonte", "fecha_entrada", "fecha_salida", "retorno", "solapado"])


def estadistica(casos: pd.DataFrame, grupo: str, ventana: str, extremo: str, horizonte: str,
                corte: date, reglas: dict) -> dict:
    """Nº de casos, % de acierto y movimiento medio conocidos en la fecha de corte, y si pasan los filtros."""
    rk = reglas["casos"]
    if casos.empty:
        sel = casos
    else:
        sel = casos[(casos["grupo"] == grupo) & (casos["ventana"] == ventana) & (casos["extremo"] == extremo)
                    & (casos["horizonte"] == horizonte) & ~casos["solapado"] & (casos["fecha_salida"] < corte)]
    n = int(len(sel))
    if n == 0:
        return {"casos": 0, "acierto": None, "mov_medio": None, "valida": False, "motivo": "sin_casos"}
    r = sel["retorno"].to_numpy(dtype=float)
    acierto = float((r > 0).mean())
    media = float(r.mean())
    motivos = []
    if n < rk["min_casos"]:
        motivos.append(f"menos_de_{rk['min_casos']}_casos")
    if acierto < rk["min_acierto"]:
        motivos.append(f"acierto_menor_de_{int(rk['min_acierto'] * 100)}")
    if rk.get("media_a_favor", True) and not media > 0:
        motivos.append("movimiento_medio_en_contra")
    return {"casos": n, "aciertos": int((r > 0).sum()), "acierto": round(acierto, 4),
            "mov_medio": round(media, 5), "valida": not motivos, "motivo": ",".join(motivos) or None}


def senales_actuales(tabla: pd.DataFrame, casos: pd.DataFrame, corte: date, reglas: dict) -> list[dict]:
    """Para cada grupo y ventana que AHORA está en extremo: su estadística por horizonte.

    `tabla` debe contener solo los informes ya publicados en la fecha de corte.
    Cada elemento lleva: valida (pasa los filtros), caducada (el horizonte ya pasó desde
    que nació la señal) y cuenta (valida y no caducada).
    """
    rc, rk = reglas["cot"], reglas["casos"]
    if tabla.empty:
        return []
    fechas_inf = tabla["fecha_informe"].tolist()
    publicados = tabla["fecha_publicacion"].tolist()
    salida = []
    ult = len(tabla) - 1
    for grupo in GRUPOS_CON_CASOS:
        for ventana in rc["ventanas"]:
            indices = tabla[f"{grupo}|{ventana}"].to_numpy(dtype=float)
            extremo = clasificar(indices[ult], rc)
            if extremo is None:
                continue
            # inicio del extremo actual: se retrocede mientras siga en el mismo extremo sin huecos
            inicio, inicio_incierto = ult, False
            while inicio > 0:
                if (fechas_inf[inicio] - fechas_inf[inicio - 1]).days > rk["hueco_max_dias"]:
                    break
                previo = indices[inicio - 1]
                if not np.isfinite(previo):
                    inicio_incierto = True
                    break
                if clasificar(previo, rc) != extremo:
                    break
                inicio -= 1
            if inicio == 0:
                inicio_incierto = True
            desde = publicados[inicio]
            signo = direccion_lectura(grupo, extremo, rc)
            for horizonte, dias in rk["horizontes"].items():
                est = estadistica(casos, grupo, ventana, extremo, horizonte, corte, reglas)
                vence = desde + timedelta(days=int(dias))
                caducada = bool(rk.get("caducidad", True) and corte > vence)
                salida.append({
                    "grupo": grupo, "ventana": ventana, "extremo": extremo,
                    "indice": round(float(indices[ult]), 1),
                    "direccion": "alcista" if signo > 0 else "bajista",
                    "senal_desde": str(desde), "informe_inicio": str(fechas_inf[inicio]),
                    "inicio_incierto": inicio_incierto,
                    "semanas_en_extremo": ult - inicio + 1,
                    "horizonte": horizonte, "vence": str(vence),
                    **est,
                    "caducada": caducada,
                    "cuenta": bool(est["valida"] and not caducada),
                })
    return salida
