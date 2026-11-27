# ATLAS

Motor de datos **sin interfaz** que calcula el **sesgo** (Paso 1 del método *Two Mechanical Steps* de Supply & Demand) de 42 activos reales con informe COT. Se usa desde la línea de comandos y devuelve JSON.

Combina tres cosas:

1. **COT (CFTC)**: índice 0-100 de Commercials, fondos y minoristas en 5 ventanas, y la estadística de lo que hizo el precio las veces anteriores que se dio el mismo extremo.
2. **Estacionalidad**: rentabilidad en % por fecha de calendario con 5, 10 y 15 años, con prueba de robustez.
3. **Valoración**: activo frente a DXY, oro, bono a 30 años y tipo a 10 años.

El resultado es **ALCISTA**, **BAJISTA** o **NEUTRAL** (neutral = ese activo no se opera), con una fuerza (fuerte / moderado / débil) y la lista de evidencias.

ATLAS **no envía órdenes** ni se conecta a ningún bróker. Tampoco inventa datos: si falta algo o está atrasado, el factor aparece como `sin_datos` y no vota.

Qué está verificado y qué no: [docs/INFORME_FINAL.md](docs/INFORME_FINAL.md).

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

### Variables de entorno

| Variable | Para qué | Por defecto |
|---|---|---|
| `ATLAS_DATA_DIR` | Carpeta de la caché local (parquet). Se crea al ejecutar `atlas actualizar`. | `./data` |
| `ATLAS_REGLAS` | Ruta a un `reglas_sesgo.yaml` alternativo. | el del paquete |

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
| `atlas sesgo GC` | Sesgo de un activo. Acepta el id, un alias o el símbolo de precio: `atlas sesgo XAUUSD`, `atlas sesgo US500`, `atlas sesgo GC=F`, `atlas sesgo USDJPY`. |
| `atlas sesgo GC --fecha 2024-03-01` | El sesgo tal como se habría visto ese día (solo con lo publicado antes). |
| `atlas escanear` | Todos los activos en una tabla, ordenada por fuerza del sesgo. Opciones: `--fecha`, `--grupo metales`. |
| `atlas estacional ES --desde 2026-11-26 --hasta 2026-12-23` | Estacionalidad de una ventana concreta, con el retorno de cada año. |
| `atlas probar` | Backtest del propio sesgo con cortes de fecha (aciertos a 4 semanas, 8 semanas y 3 meses). Opciones: activos, `--desde`, `--hasta`, `--paso`. Con todo el catálogo tarda unos 15 minutos. |
| `atlas activos` | Lista el catálogo con sus códigos CFTC y alias. |

**Códigos de salida:** `0` correcto; `1` hubo errores de datos (alguna descarga falló, o algún activo dio error al escanear); `2` petición no válida (activo desconocido, fecha mal escrita, grupo inexistente, reglas mal escritas). En el caso `2` el JSON lleva un campo `error`.

**Codificación:** en una terminal el JSON se escribe en UTF-8 legible. Si la salida va a un archivo o a otra orden (tubería), los acentos se escapan (`\u00ed`) para que PowerShell o cualquier otro intérprete no los estropee; cualquier lector de JSON los recupera.

**Fecha de corte sin `--fecha`:** es la fecha de hoy en Nueva York. Las barras de precio del día en curso nunca se usan.

Uso habitual: `atlas actualizar` una vez al día (el COT sale los viernes a las 15:30 de Nueva York) y después `atlas escanear`. Si no actualizas, ATLAS lo detecta: los factores con datos atrasados pasan a `sin_datos` y aparece un aviso.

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

Se ignoran los sufijos de bróker (`XAUUSD.m`). Los tickers de rentabilidad (`US10Y`, `US30Y`) **no** son alias de los bonos: van al revés que el precio del futuro.

**Pares invertidos** (en negrita): el COT es del futuro de la divisa (JPY), pero el par se cotiza al revés (USDJPY). Si pides `atlas sesgo USDJPY`:

