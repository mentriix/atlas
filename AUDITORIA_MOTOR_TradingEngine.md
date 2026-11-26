# Auditoría del motor — TradingEngine (Paso 1: sesgo)

Fecha: 2026-11-26 · Carpeta auditada: `C:\Users\alera\Desktop\Trading\TradingEngine` · No se ha modificado nada en ella.
El motor se ejecutó sobre una **copia** de la caché (`TERMINAL_DATA_DIR` en el scratchpad, `TERMINAL_OFFLINE=1`) con el Python de la app (`AppData\Roaming\Trading Engine\pyenv`).

---

## 1. Veredicto

**B) Sirve con arreglos.** Pero hay que separar dos cosas:

- **La capa de datos COT y el cálculo del índice COT están bien.** Los datos coinciden con la CFTC celda a celda (0 diferencias en 4.926 informes de oro, EUR y S&P) y los índices de las 5 ventanas son los mismos que recalculé yo por mi cuenta. Las fechas de publicación (martes → viernes) están bien controladas. Estas piezas se pueden reutilizar tal cual.
- **La lógica de sesgo del método no cumple la referencia.** Faltan piezas centrales o están mal conectadas:
  - las estadísticas históricas por extremo (casos / % de acierto / movimiento medio / 4s-8s-3m con el filtro 6-60-positivo) existen solo como herramienta de investigación, solo para Non-Reportable, y **no deciden el sesgo**;
  - no se marca ninguna estadística como "caducada";
  - solo vota la ventana de 6 meses;
  - la estacionalidad que decide el sesgo usa un método (deltas absolutos sin normalizar, solo 15 años, sin prueba de robustez) que **da la dirección contraria a los datos reales en el S&P 500**;
  - la valoración solo se aplica a acciones, nunca a futuros, y no incluye tipos de interés.

No hace falta empezar de cero: unas 1.200 líneas útiles (`data/cot.py`, `data/publications.py`, el núcleo de `engines/crowd.py`, `engines/otc_context.py`, `research/crowd_episodes.py`) son una buena base. El resto del proyecto (≈22.000 líneas de Python más la interfaz) es zonas, setups, simulación, caché de interfaz y Hyperliquid. No es motor de sesgo y conviene no arrastrarlo.

---

## 2. Mapa del proyecto

| Capa | Ubicación | Notas |
|---|---|---|
| Arranque | `electron/main.js` → `electron/backend.js` lanza `python -m terminal serve` (FastAPI en un puerto dinámico) | `launch_terminal.bat`: `update` y luego `serve` |
| CLI | `terminal/__main__.py` | `update`, `compute --market X --json`, `serve`, `validate`, `data-audit` |
| **Motor: datos** | `terminal/data/cot.py`, `publications.py`, `prices.py`, `rolls.py`, `sessions.py`, `store.py` (parquet) | Python 3, pandas, scipy, requests, pyarrow, PyYAML |
| **Motor: cálculo** | `engines/crowd.py` (COT), `engines/calendar_engine.py` (estacionalidad estadística), `engines/otc_context.py` (valoración y patrón estacional), `positioning.py`, `bias.py`, `step1.py`, `bernd_framework.py` (sesgo final) | Modo activo: `bias_mode: BERND_FRAMEWORK_V2` |
| Investigación | `terminal/research/*` (`crowd_episodes.py` = estadística por extremo), `engines/price_funds_divergence.py` | Solo se llaman desde un endpoint de investigación de la API (`api.py:1586`) |
| Fuera de alcance (no es sesgo) | `zones.py`, `setups.py`, `decision.py`, `situation.py`, `cases.py`, `backtest_zones.py`, `contract.py` (1.795 líneas), `api.py` (1.649 líneas) | Zonas, entradas y transporte a la interfaz |
| Interfaz | `terminal/web/*`, `ui/*`, `electron/*` | Ignorada |
| Conectores | `data/hyperliquid.py`, `perpetual_prices.py`, `fmp.py`, `alpha_vantage.py` | Hyperliquid solo identifica instrumentos; el análisis usa el subyacente |
| Configuración | `terminal/config/markets.yaml` (138 instrumentos: 32 futuros y 106 perpetuos), `step1_policy.json`, `bernd_framework.json`, `bias_interpretation.json` | |

