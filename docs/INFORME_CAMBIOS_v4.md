# ATLAS — Informe de cambios (cuarta ronda)

Fecha: 2026-12-07. Reglas: `2026-12-07-v10`. Parte de `60b5405` (reglas v9). Todos los números de este informe salen de los archivos de [resultados/](resultados/). Los escaneos son de hoy, 7-dic-2026, con el COT del 1-dic (último publicado).

## 1. Resumen

| # | Punto | Estado | Commit |
|---|---|---|---|
| 1 | Universo ampliado y modo `sin_cot` | **Hecho.** `atlas/universo.yaml`, `atlas clasificar`, `sesgo` y `escanear` con el universo | `bf5c0f0` |
| 2 | Perfil de índices de Bernd | **Hecho y activo.** Valoración frente a bonos (periodo 13) como ancla; COT como aviso; ciclo electoral informativo | `fbb4983` |
| 3 | Ventana COT de 15 años | **Hecha y activa** (`casos.anios_historia: 15`) | `45aed7b` |
| 4 | Reactivar el sesgo bajista | **Hecho.** Diagnóstico: el código es simétrico y el periodo de ajuste no respalda ninguna corrección del método. Reactivado con la misma barra que el alcista. Las divergencias (p11) pasan a R7 | `9283f1d` |
| — | Reglas v10, escaneos y backtest | **Hecho** | `9f66eb2` y siguientes |

Lo esencial:

- **Escaneo de hoy de los 42 futuros:** con la v9, 15 ALCISTA, 0 BAJISTA y 27 NEUTRAL. Con la v10, **15 ALCISTA, 8 BAJISTA y 19 NEUTRAL**. Cambian el sesgo 16 futuros y la fuerza otro más, cada uno por un punto concreto (apartado 6).
- **Bajistas de hoy:** ZB, ZN, BZ, ZC, ZM y HE (los candidatos que esperabas), más CHF y SB, que salen por la combinación de los 15 años y el bajista. CHF bajista en el futuro es **USDCHF alcista**.
- **Índices:** con el perfil, los cinco salen hoy NEUTRAL, porque ninguno está infravalorado frente a los bonos. YM y RTY pierden el ALCISTA que les daba el COT. NQ salía ALCISTA el 22-nov (−84,6 frente a bonos), la semana del largo de Bernd.
- **Activos sin COT:** hoy ninguno tiene sesgo. Las cripto no tienen 15 años de historia en Yahoo, así que su estacionalidad no vota y nunca tendrán sesgo con las reglas actuales.
- **Backtest con la v10:** sigue sin haber ventaja fuera de muestra. El bajista pasa de restar 3-5 puntos a quedarse en torno a cero.
- **No he podido leer** `bernd-youtube-aprendizajes.md` ni `metodo-bernd-two-step.md`, porque no están en este equipo. Las referencias p13, p14, p15, p49, p61, p81 y los minutos de vídeo los he tomado del encargo, sin poder comprobarlos. Lo que sí he contrastado con el manual (`Manual_Setups_Bernd_para_Claude.md`) lo cito con su id [B..].

## 2. Punto 1: universo ampliado y modo `sin_cot`

- **`atlas/universo.yaml`** es nuevo; `catalogo.yaml` sigue siendo solo de futuros con COT. Cada entrada lleva `simbolo`, `alias`, `modo`, `referencia`, `serie`, `ejecucion`, `estado` y una `nota` con de dónde sale cada dato.
- **Regla de clasificación:** si el nombre está en el catálogo (id, alias o par invertido), el modo es `futuros` con ese futuro. Si no, se busca en el universo. Un símbolo con futuro COT en modo `sin_cot` hace que el universo no cargue, así que un futuro nunca sale por el modo sin COT. Un test recorre todos los nombres del catálogo.
- **`atlas clasificar <símbolo>`** devuelve `modo`, `referencia`, `serie`, `motivo`, `estado` y `ejecucion`. Un símbolo desconocido da error (código 2), nunca un sesgo.
- `atlas sesgo` y `atlas escanear` aceptan el universo:
  - la salida lleva `modo`, `clasificacion` y, en modo sin COT, `cot: no_aplica` y `divergencia_fondos: no_aplica`;
  - `escanear` tiene `--modo futuros|sin_cot`;
  - el orden y los filtros anteriores no cambian (hay tests);
  - `actualizar` descarga también las series del universo;
  - `estado` las informa sin cambiar su código de salida.

