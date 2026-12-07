"""Configuración de ATLAS: carpeta de datos, catálogo de activos y reglas.

La carpeta de datos se toma de la variable de entorno ATLAS_DATA_DIR
(por defecto ./data, relativa al directorio de trabajo).
"""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path

import yaml

RAIZ_PAQUETE = Path(__file__).parent
RUTA_CATALOGO = RAIZ_PAQUETE / "catalogo.yaml"
RUTA_REGLAS = RAIZ_PAQUETE / "reglas_sesgo.yaml"
RUTA_HISTORIAL = RAIZ_PAQUETE / "reglas_historial.yaml"


class ActivoDesconocido(KeyError):
    """El nombre pedido no es un id ni un alias del catálogo."""


class ReglasNoValidas(ValueError):
    """reglas_sesgo.yaml tiene una clave que falta o un valor imposible."""


def dir_datos() -> Path:
    """Carpeta de la caché local (parquet). No se crea al leer; solo al guardar."""
    return Path(os.environ.get("ATLAS_DATA_DIR") or "data")


@dataclass(frozen=True)
class Serie:
    """Una serie de precios de un proveedor (yahoo, fred, csv o uno registrado aparte)."""
    proveedor: str
    simbolo: str
    invertir: bool = False
    retraso_dias: int = 0      # días naturales que tarda el proveedor en publicar un dato (FRED)
    retraso_habiles: int = 0   # días hábiles adicionales; con una fecha de corte solo se dan por
                               # conocidas las barras anteriores a `corte_de_datos(corte)`

    def corte_de_datos(self, corte):
        """Primera fecha cuyas barras NO se dan por conocidas en `corte` (ver `corte_con_retraso`)."""
        if not (self.retraso_dias or self.retraso_habiles):
            return corte
        from .datos.publicaciones import corte_con_retraso
        return corte_con_retraso(corte, self.retraso_dias, self.retraso_habiles)

    @property
    def clave(self) -> str:
        return f"{self.proveedor}:{self.simbolo}" + (":inv" if self.invertir else "")


@dataclass(frozen=True)
class Activo:
    id: str
    nombre: str
    grupo: str
    mercado: str
    cftc: str
    precio: Serie
    referencia: Serie | None = None
    alias: tuple[str, ...] = ()
    alias_invertidos: tuple[str, ...] = ()
    nota: str = ""
    cot_desde: date | None = None     # se ignoran los informes COT anteriores (p. ej. otro contrato)
    modo: str = "futuros"             # futuros (catálogo, con COT) | sin_cot (universo.yaml: acciones, cripto...)

    @property
    def serie_cierres(self) -> Serie:
        """Serie para estacionalidad y casos: la de referencia si existe (sin roll)."""
        return self.referencia or self.precio


@dataclass(frozen=True)
class Catalogo:
    activos: tuple[Activo, ...]
    referencias_valoracion: dict = field(default_factory=dict)
    exclusiones: tuple[dict, ...] = ()

    def por_id(self, id_: str) -> Activo:
        for a in self.activos:
            if a.id == id_:
                return a
        raise KeyError(id_)

    def resolver(self, nombre: str) -> tuple[Activo, bool]:
        """Devuelve (activo, invertido) a partir de un id o un alias.

        invertido=True cuando el nombre pedido es un par que va al revés que el
        futuro (p. ej. USDJPY frente al futuro JPY).
        """
        clave = _normalizar_nombre(nombre)
        for a in self.activos:
            if clave in {_normalizar_nombre(x) for x in (a.id, a.precio.simbolo, *a.alias)}:
                return a, False
        for a in self.activos:
            if clave in {_normalizar_nombre(x) for x in a.alias_invertidos}:
                return a, True
        raise ActivoDesconocido(f"Activo desconocido: {nombre!r}. Usa `atlas activos` para ver el catálogo.")

    def series(self) -> list[Serie]:
        """Todas las series de precios que hay que descargar (sin duplicados)."""
        vistas: dict[str, Serie] = {}
        for a in self.activos:
            for s in (a.precio, a.referencia):
                if s is not None:
                    vistas.setdefault(f"{s.proveedor}:{s.simbolo}", Serie(s.proveedor, s.simbolo))
        for ref in self.referencias_valoracion.values():
            s = ref["serie"]
            vistas.setdefault(f"{s.proveedor}:{s.simbolo}", Serie(s.proveedor, s.simbolo))
        return list(vistas.values())