Higiene del repositorio: el último commit es del 2026-10-01, y hay **200 archivos sin seguimiento y 86 modificados en `terminal/` y `tests/`**. El código que corre hoy no está versionado. Además hay cientos de carpetas `tmp/*` y `work/*` de ejecuciones anteriores, muchas con permisos denegados.

---

## 3. Fuentes de datos

| Dato | Fuente | ¿Oficial o fiable? | ¿Funciona hoy? | Observaciones |
|---|---|---|---|---|
| COT | CFTC Public Reporting API (Socrata `6dca-aqww`, Legacy Futures Only); respaldo: ficheros anuales `deacot{año}.zip` | **Oficial** | Sí (descargado hoy) | Consulta por código de contrato y verifica que el código coincide |
| Calendario de publicación del COT | Lista de fechas en `data/publications.py` (anuncios de la CFTC y calendario 2026) | Oficial, pero cargada a mano | — | Se acaba en 2026: en 2027 hay que ampliarla |
| Precios de futuros | Yahoo Finance v8 (`GC=F`, `6E=F`, `ES=F`…), continuo de la primera posición | No oficial; aceptable para investigación | Sí | Sin ajuste de roll en GC (`roll_method: provider_continuous_unverified_no_local_adjustment`) |
| Índices y divisas al contado | Yahoo (`^GSPC`, `EURUSD=X`) | No oficial | Sí | `^GSPC` coincide con FRED (mediana 0,000 %) |
| Stooq | Definido como proveedor | — | **No**: hoy devuelve una página HTML anti-bot en lugar del CSV | Proveedor muerto en la práctica |
| FMP / Alpha Vantage | Necesitan clave de API | De pago | No comprobado | Se usan para GCUSD y SIUSD de Hyperliquid |
| Valoración | Yahoo `DX-Y.NYB` (DXY), `GC=F` (oro), `ZB=F` (T-Bond 30 años) | No oficial | Sí | **No hay serie de tipos de interés** |
| Estacionalidad | La misma serie de precios (o una referencia: `^GSPC` para ES) | — | Sí | |

**¿Datos inventados o aleatorios?** No encontré datos sintéticos en el camino de producción. El único `np.random` es un bootstrap con semilla fija para intervalos de confianza. Lo que sí está "hardcodeado": las fechas de publicación especiales, las barras excluidas a mano (`data_exclusions` en `markets.yaml`, cada una con su motivo) y los umbrales de la política (80/20, ±75, 15 años, 20 sesiones).

---

## 4. Verificación de los cálculos contra la referencia

