"""Escáner multi-marco: Paso 1 (sesgo) + Paso 2 (zonas S&D).

Orden de lectura: futuros del catálogo primero, después Hyperliquid, cruces/CFD y
activos sin COT. Hyperliquid es solo ejecución: se analiza con el futuro de
referencia de más historia. No se fabrican barras: si falta el marco, se declara.
"""
from __future__ import annotations

from datetime import date

import pandas as pd

from .config import ActivoDesconocido, Catalogo, Serie, cargar_catalogo, cargar_reglas
from .datos import precios as datos_precios
from .datos import intradia as datos_intradia
from .marcos import (FUENTE_DE, HTF_DE, MARCOS, MarcoNoValido, es_intradia,
                     marca_json, normalizar_marco, resample_diario, resample_intradia)
from .sesgo import sesgo_de
from .universo import cargar_universo, clasificar
from .zonas_sd import (ZonaSD, detectar_zonas, precio_en_zona, serie_a_velas,
                       zona_operable, _tendencia, atr, _ohlc)

# Ventana de detección: suficiente para swing, sin recorrer décadas en cada clic.
MAX_BARRAS = {
    "1W": 260, "4D": 320, "2D": 420, "1D": 520,
    "4H": 480, "1H": 500, "30m": 500, "10m": 500, "5m": 500,
}
_CACHE_SESGO: dict[str, dict] = {}

CLASES = ("FUT", "HL", "CRZ", "CFD", "S/COT")
PRIORIDAD_CLASE = {"FUT": 0, "HL": 1, "CRZ": 2, "CFD": 3, "S/COT": 4}


def clase_de(simbolo: str, clas: dict | None = None, ejecucion: list | None = None) -> str:
    """Una sola etiqueta de clase. HL gana; los CFD de fondeo no se etiquetan como FUT."""
    sim = str(simbolo)
    ejec = list(ejecucion or (clas or {}).get("ejecucion") or [])
    modo = (clas or {}).get("modo")
    if not ejec:
        try:
            entrada = cargar_universo().buscar(sim)
        except Exception:
            entrada = None
        if entrada is not None:
            ejec = list(entrada.ejecucion)
            modo = modo or entrada.modo
    if sim.lower().startswith("xyz:") or "hyperliquid" in ejec:
        return "HL"
    if modo == "cruce":
        return "CRZ"
    if "cfd" in ejec:
        return "CFD"
    if modo == "sin_cot":
        return "S/COT"
    return "FUT"


def _serie_analisis(nombre: str, cat: Catalogo, uni) -> tuple[Serie | None, dict, bool]:
    clas = clasificar(nombre, cat, uni)
    invertido = bool(clas.get("invertido"))
    if clas["modo"] == "futuros":
        activo = cat.por_id(clas["referencia"])
        return activo.precio, clas, invertido
    if clas["modo"] == "sin_cot" and clas.get("estado") == "confirmado":
        entrada = uni.buscar(clas["simbolo"])
        return (entrada.serie if entrada else None), clas, False
    if clas["modo"] == "cruce":
        # el cruce no tiene serie propia en el catálogo: se declara
        return None, clas, False
    return None, clas, invertido


def _invertir_ohlc(df: pd.DataFrame) -> pd.DataFrame:
    def inv(col):
        return 1.0 / col.where(col > 0)
    out = df.copy()
    out = out.assign(apertura=inv(out["apertura"]), cierre=inv(out["cierre"]),
                     maximo=inv(out["minimo"]), minimo=inv(out["maximo"]))
    return out