- `sesgo`, `puntuacion`, `factores` y la `direccion` de cada evidencia vienen **ya invertidos** para el par.
- `sesgo_del_futuro` y `puntuacion_del_futuro` dan los del futuro JPY.
- Los textos de las evidencias, los avisos y los bloques `cot`, `estacionalidad`, `valoracion` y `divergencia_fondos` describen el **futuro**. El campo `par_invertido` lo recuerda.

En `atlas estacional USDJPY`, todo describe el futuro y se añade `direccion_del_par`.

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
| `puntuacion` | Suma de puntos de los factores (positiva = alcista para el nombre solicitado). |
| `motivo_neutral` | Por qué es neutral: `sin_evidencia`, `puntuacion_insuficiente`, `la_estacionalidad_nunca_decide_sola`, `cot_y_valoracion_se_contradicen`, `el_metodo_no_vende_indices_en_corto`. |
| `sesgo_sin_restriccion` | Solo en índices, cuando el sesgo habría sido bajista y se dejó en neutral. |
| `factores` | Los factores que han votado, con su dirección y sus puntos. |
| `evidencias_respecto_a` | Dirección respecto a la que se clasifican las evidencias (útil cuando el sesgo es neutral). `null` si no hay ninguna dirección clara. |
| `evidencias_a_favor` / `evidencias_en_contra` | Evidencias que cuentan, cada una con `factor`, `direccion` y un `texto` legible. Las del COT van agrupadas por grupo y ventana, con sus horizontes. |
| `evidencias_sin_clasificar` | Evidencias válidas cuando no hay dirección de referencia (por ejemplo, COT en conflicto). |
| `avisos` | Lo que conviene saber pero no puntúa: divergencias de fondos, estacionalidad frágil, extremos sin estadística válida, datos atrasados o que faltan. |
| `nota_activo` | Aclaración del catálogo (si la hay). |
| `par_invertido`, `sesgo_del_futuro`, `puntuacion_del_futuro` | Solo al pedir un par invertido. |
| `reglas` | Versión y huella del `reglas_sesgo.yaml` usado. |

### `datos`

| Campo | Significado |
|---|---|
| `cot_informe` | Fecha (martes) del último informe COT usado. |
| `cot_publicado` | Día en que la CFTC lo publicó. |
| `precio_hasta` / `precio_fuente` / `calidad_precio` | Última barra, origen y tipo de la serie del futuro (valoración y divergencias). |
| `cierres_hasta` / `cierres_fuente` / `calidad_cierres` | Lo mismo para la serie de estacionalidad y casos (contado si existe). |

Tipos de serie (`calidad_*`): `contado`; `futuro_continuo_ajuste_parcial_de_roll` (energía, agrícolas: se retroajustan los saltos de roll detectados; en petróleo y granos queda un residuo, ver el informe final); `futuro_continuo_curva_plana_casi_sin_ajuste_de_roll` (metales, divisas, bonos: el salto es menor que el ruido diario y casi nunca se ajusta) y `futuro_continuo_sin_ajuste_de_roll` (un futuro sin regla de roll; hoy ninguno del catálogo).

### `cot`