| # | Requisito de la referencia | Qué hace el motor | Estado | Prueba |
|---|---|---|---|---|
| 1a | Índice COT 0-100 en ventanas de 6M, 1A, 2A, 3A y multi-año | Min-max sobre la posición neta bruta en 26 informes (6M), 52/104/156 semanas y todo el histórico (MAX). Umbrales 80/20 (equivale a 0,2-0,8) | **Correcto** | Recalculado de forma independiente desde la CFTC: idéntico en las 5 ventanas × 3 grupos × 3 activos (§5) |
| 1b | Small specs a la contra, commercials a favor | Non-Reportable → contrario; Commercial → directo (`bias_interpretation.json`) | **Correcto** | GC: Commercial 6M = 91,5 → LONG. EUR: Commercial LONG y NR LONG (fade = SHORT) → CONFLICTO |
| 1c | Usar las 5 ventanas | `cot_primary_window: "6M"`: **solo vota 6M**; 1A, 2A, 3A y MAX son "contexto" | **Dudoso** (decisión propia de la app) | `crowd.py:497`, `positioning.py:27`. GC: NR en 1A = 16,3 (extremo corto) se ignora |
| 1d | Estadística histórica por extremo: casos, % de acierto, movimiento medio, 4s/8s/3m | `research/crowd_episodes.py`: primer informe en extremo, horizontes de 20/40/65 sesiones, entrada en el primer cierre tras la publicación, sin solapes, costes de 10 pb | **Bien calculado, mal integrado** | Solo para Non-Reportable (no Commercial). Solo se llama desde el endpoint de investigación. **No influye en el sesgo** |
| 1e | Filtro: ≥ 6 casos, ≥ 60 % de acierto, movimiento medio > 0 | Existe como campo informativo `own_6_60_positive_net_filter` | **Mal**: no filtra nada | `crowd_episodes.py:36`; ningún consumidor en `bias.py`, `step1.py` ni `bernd_framework.py` |
| 1f | Estadística "caducada" si su horizonte ya pasó | No existe | **Falta** | grep sin resultados |
| 1g | Non-commercials solo para divergencias en máximos y mínimos reales | `price_funds_divergence.py`: pivotes de ±2 informes semanales sobre cierres del martes | **Dudoso** | No son máximos y mínimos reales (cierres de martes, no extremos diarios). Solo en investigación; no se usa en el sesgo. Correcto que NC no vote (`DESCRIPTIVE_ONLY`) |
| 2a | Estacionalidad de 15 años (y 5/10) | El sesgo usa `seasonal_pattern`: 15 años completos (mínimo 5), media por sesión ordinal de **deltas absolutos de precio**, sin tendencia, proyección a 20 sesiones → signo = dirección | **Mal** | ES: el motor dice **SHORT** del 26-nov al 23-dic. Datos reales: 11 de 15 años al alza, media +0,92 %. Causa: deltas en puntos absolutos, que dan más peso a los años con precio alto (2018: −281 pts; 2022: −181 pts), más el ajuste de tendencia |
| 2b | Variantes de 5 y 10 años | No están en el sesgo. El motor estadístico (`calendar_engine`) usa 10/15/20/30/todo, pero **no decide el sesgo** en el modo activo | **Falta** | `bernd_framework.py:31-38` sustituye la estacionalidad por el patrón |
| 2c | Robustez moviendo fechas unos días → "frágil" | No existe | **Falta** | Mi prueba: GC con −6 días pasa a media −0,05 % (8/15), es decir, frágil; el motor lo da como LONG sin aviso. Además, el 80 % del valor de GC sale de 2025 (+411 de +3,4 netos) |
| 2d | Sin look-ahead en estacionalidad | Excluye el año en curso y usa cierres anteriores al corte | **Correcto** | `otc_context.py:62-66` |
| 3a | Valoración frente a DXY, oro y bonos | ROC(10) del activo − ROC(10) de la referencia, min-max de 100 barras → −100..100, umbrales ±75 | **Aritmética correcta** | Recalculado: GC/DXY −78,64; EUR/GOLD +85,81 (idénticos) |
| 3b | …aplicada a todos los activos | **Solo acciones** (`route()` → `EQUITY_VALUATION_SEASONALITY`). En futuros se calcula pero no se usa. Solo decide BONDS; DXY y oro son descriptivos | **Mal** respecto a la referencia | `step1.py:35-50`, `step1_policy.json` |
| 3c | Tipos de interés | No hay serie de tipos | **Falta** | `otc_reference.py`: solo DXY, GOLD y BONDS |
| 4 | Salida: sesgo con evidencia | JSON enorme (GC = 36 MB) con `market_bias`: estado, dirección, señales, conflictos y motivos | **Correcto pero inmanejable** | `compute --json`; el sesgo está mezclado con zonas, decisiones y transporte |

### Errores específicos

