"""Precios diarios. Proveedores incluidos: Yahoo Finance (OHLC), FRED (cierres oficiales de la
Reserva Federal) y `csv` (archivos propios, pensado para futuros retroajustados de pago).

CÓMO ENCHUFAR OTRO PROVEEDOR (Databento, Norgate...) sin tocar el resto del motor
  A) Sin programar: exporta la serie a `<ATLAS_DATA_DIR>/importados/<SIMBOLO>.csv` con las
     columnas fecha, apertura, maximo, minimo, cierre (o date, open, high, low, close) y en
     catalogo.yaml pon `precio: {proveedor: csv, simbolo: <SIMBOLO>}`. `atlas actualizar` la
     importa. La serie debe venir YA retroajustada por ratio (precios siempre positivos).
     Si tu proveedor ajusta por diferencia (lo habitual), exporta dos archivos,
     `<SIMBOLO>.sin_ajustar.csv` y `<SIMBOLO>.por_diferencia.csv`, y ATLAS calcula el ajuste
     por ratio con los dos (retroajuste.py).
  B) Programando: escribe un módulo que llame a `registrar_proveedor(...)` y declara su nombre
     en la variable de entorno ATLAS_PROVEEDORES (varios separados por comas). Ejemplo:

         # mi_databento.py
         from atlas.datos import precios
         def descargar(simbolo):
             df = ...   # DataFrame con fecha, apertura, maximo, minimo, cierre
             return df, {"nota": "Databento, continuo retroajustado por ratio"}
         precios.registrar_proveedor("databento", descargar, tipo_serie="futuro_retroajustado")

     y en catalogo.yaml: `precio: {proveedor: databento, simbolo: CL.c.0}`.

  Fechas: la fecha de cada barra es la de su SESIÓN, sin hora (date, "AAAA-MM-DD" o una marca
  a medianoche). Una marca con hora se rechaza: ATLAS no puede saber a qué sesión pertenece
  una barra sellada, por ejemplo, con la apertura de la víspera. `info["zona_horaria"]` es la
  zona de la bolsa y solo sirve para saber qué día es «hoy» allí (por defecto, Nueva York).

  Un proveedor declara qué tipo de serie entrega (`tipo_serie`): "contado", "futuro" (continuo
  sin ajustar: ATLAS le aplica su ajuste de roll parcial) o "futuro_retroajustado" (ya viene
  bien ajustado: ATLAS no lo toca y lo declara así en `calidad`).

Reglas de honestidad de datos:
  * Solo se guardan barras CERRADAS: la barra del día en curso (en la zona horaria
    de la bolsa) se descarta al descargar, porque todavía puede cambiar.
  * Cierres nulos, cero o negativos se descartan (no se puede calcular un % sobre ellos)
    y se cuentan en los metadatos.
  * Las barras excluidas por declaración (catalogo.yaml -> exclusiones) se quitan al leer.
  * Nunca se rellenan huecos. Única excepción, que no es relleno sino el mismo dato oficial: si FRED
    se queda atrás en los tipos de cambio DEX*, los días que faltan se toman de las publicaciones
    semanales H.10 de la Reserva Federal, comprobando antes que coinciden con FRED (`completar_con_h10`).
  * Rango diario: en futuros es normal que el cierre (liquidación) quede fuera del rango de
    cruces del día; en ese caso el rango se AMPLÍA para incluirlo. Solo se anula (NaN) un
    rango imposible: valores <= 0, mínimo > máximo, o una barra plana (máximo = mínimo) cuyo
    cierre es otro precio. El cierre siempre se conserva; todo se cuenta en los metadatos.
  * Una descarga más corta que la caché (menos historia o muchas menos barras) se rechaza
    y se conserva la caché.
  * Los futuros de Yahoo son el continuo del proveedor sin ajustar. Al LEER se retroajustan
    por ratio los saltos de roll detectados (ver rolls.py); la caché guarda el dato crudo.
    El tipo de serie se declara en `calidad`.

Con fecha de corte C solo se usan barras con fecha < C.
"""
from __future__ import annotations

import importlib
import io
import os
import threading
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Callable
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests

from ..config import Catalogo, Serie, dir_datos
from . import almacen, rolls

URL_YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{simbolo}"
URL_FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv"
CABECERAS = {"User-Agent": "Mozilla/5.0 (atlas; investigacion)"}
COLUMNAS = ["fecha", "apertura", "maximo", "minimo", "cierre"]


class ErrorPrecios(ValueError):
    pass


def descargar_yahoo(simbolo: str, espera: int = 60) -> tuple[pd.DataFrame, dict]:
    r = requests.get(URL_YAHOO.format(simbolo=simbolo),
                     params={"period1": -2208988800, "period2": int(datetime.now(timezone.utc).timestamp()) + 86400,
                             "interval": "1d"},
                     headers=CABECERAS, timeout=espera)
    r.raise_for_status()
    resultado = (r.json().get("chart") or {}).get("result")
    if not resultado or not resultado[0].get("timestamp"):
        raise ErrorPrecios(f"Yahoo no devuelve datos para {simbolo}")
    res = resultado[0]
    meta = res.get("meta", {})
    zona = ZoneInfo(meta.get("exchangeTimezoneName") or "America/New_York")
    q = res["indicators"]["quote"][0]
    marcas = pd.to_datetime(res["timestamp"], unit="s", utc=True).tz_convert(zona)
    df = pd.DataFrame({
        "fecha": [m.date() for m in marcas],
        "apertura": q.get("open"), "maximo": q.get("high"),
        "minimo": q.get("low"), "cierre": q.get("close"),
    })
    hoy_bolsa = datetime.now(zona).date()
    info = {"zona_horaria": str(zona), "moneda": meta.get("currency"),
            "tipo": meta.get("instrumentType"), "bolsa": meta.get("exchangeName")}
    return _limpiar(df, hoy_bolsa, info)


def descargar_fred(serie: str, espera: int = 60) -> tuple[pd.DataFrame, dict]:
    r = requests.get(URL_FRED, params={"id": serie}, headers=CABECERAS, timeout=espera)
    r.raise_for_status()
    crudo = pd.read_csv(io.StringIO(r.text))
    if crudo.shape[1] != 2 or crudo.empty:
        raise ErrorPrecios(f"FRED no devuelve datos para {serie}")
    crudo.columns = ["fecha", "cierre"]
    df = pd.DataFrame({"fecha": pd.to_datetime(crudo["fecha"]).dt.date,
                       "cierre": pd.to_numeric(crudo["cierre"], errors="coerce")})
    for col in ("apertura", "maximo", "minimo"):
        df[col] = np.nan
    hoy = datetime.now(ZoneInfo("America/New_York")).date()
    df, info = _limpiar(df[COLUMNAS], hoy, {"zona_horaria": "America/New_York", "tipo": "FRED",
                                             "nota": "solo cierre (dato oficial de la Reserva Federal)"})
    if serie in FILAS_H10 and not df.empty:
        try:
            df, info = completar_con_h10(serie, df, info, hoy, espera)
        except (requests.RequestException, ErrorPrecios) as e:
            # el respaldo no puede tumbar la fuente principal: se guarda FRED tal cual (sin completar)
            # y el motivo queda en los metadatos
            info = {**info, "h10": f"no se completa: {e}"}
    return df, info