def cargar_ohlcv(nombre: str, tf: str, cat: Catalogo | None = None, uni=None) -> dict:
    """Carga y remuestrea OHLCV reales. Nunca rellena huecos."""
    tf = normalizar_marco(tf)
    cat = cat or cargar_catalogo()
    uni = uni or cargar_universo()
    serie, clas, invertido = _serie_analisis(nombre, cat, uni)
    disponibilidad = {
        "marco": tf,
        "fuente": FUENTE_DE[tf],
        "disponible": False,
        "motivo": None,
        "limite": None,
        "barras": 0,
    }
    if serie is None:
        disponibilidad["motivo"] = ("cruce_sin_serie_propia" if clas.get("modo") == "cruce"
                                    else "serie_no_disponible")
        return {"df": None, "clasificacion": clas, "invertido": invertido,
                "disponibilidad": disponibilidad, "serie": None}

    if not es_intradia(tf):
        diario = datos_precios.cargar(serie, cat)
        if diario is None or diario.empty:
            disponibilidad["motivo"] = "precios_no_descargados"
            disponibilidad["accion"] = "atlas actualizar"
            return {"df": None, "clasificacion": clas, "invertido": invertido,
                    "disponibilidad": disponibilidad, "serie": serie}
        if invertido:
            diario = _invertir_ohlc(diario)
        marco = resample_diario(diario, tf)
        tope = MAX_BARRAS.get(tf, 520)
        if len(marco) > tope:
            marco = marco.iloc[-tope:].reset_index(drop=True)
        disponibilidad.update(disponible=True, barras=int(len(marco)),
                              hasta=marca_json(marco["tiempo"].iloc[-1]) if len(marco) else None)
        return {"df": marco, "clasificacion": clas, "invertido": invertido,
                "disponibilidad": disponibilidad, "serie": serie}

    fuente = FUENTE_DE[tf]
    intra = datos_intradia.cargar(serie, fuente)
    if intra is None or intra.empty:
        meta = datos_intradia.disponibilidad(serie, fuente)
        disponibilidad["motivo"] = meta.get("motivo") or "intradia_no_descargado"
        disponibilidad["accion"] = meta.get("accion") or "atlas actualizar --intradia"
        disponibilidad["limite"] = (
            "Yahoo entrega ~730 días de 60m" if fuente == "1H"
            else "Yahoo entrega ~60 días de 30m/5m; 10m se remuestrea desde 5m; 4H desde 1H"
        )
        return {"df": None, "clasificacion": clas, "invertido": invertido,
                "disponibilidad": disponibilidad, "serie": serie}
    if invertido:
        intra = _invertir_ohlc(intra)
    marco = resample_intradia(intra, tf)
    tope = MAX_BARRAS.get(tf, 500)
    if len(marco) > tope:
        marco = marco.iloc[-tope:].reset_index(drop=True)
    disponibilidad.update(
        disponible=True, barras=int(len(marco)),
        hasta=marca_json(marco["tiempo"].iloc[-1]) if len(marco) else None,
        limite=("Yahoo ~730 días de 60m" if fuente == "1H" else "Yahoo ~60 días"),
    )
    return {"df": marco, "clasificacion": clas, "invertido": invertido,
            "disponibilidad": disponibilidad, "serie": serie}


def _nombre_visible(nombre: str, cat, uni) -> tuple[str, str]:
    try:
        clas = clasificar(nombre, cat, uni)
    except ActivoDesconocido:
        return nombre, nombre
    if clas["modo"] == "futuros" and clas.get("origen") == "catalogo":
        a = cat.por_id(clas["referencia"])
        return a.id, a.nombre
    entrada = uni.buscar(clas.get("simbolo") or nombre)
    if entrada:
        return entrada.simbolo, entrada.nombre
    if clas["modo"] == "futuros":
        a = cat.por_id(clas["referencia"])
        return clas.get("simbolo") or a.id, a.nombre
    return nombre, nombre