| Tipo | Hallazgo | Gravedad |
|---|---|---|
| Desfase de fechas del COT | Martes → disponible el viernes a las 21:00 UTC. La entrada del backtest es el primer cierre del día siguiente a la publicación. Bien hecho | OK |
| Look-ahead por festivos | Los aplazamientos rutinarios anteriores a 2026 (Acción de Gracias, Navidad, 4 de julio…) **no están en `publications.py`**. Ejemplo: el informe del 2024-11-26 se da por disponible el viernes 29, cuando salió el lunes 2-dic. Son unos 3-5 informes al año con ~1 sesión de ventaja en los backtests | Bajo |
| Revisiones de la CFTC | El histórico es la última versión ("latest vintage"), no lo publicado en su momento. Está declarado y hay registro de revisiones | Bajo (declarado) |
| Mapeo de contratos | Los 32 códigos CFTC revisados (EUR 099741, ES 13874A, GC 088691, CL 067651, ZB 020601…) son correctos. Las inversiones de USDJPY, USDCHF, USDCAD y USDMXN son coherentes (precio 1/x y COT invertido) | OK |
| División por cero | Protegida (`hi==lo` → None; OI=0 → NaN) | OK |
| Datos que faltan | El último informe incompleto se rechaza; los huecos del histórico quedan en NaN y nunca se rellenan con 0 | OK |
| Roll de futuros | `GC=F` sin ajuste: los saltos de roll entran en los deltas estacionales y en el ROC de la valoración | Medio |
| 2A = 3A | En los 3 activos el índice de 2A y 3A coincide. **No es un error**: el mínimo y el máximo caen dentro de los últimos 2 años (comprobado con los datos de la CFTC) | OK |

---

## 5. Verificación de los 3 activos frente a datos oficiales

Informe COT del **2026-11-17** (publicado el viernes 2026-11-20). Datos descargados hoy de `publicreporting.cftc.gov` (dataset `6dca-aqww`).

### Datos brutos: caché del motor frente a la CFTC

| Activo | Código | Informes | Celdas distintas | OI | Comm L/S | NonComm L/S | NonRept L/S |
|---|---|---|---|---|---|---|---|
| Oro (GC) | 088691 | 1.943 | **0** | 407.834 | 77.005 / 270.755 | 210.051 / 43.919 | 47.263 / 19.645 |
| EUR FX (EUR) | 099741 | 1.465 | **0** | 866.032 | 494.278 / 384.986 | 230.074 / 372.784 | 89.829 / 56.411 |
| E-mini S&P (ES) | 13874A | 1.518 | **0** | 2.096.958 | 1.520.500 / 1.554.012 | 241.667 / 335.633 | 264.857 / 137.379 |

### Índice COT (motor = recálculo independiente en todos los casos)

| Activo | Grupo | 6M | 1A | 2A | 3A | MAX |
|---|---|---|---|---|---|---|
| GC | Commercial | **91,5 L** | 92,8 L | 94,4 L | 78,2 | 40,2 |
| GC | Non-Reportable | 24,9 | 16,3 S | 46,7 | 46,7 | 62,0 |
| GC | Non-Commercial | 13,3 S | 12,2 S | 8,0 S | 19,0 S | 57,6 |
| EUR | Commercial | **92,0 L** | 95,7 L | 95,7 L | 95,7 L | 69,5 |
| EUR | Non-Reportable | **82,8 L** | 36,9 | 45,1 | 45,1 | 68,6 |
| ES | Commercial | 43,1 | 43,1 | 52,4 | 50,5 | 50,6 |
| ES | Non-Reportable | **85,2 L** | 85,2 L | 76,1 | 76,1 | 59,0 |

L = extremo largo (≥ 80), S = extremo corto (≤ 20).

### Estacionalidad y valoración (precios reales)

