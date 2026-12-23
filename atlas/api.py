"""API local FastAPI de ATLAS. La usa `atlas serve` y la aplicación de escritorio.

Caché en memoria: cambiar de marco o de activo reutiliza el último cálculo
mientras no cambie la marca de tiempo de los datos.
"""
from __future__ import annotations

import threading
import time
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .config import ActivoDesconocido, cargar_catalogo, cargar_reglas, referencia_reglas
from .escaner_sd import analizar_activo, escanear_sesgos, escanear_setups, universo_escaner
from .estado import estado
from .marcos import MARCOS, MarcoNoValido, normalizar_marco
from .sesgo import sesgo_de
from .universo import cargar_universo, clasificar

app = FastAPI(title="ATLAS", version="0.2.0", docs_url="/api/docs", redoc_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_CACHE: dict[str, tuple[float, Any]] = {}
_CERROJO = threading.Lock()
_TTL = 45.0


def _cache_get(clave: str):
    with _CERROJO:
        hit = _CACHE.get(clave)
        if not hit:
            return None
        ts, valor = hit
        if time.time() - ts > _TTL:
            _CACHE.pop(clave, None)
            return None
        return valor


def _cache_set(clave: str, valor):
    with _CERROJO:
        _CACHE[clave] = (time.time(), valor)
        if len(_CACHE) > 256:
            # recorte simple: borra la entrada más antigua
            antigua = min(_CACHE, key=lambda k: _CACHE[k][0])
            _CACHE.pop(antigua, None)
    return valor


def _envolver(obj: dict) -> dict:
    try:
        obj = {**obj, "reglas": referencia_reglas(cargar_reglas())}
    except Exception as exc:
        obj = {**obj, "reglas": {"estado": "no_validas", "error": str(exc)[:200]}}
    return obj


@app.get("/api/health")
def health():
    try:
        est = estado()
        al_dia = bool(est.get("al_dia"))
    except Exception as exc:
        est, al_dia = {"error": str(exc)[:200]}, False
    cot = ((est.get("cot") or {}) if isinstance(est, dict) else {}).get("ultimo_disponible")
    precios = ((est.get("precios") or {}) if isinstance(est, dict) else {}).get("ultima_barra")
    datos_cargados = bool(cot and precios)
    return _envolver({
        "ok": True,
        "servicio": "atlas",
        "al_dia": al_dia,
        "conectado": True,
        "datos_cargados": datos_cargados,
        "cot_hasta": cot,
        "precios_hasta": precios,
        "estado": est,
        "marcos": list(MARCOS),
    })


@app.get("/api/sesgos")
def sesgos():
    clave = "sesgos"
    hit = _cache_get(clave)
    if hit is not None:
        return hit
    return _cache_set(clave, _envolver(escanear_sesgos()))


@app.get("/api/setups")
def setups(
    tf: str = Query("1D"),
    clase: str | None = Query(None),
    direccion: str | None = Query(None),
    q: str | None = Query(None),
):
    try:
        marco = normalizar_marco(tf)
    except MarcoNoValido as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    clave = f"setups:{marco}:{clase}:{direccion}:{q}"
    hit = _cache_get(clave)
    if hit is not None:
        return hit
    return _cache_set(clave, _envolver(escanear_setups(marco, clase, direccion, q)))


@app.get("/api/chart/{symbol}")
def chart(symbol: str, tf: str = Query("1D")):
    try:
        marco = normalizar_marco(tf)
    except MarcoNoValido as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    clave = f"chart:{symbol}:{marco}"
    hit = _cache_get(clave)
    if hit is not None:
        return hit
    try:
        analisis = analizar_activo(symbol, marco)
    except ActivoDesconocido as exc:
        raise HTTPException(status_code=404, detail=str(exc).strip("'\"")) from exc
    return _cache_set(clave, _envolver(analisis))


@app.get("/api/activo/{symbol}")
def activo(symbol: str, tf: str = Query("1D")):
    try:
        marco = normalizar_marco(tf)
        clas = clasificar(symbol)
        detalle = sesgo_de(symbol)
        chart_data = analizar_activo(symbol, marco)
    except ActivoDesconocido as exc:
        raise HTTPException(status_code=404, detail=str(exc).strip("'\"")) from exc
    except MarcoNoValido as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _envolver({
        "activo": symbol,
        "clasificacion": clas,
        "sesgo": detalle,
        "tecnico": {
            "marco": marco,
            "disponibilidad": chart_data["disponibilidad"],
            "setup": chart_data["setup"],
            "zonas": chart_data["zonas"],
            "paso1": chart_data["paso1"],
        },
    })


@app.get("/api/activos")
def activos():
    clave = "activos"
    hit = _cache_get(clave)
    if hit is not None:
        return hit
    cat, uni = cargar_catalogo(), cargar_universo()
    return _cache_set(clave, _envolver({
        "total_catalogo": len(cat.activos),
        "catalogo": [{"id": a.id, "nombre": a.nombre, "grupo": a.grupo, "clase": "FUT"} for a in cat.activos],
        "universo": universo_escaner(cat, uni),
        "marcos": list(MARCOS),
    }))


def crear_app() -> FastAPI:
    return app


def servir(host: str = "127.0.0.1", puerto: int = 8765) -> None:
    import uvicorn
    uvicorn.run(app, host=host, port=puerto, log_level="info")