**Tabla Hyperliquid → referencia.** Comprobada el 7-dic contra la API pública de Hyperliquid (`meta` del mercado principal y del dex `xyz`):

| Símbolo | Modo | Se analiza con | Estado |
|---|---|---|---|
| `xyz:GOLD` | futuros | GC | confirmado |
| `xyz:SP500` | futuros | ES | confirmado |
| `BTC` | futuros | BTC (CME) | confirmado |
| `ETH` | futuros | ETH (CME) | confirmado |
| `AAPL` (`xyz:AAPL`) | sin_cot | Yahoo AAPL, desde 1980 | confirmado |
| `SOL`, `XRP`, `BNB`, `DOGE`, `ADA`, `TRX` | sin_cot | Yahoo `XXX-USD`, desde 2017 (SOL desde 2020) | confirmado |
| `HYPE` | sin_cot | — | **pendiente_de_confirmar**: Yahoo no tiene `HYPE-USD`, y no está comprobado que `HYPE32196-USD` sea el mismo token |

La lista de cripto es la del encargo más ADA y TRX. No la he contrastado con una clasificación por capitalización.

**Cálculo sin COT** (bloque `sesgo_sin_cot`): estacionalidad (15 años y robustez, igual que en futuros) y valoración (las mismas referencias y `min_referencias`).

- Hay sesgo **solo si las dos votan y coinciden** [B5, B13; manual de NEO 2.1.4; confirmación de Dan del 2-nov].
- Fuerza con la escala de los futuros y tope moderado. Con los pesos 1 y 1, un sesgo sin COT es siempre débil (2 puntos).
- Aviso fijo: «sin_cot: sesgo de menor convicción».
- Si falta una o se contradicen: NEUTRAL con un motivo explícito.

Apple con datos congelados: ALCISTA el 15-jun-2026, con estacionalidad y valoración a favor; NEUTRAL `sin_cot_solo_valoracion` el 10-ago y `sin_cot_solo_estacionalidad` el 16-nov.

Arreglo colateral: Yahoo marca las acciones como `EQUITY`. Hasta ahora ATLAS habría tratado AAPL como un futuro sin ajuste de roll, y su estacionalidad no habría votado nunca. Ahora acciones y ETF son contado.

## 3. Punto 2: perfil de índices

Bloque `perfil_indices` con `activo: true`, para ES, NQ, YM, RTY y NIY:

- **El ancla es la valoración frente a BONOS**, con `periodo_roc: 13`. Si no hay dato de bonos, decide la de TIPOS [p13, p14, p49 del encargo; B9 en el manual: «infravaloración frente a los tipos de interés»]. DXY y oro se muestran, pero no votan.
- Infravalorado: ALCISTA débil (2 puntos). Con estacionalidad válida a favor: moderado. La estacionalidad en contra no resta («suma»).
- **El COT es un aviso:** no ancla ni resta. Sale en `avisos` con su dirección y sus estadísticas.
- Solo largos: sobrevalorado da NEUTRAL (`el_metodo_no_vende_indices_en_corto`).
- **Ciclo electoral** en `ciclo_electoral`: fase del año y ventanas del YAML con su fuente. Es informativo (`vota: false`). Hoy, 2026 es un año de midterm y está abierta la ventana de compra (8-oct → 31-dic). La mini-ventana de venta (10-17 dic) empieza el miércoles. Las cifras (+16,8 %, +4,6 %) son las del encargo y no las he verificado.

**Escaneo de hoy, con el perfil y sin él** ([resultados/escaneo_v10_2026-12-07.json](resultados/escaneo_v10_2026-12-07.json) frente a [resultados/escaneo_v10_sin_perfil_indices_2026-12-07.json](resultados/escaneo_v10_sin_perfil_indices_2026-12-07.json)):