def analizar_activo(nombre: str, tf: str = "1D", cat=None, uni=None, reglas=None,
                    incluir_velas: bool = True) -> dict:
    """OHLCV + zonas + setup principal de un activo en un marco."""
    tf = normalizar_marco(tf)
    cat = cat or cargar_catalogo()
    uni = uni or cargar_universo()
    reglas = reglas or cargar_reglas()
    carga = cargar_ohlcv(nombre, tf, cat, uni)
    clas = carga["clasificacion"]
    simbolo, nombre_largo = _nombre_visible(nombre, cat, uni)
    clase = clase_de(nombre, clas)

    try:
        if nombre in _CACHE_SESGO:
            sesgo = _CACHE_SESGO[nombre]
        else:
            sesgo = sesgo_de(nombre)
            _CACHE_SESGO[nombre] = sesgo
    except Exception as exc:
        sesgo = {"sesgo": "NEUTRAL", "fuerza": None, "puntuacion": 0,
                 "motivo_neutral": "error", "avisos": [str(exc)[:200]]}

    salida = {
        "activo": simbolo,
        "nombre": nombre_largo,
        "solicitado": str(nombre),
        "clase": clase,
        "marco": tf,
        "clasificacion": clas,
        "disponibilidad": carga["disponibilidad"],
        "sesgo": sesgo.get("sesgo", "NEUTRAL"),
        "fuerza": sesgo.get("fuerza"),
        "puntuacion": sesgo.get("puntuacion", 0),
        "motivo_neutral": sesgo.get("motivo_neutral"),
        "paso1": _paso1_compacto(sesgo),
        "velas": [],
        "zonas": [],
        "setup": None,
        "htf": HTF_DE[tf],
    }
    df = carga["df"]
    if df is None or df.empty:
        return salida

    zonas_htf: list[ZonaSD] = []
    tendencia_htf = None
    htf = HTF_DE[tf]
    if htf:
        carga_htf = cargar_ohlcv(nombre, htf, cat, uni)
        if carga_htf["df"] is not None and not carga_htf["df"].empty:
            zonas_htf = detectar_zonas(carga_htf["df"])
            datos_htf = _ohlc(carga_htf["df"])
            tendencia_htf = _tendencia(datos_htf, atr(datos_htf))

    zonas = detectar_zonas(df, zonas_htf=zonas_htf or None, tendencia_htf=tendencia_htf)
    salida["velas"] = serie_a_velas(df) if incluir_velas else []
    salida["zonas"] = [z.a_dict() for z in zonas] if incluir_velas else []
    salida["tendencia_htf"] = tendencia_htf
    setup = _elegir_setup(zonas, df, sesgo, clase)
    if setup:
        salida["setup"] = setup
    return salida


def _paso1_compacto(sesgo: dict) -> dict:
    cot = sesgo.get("cot")
    if isinstance(cot, dict):
        cot_txt = cot.get("direccion") or cot.get("estado")
    else:
        cot_txt = cot
    est = sesgo.get("estacionalidad") or {}
    val = sesgo.get("valoracion") or {}
    return {
        "sesgo": sesgo.get("sesgo"),
        "fuerza": sesgo.get("fuerza"),
        "puntuacion": sesgo.get("puntuacion"),
        "cot": cot_txt,
        "estacionalidad": (est.get("direccion") or est.get("estado")) if isinstance(est, dict) else est,
        "valoracion": val.get("estado") if isinstance(val, dict) else val,
        "avisos": sesgo.get("avisos") or [],
        "cot_informe": (sesgo.get("datos") or {}).get("cot_informe"),
        "precio_hasta": (sesgo.get("datos") or {}).get("precio_hasta"),
        "modo": sesgo.get("modo"),
    }


def _direccion_zona(z: ZonaSD) -> str:
    return "ALCISTA" if z.tipo == "demanda" else "BAJISTA"


def _elegir_setup(zonas: list[ZonaSD], df: pd.DataFrame, sesgo: dict, clase: str) -> dict | None:
    if df is None or df.empty:
        return None
    precio = float(df["cierre"].iloc[-1])
    sesgo_dir = sesgo.get("sesgo") or "NEUTRAL"
    candidatos = []
    for z in zonas:
        if not zona_operable(z):
            continue
        direccion = _direccion_zona(z)
        # Paso 1 neutral: no se opera (manual). Índices: nunca bajista.
        if sesgo_dir == "NEUTRAL":
            continue
        if sesgo_dir != direccion:
            continue
        cerca = precio_en_zona(z, precio, holgura=0.8)
        score = z.calidad + (12 if cerca else 0) + (8 if z.fresca else 0)
        if z.tier == "A+":
            score += 10
        candidatos.append((score, cerca, z, direccion))
    if not candidatos:
        return None
    candidatos.sort(key=lambda x: (-x[0], -int(x[1]), -x[2].calidad))
    _, cerca, z, direccion = candidatos[0]
    razon = _razon(z, sesgo, cerca)
    return {
        "direccion": direccion,
        "entrada": round(z.entrada, 6),
        "stop": round(z.stop, 6),
        "objetivo": round(z.objetivo, 6),
        "rr": z.rr,
        "calidad": z.calidad,
        "tier": z.tier,
        "patron": z.patron,
        "tipo_zona": z.tipo,
        "fresca": z.fresca,
        "toques": z.toques,
        "proximal": z.proximal,
        "distal": z.distal,
        "tiempo_inicio": z.tiempo_inicio,
        "tiempo_fin": z.tiempo_fin,
        "unix_inicio": z.unix_inicio,
        "unix_fin": z.unix_fin,
        "en_zona": cerca,
        "razon": razon,
        "margen_ok": z.margen_ok,
        "llegada_ok": z.llegada_ok,
        "cubierta_htf": z.cubierta_htf,
        "precio_actual": round(precio, 6),
        "distancia_pct": round(abs(precio - z.entrada) / z.entrada * 100, 2) if z.entrada else None,
    }