| Activo | Patrón del motor (26-nov → 23-dic) | Real en %, 15 años (calendario) | 5 años | 10 años | Robustez ±3/±6 días | Valoración (motor = recálculo) |
|---|---|---|---|---|---|---|
| GC | LONG (+3,44 pts) | 9/15 al alza, media +0,31 % | 5/5, +3,28 % | 8/10, +1,97 % | −6 días: −0,05 % → **frágil** | DXY −78,6 · BONDS −100 (no se usa en futuros) |
| EUR | LONG (+0,009) | 10/15, +0,52 % | 4/5 | 7/10 | estable (9-11/15) | DXY −16,2 · GOLD +85,8 · BONDS −49,8 (no se usa) |
| ES | **SHORT (−2,89 pts)** | **11/15 al alza, +0,92 %** | 3/5, +0,99 % | 7/10, +0,54 % | 9-12/15, siempre positiva | DXY −82,8 · GOLD +73,1 · BONDS −100 (no se usa) |

Reproduje el número del motor con exactitud (−2,888 / +3,436 / +0,009). La discrepancia de ES no es un fallo de datos: **la dan el método (deltas absolutos sin normalizar más el ajuste de tendencia)**.

### Precios frente a una fuente independiente

- `^GSPC` (caché) frente a FRED `SP500`, 2016-2026: 2.512 días, diferencia mediana 0,000 %, máxima 0,119 %. **Correcto.**
- `6E=F` (futuro EUR) frente a FRED `DEXUSEU` (contado, mediodía de Nueva York): mediana 0,11 %, máxima 1,35 %. **Esperable** (base del futuro y distinta hora de cierre).
- `GC=F` (caché) frente a Yahoo descargado hoy: 0 diferencias. Es la misma fuente, así que no prueba independencia. **No pude contrastar el oro con una fuente oficial gratuita** (LBMA/CME no publican series gratuitas por API).

### Sesgo que emite el motor hoy

| Activo | Sesgo | Motivo |
|---|---|---|
| GC | **Alcista** (alineado) | Commercial 6M LONG + patrón estacional LONG. Nota: la estacionalidad es frágil y está dominada por 2025 |
| EUR | **En conflicto** | Commercial LONG frente a NR LONG (fade = SHORT) → `COT_GROUPS` |
| ES | **Neutral** | Sin extremo Commercial (`COMMERCIAL_REQUIRED`); el NR LONG en extremo no es ancla; el patrón estacional da SHORT, en contra de los datos reales |

---

## 6. Tests

- 1.433 funciones de test en 250 archivos, en su mayoría sobre zonas, setups, caché, transporte e interfaz (unos 87 archivos tocan web o UI).
- **Útiles para el motor:** `test_master_official_fixtures.py` compara el COT con instantáneas literales de la CFTC (11 mercados, todas las ventanas). Hay tests de look-ahead, de calendario de publicación (2012/2013/2019/2026) y de división por cero.
- **No prueban nada contra la realidad:** los tests de estacionalidad usan series sintéticas (`test_calendar_finds_seasonal_window`). No hay ningún test que contraste la estacionalidad o la valoración con precios reales, ni el filtro 6/60, ni la caducidad (que no existen).
- **Resultado de la ejecución** (offline, con una carpeta de datos vacía para no escribir en el repositorio): **1.921 pasan, 47 fallan, 16 errores, 64 omitidos** (2 min 22 s). La mayoría de los fallos se deben a ese entorno vacío, no al código: `Offline COT cache unavailable` (12), falta `baseline_*/ZN.json` (8), `Offline price cache unavailable` (6) y recuentos de universo a 0. El 57 % de los fallos están en `test_contract.py` (transporte a la interfaz). Los tests del núcleo (`test_master_official_fixtures.py`, `test_engines.py`) **pasan**. No volví a ejecutarlos con la caché real del repositorio porque escribirían en él.
- `pytest` no está instalado en el Python de la app; lo instalé solo en una carpeta temporal.

---

## 7. Reutilización

Se puede extraer el motor sin interfaz ni Hyperliquid: los módulos núcleo tienen pocas dependencias internas.

