# ATLAS — Corrección de la cuarta ronda (informe v5)

Fecha: 2026-12-08. Reglas: `2026-12-08-v11`. Parte de `fe04adf`. Fecha de corte de los escaneos: 2026-12-07 (hora de Nueva York), con el COT del 1-dic.

## Resumen

- **Ningún sesgo de los 42 futuros cambia.** Escaneo de hoy con la v10 y con la v11 sobre los mismos datos: idénticos (15 ALCISTA, 8 BAJISTA, 19 NEUTRAL).
- **Los símbolos que usas ya no son desconocidos:** `xyz:SILVER`, `xyz:EUR`, `xyz:JPY` (invertido), `xyz:XYZ100`, `xyz:TSLA`, `GER40`, `AUDJPY` y `EURJPY`.
- **HYPE, confirmado:** su serie de Yahoo `HYPE32196-USD` es el mismo token que el de Hyperliquid.
- **Las dos variantes van apagadas** (`activo: false` y `cot_exige_commercials: false`). Abajo está su resultado lado a lado: **decides tú**.

## 1. Símbolos nuevos

Comprobados el 8-dic con la API pública de Hyperliquid (precio actual y velas diarias de los últimos 4 meses) frente a Yahoo. Archivo: [resultados/ronda4b_hyperliquid_frente_a_yahoo.json](resultados/ronda4b_hyperliquid_frente_a_yahoo.json).

| Símbolo | Modo | Se analiza con | Comprobación |
|---|---|---|---|
| `xyz:SILVER` | futuros | SI | Cotiza 45,4; razón mediana frente a SI=F de 1,0015 |
| `xyz:EUR` | futuros | EUR | Cotiza EURUSD (1,087); razón 0,9996 frente a EURUSD=X y correlación de rendimientos 0,997. Mismo sentido que el futuro |
| `xyz:JPY` | futuros, **invertido** | JPY | Cotiza USDJPY (160,3); razón 1,0003 frente a JPY=X y correlación 0,997. Va al revés que el futuro: da el mismo sesgo que `USDJPY` (hay test). En el escaneo aparece como `tambien_como_invertido` del futuro JPY |
| `xyz:XYZ100` | futuros | NQ (perfil de índices) | Va con el Nasdaq-100: razón 1,0003 frente a ^NDX, correlación de rendimientos 0,94 |
| `xyz:TSLA` (`TSLA`) | sin_cot | Yahoo TSLA, desde 2010 | Razón 0,9996 |
| `GER40` (`DAX`) | sin_cot, grupo índices | Yahoo `^GDAXI`, desde 1987 | Tiene serie. Índice sin COT: estacionalidad + valoración y solo largos |
| `HYPE` | sin_cot | Yahoo `HYPE32196-USD`, desde 2024-11 | **Confirmado:** razón 1,0001 y correlación 0,999 con los cierres de Hyperliquid |
| `AUDJPY`, `EURJPY` | **cruce** | Futuros AUD y JPY; EUR y JPY | Ver abajo |

**Cruces (bloque `sesgo_cruce`).** Se calcula el sesgo de los futuros de las dos patas con las reglas de siempre.

- El cruce tiene sesgo **solo si las dos patas lo tienen y en direcciones contrarias**: base ALCISTA y cotizada BAJISTA dan ALCISTA; al revés, BAJISTA.
- Si no, NEUTRAL con motivo: `cruce_una_pata_neutral`, `cruce_las_dos_patas_neutrales` o `cruce_las_dos_patas_en_la_misma_direccion`.
- Si a una pata le faltan datos, el cruce sale `estado: sin_datos` con `cruce_pata_sin_datos`: no se calcula.
- La fuerza es la de la pata más débil. Es una interpretación mía, marcada en el YAML.
- Respaldo: manual de NEO 2.1.4 («se leen los COT de las dos divisas») y su ejemplo AUDJPY del 25-nov.
- No añade nada más: el cruce no tiene COT, estacionalidad ni valoración propios.
- Hoy: **AUDJPY NEUTRAL** (AUD alcista débil, JPY neutral) y **EURJPY NEUTRAL** (las dos patas neutrales). Con datos congelados, AUDJPY salía ALCISTA el 16-feb-2025: AUD alcista y JPY bajista.

