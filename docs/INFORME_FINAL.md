# ATLAS — Informe final

> **Este es el informe de la primera versión (commit `b768b9d`, reglas v2).** Las reglas han cambiado después: solo el COT sostiene un sesgo, la valoración es más exigente y el backtest se separa en ajuste y validación. Lo vigente está en [INFORME_CAMBIOS_v2.md](INFORME_CAMBIOS_v2.md). Los archivos de resultados de esta versión son `resultados/backtest_v2_2012_2026.json` y `resultados/escaneo_v2_2026-11-26.json`. Lo que sigue se conserva tal como se escribió.

Fecha: 2026-11-27 · Datos hasta: COT del 2026-11-17 (publicado el 20) y precios del 2026-11-25.

## 1. Resumen

ATLAS está construido en las seis fases pedidas y cumple la especificación ([docs/ESPECIFICACION.md](ESPECIFICACION.md)). Los 255 tests sin red pasan; con red pasan 257, incluido el contraste de los 42 futuros con la CFTC.

Tres cosas que conviene saber antes de usarlo:

1. **El motor calcula bien lo que el método pide, pero el backtest dice que el sesgo, tal como está definido, aporta poco.** De 2012 a 2026 el sesgo ALCISTA acierta unos puntos más de lo que acertaría sin ninguna señal; el BAJISTA no aporta nada, y «fuerte» no es mejor que «moderado» (§5). No lo he ajustado para que salga mejor: eso sería sobreajuste.
2. **Los precios de futuros son el punto débil de los datos.** No hay fuente gratuita de futuros retroajustados. ATLAS corrige los saltos de roll con una heurística que funciona bien en unos mercados y solo en parte en otros (§4.1).
3. **El trabajo ha pasado dos rondas de revisión independiente** (cuatro revisores). Encontraron fallos reales, que están corregidos y con test; lo que no se ha podido resolver está declarado en §4.

## 2. Qué se ha construido

| Fase | Contenido | Archivos |
|---|---|---|
| 1 | Datos COT (API de la CFTC + ficheros anuales), precios (Yahoo, FRED), catálogo de 42 activos, calendario de publicación | `atlas/datos/`, `atlas/catalogo.yaml` |
| 2 | Índice COT en 5 ventanas y casos históricos por extremo (filtro 6 / 60 % / media a favor, caducidad, sin solapes) | `atlas/calculo/cot_indice.py`, `cot_casos.py` |
| 3 | Estacionalidad en % por fecha de calendario (5/10/15 años), robustez ±3/±6 días | `atlas/calculo/estacional.py` |
| 4 | Valoración ROC(10) min-max frente a DXY, oro, ZB y DGS10, para todos los activos | `atlas/calculo/valoracion.py` |
| 5 | Divergencias de fondos, sesgo final, CLI | `atlas/calculo/divergencias.py`, `atlas/sesgo.py`, `atlas/cli.py`, `atlas/reglas_sesgo.yaml` |
| 6 | Backtest del propio sesgo | `atlas/backtest.py` |

De la app anterior se reutilizó, limpiándolo: la descarga del COT, el calendario de publicación, la fórmula del índice, la idea de los casos por extremo, la fórmula de valoración y la detección de roll. No se copió nada de interfaz, Hyperliquid, zonas ni simulación.

Añadido que no estaba en el encargo y hacía falta: ajuste de roll de los futuros continuos, control de frescura de los datos (un dato viejo no se usa como si fuera de hoy) y validación de `reglas_sesgo.yaml`.

## 3. Qué está verificado y con qué prueba