# ------------------------------------------------------------------ H.10 de la Reserva Federal
# Los tipos de cambio DEX* de FRED son copia de la base de datos de la Reserva Federal (H.10). En
# nov-dic de 2026 esa base dejó de actualizarse (todo «ND» desde el 24-nov) aunque la Reserva
# siguió publicando cada lunes su H.10 semanal con los datos. FRED copia la base, así que se
# quedó en el 23-nov. Respaldo: si FRED se queda atrás, los días que faltan se toman de las
# publicaciones semanales H.10 (mismo dato oficial, misma fuente). Nunca se pisa un dato de FRED, y
# solo se completa si en los días que comparten las dos fuentes el dato es idéntico.
URL_H10 = "https://www.federalreserve.gov/releases/h10/{fecha}/"
# Serie de FRED -> etiqueta de la fila en la tabla H.10 (con asterisco: dólares por unidad, como
# DEXUS**; sin asterisco: unidades por dólar, como DEX**US).
FILAS_H10 = {
    "DEXUSEU": "*EMU MEMBERS", "DEXUSUK": "*UNITED KINGDOM", "DEXUSAL": "*AUSTRALIA", "DEXUSNZ": "*NEW ZEALAND",
    "DEXJPUS": "JAPAN", "DEXCAUS": "CANADA", "DEXSZUS": "SWITZERLAND", "DEXMXUS": "MEXICO",
}
# La Fed escribe los meses al estilo AP («Nov. 30», «Sept. 2», «March 2», «June 1»): se aceptan la
# abreviatura y el nombre completo de todos.
MESES_H10 = {
    **{m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)},
    **{m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                   "september", "october", "november", "december"], 1)},
    "sept": 9,
}
H10_MAX_DIAS_ATRAS = 120          # más hueco que esto no se intenta completar (algo raro pasa en FRED)
_PAGINAS_H10: dict[str, tuple[int, str]] = {}     # páginas ya pedidas en este proceso (las 8 series piden las mismas)
_PAGINAS_H10_CERROJO = threading.Lock()


def _pedir_h10(url: str, espera: int) -> tuple[int, str]:
    with _PAGINAS_H10_CERROJO:
        if url in _PAGINAS_H10:
            return _PAGINAS_H10[url]
    r = requests.get(url, headers=CABECERAS, timeout=espera)
    pagina = (r.status_code, r.text if r.status_code == 200 else "")
    if r.status_code in (200, 404):                   # solo se recuerdan respuestas definitivas
        with _PAGINAS_H10_CERROJO:
            _PAGINAS_H10[url] = pagina
    return pagina


def _fecha_h10(texto: str, publicada: date) -> date:
    """«Nov. 30» -> fecha. El año es el de la publicación, salvo que quede después de ella (enero
    que publica días de diciembre)."""
    partes = texto.replace(".", " ").split()
    if len(partes) != 2 or partes[0].lower() not in MESES_H10:
        raise ErrorPrecios(f"H.10: fecha de columna no reconocida: {texto!r}")
    mes, dia = MESES_H10[partes[0].lower()], int(partes[1])
    f = date(publicada.year, mes, dia)
    return f if f <= publicada else date(publicada.year - 1, mes, dia)


def leer_h10(html: str, publicada: date, solo: set[str] | None = None) -> dict[str, dict[date, float]]:
    """Tabla de una publicación semanal H.10 -> {etiqueta de fila: {fecha: valor}} («ND» no entra).
    Con `solo`, únicamente esas filas (las demás no se convierten a número: una nota o «n.a.» en
    otro país no debe impedir leer la que interesa)."""
    import re
    i = html.find('class="statistics"')
    if i < 0:
        raise ErrorPrecios("H.10: la página no trae la tabla de datos")
    tabla = html[i:html.find("</table>", i)]
    columnas = {m.group(1): _fecha_h10(m.group(2).strip(), publicada)
                for m in re.finditer(r'<th id="(a\d+)">\s*([^<]+?)\s*</th>', tabla) if m.group(1) not in ("a1", "a2")}
    if not columnas:
        raise ErrorPrecios("H.10: la tabla no trae fechas")
    filas: dict[str, dict[date, float]] = {}
    for fila in re.findall(r"<tr>(.*?)</tr>", tabla, flags=re.S):
        etiqueta = re.search(r'<th id="r\d+"[^>]*>([^<]+)</th>', fila)
        if not etiqueta:
            continue
        nombre = " ".join(etiqueta.group(1).split())
        if solo is not None and nombre not in solo:
            continue
        valores = {}
        for col, valor in re.findall(r'<td headers="(a\d+) [^"]*">\s*([^<]*?)\s*</td>', fila):
            if col in columnas and valor not in ("ND", ""):
                try:
                    valores[columnas[col]] = float(valor)
                except ValueError:
                    raise ErrorPrecios(f"H.10: valor no numérico en {nombre!r}: {valor!r}") from None
        filas[nombre] = valores
    return filas