- `data/cot.py` → `config`, `store`, `http`, `publications`
- `engines/crowd.py` → `config`, `data.cot`, `methodology`, `positioning`, `interpretation`
- `engines/otc_context.py` → `data.sessions`, `data.prices`
- `research/crowd_episodes.py` → `backtest.weekly_crowd_table`, `data.cot`, `methodology`

No reutilizar: `pipeline.py`, `contract.py`, `api.py`, `bias.py`, `step1.py`, `bernd_framework.py`. Mezclan sesgo, zonas, transporte y políticas con hashes de especificación, y el resultado son lecturas de 36 MB.

---

## 8. Plan para la nueva versión (`motor`: solo sesgo, CLI y JSON)

**Estructura**

```
motor/
  datos/cot.py          ← copia de data/cot.py + publications.py (+ festivos 1992-2027 completos)
  datos/precios.py      ← Yahoo + fallback CSV local; ajuste de roll declarado (ratio) para futuros
  datos/catalogo.yaml   ← 32+ futuros CME/COMEX/NYMEX/ICE/CBOT: código CFTC, símbolo, inversión
  calculo/cot_indice.py ← _cot_index + metric_history de crowd.py (5 ventanas, 80/20)
  calculo/cot_casos.py  ← crowd_episodes generalizado: Commercial y NR, 4s/8s/13s,
                           filtro 6 / 60 % / media>0 que SÍ decide, caducidad por fecha de fin
  calculo/divergencias.py ← NC vs máximos/mínimos diarios reales (no cierres de martes)
  calculo/estacional.py ← retornos % por fecha de calendario, 5/10/15 años, robustez ±3/±6 días → "fragil"
  calculo/valoracion.py ← ROC(10) frente a DXY, oro, ZB y tipo a 10 años (FRED DGS10), para TODOS los activos
  sesgo.py              ← reglas explícitas → {alcista|bajista|neutral, evidencia[]}
  cli.py                ← `motor sesgo GC [--fecha 2024-03-01]` → JSON por stdout
tests/
  test_cot_vs_cftc.py   ← instantáneas reales de la CFTC (reutilizar tests/fixtures/master-cot)
  test_estacional_real.py ← valores esperados calculados a mano sobre FRED SP500 / DEXUSEU
  test_valoracion_real.py
  test_lookahead.py     ← al corte T no se usa ningún informe con publicación > T (festivos incluidos)
  test_casos.py         ← filtro 6/60/+, caducidad, horizontes, sin solapes
```

**Pasos**

1. Congelar el estado actual: hacer commit de lo que hay sin versionar en el repositorio original (es decisión tuya; yo no lo he hecho).
2. Copiar la capa COT y el índice con sus tests oficiales. Criterio de aceptación: 0 diferencias frente a la CFTC en todos los futuros.
3. Completar el calendario de publicación con los aplazamientos históricos por festivo (página de calendarios de la CFTC).
4. Reescribir la estacionalidad en %, con 5/10/15 años y la prueba de robustez. Aceptación: ES del 26-nov al 23-dic sale LONG con 11/15.
5. Aplicar la valoración a todos los activos y añadir la serie de tipos (FRED DGS10 / DGS2).
6. Convertir los casos por extremo en el filtro que decide el sesgo, con su caducidad.
7. Sesgo final con evidencia trazable (qué ventana, qué casos, qué estacionalidad, qué valoración) y JSON de pocos KB.
8. Hacer el backtest del propio sesgo con cortes `--fecha` y publicación real.

---

## 9. Lo que no pude comprobar

- La paridad con los indicadores originales (TradingView / OTC). Los archivos `*_OTC.txt` que cita la configuración no están en el repositorio, solo sus hashes.
- El precio del oro frente a una fuente oficial (solo lo comparé con la misma fuente, Yahoo).
- Si la elección "solo 6M vota" corresponde al método original. La configuración dice que viene del pack OTC suministrado; no lo puedo verificar.
- Ejecución online completa (refresco de todas las fuentes). Corrí el motor en modo offline sobre la caché de hoy.
