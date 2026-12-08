"""Ronda 6, punto A1: FRED se quedó en el 23-nov en los tipos de cambio DEX*.

Causa comprobada (8-dic-2026): la base de datos de la Reserva Federal que copia FRED (el Data
Download Program de la H.10) tiene «ND» desde el 24-nov, aunque la Reserva publicó sus H.10
semanales del 30-nov y del 7-dic con los datos. Respaldo: completar con esas publicaciones.

Fixtures: tests/fixtures/h10/AAAAMMDD.html, la tabla de datos real de cada publicación.
"""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from atlas.datos import precios
from atlas.datos.precios import ErrorPrecios, completar_con_h10, leer_h10

from .conftest import FIXTURES

CARPETA = FIXTURES / "h10"


def _html(dia: str) -> str:
    return (CARPETA / f"{dia}.html").read_text(encoding="utf-8")


class _Resp:
    def __init__(self, status, text=""):
        self.status_code, self.text = status, text


def _obtener(paginas: dict[str, str], pedidas: list | None = None):
    def obtener(url):
        dia = url.rstrip("/").rsplit("/", 1)[-1]
        if pedidas is not None:
            pedidas.append(dia)
        return _Resp(200, paginas[dia]) if dia in paginas else _Resp(404, "no existe")
    return obtener


def _fred(hasta: str, valores: dict[str, float]) -> pd.DataFrame:
    """Serie FRED mínima ya limpia con los últimos días reales (DEXJPUS)."""
    filas = [(date.fromisoformat(f), v) for f, v in valores.items() if f <= hasta]
    df = pd.DataFrame({"fecha": [f for f, _ in filas], "cierre": [v for _, v in filas]})
    for col in ("apertura", "maximo", "minimo"):
        df[col] = np.nan
    return df[precios.COLUMNAS]


JPY_FRED = {"2026-11-16": 159.65, "2026-11-17": 159.27, "2026-11-18": 159.25, "2026-11-19": 159.76,
            "2026-11-20": 158.76, "2026-11-23": 159.28}
PAGINAS = {d: _html(d) for d in ("20261123", "20261130", "20261207")}


def test_leer_la_tabla_h10_real():
    filas = leer_h10(PAGINAS["20261207"], date(2026, 12, 7))
    assert filas["JAPAN"] == {date(2026, 11, 30): 159.74, date(2026, 12, 1): 160.46, date(2026, 12, 2): 160.95,
                              date(2026, 12, 3): 160.87, date(2026, 12, 4): 160.55}
    assert filas["*EMU MEMBERS"][date(2026, 12, 4)] == 1.0841
    # la semana de Acción de Gracias: el 26-nov es «ND» y no entra
    semana = leer_h10(PAGINAS["20261130"], date(2026, 11, 30))["JAPAN"]
    assert date(2026, 11, 26) not in semana and len(semana) == 4
    assert set(precios.FILAS_H10.values()) <= set(filas)


def test_las_publicaciones_h10_coinciden_con_fred_en_los_dias_comunes():
    """Mismo dato oficial: la H.10 del 23-nov (semana del 16 al 20) es idéntica a lo que tiene FRED."""
    semana = leer_h10(PAGINAS["20261123"], date(2026, 11, 23))["JAPAN"]
    assert {str(f): v for f, v in semana.items()} == {k: v for k, v in JPY_FRED.items() if k != "2026-11-23"}


def test_el_anio_de_las_columnas_sale_de_la_publicacion():
    assert precios._fecha_h10("Dec. 29", date(2027, 1, 4)) == date(2026, 12, 29)
    assert precios._fecha_h10("Jan. 2", date(2027, 1, 4)) == date(2027, 1, 2)
    assert precios._fecha_h10("Sept. 2", date(2026, 9, 8)) == date(2026, 9, 2)
    # estilo AP: marzo, abril, mayo, junio y julio van con el nombre completo
    assert precios._fecha_h10("March 2", date(2026, 3, 9)) == date(2026, 3, 2)
    assert precios._fecha_h10("April 6", date(2026, 4, 13)) == date(2026, 4, 6)
    assert precios._fecha_h10("June 1", date(2026, 6, 8)) == date(2026, 6, 1)
    with pytest.raises(ErrorPrecios):
        precios._fecha_h10("Foo 3", date(2026, 9, 8))


def test_completa_los_dias_que_faltan_sin_tocar_fred():
    df = _fred("2026-11-23", JPY_FRED)
    pedidas: list = []
    nuevo, info = completar_con_h10("DEXJPUS", df, {}, date(2026, 12, 8), obtener=_obtener(PAGINAS, pedidas))
    assert nuevo.iloc[: len(df)].equals(df)                                         # FRED intacto
    extra = nuevo.iloc[len(df):]
    assert [str(f) for f in extra["fecha"]] == ["2026-11-24", "2026-11-25", "2026-11-27", "2026-11-30",
                                               "2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"]
    assert extra["cierre"].iloc[-1] == 160.55 and extra[["apertura", "maximo", "minimo"]].isna().all().all()
    h = info["h10"]
    assert (h["completado_desde"], h["completado_hasta"], h["barras"]) == ("2026-11-24", "2026-12-04", 8)
    assert h["publicaciones"] == ["2026-11-23", "2026-11-30", "2026-12-07"] and h["dias_comprobados_iguales_a_fred"] >= 1
    # solo pide lunes y martes desde el último dato de FRED
    assert all(date(int(d[:4]), int(d[4:6]), int(d[6:])).weekday() in (0, 1) for d in pedidas)