| Campo | Significado |
|---|---|
| `estado` | `con_evidencia` (vota), `sin_extremo`, `sin_evidencia_valida` (hay extremo pero ninguna estadística pasa los filtros o todas han caducado), `conflicto` o `sin_datos`. |
| `motivo` | Si es `sin_datos`: `cot_no_descargado`, `cot_atrasado` (falta el informe que la CFTC ya ha publicado; `informe_esperado` dice cuál), `sin_precios_para_medir_casos` o `cierres_atrasados`. |
| `direccion`, `reforzado` | Dirección del COT. `reforzado` = Commercials y minoristas tienen estadística válida en la misma dirección. |
| `informe`, `publicado`, `origen_publicacion` | Informe usado, su fecha de publicación y cómo se obtuvo esa fecha (`regla_viernes`, `regla_festivo`, `oficial_especial`, `oficial_revision`, `revision_detectada`, `estimacion_conservadora`). |
| `grupos.<grupo>.neto` / `cambio_neto` | Posición neta en contratos y variación semanal. Grupos: `commercials`, `fondos`, `minoristas`. |
| `grupos.<grupo>.indices` | Índice 0-100 en cada ventana: `6M`, `1A`, `2A`, `3A`, `MAX` (todo el histórico). |
| `grupos.<grupo>.extremos` | Ventanas en extremo: `largo` (índice ≥ 80) o `corto` (≤ 20). |
| `grupos.<grupo>.ventanas_en_extremo` | En cuántas de las 5 ventanas hay extremo largo y corto (`de` = ventanas con datos). |
| `casos[]` | Una fila por grupo, ventana en extremo y horizonte: |
| ↳ `senal_desde`, `semanas_en_extremo` | Fecha desde la que cuenta la señal y cuánto dura el extremo actual. Si el índice salió del extremo y volvió a entrar antes de que terminara el horizonte, sigue contando la fecha de la primera entrada. |
| ↳ `horizonte`, `vence` | `4s`, `8s` o `3m`, y el día en que esa estadística caduca. |
| ↳ `casos`, `acierto`, `mov_medio` | Veces que se dio antes ese extremo en esa ventana, fracción de aciertos y movimiento medio a favor (0,0113 = +1,13 %). |
| ↳ `valida` | Pasa los tres filtros: ≥ 6 casos, ≥ 60 % de acierto y media a favor. |
| ↳ `caducada` | El horizonte ya pasó desde que nació la señal. |
| ↳ `cuenta` | `valida`, no `caducada` y con inicio conocido: solo estas son evidencia. |
| ↳ `motivo` | Por qué no es válida (`menos_de_6_casos`, `acierto_menor_de_60`, `movimiento_medio_en_contra`, `inicio_incierto`). |

### `divergencia_fondos`

`estado` general: `ok`, `sin_datos` o `sin_rango_diario` (el proveedor no da máximos y mínimos diarios reales para ese activo). Si aparece `precios_retroajustados_por_roll`, los precios de los giros están en términos del contrato actual y no coinciden con un gráfico sin ajustar.

Dentro, `alcista` (precio con mínimo más bajo y fondos con mínimo más alto) y `bajista` (al revés). Cada una lleva los dos giros (`fecha`, `precio`, `fondos_neto`, `informe`) y su `estado`: `vigente`, `superada` (el precio ya ha ido más allá del segundo giro), `antigua` o `pendiente_de_informe`. Solo la vigente genera aviso. No puntúa.

### `estacionalidad`

| Campo | Significado |
|---|---|
| `desde`, `hasta` | Ventana analizada (por defecto, las próximas 4 semanas). |
| `estado` | `valida` (vota), `fragil`, `contradictoria`, `anulada`, `sin_ajuste_de_roll`, `neutral` o `sin_datos`. |
| `direccion`, `anios_a_favor`, `anios_total`, `media` | Resultado con el histórico principal (15 años). |
| `anios_usados` | Primer y último año de la muestra (por ejemplo `2011-2025`). |
| `historicos` | Subidas, bajadas, media y dirección con 5, 10 y 15 años. |
| `robustez[]` | El mismo cálculo moviendo la ventana −6, −3, +3 y +6 días, y si `funciona`. |
| `subventana` | Ventana corta (14 días) que empieza el mismo día. |

### `valoracion`

| Campo | Significado |
|---|---|
| `estado` | `infravalorado` (alcista), `sobrevalorado` (bajista), `en_rango`, `conflicto` o `sin_datos` (con `motivo`, por ejemplo `precios_atrasados`). |
| `componentes.<REF>.valor` | De −100 a +100 frente a `DXY`, `ORO`, `BONOS` (ZB) y `TIPOS` (DGS10). ≤ −75 infravalorado; ≥ +75 sobrevalorado. |
| `componentes.<REF>.vota` | Si esa referencia cuenta para la dirección (por defecto, `TIPOS` no). |
| `infravalorado_frente_a` / `sobrevalorado_frente_a` | Referencias que votan en cada lado. |

---

## Campos de los demás comandos

