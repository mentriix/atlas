# Informe de cambios v6: quinta ronda (8-dic-2026)

Reglas **`2026-12-08-v12`**. Solo cambian comentarios, citas y el dato informativo de una ventana del ciclo electoral. **Ningún sesgo cambia.** Con los datos de hoy, el escaneo de las 54 filas (futuros, sin COT y cruces) es idéntico al de la v11, salvo la versión de las reglas.

## Resumen

| # | Encargo | Resultado |
|---|---|---|
| 1 | Contrastar todas las referencias «p..» y las citas del método | **Hecho.** Tabla en [docs/resultados/ronda5_contraste_referencias.md](resultados/ronda5_contraste_referencias.md). Varias citas estaban mal o no eran literales y se corrigen en v12. Cuatro reglas chocan en parte con el método: hay cuatro propuestas (P1–P4), **sin aplicar**, con su antes/después |
| 2 | Variante «el minorista solo no sostiene sesgo» | **Apagada.** El método no la respalda: lo contradice p4 |
| 3 | Variante cripto con menos años | **Apagada**, sin cambios |
| 4 | NQ del 20-nov | **Diagnosticado.** Lo retrasa la valoración frente a los bonos: la caída del propio 20-nov es la que lleva al NQ a infravalorado |
| 5 | `xyz:XYZ100` | **Documentado como supuesto** en `universo.yaml`; sale en la `nota` de `atlas clasificar` |
| 6 | FRED (divisas hasta el 23-nov) y EURJPY frente al CFD de FundedNext | No tocado: queda para la ronda 6 |

## 1. Contraste de las referencias

Resultado de la tabla:

**Referencias explícitas (20 filas, A1–A20):**
- 12 coinciden (A18 y A19 son citas del manual de NEO).
- 4 coinciden solo en parte:
  - **p49** (A3): la frase entre comillas «Frente a bonos primero, luego tipos» no está en el fichero, y casi todas las fuentes hablan de tipos, no de bonos. Choca: propuesta P4.
  - **p59 [B16]** (A5): p59 trata de la valoración de la plata, y [B16] no se puede contrastar.
  - **[B1]** (A10): la cita es correcta, pero no respalda la variante del retail.
  - **Clase A+** (A20): pide Commercials a favor y retail en contra, pero para la clase del setup, no para que exista el sesgo.
- 1 no aplica a ninguna regla (p61) y 1 queda superada (los informes v4 y v5 decían que no tenían los ficheros).
- 2 no se pueden contrastar:
  - los vídeos de «los últimos 15 años», que no están en los ficheros;
  - los cruces de divisas, que solo respalda el manual de NEO, con «POR CONFIRMAR CON DAN».

**Reglas sin cita (23 filas, B1–B23):**
- 14 coinciden.
- 2 coinciden en parte sin necesitar cambio: los 2 votos de valoración, más exigentes que «al menos una Ref» (decisión de Dan en la v2), y el nombre «débil» frente a la «convicción moderada» de p4.
- 2 contradecían el método en la v9 y ya se corrigieron en la v10: los índices leídos con COT y el sesgo bajista apagado.
- 3 chocan en parte con lo que Bernd dice en 2026 (B8, B9 y B11, abajo).
- 1 es un hueco: «¿sigue el patrón este año?» y «sharp beats broad» no están implementados.
- 1 no es contradicción: las cripto del universo.

**Corregido en v12** (solo texto, sin efecto en los sesgos):
- La cita del bajista pasa a p6, p43 y p59, y [B16] queda marcado como no contrastado.
- El orden [BONOS, TIPOS] del perfil de índices queda como interpretación que choca en parte con las fuentes (ver P4).
- La mini-ventana de venta del ciclo electoral recibe su dato: −1,4 % (p15). Las ventanas de noviembre y de venta citan solo p15 (p81 solo respalda la de compra).
- Los 15 años de casos quedan como decisión de Dan, sin contrastar.
- Los cruces quedan marcados como pendientes de Dan.
- Se añaden las citas que respaldan la barra de evidencia (p2), la caducidad (p3), la estacionalidad que no decide sola (p10) y el modo sin COT (metodo).

**Propuestas, sin aplicar** (cambiarían sesgos; decide Dan):