| Qué | Prueba | Resultado |
|---|---|---|
| COT = CFTC en todos los futuros | `test_red_api_frente_a_ficheros_anuales_todos_los_futuros`: API Socrata frente a los ficheros anuales oficiales, 42 futuros × 151 informes (2024-2026) | **0 diferencias** |
| La caché local = API de la CFTC | `test_red_cache_local_frente_a_la_api`: 42 activos, histórico completo | **0 diferencias** |
| COT literal sin red | `test_cero_diferencias_con_las_filas_literales_de_la_cftc`: oro, EUR y S&P, 4.926 informes, todas las celdas | 0 diferencias |
| Índice COT recalculado a mano | `test_indice_recalculado_a_mano`: oro, EUR y ES, 3 grupos × 5 ventanas, aritmética con listas sobre las filas de la CFTC | Coincide (y con la auditoría) |
| Ventana = exactamente N informes | `test_la_ventana_tiene_exactamente_n_informes_tambien_en_informes_de_lunes` | Correcto |
| Sin look-ahead en el COT | Semana normal, Acción de Gracias, Navidad 2014 y 2025, cierres del gobierno de 2013, 2018-19 y 2025, informe corregido por la CFTC | Correcto |
| Regla de festivos = calendario oficial | 6 aplazamientos oficiales de 2026 (ni uno más), más 2014, 2020, 2021 y 2025 | 10 de 10 fechas |
| Casos por extremo | Filtro 6/60/+ («100 % con 4 casos» no cuenta), caducidad por horizonte, horizontes, sin solapes, huecos de precios, reentradas | Correcto |
| Casos sin look-ahead | `test_casos_identicos_con_todo_el_historico_o_solo_con_lo_conocido`: misma estadística con todos los datos o solo con los de entonces, en 5 fechas junto a festivos | Idéntica |
| Estadística de casos a mano | `test_oro_real_estadistica_recalculada_a_mano` | Coincide |
| **Aceptación de estacionalidad** | S&P 500 del 26-nov al 23-dic: `test_aceptacion_es_26nov_23dic_alcista_11_de_15` y `atlas estacional ES --desde 2026-11-26 --hasta 2026-12-23` | **ALCISTA, 11 de 15, media +0,92 %** |
| Estacionalidad sin look-ahead | `test_estacional_sin_look_ahead_de_verdad`: con precios futuros falsos en la serie, el resultado no cambia | Correcto |
| Robustez y fragilidad | ES robusto (9, 10, 12 y 10 de 15 al mover las fechas); oro frágil en la misma ventana | Correcto |
| Valoración a mano | `test_valoracion_recalculada_a_mano`: oro y EUR frente a DXY, oro y ZB (5 valores) | Coincide (GC/DXY −78,64) |
| Sesgo sin look-ahead de extremo a extremo | `test_sin_look_ahead_de_extremo_a_extremo`: el sesgo de 4 fechas pasadas es idéntico con los datos de hoy o solo con los de entonces | Idéntico |
| Reglas de combinación | Tabla de combinaciones, estacionalidad sola = NEUTRAL, índices nunca BAJISTA, COT frente a valoración = NEUTRAL, pares invertidos | Correcto |
| Ajuste de roll | Aritmética, causalidad (no depende de datos posteriores), barra de suceso, hueco de datos, exclusión + roll | Correcto (ver límites en §4.1) |
| CLI | Los 6 comandos, alias, fechas pasadas, errores con código 2, JSON estricto y ASCII en tubería | Correcto |

Recuento: 255 tests sin red y 2 con red. Resultado de la última ejecución con red en [docs/resultados/tests_red.txt](resultados/tests_red.txt).

Matiz honesto sobre los tests: los «recálculos a mano» son independientes del motor en implementación, pero los escribí yo con la misma definición. Verifican la aritmética, no que la definición sea la del método. Las instantáneas heredadas de la app anterior (`tests/fixtures/cot-combinado-regresion`) resultaron ser del informe *Futuros + Opciones*, no del que usa ATLAS; se conservan solo como regresión aritmética y así están rotuladas.

## 4. Qué no he podido verificar, y limitaciones

### 4.1 Precios de futuros y saltos de roll (la limitación más importante)

Yahoo da el contrato más cercano sin ajustar: cada cambio de contrato deja un salto que no es rentabilidad real. ATLAS lo corrige al leer la serie (`atlas/datos/rolls.py`), con una heurística heredada de la app anterior y endurecida. Medido por el revisor sobre los datos reales:

| Mercados | Resultado del ajuste |
|---|---|
| Gas natural, cerdo, ganado vivo, azúcar, gasolina | Bueno: residuo ≈ 0 |
| Café, cacao, algodón | Corregido en la segunda ronda (antes no actuaba desde 2012); 52-66 rolls detectados desde 2012 |
| Petróleo WTI, heating oil, trigo, maíz | **Parcial**: queda un residuo sistemático de +0,5 a +0,9 % por roll (en WTI, unos +9 % al año entre 2009 y 2019). Solo se ajustan los saltos mayores que 1 ATR |
| Oro, plata, divisas, bonos | Casi sin ajustar, a propósito: el salto es menor que el ruido diario. En el oro queda ≈ +0,5 % por roll |
| Zumo de naranja, feeder cattle | Reglas nuevas, medidas hoy sobre los datos; sin contraste externo |

Consecuencias: en los mercados de ajuste parcial, la estadística de casos COT y la estacionalidad llevan un sesgo al alza en épocas de contango. Un movimiento real que coincida con una ventana de roll y supere el umbral se elimina (ejemplo comprobado: el hueco de la libra tras las elecciones británicas de diciembre de 2019, que solo afecta a valoración y divergencias de GBP).

No se puede hacer mejor sin precios por contrato, y no hay fuente gratuita. **Si se quiere una estadística de futuros fiable al 100 %, hay que contratar una serie retroajustada** y enchufarla como proveedor. El campo `calidad_cierres` de cada resultado dice qué tipo de serie se usó.

Donde hay alternativa sin roll, se usa: índices de contado para ES, NQ, YM, RTY y Nikkei; tipos de cambio oficiales de la Reserva Federal para las divisas; contado para Bitcoin y Ether.

### 4.2 Otras limitaciones de datos

- **Fechas de publicación del COT de 1992 a 2025.** La CFTC no ofrece una lista descargable con la fecha real de cada informe. Uso la tabla de anuncios oficiales (cierres del gobierno, correcciones) y, para el resto, una regla de festivos que reproduce las 10 fechas oficiales que he podido reunir. No es una fecha observada informe a informe. Antes del año 2000 se usa una estimación conservadora (+14 días).
- **Cierres por orden ejecutiva y revisiones.** Los cierres de oficinas federales alrededor de Navidad están puestos de memoria; un día de más solo retrasa un informe (dirección segura). La lista de correcciones de la CFTC incluye las de 2012, 2017 y 2019; el revisor vio otras (2009, 2010, 2013) sin fecha de corrección clara, que no están.
- **COT histórico = versión actual.** La CFTC solo sirve la versión vigente de cada informe. A partir de ahora ATLAS registra cualquier cambio (`data/cot_revisiones/`) y no usa el dato corregido antes de detectarlo.
- **Máximos y mínimos diarios.** Yahoo no da rango diario real en platino, paladio y Nikkei: sus divergencias salen `sin_rango_diario` y no se evalúan.
- **FRED publica con retraso** (tipos de cambio semanales, DGS10 con uno o dos días). Con `--fecha` se usan las barras anteriores a la fecha como si se hubieran publicado al instante: el componente TIPOS y `cierres_hasta` de divisas pueden diferir ligeramente de lo que se veía ese día. No afecta al sesgo (TIPOS no vota y las divisas usan años pasados).
- **Brent.** El COT es del contrato «Brent Last Day» de NYMEX, pequeño; el Brent de ICE Europe no está en el informe de la CFTC.
- **Oro frente a una fuente oficial.** Igual que en la auditoría: solo contrastado con Yahoo.

### 4.3 No probado

- Python 3.11 a 3.13 y pandas 2.x. Todo se ha ejecutado con Python 3.14 y pandas 3.1 en Windows. No hay sintaxis posterior a 3.11, pero no lo he ejecutado.
- Linux. No hay rutas ni órdenes de Windows en el código; no lo he ejecutado allí.
- Instalación no editable (rueda).

## 5. Backtest del propio sesgo

`atlas probar`: 42 activos, un corte cada 28 días de 2012 a 2026 (8.190 cortes). Resultado completo en [docs/resultados/backtest_v2_2012_2026.json](resultados/backtest_v2_2012_2026.json).

Cómo leerlo: **acierto** es la fracción de señales en las que el precio fue a favor; **esperado** es lo que habría acertado esa misma dirección sin ninguna señal en los mismos activos (su tasa base de subidas o bajadas); **exceso** es la diferencia, lo único que aporta el sesgo.