def completar_con_h10(serie: str, df: pd.DataFrame, info: dict, hoy: date, espera: int = 60,
                      obtener: Callable[[str], requests.Response] | None = None) -> tuple[pd.DataFrame, dict]:
    """Añade a `df` (serie de FRED ya limpia) los días posteriores a su último dato que estén en las
    publicaciones semanales H.10 (los lunes, o el martes si el lunes es festivo)."""
    if obtener is None:
        pedir = lambda url: _pedir_h10(url, espera)                     # noqa: E731
    else:
        pedir = lambda url: (lambda r: (r.status_code, r.text))(obtener(url))  # noqa: E731
    ultimo = df["fecha"].iloc[-1]
    if (hoy - ultimo).days > H10_MAX_DIAS_ATRAS:
        return df, {**info, "h10": f"no se completa: FRED lleva más de {H10_MAX_DIAS_ATRAS} días sin datos"}
    etiqueta, de_fred = FILAS_H10[serie], dict(zip(df["fecha"], df["cierre"]))
    nuevos: dict[date, float] = {}
    publicaciones, comprobados = [], 0
    dia = ultimo
    while dia <= hoy:
        if dia.weekday() in (0, 1):                                   # lunes o martes
            estado, texto = pedir(URL_H10.format(fecha=dia.strftime("%Y%m%d")))
            if estado not in (200, 404):
                # 404 = ese día no hubo publicación; cualquier otro código es un fallo y podría
                # dejar un hueco sin avisar entre dos publicaciones: no se completa nada
                raise ErrorPrecios(f"H.10 del {dia}: respuesta {estado} de la Reserva Federal")
            if estado == 200 and 'class="statistics"' in texto:
                datos = leer_h10(texto, dia, solo={etiqueta}).get(etiqueta)
                if datos is None:
                    raise ErrorPrecios(f"H.10 del {dia}: no aparece la fila {etiqueta!r}")
                for f, v in datos.items():
                    if f in de_fred:
                        if abs(de_fred[f] - v) > 1e-9:
                            raise ErrorPrecios(f"H.10 del {dia} y FRED no coinciden en {serie} el {f}: {v} frente a {de_fred[f]}")
                        comprobados += 1
                    elif f > ultimo and f < hoy:
                        nuevos[f] = v
                publicaciones.append(str(dia))
        dia += timedelta(days=1)
    if not nuevos:
        return df, {**info, "h10": "FRED está al día respecto a las publicaciones H.10" if publicaciones else
                    "sin publicaciones H.10 posteriores al último dato de FRED"}
    if comprobados == 0:
        # sin ningún día en común no se puede comprobar que sea la misma serie: no se mezcla
        return df, {**info, "h10": "no se completa: ningún día en común con FRED para comprobar el dato"}
    extra = pd.DataFrame({"fecha": sorted(nuevos), "cierre": [nuevos[f] for f in sorted(nuevos)]})
    for col in ("apertura", "maximo", "minimo"):
        extra[col] = np.nan
    df = pd.concat([df, extra[COLUMNAS]], ignore_index=True)
    return df, {**info, "h10": {"completado_desde": str(min(nuevos)), "completado_hasta": str(max(nuevos)),
                                "barras": len(nuevos), "publicaciones": publicaciones,
                                "dias_comprobados_iguales_a_fred": comprobados,
                                "motivo": "FRED se queda atrás de la publicación semanal H.10 de la Reserva Federal"}}