Hoy, ninguno de los activos nuevos sin COT tiene sesgo:

- `GER40`: `sin_cot_solo_estacionalidad`;
- `xyz:TSLA`: `sin_cot_sin_evidencia` (estacionalidad alcista pero frágil);
- `HYPE`: sin estacionalidad, porque solo tiene 2 años.

## 2. Variante: cripto con menos años (apagada)

`sesgo_sin_cot.estacionalidad_con_menos_anios: {activo: false, min_anios: 4}`. Encendida, si una serie no tiene 15 años, la estacionalidad se calcula con los que tenga (al menos 4). Exige todos esos años y la misma robustez, y sale marcada `menor_robustez` con un aviso.

Escaneo de hoy, lado a lado: [escaneo_v11_2026-12-07.json](resultados/escaneo_v11_2026-12-07.json) (apagada) frente a [escaneo_v11_variante_cripto_2026-12-07.json](resultados/escaneo_v11_variante_cripto_2026-12-07.json) (encendida).

| Activo | Años | Apagada | Encendida |
|---|---|---|---|
| TRX | 9 | NEUTRAL (solo valoración) | **ALCISTA débil** (estacionalidad válida con 9 años + valoración) |
| SOL | 6 | NEUTRAL | NEUTRAL (estacionalidad neutral) |
| XRP, BNB, DOGE, ADA | 9 | NEUTRAL | NEUTRAL (estacionalidad neutral) |
| HYPE | 2 | NEUTRAL | NEUTRAL (2 años, menos del mínimo de 4) |
| AAPL, GER40, xyz:TSLA | 15 o más | igual | igual (la variante no les afecta) |

## 3. Variante: el retail solo no sostiene un sesgo (apagada)

`sesgo.cot_exige_commercials: false` [Bernd B1]. Encendida, si no cuenta ninguna estadística de Commercials, las de minoristas no cuentan, ni alcistas ni bajistas. Si Commercials cuenta, todo sigue igual, también el refuerzo y el conflicto.

**Escaneo de hoy** ([escaneo_v11_variante_retail_2026-12-07.json](resultados/escaneo_v11_variante_retail_2026-12-07.json)):

| | ALCISTA | BAJISTA | NEUTRAL |
|---|---|---|---|
| Apagada (v11) | 15 | 8 | 19 |
| Encendida | 10 | 4 | 28 |

Pasan a NEUTRAL 9 futuros: ZL, AUD, BTC, RB y GBP (eran alcistas) y BZ, ZC, HE y SB (eran bajistas). Los cruces siguen NEUTRAL.

**Backtest por periodos.** Encendida: [backtest_v11_variante_retail_periodos.json](resultados/backtest_v11_variante_retail_periodos.json). Apagada: [backtest_v11_periodos.json](resultados/backtest_v11_periodos.json), ejecutado hoy y cifra a cifra igual que el de la v10. Exceso sobre la tasa base a 4 semanas / 8 semanas / 3 meses:

| Periodo | Sesgo | Apagada | Encendida |
|---|---|---|---|
| Ajuste 2012-2019 | ALCISTA | 986: +3,6 / +3,9 / +4,2 (± 1,6) | 669: +3,8 / +4,6 / +4,2 (± 1,9) |
| | BAJISTA | 432: −1,8 / −1,7 / −0,7 (± 2,4) | 243: −1,3 / −3,0 / +0,1 (± 3,2) |
| Validación 2020-2026 | ALCISTA | 781: −0,3 / +1,7 / +0,6 (± 1,8) | 557: +0,1 / +4,5 / +1,9 (± 2,1) |
| | BAJISTA | 484: −1,1 / +2,4 / −3,1 (± 2,3) | 312: +4,6 / +8,5 / +1,2 (± 2,8) |

Cómo leerlo:

- **En el ajuste, la variante no mejora de forma apreciable.** Las diferencias caben en el error: el alcista sube unas décimas y el bajista queda igual de pobre.
- **En la validación mejora**, sobre todo el bajista.
- Pero esta variante nació mirando la validación: el diagnóstico de la ronda 4 vio allí que los bajistas de minoristas eran los que más restaban. Por eso su resultado en 2020-2026 **ya no es una prueba fuera de muestra**. Con el criterio que venimos usando (decidir solo con 2012-2019), los datos no bastan para activarla.
- Lo que sí tiene es respaldo del método (B1: «se sigue a los Commercials y se va contra el retail»).
- Si la activas, hay alrededor de un tercio menos de señales: de 1.418 a 912 en el ajuste y de 1.265 a 869 en la validación.

## 4. Referencias «p» de Bernd

`bernd-youtube-aprendizajes.md` y `metodo-bernd-two-step.md` **siguen sin estar en este equipo**: los he vuelto a buscar en Descargas, Escritorio y Documentos. No he podido contrastar ninguna referencia «p» ni los minutos de vídeo. Sí están contrastadas con el manual (`Manual_Setups_Bernd_para_Claude.md`) las citas B1, B5, B9 y B13, y la regla de los cruces (2.1.4 y ejemplo 7.2).

## 5. Comprobaciones

| Comprobación | Resultado |
|---|---|
| Suite en Python 3.11.15 con las versiones mínimas (pandas 2.2.3, numpy 1.26.4, pyarrow 16.1.0) | 553 correctos, 2 saltados (los de `--red`, como siempre; ninguno nuevo) |
| Suite en Python 3.11.15 y 3.12.13 con las últimas versiones | 553 correctos, 2 saltados en cada una |
| Paquete instalado con `pip install .` en 3.12, fuera del repositorio | Funciona; reglas v11 registradas |
| `pytest --red` (incluye el COT de la API de la CFTC frente a sus ficheros anuales en los 42 futuros) | 555 correctos: **0 diferencias** |
| Los 42 futuros, v10 frente a v11 sobre los mismos datos | Idénticos. Y con los interruptores de la ronda 4 apagados, siguen reproduciendo el escaneo v9 congelado |
| Versión de reglas | `2026-12-08-v11`, registrada (huella `defa1c20d45cc6e3`) |

Archivos: [resultados/tests_python_3.11_3.12.txt](resultados/tests_python_3.11_3.12.txt) y [resultados/tests_red.txt](resultados/tests_red.txt).


**Revisión independiente.** Un revisor sin mis conclusiones revisó el commit de la corrección. Encontró que ningún futuro cambia, que la dirección de los cruces y la inversión de `xyz:JPY` son correctas, que no hay look-ahead y que ninguna de 72 rutas de la CLI da una traza. Lo que señaló, ya corregido y con tests:

- `xyz:JPY` salía en `tambien_como` del futuro JPY, que da el sesgo contrario: ahora va en `tambien_como_invertido`.
- Un cruce con una pata sin datos salía como si la pata fuera neutral: ahora es `sin_datos`.
- `atlas estacional` de un activo sin COT no usaba la variante de menos años, y en un cruce no validaba `--fecha`.
- La fila del escaneo no marcaba la menor robustez.
- La explicación de la correlación de las divisas era errónea (era un desfase de fechas).
- Una errata sobre `xyz:TSLA` en este informe.
- Tres mutantes sobrevivían (Commercials que no cuenta, cruce con nombre del catálogo y descarga de las patas): ahora mueren.

## 6. Lo que no he podido comprobar

- Las referencias «p» y los minutos de vídeo (apartado 4).
- Que `xyz:XYZ100` replique exactamente el Nasdaq-100: el nivel coincide (razón 1,0003), pero la API de Hyperliquid no dice qué subyacente tiene.
- La ejecución de EURJPY en el CFD de FundedNext: el manual nombra el cruce, pero no lo he visto en la lista de FundedNext.
- La comparación con Hyperliquid cubre solo 4 meses (es lo que da su API de velas). La identidad de HYPE se apoya en esos 4 meses.
- En las divisas, Yahoo pone a la barra diaria una fecha un día distinta de la de Hyperliquid. Con ese día de desfase, la correlación de rendimientos es 0,997. En una primera versión de la comparación la atribuí a horas de cierre distintas; la revisión vio que era un desfase de fechas y la comparación ya lo tiene en cuenta.