def _razon(z: ZonaSD, sesgo: dict, cerca: bool) -> str:
    partes = []
    partes.append("zona fresca" if z.fresca else f"{z.toques} toque" + ("s" if z.toques != 1 else ""))
    partes.append(z.patron)
    if z.cubierta_htf:
        partes.append("cubierta por HTF")
    if sesgo.get("sesgo") in ("ALCISTA", "BAJISTA"):
        partes.append(f"sesgo {sesgo['sesgo'].lower()}")
    if cerca:
        partes.append("precio en zona")
    return " · ".join(partes)


def universo_escaner(cat=None, uni=None) -> list[dict]:
    """Lista de símbolos a escanear: futuros, luego HL, cruces, sin COT."""
    cat = cat or cargar_catalogo()
    uni = uni or cargar_universo()
    filas = []
    vistos = set()
    for a in cat.activos:
        filas.append({"simbolo": a.id, "nombre": a.nombre, "clase": "FUT", "grupo": a.grupo,
                      "modo": "futuros", "referencia": a.id})
        vistos.add(a.id)
    for e in uni.entradas:
        if e.estado != "confirmado":
            continue
        clase = clase_de(e.simbolo, {"modo": e.modo, "ejecucion": list(e.ejecucion)}, list(e.ejecucion))
        # xyz de modo futuros se listan como HL (ejecución), analizados con el futuro
        if e.simbolo in vistos:
            continue
        try:
            cat.resolver(e.simbolo)
            continue  # alias del catálogo (XAUUSD, US500...): ya está como futuro
        except Exception:
            pass
        filas.append({"simbolo": e.simbolo, "nombre": e.nombre, "clase": clase, "grupo": e.grupo,
                      "modo": e.modo, "referencia": e.referencia, "ejecucion": list(e.ejecucion)})
        vistos.add(e.simbolo)
    filas.sort(key=lambda f: (PRIORIDAD_CLASE.get(f["clase"], 9), f["simbolo"]))
    return filas


def escanear_setups(tf: str = "1D", clase: str | None = None, direccion: str | None = None,
                    q: str | None = None) -> dict:
    tf = normalizar_marco(tf)
    cat, uni, reglas = cargar_catalogo(), cargar_universo(), cargar_reglas()
    clase_f = None if not clase or clase in ("Todos", "TODAS", "*") else clase
    dir_f = None if not direccion or direccion in ("Todos", "TODAS", "*") else direccion.upper()
    if dir_f in ("ALCISTA", "BAJISTA"):
        pass
    elif dir_f:
        dir_f = {"BULL": "ALCISTA", "BEAR": "BAJISTA"}.get(dir_f, dir_f)
    texto = (q or "").strip().upper()
    setups, sin_datos, errores = [], [], {}
    disponibilidad_global = {"marco": tf, "intradia": es_intradia(tf)}
    for item in universo_escaner(cat, uni):
        if clase_f and item["clase"] != clase_f:
            continue
        if texto and texto not in item["simbolo"].upper() and texto not in item["nombre"].upper():
            continue
        try:
            analisis = analizar_activo(item["simbolo"], tf, cat, uni, reglas, incluir_velas=False)
        except (ActivoDesconocido, MarcoNoValido) as exc:
            errores[item["simbolo"]] = str(exc)[:200]
            continue
        except Exception as exc:
            errores[item["simbolo"]] = f"{type(exc).__name__}: {exc}"[:200]
            continue
        if not analisis["disponibilidad"].get("disponible"):
            sin_datos.append({"activo": item["simbolo"], "clase": item["clase"],
                              "motivo": analisis["disponibilidad"].get("motivo"),
                              "accion": analisis["disponibilidad"].get("accion")})
            continue
        setup = analisis.get("setup")
        if not setup:
            continue
        if dir_f and setup["direccion"] != dir_f:
            continue
        setups.append({
            "activo": item["simbolo"],
            "nombre": item["nombre"],
            "clase": item["clase"],
            "marco": tf,
            "direccion": setup["direccion"],
            "entrada": setup["entrada"],
            "stop": setup["stop"],
            "objetivo": setup["objetivo"],
            "rr": setup["rr"],
            "calidad": setup["calidad"],
            "tier": setup["tier"],
            "razon": setup["razon"],
            "sesgo": analisis["sesgo"],
            "fuerza": analisis["fuerza"],
            "en_zona": setup["en_zona"],
            "patron": setup["patron"],
            "fresca": setup["fresca"],
            "toques": setup["toques"],
            "precio_actual": setup.get("precio_actual"),
            "distancia_pct": setup.get("distancia_pct"),
            "referencia": item.get("referencia"),
        })
    orden_tier = {"A+": 0, "A": 1, "B": 2}
    setups.sort(key=lambda s: (PRIORIDAD_CLASE.get(s["clase"], 9),
                               orden_tier.get(s["tier"], 9),
                               -s["calidad"], s["activo"]))
    return {
        "marco": tf,
        "filtros": {"clase": clase_f, "direccion": dir_f, "q": q},
        "total": len(setups),
        "setups": setups,
        "sin_datos": sin_datos,
        "errores": errores,
        "disponibilidad": disponibilidad_global,
        "marcos": list(MARCOS),
    }


