# ATLAS

Motor de datos **sin interfaz** que calcula el **sesgo** (Paso 1 del método *Two Mechanical Steps* de Supply & Demand) de 42 activos reales con informe COT. Se usa desde la línea de comandos y devuelve JSON.

Combina tres cosas:

1. **COT (CFTC)**: índice 0-100 de Commercials, fondos y minoristas en 5 ventanas, y la estadística de lo que hizo el precio las veces anteriores que se dio el mismo extremo.
2. **Estacionalidad**: rentabilidad en % por fecha de calendario con 5, 10 y 15 años, con prueba de robustez.
3. **Valoración**: activo frente a DXY, oro, bono a 30 años y tipo a 10 años.

El resultado es **ALCISTA**, **BAJISTA** o **NEUTRAL** (neutral = ese activo no se opera), con una fuerza (fuerte / moderado / débil) y la lista de evidencias.

ATLAS **no envía órdenes** ni se conecta a ningún bróker. Tampoco inventa datos: si falta algo, el factor aparece como `sin_datos` y no vota.

---

## Instalación

Necesita Python 3.11 o superior y conexión a internet para descargar datos. No hace falta ninguna clave de API.

### Windows (PowerShell)

```powershell
git clone https://github.com/mentriix/atlas.git
cd atlas
py -3 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\atlas actualizar
```

### Linux / macOS

```bash
git clone https://github.com/mentriix/atlas.git
cd atlas
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/atlas actualizar
```

Si activas el entorno (`.venv\Scripts\Activate.ps1` en Windows, `source .venv/bin/activate` en Linux), el comando es simplemente `atlas`. También funciona `python -m atlas`.

### Carpeta de datos

La caché local (parquet) se guarda en `./data`. Para ponerla en otro sitio, define la variable de entorno `ATLAS_DATA_DIR`:

```powershell
$env:ATLAS_DATA_DIR = "D:\datos\atlas"      # Windows
```

```bash
export ATLAS_DATA_DIR=/var/lib/atlas         # Linux
```

---

## Comandos

Todos escriben JSON por la salida estándar.

| Comando | Qué hace |
|---|---|
| `atlas actualizar` | Descarga o actualiza el COT y los precios de todo el catálogo (unos 2 minutos). Con nombres detrás, solo esos activos: `atlas actualizar GC ES`. |
| `atlas sesgo GC` | Sesgo de un activo. Acepta el id o un alias: `atlas sesgo XAUUSD`, `atlas sesgo US500`, `atlas sesgo USDJPY`. |
| `atlas sesgo GC --fecha 2024-03-01` | El sesgo tal como se habría visto ese día (solo con lo publicado antes). |
| `atlas escanear` | Todos los activos en una tabla, ordenada por fuerza del sesgo. Opciones: `--fecha`, `--grupo metales`. |
| `atlas estacional ES --desde 2026-11-26 --hasta 2026-12-23` | Estacionalidad de una ventana concreta, con el retorno de cada año. |
| `atlas probar` | Backtest del propio sesgo con cortes de fecha (aciertos a 4 semanas, 8 semanas y 3 meses). Opciones: activos, `--desde`, `--hasta`, `--paso`. Con todo el catálogo tarda unos 15 minutos. |
| `atlas activos` | Lista el catálogo con sus códigos CFTC y alias. |

Código de salida: `0` correcto, `1` hubo errores de descarga, `2` activo desconocido o argumento no válido (el JSON lleva un campo `error`).

Uso habitual: `atlas actualizar` una vez al día (o los viernes por la tarde, cuando sale el COT) y después `atlas escanear`.

---

## Activos y alias

42 activos en 7 grupos (`atlas activos` muestra la lista completa):

| Grupo | Activos (id) | Ejemplos de alias |
|---|---|---|
| divisas | EUR, GBP, JPY, AUD, NZD, CAD, CHF, MXN, DXY | EURUSD, GBPUSD, **USDJPY**, **USDCAD**, **USDCHF**, **USDMXN** |
| metales | GC, SI, PL, PA, HG | XAUUSD, XAGUSD, XPTUSD, XPDUSD, COPPER |
| energia | CL, BZ, NG, HO, RB | USOIL, UKOIL, NATGAS |
| indices | ES, NQ, YM, RTY, NIY | US500, NAS100, US30, US2000, JP225 |
| bonos | ZN, ZB, ZF | TNOTE, TBOND |
| agricolas | ZW, ZC, ZS, ZM, ZL, KC, CC, SB, CT, OJ, LE, GF, HE | WHEAT, CORN, COFFEE, COCOA, SUGAR |
| cripto | BTC, ETH (futuros CME) | BTCUSD, ETHUSD |