| Sesgo | Señales | Acierto 4 sem. | Esperado | Exceso | Acierto 8 sem. | Exceso | Acierto 3 meses | Exceso |
|---|---|---|---|---|---|---|---|---|
| ALCISTA | 1.873 | 55,1 % | 53,3 % | **+1,8** | 55,9 % | +2,2 | 57,7 % | **+3,5** |
| BAJISTA | 726 | 47,9 % | 50,1 % | **−2,1** | 49,9 % | −0,6 | 50,9 % | −0,7 |
| Todos | 2.599 | 53,1 % | 52,4 % | +0,7 | 54,2 % | +1,4 | 55,8 % | +2,3 |

| Fuerza | Señales | Exceso 4 sem. | Exceso 8 sem. | Exceso 3 meses |
|---|---|---|---|---|
| fuerte | 189 | −1,7 | −0,7 | +1,3 |
| moderado | 834 | +2,3 | +4,4 | +3,8 |
| débil | 1.576 | +0,1 | 0,0 | +1,7 |

| Grupo | Señales | Exceso 4 sem. | Exceso 8 sem. | Exceso 3 meses |
|---|---|---|---|---|
| metales | 389 | +2,4 | +1,7 | +5,3 |
| divisas | 415 | +1,8 | +2,1 | +3,4 |
| índices | 265 | +2,4 | +0,6 | +2,8 |
| energía | 372 | −0,7 | +3,1 | +2,1 |
| agrícolas | 930 | +0,4 | +1,2 | +1,7 |
| bonos | 201 | −2,9 | −1,6 | −3,3 |
| cripto | 27 | −2,0 | +0,1 | +7,0 |

(Excesos en puntos porcentuales.)

Lo que dicen estos números:

- **El sesgo ALCISTA aporta algo, poco**: de +1,8 a +3,5 puntos sobre lo esperado. El error típico ingenuo es de 1,2 puntos, y es optimista (ver abajo), así que a 4 semanas la ventaja no se distingue con claridad del azar; a 3 meses es más creíble.
- **El sesgo BAJISTA no aporta nada**: acierta menos que la tasa base en los tres horizontes.
- **La escala de fuerza no funciona como se esperaría**: «moderado» es el mejor nivel y «fuerte» (189 señales) el peor a 4 y 8 semanas. Sumar más factores no ha dado más acierto.
- **Bonos**: resultado negativo en los tres horizontes.
- El acierto alto de los índices (67-73 %) es casi todo tasa base: los índices suben la mayoría de los meses.

Por qué hay que leerlo con cautela:

- **Las señales no son independientes.** Solo hay 194 fechas distintas con alguna señal. Los horizontes de 8 semanas y 3 meses se solapan entre cortes, la misma señal COT se cuenta en varios cortes seguidos y los activos de un grupo se mueven juntos. El número real de observaciones es mucho menor que 2.599.
- El COT histórico es la versión actual de la CFTC, y los futuros llevan el ajuste de roll parcial de §4.1 (en petróleo y granos, un sesgo al alza que favorece a las señales alcistas).
- Es una sola muestra, 2012-2026, con las reglas por defecto. No se ha optimizado ningún parámetro mirando este resultado, y no debería hacerse sin reservar un periodo de validación.

Conclusión honesta: **el backtest no demuestra que el sesgo tenga ventaja operable.** Sirve como filtro de contexto (qué activos tienen el posicionamiento, la valoración y la estacionalidad alineados), que es el papel del Paso 1 en el método; la entrada y el riesgo son el Paso 2 y no están aquí.

## 6. Lo que he decidido yo porque el método no lo fija

Todo está en [atlas/reglas_sesgo.yaml](../atlas/reglas_sesgo.yaml), marcado `[INTERPRETACIÓN]`, y se cambia sin tocar código.