def escanear_sesgos() -> dict:
    """Tablero Paso 1, con clase y neutrales aparte."""
    from .sesgo import calcular, calcular_cruce, cargar_datos, fila_resumen
    cat, reglas, uni = cargar_catalogo(), cargar_reglas(), cargar_universo()
    filas = []
    for a in cat.activos:
        try:
            r = calcular(cargar_datos(a, cat, reglas), None, reglas)
            fila = fila_resumen(r)
            fila["clase"] = "FUT"
            fila["nombre"] = a.nombre
            filas.append(fila)
        except Exception as exc:
            filas.append({"activo": a.id, "nombre": a.nombre, "clase": "FUT", "sesgo": "NEUTRAL",
                          "motivo_neutral": "error", "error": str(exc)[:160]})
    for e in uni.entradas:
        if e.estado != "confirmado":
            continue
        clase = clase_de(e.simbolo, {"modo": e.modo, "ejecucion": list(e.ejecucion)}, list(e.ejecucion))
        try:
            r = sesgo_de(e.simbolo)
            filas.append({
                "activo": e.simbolo, "nombre": e.nombre, "clase": clase, "grupo": e.grupo,
                "modo": e.modo, "sesgo": r.get("sesgo"), "fuerza": r.get("fuerza"),
                "puntuacion": r.get("puntuacion"), "motivo_neutral": r.get("motivo_neutral"),
                "cot": (r.get("cot") if isinstance(r.get("cot"), str)
                        else (r.get("cot") or {}).get("direccion") or (r.get("cot") or {}).get("estado")),
                "estacionalidad": ((r.get("estacionalidad") or {}).get("direccion")
                                   or (r.get("estacionalidad") or {}).get("estado")),
                "valoracion": (r.get("valoracion") or {}).get("estado"),
                "referencia": e.referencia, "avisos": len(r.get("avisos") or []),
                "cot_informe": (r.get("datos") or {}).get("cot_informe"),
                "precio_hasta": (r.get("datos") or {}).get("precio_hasta"),
            })
        except Exception as exc:
            filas.append({"activo": e.simbolo, "nombre": e.nombre, "clase": clase,
                          "sesgo": "NEUTRAL", "motivo_neutral": "error", "error": str(exc)[:160]})
    con = [f for f in filas if f.get("sesgo") in ("ALCISTA", "BAJISTA")]
    neutros = [f for f in filas if f.get("sesgo") not in ("ALCISTA", "BAJISTA")]
    return {
        "con_sesgo": len(con),
        "neutrales": len(neutros),
        "alcistas": sum(1 for f in con if f["sesgo"] == "ALCISTA"),
        "bajistas": sum(1 for f in con if f["sesgo"] == "BAJISTA"),
        "activos": con,
        "neutrales_filas": neutros,
        "total": len(filas),
    }
