# Especificación de ATLAS (encargo original, 2026-11-26)

ATLAS es un motor de datos (sin interfaz) que calcula el SESGO (Paso 1 del método de Bernd Skorupinski, "Two Mechanical Steps", Supply & Demand) de activos reales, igual que hace su software OTC. Lo usarán Dan y su asistente de trading (NEO) desde la línea de comandos.

## Contexto

Existe una app anterior auditada (TradingEngine). Conclusión de la auditoría: la capa COT y el índice COT están verificados (0 diferencias con la CFTC) y se reutilizan; la lógica de sesgo, estacionalidad y valoración se rehace. No se copia nada de interfaz, Electron, FastAPI, Hyperliquid, zonas, setups, simulación, pipeline.py, contract.py, api.py, bias.py, step1.py ni bernd_framework.py.

## Requisitos generales

- Python 3.11+, multiplataforma (Windows y Linux): nada de rutas fijas de Windows; la carpeta de datos se configura con una variable de entorno (ATLAS_DATA_DIR) y por defecto ./data.
- Dependencias mínimas (pandas, numpy, requests, pyarrow, pyyaml, pytest). Sin claves de pago obligatorias.
- Git desde el primer momento, con commits pequeños y claros. Al final, preparado para subir a un repositorio privado de GitHub.
- NUNCA inventar, simular ni rellenar datos. Si falta un dato, el resultado lo dice ("sin_datos") y no vota.
- Sin look-ahead: el COT se publica el viernes con datos del martes; con --fecha X solo se usa lo publicado antes de X (incluidos los aplazamientos por festivos de 1992-2027, sacados del calendario oficial de la CFTC).

## Activos (catalogo.yaml)

Activos reales con COT, no perpetuos: divisas (EUR, GBP, JPY, AUD, NZD, CAD, CHF, MXN y DXY), metales (oro, plata, platino, paladio, cobre), energía (WTI, Brent, gas natural, heating oil, RBOB), índices (S&P 500, Nasdaq 100, Dow, Russell 2000, Nikkei), bonos (ZN, ZB, ZF), agrícolas y softs (trigo, maíz, soja, harina, aceite de soja, café, cacao, azúcar, algodón, zumo de naranja, ganado vivo, feeder cattle, cerdo magro) y Bitcoin/Ether CME.

Por cada uno: código CFTC, símbolo de precio, mercado, si el par va invertido (p. ej. USDJPY frente al futuro JPY) y una lista de alias del símbolo CFD habitual (XAUUSD, XAGUSD, EURUSD, US500, NAS100, USOIL…) para que se pueda pedir por cualquiera de los dos nombres.

## Cálculos (reglas del método)

1. **COT, índice**
   - Posición neta de Commercials, Non-Commercials (fondos) y Non-Reportable (minoristas).
   - Índice 0-100 (min-max) en 5 ventanas: 6 meses, 1, 2 y 3 años y todo el histórico. Extremo = 80 o más, o 20 o menos.
   - Minoristas se interpretan a la contra; Commercials a favor.
   - Las 5 ventanas cuentan (no solo 6 meses): informar en cuántas de las 5 hay extremo para cada grupo.
2. **COT, ¿ha funcionado antes ese extremo?**
   - Para Commercials y para minoristas, buscar en el histórico todas las veces que se dio el mismo extremo en la misma ventana (sin solapes) y medir lo que hizo el precio después a 4 semanas, 8 semanas y 3 meses: número de casos, % de acierto y movimiento medio. Entrada en el primer cierre tras la publicación.
   - La estadística SOLO cuenta como evidencia si pasa los 3 filtros: al menos 6 casos, al menos 60 % de acierto y movimiento medio a favor. "100 % con 4 casos" NO cuenta.
   - Caducidad: si el horizonte de la señal ya ha pasado desde que se dio, esa estadística está caducada y no se usa.
   - Este filtro SÍ decide el sesgo (en la app vieja era solo informativo; ese era el fallo principal).
