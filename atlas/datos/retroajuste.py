"""De retroajuste POR DIFERENCIA a retroajuste POR RATIO.

Por qué hace falta. Los proveedores de futuros continuos (Norgate y casi todos) entregan la serie
retroajustada sumando o restando el salto de cada cambio de contrato («por diferencia»,
«aritmética» o «Panamá»). Esa serie conserva los movimientos en PUNTOS, pero no en PORCENTAJE:
los precios antiguos quedan desplazados y pueden llegar a ser cero o negativos. ATLAS mide todo
en porcentaje (casos COT, estacionalidad, valoración), así que necesita el ajuste por ratio, en
el que cada tramo antiguo se MULTIPLICA por un factor y el % diario es el del contrato que se
tenía ese día.

Cómo se hace sin inventar nada. Si el proveedor da también el continuo SIN ajustar, la resta

    D(t) = cierre_por_diferencia(t) - cierre_sin_ajustar(t)

es constante entre dos cambios de contrato y solo cambia en ellos. En el cambio entre el día
t-1 y el día t, el salto g = D(t-1) - D(t) es exactamente «precio del contrato nuevo menos precio
del viejo» el día t-1. El factor de ese cambio es (cierre_sin_ajustar(t-1) + g) / cierre_sin_ajustar(t-1)
y todo lo anterior se multiplica por él. No hay heurística: las fechas y los saltos de los
cambios de contrato salen de las dos series del proveedor.

SUPUESTO (sin verificar contra ningún proveedor real). El cálculo es exacto si el proveedor mide
el salto con los cierres del ÚLTIMO DÍA DEL CONTRATO VIEJO (el día t-1), que es la convención
habitual. Si lo midiera el primer día del contrato nuevo, el % del día de cambio de contrato
quedaría mal (del orden de milésimas ese día; el resto de días no cambia). La primera vez que se
use un proveedor hay que comparar el % de un día de roll con el del contrato suelto.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

COLUMNAS = ["fecha", "apertura", "maximo", "minimo", "cierre"]

# Un cambio de D menor que esta fracción del precio es ruido de coma flotante (float32 tiene 7
# cifras: ruido relativo de unos 1e-7), no un cambio de contrato. Es RELATIVA al precio, también
# con precios menores que 1 (el yen cotiza a 0,0065 con un tick de 5e-7, un 0,008 % del precio).
# Un salto real menor que esta fracción se ignoraría, pero no cambiaría el % en nada apreciable.
TOLERANCIA_RELATIVA = 2e-6


class ErrorRetroajuste(ValueError):
    """Las dos series no permiten calcular el ajuste por ratio (se dice por qué)."""


def ratio_desde_diferencia(sin_ajustar: pd.DataFrame, por_diferencia: pd.DataFrame,
                           tolerancia: float = TOLERANCIA_RELATIVA) -> tuple[pd.DataFrame, list[dict]]:
    """Serie retroajustada por ratio a partir del continuo sin ajustar y del ajustado por diferencia.

    Las dos series deben tener exactamente las mismas fechas (si no, no son la misma serie y se
    rechaza: no se rellena ni se interpola). Devuelve (barras, cambios de contrato detectados).
    """
    for nombre, df in (("sin ajustar", sin_ajustar), ("ajustada por diferencia", por_diferencia)):
        if df is None or "fecha" not in df.columns or "cierre" not in df.columns:
            raise ErrorRetroajuste(f"la serie {nombre} debe tener al menos las columnas fecha y cierre")
    a = sin_ajustar.copy()
    for col in COLUMNAS[1:]:
        a[col] = pd.to_numeric(a[col], errors="coerce") if col in a.columns else np.nan
    a["fecha"] = pd.to_datetime(a["fecha"]).dt.date
    a = a[COLUMNAS].dropna(subset=["cierre"]).drop_duplicates("fecha", keep="last").sort_values("fecha")
    b = pd.DataFrame({"fecha": pd.to_datetime(por_diferencia["fecha"]).dt.date,
                      "cierre_dif": pd.to_numeric(por_diferencia["cierre"], errors="coerce")})
    if "apertura" in por_diferencia.columns:
        b["apertura_dif"] = pd.to_numeric(por_diferencia["apertura"], errors="coerce")
    b = b.dropna(subset=["cierre_dif"]).drop_duplicates("fecha", keep="last").sort_values("fecha")
    solo_a, solo_b = set(a["fecha"]) - set(b["fecha"]), set(b["fecha"]) - set(a["fecha"])
    if solo_a or solo_b:
        raise ErrorRetroajuste(
            f"las dos series no tienen las mismas fechas ({len(solo_a)} solo en la serie sin ajustar, "
            f"{len(solo_b)} solo en la ajustada; por ejemplo {sorted(solo_a | solo_b)[0]})")
    cruce = a.merge(b, on="fecha").reset_index(drop=True)
    if len(cruce) < 2:
        raise ErrorRetroajuste("hacen falta al menos dos barras")

    cierre = cruce["cierre"].to_numpy(dtype=float)
    d = cruce["cierre_dif"].to_numpy(dtype=float) - cierre
    escala = np.maximum(np.abs(cierre), 1e-12)
    if "apertura_dif" in cruce.columns:
        # misma serie con distinto ajuste: el desplazamiento del día es el mismo en toda la barra
        d_apertura = (cruce["apertura_dif"] - cruce["apertura"]).to_numpy(dtype=float)
        comparables = np.isfinite(d_apertura)
        distintos = comparables & (np.abs(d_apertura - d) > 10 * tolerancia * escala)
        if comparables.any() and distintos.sum() > 0.01 * comparables.sum():
            raise ErrorRetroajuste(
                f"las dos series no son el mismo continuo con distinto ajuste: en {int(distintos.sum())} "
                f"barras el desplazamiento de la apertura no coincide con el del cierre")

    n = len(cruce)
    salto = np.zeros(n, dtype=bool)
    salto[1:] = np.abs(np.diff(d)) > tolerancia * np.maximum(escala[1:], escala[:-1])
    factor = np.ones(n)
    acumulado, cambios = 1.0, []
    for t in range(n - 1, 0, -1):
        factor[t] = acumulado
        if salto[t]:
            g = d[t - 1] - d[t]                 # contrato nuevo menos contrato viejo, el día t-1
            if cierre[t - 1] <= 0 or cierre[t - 1] + g <= 0:
                raise ErrorRetroajuste(
                    f"cambio de contrato el {cruce['fecha'].iloc[t]} con precio no positivo "
                    f"({cierre[t - 1]:g} y {cierre[t - 1] + g:g}): no se puede ajustar por ratio")
            f = (cierre[t - 1] + g) / cierre[t - 1]
            acumulado *= f
            cambios.append({"fecha": cruce["fecha"].iloc[t], "salto": float(g), "factor": float(f)})
    factor[0] = acumulado
    salida = pd.DataFrame({"fecha": cruce["fecha"]})
    for col in COLUMNAS[1:]:
        salida[col] = cruce[col].to_numpy(dtype=float) * factor
    return salida, cambios[::-1]