**Pares invertidos** (en negrita): el COT es del futuro de la divisa (JPY), pero el par se cotiza al revés (USDJPY). Si pides `atlas sesgo USDJPY`, el campo `sesgo` ya viene invertido para el par, `sesgo_del_futuro` da el del futuro JPY y las evidencias se describen sobre el futuro.

El catálogo está en [atlas/catalogo.yaml](atlas/catalogo.yaml).

---

## Qué significa cada campo del JSON de `atlas sesgo`

### Cabecera

| Campo | Significado |
|---|---|
| `activo`, `nombre`, `grupo` | Activo del catálogo. |
| `solicitado` | El nombre que escribiste (id o alias). |
| `fecha_corte` | Día para el que se calcula. Solo se usan precios **anteriores** a ese día e informes COT **ya publicados**. |
| `es_historico` | `true` si usaste `--fecha`. |
| `sesgo` | `ALCISTA`, `BAJISTA` o `NEUTRAL`. |
| `fuerza` | `fuerte`, `moderado` o `debil` (vacío si es neutral). |
| `puntuacion` | Suma de puntos de los factores (positiva = alcista). Ver «Cómo se decide el sesgo». |
| `motivo_neutral` | Por qué es neutral: `sin_evidencia`, `puntuacion_insuficiente`, `la_estacionalidad_nunca_decide_sola`, `cot_y_valoracion_se_contradicen`, `el_metodo_no_vende_indices_en_corto`. |
| `sesgo_sin_restriccion` | Solo aparece en índices cuando el sesgo habría sido bajista y se dejó en neutral. |
| `factores` | Los factores que han votado, con su dirección y sus puntos. |
| `evidencias_respecto_a` | Dirección respecto a la que se clasifican las evidencias (útil cuando el sesgo es neutral). |
| `evidencias_a_favor` / `evidencias_en_contra` | Lista exacta de evidencias que cuentan, cada una con `factor`, `direccion` y un `texto` legible. |
| `avisos` | Lo que conviene saber pero no puntúa: divergencias de fondos, estacionalidad frágil, extremos sin estadística válida, datos que faltan. |

### `datos`

| Campo | Significado |
|---|---|
| `cot_informe` | Fecha (martes) del último informe COT usado. |
| `cot_publicado` | Día en que la CFTC lo publicó. |
| `precio_hasta` / `precio_fuente` | Última barra y origen de la serie del futuro (valoración y divergencias). |
| `cierres_hasta` / `cierres_fuente` | Última barra y origen de la serie usada para estacionalidad y casos (contado si existe). |
| `calidad_precio` | `futuro_continuo_sin_ajuste_de_roll` o `contado`. |

### `cot`

| Campo | Significado |
|---|---|
| `estado` | `con_evidencia` (vota), `sin_extremo`, `sin_evidencia_valida` (hay extremo pero ninguna estadística pasa los filtros o todas han caducado), `conflicto` o `sin_datos`. |
| `direccion`, `reforzado` | Dirección del COT. `reforzado` = Commercials y minoristas tienen estadística válida en la misma dirección. |
| `grupos.<grupo>.neto` / `cambio_neto` | Posición neta en contratos y variación semanal. Grupos: `commercials`, `fondos`, `minoristas`. |
| `grupos.<grupo>.indices` | Índice 0-100 en cada ventana: `6M`, `1A`, `2A`, `3A`, `MAX` (todo el histórico). |
| `grupos.<grupo>.extremos` | Ventanas en extremo: `largo` (índice ≥ 80) o `corto` (≤ 20). |
| `grupos.<grupo>.ventanas_en_extremo` | En cuántas de las 5 ventanas hay extremo largo y corto (`de` = ventanas con datos). |
| `casos[]` | Una fila por grupo, ventana en extremo y horizonte: |
| ↳ `senal_desde`, `semanas_en_extremo` | Publicación del primer informe del extremo actual y cuánto dura. |
| ↳ `horizonte`, `vence` | `4s`, `8s` o `3m`, y el día en que esa estadística caduca. |
| ↳ `casos`, `acierto`, `mov_medio` | Veces que se dio antes ese extremo en esa ventana, fracción de aciertos y movimiento medio a favor (0,0113 = +1,13 %). |
| ↳ `valida` | Pasa los tres filtros: ≥ 6 casos, ≥ 60 % de acierto y media a favor. |
| ↳ `caducada` | El horizonte ya pasó desde que nació la señal. |
| ↳ `cuenta` | `valida` y no `caducada`: solo estas son evidencia. |
| ↳ `motivo` | Por qué no es válida. |

### `divergencia_fondos`

`alcista` (precio con mínimo más bajo y fondos con mínimo más alto) o `bajista` (al revés), cada una con los dos giros: fecha, precio, posición neta de los fondos e informe usado. `estado`: `vigente`, `antigua` o `pendiente_de_informe`. Es un aviso; no puntúa.

