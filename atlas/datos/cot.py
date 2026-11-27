"""Informe COT de la CFTC (Legacy, Futures Only).

Fuentes (las dos oficiales):
  PRINCIPAL   API pública de la CFTC (Socrata), conjunto 6dca-aqww
  SECUNDARIA  ficheros anuales https://www.cftc.gov/files/dea/history/deacot{año}.zip
              (se usan como respaldo y como contraste independiente en los tests)

Esquema interno (una fila por informe):
  fecha_informe        día de las posiciones (normalmente martes)
  codigo, mercado      código y nombre del contrato en la CFTC
  interes_abierto
  comm_largo/corto     Commercials
  nocomm_largo/corto   Non-Commercials (fondos)
  norep_largo/corto    Non-Reportable (minoristas)
  fecha_publicacion    primer día en que el dato actual se pudo usar: el de publicación de la
                       CFTC (ver publicaciones.py) o, si fue corregido después, el de la corrección
  disponible_utc       instante desde el que se puede usar
  origen_publicacion   cómo se obtuvo esa fecha
  revisado_utc         (opcional) instante en que ATLAS detectó que la CFTC cambió el dato

Las fechas de publicación se recalculan cada vez que se lee la caché: una corrección del
calendario surte efecto sin volver a descargar.

Regla anti look-ahead: un cálculo con fecha de corte C solo puede usar filas con
disponible_utc <= C (función `a_fecha`).

Nunca se rellena ni se interpola: un valor histórico ilegible queda como NaN y
el último informe debe estar completo o la descarga se rechaza.
"""
from __future__ import annotations

import io
import json
import zipfile
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests

from ..config import Activo, dir_datos
from . import almacen
from .publicaciones import NUEVA_YORK, cota_revision, publicacion

URL_SOCRATA = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
URL_ANUAL = "https://www.cftc.gov/files/dea/history/deacot{anio}.zip"
FUENTE_SOCRATA = "CFTC Public Reporting API (Socrata 6dca-aqww, Legacy Futures Only)"
CABECERAS = {"User-Agent": "Mozilla/5.0 (atlas; investigacion)"}

VALORES = ["interes_abierto", "comm_largo", "comm_corto", "nocomm_largo", "nocomm_corto",
           "norep_largo", "norep_corto"]
COLUMNAS = ["fecha_informe", "codigo", "mercado", *VALORES,
            "fecha_publicacion", "disponible_utc", "origen_publicacion"]

CAMPOS_SOCRATA = {
    "report_date_as_yyyy_mm_dd": "fecha_informe",
    "cftc_contract_market_code": "codigo",
    "market_and_exchange_names": "mercado",
    "open_interest_all": "interes_abierto",
    "comm_positions_long_all": "comm_largo",
    "comm_positions_short_all": "comm_corto",
    "noncomm_positions_long_all": "nocomm_largo",
    "noncomm_positions_short_all": "nocomm_corto",
    "nonrept_positions_long_all": "norep_largo",
    "nonrept_positions_short_all": "norep_corto",
}

CAMPOS_ANUAL = {
    "As of Date in Form YYYY-MM-DD": "fecha_informe",
    "CFTC Contract Market Code": "codigo",
    "Market and Exchange Names": "mercado",
    "Open Interest (All)": "interes_abierto",
    "Commercial Positions-Long (All)": "comm_largo",
    "Commercial Positions-Short (All)": "comm_corto",
    "Noncommercial Positions-Long (All)": "nocomm_largo",
    "Noncommercial Positions-Short (All)": "nocomm_corto",
    "Nonreportable Positions-Long (All)": "norep_largo",
    "Nonreportable Positions-Short (All)": "norep_corto",
}


class ErrorCOT(ValueError):
    pass


def normalizar(df: pd.DataFrame) -> pd.DataFrame:
    """Convierte filas crudas (ya con los nombres internos) al esquema interno.

    - Valores negativos, infinitos o no numéricos en el histórico -> NaN (nunca 0).
    - El último informe debe tener todos los valores válidos.
    - Fechas duplicadas idénticas se funden; si discrepan, error.
    """
    if df.empty:
        raise ErrorCOT("COT sin filas")
    df = df.copy()
    df["fecha_informe"] = pd.to_datetime(df["fecha_informe"]).dt.date
    df["codigo"] = df["codigo"].astype(str).str.strip()
    df["mercado"] = df["mercado"].astype(str).str.strip()
    for col in VALORES:
        num = pd.to_numeric(df[col], errors="coerce").astype("float64")
        df[col] = num.where(np.isfinite(num) & (num >= 0))
    repetidas = df[df.duplicated("fecha_informe", keep=False)]
    if not repetidas.empty and (repetidas.groupby("fecha_informe")[VALORES].nunique(dropna=False) > 1).any().any():
        raise ErrorCOT("COT con fechas duplicadas que no coinciden")
    df = df.drop_duplicates("fecha_informe").sort_values("fecha_informe").reset_index(drop=True)
    if df.iloc[-1][VALORES].isna().any():
        raise ErrorCOT("El último informe COT tiene valores no válidos; se conserva la caché anterior")
    return fechar(df)