| Índice | Sin perfil (COT) | Con perfil | Valoración frente a bonos (13) |
|---|---|---|---|
| ES | NEUTRAL | NEUTRAL | −40,9 |
| NQ | NEUTRAL | NEUTRAL | −21,8 |
| YM | ALCISTA fuerte | **NEUTRAL** | −42,8 |
| RTY | ALCISTA débil | **NEUTRAL** | −26,8 |
| NIY | NEUTRAL | NEUTRAL | +4,6 |

Hace falta −75 o menos para estar infravalorado. NQ el 22-nov-2026 estaba en −84,6 y salía ALCISTA con el perfil; sin él salía NEUTRAL.

## 4. Punto 3: ventana COT de 15 años

`casos.anios_historia: 15`: solo cuentan para la barra (≥ 6 casos, ≥ 60 %, media a favor) los casos nacidos en los 15 años anteriores a la fecha de corte.

- «Nacido» es la fecha de publicación del informe que abrió el caso; es una interpretación, marcada en el YAML y en el README.
- La ventana se mueve con `--fecha` y en el backtest, sin mirar el futuro.
- El histórico completo se sigue descargando y usando para los índices COT (ventana MAX) y para el backtest.

Solo con este punto (sobre la v9), hoy cambian de sesgo 6 futuros, y 2 más cuando además está activo el bajista:

- GBP, AUD, MXN y PL pasan a ALCISTA;
- KC y PA pasan a NEUTRAL;
- CHF y SB pasan a BAJISTA, pero solo con el bajista activo;
- ZL baja de moderado a débil.

Esperabas unos 10. Son 8 cambios de sesgo y 1 de fuerza.

Dentro de la ventana, los solapes entre casos se recalculan solo con los casos de la ventana: un caso nacido dentro no se pierde por solaparse con otro nacido antes, que ya no cuenta. Lo detectó la revisión independiente (apartado 8).

## 5. Punto 4: sesgo bajista

**Diagnóstico, antes de activarlo** ([resultados/ronda4_diagnostico_bajista.json](resultados/ronda4_diagnostico_bajista.json)):

1. **El código del COT es simétrico.** Hice una prueba espejo sobre los 42 futuros, cada 91 días de 2012 a 2026: intercambié largos y cortos en los tres grupos del COT y puse el precio en 1/x.
   - Resultado: **27.975 estadísticas, todas con la dirección contraria, los mismos casos y los mismos aciertos.**
   - En 489 cambia `valida`, y siempre solo por el filtro de la media: el rendimiento de un corto es −r y el de un largo sobre 1/x es −r/(1+r). Es aritmética de porcentajes, no un fallo.
   - Hay un test con datos congelados (GC, ZB, EUR, CL, ZC).
   - La prueba cubre la parte COT (índices, casos y señales). La estacionalidad, la valoración y las divergencias no se reflejan; las reglas de combinación sí son simétricas (test con los mismos puntos en los dos sentidos).
2. **Backtest de la v9 con el bajista permitido** (misma barra que el alcista): ajuste −0,6 / −1,4 / −0,6 (± 2,4) y validación −5,2 / −2,6 / −5,5 (± 2,8).
3. **Dónde pierde:**

   | Bajistas sostenidos por… | Ajuste 2012-2019 | Validación 2020-2026 |
   |---|---|---|
   | solo minoristas | −2,3 ± 3,5 (198) | **−9,7 ± 4,0** (149) |
   | solo Commercials | −0,3 ± 3,8 (172) | +1,4 ± 4,3 (138) |
   | los dos | +1,7 ± 5,6 (78) | −5,4 ± 10,3 (23) |

   En el alcista pasa algo parecido, aunque menos marcado (minoristas +2,9 / −0,9; Commercials +4,3 / +1,7). Por grupos, lo peor son los bonos (−7,7 y −11,1). No hay diferencia clara entre series de contado y de futuros, y las pérdidas se concentran en 2016, 2019 y 2020-2022.
