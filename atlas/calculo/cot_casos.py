"""¿Ha funcionado antes ese mismo extremo? Casos históricos por grupo, ventana y horizonte.

Definiciones
  CASO     primer informe en el que el índice de un grupo entra en un extremo en una
           ventana (el informe anterior tenía índice y no estaba en ese extremo). Mientras
           el extremo persiste no nacen casos nuevos. Tras un hueco de informes o un
           índice no calculable no se sabe si ya estaba en el extremo: no nace un caso.
  ENTRADA  primer cierre con fecha POSTERIOR al día de publicación del informe.
  OBJETIVO entrada + horizonte (días de calendario).
  SALIDA   último cierre con fecha <= objetivo. Si queda lejos del objetivo (hueco de
           precios), el caso se descarta: no mide ese horizonte.
  RETORNO  salida/entrada - 1, con el signo de la dirección esperada
           (Commercials a favor, minoristas a la contra): > 0 = acierto.
  SIN SOLAPES  dentro de un mismo grupo/ventana/extremo/horizonte, un caso que empieza
           antes de que termine el anterior se descarta.

Una estadística SOLO es evidencia si pasa los tres filtros de reglas_sesgo.yaml
(mínimo de casos, mínimo de acierto y movimiento medio a favor) y no está caducada.

Sin look-ahead: con fecha de corte C solo cuentan los casos CONFIRMADOS antes de C: ya existe
un cierre con fecha >= objetivo y anterior a C
(con los datos de ese día el caso ya había terminado).
"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd

from .cot_indice import clasificar, direccion_lectura

GRUPOS_CON_CASOS = ("commercials", "minoristas")
COLUMNAS = ["grupo", "ventana", "extremo", "signo", "fecha_informe", "publicado", "indice", "horizonte",
            "fecha_entrada", "fecha_objetivo", "fecha_confirmacion", "fecha_salida", "retorno", "solapado"]


def _estados(indices: np.ndarray, reglas_cot: dict) -> list[str | None]:
    return [clasificar(v, reglas_cot) for v in indices]


def _es_inicio(i: int, estados: list, indices: np.ndarray, fechas: list[date], hueco_max: int) -> bool:
    """¿El informe i inicia un extremo nuevo (y se sabe con certeza)?"""
    if estados[i] is None or i == 0:
        return False
    if (fechas[i] - fechas[i - 1]).days > hueco_max:
        return False          # hueco de informes: no se sabe si ya estaba en extremo
    if not np.isfinite(indices[i - 1]):
        return False          # sin índice previo: tampoco se sabe
    return estados[i - 1] != estados[i]


def _es_candidato(i: int, estados: list, indices: np.ndarray, fechas: list[date], reglas_casos: dict) -> bool:
    """¿El informe i puede originar un caso (o una señal)?

    casos.nace = entrada       solo el informe que ENTRA en el extremo (valor por defecto)
    casos.nace = cada_informe  cualquier informe en extremo; como los casos no se solapan, en un
                               extremo largo nace uno nuevo cada vez que termina el horizonte del
                               anterior (la señal «se renueva» mientras el extremo dura)
    """
    if reglas_casos.get("nace", "entrada") == "cada_informe":
        return estados[i] is not None
    return _es_inicio(i, estados, indices, fechas, reglas_casos["hueco_max_dias"])


def dias_de_calendario(horizonte: int, reglas_casos: dict) -> int:
    """Duración del horizonte en días de calendario (para la caducidad)."""
    if reglas_casos.get("unidad_horizonte", "dias") == "sesiones":
        return int(np.ceil(horizonte * 7 / 5))
    return int(horizonte)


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
        return pd.DataFrame(columns=COLUMNAS)
    espera, tolerancia = int(rk["max_espera_entrada_dias"]), int(rk["tolerancia_salida_dias"])
    en_sesiones = rk.get("unidad_horizonte", "dias") == "sesiones"
    for grupo in GRUPOS_CON_CASOS:
        for ventana in rc["ventanas"]:
            indices = tabla[f"{grupo}|{ventana}"].to_numpy(dtype=float)
            estados = _estados(indices, rc)
            ultima_salida: dict[tuple, np.datetime64] = {}
            for i in range(len(estados)):
                if not _es_candidato(i, estados, indices, fechas_inf, rk):
                    continue
                extremo = estados[i]
                signo = direccion_lectura(grupo, extremo, rc)
                if signo == 0:
                    continue
                pub = np.datetime64(publicados[i], "D")
                e = int(np.searchsorted(fechas_px, pub, side="right"))
                if e >= len(px) or (fechas_px[e] - pub).astype(int) > espera:
                    continue
                for horizonte, dias in rk["horizontes"].items():
                    if en_sesiones:
                        # horizonte en SESIONES: la salida es el cierre `dias` sesiones después
                        s = c = e + int(dias)
                        if s >= len(px):
                            continue      # el horizonte aún no ha terminado: caso incompleto
                        objetivo = fechas_px[s]
                        if (objetivo - fechas_px[e]).astype(int) > dias_de_calendario(dias, rk) + 7 + tolerancia:
                            continue      # hueco de precios: esas sesiones abarcan demasiado calendario
                    else:
                        objetivo = fechas_px[e] + np.timedelta64(int(dias), "D")
                        c = int(np.searchsorted(fechas_px, objetivo, side="left"))
                        if c >= len(px):
                            continue      # el horizonte aún no ha terminado: caso incompleto
                        s = int(np.searchsorted(fechas_px, objetivo, side="right")) - 1
                        if s <= e or (objetivo - fechas_px[s]).astype(int) > tolerancia:
                            continue      # hueco de precios: no mide el horizonte
                    clave = (extremo, horizonte)
                    solapado = clave in ultima_salida and fechas_px[e] <= ultima_salida[clave]
                    if not solapado:
                        ultima_salida[clave] = objetivo
                    filas.append({
                        "grupo": grupo, "ventana": ventana, "extremo": extremo, "signo": signo,
                        "fecha_informe": fechas_inf[i], "publicado": publicados[i],
                        "indice": float(indices[i]), "horizonte": horizonte,
                        "fecha_entrada": fechas_px[e].astype(object), "fecha_objetivo": objetivo.astype(object),
                        "fecha_confirmacion": fechas_px[c].astype(object),
                        "fecha_salida": fechas_px[s].astype(object),
                        "retorno": float((px[s] / px[e] - 1.0) * signo), "solapado": bool(solapado),
                    })
    return pd.DataFrame(filas, columns=COLUMNAS)


def inicio_ventana_casos(corte: date, reglas_casos: dict) -> date | None:
    """Primer día de la ventana de casos (`casos.anios_historia` años antes del corte), o None = todo.

    Bernd cuenta los casos de «los últimos 15 años» (decisión de Dan, ronda 4). La ventana se mide
    desde la fecha de corte real, así que se mueve con `--fecha` y en el backtest.
    """
    anios = reglas_casos.get("anios_historia")
    if not anios:
        return None
    try:
        return corte.replace(year=corte.year - int(anios))
    except ValueError:                      # 29 de febrero
        return corte.replace(year=corte.year - int(anios), day=28)


def estadistica(casos: pd.DataFrame, grupo: str, ventana: str, extremo: str, horizonte: str,
                corte: date, reglas: dict, desde: date | None = None) -> dict:
    """Nº de casos, % de acierto y movimiento medio conocidos en la fecha de corte, y si pasan los filtros.

    Con `desde`, solo cuentan los casos nacidos (informe publicado) ese día o después.
    """
    rk = reglas["casos"]
    if casos.empty:
        sel = casos
    elif desde is None:
        sel = casos[(casos["grupo"] == grupo) & (casos["ventana"] == ventana) & (casos["extremo"] == extremo)
                    & (casos["horizonte"] == horizonte) & ~casos["solapado"] & (casos["fecha_confirmacion"] < corte)]
    else:
        # Ventana de N años: los solapes se vuelven a decidir DENTRO de la ventana. Un caso nacido
        # dentro no se pierde por solaparse con otro nacido antes de la ventana (ese ya no cuenta).
        # Misma regla que construir_casos: un caso se solapa si entra antes del objetivo del anterior.
        todos = casos[(casos["grupo"] == grupo) & (casos["ventana"] == ventana) & (casos["extremo"] == extremo)
                      & (casos["horizonte"] == horizonte) & (casos["publicado"] >= desde)
                      & (casos["fecha_confirmacion"] < corte)].sort_values("fecha_entrada")
        quedan, fin = [], None
        for pos, (entrada, objetivo) in enumerate(zip(todos["fecha_entrada"].tolist(), todos["fecha_objetivo"].tolist())):
            if fin is None or entrada > fin:
                quedan.append(pos)
                fin = objetivo
        sel = todos.iloc[quedan]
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
        motivos.append(f"acierto_menor_de_{int(round(rk['min_acierto'] * 100))}")
    if rk.get("media_a_favor", True) and not media > 0:
        motivos.append("movimiento_medio_en_contra")
    return {"casos": n, "aciertos": int((r > 0).sum()), "acierto": round(acierto, 4),
            "mov_medio": round(media, 5), "valida": not motivos, "motivo": ",".join(motivos) or None}


def senales_actuales(tabla: pd.DataFrame, casos: pd.DataFrame, corte: date, reglas: dict,
                     corte_datos: date | None = None) -> list[dict]:
    """Para cada grupo y ventana que AHORA está en extremo: su estadística por horizonte.

    `tabla` debe contener solo los informes ya publicados en la fecha de corte.
    `corte_datos` (por defecto, el corte): hasta cuándo se conocen los precios con que se miden
    los casos; es anterior al corte si el proveedor publica con retraso. La caducidad usa el corte.

    Fecha de la señal (para la caducidad), con la misma regla «sin solapes» que la muestra
    histórica: se recorren las entradas en ese extremo por orden; una entrada que llega antes
    de que termine el horizonte de la señal vigente NO es una señal nueva. Así, salir del
    extremo una semana y volver a entrar no reinicia el reloj.

    Cada elemento lleva: valida (pasa los filtros), caducada (el horizonte ya pasó desde que
    nació la señal) y cuenta (valida, no caducada y con inicio conocido).
    """
    rc, rk = reglas["cot"], reglas["casos"]
    if tabla.empty:
        return []
    inicio_casos = inicio_ventana_casos(corte, rk)     # con `casos.anios_historia`: últimos N años
    fechas_inf = tabla["fecha_informe"].tolist()
    publicados = tabla["fecha_publicacion"].tolist()
    hueco = int(rk["hueco_max_dias"])
    salida = []
    ult = len(tabla) - 1
    for grupo in GRUPOS_CON_CASOS:
        for ventana in rc["ventanas"]:
            indices = tabla[f"{grupo}|{ventana}"].to_numpy(dtype=float)
            extremo = clasificar(indices[ult], rc)
            if extremo is None:
                continue
            signo = direccion_lectura(grupo, extremo, rc)
            if signo == 0:
                continue                  # este grupo no da dirección (reglas: lectura = ninguna)
            estados = _estados(indices, rc)
            # inicio del extremo actual: se retrocede mientras siga en el mismo extremo sin huecos
            inicio = ult
            while inicio > 0 and (fechas_inf[inicio] - fechas_inf[inicio - 1]).days <= hueco \
                    and estados[inicio - 1] == extremo:
                inicio -= 1
            cada_informe = rk.get("nace", "entrada") == "cada_informe"
            inicio_incierto = (not cada_informe) and not _es_inicio(inicio, estados, indices, fechas_inf, hueco)
            entradas = [i for i in range(ult + 1)
                        if estados[i] == extremo and _es_candidato(i, estados, indices, fechas_inf, rk)]
            for horizonte, dias in rk["horizontes"].items():
                duracion = dias_de_calendario(int(dias), rk)
                referencia = None
                for i in entradas:        # misma lógica «sin solapes» que en la muestra histórica
                    if referencia is None or publicados[i] > publicados[referencia] + timedelta(days=duracion):
                        referencia = i
                if referencia is None:
                    referencia = inicio
                if cada_informe:
                    referencia = ult      # la señal se renueva con cada informe que sigue en extremo
                desde = publicados[referencia]
                est = estadistica(casos, grupo, ventana, extremo, horizonte, corte_datos or corte, reglas,
                                  desde=inicio_casos)
                vence = desde + timedelta(days=duracion)
                caducada = bool(rk.get("caducidad", True) and corte > vence)
                motivo = est["motivo"]
                if inicio_incierto:
                    motivo = ",".join(x for x in (motivo, "inicio_incierto") if x)
                salida.append({
                    "grupo": grupo, "ventana": ventana, "extremo": extremo,
                    "indice": round(float(indices[ult]), 1),
                    "direccion": "alcista" if signo > 0 else "bajista",
                    "senal_desde": str(desde), "informe_inicio": str(fechas_inf[inicio]),
                    "inicio_incierto": inicio_incierto,
                    "reentrada": referencia != inicio,
                    "semanas_en_extremo": ult - inicio + 1,
                    "horizonte": horizonte, "vence": str(vence),
                    **({"casos_desde": str(inicio_casos)} if inicio_casos else {}),
                    **est,
                    "motivo": motivo,
                    "caducada": caducada,
                    "cuenta": bool(est["valida"] and not caducada and not inicio_incierto),
                })
    return salida