3. **Fondos (Non-Commercials)**: solo para divergencias en giros (precio con mínimo más bajo y fondos con mínimo más alto, y al revés), usando máximos y mínimos diarios reales y con los dos puntos alineados en el tiempo. Una divergencia en contra es un aviso, no cancela.
4. **Estacionalidad**
   - Rentabilidad en % por fecha de calendario (no por número de sesión ni con deltas absolutos), con 5, 10 y 15 años.
   - Para la ventana pedida (por defecto, las próximas 4 semanas): dirección, años a favor sobre el total y rentabilidad media.
   - Prueba de robustez: mover las fechas ±3 y ±6 días; si deja de funcionar, marcarla "frágil". Si 5/10/15 años se contradicen o dos ventanas de la misma semana se anulan, se ignora.
   - Prueba de aceptación: S&P 500 (ES) del 26-nov al 23-dic debe salir ALCISTA con 11 de 15 años.
5. **Valoración**: ROC(10) del activo menos ROC(10) de la referencia, normalizado min-max a -100..+100 sobre 100 barras, frente a DXY, oro, bono a 30 años (ZB) y tipo de interés a 10 años (FRED DGS10). Por debajo de -75 infravalorado; por encima de +75 sobrevalorado. Para TODOS los activos, no solo índices.
6. **Sesgo final**
   - Combina COT (paso 1 y 2), estacionalidad y valoración. La estacionalidad nunca decide sola.
   - Salida: ALCISTA, BAJISTA o NEUTRAL (neutral = no se opera ese activo), con una nota de fuerza (fuerte / moderado / débil) y la lista exacta de evidencias a favor y en contra.
   - Índices bursátiles: solo sesgo alcista o neutral (el método no vende índices en corto).
   - Las reglas de combinación deben estar en un único archivo de configuración legible (reglas_sesgo.yaml), explicadas, para poder ajustarlas sin tocar código.

## Uso (CLI, salida JSON)

- `atlas actualizar` → descarga/actualiza COT y precios (caché local en parquet)
- `atlas sesgo GC` → JSON del sesgo de un activo (también acepta alias: `atlas sesgo XAUUSD`)
- `atlas sesgo GC --fecha 2024-03-01` → el sesgo tal como se habría visto ese día
- `atlas escanear` → todos los activos en una tabla JSON ordenada por fuerza del sesgo
- `atlas estacional ES --desde 2026-11-26 --hasta 2026-12-23`
- `atlas probar` → backtest del propio sesgo con cortes de fecha (aciertos a 4s/8s/3m)

El JSON debe ser pequeño (pocos KB por activo), con fecha del último informe COT usado, fecha de los precios y todas las evidencias trazables (ventana, casos, % de acierto, movimiento medio, horizonte, estacionalidad y valoración).

## Tests (obligatorios, con datos reales)

- COT frente a la CFTC: 0 diferencias en todos los futuros del catálogo.
- Índice COT recalculado a mano para 3 activos (oro, EUR, ES).
- Sin look-ahead (incluidos festivos).
- Casos por extremo: filtro 6/60/+, caducidad, horizontes y sin solapes.
- Estacionalidad: la prueba de aceptación del ES.
- Valoración recalculada a mano para 2 activos.

## Entrega

Por fases, sin pasar a la siguiente hasta que los tests de la anterior pasen: 1) datos COT + catálogo; 2) índice + casos por extremo; 3) estacionalidad; 4) valoración; 5) sesgo + CLI; 6) backtest.

Al terminar: README en español (instalación en Windows y Linux, comandos, qué significa cada campo del JSON) e informe final con qué está verificado y con qué prueba, qué no se ha podido verificar y el resultado de `atlas escanear` de hoy. Si algo del método no está claro, se deja como opción configurable y se dice en el informe; no se inventa.