def _normalizar_nombre(nombre: str) -> str:
    """Mayúsculas, sin separadores, sin sufijo de bróker (XAUUSD.m) ni de futuro (GC=F)."""
    texto = str(nombre).upper().strip()
    if "." in texto and not texto.startswith("^"):
        texto = texto.split(".")[0]
    if texto.endswith("=F"):
        texto = texto[:-2]
    return "".join(ch for ch in texto if ch.isalnum() or ch == "^")


def _serie(d: dict | None) -> Serie | None:
    if not d:
        return None
    return Serie(str(d["proveedor"]), str(d["simbolo"]), bool(d.get("invertir", False)),
                 int(d.get("retraso_dias", 0)), int(d.get("retraso_habiles", 0)))


@lru_cache(maxsize=4)
def cargar_catalogo(ruta: str | None = None) -> Catalogo:
    doc = yaml.safe_load(Path(ruta or RUTA_CATALOGO).read_text(encoding="utf-8"))
    activos = []
    for d in doc["activos"]:
        activos.append(Activo(
            id=str(d["id"]), nombre=str(d["nombre"]), grupo=str(d["grupo"]),
            mercado=str(d.get("mercado", "")), cftc=str(d["cftc"]),
            precio=_serie(d["precio"]), referencia=_serie(d.get("referencia")),
            alias=tuple(str(x) for x in d.get("alias", [])),
            alias_invertidos=tuple(str(x) for x in d.get("alias_invertidos", [])),
            nota=str(d.get("nota", "")),
            cot_desde=date.fromisoformat(str(d["cot_desde"])) if d.get("cot_desde") else None))
    refs = {k: {**v, "serie": _serie(v["serie"])} for k, v in (doc.get("referencias_valoracion") or {}).items()}
    cat = Catalogo(tuple(activos), refs, tuple(doc.get("exclusiones") or ()))
    _validar_catalogo(cat)
    return cat


def _validar_catalogo(cat: Catalogo) -> None:
    nombres: dict[str, str] = {}
    for a in cat.activos:
        directos = {_normalizar_nombre(n) for n in (a.id, a.precio.simbolo, *a.alias)}
        invertidos = {_normalizar_nombre(n) for n in a.alias_invertidos}
        if directos & invertidos:
            raise ValueError(f"{a.id}: {sorted(directos & invertidos)} está a la vez en alias y en alias_invertidos")
        for clave in directos | invertidos:
            if clave in nombres and nombres[clave] != a.id:
                raise ValueError(f"Nombre duplicado en el catálogo: {clave} ({nombres[clave]} y {a.id})")
            nombres[clave] = a.id
        if not a.cftc:
            raise ValueError(f"{a.id}: falta el código CFTC")


@lru_cache(maxsize=4)
def cargar_reglas(ruta: str | None = None) -> dict:
    """Reglas de cálculo y de combinación del sesgo (reglas_sesgo.yaml)."""
    origen = Path(ruta or ruta_reglas())
    try:
        contenido = origen.read_bytes()
        reglas = yaml.safe_load(contenido)
    except OSError as exc:
        raise ReglasNoValidas(f"no se puede leer el archivo de reglas {origen}: {type(exc).__name__}") from None
    except yaml.YAMLError as exc:
        raise ReglasNoValidas(f"el archivo de reglas {origen.name} no es YAML válido: "
                              f"{str(exc).splitlines()[0]}") from None
    if not isinstance(reglas, dict):
        raise ReglasNoValidas(f"el archivo de reglas {origen.name} está vacío o no es un diccionario")
    validar_reglas(reglas)
    reglas["_sha256"] = huella_reglas(contenido)
    return reglas


def referencia_reglas(reglas: dict) -> dict:
    """Lo que toda salida JSON dice de las reglas usadas: versión, huella, si están registradas
    en el historial y la huella del catálogo (que también cambia resultados)."""
    version, sha = reglas.get("version"), reglas.get("_sha256")
    return {"version": version, "sha256": sha, "estado": estado_version_reglas(str(version), str(sha)),
            "catalogo_sha256": huella_reglas(RUTA_CATALOGO.read_bytes())}


