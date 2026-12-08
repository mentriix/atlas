"""Sesgo final (Paso 1): combina COT, estacionalidad y valoración según reglas_sesgo.yaml.

Flujo
  1. `cargar_datos(activo)` lee la caché una vez (COT, precios, referencias) y construye el
     histórico de índices y de casos.
  2. `calcular(datos, corte)` da el sesgo tal como se habría visto en ese instante:
       - COT:  informes publicados <= corte
       - precios: barras con fecha < fecha de corte
       - casos: solo los que ya habían terminado
     Si falta un dato o está atrasado, el factor queda en "sin_datos" y no vota. Nada se inventa.

El resultado es un diccionario pequeño listo para volcar a JSON.

Dos modos (ronda 4, decisión de Dan):
  futuros  los 42 futuros del catálogo: COT + estacionalidad + valoración
  sin_cot  acciones, cripto... de universo.yaml: estacionalidad + valoración, sin COT. Hay sesgo
           solo si las dos coinciden (`sesgo_sin_cot`); la estacionalidad nunca decide sola.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

from .calculo import divergencias, estacional, valoracion
from .calculo.ciclo import ciclo_electoral
from .calculo.cot_casos import construir_casos, senales_actuales
from .calculo.cot_indice import lectura_actual, tabla_indices
from .config import Activo, Catalogo, cargar_catalogo, cargar_reglas, referencia_reglas
from .datos import cot as datos_cot
from .datos import precios as datos_precios
from .datos.publicaciones import cota_revision, informe_de_la_semana, publicacion

NUEVA_YORK = ZoneInfo("America/New_York")
NOMBRE = {1: "ALCISTA", -1: "BAJISTA", 0: "NEUTRAL"}
SIGNO = {"alcista": 1, "bajista": -1}
CONTRARIO = {"alcista": "bajista", "bajista": "alcista", "ALCISTA": "BAJISTA", "BAJISTA": "ALCISTA"}
SIN_AJUSTE = "futuro_continuo_sin_ajuste_de_roll"


@dataclass
class DatosActivo:
    activo: Activo
    cot: pd.DataFrame | None          # histórico completo
    tabla: pd.DataFrame | None        # índices históricos
    casos: pd.DataFrame | None        # casos históricos con resultado
    ohlc: pd.DataFrame | None         # serie `precio` (futuro)
    cierres: pd.DataFrame | None      # serie para estacionalidad y casos
    referencias: dict                 # {clave: {nombre, datos, activo_propio}}
    calidad_precio: str | None = None
    calidad_cierres: str | None = None


_CACHE_REFERENCIAS: dict[str, dict] = {}


def cargar_referencias(catalogo: Catalogo) -> dict:
    clave = str(id(catalogo))
    if clave not in _CACHE_REFERENCIAS:
        _CACHE_REFERENCIAS[clave] = {
            k: {"nombre": v.get("nombre", k), "activo_propio": v.get("activo_propio"),
                "fuente": v["serie"].clave, "retraso_dias": v["serie"].retraso_dias,
                "retraso_habiles": v["serie"].retraso_habiles,
                "datos": datos_precios.cargar(v["serie"], catalogo)}
            for k, v in catalogo.referencias_valoracion.items()}
    return _CACHE_REFERENCIAS[clave]


def cargar_datos(activo: Activo, catalogo: Catalogo | None = None, reglas: dict | None = None) -> DatosActivo:
    catalogo = catalogo or cargar_catalogo()
    reglas = reglas or cargar_reglas()
    cot = datos_cot.cargar(activo) if activo.modo == "futuros" else None      # sin COT: ni se busca
    ohlc = datos_precios.cargar(activo.precio, catalogo)
    cierres = datos_precios.cargar(activo.serie_cierres, catalogo) if activo.referencia else ohlc
    tabla = casos = None
    if cot is not None and not cot.empty:
        tabla = tabla_indices(cot, reglas["cot"])
        if cierres is not None and not cierres.empty:
            casos = construir_casos(tabla, cierres, reglas)
    return DatosActivo(activo, cot, tabla, casos, ohlc, cierres, cargar_referencias(catalogo),
                       calidad_precio=datos_precios.calidad(activo.precio)["calidad"],
                       calidad_cierres=datos_precios.calidad(activo.serie_cierres)["calidad"])


def instante_de_corte(fecha: str | date | None) -> tuple[datetime, date]:
    """(instante UTC para el COT, fecha para los precios).

    Con --fecha X: solo lo publicado ANTES de X (X a las 00:00 UTC) y barras con fecha < X.
    Sin fecha: ahora mismo; para los precios, la fecha de hoy en Nueva York.
    """
    if fecha is None:
        ahora = datetime.now(timezone.utc)
        return ahora, ahora.astimezone(NUEVA_YORK).date()
    d = date.fromisoformat(fecha) if isinstance(fecha, str) else fecha
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc), d


def informe_esperado(corte_dt: datetime) -> date | None:
    """Fecha del último informe que el calendario de la CFTC da por publicado en `corte_dt`.

    Normalmente un martes; el lunes si el martes es festivo federal o si la CFTC lo fechó en
    lunes (`publicaciones.informe_de_la_semana`). No tiene en cuenta las correcciones
    posteriores de la CFTC: un informe corregido cuenta como publicado en su fecha original,
    aunque ATLAS no lo use hasta la corrección (ver `_factor_cot`).
    """
    d = corte_dt.date()
    for _ in range(120):
        if d.weekday() == 1:
            informe = informe_de_la_semana(d)
            if publicacion(informe)[1] <= corte_dt:
                return informe
        d -= timedelta(days=1)
    return None


# ----------------------------------------------------------------------------- factores
def _factor_cot(datos: DatosActivo, corte_dt: datetime, corte: date, reglas: dict) -> dict:
    nada = {"direccion": None, "vota": False, "reforzado": False, "casos": []}
    if datos.cot is None or datos.tabla is None:
        return {**nada, "estado": "sin_datos", "motivo": "cot_no_descargado"}
    visible = datos_cot.a_fecha(datos.cot, corte_dt)
    if visible.empty:
        return {**nada, "estado": "sin_datos", "motivo": "sin_informes_publicados"}
    lectura = lectura_actual(visible, reglas["cot"])
    salida = {**nada, "lectura": lectura}
    esperado = informe_esperado(corte_dt)
    margen = timedelta(days=int(reglas["frescura"]["tolerancia_informe_dias"]))
    if esperado is not None and visible["fecha_informe"].iloc[-1] < esperado - margen:
        atrasado = {**salida, "estado": "sin_datos", "motivo": "cot_atrasado", "informe_esperado": str(esperado)}
        correccion = cota_revision(esperado, str(datos.activo.cftc))
        if correccion is not None and correccion > corte_dt:
            # el informe se publicó, pero la CFTC lo corrigió después y el dato original no se
            # conserva: en esta fecha no se puede saber qué decía (solo ocurre con --fecha)
            atrasado["detalle"] = "informe_corregido_despues_por_la_cftc"
        return atrasado
    tabla = datos.tabla[datos.tabla["disponible_utc"] <= pd.Timestamp(corte_dt)].reset_index(drop=True)
    if datos.casos is None:
        return {**salida, "estado": "sin_datos", "motivo": "sin_precios_para_medir_casos"}
    if _atrasado(datos.cierres, corte, reglas["frescura"]["max_dias_sin_cierres"]):
        return {**salida, "estado": "sin_datos", "motivo": "cierres_atrasados"}
    # los precios con que se miden los casos pueden publicarse con retraso (FRED)
    corte_datos = datos.activo.serie_cierres.corte_de_datos(corte)
    senales = senales_actuales(tabla, datos.casos, corte, reglas, corte_datos=corte_datos)
    if reglas["sesgo"].get("cot_exige_commercials") and not any(s["cuenta"] and s["grupo"] == "commercials"
                                                                   for s in senales):
        # Variante (apagada por defecto) [Bernd B1: se sigue a los Commercials y se va contra el retail]:
        # sin ninguna estadística de Commercials que cuente, las de minoristas no sostienen el sesgo.
        # Si Commercials cuenta, todo sigue igual (refuerzo y conflicto incluidos).
        for s in senales:
            if s["cuenta"]:
                s.update(cuenta=False, motivo=",".join(x for x in (s.get("motivo"), "sin_commercials") if x))
    cuentan = [s for s in senales if s["cuenta"]]
    direcciones = {s["direccion"] for s in cuentan}
    salida["casos"] = senales
    if not senales:
        salida["estado"] = "sin_extremo"
    elif not cuentan:
        salida["estado"] = "sin_evidencia_valida"
    elif len(direcciones) > 1:
        salida["estado"] = "conflicto"
    else:
        salida.update(estado="con_evidencia", direccion=direcciones.pop(), vota=True,
                      reforzado=len({s["grupo"] for s in cuentan}) > 1)
    return salida


def _atrasado(serie: pd.DataFrame | None, corte: date, max_dias: int) -> bool:
    if serie is None or serie.empty:
        return True
    previas = serie[serie["fecha"] < corte]
    return previas.empty or (corte - previas["fecha"].iloc[-1]).days > int(max_dias)


def factor_estacional(datos: DatosActivo, corte: date, reglas: dict,
                      desde: date | None = None, hasta: date | None = None) -> dict:
    """Estacionalidad tal como la usa el sesgo: con control de frescura y de ajuste de roll."""
    desde = desde or corte
    hasta = hasta or desde + timedelta(days=int(reglas["estacionalidad"]["ventana_dias"]))
    base = {"desde": str(desde), "hasta": str(hasta), "estado": "sin_datos", "direccion": None, "vota": False}
    if datos.cierres is None or datos.cierres.empty:
        return base
    if _atrasado(datos.cierres, corte, reglas["frescura"]["max_dias_sin_cierres"]):
        return {**base, "motivo": "cierres_atrasados"}
    r = estacional.analizar(datos.cierres, desde, hasta, corte, reglas["estacionalidad"])
    if (r.get("vota") and datos.calidad_cierres == SIN_AJUSTE
            and not reglas["estacionalidad"].get("vota_sin_ajuste_de_roll", False)):
        r.update(estado="sin_ajuste_de_roll", vota=False)
    return r


def perfil_de(activo: Activo, reglas: dict) -> dict | None:
    """Perfil de índices de Bernd si está activo y el activo es de sus grupos (solo futuros)."""
    perfil = reglas.get("perfil_indices")
    if perfil and perfil["activo"] and activo.modo == "futuros" and activo.grupo in perfil["grupos"]:
        return perfil
    return None


def estacional_con_menos_anios(datos: DatosActivo, corte: date, reglas: dict,
                               desde: date | None = None, hasta: date | None = None) -> dict | None:
    """Variante de `sesgo_sin_cot.estacionalidad_con_menos_anios` (apagada por defecto): si la serie no
    tiene los años que pide la estacionalidad normal (15), se calcula con los que tiene, siempre que sean
    al menos `min_anios`, exigiendo TODOS esos años y la misma robustez. Se marca `menor_robustez`.
    Devuelve None si la variante no aplica (apagada, o la estacionalidad normal ya tiene datos).
    """
    variante = (reglas.get("sesgo_sin_cot") or {}).get("estacionalidad_con_menos_anios") or {}
    if not variante.get("activo") or datos.cierres is None or datos.cierres.empty:
        return None
    re = reglas["estacionalidad"]
    desde = desde or corte
    hasta = hasta or desde + timedelta(days=int(re["ventana_dias"]))
    primera = datos.cierres["fecha"].min()
    disponibles = [a for a in estacional.anios_terminados(desde, hasta, corte, int(re["principal"]))
                   if estacional._con_anio(desde, a) >= primera]
    k = len(disponibles)
    base = {"desde": str(desde), "hasta": str(hasta), "estado": "sin_datos", "direccion": None, "vota": False,
            "menor_robustez": True, "anios_disponibles": k}
    if k < int(variante["min_anios"]):
        return {**base, "motivo": f"solo {k} años de historia (la variante pide al menos {variante['min_anios']})"}
    reglas_k = {**re, "historicos": [k], "principal": k, "min_anios": {k: k}}
    r = estacional.analizar(datos.cierres, desde, hasta, corte, reglas_k)
    return {**r, "menor_robustez": True, "anios_disponibles": k}


def _factor_valoracion(datos: DatosActivo, corte: date, reglas: dict, perfil: dict | None = None) -> dict:
    if perfil:
        # índices: periodo propio y decide la primera referencia disponible de la lista (bonos, tipos)
        reglas = {**reglas, "valoracion": {**reglas["valoracion"], "periodo_roc": perfil["valoracion"]["periodo_roc"],
                                           "decide_por": list(perfil["valoracion"]["referencias"])}}
    desconocidas = set(reglas["valoracion"]["referencias"]) - set(datos.referencias)
    if desconocidas:
        from .config import ReglasNoValidas
        raise ReglasNoValidas(f"reglas_sesgo.yaml: `valoracion.referencias` nombra referencias que no están en el "
                              f"catálogo: {sorted(desconocidas)} (existen: {sorted(datos.referencias)})")
    return valoracion.analizar(datos.activo.id, datos.ohlc, datos.referencias, corte, reglas["valoracion"],
                               max_dias_sin_precio=int(reglas["frescura"]["max_dias_sin_precio"]))


# ----------------------------------------------------------------------------- textos de evidencia
def _evidencias_cot(casos: list[dict]) -> list[tuple[int, dict]]:
    """Una evidencia por grupo y ventana, con sus horizontes válidos y vigentes."""
    grupos: dict[tuple, list] = {}
    for s in casos:
        if s["cuenta"]:
            grupos.setdefault((s["grupo"], s["ventana"]), []).append(s)
    salida = []
    for (grupo, ventana), lista in grupos.items():
        s0 = lista[0]
        quien = {"commercials": "Commercials", "minoristas": "Minoristas"}[grupo]
        detalle = "; ".join(f"a {s['horizonte']}: {s['casos']} casos, {s['acierto'] * 100:.0f} % de acierto, "
                            f"{s['mov_medio'] * 100:+.2f} % de media (vence el {s['vence']})" for s in lista)
        salida.append((SIGNO[s0["direccion"]], {
            "factor": "cot", "direccion": s0["direccion"],
            "texto": f"{quien} en extremo {s0['extremo']} en {ventana} (índice {s0['indice']}, "
                     f"señal del {min(s['senal_desde'] for s in lista)}) -> {detalle}"}))
    return salida


def _texto_estacional(e: dict) -> str:
    return (f"Estacionalidad {e['direccion']} del {e['desde']} al {e['hasta']}: "
            f"{e['anios_a_favor']} de {e['anios_total']} años, media {e['media'] * 100:+.2f} %")


def _texto_valoracion(v: dict) -> str:
    lado = "infravalorado_frente_a" if v["estado"] == "infravalorado" else "sobrevalorado_frente_a"
    partes = [f"{k} ({v['componentes'][k]['valor']:+.0f})" for k in v[lado]]
    return f"Valoración: {v['estado']} frente a " + ", ".join(partes)


# ----------------------------------------------------------------------------- combinación
COT_NO_APLICA = {"estado": "no_aplica", "direccion": None, "vota": False, "reforzado": False, "casos": []}


def combinar_sin_cot(est: dict, val: dict, grupo: str, reglas: dict) -> dict:
    """Modo sin_cot: sesgo solo si estacionalidad y valoración votan y coinciden (`sesgo_sin_cot`).

    Respaldo: el equipo opera acciones y ETF con estacionalidad y valoración alineadas (manual de
    NEO, 2.1.4; confirmación de Dan del 2-nov-2026) y la estacionalidad nunca decide sola [Bernd B5,
    B13]. Fuerza con la misma escala que los futuros, con tope `fuerza_maxima`. El sesgo bajista sigue
    las mismas reglas que en futuros (`sesgo.bajista`, `sesgo.solo_alcista`).
    """
    if "sesgo_sin_cot" not in reglas:
        from .config import ReglasNoValidas
        raise ReglasNoValidas("reglas_sesgo.yaml: falta el bloque `sesgo_sin_cot`, necesario para activos sin COT")
    rsc, rs = reglas["sesgo_sin_cot"], reglas["sesgo"]
    factores = {}
    if val.get("vota"):
        factores["valoracion"] = (SIGNO[val["direccion"]], rsc["pesos"]["valoracion"])
    if est.get("vota"):
        factores["estacionalidad"] = (SIGNO[est["direccion"]], rsc["pesos"]["estacionalidad"])
    puntuacion = sum(s * p for s, p in factores.values())
    signo, motivo = 0, None
    if not factores:
        motivo = "sin_cot_sin_evidencia"
    elif len(factores) == 1:
        motivo = "sin_cot_solo_estacionalidad" if "estacionalidad" in factores else "sin_cot_solo_valoracion"
    elif factores["valoracion"][0] != factores["estacionalidad"][0]:
        motivo = "sin_cot_estacionalidad_y_valoracion_se_contradicen"
    elif puntuacion == 0 or abs(puntuacion) < rs["minimo_para_sesgo"]:
        motivo = "puntuacion_insuficiente"
    else:
        signo = 1 if puntuacion > 0 else -1
    sin_restriccion = NOMBRE[signo]
    if signo < 0 and grupo in rs.get("solo_alcista", []):
        signo, motivo = 0, "el_metodo_no_vende_indices_en_corto"
    elif signo < 0 and not rs["bajista"]["permitido"]:
        signo, motivo = 0, "sesgo_bajista_desactivado"
    elif signo < 0 and abs(puntuacion) < rs["bajista"]["minimo_para_sesgo"]:
        signo, motivo = 0, "bajista_exige_mas_evidencia"
    fuerza = None
    if signo:
        niveles = ("debil", "moderado", "fuerte")
        fuerza = "debil"
        for nombre in ("fuerte", "moderado", "debil"):
            if abs(puntuacion) >= rs["fuerza"][nombre]:
                fuerza = nombre
                break
        tope = rsc["fuerza_maxima"]
        if niveles.index(fuerza) > niveles.index(tope):
            fuerza = tope
    referencia = signo or (1 if puntuacion > 0 else -1 if puntuacion < 0 else 0)
    todas = []
    if est.get("vota"):
        todas.append((SIGNO[est["direccion"]], {"factor": "estacionalidad", "direccion": est["direccion"],
                                                "texto": _texto_estacional(est)}))
    if val.get("vota"):
        todas.append((SIGNO[val["direccion"]], {"factor": "valoracion", "direccion": val["direccion"],
                                                "texto": _texto_valoracion(val)}))
    avisos = [rsc["aviso"]]
    if est.get("menor_robustez"):
        avisos.append(f"Estacionalidad con solo {est.get('anios_disponibles')} años (variante "
                      f"`estacionalidad_con_menos_anios`): menor robustez")
    if est.get("estado") in ("fragil", "contradictoria", "anulada"):
        avisos.append(f"Estacionalidad {est.get('direccion')} {est['estado']}: se ignora")
    if val.get("estado") == "conflicto":
        avisos.append("Valoración en conflicto entre referencias: no vota")
    for nombre, f in (("estacionalidad", est), ("valoración", val)):
        if f.get("estado") == "sin_datos":
            razon = f.get("motivo") or ("menos años de historia de los que pide `estacionalidad.min_anios`"
                                        if f is est else None)
            avisos.append(f"Sin datos de {nombre}: no vota" + (f" ({razon})" if razon else ""))
    return {"sesgo": NOMBRE[signo], "fuerza": fuerza, "puntuacion": puntuacion, "motivo_neutral": motivo,
            "sesgo_sin_restriccion": sin_restriccion,
            "evidencias_respecto_a": {1: "alcista", -1: "bajista", 0: None}[referencia],
            "factores": {n: {"direccion": "alcista" if s > 0 else "bajista", "puntos": s * p}
                         for n, (s, p) in factores.items()},
            "evidencias_a_favor": [e for s, e in todas if referencia and s == referencia],
            "evidencias_en_contra": [e for s, e in todas if referencia and s != referencia],
            "evidencias_sin_clasificar": [e for s, e in todas if not referencia], "avisos": avisos}


def combinar(cot: dict, est: dict, val: dict, div: dict, grupo: str, reglas: dict,
             perfil: dict | None = None, ciclo: dict | None = None) -> dict:
    """Aplica reglas_sesgo.yaml -> sesgo, fuerza, puntuación y evidencias.

    Con `perfil` (perfil de índices de Bernd): el ancla es la valoración, la estacionalidad (y el
    ciclo electoral, si vota) suma, y el COT es solo un aviso: ni ancla ni resta.
    """
    rs = reglas["sesgo"]
    if perfil:
        rs = {**rs, "pesos": {"cot": 0, "cot_refuerzo": 0, **perfil["pesos"]}, "anclas": list(perfil["anclas"]),
              "estacionalidad_puede_restar": perfil["estacionalidad_puede_restar"],
              "cot_contra_valoracion_neutral": False}
    pesos = rs["pesos"]
    factores = {}        # nombre -> (signo, puntos)
    if cot.get("vota") and not perfil:
        puntos = pesos["cot"] + (pesos.get("cot_refuerzo", 0) if cot.get("reforzado") else 0)
        factores["cot"] = (SIGNO[cot["direccion"]], puntos)
    if val.get("vota"):
        factores["valoracion"] = (SIGNO[val["direccion"]], pesos["valoracion"])
    if est.get("vota"):
        factores["estacionalidad"] = (SIGNO[est["direccion"]], pesos["estacionalidad"])
    if perfil and ciclo and ciclo["vota"] and ciclo["direccion"] and pesos.get("ciclo_electoral"):
        factores["ciclo_electoral"] = (SIGNO[ciclo["direccion"]], pesos["ciclo_electoral"])
    peso_div = reglas["divergencias"].get("peso", 0)
    vigentes = [t for t in ("alcista", "bajista") if (div.get(t) or {}).get("estado") == "vigente"]
    if peso_div and len(vigentes) == 1 and not perfil:   # dos a la vez se anulan; en índices el COT no vota
        factores["divergencia"] = (SIGNO[vigentes[0]], peso_div)

    anclas = {n: factores[n][0] for n in rs["anclas"] if n in factores}
    # [regla] una estacionalidad (o un ciclo electoral) contraria a las anclas puede restar o no
    for nombre in ("estacionalidad", "ciclo_electoral"):
        if (nombre in factores and anclas and not rs.get("estacionalidad_puede_restar", True)
                and factores[nombre][0] not in anclas.values()):
            factores[nombre] = (factores[nombre][0], 0)
    puntuacion = sum(s * p for s, p in factores.values())
    motivo = None
    cot_contra_valoracion = ("cot" in factores and "valoracion" in factores
                             and factores["cot"][0] != factores["valoracion"][0])
    if not anclas:
        # ningún factor que pueda sostener un sesgo ha votado
        if perfil:
            signo, motivo = 0, ("indices_sin_dato_de_valoracion" if val.get("estado") == "sin_datos"
                                else "indices_sin_valoracion_a_favor")
        elif not factores:
            signo, motivo = 0, "sin_evidencia"
        elif set(factores) == {"estacionalidad"}:
            signo, motivo = 0, "la_estacionalidad_nunca_decide_sola"
        else:
            signo, motivo = 0, ("sin_evidencia_cot" if list(rs["anclas"]) == ["cot"] else "sin_ancla")
    elif cot_contra_valoracion and rs["cot_contra_valoracion_neutral"]:
        signo, motivo = 0, "cot_y_valoracion_se_contradicen"
    elif puntuacion == 0 or abs(puntuacion) < rs["minimo_para_sesgo"]:
        signo, motivo = 0, "puntuacion_insuficiente"
    else:
        signo = 1 if puntuacion > 0 else -1
        if signo not in anclas.values():
            signo, motivo = 0, "la_estacionalidad_nunca_decide_sola"
    sin_restriccion = NOMBRE[signo]
    if signo < 0 and grupo in rs.get("solo_alcista", []):
        signo, motivo = 0, "el_metodo_no_vende_indices_en_corto"
    elif signo < 0 and not rs["bajista"]["permitido"]:
        signo, motivo = 0, "sesgo_bajista_desactivado"
    elif signo < 0 and abs(puntuacion) < rs["bajista"]["minimo_para_sesgo"]:
        signo, motivo = 0, "bajista_exige_mas_evidencia"

    fuerza = None
    if signo:
        fuerza = "debil"
        for nombre in ("fuerte", "moderado", "debil"):
            if abs(puntuacion) >= rs["fuerza"][nombre]:
                fuerza = nombre
                break

    # Evidencias: a favor / en contra respecto al sesgo; si es NEUTRAL, respecto a la dirección
    # que marcan la puntuación o las anclas. Sin ninguna dirección clara no se clasifican.
    referencia = signo or (1 if puntuacion > 0 else -1 if puntuacion < 0 else 0)
    if not referencia and len(set(anclas.values())) == 1:
        referencia = next(iter(anclas.values()))
    todas = [] if perfil else list(_evidencias_cot(cot.get("casos", [])))
    if "ciclo_electoral" in factores:
        v = ciclo["ventanas_activas"]
        todas.append((SIGNO[ciclo["direccion"]], {"factor": "ciclo_electoral", "direccion": ciclo["direccion"],
                                                  "texto": f"Ciclo electoral ({ciclo['fase']} {ciclo['anio']}): "
                                                           + "; ".join(x["nombre"] for x in v)}))
    if est.get("vota"):
        todas.append((SIGNO[est["direccion"]], {"factor": "estacionalidad", "direccion": est["direccion"],
                                                "texto": _texto_estacional(est)}))
    if val.get("vota"):
        todas.append((SIGNO[val["direccion"]], {"factor": "valoracion", "direccion": val["direccion"],
                                                "texto": _texto_valoracion(val)}))
    if "divergencia" in factores:
        d = div[vigentes[0]]
        todas.append((SIGNO[vigentes[0]], {"factor": "divergencia", "direccion": vigentes[0],
                                           "texto": f"Divergencia {vigentes[0]} de los fondos entre el "
                                                    f"{d['giro_1']['fecha']} y el {d['giro_2']['fecha']}"}))
    a_favor = [e for s, e in todas if referencia and s == referencia]
    en_contra = [e for s, e in todas if referencia and s != referencia]
    sin_clasificar = [e for s, e in todas if not referencia]

    # Avisos: lo que conviene saber pero no puntúa
    avisos = []
    if perfil:
        n_cot = sum(1 for c in cot.get("casos", []) if c["cuenta"])
        lectura_cot = cot.get("direccion") or cot.get("estado")
        avisos.append(f"Perfil de índices: el COT es solo un aviso (COT {lectura_cot}, {n_cot} estadísticas válidas); "
                      f"decide la valoración frente a {val.get('decide') or '/'.join(perfil['valoracion']['referencias'])}")
        if ciclo and ciclo["ventanas_activas"] and "ciclo_electoral" not in factores:
            avisos.append(f"Ciclo electoral ({ciclo['fase']} {ciclo['anio']}), solo informativo: "
                          + "; ".join(f"{x['nombre']} ({x['direccion']})" for x in ciclo["ventanas_activas"]))
    for tipo in vigentes:
        d = div[tipo]
        if "divergencia" in factores:
            continue
        contra = referencia and SIGNO[tipo] != referencia
        avisos.append(f"Divergencia {tipo} de los fondos entre el {d['giro_1']['fecha']} y el {d['giro_2']['fecha']}"
                      + (" (en contra del sesgo: es un aviso, no cancela)" if contra else ""))
    if cot.get("estado") == "conflicto" and not perfil:
        avisos.append("COT en conflicto: hay estadísticas válidas en las dos direcciones; el COT no vota")
    con_evidencia = {(c["grupo"], c["extremo"]) for c in cot.get("casos", []) if c["cuenta"]}
    descartes: dict[tuple, list] = {}
    for s in cot.get("casos", []):
        if not s["cuenta"] and (s["grupo"], s["extremo"]) not in con_evidencia:
            descartes.setdefault((s["grupo"], s["extremo"], s["direccion"]), []).append(s)
    if any("sin_commercials" in (c.get("motivo") or "") for c in cot.get("casos", [])) and not perfil:
        avisos.append("Minoristas en extremo con estadística válida, pero sin Commercials: con `cot_exige_commercials` "
                      "el retail solo no sostiene el sesgo")
    for (g, ext, direc), lista in ({} if perfil else descartes).items():
        caducadas = sum(1 for c in lista if c["caducada"])
        avisos.append(f"{g.capitalize()} en extremo {ext} ({direc}) en {len({c['ventana'] for c in lista})} ventana(s), "
                      f"pero ninguna estadística pasa los filtros o sigue vigente"
                      + (f" ({caducadas} caducadas)" if caducadas else "") + ": no cuenta")
    if est.get("estado") in ("fragil", "contradictoria", "anulada"):
        avisos.append(f"Estacionalidad {est.get('direccion')} {est['estado']}: se ignora")
    if est.get("estado") == "sin_ajuste_de_roll":
        avisos.append("Estacionalidad calculada sobre un futuro continuo sin ajuste de roll: no vota")
    if val.get("estado") == "conflicto":
        avisos.append("Valoración en conflicto entre referencias: no vota")
    explicacion = {"cot_no_descargado": "ejecuta `atlas actualizar`",
                   "cot_atrasado": "falta el último informe publicado; ejecuta `atlas actualizar`",
                   "precios_atrasados": "precios atrasados respecto a la fecha de corte; ejecuta `atlas actualizar`",
                   "cierres_atrasados": "precios atrasados respecto a la fecha de corte; ejecuta `atlas actualizar`"}
    for nombre, f in ((("COT", cot),) if not perfil else ()) + (("estacionalidad", est), ("valoración", val)):
        if f.get("estado") == "sin_datos":
            extra = explicacion.get(f.get("motivo"))
            if f.get("detalle") == "informe_corregido_despues_por_la_cftc":
                extra = ("el informe de esa semana lo corrigió después la CFTC y el dato que se publicó "
                         "entonces no se conserva")
            avisos.append(f"Sin datos de {nombre}: no vota" + (f" ({extra})" if extra else ""))

    return {"sesgo": NOMBRE[signo], "fuerza": fuerza, "puntuacion": puntuacion, "motivo_neutral": motivo,
            "sesgo_sin_restriccion": sin_restriccion,
            "evidencias_respecto_a": {1: "alcista", -1: "bajista", 0: None}[referencia],
            "factores": {n: {"direccion": "alcista" if s > 0 else "bajista", "puntos": s * p}
                         for n, (s, p) in factores.items()},
            "evidencias_a_favor": a_favor, "evidencias_en_contra": en_contra,
            "evidencias_sin_clasificar": sin_clasificar, "avisos": avisos}


# ----------------------------------------------------------------------------- salida
def _resumen_cot(cot: dict) -> dict:
    """Versión compacta del COT para el JSON."""
    if "lectura" not in cot:
        return {"estado": cot["estado"], "motivo": cot.get("motivo")}
    lec = cot["lectura"]
    grupos = {}
    for nombre, g in lec["grupos"].items():
        grupos[nombre] = {
            "neto": g["neto"], "cambio_neto": g["cambio_neto"], "lectura": g["lectura"],
            "indices": {w: v["indice"] for w, v in g["ventanas"].items()},
            "extremos": {w: v["extremo"] for w, v in g["ventanas"].items() if v["extremo"]},
            "ventanas_en_extremo": g["ventanas_en_extremo"],
        }
    claves = ("grupo", "ventana", "extremo", "direccion", "senal_desde", "semanas_en_extremo",
              "horizonte", "vence", "casos", "acierto", "mov_medio", "valida", "caducada", "cuenta", "motivo")
    salida = {"estado": cot["estado"], "direccion": cot["direccion"], "reforzado": cot["reforzado"],
              "informe": lec["informe"], "publicado": lec["publicado"],
              "origen_publicacion": lec["origen_publicacion"], "grupos": grupos,
              "casos": [{k: s.get(k) for k in claves} for s in cot["casos"]]}
    for k in ("motivo", "detalle", "informe_esperado"):
        if cot.get(k):
            salida[k] = cot[k]
    return salida


def _resumen_estacional(est: dict) -> dict:
    salida = dict(est)
    anios = salida.pop("anios_usados", None)
    if anios:
        salida["anios_usados"] = f"{anios[0]}-{anios[-1]}"
    return salida


def _invertir_salida(salida: dict, solicitado: str, id_futuro: str) -> None:
    """Da la vuelta a todo lo que expresa dirección para un par que va al revés que el futuro."""
    salida["sesgo_del_futuro"] = salida["sesgo"]
    salida["puntuacion_del_futuro"] = salida["puntuacion"]
    salida["sesgo"] = CONTRARIO.get(salida["sesgo"], salida["sesgo"])
    salida["puntuacion"] = -salida["puntuacion"]
    if "sesgo_sin_restriccion" in salida:
        salida["sesgo_sin_restriccion"] = CONTRARIO.get(salida["sesgo_sin_restriccion"], salida["sesgo_sin_restriccion"])
    if salida.get("evidencias_respecto_a"):
        salida["evidencias_respecto_a"] = CONTRARIO[salida["evidencias_respecto_a"]]
    salida["factores"] = {n: {"direccion": CONTRARIO[f["direccion"]], "puntos": -f["puntos"]}
                          for n, f in salida["factores"].items()}
    for lista in ("evidencias_a_favor", "evidencias_en_contra", "evidencias_sin_clasificar"):
        salida[lista] = [{**e, "direccion": CONTRARIO[e["direccion"]],
                          "texto": f"[sobre el futuro {id_futuro}] {e['texto']}"} for e in salida[lista]]
    salida["par_invertido"] = (
        f"{solicitado} va al revés que el futuro {id_futuro}. Ya están invertidos para {solicitado}: sesgo, "
        f"puntuación, factores y la dirección de cada evidencia. Los textos de las evidencias, los avisos y los "
        f"bloques cot, estacionalidad, valoracion y divergencia_fondos describen el FUTURO {id_futuro}.")


def calcular(datos: DatosActivo, fecha: str | date | None = None, reglas: dict | None = None,
             solicitado: str | None = None, invertido: bool = False,
             desde: date | None = None, hasta: date | None = None) -> dict:
    """Sesgo del activo en la fecha indicada (o ahora)."""
    reglas = reglas or cargar_reglas()
    corte_dt, corte = instante_de_corte(fecha)
    a = datos.activo
    sin_cot = a.modo == "sin_cot"
    perfil = perfil_de(a, reglas)
    cot = dict(COT_NO_APLICA) if sin_cot else _factor_cot(datos, corte_dt, corte, reglas)
    est = factor_estacional(datos, corte, reglas, desde, hasta)
    if sin_cot and est.get("estado") == "sin_datos" and not est.get("motivo"):
        est = estacional_con_menos_anios(datos, corte, reglas, desde, hasta) or est
    val = _factor_valoracion(datos, corte, reglas, perfil)
    ciclo = ciclo_electoral(corte, perfil["ciclo_electoral"]) if perfil else None
    visible = datos_cot.a_fecha(datos.cot, corte_dt) if datos.cot is not None else None
    if sin_cot:
        div = {"estado": "no_aplica", "alcista": None, "bajista": None}
    elif _atrasado(datos.ohlc, corte, reglas["frescura"]["max_dias_sin_precio"]) or cot.get("motivo") == "cot_atrasado":
        div = {"estado": "sin_datos", "alcista": None, "bajista": None}
    else:
        div = divergencias.analizar(datos.ohlc, visible, corte, reglas["divergencias"])
        if datos.calidad_precio and datos.calidad_precio.startswith("futuro") and datos.calidad_precio != SIN_AJUSTE:
            # los precios de los giros están en términos del contrato actual, no son los de un gráfico sin ajustar
            div["precios_retroajustados_por_roll"] = True
    comb = (combinar_sin_cot(est, val, a.grupo, reglas) if sin_cot
            else combinar(cot, est, val, div, a.grupo, reglas, perfil=perfil, ciclo=ciclo))

    ohlc = datos.ohlc[datos.ohlc["fecha"] < corte] if datos.ohlc is not None else None
    # si el proveedor de los cierres publica con retraso, solo cuentan los que ya se conocían
    cierres = (datos.cierres[datos.cierres["fecha"] < a.serie_cierres.corte_de_datos(corte)]
               if datos.cierres is not None else None)
    salida = {
        "activo": a.id, "nombre": a.nombre, "grupo": a.grupo, "modo": a.modo,
        "solicitado": solicitado or a.id,
        "fecha_corte": str(corte), "es_historico": fecha is not None,
        "sesgo": comb["sesgo"], "fuerza": comb["fuerza"], "puntuacion": comb["puntuacion"],
        "motivo_neutral": comb["motivo_neutral"],
        "factores": comb["factores"],
        "evidencias_respecto_a": comb["evidencias_respecto_a"],
        "evidencias_a_favor": comb["evidencias_a_favor"],
        "evidencias_en_contra": comb["evidencias_en_contra"],
        "evidencias_sin_clasificar": comb["evidencias_sin_clasificar"],
        "avisos": comb["avisos"],
        "datos": {
            "cot_informe": cot.get("lectura", {}).get("informe"),
            "cot_publicado": cot.get("lectura", {}).get("publicado"),
            "precio_hasta": str(ohlc["fecha"].iloc[-1]) if ohlc is not None and not ohlc.empty else None,
            "precio_fuente": a.precio.clave,
            "calidad_precio": datos.calidad_precio,
            "cierres_hasta": str(cierres["fecha"].iloc[-1]) if cierres is not None and not cierres.empty else None,
            "cierres_fuente": a.serie_cierres.clave,
            "calidad_cierres": datos.calidad_cierres,
        },
        "cot": _resumen_cot(cot),
        "divergencia_fondos": div,
        "estacionalidad": _resumen_estacional(est),
        "valoracion": val,
        "reglas": referencia_reglas(reglas),
    }
    if salida["reglas"]["estado"] == "cambiadas_sin_subir_version":
        salida["avisos"].insert(0, f"REGLAS MODIFICADAS sin subir la versión: este resultado NO corresponde a las "
                                   f"reglas {reglas.get('version')} registradas (ver `atlas reglas`)")
    if datos.calidad_cierres == datos_precios.CALIDAD_PARCIAL:
        salida["avisos"].append(
            "Precios de futuros con ajuste de roll solo parcial: la estadística de casos COT y la "
            "estacionalidad pueden incluir saltos de cambio de contrato (sesgo al alza en épocas de contango)")
    if comb["sesgo_sin_restriccion"] != comb["sesgo"]:
        salida["sesgo_sin_restriccion"] = comb["sesgo_sin_restriccion"]
    if sin_cot:
        salida["cot"] = "no_aplica"
        salida["divergencia_fondos"] = "no_aplica"
    if perfil:
        salida["perfil"] = {"nombre": "indices", "ancla": "valoracion", "cot": "aviso",
                            "valoracion_decide_por": list(perfil["valoracion"]["referencias"]),
                            "valoracion_decide": val.get("decide"),
                            "periodo_roc": perfil["valoracion"]["periodo_roc"]}
        salida["ciclo_electoral"] = ciclo
    if a.nota:
        salida["nota_activo"] = a.nota
    if invertido:
        _invertir_salida(salida, solicitado or a.id, a.id)
    return salida


def sesgo_de(nombre: str, fecha: str | None = None, **kw) -> dict:
    """Atajo: clasifica el nombre (catálogo o universo.yaml), carga los datos y calcula."""
    from .universo import cargar_universo, clasificar
    catalogo, reglas = cargar_catalogo(), cargar_reglas()
    universo = cargar_universo()
    clas = clasificar(nombre, catalogo, universo)
    if clas["modo"] == "futuros":
        activo = catalogo.por_id(clas["referencia"])
        r = calcular(cargar_datos(activo, catalogo, reglas), fecha, reglas, solicitado=nombre.upper(),
                     invertido=clas["invertido"], **kw)
    elif clas["modo"] == "cruce" and clas["estado"] == "confirmado":
        r = calcular_cruce(universo.buscar(clas["simbolo"]), fecha, reglas, catalogo, solicitado=nombre.upper())
    elif clas["estado"] != "confirmado":
        corte_dt, corte = instante_de_corte(fecha)
        return {"activo": clas["simbolo"], "solicitado": nombre.upper(), "modo": clas["modo"], "clasificacion": clas,
                "fecha_corte": str(corte), "es_historico": fecha is not None, "estado": "sin_datos",
                "motivo": "pendiente_de_confirmar", "sesgo": "NEUTRAL", "fuerza": None, "puntuacion": 0,
                "motivo_neutral": "pendiente_de_confirmar", "factores": {}, "cot": "no_aplica", "datos": {},
                "avisos": [f"{clas['simbolo']} está pendiente de confirmar en universo.yaml: no se calcula. {clas.get('nota', '')}".strip()],
                "reglas": referencia_reglas(reglas)}
    else:
        entrada = universo.buscar(clas["simbolo"])
        r = calcular(cargar_datos(entrada.activo(), catalogo, reglas), fecha, reglas, solicitado=nombre.upper(), **kw)
    r["clasificacion"] = {k: v for k, v in clas.items() if k != "solicitado"}   # `solicitado` ya va arriba
    return r


def calcular_cruce(entrada, fecha, reglas: dict, catalogo: Catalogo, solicitado: str | None = None) -> dict:
    """Cruce de divisas sin futuro (AUDJPY, EURJPY): sesgo a partir de los futuros de sus dos patas.

    Regla (`sesgo_cruce`; manual de NEO 2.1.4: «se leen los COT de las dos divisas y la zona en el
    cruce»): hay sesgo solo si las dos patas tienen sesgo y en direcciones CONTRARIAS. Base alcista y
    cotizada bajista = cruce ALCISTA; al revés, BAJISTA. Si una pata es neutral o las dos van en la
    misma dirección: NEUTRAL con motivo. Fuerza: la de la pata más débil.
    """
    if "sesgo_cruce" not in reglas:
        from .config import ReglasNoValidas
        raise ReglasNoValidas("reglas_sesgo.yaml: falta el bloque `sesgo_cruce`, necesario para los cruces")
    base_id, cot_id = entrada.patas
    patas = {}
    for lado, id_ in (("base", base_id), ("cotizada", cot_id)):
        r = calcular(cargar_datos(catalogo.por_id(id_), catalogo, reglas), fecha, reglas)
        patas[lado] = {"futuro": id_, "sesgo": r["sesgo"], "fuerza": r["fuerza"], "puntuacion": r["puntuacion"],
                       "motivo_neutral": r["motivo_neutral"],
                       "sin_datos": (r["cot"].get("estado") == "sin_datos" if isinstance(r["cot"], dict) else False)
                                    or r["datos"]["precio_hasta"] is None,
                       "cot_estadisticas_validas": sum(1 for c in _casos_cot(r) if c["cuenta"]),
                       "cot_informe": r["datos"]["cot_informe"], "precio_hasta": r["datos"]["precio_hasta"],
                       "avisos": r["avisos"]}
        corte_txt = r["fecha_corte"]
    b, c = patas["base"]["sesgo"], patas["cotizada"]["sesgo"]
    signo, motivo = 0, None
    sin_datos = [patas[l]["futuro"] for l in patas if patas[l]["sin_datos"]]
    if sin_datos:
        motivo = "cruce_pata_sin_datos"          # un dato que falta no se rellena: el cruce no se calcula
    elif b == "NEUTRAL" or c == "NEUTRAL":
        motivo = "cruce_una_pata_neutral" if b != c else "cruce_las_dos_patas_neutrales"
    elif b == c:
        motivo = "cruce_las_dos_patas_en_la_misma_direccion"
    else:
        signo = 1 if b == "ALCISTA" else -1
    niveles = ("debil", "moderado", "fuerte")
    fuerza = min((patas[l]["fuerza"] for l in patas), key=niveles.index) if signo else None
    puntuacion = signo * min(abs(patas["base"]["puntuacion"]), abs(patas["cotizada"]["puntuacion"])) if signo else 0
    avisos = [f"Cruce: {entrada.simbolo} = futuro {base_id} {b.lower()} y futuro {cot_id} {c.lower()} "
              f"(hace falta que vayan en direcciones contrarias)"]
    if sin_datos:
        avisos.insert(0, f"Sin datos de {', '.join(sin_datos)}: el cruce no se calcula")
    return {"activo": entrada.simbolo, "nombre": entrada.nombre, "grupo": entrada.grupo, "modo": "cruce",
            **({"estado": "sin_datos"} if sin_datos else {}),
            "solicitado": solicitado or entrada.simbolo, "fecha_corte": corte_txt, "es_historico": fecha is not None,
            "sesgo": NOMBRE[signo], "fuerza": fuerza, "puntuacion": puntuacion, "motivo_neutral": motivo,
            "factores": {f"pata_{l}": {"futuro": patas[l]["futuro"], "sesgo": patas[l]["sesgo"]} for l in patas},
            "patas": patas, "cot": "ver_patas", "avisos": avisos,
            "datos": {"cot_informe": min(filter(None, (p["cot_informe"] for p in patas.values())), default=None),
                      "cot_publicado": None,
                      "precio_hasta": min(filter(None, (p["precio_hasta"] for p in patas.values())), default=None),
                      "cierres_hasta": None},
            "reglas": referencia_reglas(reglas)}


def fila_cruce(r: dict) -> dict:
    """Fila de `atlas escanear` para un cruce."""
    p = r["patas"]
    return {"activo": r["activo"], "nombre": r["nombre"], "grupo": r["grupo"], "modo": "cruce",
            "clasificacion": {"modo": "cruce", "referencia": None, "patas": [p["base"]["futuro"], p["cotizada"]["futuro"]]},
            "cot_estadisticas_validas": p["base"]["cot_estadisticas_validas"] + p["cotizada"]["cot_estadisticas_validas"],
            "cot": "ver_patas",
            "evidencias": [f"Pata {l} {p[l]['futuro']}: {p[l]['sesgo']}" + (f" {p[l]['fuerza']}" if p[l]["fuerza"] else "")
                           for l in ("base", "cotizada")],
            "estacionalidad": "-", "valoracion": "-",
            "sesgo": r["sesgo"], "puntuacion": r["puntuacion"], "fuerza": r["fuerza"], "motivo_neutral": r["motivo_neutral"],
            "avisos": len(r["avisos"]), "cot_informe": r["datos"]["cot_informe"], "precio_hasta": r["datos"]["precio_hasta"]}


def _casos_cot(r: dict) -> list[dict]:
    return r["cot"].get("casos", []) if isinstance(r.get("cot"), dict) else []


def evidencias_cortas(r: dict) -> list[str]:
    """Las evidencias que cuentan, en una línea cada una (para la tabla de `atlas escanear`)."""
    salida = []
    grupos: dict[tuple, list] = {}
    for c in _casos_cot(r):
        if c["cuenta"]:
            grupos.setdefault((c["grupo"], c["ventana"], c["extremo"], c["direccion"]), []).append(c)
    for (grupo, ventana, extremo, direccion), lista in grupos.items():
        detalle = ", ".join(f"{c['horizonte']} {c['acierto'] * 100:.0f} % de {c['casos']}" for c in lista)
        salida.append(f"COT {direccion}: {grupo} {ventana} en extremo {extremo} ({detalle})")
    est = r["estacionalidad"]
    if est.get("vota"):
        salida.append(f"Estacionalidad {est['direccion']}: {est['anios_a_favor']} de {est['anios_total']} años")
    val = r["valoracion"]
    if val.get("vota"):
        lado = "infravalorado_frente_a" if val["estado"] == "infravalorado" else "sobrevalorado_frente_a"
        salida.append(f"Valoración {val['direccion']}: {val['estado']} frente a {', '.join(val[lado])}")
    return salida


def fila_resumen(r: dict) -> dict:
    """Una línea por activo para `atlas escanear`.

    Primero lo que sostiene el sesgo (estadísticas COT válidas y evidencias) y después la
    etiqueta. La fuerza va al final a propósito: el backtest no respalda que «fuerte» acierte
    más que «moderado» (docs/INFORME_CAMBIOS_v2.md).
    """
    cot = r["cot"]
    cuentan = [c for c in _casos_cot(r) if c["cuenta"]]
    return {
        "activo": r["activo"], "nombre": r["nombre"], "grupo": r["grupo"], "modo": r.get("modo", "futuros"),
        "clasificacion": {"modo": r.get("modo", "futuros"),
                          "referencia": r["activo"] if r.get("modo", "futuros") == "futuros" else None,
                          "serie": (r.get("datos") or {}).get("cierres_fuente")},
        "cot_estadisticas_validas": len(cuentan),
        "cot": cot if isinstance(cot, str) else cot.get("direccion") or cot.get("estado"),
        "evidencias": evidencias_cortas(r),
        "estacionalidad": (r["estacionalidad"].get("direccion") or "-") + " / " + r["estacionalidad"]["estado"]
                          + (f" (menor robustez: {r['estacionalidad'].get('anios_disponibles')} años)"
                             if r["estacionalidad"].get("menor_robustez") else ""),
        "valoracion": r["valoracion"]["estado"],
        "sesgo": r["sesgo"], "puntuacion": r["puntuacion"], "fuerza": r["fuerza"],
        "motivo_neutral": r["motivo_neutral"],
        "avisos": len(r["avisos"]),
        "cot_informe": r["datos"]["cot_informe"], "precio_hasta": r["datos"]["precio_hasta"],
    }


RESUMEN_MAX_BYTES = 1000


def _bytes_json(obj) -> int:
    """Tamaño tal como lo escribe el CLI en una tubería: compacto y con los acentos escapados."""
    import json
    return len(json.dumps(obj, ensure_ascii=True, separators=(",", ":"), default=str))


def resumen(r: dict, max_bytes: int = RESUMEN_MAX_BYTES) -> dict:
    """Versión mínima del sesgo (menos de 1 KB): lo justo para decidir si mirar el activo.

    Lleva activo, sesgo, fuerza, puntuación, qué factores votan, cuántas estadísticas COT
    cuentan, los avisos y las fechas de los datos. Si no cabe, se recortan los avisos (primero
    su texto, después los últimos) y `avisos_total` dice cuántos había.
    """
    salida = {"activo": r["activo"]}
    if r.get("solicitado") and r["solicitado"] != r["activo"]:
        salida["solicitado"] = str(r["solicitado"])[:24]
    if r.get("modo", "futuros") != "futuros":
        salida["modo"] = r["modo"]               # en futuros no se escribe, para no cambiar su resumen
    salida.update(fecha_corte=r["fecha_corte"], sesgo=r["sesgo"], fuerza=r["fuerza"], puntuacion=r["puntuacion"])
    if r.get("motivo_neutral"):
        salida["motivo_neutral"] = r["motivo_neutral"]
    if "sesgo_del_futuro" in r:
        salida["sesgo_del_futuro"] = r["sesgo_del_futuro"]
    # en un cruce, cada «factor» es una pata: futuro y su sesgo
    salida["factores"] = {n: f.get("direccion") or f"{f.get('futuro')} {f.get('sesgo')}" for n, f in r["factores"].items()}
    salida["cot_estadisticas_validas"] = sum(1 for c in _casos_cot(r) if c["cuenta"])
    salida["datos"] = {k: (r.get("datos") or {}).get(k) for k in ("cot_informe", "cot_publicado", "precio_hasta", "cierres_hasta")}
    salida["reglas"] = str(r["reglas"]["version"])[:32]
    salida["reglas_sha"] = str(r["reglas"].get("sha256") or "")[:8]     # delata un cambio sin subir la versión
    if r["reglas"].get("estado") not in (None, "registrada", "version_antigua"):
        salida["reglas_estado"] = r["reglas"]["estado"]
    avisos = list(r["avisos"])
    salida["avisos_total"] = len(avisos)
    salida["avisos"] = avisos
    largo = 160
    while _bytes_json(salida) >= max_bytes and largo > 40:       # 1.º: acortar el texto de cada aviso
        largo -= 20
        salida["avisos"] = [a if len(a) <= largo else a[:largo - 1].rstrip() + "…" for a in avisos]
    while _bytes_json(salida) >= max_bytes and salida["avisos"]:  # 2.º: quitar los últimos
        salida["avisos"] = salida["avisos"][:-1]
    if _bytes_json(salida) >= max_bytes:                          # 3.º: quedarse con lo imprescindible
        # (inalcanzable con datos reales). Lo que cambia el significado del sesgo no se tira nunca:
        # el nombre pedido y el sesgo del futuro en un par invertido, y el estado de las reglas.
        salida = {k: salida[k] for k in ("activo", "solicitado", "modo", "fecha_corte", "sesgo", "fuerza", "puntuacion",
                                         "motivo_neutral", "sesgo_del_futuro", "datos", "reglas", "reglas_sha",
                                         "reglas_estado", "avisos_total") if k in salida}
        salida["recortado"] = True
    return salida