4. **Conclusión:** en el periodo de ajuste ninguna de esas diferencias supera su error. **No hay una causa del método que se pueda corregir sin mirar la validación**, así que no he cambiado ninguna regla por el backtest.

   La pista de los minoristas apunta a la regla de Bernd «se sigue a los Commercials y se va contra el retail» [B1]: en la clase A+ del manual piden las dos cosas. Si los minoristas dejaran de sostener solos un sesgo, cambiarían también sesgos alcistas, y esta ronda no lo autoriza. **Es una decisión tuya.**

**Activación:** `sesgo.bajista: {permitido: true, minimo_para_sesgo: 2}`, la misma barra que el alcista, con los mismos filtros de casos, estacionalidad, valoración y caducidad. Los índices siguen siendo solo largos.

**Divergencias de fondos «alcista fuerte / bajista débil» (p11): pasan a R7.** El documento que las describe no está en este equipo y la regla no es directa sin él. Hoy las divergencias ya son solo un aviso.

**Bajistas de hoy:**

| Futuro | Puntos | Estadísticas COT válidas | Estacionalidad | Causa |
|---|---|---|---|---|
| ZB | −3 moderado | 9 | bajista, válida | P4 |
| ZN | −3 moderado | 1 | bajista, válida | P4 |
| BZ | −2 débil | 3 | alcista, frágil | P4 |
| ZC | −2 débil | 3 | — | P4 |
| ZM | −2 débil | 2 | bajista, frágil | P4 |
| HE | −2 débil | 1 | — | P4 |
| CHF | −2 débil | 3 | alcista, frágil | P3 + P4 (USDCHF alcista) |
| SB | −2 débil | 1 | bajista, frágil | P3 + P4 |

**Backtest del bajista, antes y después:**

| Bajista | Señales (ajuste / validación) | Ajuste 2012-2019 | Validación 2020-2026 |
|---|---|---|---|
| v9 con el bajista permitido (antes) | 448 / 310 | −0,6 / −1,4 / −0,6 | −5,2 / −2,6 / −5,5 |
| v10 (después, con los 15 años) | 432 / 484 | −1,8 / −1,7 / −0,7 | −1,1 / +2,4 / −3,1 |

En la v10, los bajistas solo de minoristas siguen siendo los peores en validación (−10,3 ± 3,7 de media, con 172 señales). Los de Commercials dan +4,2 ± 3,2 (244) y los de los dos grupos +6,7 ± 6,0 (68). En el ajuste el orden es otro: Commercials −4,0, minoristas −1,3 y los dos +5,5. Por eso no lo tomo como base para una regla.

## 6. Antes y después, activo por activo

Escaneo de hoy de los 42 futuros, v9 → v10. Archivos: [escaneo_v9_2026-12-07.json](resultados/escaneo_v9_2026-12-07.json), [escaneo_v10_2026-12-07.json](resultados/escaneo_v10_2026-12-07.json) y [ronda4_antes_despues_2026-12-07.json](resultados/ronda4_antes_despues_2026-12-07.json). La causa es el punto que, activado solo sobre la v9, produce el cambio; «P3 + P4» quiere decir que solo cambia con los dos a la vez.

| Futuro | v9 | v10 | Causa |
|---|---|---|---|
| YM | ALCISTA fuerte (+4) | NEUTRAL | P2: sin infravaloración frente a bonos |
| RTY | ALCISTA débil (+2) | NEUTRAL | P2: sin infravaloración frente a bonos |
| GBP | NEUTRAL | ALCISTA débil (+2) | P3 |
| AUD | NEUTRAL | ALCISTA débil (+2) | P3 |
| MXN | NEUTRAL | ALCISTA moderado (+3) | P3 |
| PL | NEUTRAL | ALCISTA débil (+2) | P3 |
| KC | ALCISTA débil (+2) | NEUTRAL | P3: sin estadística válida en 15 años |
| PA | ALCISTA débil (+2) | NEUTRAL | P3: sin estadística válida en 15 años |
| ZL | ALCISTA moderado (+3) | ALCISTA débil (+2) | P3 (solo la fuerza) |
| ZB | NEUTRAL (−3) | BAJISTA moderado (−3) | P4 |
| ZN | NEUTRAL (−3) | BAJISTA moderado (−3) | P4 |
| BZ | NEUTRAL (−2) | BAJISTA débil (−2) | P4 |
| ZC | NEUTRAL (−2) | BAJISTA débil (−2) | P4 |
| ZM | NEUTRAL (−2) | BAJISTA débil (−2) | P4 |
| HE | NEUTRAL (−2) | BAJISTA débil (−2) | P4 |
| CHF | NEUTRAL | BAJISTA débil (−2) | P3 + P4 |
| SB | NEUTRAL | BAJISTA débil (−2) | P3 + P4 |