| | Regla de ATLAS | Qué dice el método | Propuesta |
|---|---|---|---|
| P1 | `sesgo.estacionalidad_puede_restar: true`. Con una sola estadística COT (2 puntos) y la estacionalidad en contra (−1), sale NEUTRAL | p6: la estacionalidad contraria «tempers it. It does not reverse». p5: el COT con track record vivo manda sobre la estacionalidad. El manual de NEO (2.1.4) sí admite «baja la clase o descarta» | `false`: la estacionalidad en contra deja de restar |
| P2 | La valoración vota en todos los futuros (peso 1) y deja NEUTRAL un COT que vaya en contra | p1: «Fuera de índices, la valoración no aparece como motor del sesgo». p46: el ±75 viene del método de 2024. El equipo (metodo y manual de NEO) sí la usa | En los futuros fuera de índices la valoración deja de votar: `sesgo.pesos.valoracion: 0` y `cot_contra_valoracion_neutral: false`. Los activos sin COT no cambian |
| P3 | En la plata, la valoración se mide frente a DXY, oro, bonos y tipos, con 2 votos | p59: «solo frente al oro» | Referencias por activo (SI: solo ORO). Necesita código. Hoy no cambiaría nada: SI frente a ORO está en −5,65, en rango |
| P4 | En índices decide la valoración frente a BONOS; TIPOS solo si no hay bonos (`perfil_indices.valoracion.referencias: [BONOS, TIPOS]`) | p13, p14 y p64 (de 2026; p14 es el vídeo del trade del NQ) y el manual de NEO 2.1.3 hablan de los tipos de interés. Solo p49 (de 2023, sobre el Dow) pone los bonos delante | `[TIPOS, BONOS]` |

**Antes/después de P1 y P2** (exceso de acierto sobre la tasa base, en puntos, a 4s / 8s / 3m; señales delante). El de hoy se mide sobre los 42 futuros con corte del 7-dic; el backtest, con `atlas probar`.

| | Hoy (42 futuros) | Ajuste ALCISTA | Ajuste BAJISTA | Validación ALCISTA | Validación BAJISTA |
|---|---|---|---|---|---|
| Ahora (v12; backtest idéntico al de la v11) | 15 ALCISTA, 8 BAJISTA, 19 NEUTRAL | 986: +3,6 / +3,9 / +4,2 | 432: −1,8 / −1,7 / −0,7 | 781: −0,3 / +1,7 / +0,6 | 484: −1,1 / +2,4 / −3,1 |
| P1 (la estacionalidad no resta) | Sin cambios | 1024: +3,4 / +4,2 / +4,4 | 487: −2,3 / −1,1 / −0,5 | 834: 0,0 / +1,9 / +0,5 | 534: −1,4 / +1,7 / −4,5 |
| P2 (la valoración no vota en futuros fuera de índices) | Solo BTC: ALCISTA moderado → débil | 1014: +3,4 / +3,6 / +3,8 | 444: −2,4 / −1,3 / −0,5 | 797: −0,2 / +1,6 / +0,7 | 490: −0,5 / +2,8 / −2,8 |

Errores típicos: ±1,6 en el alcista de ajuste, ±1,7–1,8 en el de validación y ±2,2–2,4 en los bajistas.

**Lectura:**
- Ninguna de las dos propuestas cambia el resultado más allá del error típico, ni en ajuste ni en validación.
- P1 da entre 38 y 55 señales más por celda; P2, entre 6 y 28 más.
- El backtest no decide entre las reglas: la elección es de método. Los dos ficheros apuntan a P1 y P2; el manual de NEO (regla del equipo) apunta a lo de ahora.
- Ni el backtest ni el escaneo de hoy dan motivo para aplicarlas con prisa.

**Antes/después de P4** (solo cambia en los cinco índices del catálogo, que solo pueden ser ALCISTA o NEUTRAL). Backtest con `atlas probar ES NQ YM RTY NIY`.

| | Hoy (índices, corte del 7-dic) | Ajuste ALCISTA | Validación ALCISTA |
|---|---|---|---|
| Índices ahora (v12) | Los cinco NEUTRAL | 15: +20,8 / +0,2 / +10,5 | 17: +14,3 / +23,6 / +33,9 |
| P4 (TIPOS primero) | Los cinco NEUTRAL (sin cambios) | 15: +20,7 / −6,2 / +11,0 | 2: +39,9 / +36,9 / +35,1 |

**Lectura de P4:**
- Hay muy pocas señales: 15 y 17 con la regla actual, y el error típico es de ±9–10 puntos. No permite sacar conclusiones.
- Con P4, en 2020-2026 casi desaparecen las señales (de 17 a 2): desde 2020 el NQ y los demás índices casi nunca han estado baratos frente al tipo a 10 años, que ha subido mucho.
- Con P4 el NQ no habría salido ALCISTA la semana del 20-nov (§4).
- Si Dan la quiere, es una decisión de método, no de backtest.

