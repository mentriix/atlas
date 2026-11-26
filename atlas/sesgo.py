"""Sesgo final (Paso 1): combina COT, estacionalidad y valoración según reglas_sesgo.yaml.

Flujo
  1. `cargar_datos(activo)` lee la caché una vez (COT, precios, referencias) y construye el
     histórico de índices y de casos.
  2. `calcular(datos, corte)` da el sesgo tal como se habría visto en ese instante:
       - COT:  informes publicados <= corte
       - precios: barras con fecha < fecha de corte
       - casos: solo los que ya habían terminado
     Si falta un dato, el factor queda en "sin_datos" y no vota. Nada se inventa.

El resultado es un diccionario pequeño (pocos KB) listo para volcar a JSON.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

from .calculo import divergencias, estacional, valoracion
from .calculo.cot_casos import construir_casos, senales_actuales
from .calculo.cot_indice import lectura_actual, tabla_indices
from .config import Activo, Catalogo, cargar_catalogo, cargar_reglas
from .datos import cot as datos_cot
from .datos import precios as datos_precios

NUEVA_YORK = ZoneInfo("America/New_York")
NOMBRE = {1: "ALCISTA", -1: "BAJISTA", 0: "NEUTRAL"}
SIGNO = {"alcista": 1, "bajista": -1}


@dataclass
class DatosActivo:
    activo: Activo
    cot: pd.DataFrame | None          # histórico completo
    tabla: pd.DataFrame | None        # índices históricos
    casos: pd.DataFrame | None        # casos históricos con resultado
    ohlc: pd.DataFrame | None         # serie `precio` (futuro)
    cierres: pd.DataFrame | None      # serie para estacionalidad y casos
    referencias: dict                 # {clave: {nombre, datos, activo_propio}}


_CACHE_REFERENCIAS: dict[str, dict] = {}


def cargar_referencias(catalogo: Catalogo) -> dict:
    clave = str(id(catalogo))
    if clave not in _CACHE_REFERENCIAS:
        _CACHE_REFERENCIAS[clave] = {
            k: {"nombre": v.get("nombre", k), "activo_propio": v.get("activo_propio"),
                "fuente": v["serie"].clave, "datos": datos_precios.cargar(v["serie"], catalogo)}
            for k, v in catalogo.referencias_valoracion.items()}
    return _CACHE_REFERENCIAS[clave]


def cargar_datos(activo: Activo, catalogo: Catalogo | None = None, reglas: dict | None = None) -> DatosActivo:
    catalogo = catalogo or cargar_catalogo()
    reglas = reglas or cargar_reglas()
    cot = datos_cot.cargar(activo)
    ohlc = datos_precios.cargar(activo.precio, catalogo)
    cierres = datos_precios.cargar(activo.serie_cierres, catalogo) if activo.referencia else ohlc
    tabla = casos = None
    if cot is not None and not cot.empty:
        tabla = tabla_indices(cot, reglas["cot"])
        if cierres is not None and not cierres.empty:
            casos = construir_casos(tabla, cierres, reglas)
    return DatosActivo(activo, cot, tabla, casos, ohlc, cierres, cargar_referencias(catalogo))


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


# ----------------------------------------------------------------------------- factores
def _factor_cot(datos: DatosActivo, corte_dt: datetime, corte: date, reglas: dict) -> dict:
    if datos.cot is None or datos.tabla is None:
        return {"estado": "sin_datos", "direccion": None, "vota": False, "motivo": "cot_no_descargado"}
    visible = datos_cot.a_fecha(datos.cot, corte_dt)
    if visible.empty:
        return {"estado": "sin_datos", "direccion": None, "vota": False, "motivo": "sin_informes_publicados"}
    lectura = lectura_actual(visible, reglas["cot"])
    tabla = datos.tabla[datos.tabla["disponible_utc"] <= pd.Timestamp(corte_dt)].reset_index(drop=True)
    if datos.casos is None:
        senales, motivo_casos = [], "sin_precios_para_medir_casos"
    else:
        senales, motivo_casos = senales_actuales(tabla, datos.casos, corte, reglas), None
    cuentan = [s for s in senales if s["cuenta"]]
    direcciones = {s["direccion"] for s in cuentan}
    grupos = {s["grupo"] for s in cuentan}
    salida = {"lectura": lectura, "casos": senales, "direccion": None, "vota": False, "reforzado": False}
    if motivo_casos:
        salida.update(estado="sin_datos", motivo=motivo_casos)
    elif not senales:
        salida["estado"] = "sin_extremo"
    elif not cuentan:
        salida["estado"] = "sin_evidencia_valida"
    elif len(direcciones) > 1:
        salida["estado"] = "conflicto"
    else:
        salida.update(estado="con_evidencia", direccion=direcciones.pop(), vota=True,
                      reforzado=len(grupos) > 1)
    return salida


def _factor_estacional(datos: DatosActivo, corte: date, reglas: dict,
                       desde: date | None = None, hasta: date | None = None) -> dict:
    desde = desde or corte
    hasta = hasta or desde + timedelta(days=int(reglas["estacionalidad"]["ventana_dias"]))
    if datos.cierres is None or datos.cierres.empty:
        return {"desde": str(desde), "hasta": str(hasta), "estado": "sin_datos", "direccion": None, "vota": False}
    return estacional.analizar(datos.cierres, desde, hasta, corte, reglas["estacionalidad"])


def _factor_valoracion(datos: DatosActivo, corte: date, reglas: dict) -> dict:
    return valoracion.analizar(datos.activo.id, datos.ohlc, datos.referencias, corte, reglas["valoracion"])


# ----------------------------------------------------------------------------- textos de evidencia
def _texto_caso(s: dict) -> str:
    quien = {"commercials": "Commercials", "minoristas": "Minoristas"}[s["grupo"]]
    return (f"{quien} en extremo {s['extremo']} en {s['ventana']} (índice {s['indice']}): "
            f"{s['casos']} casos, {s['acierto'] * 100:.0f} % de acierto y {s['mov_medio'] * 100:+.2f} % de media "
            f"a {s['horizonte']} (señal del {s['senal_desde']}, vence el {s['vence']})")


def _texto_estacional(e: dict) -> str:
    return (f"Estacionalidad {e['direccion']} del {e['desde']} al {e['hasta']}: "
            f"{e['anios_a_favor']} de {e['anios_total']} años, media {e['media'] * 100:+.2f} %")


def _texto_valoracion(v: dict) -> str:
    lado = "infravalorado_frente_a" if v["estado"] == "infravalorado" else "sobrevalorado_frente_a"
    partes = [f"{k} ({v['componentes'][k]['valor']:+.0f})" for k in v[lado]]
    return f"Valoración: {v['estado']} frente a " + ", ".join(partes)


# ----------------------------------------------------------------------------- combinación
def combinar(cot: dict, est: dict, val: dict, div: dict, grupo: str, reglas: dict) -> dict:
    """Aplica reglas_sesgo.yaml -> sesgo, fuerza, puntuación y evidencias."""
    rs = reglas["sesgo"]
    pesos = rs["pesos"]
    factores = {}        # nombre -> (signo, puntos)
    if cot.get("vota"):
        puntos = pesos["cot"] + (pesos.get("cot_refuerzo", 0) if cot.get("reforzado") else 0)
        factores["cot"] = (SIGNO[cot["direccion"]], puntos)
    if val.get("vota"):
        factores["valoracion"] = (SIGNO[val["direccion"]], pesos["valoracion"])
    if est.get("vota"):
        factores["estacionalidad"] = (SIGNO[est["direccion"]], pesos["estacionalidad"])
    peso_div = reglas["divergencias"].get("peso", 0)
    for tipo in ("alcista", "bajista"):
        d = div.get(tipo)
        if peso_div and d and d.get("estado") == "vigente":
            s0, p0 = factores.get("divergencia", (0, 0))
            factores["divergencia"] = (SIGNO[tipo], peso_div) if not s0 else (s0, p0)

    puntuacion = sum(s * p for s, p in factores.values())
    anclas = {n: factores[n][0] for n in rs["anclas"] if n in factores}
    motivo = None
    if not anclas:
        signo, motivo = 0, ("la_estacionalidad_nunca_decide_sola" if "estacionalidad" in factores
                            else "sin_evidencia")
    elif len(set(anclas.values())) > 1 and rs.get("conflicto_anclas_neutral", True):
        signo, motivo = 0, "cot_y_valoracion_se_contradicen"
    elif abs(puntuacion) < rs["minimo_para_sesgo"]:
        signo, motivo = 0, "puntuacion_insuficiente"
    else:
        signo = 1 if puntuacion > 0 else -1
        if signo not in anclas.values():
            signo, motivo = 0, "la_estacionalidad_nunca_decide_sola"
    sin_restriccion = NOMBRE[signo]
    if signo < 0 and grupo in rs.get("solo_alcista", []):
        signo, motivo = 0, "el_metodo_no_vende_indices_en_corto"

    fuerza = None
    if signo:
        for nombre in ("fuerte", "moderado", "debil"):
            if abs(puntuacion) >= rs["fuerza"][nombre]:
                fuerza = nombre
                break

    # Evidencias: a favor / en contra respecto a la dirección que marcan las anclas o la puntuación
    referencia = signo or (1 if puntuacion > 0 else -1 if puntuacion < 0 else 0)
    if not referencia and anclas:
        referencia = next(iter(anclas.values()))
    a_favor, en_contra, avisos = [], [], []

    def anotar(sig: int, item: dict):
        (a_favor if sig == referencia or referencia == 0 else en_contra).append(item)

    for s in cot.get("casos", []):
        if s["cuenta"]:
            anotar(SIGNO[s["direccion"]], {"factor": "cot", "direccion": s["direccion"], "texto": _texto_caso(s)})
    if est.get("vota"):
        anotar(SIGNO[est["direccion"]], {"factor": "estacionalidad", "direccion": est["direccion"],
                                         "texto": _texto_estacional(est)})
    if val.get("vota"):
        anotar(SIGNO[val["direccion"]], {"factor": "valoracion", "direccion": val["direccion"],
                                         "texto": _texto_valoracion(val)})

    # Avisos: lo que conviene saber pero no puntúa
    for tipo in ("alcista", "bajista"):
        d = div.get(tipo)
        if d and d.get("estado") == "vigente":
            contra = referencia and SIGNO[tipo] != referencia
            avisos.append(f"Divergencia {tipo} de los fondos entre el {d['giro_1']['fecha']} y el {d['giro_2']['fecha']}"
                          + (" (en contra del sesgo: es un aviso, no cancela)" if contra else ""))
    if cot.get("estado") == "conflicto":
        avisos.append("COT en conflicto: hay estadísticas válidas en las dos direcciones; el COT no vota")
    descartes: dict[tuple, list] = {}
    for s in cot.get("casos", []):
        if not s["cuenta"]:
            descartes.setdefault((s["grupo"], s["extremo"], s["direccion"]), []).append(s)
    for (g, ext, direc), lista in descartes.items():
        if any(c["cuenta"] and c["grupo"] == g for c in cot.get("casos", [])):
            continue
        caducadas = sum(1 for c in lista if c["caducada"])
        avisos.append(f"{g.capitalize()} en extremo {ext} ({direc}) en {len({c['ventana'] for c in lista})} ventana(s), "
                      f"pero ninguna estadística pasa los filtros o sigue vigente"
                      + (f" ({caducadas} caducadas)" if caducadas else "") + ": no cuenta")
    if est.get("estado") in ("fragil", "contradictoria", "anulada"):
        avisos.append(f"Estacionalidad {est.get('direccion')} {est['estado']}: se ignora")
    if val.get("estado") == "conflicto":
        avisos.append("Valoración en conflicto entre referencias: no vota")
    for nombre, f in (("COT", cot), ("estacionalidad", est), ("valoración", val)):
        if f.get("estado") == "sin_datos":
            avisos.append(f"Sin datos de {nombre}: no vota")

    return {"sesgo": NOMBRE[signo], "fuerza": fuerza, "puntuacion": puntuacion, "motivo_neutral": motivo,
            "sesgo_sin_restriccion": sin_restriccion,
            "evidencias_respecto_a": {1: "alcista", -1: "bajista", 0: None}[referencia],
            "factores": {n: {"direccion": "alcista" if s > 0 else "bajista", "puntos": s * p}
                         for n, (s, p) in factores.items()},
            "evidencias_a_favor": a_favor, "evidencias_en_contra": en_contra, "avisos": avisos}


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
    claves = ("grupo", "ventana", "extremo", "indice", "direccion", "senal_desde", "semanas_en_extremo",
              "horizonte", "vence", "casos", "acierto", "mov_medio", "valida", "caducada", "cuenta", "motivo")
    return {"estado": cot["estado"], "direccion": cot["direccion"], "reforzado": cot["reforzado"],
            "informe": lec["informe"], "publicado": lec["publicado"],
            "origen_publicacion": lec["origen_publicacion"], "grupos": grupos,
            "casos": [{k: s.get(k) for k in claves} for s in cot["casos"]]}


def _invertir(texto: str) -> str:
    return {"ALCISTA": "BAJISTA", "BAJISTA": "ALCISTA"}.get(texto, texto)


def calcular(datos: DatosActivo, fecha: str | date | None = None, reglas: dict | None = None,
             solicitado: str | None = None, invertido: bool = False,
             desde: date | None = None, hasta: date | None = None) -> dict:
    """Sesgo del activo en la fecha indicada (o ahora)."""
    reglas = reglas or cargar_reglas()
    corte_dt, corte = instante_de_corte(fecha)
    a = datos.activo
    cot = _factor_cot(datos, corte_dt, corte, reglas)
    est = _factor_estacional(datos, corte, reglas, desde, hasta)
    val = _factor_valoracion(datos, corte, reglas)
    visible = datos_cot.a_fecha(datos.cot, corte_dt) if datos.cot is not None else None
    div = divergencias.analizar(datos.ohlc, visible, corte, reglas["divergencias"])
    comb = combinar(cot, est, val, div, a.grupo, reglas)

    ohlc = datos.ohlc[datos.ohlc["fecha"] < corte] if datos.ohlc is not None else None
    cierres = datos.cierres[datos.cierres["fecha"] < corte] if datos.cierres is not None else None
    salida = {
        "activo": a.id, "nombre": a.nombre, "grupo": a.grupo,
        "solicitado": solicitado or a.id,
        "fecha_corte": str(corte), "es_historico": fecha is not None,
        "sesgo": comb["sesgo"], "fuerza": comb["fuerza"], "puntuacion": comb["puntuacion"],
        "motivo_neutral": comb["motivo_neutral"],
        "factores": comb["factores"],
        "evidencias_respecto_a": comb["evidencias_respecto_a"],
        "evidencias_a_favor": comb["evidencias_a_favor"],
        "evidencias_en_contra": comb["evidencias_en_contra"],
        "avisos": comb["avisos"],
        "datos": {
            "cot_informe": cot.get("lectura", {}).get("informe"),
            "cot_publicado": cot.get("lectura", {}).get("publicado"),
            "precio_hasta": str(ohlc["fecha"].iloc[-1]) if ohlc is not None and not ohlc.empty else None,
            "precio_fuente": a.precio.clave,
            "cierres_hasta": str(cierres["fecha"].iloc[-1]) if cierres is not None and not cierres.empty else None,
            "cierres_fuente": a.serie_cierres.clave,
            "calidad_precio": datos_precios.calidad(a.precio).get("calidad"),
        },
        "cot": _resumen_cot(cot),
        "divergencia_fondos": div,
        "estacionalidad": est,
        "valoracion": val,
        "reglas": {"version": reglas.get("version"), "sha256": reglas.get("_sha256")},
    }
    if comb["sesgo_sin_restriccion"] != comb["sesgo"]:
        salida["sesgo_sin_restriccion"] = comb["sesgo_sin_restriccion"]
    if a.nota:
        salida["nota_activo"] = a.nota
    if invertido:
        salida["sesgo_del_futuro"] = salida["sesgo"]
        salida["sesgo"] = _invertir(salida["sesgo"])
        salida["par_invertido"] = (f"{solicitado} va al revés que el futuro {a.id}: el sesgo mostrado ya está "
                                   f"invertido para {solicitado}; las evidencias se describen sobre el futuro.")
    return salida


def sesgo_de(nombre: str, fecha: str | None = None, **kw) -> dict:
    """Atajo: resuelve el nombre o alias, carga los datos y calcula."""
    catalogo, reglas = cargar_catalogo(), cargar_reglas()
    activo, invertido = catalogo.resolver(nombre)
    datos = cargar_datos(activo, catalogo, reglas)
    return calcular(datos, fecha, reglas, solicitado=nombre.upper(), invertido=invertido, **kw)


def fila_resumen(r: dict) -> dict:
    """Una línea por activo para `atlas escanear`."""
    cot = r["cot"]
    cuentan = [c for c in cot.get("casos", []) if c["cuenta"]]
    return {
        "activo": r["activo"], "nombre": r["nombre"], "grupo": r["grupo"],
        "sesgo": r["sesgo"], "fuerza": r["fuerza"], "puntuacion": r["puntuacion"],
        "motivo_neutral": r["motivo_neutral"],
        "cot": cot.get("direccion") or cot.get("estado"),
        "cot_estadisticas_validas": len(cuentan),
        "estacionalidad": (r["estacionalidad"].get("direccion") or "-") + " / " + r["estacionalidad"]["estado"],
        "valoracion": r["valoracion"]["estado"],
        "avisos": len(r["avisos"]),
        "cot_informe": r["datos"]["cot_informe"], "precio_hasta": r["datos"]["precio_hasta"],
    }