**`atlas escanear`**: `fecha_corte`, `reglas`, `con_sesgo`, `total`, `errores` y `activos[]`. Cada fila: `activo`, `nombre`, `grupo`, `sesgo`, `fuerza`, `puntuacion`, `motivo_neutral`, `cot` (dirección o estado), `cot_estadisticas_validas`, `estacionalidad` (dirección / estado), `valoracion` (estado), `avisos` (cuántos), `cot_informe`, `precio_hasta` y, en divisas con par invertido, `pares_invertidos`. Las filas describen siempre el futuro.

**`atlas estacional`**: los campos de `estacionalidad` más `serie`, `calidad_serie`, `fecha_corte`, `anios_usados` (lista) y `retorno_por_anio`. Es el mismo cálculo que usa `atlas sesgo`, con los mismos controles de datos atrasados y de roll.

**`atlas probar`**: `cortes_evaluados`, `fechas_con_alguna_senal`, `resultado` (por dirección y `TODOS`), `por_fuerza`, `por_grupo`, `por_activo` y `tasa_base_por_activo`. Cada celda lleva `senales`, `acierto`, `acierto_esperado` (lo que habría acertado esa dirección sin señal en los mismos activos), `exceso` (la diferencia: lo único que aporta el sesgo), `error_tipico`, `mov_medio` y `mediana`. Lee siempre `advertencias`.

---

## Cómo se decide el sesgo

Las reglas están en un único archivo legible: [atlas/reglas_sesgo.yaml](atlas/reglas_sesgo.yaml). Se pueden cambiar sin tocar código; una regla mal escrita da un error claro al arrancar.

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

Decisiones propias donde el método no es explícito (marcadas `[INTERPRETACIÓN]` en el YAML y explicadas en el informe final):

- Valoración + estacionalidad dan un sesgo débil sin COT. Para que solo el COT pueda sostener un sesgo: `anclas: [cot]`.
- Una estacionalidad válida en contra resta. Para que solo pueda sumar: `estacionalidad_puede_restar: false`.

---

## Fuentes de datos

| Dato | Fuente | Notas |
|---|---|---|
| COT | API pública de la CFTC (Socrata `6dca-aqww`, Legacy Futures Only). Respaldo: ficheros anuales `deacot{año}.zip` | Oficial |
| Fecha de publicación del COT | Tabla de anuncios de la CFTC (cierres del gobierno, correcciones) + regla de festivos federales | Ver [atlas/datos/publicaciones.py](atlas/datos/publicaciones.py) |
| Precios de futuros | Yahoo Finance (`GC=F`, `ES=F`…) | Continuo del proveedor; los saltos de roll se retroajustan al leer ([atlas/datos/rolls.py](atlas/datos/rolls.py)) |
| Divisas al contado | FRED (Reserva Federal, tipos de cambio H.10) | Para estacionalidad y casos. Se publican con una semana de retraso |
| Índices de contado | Yahoo (`^GSPC`, `^NDX`, `^DJI`, `^RUT`, `^N225`) | Para estacionalidad y casos |
| Tipo a 10 años | FRED `DGS10` | Oficial |

---

## Tests

```bash
python -m pytest            # tests con datos reales congelados; no necesita internet
python -m pytest --red      # añade los contrastes en vivo con la CFTC (unos 4 minutos)
```

Los tests usan instantáneas reales guardadas en `tests/fixtures` (filas literales de la CFTC y precios de Yahoo y FRED). Con `--red` se comprueba además que la API de la CFTC y sus ficheros anuales coinciden celda a celda en los 42 futuros.

---

## Estructura

```
atlas/
  catalogo.yaml        activos, códigos CFTC, símbolos y alias
  reglas_sesgo.yaml    todas las reglas del método
  cli.py               línea de comandos
  sesgo.py             combinación final
  backtest.py          atlas probar
  datos/               cot.py, publicaciones.py, precios.py, rolls.py, almacen.py
  calculo/             cot_indice.py, cot_casos.py, divergencias.py, estacional.py, valoracion.py
tests/                 tests y datos reales congelados
docs/                  especificación, auditoría de la app anterior, informe final y resultados
```