def _limpiar(df: pd.DataFrame, hoy_bolsa: date, info: dict) -> tuple[pd.DataFrame, dict]:
    df = df[COLUMNAS].copy()
    for col in COLUMNAS[1:]:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("float64")
    total = len(df)
    en_curso = int((df["fecha"] >= hoy_bolsa).sum())
    df = df[df["fecha"] < hoy_bolsa]
    validos = np.isfinite(df["cierre"]) & (df["cierre"] > 0)
    info["descartadas_sin_cierre_valido"] = int((~validos).sum())
    info["descartadas_cierre_no_positivo"] = int((np.isfinite(df["cierre"]) & (df["cierre"] <= 0)).sum())
    info["descartadas_en_curso"] = en_curso
    df = df[validos].drop_duplicates("fecha", keep="last").sort_values("fecha").reset_index(drop=True)
    con_rango = df["maximo"].notna() | df["minimo"].notna() | df["apertura"].notna()
    plana_incoherente = (df["maximo"] == df["minimo"]) & (df["cierre"] != df["maximo"])
    imposible = con_rango & ~((df["minimo"] > 0) & (df["apertura"] > 0) & (df["minimo"] <= df["maximo"])
                             & (df["minimo"] <= df["apertura"]) & (df["apertura"] <= df["maximo"])
                             & ~plana_incoherente)
    df.loc[imposible, ["apertura", "maximo", "minimo"]] = np.nan
    info["barras_con_rango_anulado"] = int(imposible.sum())
    # cierre (liquidación) fuera del rango de cruces: se amplía el rango para incluirlo
    fuera = df["maximo"].notna() & ((df["cierre"] > df["maximo"]) | (df["cierre"] < df["minimo"]))
    df.loc[fuera, "maximo"] = df.loc[fuera, ["maximo", "cierre"]].max(axis=1)
    df.loc[fuera, "minimo"] = df.loc[fuera, ["minimo", "cierre"]].min(axis=1)
    info["barras_con_rango_ampliado"] = int(fuera.sum())
    info["barras_planas"] = int((df["maximo"] == df["minimo"]).sum())
    if df.empty:
        raise ErrorPrecios("Serie sin ninguna barra cerrada válida")
    info.update(filas_recibidas=total, desde=str(df["fecha"].iloc[0]), hasta=str(df["fecha"].iloc[-1]))
    return df, info


ALIAS_COLUMNAS = {"date": "fecha", "open": "apertura", "high": "maximo", "low": "minimo", "close": "cierre",
                  "settle": "cierre", "settlement": "cierre"}


def _leer_csv(ruta) -> pd.DataFrame:
    crudo = pd.read_csv(ruta)
    crudo.columns = [ALIAS_COLUMNAS.get(str(c).strip().lower(), str(c).strip().lower()) for c in crudo.columns]
    if "fecha" not in crudo.columns or "cierre" not in crudo.columns:
        raise ErrorPrecios(f"{ruta.name}: hacen falta al menos las columnas fecha y cierre")
    df = pd.DataFrame({"fecha": pd.to_datetime(crudo["fecha"]).dt.date})
    for col in COLUMNAS[1:]:
        df[col] = pd.to_numeric(crudo[col], errors="coerce") if col in crudo.columns else np.nan
    return df


def descargar_csv(simbolo: str) -> tuple[pd.DataFrame, dict]:
    """Serie propia en <ATLAS_DATA_DIR>/importados (ver la cabecera del módulo).

    - `<simbolo>.csv`: serie ya retroajustada por ratio.
    - o bien la pareja `<simbolo>.sin_ajustar.csv` + `<simbolo>.por_diferencia.csv` (lo que suelen
      exportar los proveedores): ATLAS calcula con las dos el ajuste por ratio (retroajuste.py).
    """
    carpeta = dir_datos() / "importados"
    ruta = carpeta / f"{simbolo}.csv"
    hoy = datetime.now(ZoneInfo("America/New_York")).date()
    if ruta.exists():
        return _limpiar(_leer_csv(ruta), hoy, {"zona_horaria": "America/New_York", "archivo": ruta.name})
    pareja = [carpeta / f"{simbolo}.sin_ajustar.csv", carpeta / f"{simbolo}.por_diferencia.csv"]
    if all(r.exists() for r in pareja):
        from .retroajuste import ErrorRetroajuste, ratio_desde_diferencia
        try:
            df, cambios = ratio_desde_diferencia(_leer_csv(pareja[0]), _leer_csv(pareja[1]))
        except ErrorRetroajuste as exc:
            raise ErrorPrecios(f"{simbolo}: {exc}") from None
        return _limpiar(df, hoy, {"zona_horaria": "America/New_York", "archivo": " + ".join(r.name for r in pareja),
                                  "nota": "retroajustado por ratio a partir de la serie sin ajustar y de la "
                                          "ajustada por diferencia", "cambios_de_contrato": len(cambios)})
    raise ErrorPrecios(f"no existe {ruta} (ni la pareja {pareja[0].name} + {pareja[1].name}): "
                       f"exporta ahí la serie de {simbolo}")