| Decisión | Valor por defecto | Alternativa |
|---|---|---|
| ¿Puede haber sesgo sin COT? | Sí: valoración + estacionalidad dan un sesgo débil | `anclas: [cot]` |
| ¿Resta una estacionalidad en contra? | Sí: COT (2) con estacionalidad contraria (−1) queda NEUTRAL | `estacionalidad_puede_restar: false` |
| Pesos y fuerza | COT 2 (+1 si coinciden Commercials y minoristas), valoración 1, estacionalidad 1; débil 2, moderado 3, fuerte 4 | `sesgo.pesos`, `sesgo.fuerza` |
| Valoración: cuántas referencias | Basta 1 de las 3 que votan. Es permisivo: hoy vota en 26 de 42 activos | `valoracion.min_referencias` |
| Tipo a 10 años (DGS10) | Se calcula y se muestra, pero no vota: es casi el espejo del bono ZB y se anularían | `valoracion.referencias.TIPOS` |
| Cuándo nace la señal COT | Con el primer informe del extremo; no se renueva mientras dura. Una reentrada dentro del horizonte no reinicia el reloj | `casos.caducidad` |
| Horizontes | 28, 56 y 91 días de calendario | `casos.horizontes` |
| «Deja de funcionar» al mover fechas | La media cambia de signo o el acierto baja del 50 % en algún desplazamiento | `estacionalidad.min_acierto_robustez`, `fallos_permitidos` |
| «Dos ventanas de la misma semana se anulan» | La ventana de 14 días que empieza el mismo día da la dirección contraria | `estacionalidad.subventana_dias` |
| Giro para las divergencias | Máximo o mínimo diario no superado en 10 sesiones a cada lado | `divergencias.radio_sesiones` |
| Divergencia | Aviso, 0 puntos | `divergencias.peso` |

Dos de ellas son las que más cambian el resultado y merecen tu decisión: si la valoración puede sostener un sesgo sin COT, y cuántas referencias de valoración se exigen.

## 7. Revisión independiente

Pediste que subagentes revisaran el trabajo. Hubo dos rondas, en solo lectura:

- **Ronda 1 (3 revisores):** capa COT; estacionalidad, valoración, divergencias y precios; sesgo, CLI, backtest y documentación.
- **Ronda 2 (1 revisor):** verificación de las correcciones.

Fallos reales que encontraron y están corregidos, con test:

| Hallazgo | Arreglo |
|---|---|
| Los saltos de roll se contaban como estacionalidad (gas natural: «alcista 9/15, +8 %» que sin el roll era 6/15) | Ajuste de roll al leer la serie |
| Las instantáneas heredadas eran del informe combinado (futuros + opciones) | Renombradas y rotuladas; test nuevo con el informe correcto |
| Navidad de 2014 y 2025: el informe se daba por publicado 1-2 días antes | Tabla y regla corregidas |
| Un caso con hueco de precios contaba un retorno de 1 día como «8 semanas» (platino, paladio) | Tolerancia de salida |
| Salir del extremo una semana y volver reiniciaba la caducidad | Misma regla «sin solapes» para la señal viva |
| Datos atrasados se usaban como actuales sin avisar | Bloque `frescura`: `sin_datos` + aviso |
| Divergencia falsa al saltarse un giro más alto; divergencia «vigente» ya superada | Comprobación del giro intermedio; estado `superada` |
| Con COT en conflicto, las evidencias alcistas y bajistas salían juntas «a favor» | `evidencias_sin_clasificar` |
| En pares invertidos solo se invertía el sesgo | Puntuación, factores y dirección de las evidencias también |
| Una regla mal escrita cambiaba el resultado en silencio | Validación con error claro |
| (Ronda 2) Mi arreglo del roll no actuaba en café, cacao y algodón, y borraba el desplome del petróleo de abril de 2020 | Rango ampliado en vez de anulado; la barra previa debe ser la sesión anterior |
| (Ronda 2) Una corrección de la CFTC a un informe antiguo habría inutilizado todo el COT posterior | La corrección solo retrasa su informe |

Pendiente, menor y declarado:

- La fecha de la señal viva compara fechas de publicación y la muestra histórica compara fechas de entrada; difieren en casos raros junto a festivos (decenas de señales sobre miles).
- El precio de los giros en `divergencia_fondos` es el retroajustado (campo `precios_retroajustados_por_roll`), no el de un gráfico sin ajustar.
- El JSON de `atlas sesgo` ocupa de 10 a 13 KB tal como se imprime, algo más que «pocos KB».

## 8. Resultado de `atlas escanear` de hoy