def test_si_no_coincide_con_fred_no_se_mezcla():
    valores = dict(JPY_FRED, **{"2026-11-23": 150.0})        # FRED distinto de la H.10 del 30-nov
    with pytest.raises(ErrorPrecios, match="no coinciden"):
        completar_con_h10("DEXJPUS", _fred("2026-11-23", valores), {}, date(2026, 12, 8), obtener=_obtener(PAGINAS))


def test_una_celda_no_numerica_en_otra_fila_no_impide_leer_la_que_interesa():
    html = PAGINAS["20261207"]
    i = html.find("*EMU MEMBERS")
    j = html.find('<td headers="a3', i)                              # primera columna de datos
    k = html.find(">", j) + 1
    roto = html[:k] + "n.a." + html[html.find("</td>", k):]           # primer dato del euro -> «n.a.»
    assert leer_h10(roto, date(2026, 12, 7), solo={"JAPAN"})["JAPAN"][date(2026, 12, 4)] == 160.55
    with pytest.raises(ErrorPrecios, match="no numérico"):
        leer_h10(roto, date(2026, 12, 7), solo={"*EMU MEMBERS"})


def test_un_fallo_de_la_reserva_que_no_es_404_no_deja_huecos():
    """503 en la publicación del 30-nov y 200 en la del 7-dic: completar solo la segunda dejaría el
    24-27 nov sin avisar. No se completa nada."""
    def obtener(url):
        dia = url.rstrip("/").rsplit("/", 1)[-1]
        if dia == "20261130":
            return _Resp(503, "")
        return _Resp(200, PAGINAS[dia]) if dia in PAGINAS else _Resp(404, "")
    with pytest.raises(ErrorPrecios, match="503"):
        completar_con_h10("DEXJPUS", _fred("2026-11-23", JPY_FRED), {}, date(2026, 12, 8), obtener=obtener)


def test_si_falla_la_h10_se_guarda_fred_tal_cual(monkeypatch):
    """El respaldo no puede tumbar la fuente principal: con la web de la Reserva caída, descargar_fred
    devuelve la serie de FRED sin completar y anota el motivo."""
    csv = "observation_date,DEXJPUS\n" + "".join(f"{f},{v}\n" for f, v in JPY_FRED.items())

    def falso(url, params=None, **kw):
        if url == precios.URL_FRED:
            return _con_raise(_Resp(200, csv))
        raise precios.requests.ConnectionError("sin conexión")
    monkeypatch.setattr(precios.requests, "get", falso)
    monkeypatch.setattr(precios, "_PAGINAS_H10", {})
    df, info = precios.descargar_fred("DEXJPUS")
    assert str(df["fecha"].iloc[-1]) == "2026-11-23" and len(df) == len(JPY_FRED)
    assert info["h10"].startswith("no se completa") and "sin conexión" in info["h10"]


def test_sin_dias_en_comun_no_se_completa():
    """Si FRED acaba el viernes 20 y solo existiera la publicación del 7-dic, no hay día en común
    para comprobar que es la misma serie: no se añade nada."""
    df = _fred("2026-11-20", JPY_FRED)
    nuevo, info = completar_con_h10("DEXJPUS", df, {}, date(2026, 12, 8),
                                    obtener=_obtener({"20261207": PAGINAS["20261207"]}))
    assert nuevo.equals(df) and "ningún día en común" in info["h10"]


def test_fred_al_dia_no_cambia():
    df = _fred("2026-11-23", JPY_FRED)
    nuevo, info = completar_con_h10("DEXJPUS", df, {}, date(2026, 11, 24), obtener=_obtener(PAGINAS))
    assert nuevo.equals(df) and isinstance(info["h10"], str)


def test_un_hueco_enorme_no_se_intenta():
    df = _fred("2026-11-23", JPY_FRED)
    nuevo, info = completar_con_h10("DEXJPUS", df, {}, date(2027, 6, 1),
                                    obtener=lambda url: pytest.fail("no debe descargar"))
    assert nuevo.equals(df) and "no se completa" in info["h10"]


def test_solo_las_series_de_tipos_de_cambio(monkeypatch):
    """DGS10 (tipo de interés) no está en la H.10: descargar_fred no pide ninguna página de la Reserva."""
    llamadas = []

    def falso(url, params=None, **kw):
        llamadas.append(url)
        return _Resp(200, "observation_date,DGS10\n2026-12-03,5.08\n2026-12-04,5.01\n")
    monkeypatch.setattr(precios.requests, "get", lambda url, params=None, **kw: _con_raise(falso(url, params)))
    precios.descargar_fred("DGS10")
    assert llamadas == [precios.URL_FRED]
    assert "DGS10" not in precios.FILAS_H10


def _con_raise(r):
    r.raise_for_status = lambda: None
    return r


@pytest.mark.red
def test_red_fred_con_h10_en_vivo():
    df, info = precios.descargar_fred("DEXJPUS")
    assert df["fecha"].is_monotonic_increasing and not df["fecha"].duplicated().any()
    if isinstance(info.get("h10"), dict):
        assert info["h10"]["dias_comprobados_iguales_a_fred"] >= 1