@dataclass(frozen=True)
class Proveedor:
    """Un origen de precios. `descargar(simbolo)` devuelve (barras, info); las barras llevan las
    columnas fecha, apertura, maximo, minimo, cierre (los tres del medio pueden faltar)."""
    nombre: str
    descargar: Callable[[str], tuple[pd.DataFrame, dict]]
    tipo_serie: str | None = None      # contado | futuro | futuro_retroajustado | None (lo dice info["tipo"])
    descripcion: str = ""
    ya_limpio: bool = False            # solo los incluidos: ya aplican `_limpiar` con la zona de su bolsa


TIPOS_DE_SERIE = ("contado", "futuro", "futuro_retroajustado")
PROVEEDORES: dict[str, Proveedor] = {}
_complementos_cargados = False
_cerrojo_complementos = threading.RLock()   # reentrante: un módulo puede llamar a proveedor() al importarse
_cargando_complementos = False
_error_complementos: str | None = None


def registrar_proveedor(nombre: str, descargar: Callable, tipo_serie: str | None = None,
                        descripcion: str = "") -> None:
    """Da de alta (o sustituye) un proveedor de precios. Ver la cabecera del módulo.

    Lo que entregue pasa por las mismas reglas de honestidad que los proveedores incluidos
    (`_limpiar`): sin barra del día en curso, sin cierres no positivos, sin duplicados, ordenado.
    """
    if tipo_serie is not None and tipo_serie not in TIPOS_DE_SERIE:
        raise ValueError(f"tipo_serie debe ser uno de {TIPOS_DE_SERIE} o None")
    PROVEEDORES[nombre] = Proveedor(nombre, descargar, tipo_serie, descripcion)


# Los incluidos ya aplican `_limpiar` con la zona de su bolsa. `ya_limpio` no se puede pedir desde
# `registrar_proveedor`: un proveedor externo siempre pasa por la limpieza.
for _p in (Proveedor("yahoo", descargar_yahoo, None, "Yahoo Finance (futuro continuo sin ajustar, índices, cripto)", True),
           Proveedor("fred", descargar_fred, "contado", "FRED, Reserva Federal (solo cierres)", True),
           Proveedor("csv", descargar_csv, "futuro_retroajustado",
                     "Archivo propio en <ATLAS_DATA_DIR>/importados (serie ya retroajustada por ratio)", True)):
    PROVEEDORES[_p.nombre] = _p


def proveedor(nombre: str) -> Proveedor:
    """Proveedor por nombre; la primera vez carga los módulos de ATLAS_PROVEEDORES."""
    global _complementos_cargados, _cargando_complementos, _error_complementos
    with _cerrojo_complementos:                 # `atlas actualizar` descarga con varios hilos
        if not _complementos_cargados and not _cargando_complementos:
            # `_cargando_complementos`: un módulo que al importarse llama a proveedor() (para
            # envolver a uno incluido) vuelve a entrar aquí desde el mismo hilo; no se recarga.
            _cargando_complementos, _error_complementos = True, None
            try:
                for modulo in filter(None, (m.strip() for m in os.environ.get("ATLAS_PROVEEDORES", "").split(","))):
                    try:
                        importlib.import_module(modulo)
                    except Exception as exc:
                        _error_complementos = (f"no se pudo cargar el módulo de proveedores {modulo!r} "
                                               f"(ATLAS_PROVEEDORES): {type(exc).__name__}: {exc}")
                        break
            finally:
                _cargando_complementos = False
            _complementos_cargados = True       # también si falló: no se reintenta en cada serie
        if _error_complementos and not _cargando_complementos:
            raise ErrorPrecios(_error_complementos)
    if nombre not in PROVEEDORES:
        raise ErrorPrecios(f"proveedor de precios desconocido: {nombre!r} (disponibles: {sorted(PROVEEDORES)})")
    return PROVEEDORES[nombre]