### `estacionalidad`

| Campo | Significado |
|---|---|
| `desde`, `hasta` | Ventana analizada (por defecto, las próximas 4 semanas). |
| `estado` | `valida` (vota), `fragil`, `contradictoria`, `anulada`, `neutral` o `sin_datos`. |
| `direccion`, `anios_a_favor`, `anios_total`, `media` | Resultado con el histórico principal (15 años). |
| `historicos` | Subidas, bajadas, media y dirección con 5, 10 y 15 años. |
| `robustez[]` | El mismo cálculo moviendo la ventana −6, −3, +3 y +6 días, y si `funciona`. |
| `subventana` | Ventana corta (14 días) que empieza el mismo día. |

### `valoracion`

| Campo | Significado |
|---|---|
| `estado` | `infravalorado` (alcista), `sobrevalorado` (bajista), `en_rango`, `conflicto` o `sin_datos`. |
| `componentes.<REF>.valor` | De −100 a +100 frente a `DXY`, `ORO`, `BONOS` (ZB) y `TIPOS` (DGS10). ≤ −75 infravalorado; ≥ +75 sobrevalorado. |
| `componentes.<REF>.vota` | Si esa referencia cuenta para la dirección (por defecto, `TIPOS` no). |
| `infravalorado_frente_a` / `sobrevalorado_frente_a` | Referencias que votan en cada lado. |

---

## Cómo se decide el sesgo

Las reglas están en un único archivo legible: [atlas/reglas_sesgo.yaml](atlas/reglas_sesgo.yaml). Se pueden cambiar sin tocar código.

| Factor | Cuándo vota | Puntos |
|---|---|---|
| COT | Hay al menos una estadística válida y vigente, y todas apuntan al mismo lado | 2 |
| COT reforzado | Además, Commercials y minoristas coinciden | +1 |
| Valoración | Infravalorado o sobrevalorado frente a alguna referencia, sin conflicto | 1 |
| Estacionalidad | Estado `valida` | 1 |

- Los puntos se suman con signo (alcista +, bajista −).
- **Anclas**: COT y valoración. Sin ninguna ancla el sesgo es NEUTRAL: la estacionalidad nunca decide sola.
- Si COT y valoración se contradicen: NEUTRAL.
- Hace falta una puntuación neta de 2 para dar sesgo. Fuerza: 2 = débil, 3 = moderado, 4 o más = fuerte.
- Índices bursátiles: solo ALCISTA o NEUTRAL.
- Una divergencia de fondos es un aviso y no cambia la puntuación.

---

## Fuentes de datos

| Dato | Fuente | Notas |
|---|---|---|
| COT | API pública de la CFTC (Socrata `6dca-aqww`, Legacy Futures Only). Respaldo: ficheros anuales `deacot{año}.zip` | Oficial |
| Fecha de publicación del COT | Tabla de anuncios de la CFTC (cierres del gobierno) + regla de festivos federales | Ver [atlas/datos/publicaciones.py](atlas/datos/publicaciones.py) |
| Precios de futuros | Yahoo Finance (`GC=F`, `ES=F`…) | Continuo del proveedor, **sin ajuste de roll** |
| Divisas al contado | FRED (Reserva Federal, tipos de cambio H.10) | Para estacionalidad y casos |
| Índices de contado | Yahoo (`^GSPC`, `^NDX`, `^DJI`, `^RUT`, `^N225`) | Para estacionalidad y casos |
| Tipo a 10 años | FRED `DGS10` | Oficial |

---

## Tests

```bash
python -m pytest            # 153 tests con datos reales congelados; no necesita internet
python -m pytest --red      # añade los contrastes en vivo con la CFTC (unos 4 minutos)
```

Los tests usan instantáneas reales guardadas en `tests/fixtures` (COT literal de la CFTC y precios de Yahoo y FRED). Con `--red` se comprueba además que la API de la CFTC y sus ficheros anuales coinciden celda a celda en los 42 futuros.

---

## Estructura

```
atlas/
  catalogo.yaml        activos, códigos CFTC, símbolos y alias
  reglas_sesgo.yaml    todas las reglas del método
  cli.py               línea de comandos
  sesgo.py             combinación final
  backtest.py          atlas probar
  datos/               cot.py, publicaciones.py, precios.py, almacen.py
  calculo/             cot_indice.py, cot_casos.py, divergencias.py, estacional.py, valoracion.py
tests/                 tests y datos reales congelados
docs/                  auditoría de la app anterior, informe final y resultados
```

Más detalle sobre qué está verificado y qué no: [docs/INFORME_FINAL.md](docs/INFORME_FINAL.md).