Fecha de corte 2026-11-26 (Nueva York). 23 de 42 activos con sesgo. Archivo: [docs/resultados/escaneo_v2_2026-11-26.json](resultados/escaneo_v2_2026-11-26.json).

| Activo | Nombre | Sesgo | Fuerza | Puntos | COT (estadísticas válidas) | Estacionalidad | Valoración |
|---|---|---|---|---|---|---|---|
| HG | Cobre | ALCISTA | fuerte | +5 | alcista (3) | alcista, válida | infravalorado |
| BTC | Bitcoin (CME) | ALCISTA | fuerte | +4 | alcista (3) | alcista, frágil | infravalorado |
| GC | Oro | ALCISTA | fuerte | +4 | alcista (10) | alcista, frágil | infravalorado |
| HO | Heating oil | ALCISTA | fuerte | +4 | alcista (5) | neutral | infravalorado |
| PA | Paladio | ALCISTA | fuerte | +4 | alcista (1) | alcista, válida | infravalorado |
| SI | Plata | ALCISTA | fuerte | +4 | alcista (2) | neutral | infravalorado |
| ZL | Aceite de soja | ALCISTA | fuerte | +4 | alcista (6) | bajista, frágil | infravalorado |
| CC | Cacao | ALCISTA | moderado | +3 | alcista (7) | neutral | en rango |
| CL | Petróleo WTI | ALCISTA | moderado | +3 | alcista (2) | neutral | en rango |
| ETH | Ether (CME) | ALCISTA | moderado | +3 | alcista (1) | sin datos | infravalorado |
| MXN | Peso mexicano | ALCISTA | moderado | +3 | alcista (1) | alcista, frágil | infravalorado |
| NZD | Dólar neozelandés | ALCISTA | moderado | +3 | alcista (2) | alcista, válida | conflicto |
| PL | Platino | ALCISTA | moderado | +3 | alcista (1) | neutral | infravalorado |
| YM | Dow Jones | ALCISTA | moderado | +3 | alcista (4) | alcista, válida | conflicto |
| CAD | Dólar canadiense | BAJISTA | débil | −2 | sin evidencia válida | bajista, válida | sobrevalorado |
| DXY | Índice dólar | BAJISTA | débil | −2 | sin evidencia válida | bajista, válida | sobrevalorado |
| ES | S&P 500 | ALCISTA | débil | +2 | sin evidencia válida | alcista, válida | infravalorado |
| GF | Feeder cattle | BAJISTA | débil | −2 | bajista (1) | alcista, frágil | en rango |
| KC | Café | ALCISTA | débil | +2 | alcista (4) | neutral | en rango |
| NIY | Nikkei 225 | ALCISTA | débil | +2 | sin extremo | alcista, válida | infravalorado |
| RB | Gasolina RBOB | ALCISTA | débil | +2 | alcista (3) | neutral | en rango |
| RTY | Russell 2000 | ALCISTA | débil | +2 | sin evidencia válida | alcista, válida | infravalorado |
| ZC | Maíz | BAJISTA | débil | −2 | bajista (1) | alcista, válida | sobrevalorado |

Neutrales (19): CHF (COT y valoración se contradicen), GBP, JPY, NG, NQ, ZB, ZF, ZM, ZN, ZS, AUD, BZ, CT, EUR, HE, LE, OJ, SB y ZW.

Para los pares invertidos: CAD BAJISTA equivale a **USDCAD ALCISTA**; MXN ALCISTA equivale a **USDMXN BAJISTA** (`atlas sesgo USDCAD` lo da ya invertido).

Cinco de los 23 sesgos (CAD, DXY, ES, NIY y RTY) no tienen ninguna evidencia COT: salen de valoración + estacionalidad. Con `anclas: [cot]` serían neutrales.

## 9. Siguientes pasos que recomiendo

1. Decidir las dos reglas de §6 (valoración sin COT y número de referencias) y volver a pasar `atlas probar`.
2. Si el sesgo va a usarse con dinero real en energía y granos: contratar una serie de futuros retroajustada.
3. Ampliar la tabla de fechas de publicación en enero de 2027, cuando la CFTC publique su calendario.
4. Ejecutar la suite en Linux y con Python 3.11 antes de desplegar allí.