# Claves de los metadatos que pone ATLAS: lo que diga el proveedor con esos nombres no las pisa.
_CLAVES_RESERVADAS = ("fuente", "filas", "actualizado_utc", "tipo_serie", "desde", "hasta", "filas_recibidas")


def _normalizar_externo(df: pd.DataFrame, info: dict) -> tuple[pd.DataFrame, dict]:
    """Deja lo que entrega un proveedor externo en el formato y con las garantías de los incluidos."""
    if df is None or "fecha" not in df.columns or "cierre" not in df.columns:
        raise ErrorPrecios("el proveedor debe devolver al menos las columnas fecha y cierre")
    info = {k: v for k, v in info.items() if k not in _CLAVES_RESERVADAS}
    if pd.api.types.is_numeric_dtype(df["fecha"]):
        raise ErrorPrecios("el proveedor entrega fechas numéricas; deben ser fechas (AAAA-MM-DD)")
    try:
        marcas = pd.to_datetime(df["fecha"], errors="coerce")
    except (ValueError, TypeError) as exc:
        raise ErrorPrecios(f"el proveedor entrega fechas que no se pueden leer: {exc}") from None
    con_fecha = marcas.notna().to_numpy()
    con_hora = con_fecha & (marcas != marcas.dt.normalize()).to_numpy()
    if con_hora.any():
        # no se adivina la sesión: una barra sellada a las 17:00 de la víspera es la sesión de hoy
        raise ErrorPrecios(f"el proveedor entrega fechas con hora (por ejemplo {marcas[con_hora].iloc[0]}): "
                           f"debe entregar la fecha de la sesión, sin hora")
    limpio = pd.DataFrame({"fecha": marcas.dt.date})
    for col in COLUMNAS[1:]:
        limpio[col] = pd.to_numeric(df[col], errors="coerce").to_numpy() if col in df.columns else np.nan
    limpio = limpio[con_fecha]
    try:
        zona = ZoneInfo(info.get("zona_horaria") or "America/New_York")
    except Exception:
        raise ErrorPrecios(f"zona_horaria no válida: {info.get('zona_horaria')!r}") from None
    info.setdefault("zona_horaria", str(zona))
    df_limpio, info = _limpiar(limpio, datetime.now(zona).date(), info)
    info["descartadas_sin_fecha"] = int((~con_fecha).sum())
    info["filas_recibidas"] = int(len(con_fecha))
    return df_limpio, info


def _tipo_de_serie(prov: Proveedor, info: dict) -> str:
    if prov.tipo_serie:
        return prov.tipo_serie
    # acciones y ETF (universo.yaml) son contado: no tienen cambios de contrato
    return "contado" if info.get("tipo") in ("INDEX", "CRYPTOCURRENCY", "CURRENCY", "EQUITY", "ETF") else "futuro"


MIN_FRACCION_HISTORIA = 0.9      # una descarga con menos del 90 % de las barras de la caché se rechaza


def actualizar(serie: Serie) -> dict:
    """Descarga la serie completa y sustituye la caché (si falla, se conserva la anterior)."""
    nombre = f"{serie.proveedor}_{serie.simbolo}"
    previo = almacen.metadatos("precios", nombre)
    try:
        prov = proveedor(serie.proveedor)
        df, info = prov.descargar(serie.simbolo)
        if not prov.ya_limpio:                  # proveedor externo: mismas reglas de honestidad de datos
            df, info = _normalizar_externo(df, dict(info or {}))
        df = df[COLUMNAS]
        info = {**info, "desde": str(df["fecha"].iloc[0]), "hasta": str(df["fecha"].iloc[-1])}
        if previo.get("desde") and previo.get("filas"):
            if info["desde"] > previo["desde"] or len(df) < MIN_FRACCION_HISTORIA * previo["filas"]:
                raise ErrorPrecios(f"descarga incompleta ({len(df)} barras desde {info['desde']}; "
                                   f"la caché tiene {previo['filas']} desde {previo['desde']})")
        almacen.guardar("precios", nombre, df.assign(fecha=df["fecha"].astype(str)),
                        fuente=f"{serie.proveedor}:{serie.simbolo}", tipo_serie=_tipo_de_serie(prov, info), **info)
    except Exception as exc:
        return {"estado": "error_se_conserva_cache" if previo else "error",
                "detalle": f"{type(exc).__name__}: {exc}"[:200], "hasta": previo.get("hasta")}
    salida = {"estado": "ok", "barras": int(len(df)), "desde": info["desde"], "hasta": info["hasta"]}
    if info.get("descartadas_cierre_no_positivo"):
        # una serie retroajustada por DIFERENCIA puede tener precios <= 0 (y el petróleo cerró en
        # negativo el 20-abr-2020): se descartan y se avisa.
        # Los cierres nulos (festivos de Yahoo o de FRED) son normales y no dan aviso.
        salida["aviso"] = (f"{info['descartadas_cierre_no_positivo']} barras descartadas por cierre cero o "
                           f"negativo (no se puede calcular un porcentaje sobre ellas)")
    return salida