def fechar(df: pd.DataFrame) -> pd.DataFrame:
    """Calcula cuándo se pudo usar cada informe (fecha_publicacion, disponible_utc, origen).

    - calendario de publicación (publicaciones.py);
    - correcciones anunciadas por la CFTC y revisiones detectadas por ATLAS (`revisado_utc`):
      el dato actual no existía antes de la corrección;
    - la disponibilidad del CALENDARIO nunca retrocede: un informe no se publica antes que el
      anterior. Una corrección, en cambio, solo retrasa SU informe: los posteriores se
      publicaron en su día y siguen siendo utilizables desde entonces.
    """
    df = df.sort_values("fecha_informe").reset_index(drop=True)
    pubs = [publicacion(f) for f in df["fecha_informe"]]
    fecha_pub = [p[0] for p in pubs]
    disponible = [p[1] for p in pubs]
    origen = [p[2] for p in pubs]
    if "revisado_utc" in df.columns:
        revisado = list(pd.to_datetime(df["revisado_utc"], utc=True))
    else:
        revisado = [pd.NaT] * len(df)
    for i in range(1, len(disponible)):               # monotonía solo del calendario
        if disponible[i] < disponible[i - 1]:
            disponible[i] = disponible[i - 1]
    for i, (f, c) in enumerate(zip(df["fecha_informe"], df["codigo"])):
        cota = cota_revision(f, c)
        if cota is not None and cota > disponible[i]:
            disponible[i], origen[i] = cota, "oficial_revision"
        if pd.notna(revisado[i]) and revisado[i].to_pydatetime() > disponible[i]:
            disponible[i], origen[i] = revisado[i].to_pydatetime(), "revision_detectada"
        # día (Nueva York) desde el que se puede usar; una cota de fin de día cuenta como ese día
        dia = (disponible[i] - timedelta(seconds=1)).astimezone(NUEVA_YORK).date()
        fecha_pub[i] = max(fecha_pub[i], dia)
    df["fecha_publicacion"] = fecha_pub
    df["disponible_utc"] = pd.to_datetime(disponible, utc=True)
    df["origen_publicacion"] = origen
    extra = ["revisado_utc"] if "revisado_utc" in df.columns else []
    return df[COLUMNAS + extra]


def descargar_socrata(codigo: str, espera: int = 120) -> pd.DataFrame:
    """Histórico completo de un contrato desde la API oficial."""
    parametros = {
        "cftc_contract_market_code": codigo,
        "$select": ",".join(CAMPOS_SOCRATA),
        "$order": "report_date_as_yyyy_mm_dd",
        "$limit": "50000",
    }
    r = requests.get(URL_SOCRATA, params=parametros, headers=CABECERAS, timeout=espera)
    r.raise_for_status()
    filas = r.json()
    if not filas:
        raise ErrorCOT(f"La CFTC no devuelve filas para el código {codigo}")
    df = pd.DataFrame(filas).rename(columns=CAMPOS_SOCRATA)
    faltan = [c for c in CAMPOS_SOCRATA.values() if c not in df.columns]
    if faltan:
        raise ErrorCOT(f"Faltan columnas en la respuesta de la CFTC: {faltan}")
    if not df["codigo"].astype(str).str.strip().eq(codigo).all():
        raise ErrorCOT(f"La CFTC devolvió un código distinto del pedido ({codigo})")
    return normalizar(df)


def leer_anual(anio: int, espera: int = 180) -> pd.DataFrame | None:
    """Fichero anual oficial (todas las filas de todos los mercados de ese año)."""
    r = requests.get(URL_ANUAL.format(anio=anio), headers=CABECERAS, timeout=espera)
    if r.status_code != 200:
        return None
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        nombre = next((n for n in z.namelist() if n.lower().endswith(".txt")), None)
        if nombre is None:
            return None
        crudo = pd.read_csv(z.open(nombre), low_memory=False)
    columnas = {}
    for origen, destino in CAMPOS_ANUAL.items():
        col = next((c for c in crudo.columns if c.strip().lower() == origen.lower()), None)
        if col is None:
            return None
        columnas[col] = destino
    df = crudo[list(columnas)].rename(columns=columnas)
    codigo = df["codigo"].astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
    df["codigo"] = codigo.map(lambda x: x.zfill(6) if x.isdigit() else x)
    df["fecha_informe"] = pd.to_datetime(df["fecha_informe"]).dt.date
    return df


def descargar_anual(codigo: str, anios: list[int]) -> pd.DataFrame:
    partes, fallidos = [], []
    for anio in anios:
        df = leer_anual(anio)
        if df is None:
            fallidos.append(anio)
            continue
        sel = df[df["codigo"] == codigo]
        if not sel.empty:
            partes.append(sel)
    if fallidos:
        raise ErrorCOT(f"No se pudieron leer los ficheros anuales de {fallidos}: no se guarda un histórico con huecos")
    if not partes:
        raise ErrorCOT(f"Los ficheros anuales no contienen el código {codigo}")
    return normalizar(pd.concat(partes, ignore_index=True))


