# Notas de trabajo de la auditoría (2026-11-26)

Este archivo complementa a `AUDITORIA_MOTOR_TradingEngine.md`. Recoge qué se hizo, cómo y dónde está cada prueba.

## Contenido de la carpeta

| Archivo | Qué es |
|---|---|
| `AUDITORIA_MOTOR_TradingEngine.md` | Informe final: veredicto, tablas, verificación y plan |
| `evidencias/cftc_oficial/088691.json` | COT Legacy Futures Only del **oro** (COMEX), descargado de la API oficial de la CFTC |
| `evidencias/cftc_oficial/099741.json` | COT del **EUR FX** (CME) |
| `evidencias/cftc_oficial/13874A.json` | COT del **E-mini S&P 500** (CME) |
| `evidencias/precios_externos/SP500.csv` | FRED, serie `SP500` (fuente independiente para el S&P 500) |
| `evidencias/precios_externos/DEXUSEU.csv` | FRED, serie `DEXUSEU` (EUR/USD al contado, mediodía de Nueva York) |
| `evidencias/precios_externos/GC_yahoo.json` | Yahoo `GC=F`, 2 años, descargado hoy (es la misma fuente que usa el motor) |
| `evidencias/salida_motor/*_motor_extracto.json` | Extracto de la salida real del motor (`compute --json`) para GC, EUR y ES: COT, sesgo, patrón estacional y valoración |
| `evidencias/resultado_tests.txt` | Salida completa de `pytest` |

## Cómo se ejecutó (sin tocar la app)

- **Python:** el de la app, `%APPDATA%\Trading Engine\pyenv\Scripts\python.exe`.
- **Datos:** copia de `%APPDATA%\Trading Engine\data_cache` (carpetas `cot`, `prices`, `seasonal_reference`, `backtest` y `execution_prices`) en una carpeta temporal.
- **Variables de entorno:** `TERMINAL_DATA_DIR=<copia>`, `TERMINAL_OFFLINE=1`, `PYTHONDONTWRITEBYTECODE=1`.
- **Comando:** `python -m terminal compute --market GC|EUR|ES --json`.
- **pytest:** no estaba instalado en la app; se instaló solo en una carpeta temporal (`pip install --target`).
- **Tests:** `pytest tests -q -p no:cacheprovider`, con una carpeta de datos vacía para no escribir en el repositorio.

## Verificaciones hechas a mano

1. **COT, caché frente a la CFTC:** cruce por `report_date` de los 7 campos (OI, Comm L/S, NC L/S, NR L/S).
   - Resultado: 0 celdas distintas.
   - Oro: 1.943 informes; EUR: 1.465; ES: 1.518.
2. **Índice COT recalculado:** `(neto − mín) / (máx − mín) × 100`, por número de informes y por semanas de calendario, en 6M, 1A, 2A, 3A y MAX.
   - Resultado: idéntico al motor en los 3 grupos y los 3 activos.
   - Que 2A y 3A coincidan es real: el mínimo y el máximo están dentro de los últimos 2 años.
3. **Estacionalidad:**
   - Primero reproduje exactamente el método del motor (deltas absolutos por sesión ordinal, sin tendencia, 20 sesiones): ES −2,888, GC +3,436, EUR +0,009.
   - Después calculé el método estándar en % por fecha de calendario, del 26-nov al 23-dic, con 15, 10 y 5 años.
   - Por último, la prueba de robustez moviendo las fechas −6, −3, +3 y +6 días.
4. **Valoración:** `ROC10(activo) − ROC10(referencia)`, min-max sobre 100 barras → −100..100.
   - Recalculado para GC y EUR: idéntico.
   - ES difiere ligeramente porque el motor usa el futuro `ES=F` y yo usé `^GSPC`.
5. **Precios:**
   - `^GSPC` frente a FRED: mediana 0,000 %, máxima 0,119 %.
   - `6E=F` frente a DEXUSEU: mediana 0,11 % (esperable: futuro frente a contado).
   - Stooq hoy devuelve una página HTML anti-bot: no sirve como fuente.

## Hallazgos de código, con su ubicación

- Solo vota la ventana de 6M: `terminal/config/markets.yaml` (`cot_primary_window: "6M"`), `engines/crowd.py:497` y `positioning.py:27`.
- Filtro 6/60/+ solo informativo: `research/crowd_episodes.py:36`. Solo lo usa el endpoint de investigación (`api.py:1586`).
- El sesgo activo es `BERND_FRAMEWORK_V2`: `bernd_framework.py:31-38` sustituye la estacionalidad estadística por el patrón OTC.
- Patrón estacional con deltas absolutos: `engines/otc_context.py` (`seasonal_pattern`).
- La valoración solo se aplica a acciones: `step1.py:35-50` y `config/step1_policy.json`.
- Las referencias de valoración son solo DXY, GOLD y BONDS, sin tipos de interés: `data/otc_reference.py`.
- Faltan los aplazamientos por festivo anteriores a 2026: `data/publications.py`. Ejemplo: el informe del 2024-11-26 no está en la lista.
- Divergencias de Non-Commercials sobre cierres de martes, no sobre máximos y mínimos diarios: `engines/price_funds_divergence.py`.
- Repositorio: último commit el 2026-10-01; 200 archivos sin seguimiento y 86 modificados en `terminal/` y `tests/`.

## Resultado de los tests

- 1.921 pasan, 47 fallan, 16 errores, 64 omitidos.
- Causa principal de los fallos: la carpeta de datos vacía (`Offline COT cache unavailable`, `baseline_*/ZN.json` inexistente, `Offline price cache unavailable`).
- Los tests del núcleo COT contra la CFTC (`test_master_official_fixtures.py`) y `test_engines.py` pasan.

## No comprobado

- La paridad con los indicadores TradingView/OTC originales: los ficheros `*_OTC.txt` no están en el repositorio.
- El oro frente a una fuente oficial gratuita.
- Si la regla de que solo vota 6M pertenece al método original.
- Una ejecución online completa del motor.