Los otros 25 futuros no cambian. Los 8 activos nuevos del universo (P1) salen NEUTRAL:

- AAPL, SOL, XRP, DOGE y ADA: `sin_cot_sin_evidencia`;
- BNB y TRX: `sin_cot_solo_valoracion`;
- HYPE: `pendiente_de_confirmar`.

Fuera de los cuatro puntos no cambia el sesgo de ningún futuro. Lo comprueba un test: con los interruptores de la ronda 4 apagados, la v10 reproduce fila a fila el escaneo v9 del 27-nov sobre datos congelados. El archivo de reglas v9 tal cual da lo mismo.

## 7. Backtest con las reglas v10

`atlas probar` con las reglas v10: 42 futuros, un corte cada 28 días, 8.190 cortes. Archivo: [resultados/backtest_v10_periodos.json](resultados/backtest_v10_periodos.json). Exceso de acierto sobre la tasa base, en puntos, a 4 semanas / 8 semanas / 3 meses (error típico ingenuo entre paréntesis).

| Periodo | Reglas | Sesgo | Señales | Exceso |
|---|---|---|---|---|
| Ajuste 2012-2019 | v9 | ALCISTA | 1.093 | +2,9 / +3,2 / +4,7 (± 1,5) |
| | v10 | ALCISTA | 986 | +3,6 / +3,9 / +4,2 (± 1,6) |
| | v10 | BAJISTA | 432 | −1,8 / −1,7 / −0,7 (± 2,4) |
| | v10 | todos | 1.418 | +1,9 / +2,2 / +2,7 (± 1,3) |
| Validación 2020-2026 | v9 | ALCISTA | 853 | +0,3 / +1,3 / −0,1 (± 1,7) |
| | v10 | ALCISTA | 781 | −0,3 / +1,7 / +0,6 (± 1,8) |
| | v10 | BAJISTA | 484 | −1,1 / +2,4 / −3,1 (± 2,3) |
| | v10 | todos | 1.265 | −0,6 / +1,9 / −0,8 (± 1,4) |

- **Sigue sin haber ventaja fuera de muestra:** todas las cifras de validación caben en su error.
- **Índices con el perfil:** muy pocas señales, 15 en el ajuste y 17 en la validación. Dan +20,8 / +0,2 / +10,5 (± 8,8) y +14,3 / +23,6 / +33,9 (± 10,3). Con tan pocas señales, y concentradas en pocas fechas, no se puede sacar nada.
- **Fuerza:** «moderado» supera a «débil» en los dos periodos y «fuerte» es irregular, como en la v9. La etiqueta sigue siendo descriptiva.

## 8. Comprobaciones

| Comprobación | Resultado |
|---|---|
| Suite en Python 3.11.15 con las versiones mínimas (pandas 2.2.3, numpy 1.26.4, pyarrow 16.1.0) | 510 tests correctos, 2 saltados (los de `--red`, como siempre) |
| Suite en Python 3.11.15 y 3.12.13 con las últimas versiones | 510 correctos, 2 saltados en cada una |
| Paquete instalado con `pip install .` en 3.12, fuera del repositorio | Funciona; reglas v10 registradas |
| Python 3.14.4 (desarrollo), al final | 511 correctos, 2 saltados (incluye el test de las cifras de este informe, añadido después de la pasada en 3.11 y 3.12; el código es el mismo) |
| `pytest --red`: el COT de la API de la CFTC frente a sus ficheros anuales, celda a celda, en los 42 futuros | 512 correctos: **0 diferencias** |
| Sin look-ahead | Siguen en verde los tests de siempre (COT publicado, casos, estacionalidad, valoración y de extremo a extremo). Lo nuevo usa la fecha de corte: la ventana de 15 años se mide desde el corte y exige casos terminados; el perfil de índices y el modo sin COT usan las mismas funciones con corte |
| Los 42 futuros con los interruptores de la ronda 4 apagados | Reproducen fila a fila el escaneo v9 del 27-nov sobre una instantánea congelada de los datos (`tests/fixtures/cache-2026-11-27`), con el archivo de reglas v9 tal cual y con el v10 con los interruptores apagados |
| Versión de reglas | `2026-12-07-v10`, registrada (huella `28f26ed6e815e470`); el test de versión y huella pasa |