def huella_reglas(contenido: bytes) -> str:
    """Huella del archivo de reglas (independiente de los finales de línea de cada sistema)."""
    return hashlib.sha256(contenido.replace(b"\r\n", b"\n")).hexdigest()[:16]


def ruta_reglas() -> Path:
    return Path(os.environ.get("ATLAS_REGLAS") or RUTA_REGLAS)


def historial_reglas() -> list[dict]:
    if not RUTA_HISTORIAL.exists():
        return []
    return (yaml.safe_load(RUTA_HISTORIAL.read_text(encoding="utf-8")) or {}).get("versiones") or []


def estado_version_reglas(version: str, sha256: str, historial: list[dict] | None = None) -> str:
    """¿Están registradas estas reglas?

    registrada                        versión y huella son la última entrada del historial
    version_antigua                   coinciden con una entrada anterior
    cambiadas_sin_subir_version       la versión ya existe con OTRA huella: hay que subirla
    version_sin_registrar             versión nueva que aún no está en el historial
    """
    historial = historial_reglas() if historial is None else historial
    por_version = {e["version"]: e["sha256"] for e in historial}
    if version in por_version:
        if por_version[version] != sha256:
            return "cambiadas_sin_subir_version"
        return "registrada" if historial[-1]["version"] == version else "version_antigua"
    return "version_sin_registrar"


def registrar_version_reglas(cambio: str) -> dict:
    """Añade la versión actual al historial. Falla si la versión ya existe con otra huella."""
    contenido = ruta_reglas().read_bytes()
    version, sha = str(yaml.safe_load(contenido)["version"]), huella_reglas(contenido)
    situacion = estado_version_reglas(version, sha)
    if situacion == "cambiadas_sin_subir_version":
        raise ReglasNoValidas(f"reglas_sesgo.yaml ha cambiado pero sigue en la versión {version}: sube `version` antes de registrar")
    if situacion in ("registrada", "version_antigua"):
        return {"version": version, "sha256": sha, "estado": situacion}
    entrada = {"version": version, "sha256": sha, "fecha": str(date.today()), "cambio": cambio}
    texto = RUTA_HISTORIAL.read_text(encoding="utf-8").rstrip("\n") + "\n" + yaml.safe_dump(
        [entrada], allow_unicode=True, sort_keys=False, width=200)
    RUTA_HISTORIAL.write_text(texto, encoding="utf-8", newline="\n")
    return {**entrada, "estado": "registrada"}


def _clave(reglas: dict, ruta: str):
    nodo = reglas
    for parte in ruta.split("."):
        if not isinstance(nodo, dict) or parte not in nodo:
            raise ReglasNoValidas(f"reglas_sesgo.yaml: falta la clave `{ruta}`")
        nodo = nodo[parte]
    return nodo


