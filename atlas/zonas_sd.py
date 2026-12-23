"""Detector cuantitativo de zonas de oferta y demanda (Paso 2, Two Mechanical Steps).

Patrones: RBR / DBR = demanda; RBD / DBD = oferta.
Filtros mecánicos de Bernd + puntuación:
  * base de 1 a 6 velas de indecisión
  * salida explosiva (múltiplos de ATR y ratio de cuerpo)
  * frescura (toques / mitigación posteriores)
  * margen de beneficio >= 1:3 desde proximal hasta el pico de salida o la zona opuesta
  * llegada (contra-tendencia o HTF lateral): llegada empinada, sin zona opuesta en medio, >= 1:2
  * stop: 33 % del tamaño de la zona más allá de la distal, nunca sobre la distal
  * objetivo: zona opuesta o mínimo 3R

No inventa precios: trabaja solo con la serie OHLCV que se le pasa.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd

from .marcos import marca_json, unix_de

ATR_PERIODO = 14
BASE_MIN, BASE_MAX = 1, 6
CUERPO_BASE_MAX = 0.55          # cuerpo / rango: vela de indecisión
CUERPO_IMPULSO_MIN = 0.50       # cuerpo / rango de la salida
SALIDA_ATR_MIN = 1.15           # rango de la vela de salida en ATR
SALIDA_CUERPO_ATR_MIN = 0.70
MARGEN_MIN = 3.0                # profit margin obligatorio
LLEGADA_MIN = 2.0               # arrival filter
BUFFER_ZONA = 0.33              # 33 % más allá de la distal
FRESCA_MAX_TOQUES = 0
APENAS_MAX_TOQUES = 1


@dataclass
class ZonaSD:
    tipo: str                      # demanda | oferta
    patron: str                    # RBR | DBR | RBD | DBD
    proximal: float
    distal: float
    entrada: float
    stop: float
    objetivo: float
    rr: float
    calidad: int
    tier: str                      # A+ | A | B | C
    fresca: bool
    toques: int
    mitigada: bool
    rota: bool
    base_velas: int
    salida_atr: float
    salida_cuerpo: float
    margen_ok: bool
    llegada_ok: bool
    llegada_rr: float
    cubierta_htf: bool
    tiempo_inicio: str
    tiempo_fin: str
    tiempo_salida: str
    unix_inicio: int
    unix_fin: int
    indice_base_inicio: int
    indice_base_fin: int
    indice_salida: int
    motivo: str = ""
    extras: dict = field(default_factory=dict)

    def a_dict(self) -> dict:
        d = asdict(self)
        extras = d.pop("extras", {})
        d.update(extras)
        return d


def atr(df: pd.DataFrame, periodo: int = ATR_PERIODO) -> np.ndarray:
    high = df["maximo"].to_numpy(dtype=float)
    low = df["minimo"].to_numpy(dtype=float)
    close = df["cierre"].to_numpy(dtype=float)
    prev = np.roll(close, 1)
    prev[0] = close[0]
    tr = np.maximum(high - low, np.maximum(np.abs(high - prev), np.abs(low - prev)))
    out = np.full_like(tr, np.nan)
    if len(tr) < periodo:
        if len(tr):
            out[:] = np.nanmean(tr)
        return out
    out[periodo - 1] = np.mean(tr[:periodo])
    alpha = 1.0 / periodo
    for i in range(periodo, len(tr)):
        out[i] = out[i - 1] * (1 - alpha) + tr[i] * alpha
    # relleno inicial con la primera ATR válida para no dejar NaN en el detector
    primera = out[periodo - 1]
    out[:periodo - 1] = primera
    return out


def _ohlc(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in ("apertura", "maximo", "minimo", "cierre"):
        if col not in out.columns:
            raise ValueError(f"falta columna {col}")
        out[col] = pd.to_numeric(out[col], errors="coerce")
    if "tiempo" not in out.columns:
        if "fecha" in out.columns:
            out["tiempo"] = out["fecha"]
        else:
            out["tiempo"] = np.arange(len(out))
    out = out.dropna(subset=["maximo", "minimo", "cierre"]).reset_index(drop=True)
    # si falta apertura, se usa el cierre anterior (nunca se inventa un rango)
    if out["apertura"].isna().any():
        prev = out["cierre"].shift(1)
        out["apertura"] = out["apertura"].fillna(prev).fillna(out["cierre"])
    return out


def _cuerpo(o, c) -> float:
    return abs(float(c) - float(o))


def _rango(h, l) -> float:
    return max(float(h) - float(l), 1e-12)


def _es_base(o, h, l, c, atr_i) -> bool:
    cuerpo = _cuerpo(o, c)
    rango = _rango(h, l)
    if rango <= 0:
        return True
    return (cuerpo / rango) <= CUERPO_BASE_MAX and cuerpo <= 0.85 * max(atr_i, 1e-12)


def _es_alcista(o, c) -> bool:
    return float(c) > float(o)


def _es_bajista(o, c) -> bool:
    return float(c) < float(o)


def _impulso_alcista(o, h, l, c, atr_i) -> bool:
    cuerpo = float(c) - float(o)
    rango = _rango(h, l)
    if cuerpo <= 0:
        return False
    return (cuerpo / rango) >= CUERPO_IMPULSO_MIN and (
        rango >= SALIDA_ATR_MIN * atr_i or cuerpo >= SALIDA_CUERPO_ATR_MIN * atr_i
    )


def _impulso_bajista(o, h, l, c, atr_i) -> bool:
    cuerpo = float(o) - float(c)
    rango = _rango(h, l)
    if cuerpo <= 0:
        return False
    return (cuerpo / rango) >= CUERPO_IMPULSO_MIN and (
        rango >= SALIDA_ATR_MIN * atr_i or cuerpo >= SALIDA_CUERPO_ATR_MIN * atr_i
    )


def _tendencia(df: pd.DataFrame, atrs: np.ndarray) -> str:
    """alcista / bajista / lateral según pendiente de cierres en ATR."""
    if len(df) < 20:
        return "lateral"
    cierres = df["cierre"].to_numpy(dtype=float)
    ventana = min(40, len(cierres))
    y = cierres[-ventana:]
    x = np.arange(ventana, dtype=float)
    pendiente = np.polyfit(x, y, 1)[0]
    atr_med = float(np.nanmedian(atrs[-ventana:])) or 1e-12
    fuerza = pendiente * ventana / atr_med
    if fuerza >= 1.2:
        return "alcista"
    if fuerza <= -1.2:
        return "bajista"
    return "lateral"


def _toques_y_estado(df: pd.DataFrame, i_fin: int, proximal: float, distal: float, demanda: bool):
    """Cuenta toques posteriores a la salida. Rota si un cierre atraviesa la distal."""
    toques = 0
    rota = False
    mitigada = False
    n = len(df)
    for i in range(i_fin + 1, n):
        h, l, c = float(df.at[i, "maximo"]), float(df.at[i, "minimo"]), float(df.at[i, "cierre"])
        if demanda:
            if c < distal:
                rota = True
                break
            if l <= proximal:
                toques += 1
                if l <= (proximal + distal) / 2:
                    mitigada = True
        else:
            if c > distal:
                rota = True
                break
            if h >= proximal:
                toques += 1
                if h >= (proximal + distal) / 2:
                    mitigada = True
    return toques, mitigada, rota


def _pico_salida(df: pd.DataFrame, i_salida: int, demanda: bool) -> float:
    """Extremo del impulso de salida hasta el primer retroceso relevante."""
    n = len(df)
    if demanda:
        pico = float(df.at[i_salida, "maximo"])
        for i in range(i_salida, n):
            pico = max(pico, float(df.at[i, "maximo"]))
            # retroceso: cierre por debajo del mínimo de la vela de salida
            if i > i_salida and float(df.at[i, "cierre"]) < float(df.at[i_salida, "minimo"]):
                break
        return pico
    piso = float(df.at[i_salida, "minimo"])
    for i in range(i_salida, n):
        piso = min(piso, float(df.at[i, "minimo"]))
        if i > i_salida and float(df.at[i, "cierre"]) > float(df.at[i_salida, "maximo"]):
            break
    return piso


def _llegada(df: pd.DataFrame, i_base: int, proximal: float, riesgo: float, demanda: bool, atrs: np.ndarray) -> tuple[float, bool, str]:
    """Mide el recorrido de llegada hasta la zona, en múltiplos de R, y si es empinada."""
    if i_base <= 1 or riesgo <= 0:
        return 0.0, False, "sin_recorrido"
    inicio = max(0, i_base - 24)
    if demanda:
        origen = float(df.loc[inicio:i_base - 1, "maximo"].max())
        recorrido = origen - proximal
        # empinada: el tramo de llegada cubre el recorrido en pocas velas y con cuerpos a favor
        tramo = df.loc[inicio:i_base - 1]
        bajistas = int((tramo["cierre"] < tramo["apertura"]).sum())
        limpia = bajistas >= max(2, int(0.45 * len(tramo)))
    else:
        origen = float(df.loc[inicio:i_base - 1, "minimo"].min())
        recorrido = proximal - origen
        tramo = df.loc[inicio:i_base - 1]
        alcistas = int((tramo["cierre"] > tramo["apertura"]).sum())
        limpia = alcistas >= max(2, int(0.45 * len(tramo)))
    rr = recorrido / riesgo if riesgo else 0.0
    atr_med = float(np.nanmedian(atrs[inicio:i_base])) or 1e-12
    empinada = recorrido >= 1.6 * atr_med
    ok = rr >= LLEGADA_MIN and limpia and empinada
    motivo = "llegada_limpia" if ok else "llegada_insuficiente"
    return float(rr), bool(ok), motivo


def _calidad(z: dict) -> tuple[int, str]:
    score = 0
    if z["rota"]:
        return 0, "C"
    if z["toques"] == 0:
        score += 25
    elif z["toques"] == 1:
        score += 16
    elif z["toques"] == 2:
        score += 8
    if z["salida_atr"] >= 2.0:
        score += 20
    elif z["salida_atr"] >= 1.5:
        score += 15
    elif z["salida_atr"] >= SALIDA_ATR_MIN:
        score += 10
    if 1 <= z["base_velas"] <= 3:
        score += 15
    elif z["base_velas"] <= 6:
        score += 10
    if z["rr"] >= 4.0:
        score += 15
    elif z["rr"] >= 3.0:
        score += 12
    elif z["rr"] >= 2.0:
        score += 6
    if z["cubierta_htf"]:
        score += 15
    if z["llegada_ok"]:
        score += 10
    elif z["llegada_rr"] >= 2.0:
        score += 5
    score = int(max(0, min(100, score)))
    if (score >= 80 and z["margen_ok"] and z["toques"] <= 1 and not z["rota"]
            and z["cubierta_htf"]):
        tier = "A+"
    elif score >= 65 and z["margen_ok"] and z["toques"] <= 2 and not z["rota"]:
        tier = "A"
    elif score >= 48 and z["rr"] >= 2.0 and not z["rota"]:
        tier = "B"
    else:
        tier = "C"
    return score, tier


def detectar_zonas(df: pd.DataFrame, zonas_htf: list[ZonaSD] | None = None,
                   tendencia_htf: str | None = None) -> list[ZonaSD]:
    """Detecta zonas en una serie OHLCV ya remuestreada al marco pedido."""
    datos = _ohlc(df)
    if len(datos) < ATR_PERIODO + BASE_MAX + 4:
        return []
    atrs = atr(datos)
    tendencia = tendencia_htf or _tendencia(datos, atrs)
    n = len(datos)
    candidatas: list[dict] = []

    i = 2
    while i < n - 2:
        atr_i = float(atrs[i]) if np.isfinite(atrs[i]) and atrs[i] > 0 else float(np.nanmedian(atrs))
        # localizar una base que empiece en i
        if not _es_base(datos.at[i, "apertura"], datos.at[i, "maximo"], datos.at[i, "minimo"],
                        datos.at[i, "cierre"], atr_i):
            i += 1
            continue
        j = i
        while j + 1 < n and (j - i + 1) < BASE_MAX:
            atr_j = float(atrs[j + 1]) if np.isfinite(atrs[j + 1]) else atr_i
            if _es_base(datos.at[j + 1, "apertura"], datos.at[j + 1, "maximo"], datos.at[j + 1, "minimo"],
                        datos.at[j + 1, "cierre"], atr_j):
                j += 1
            else:
                break
        base_len = j - i + 1
        if not (BASE_MIN <= base_len <= BASE_MAX) or j + 1 >= n:
            i += 1
            continue
        # pata de entrada: 1-3 velas anteriores
        k0 = max(0, i - 3)
        prev = datos.loc[k0:i - 1]
        if prev.empty:
            i = j + 1
            continue
        neto_prev = float(prev["cierre"].iloc[-1] - prev["apertura"].iloc[0])
        # salida: primera vela impulsiva después de la base (hasta 2 velas)
        salida = None
        sentido = None
        for s in range(j + 1, min(n, j + 3)):
            atr_s = float(atrs[s]) if np.isfinite(atrs[s]) else atr_i
            o, h, l, c = (datos.at[s, "apertura"], datos.at[s, "maximo"],
                          datos.at[s, "minimo"], datos.at[s, "cierre"])
            if _impulso_alcista(o, h, l, c, atr_s):
                salida, sentido = s, "alcista"
                break
            if _impulso_bajista(o, h, l, c, atr_s):
                salida, sentido = s, "bajista"
                break
        if salida is None:
            i = j + 1
            continue

        base = datos.loc[i:j]
        if sentido == "alcista":
            tipo = "demanda"
            patron = "RBR" if neto_prev > 0 else "DBR"
            proximal = float(base["maximo"].max())
            distal = float(base["minimo"].min())
        else:
            tipo = "oferta"
            patron = "DBD" if neto_prev < 0 else "RBD"
            proximal = float(base["minimo"].min())
            distal = float(base["maximo"].max())
        if abs(proximal - distal) <= 0:
            i = j + 1
            continue

        atr_s = float(atrs[salida]) if np.isfinite(atrs[salida]) else atr_i
        rango_s = _rango(datos.at[salida, "maximo"], datos.at[salida, "minimo"])
        cuerpo_s = _cuerpo(datos.at[salida, "apertura"], datos.at[salida, "cierre"])
        candidatas.append({
            "tipo": tipo, "patron": patron, "proximal": proximal, "distal": distal,
            "i": i, "j": j, "salida": salida, "base_velas": base_len,
            "salida_atr": rango_s / max(atr_s, 1e-12),
            "salida_cuerpo": cuerpo_s / max(rango_s, 1e-12),
            "atr": atr_s,
        })
        i = j + 1

    # construir zonas con filtros de frescura, margen y llegada
    zonas: list[ZonaSD] = []
    for c in candidatas:
        demanda = c["tipo"] == "demanda"
        proximal, distal = c["proximal"], c["distal"]
        alto = abs(proximal - distal)
        buffer = max(BUFFER_ZONA * alto, 0.10 * c["atr"])
        if demanda:
            entrada = proximal
            stop = distal - buffer
        else:
            entrada = proximal
            stop = distal + buffer
        riesgo = abs(entrada - stop)
        if riesgo <= 0:
            continue
        pico = _pico_salida(datos, c["salida"], demanda)
        # objetivo provisional: pico de salida; luego se recorta a la zona opuesta
        if demanda:
            objetivo = max(pico, entrada + MARGEN_MIN * riesgo)
        else:
            objetivo = min(pico, entrada - MARGEN_MIN * riesgo)
        toques, mitigada, rota = _toques_y_estado(datos, c["salida"], proximal, distal, demanda)
        zonas.append(ZonaSD(
            tipo=c["tipo"], patron=c["patron"], proximal=proximal, distal=distal,
            entrada=entrada, stop=stop, objetivo=objetivo, rr=0.0, calidad=0, tier="C",
            fresca=toques <= FRESCA_MAX_TOQUES, toques=toques, mitigada=mitigada, rota=rota,
            base_velas=c["base_velas"], salida_atr=round(c["salida_atr"], 3),
            salida_cuerpo=round(c["salida_cuerpo"], 3), margen_ok=False, llegada_ok=False,
            llegada_rr=0.0, cubierta_htf=False,
            tiempo_inicio=marca_json(datos.at[c["i"], "tiempo"]),
            tiempo_fin=marca_json(datos.at[c["j"], "tiempo"]),
            tiempo_salida=marca_json(datos.at[c["salida"], "tiempo"]),
            unix_inicio=unix_de(datos.at[c["i"], "tiempo"]),
            unix_fin=unix_de(datos.at[c["salida"], "tiempo"]),
            indice_base_inicio=c["i"], indice_base_fin=c["j"], indice_salida=c["salida"],
        ))

    # objetivos vs zona opuesta más cercana aún no rota
    vivas = [z for z in zonas if not z.rota]
    for z in zonas:
        riesgo = abs(z.entrada - z.stop)
        if z.tipo == "demanda":
            opuestas = [o for o in vivas if o.tipo == "oferta" and o.proximal > z.entrada
                        and o.indice_salida >= z.indice_salida]
            if opuestas:
                techo = min(o.proximal for o in opuestas)
                z.objetivo = min(z.objetivo, techo) if z.objetivo > z.entrada else techo
                # si el pico queda más allá, el TP institucional es la zona opuesta
                z.objetivo = techo
            recompensa = z.objetivo - z.entrada
        else:
            opuestas = [o for o in vivas if o.tipo == "demanda" and o.proximal < z.entrada
                        and o.indice_salida >= z.indice_salida]
            if opuestas:
                suelo = max(o.proximal for o in opuestas)
                z.objetivo = suelo
            recompensa = z.entrada - z.objetivo
        z.rr = round(recompensa / riesgo, 3) if riesgo else 0.0
        z.margen_ok = z.rr >= MARGEN_MIN
        llegada_rr, llegada_ok, motivo_llegada = _llegada(
            datos, z.indice_base_inicio, z.proximal, riesgo, z.tipo == "demanda", atrs)
        z.llegada_rr = round(llegada_rr, 3)
        # a favor de tendencia HTF: la llegada no es obligatoria; contra o lateral: sí
        a_favor = ((z.tipo == "demanda" and tendencia == "alcista")
                   or (z.tipo == "oferta" and tendencia == "bajista"))
        z.llegada_ok = True if a_favor else llegada_ok
        z.motivo = motivo_llegada if not a_favor else "a_favor_tendencia"
        if zonas_htf:
            z.cubierta_htf = _cubierta(z, zonas_htf)
        score, tier = _calidad({
            "rota": z.rota, "toques": z.toques, "salida_atr": z.salida_atr,
            "base_velas": z.base_velas, "rr": z.rr, "cubierta_htf": z.cubierta_htf,
            "llegada_ok": z.llegada_ok, "llegada_rr": z.llegada_rr, "margen_ok": z.margen_ok,
        })
        # sin margen 1:3 no puede ser A+/A
        if not z.margen_ok and tier in ("A+", "A"):
            tier = "B" if z.rr >= 2.0 else "C"
        if not z.llegada_ok and tendencia in ("lateral",) and tier == "A+":
            tier = "A"
        z.calidad, z.tier = score, tier

    zonas.sort(key=lambda z: (z.rota, -z.calidad, z.indice_salida))
    return zonas


def _cubierta(z: ZonaSD, htf: list[ZonaSD]) -> bool:
    for h in htf:
        if h.rota or h.tipo != z.tipo:
            continue
        lo, hi = sorted((h.proximal, h.distal))
        # la zona LTF debe solaparse con la HTF (cobertura / location)
        zlo, zhi = sorted((z.proximal, z.distal))
        if zhi >= lo and zlo <= hi:
            return True
    return False


def zona_operable(z: ZonaSD) -> bool:
    """Setup que puede pintarse como candidato: no rota, margen 1:3, tier A+/A/B."""
    return (not z.rota) and z.margen_ok and z.tier in ("A+", "A", "B") and z.llegada_ok


def precio_en_zona(z: ZonaSD, precio: float, holgura: float = 0.15) -> bool:
    lo, hi = sorted((z.proximal, z.distal))
    alto = hi - lo
    return (lo - holgura * alto) <= precio <= (hi + holgura * alto)


def serie_a_velas(df: pd.DataFrame) -> list[dict]:
    datos = _ohlc(df)
    velas = []
    for _, r in datos.iterrows():
        velas.append({
            "time": unix_de(r["tiempo"]),
            "tiempo": marca_json(r["tiempo"]),
            "open": float(r["apertura"]),
            "high": float(r["maximo"]),
            "low": float(r["minimo"]),
            "close": float(r["cierre"]),
        })
    return velas