Las cuatro propuestas salen de citas del método, no de mirar el backtest. Aun así, si Dan decide, conviene que lo haga mirando el periodo de ajuste (2012-2019). Las reglas de cada variante están en `docs/resultados/ronda5_variantes/` y los backtests, en `docs/resultados/backtest_v11_variante_*_periodos.json`. Las variantes de P1 y P2 son copias de la v11 con un solo cambio; la de P4, de la v12. Como la v12 solo cambia comentarios, fuentes y un dato informativo, las cifras de P1 y P2 valen igual para la v12.

## 2. Variante «el minorista solo no sostiene un sesgo» (`sesgo.cot_exige_commercials`)

Sigue **apagada**. El método no la respalda; la contradice:

- p4 (confirma [R9]): «"One voice is not two". Si solo un grupo (commercials o retail) está en extremo, el sesgo existe pero es de convicción moderada y se opera con tamaño de un solo motor.»
- [B1] («se sigue a los Commercials y se opera en contra del retail») dice cómo se lee cada grupo. No dice que el retail solo no baste.
- El short "Why Betting Against The Dumb Money Is NOT Enough" (en p2) rechaza un extremo del retail porque su historial no pasa la barra (50 %, media negativa), no por ser del retail. Esa barra ATLAS ya la aplica a todos los grupos.

Además, su mejora en 2020-2026 no es prueba fuera de muestra: la variante nació mirando ese periodo. El comentario de la v12 y el README lo dicen.

## 3. Variante cripto con menos años (`sesgo_sin_cot.estacionalidad_con_menos_anios`)

Apagada, sin cambios. Nota del contraste: metodo dice «En cripto, solo BTC y ETH», pero se refiere a lo que opera el equipo en Hyperliquid, no a qué puede calcular ATLAS (fila B19 de la tabla).

## 4. NQ del 20-nov: por qué ATLAS sale NEUTRAL ese día

Diagnóstico con los datos actuales, sin forzar nada:

| Corte | Cierres hasta | Valoración frente a BONOS (decide) | Frente a TIPOS | Estacionalidad | COT | Sesgo |
|---|---|---|---|---|---|---|
| 19-nov | 18-nov | −28,97 (en rango) | −49,08 | alcista (+1) | sin evidencia válida | NEUTRAL (`indices_sin_valoracion_a_favor`) |
| **20-nov** | **19-nov** | **−30,34 (en rango)** | −32,88 | alcista (+1) | sin evidencia válida | **NEUTRAL** |
| 21-nov | 20-nov | **−84,63 (infravalorado, +2)** | −23,17 | alcista (+1) | sin evidencia válida | **ALCISTA moderado** (3) |
| 22-nov y 23-nov | 20-nov | −84,63 | −23,17 | alcista | sin evidencia válida | ALCISTA moderado |
| 24-nov | 23-nov | −46,38 (en rango) | −60,73 | alcista | sin evidencia válida | NEUTRAL |

- **El componente que lo retrasa es la valoración frente a los bonos.** La estacionalidad (alcista) es la misma todos esos días. El COT cambia de informe (el del 10-nov hasta el corte del 20, el del 17-nov desde el del 21), pero los dos salen sin evidencia válida.
- Frente al DXY el NQ ya estaba infravalorado con corte del 20-nov (−80,6), pero el DXY no vota en el perfil de índices.
- Con corte del 20-nov, ATLAS solo usa los cierres hasta el 19-nov: el cierre del 20-nov aún no se conocía. Es la regla de no mirar al futuro.
- La caída del propio 20-nov (la liquidación que cita el manual de NEO) lleva la valoración de −30 a −85.
- Por eso ATLAS ya sale ALCISTA con corte del **21-nov**, no del 22. El 21 es sábado y el resultado es el mismo que el del 22.
- El ALCISTA solo dura los cortes del 21 al 23: con el cierre del 23-nov la valoración frente a los bonos vuelve a −46 y el NQ vuelve a NEUTRAL.
- El manual de NEO (2.1.4) cita el NQ entre los descartes del 20-nov y avisa (2.1.3) de que ese día, con todo el mercado «barato», la valoración «discrimina poco».
- Lo fija un test con la instantánea congelada: `test_nasdaq_el_20_de_noviembre_lo_retrasa_la_valoracion_frente_a_los_bonos`.

