"""Ciclo electoral de EE. UU. para índices (ronda 4, punto 2): dato informativo por defecto.

Fase del año según el ciclo presidencial de 4 años:
    año de elecciones presidenciales (2024, 2028...)  -> presidencial
    año siguiente                                      -> postelectoral
    dos años después (2026, 2030...)                   -> midterm
    tres años después                                  -> preelectoral

Las ventanas (fase, desde, hasta MM-DD, dirección, dato y fuente) están en reglas_sesgo.yaml,
`perfil_indices.ciclo_electoral.ventanas`. Con `vota: false` (por defecto) solo se informa.
"""
from __future__ import annotations

from datetime import date

FASES = {0: "presidencial", 1: "postelectoral", 2: "midterm", 3: "preelectoral"}


def fase(anio: int) -> str:
    return FASES[anio % 4]


def ciclo_electoral(corte: date, reglas_ciclo: dict) -> dict:
    """Fase del año de `corte` y ventanas del ciclo que lo contienen (sin mirar el futuro: solo el calendario)."""
    f = fase(corte.year)
    activas = []
    for v in reglas_ciclo.get("ventanas") or []:
        if v["fase"] != f:
            continue
        desde = date.fromisoformat(f"{corte.year}-{v['desde']}")
        hasta = date.fromisoformat(f"{corte.year}-{v['hasta']}")
        if desde <= corte <= hasta:
            activas.append({"nombre": v["nombre"], "desde": str(desde), "hasta": str(hasta),
                            "direccion": v["direccion"], "dato": v.get("dato"), "fuente": v["fuente"]})
    direcciones = {v["direccion"] for v in activas}
    return {"anio": corte.year, "fase": f, "ventanas_activas": activas, "vota": bool(reglas_ciclo.get("vota")),
            "direccion": direcciones.pop() if len(direcciones) == 1 else None,
            "conflicto": len(direcciones) > 1}