def cargar(serie: Serie, catalogo: Catalogo | None = None, corte: date | None = None,
           ajustar_roll: bool = True) -> pd.DataFrame | None:
    """Serie desde la caché: columnas fecha, apertura, maximo, minimo, cierre.

    - quita las barras excluidas por declaración,
    - retroajusta por ratio los saltos de roll de los futuros continuos SIN ajustar (rolls.py);
      una serie que el proveedor ya entrega retroajustada no se toca,
    - invierte (1/x) si la serie lo pide,
    - con `corte`, deja solo las barras con fecha < corte.
    """
    df = almacen.cargar("precios", f"{serie.proveedor}_{serie.simbolo}")
    if df is None:
        return None
    df["fecha"] = pd.to_datetime(df["fecha"]).dt.date
    if catalogo is not None:
        fuera = {date.fromisoformat(e["fecha"]) for e in catalogo.exclusiones
                 if e["proveedor"] == serie.proveedor and e["simbolo"] == serie.simbolo}
        if fuera:
            df = df[~df["fecha"].isin(fuera)]
    df = df.sort_values("fecha").reset_index(drop=True)
    if ajustar_roll and _tipo_guardado(serie) == "futuro" and rolls.regla_de(serie.simbolo) is not None:
        df, _ = rolls.ajustar(df, serie.simbolo)
    if serie.invertir:
        def inv(col):
            return 1.0 / col.where(col > 0)
        df = df.assign(apertura=inv(df["apertura"]), cierre=inv(df["cierre"]),
                       maximo=inv(df["minimo"]), minimo=inv(df["maximo"]))
    if corte is not None:
        df = df[df["fecha"] < corte]
    return df.reset_index(drop=True)


def _tipo_guardado(serie: Serie) -> str | None:
    """Tipo de serie anotado al descargar (cachés antiguas sin anotar: se deduce del símbolo)."""
    tipo = almacen.metadatos("precios", f"{serie.proveedor}_{serie.simbolo}").get("tipo_serie")
    if tipo is None and serie.simbolo.upper().endswith("=F"):
        tipo = "futuro"
    return tipo


CALIDAD_PARCIAL = "futuro_continuo_ajuste_parcial_de_roll"
CALIDAD_PROVEEDOR = "futuro_retroajustado_por_el_proveedor"


def calidad(serie: Serie) -> dict:
    """Tipo de serie, para declararlo en el resultado."""
    meta = almacen.metadatos("precios", f"{serie.proveedor}_{serie.simbolo}")
    tipo = _tipo_guardado(serie)
    if tipo == "futuro_retroajustado":
        tipo = CALIDAD_PROVEEDOR
    elif tipo == "futuro":
        regla = rolls.regla_de(serie.simbolo)
        if regla is None:
            tipo = "futuro_continuo_sin_ajuste_de_roll"
        elif regla.perfil == "curva_plana":
            tipo = "futuro_continuo_curva_plana_casi_sin_ajuste_de_roll"
        else:
            tipo = CALIDAD_PARCIAL
    return {"fuente": serie.clave, "calidad": tipo, "hasta": meta.get("hasta")}