**¿Lo justifica el método?** Sí. p14: «Si aún no está infravalorado pero lo estará cuando el precio llegue a la zona, coloca la orden igual. Ejemplo: NQ largo en límite, grabado el 20-nov-2026, con demanda diaria bajo el precio».

- Bernd puso una orden límite contando con la valoración que tendría el NQ **en su zona**, más abajo. Eso depende del precio de entrada, que es el Paso 2.
- ATLAS no recibe zonas ni precios, y no debe. Solo puede decir cómo está la valoración al cierre.
- La diferencia de un día es la esperada y no hay nada que corregir.

Matiz: con el tipo a 10 años en vez del bono (propuesta P4), el NQ habría salido NEUTRAL en todos los cortes del 20 al 26-nov: frente al tipo nunca llegó a −75 (−23,2 con corte del 21-nov y −60,7 con el del 24-nov). ATLAS da por conocido el tipo de un día al día hábil siguiente (`retraso_habiles: 1` en `catalogo.yaml`), por eso con corte del 21-nov el tipo llega solo hasta el 19-nov. Que con «bonos primero» ATLAS coincida con el trade de Bernd **no es un argumento** para esa regla: sería elegirla mirando el resultado. Por eso P4 queda planteada con sus fuentes.

## 5. `xyz:XYZ100`

En `universo.yaml` lleva:
- un comentario «SUPUESTO»;
- una `nota` que empieza por «SUPUESTO:».

Dicen lo siguiente:
- Que es el Nasdaq-100 se deduce solo del nivel de precio y de la correlación de rendimientos diarios en 4 meses (razón mediana 1,0003 y 0,94 frente a ^NDX).
- Se mantiene `estado: confirmado` (el símbolo existe en Hyperliquid) porque `pendiente_de_confirmar` dejaría de calcularlo; el supuesto es solo qué índice replica.
- La API de Hyperliquid no publica el subyacente.
- Si resultara ser otro índice, hay que cambiar `referencia`.

`atlas clasificar xyz:XYZ100` muestra la nota.

## 6. Tests

- Tests nuevos:
  - `tests/test_ronda5.py`:
    - cada «pN» de las reglas y del README está en la tabla de contraste;
    - las citas corregidas no vuelven;
    - las variantes siguen apagadas y P1/P2 sin aplicar;
    - el dato −1,4 %;
    - el supuesto de XYZ100;
    - cada celda de las tablas de antes/después sale de su JSON;
    - cada YAML de variante cambia solo lo que dice;
    - el backtest de la v12 es idéntico al de la v11.
  - `tests/test_perfil_indices.py`: el diagnóstico de NQ del 20/21-nov, con la instantánea congelada.
- Suites, todas en verde:
  - Python 3.14: 562 OK y 2 saltados.
  - Python 3.11 con las versiones mínimas, 3.11 y 3.12 con las últimas: 562 OK y 2 saltados cada una.
  - Paquete instalado en 3.12: correcto.
  - `--red` (descargas reales de la CFTC y de los precios): 564 OK.
  - Detalle en `docs/resultados/tests_python_3.11_3.12.txt` y `tests_red.txt`.
- Escaneo del 7-dic con la v12: idéntico al de la v11 en las 54 filas (futuros, sin COT y cruces), salvo la versión de las reglas. El backtest completo de la v12 (`backtest_v12_periodos.json`) es idéntico al de la v11.
- Revisión independiente (un revisor aparte): 4 errores y varios matices, todos corregidos antes del commit:
  - la explicación del retraso de FRED era falsa;
  - el README seguía en v11;
  - quedaban ficheros vacíos sin seguimiento;
  - el informe no estaba cerrado.
  Entre los matices: «bonos primero» pasa a ser la propuesta P4, las fuentes del ciclo electoral se corrigen, se añaden las filas A18–A20 y B21–B23, y los tests comprueban más a fondo.

## 7. Lo que no he hecho o no he podido comprobar

- **[B16]** y los vídeos aDzvl4BXsCI y C9X-W0oDVls: no están en los ficheros disponibles. El manual de Bernd v1 sigue sin estar en este equipo.
- **P1, P2, P3 y P4**: propuestas, sin aplicar. P3 necesitaría código (referencias de valoración por activo).
- La API de Hyperliquid: no he vuelto a consultarla en esta ronda para ver si `meta` publica el subyacente de XYZ100; la afirmación viene de la ronda 4.
- **Ronda 6** (no tocado): los tipos de cambio de FRED que acaban el 23-nov (afectan a JPY y a los cruces) y EURJPY frente al CFD de FundedNext.