Archivos: [resultados/tests_python_3.11_3.12.txt](resultados/tests_python_3.11_3.12.txt) y [resultados/tests_red.txt](resultados/tests_red.txt).

**Revisión independiente.** Un revisor sin acceso a mis conclusiones revisó los cinco commits de la ronda. No encontró fallos críticos ni look-ahead, ni ningún cambio de sesgo fuera de los puntos 2, 3 y 4. Probó 14 mutaciones y confirmó los tickers de Hyperliquid contra la API. Lo que encontró, ya corregido y con tests (`tests/test_revision_ronda4.py`):

- La regla «un activo con futuro COT no puede ir sin COT» solo miraba el nombre: `xyz:SILVER` con la serie de SI=F habría pasado. Ahora también se mira la serie.
- En la ventana de 15 años, un caso nacido dentro podía perderse por solaparse con otro nacido antes. Ahora los solapes se deciden dentro de la ventana. Cambia algún recuento de casos: hoy SI vuelve a moderado y HG, GC y NZD ganan alguna estadística, sin cambiar de sesgo. Los escaneos y el backtest de este informe ya lo incluyen.
- Con el perfil de índices, DXY y oro salían con `vota: true` aunque no votaban; ahora solo vota la referencia que decide, y se respeta un `vota: false`. Sin dato de valoración, el motivo es `indices_sin_dato_de_valoracion`. Las divergencias (que salen del COT) no votan en índices aunque se les dé peso.
- La atribución «combinación» ahora dice cuál: CHF y SB son P3 + P4. Las filas del escaneo llevan `clasificacion`.
- Matices de redacción: la prueba espejo cubre la parte COT, y la peor marca de los bajistas de minoristas solo es clara en la validación.

Mutantes que sobrevivían y ahora mueren: el borde de la ventana (el primer día cuenta), la ventana medida por la publicación y no por la confirmación, y un par invertido metido en modo futuros sin invertir. Dos siguen siendo equivalentes con los datos actuales: dar prioridad al universo sobre el catálogo (el validador impide nombres repetidos) y volver a poner «COT contra valoración» en el perfil (el COT no vota allí).

## 9. Lo que no he hecho o no he podido comprobar

- **Fuentes p y minutos de vídeo.** `bernd-youtube-aprendizajes.md` y `metodo-bernd-two-step.md` no están en el equipo. He seguido las referencias del encargo sin poder leerlas, y he contrastado con el manual lo que está en él (B1, B5, B9, B13).
- **Cifras del ciclo electoral** (+16,8 %, +4,6 %, ventanas): tomadas del encargo, sin verificar. Solo son informativas.
- **Divergencias alcista fuerte / bajista débil (p11):** a R7.
- **Tickers de CFD para el universo:** solo he comprobado Hyperliquid. `ejecucion` solo dice lo comprobado.
- **La lista de las 10 mayores cripto** no está contrastada con una clasificación por capitalización.
- **Decisión pendiente tuya:** si los minoristas solos pueden sostener un sesgo. Es lo que más resta en el bajista de la validación, pero tocarlo cambia también alcistas.
- **Tipos de cambio de FRED:** llegan al 23-nov, como decía el encargo (R6). No afectan al sesgo de hoy (el retraso de 7 días ya lo contempla), pero conviene el respaldo de R6.