def validar_reglas(reglas: dict) -> None:
    """Comprueba que están todas las claves que usa el código y que los valores son posibles.

    Una regla mal escrita debe dar un error claro, no un resultado silenciosamente distinto.
    """
    def numero(ruta, minimo=None, maximo=None, entero=False):
        v = _clave(reglas, ruta)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or (entero and not isinstance(v, int)):
            raise ReglasNoValidas(f"reglas_sesgo.yaml: `{ruta}` debe ser un número{' entero' if entero else ''} (es {v!r})")
        if (minimo is not None and v < minimo) or (maximo is not None and v > maximo):
            raise ReglasNoValidas(f"reglas_sesgo.yaml: `{ruta}` = {v} está fuera de [{minimo}, {maximo}]")
        return v

    def lista(ruta, permitidos=None):
        v = _clave(reglas, ruta)
        if not isinstance(v, list):
            raise ReglasNoValidas(f"reglas_sesgo.yaml: `{ruta}` debe ser una lista (es {v!r})")
        if permitidos is not None and not set(v) <= set(permitidos):
            raise ReglasNoValidas(f"reglas_sesgo.yaml: `{ruta}` solo admite {sorted(permitidos)}")
        return v

    def booleano(ruta, obligatorio=True):
        nodo = reglas
        for parte in ruta.split("."):
            if not isinstance(nodo, dict) or parte not in nodo:
                if obligatorio:
                    raise ReglasNoValidas(f"reglas_sesgo.yaml: falta la clave `{ruta}`")
                return
            nodo = nodo[parte]
        if not isinstance(nodo, bool):
            raise ReglasNoValidas(f"reglas_sesgo.yaml: `{ruta}` debe ser true o false (es {nodo!r})")

    def claves(ruta, permitidas):
        sobran = set(_clave(reglas, ruta)) - set(permitidas)
        if sobran:
            raise ReglasNoValidas(f"reglas_sesgo.yaml: clave desconocida en `{ruta}`: {sorted(sobran)} "
                                  f"(admitidas: {sorted(permitidas)})")

    claves("cot", ("ventanas", "extremo_alto", "extremo_bajo", "fraccion_minima_muestra", "lectura"))
    # Bloques y claves de la ronda 4 (`sesgo_sin_cot`, `perfil_indices`, `casos.anios_historia`): son
    # opcionales y, si faltan, el resultado es el de las reglas v9. Así unas reglas antiguas siguen
    # siendo válidas y dan exactamente lo mismo que daban.
    sobran = set(reglas) - {"version", "cot", "casos", "divergencias", "estacionalidad", "valoracion", "frescura",
                            "sesgo", "backtest", "sesgo_sin_cot", "perfil_indices", "sesgo_cruce", "_sha256"}
    if sobran:
        raise ReglasNoValidas(f"reglas_sesgo.yaml: bloque desconocido {sorted(sobran)}")
    claves("casos", ("horizontes", "unidad_horizonte", "nace", "min_casos", "min_acierto", "media_a_favor",
                     "hueco_max_dias", "max_espera_entrada_dias", "tolerancia_salida_dias", "caducidad",
                     "anios_historia"))
    anios = reglas["casos"].get("anios_historia")
    if anios is not None and (isinstance(anios, bool) or not isinstance(anios, int) or anios < 1):
        raise ReglasNoValidas("reglas_sesgo.yaml: `casos.anios_historia` debe ser un nº entero de años >= 1 o vacío (todo el histórico)")
    if reglas["casos"].get("nace", "entrada") not in ("entrada", "cada_informe"):
        raise ReglasNoValidas("reglas_sesgo.yaml: `casos.nace` debe ser entrada o cada_informe")
    if reglas["casos"].get("unidad_horizonte", "dias") not in ("dias", "sesiones"):
        raise ReglasNoValidas("reglas_sesgo.yaml: `casos.unidad_horizonte` debe ser dias o sesiones")
    claves("divergencias", ("radio_sesiones", "busqueda_dias", "separacion_min_dias", "vigencia_dias",
                            "alineacion_max_dias", "max_fraccion_barras_planas", "peso"))
    claves("estacionalidad", ("ventana_dias", "historicos", "principal", "min_anios", "min_acierto",
                              "tolerancia_dias", "desplazamientos", "min_acierto_robustez", "fallos_permitidos",
                              "contradiccion_anula", "subventana_dias", "vota_sin_ajuste_de_roll"))
    claves("valoracion", ("periodo_roc", "barras_normalizacion", "infravalorado", "sobrevalorado",
                          "desfase_max_dias", "referencias", "grupos_de_voto", "min_referencias"))
    claves("frescura", ("max_dias_sin_precio", "max_dias_sin_cierres", "tolerancia_informe_dias"))
    claves("sesgo", ("pesos", "anclas", "estacionalidad_puede_restar", "cot_contra_valoracion_neutral",
                     "minimo_para_sesgo", "fuerza", "solo_alcista", "bajista", "cot_exige_commercials"))
    booleano("sesgo.cot_exige_commercials", obligatorio=False)
    claves("sesgo.bajista", ("permitido", "minimo_para_sesgo"))
    claves("backtest", ("desde", "paso_dias", "periodos", "horizontes_evaluacion"))

    ventanas = _clave(reglas, "cot.ventanas")
    if not isinstance(ventanas, dict) or not any(ventanas.values()):
        raise ReglasNoValidas("reglas_sesgo.yaml: `cot.ventanas` debe tener al menos una ventana en semanas")
    for nombre, semanas in ventanas.items():
        if semanas is not None and (isinstance(semanas, bool) or not isinstance(semanas, int) or semanas < 4):
            raise ReglasNoValidas(f"reglas_sesgo.yaml: `cot.ventanas.{nombre}` debe ser un nº de semanas >= 4 o vacío (todo el histórico)")
    for ruta in ("casos.media_a_favor", "casos.caducidad", "estacionalidad.contradiccion_anula",
                 "estacionalidad.vota_sin_ajuste_de_roll", "sesgo.estacionalidad_puede_restar",
                 "sesgo.cot_contra_valoracion_neutral", "sesgo.bajista.permitido"):
        booleano(ruta)
    alto, bajo = numero("cot.extremo_alto", 0, 100), numero("cot.extremo_bajo", 0, 100)
    if bajo >= alto:
        raise ReglasNoValidas("reglas_sesgo.yaml: `cot.extremo_bajo` debe ser menor que `cot.extremo_alto`")
    numero("cot.fraccion_minima_muestra", 0, 1)
    for grupo in ("commercials", "minoristas", "fondos"):
        if _clave(reglas, f"cot.lectura.{grupo}") not in ("a_favor", "contraria", "ninguna"):
            raise ReglasNoValidas(f"reglas_sesgo.yaml: `cot.lectura.{grupo}` debe ser a_favor, contraria o ninguna")
    horizontes = _clave(reglas, "casos.horizontes")
    if not isinstance(horizontes, dict) or not horizontes or any(not isinstance(d, int) or d <= 0 for d in horizontes.values()):
        raise ReglasNoValidas("reglas_sesgo.yaml: `casos.horizontes` debe ser nombre: días (enteros positivos)")
    numero("casos.min_casos", 1, entero=True)
    numero("casos.min_acierto", 0, 1)
    numero("casos.hueco_max_dias", 7, entero=True)
    numero("casos.tolerancia_salida_dias", 0, entero=True)
    numero("casos.max_espera_entrada_dias", 1, entero=True)
    for ruta in ("divergencias.radio_sesiones", "divergencias.busqueda_dias", "divergencias.separacion_min_dias",
                 "divergencias.vigencia_dias", "divergencias.alineacion_max_dias"):
        numero(ruta, 1, entero=True)
    numero("divergencias.peso", 0)
    numero("divergencias.max_fraccion_barras_planas", 0, 1)
    numero("estacionalidad.ventana_dias", 2, entero=True)
    historicos = lista("estacionalidad.historicos")
    if not historicos or any(isinstance(h, bool) or not isinstance(h, int) or h < 1 for h in historicos):
        raise ReglasNoValidas("reglas_sesgo.yaml: `estacionalidad.historicos` debe ser una lista de años (enteros positivos)")
    minimos = _clave(reglas, "estacionalidad.min_anios")
    if not isinstance(minimos, dict) or any(h not in minimos for h in historicos):
        raise ReglasNoValidas("reglas_sesgo.yaml: `estacionalidad.min_anios` debe dar el mínimo de años de cada histórico")
    if any(isinstance(d, bool) or not isinstance(d, int) for d in _clave(reglas, "estacionalidad.desplazamientos")):
        raise ReglasNoValidas("reglas_sesgo.yaml: `estacionalidad.desplazamientos` debe ser una lista de días (enteros)")
    sub = _clave(reglas, "estacionalidad.subventana_dias")
    if sub is not None and (isinstance(sub, bool) or not isinstance(sub, int) or sub < 2):
        raise ReglasNoValidas("reglas_sesgo.yaml: `estacionalidad.subventana_dias` debe ser un entero >= 2 o vacío")
    if numero("estacionalidad.principal", 1, entero=True) not in historicos:
        raise ReglasNoValidas("reglas_sesgo.yaml: `estacionalidad.principal` debe estar en `estacionalidad.historicos`")
    numero("estacionalidad.min_acierto", 0.5, 1)
    numero("estacionalidad.min_acierto_robustez", 0, 1)
    numero("estacionalidad.tolerancia_dias", 0, entero=True)
    numero("estacionalidad.fallos_permitidos", 0, entero=True)
    lista("estacionalidad.desplazamientos")
    numero("valoracion.periodo_roc", 1, entero=True)
    numero("valoracion.barras_normalizacion", 2, entero=True)
    if numero("valoracion.infravalorado", -100, 100) >= numero("valoracion.sobrevalorado", -100, 100):
        raise ReglasNoValidas("reglas_sesgo.yaml: `valoracion.infravalorado` debe ser menor que `valoracion.sobrevalorado`")
    numero("valoracion.desfase_max_dias", 0, entero=True)
    numero("valoracion.min_referencias", 1, entero=True)
    referencias = _clave(reglas, "valoracion.referencias")
    if not isinstance(referencias, dict) or not referencias:
        raise ReglasNoValidas("reglas_sesgo.yaml: `valoracion.referencias` debe indicar qué referencias votan")
    for nombre, regla in referencias.items():
        if not isinstance(regla, dict) or set(regla) - {"vota", "invertir"} or not isinstance(regla.get("vota"), bool) \
                or not isinstance(regla.get("invertir", False), bool):
            raise ReglasNoValidas(f"reglas_sesgo.yaml: `valoracion.referencias.{nombre}` debe ser {{vota: true|false, invertir: true|false}}")
    vistos: set = set()
    for grupo in reglas["valoracion"].get("grupos_de_voto") or []:
        if not isinstance(grupo, list) or len(grupo) < 2 or set(grupo) - set(referencias):
            raise ReglasNoValidas("reglas_sesgo.yaml: `valoracion.grupos_de_voto` debe ser una lista de grupos de "
                                  f"2 o más referencias de {sorted(referencias)}")
        if vistos & set(grupo):
            raise ReglasNoValidas("reglas_sesgo.yaml: `valoracion.grupos_de_voto`: una referencia no puede estar "
                                  "en dos grupos")
        vistos |= set(grupo)
    for ruta in ("frescura.max_dias_sin_precio", "frescura.max_dias_sin_cierres", "frescura.tolerancia_informe_dias"):
        numero(ruta, 0, entero=True)
    for nombre in ("cot", "cot_refuerzo", "valoracion", "estacionalidad"):
        numero(f"sesgo.pesos.{nombre}", 0)
    if "cot" not in lista("sesgo.anclas", permitidos=("cot", "valoracion")):
        raise ReglasNoValidas("reglas_sesgo.yaml: `sesgo.anclas` debe incluir `cot` (puede añadirse `valoracion`)")
    lista("sesgo.solo_alcista")
    numero("sesgo.minimo_para_sesgo", 0)
    numero("sesgo.bajista.minimo_para_sesgo", 0)
    evaluacion = _clave(reglas, "backtest.horizontes_evaluacion")
    if not isinstance(evaluacion, dict) or not evaluacion or any(
            isinstance(d, bool) or not isinstance(d, int) or d <= 0 for d in evaluacion.values()):
        raise ReglasNoValidas("reglas_sesgo.yaml: `backtest.horizontes_evaluacion` debe ser nombre: días (enteros positivos)")
    f = [numero(f"sesgo.fuerza.{n}", 0) for n in ("debil", "moderado", "fuerte")]
    if not f[0] <= f[1] <= f[2]:
        raise ReglasNoValidas("reglas_sesgo.yaml: `sesgo.fuerza` debe cumplir debil <= moderado <= fuerte")
    numero("backtest.paso_dias", 1, entero=True)
    desde = _clave(reglas, "backtest.desde")
    try:
        date.fromisoformat(str(desde))
    except ValueError:
        raise ReglasNoValidas("reglas_sesgo.yaml: `backtest.desde` debe ser una fecha AAAA-MM-DD") from None
    periodos = reglas["backtest"].get("periodos") or {}
    if not isinstance(periodos, dict):
        raise ReglasNoValidas("reglas_sesgo.yaml: `backtest.periodos` debe ser nombre: [desde, hasta]")
    for nombre, tramo in periodos.items():
        try:
            ini, fin = tramo
            d0 = date.fromisoformat(str(ini))
            d1 = date.fromisoformat(str(fin)) if fin else None
        except (TypeError, ValueError):
            raise ReglasNoValidas(f"reglas_sesgo.yaml: `backtest.periodos.{nombre}` debe ser [AAAA-MM-DD, AAAA-MM-DD o vacío]") from None
        if d1 is not None and d1 < d0:
            raise ReglasNoValidas(f"reglas_sesgo.yaml: `backtest.periodos.{nombre}` termina antes de empezar")
    grupos = {"divisas", "metales", "energia", "indices", "bonos", "agricolas", "cripto", "acciones"}
    if set(_clave(reglas, "sesgo.solo_alcista")) - grupos:
        raise ReglasNoValidas(f"reglas_sesgo.yaml: `sesgo.solo_alcista` solo admite {sorted(grupos)}")
    niveles = ("debil", "moderado", "fuerte")
    if "sesgo_sin_cot" in reglas:
        claves("sesgo_sin_cot", ("pesos", "fuerza_maxima", "aviso", "estacionalidad_con_menos_anios"))
        if "estacionalidad_con_menos_anios" in reglas["sesgo_sin_cot"]:
            claves("sesgo_sin_cot.estacionalidad_con_menos_anios", ("activo", "min_anios"))
            booleano("sesgo_sin_cot.estacionalidad_con_menos_anios.activo")
            numero("sesgo_sin_cot.estacionalidad_con_menos_anios.min_anios", 2, entero=True)
        claves("sesgo_sin_cot.pesos", ("valoracion", "estacionalidad"))
        for nombre in ("valoracion", "estacionalidad"):
            numero(f"sesgo_sin_cot.pesos.{nombre}", 0)
        if _clave(reglas, "sesgo_sin_cot.fuerza_maxima") not in niveles:
            raise ReglasNoValidas(f"reglas_sesgo.yaml: `sesgo_sin_cot.fuerza_maxima` debe ser una de {list(niveles)}")
        if not isinstance(_clave(reglas, "sesgo_sin_cot.aviso"), str):
            raise ReglasNoValidas("reglas_sesgo.yaml: `sesgo_sin_cot.aviso` debe ser un texto")
    if "sesgo_cruce" in reglas:
        claves("sesgo_cruce", ("fuerza",))
        if _clave(reglas, "sesgo_cruce.fuerza") != "la_menor":
            raise ReglasNoValidas("reglas_sesgo.yaml: `sesgo_cruce.fuerza` solo admite la_menor (la de la pata más débil)")
    if "perfil_indices" in reglas:
        claves("perfil_indices", ("activo", "grupos", "valoracion", "anclas", "pesos", "estacionalidad_puede_restar",
                                  "ciclo_electoral"))
        booleano("perfil_indices.activo")
        booleano("perfil_indices.estacionalidad_puede_restar")
        if set(lista("perfil_indices.grupos")) - grupos:
            raise ReglasNoValidas(f"reglas_sesgo.yaml: `perfil_indices.grupos` solo admite {sorted(grupos)}")
        claves("perfil_indices.valoracion", ("periodo_roc", "referencias"))
        numero("perfil_indices.valoracion.periodo_roc", 1, entero=True)
        orden = lista("perfil_indices.valoracion.referencias")
        if not orden or set(orden) - set(referencias):
            raise ReglasNoValidas("reglas_sesgo.yaml: `perfil_indices.valoracion.referencias` debe ser una lista "
                                  f"ordenada de referencias de {sorted(referencias)}")
        if lista("perfil_indices.anclas", permitidos=("valoracion",)) != ["valoracion"]:
            raise ReglasNoValidas("reglas_sesgo.yaml: `perfil_indices.anclas` debe ser [valoracion]")
        claves("perfil_indices.pesos", ("valoracion", "estacionalidad", "ciclo_electoral"))
        for nombre in ("valoracion", "estacionalidad", "ciclo_electoral"):
            numero(f"perfil_indices.pesos.{nombre}", 0)
        claves("perfil_indices.ciclo_electoral", ("vota", "ventanas"))
        booleano("perfil_indices.ciclo_electoral.vota")
        for i, v in enumerate(lista("perfil_indices.ciclo_electoral.ventanas")):
            donde = f"perfil_indices.ciclo_electoral.ventanas[{i}]"
            if not isinstance(v, dict) or set(v) - {"nombre", "fase", "desde", "hasta", "direccion", "dato", "fuente"}:
                raise ReglasNoValidas(f"reglas_sesgo.yaml: `{donde}` debe tener nombre, fase, desde, hasta, direccion, dato y fuente")
            if v.get("fase") not in ("postelectoral", "midterm", "preelectoral", "presidencial") \
                    or v.get("direccion") not in ("alcista", "bajista") or not v.get("fuente"):
                raise ReglasNoValidas(f"reglas_sesgo.yaml: `{donde}`: fase (postelectoral|midterm|preelectoral|"
                                      f"presidencial), direccion (alcista|bajista) y fuente son obligatorias")
            for lado in ("desde", "hasta"):
                try:
                    date.fromisoformat(f"2000-{v.get(lado)}")
                except (TypeError, ValueError):
                    raise ReglasNoValidas(f"reglas_sesgo.yaml: `{donde}.{lado}` debe ser MM-DD") from None