def _registrar_revisiones(id_: str, viejo: pd.DataFrame, nuevo: pd.DataFrame) -> list:
    """Apunta en cot_revisiones/<id>.jsonl las filas cuyo valor ha cambiado. Devuelve sus fechas."""
    cruce = viejo.merge(nuevo, on="fecha_informe", suffixes=("_v", "_n"))
    distinto = np.zeros(len(cruce), dtype=bool)
    for c in VALORES:
        a, b = cruce[f"{c}_v"], cruce[f"{c}_n"]
        distinto |= ((a != b) & ~(a.isna() & b.isna())).to_numpy()
    cambiadas = cruce[distinto]
    if cambiadas.empty:
        return []
    carpeta = dir_datos() / "cot_revisiones"
    carpeta.mkdir(parents=True, exist_ok=True)
    with open(carpeta / f"{id_}.jsonl", "a", encoding="utf-8") as fh:
        for _, fila in cambiadas.iterrows():
            fh.write(json.dumps({
                "detectado_utc": datetime.now(timezone.utc).isoformat(),
                "fecha_informe": str(fila["fecha_informe"]),
                "antes": {c: None if pd.isna(fila[f"{c}_v"]) else float(fila[f"{c}_v"]) for c in VALORES},
                "ahora": {c: None if pd.isna(fila[f"{c}_n"]) else float(fila[f"{c}_n"]) for c in VALORES},
            }) + "\n")
    return list(cambiadas["fecha_informe"])


def cargar(activo: Activo) -> pd.DataFrame | None:
    """COT del activo desde la caché local (None si no se ha descargado)."""
    df = almacen.cargar("cot", activo.id)
    if df is None:
        return None
    if not df["codigo"].astype(str).eq(activo.cftc).all():
        return None   # caché de otro contrato: no se calcula con un libro equivocado
    df["fecha_informe"] = pd.to_datetime(df["fecha_informe"]).dt.date
    if activo.cot_desde:
        df = df[df["fecha_informe"] >= activo.cot_desde]
    if df.empty:
        return None
    return fechar(df)


def actualizar(activo: Activo) -> dict:
    """Descarga el histórico y lo funde con la caché (una descarga corta nunca recorta historia)."""
    previo = almacen.cargar("cot", activo.id)
    if previo is not None and not previo["codigo"].astype(str).eq(activo.cftc).all():
        previo = None
    try:
        try:
            nuevo = descargar_socrata(activo.cftc)
            fuente = FUENTE_SOCRATA
        except Exception as exc:
            if previo is not None:
                return {"estado": "error_se_conserva_cache", "detalle": str(exc)[:200],
                        "ultimo_informe": str(previo["fecha_informe"].max())[:10]}
            nuevo = descargar_anual(activo.cftc, list(range(1986, date.today().year + 1)))
            fuente = "CFTC ficheros anuales (deacot)"
        revisadas = []
        nuevo["revisado_utc"] = pd.NaT
        if previo is not None:
            previo["fecha_informe"] = pd.to_datetime(previo["fecha_informe"]).dt.date
            if "revisado_utc" not in previo.columns:
                previo["revisado_utc"] = pd.NaT
            revisadas = set(_registrar_revisiones(activo.id, previo, nuevo))
            # una fila ya marcada conserva su marca; las que acaban de cambiar se marcan ahora
            marcas = dict(zip(previo["fecha_informe"], previo["revisado_utc"]))
            ahora = datetime.now(timezone.utc)
            nuevo["revisado_utc"] = [ahora if f in revisadas else marcas.get(f, pd.NaT)
                                     for f in nuevo["fecha_informe"]]
            nuevo = (pd.concat([previo[list(nuevo.columns)], nuevo], ignore_index=True)
                     .drop_duplicates("fecha_informe", keep="last"))
        nuevo["revisado_utc"] = pd.to_datetime(nuevo["revisado_utc"], utc=True)
        nuevo = fechar(nuevo)
        guardar = nuevo.assign(fecha_informe=nuevo["fecha_informe"].astype(str),
                               fecha_publicacion=nuevo["fecha_publicacion"].astype(str))
        almacen.guardar("cot", activo.id, guardar, fuente=fuente, codigo=activo.cftc,
                        ultimo_informe=str(nuevo["fecha_informe"].max()))
    except Exception as exc:                      # un activo que falla no tumba la actualización
        return {"estado": "error", "detalle": f"{type(exc).__name__}: {exc}"[:200]}
    return {"estado": "ok", "informes": int(len(nuevo)), "revisadas": len(revisadas),
            "ultimo_informe": str(nuevo["fecha_informe"].max())}


def a_fecha(df: pd.DataFrame, corte: datetime) -> pd.DataFrame:
    """Solo los informes ya publicados en el instante `corte` (UTC)."""
    if corte.tzinfo is None:
        corte = corte.replace(tzinfo=timezone.utc)
    return df[df["disponible_utc"] <= pd.Timestamp(corte)].reset_index(drop=True)
