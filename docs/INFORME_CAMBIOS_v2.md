# ATLAS — Informe de cambios (versión 2)

Fecha: 2026-11-27 · Parte del commit `b768b9d` · Reglas: de `2026-11-27-v2` a `2026-11-27-v6`.

## 1. Resumen

Los diez cambios pedidos están hechos, cada uno en su commit y con sus tests. Lo que funcionaba sigue funcionando: COT = CFTC con 0 diferencias, sin look-ahead, y el caso ES (26-nov a 23-dic) sigue saliendo ALCISTA con 11 de 15 años.

**Lo más importante de este informe es el backtest por periodos (§3): fuera de muestra, de 2020 a 2026, el sesgo no muestra ventaja.** El alcista acierta lo mismo que la tasa base y el bajista acierta menos. No he tocado pesos ni umbrales para mejorarlo.

Tests: 323 sin red y 325 con red (antes 255 y 257). El contraste en vivo con la CFTC sigue dando 0 diferencias en los 42 futuros ([resultados/tests_red.txt](resultados/tests_red.txt)).

## 2. Los diez cambios

| # | Cambio | Qué se ha hecho | Commit |
|---|---|---|---|
| 1 | Sesgo solo con COT | `anclas: [cot]` por defecto. Sin estadística COT válida y vigente el sesgo es NEUTRAL (`sin_evidencia_cot`). CAD, DXY, ES, NIY y RTY pasan a NEUTRAL | `f5b3fed` |
| 2 | Valoración más exigente | TIPOS (DGS10) vota invertido, `min_referencias: 2`, min-max sobre 250 barras | `ea00753` |
| 3 | Validación fuera de muestra | `atlas probar` separa ajuste (2012-2019) y validación (2020 en adelante), cada uno con su tasa base | `4247d80` |
| 4 | Escala de fuerza | El escaneo ya no ordena por fuerza; muestra primero `cot_estadisticas_validas` y las evidencias. La fuerza queda como etiqueta descriptiva | `7f9da85` |
| 5 | Precios de futuros | `registrar_proveedor`, proveedor `csv` y `ATLAS_PROVEEDORES`; aviso en el JSON de los 18 activos con ajuste de roll parcial | `a5a482d` |
| 6 | `atlas sesgo --resumen` | Una línea de menos de 1 KB | `6963508` |
| 7 | Filtros del escaneo | `--solo-con-cot` y `--minimo-fuerza` | `7e2f0bf` |
| 8 | `atlas estado` | Dice si falta un informe COT ya publicado; código de salida 0 o 1 | `3e559be` |
| 9 | Versión de reglas | Todas las salidas llevan versión y huella; historial y `atlas reglas --registrar` | `cc5895b` |
| 10 | Interpretaciones | Lista de 30 decisiones propias en el README, con valor actual y alternativas | `adf5c61` |

Orden de los commits: el 4 va después del 9 porque necesitaba el resultado del backtest (20 minutos) y mientras tanto avancé con los demás.

### Detalles que conviene conocer

**Cambio 1.** La regla que dejaba el sesgo en NEUTRAL cuando COT y valoración se contradicen dependía de que la valoración fuera «ancla». La he separado (`cot_contra_valoracion_neutral`) para que siga funcionando igual: COT alcista con valoración bajista es NEUTRAL. El modo anterior sigue disponible con `anclas: [cot, valoracion]`.

**Cambio 2.**

- **TIPOS invertido** se calcula como ROC del activo **más** ROC del tipo (se compara con el inverso del tipo). La primera versión solo cambiaba el signo del valor ya normalizado, que no es lo mismo; está corregido.
- **Aviso:** el tipo a 10 años invertido se parece mucho al bono a 30 años (correlación mayor de 0,6 en el oro, semana a semana). Cuando coinciden cuentan como dos referencias, aunque llevan casi la misma información. Es lo que pediste; queda anotado como interpretación n.º 23 del README.
- **El −100 de GC frente a ZB no desaparece con 250 barras.** Hoy el oro sigue en −100 frente al bono también con la ventana larga: es un extremo real de 250 sesiones, no un efecto de la ventana corta. Con 250 barras los extremos sí son más raros en general (hay un test que lo mide en el oro frente al DXY).
- Efecto conjunto: la valoración votaba en 26 de 42 activos; ahora vota en 10.

**Cambio 5.** Dos formas de enchufar un proveedor, ninguna toca el motor: un CSV en `data/importados/` con `proveedor: csv` en el catálogo, o un módulo propio declarado en `ATLAS_PROVEEDORES`. No he integrado Databento ni Norgate porque no tengo acceso a ellos; la interfaz está probada con un proveedor ficticio y con archivos CSV. El aviso de ajuste parcial aparece en energía, granos, softs y carnes (CL, BZ, NG, HO, RB, ZW, ZC, ZS, ZM, ZL, KC, CC, SB, CT, OJ, LE, GF y HE) y desaparece al usar una serie retroajustada por el proveedor.

**Cambio 8.** `atlas estado` no descarga nada: compara la caché con el calendario de publicación. En la semana de Acción de Gracias no da falsa alarma (el informe del martes 24 no sale hasta el lunes 30). `cot.proximo_informe` dice cuándo sale el siguiente.

**Cambio 9.** `atlas activos` devolvía una lista y ahora devuelve `{total, activos, reglas}`. Es el único cambio de formato incompatible. En `escanear` y `probar`, `reglas` pasa de ser un texto a `{version, sha256}`.

## 3. Backtest por periodos

`atlas probar` con las reglas v5/v6 (v6 solo cambia comentarios; las señales son las mismas): 42 activos, un corte cada 28 días, 8.190 cortes. Archivo: [resultados/backtest_v5_periodos.json](resultados/backtest_v5_periodos.json).

Cómo leerlo: **acierto** es la fracción de señales en que el precio fue a favor; **esperado** es lo que habría acertado esa dirección sin ninguna señal en los mismos activos y periodo; **exceso** es la diferencia, en puntos porcentuales. El error típico ingenuo va entre paréntesis y es optimista (las señales no son independientes).

### Resultado por dirección

| Periodo | Sesgo | Señales | Exceso 4 sem. | Exceso 8 sem. | Exceso 3 meses |
|---|---|---|---|---|---|
| **Ajuste 2012-2019** | ALCISTA | 1.100 | +2,7 (±1,5) | +3,3 (±1,5) | +4,5 (±1,5) |
| | BAJISTA | 450 | −0,8 (±2,4) | −1,2 (±2,4) | −0,4 (±2,4) |
| | Todos | 1.550 | +1,7 | +2,0 | +3,1 |
| **Validación 2020-2026** | ALCISTA | 851 | **+0,3** (±1,7) | **+1,2** (±1,7) | **−0,2** (±1,7) |
| | BAJISTA | 307 | **−5,5** (±2,8) | **−2,9** (±2,9) | **−5,4** (±2,9) |
| | Todos | 1.158 | −1,2 | +0,1 | −1,6 |

Aciertos brutos en validación: alcista 54,5 % / 56,9 % / 57,0 % frente a un esperado de 54,2 % / 55,7 % / 57,2 %; bajista 44,3 % / 45,6 % / 43,1 % frente a 49,8 % / 48,5 % / 48,4 %.

### Lo que dicen los números

- **No hay ventaja fuera de muestra.** En 2012-2019 el sesgo alcista superaba a la tasa base en 3 a 4,5 puntos. En 2020-2026 esa ventaja es de entre −0,2 y +1,2 puntos, dentro del error. El sesgo alcista acierta más del 50 % solo porque en ese periodo casi todo subió.
- **El sesgo bajista resta.** No aportaba nada en el ajuste y en la validación acierta de 3 a 5,5 puntos menos que la tasa base.
- La ventaja de 2012-2019 tampoco era sólida: solo 104 fechas distintas con señal y observaciones solapadas.

### Por grupo (exceso a 4 sem. / 8 sem. / 3 meses)

| Grupo | Ajuste 2012-2019 | Validación 2020-2026 |
|---|---|---|
| índices | +0,8 / −1,1 / +1,8 | +2,4 / +3,6 / +3,2 |
| metales | +0,2 / −0,3 / +5,2 | +3,9 / +1,1 / −0,4 |
| energía | +1,5 / +4,0 / +5,1 | −1,1 / +2,8 / −3,8 |
| divisas | +5,0 / +2,4 / +1,7 | −3,6 / +0,1 / +0,7 |
| agrícolas | +1,6 / +3,8 / +4,6 | −1,1 / −1,1 / −2,8 |
| bonos | −0,9 / −3,2 / −5,7 | −12,5 / −6,3 / −6,7 |

Ningún grupo es positivo de forma consistente en los dos periodos y los tres horizontes, salvo los índices en validación (120 señales, error de ±4 puntos). Los bonos son negativos en ambos periodos.

### Por factores que votaron

| Composición | Ajuste: señales y exceso (4s / 8s / 3m) | Validación: señales y exceso (4s / 8s / 3m) |
|---|---|---|
| solo COT | 945: +2,1 / +0,9 / +3,6 | 775: −2,2 / −1,2 / −2,1 |
| COT + estacionalidad | 187: +2,2 / +3,3 / +3,1 | 158: +1,6 / +5,5 / +0,8 |
| COT reforzado | 300: +3,0 / +6,0 / +2,6 | 152: −0,8 / +2,2 / −2,1 |
| COT reforzado + estacionalidad | 56: −5,5 / +1,1 / −2,0 | 32: −3,5 / −5,2 / −6,6 |
| COT + valoración | 35: −2,6 / −10,6 / −1,4 | 28: −1,2 / −6,6 / +0,5 |

«COT + estacionalidad» es la única combinación con exceso positivo en los dos periodos y los tres horizontes. Son unas 170 señales por periodo, con un error de ±4 puntos: es una observación, no una conclusión. La valoración a favor no ha mejorado el resultado en ninguno de los dos periodos, con muy pocas señales.

### Escala de fuerza (cambio 4)

| Fuerza | Ajuste: señales y exceso (4s / 8s / 3m) | Validación: señales y exceso (4s / 8s / 3m) |
|---|---|---|
| fuerte | 81: −7,5 / +1,9 / −0,2 | 45: +4,8 / +0,8 / −0,8 |
| moderado | 497: +3,1 / +3,9 / +2,6 | 328: +1,2 / +3,7 / −0,9 |
| débil | 972: +1,8 / +1,0 / +3,7 | 785: −2,5 / −1,5 / −1,9 |

Decisión, tomada mirando **solo el periodo de ajuste** antes de abrir la validación:

- La fuerza no ordena las señales: «fuerte» era el peor nivel a 4 semanas. Tampoco ordenan la composición de factores ni el número de estadísticas COT válidas (con 1 / 2-3 / 4-6 / 7 o más, el exceso a 3 meses en ajuste es +4,6 / +5,0 / −1,3 / +1,1).
- Las diferencias entre niveles caben en el error. Construir una escala nueva con estos datos sería ajustar ruido.
- Por eso **no he cambiado los umbrales**: el escaneo deja de ordenar por fuerza y la etiqueta queda declarada como descriptiva en las reglas y en el README.

La validación confirma que no había nada que aprovechar: «fuerte» pasa de ser el peor a ser el mejor a 4 semanas, con 45 señales.

### Por qué hay que leerlo con cautela

- **Las señales no son independientes.** Hay 104 fechas con alguna señal en el ajuste y 90 en la validación. Los horizontes de 8 semanas y 3 meses se solapan entre cortes, la misma señal COT se cuenta en varios cortes seguidos y los activos de un grupo se mueven juntos.
- Los cambios 1 y 2 se decidieron antes de este backtest y no mirándolo, pero se aplicaron a los dos periodos: la validación es limpia respecto a pesos y umbrales (no los he tocado), no respecto a esas dos reglas.
- Petróleo y granos llevan el ajuste de roll parcial, que favorece a las señales alcistas.
- El COT histórico es la versión actual de la CFTC.

### Conclusión

**No hay evidencia de que el sesgo, tal como está definido, tenga ventaja operable.** Con las reglas más estrictas el resultado no mejora respecto a la primera versión. El papel razonable de ATLAS es el de filtro de contexto del Paso 1: decir en qué activos el posicionamiento ha funcionado históricamente, sin prometer que la próxima señal acierte.

Qué probaría después, por este orden, y siempre decidiendo con 2012-2019 y comprobando una sola vez con 2020-2026:

1. Validar las interpretaciones 2 y 4 del README (cuándo nace y caduca la señal COT, y los horizontes) con las reglas exactas del método: definen qué es una señal viva.
2. Quitar el sesgo bajista o exigirle más (no ha funcionado en ningún periodo).
3. Repetir el backtest con futuros retroajustados de pago en energía y granos.

## 4. `atlas escanear` de hoy con las reglas nuevas

Fecha de corte 2026-11-27. **18 de 42 con sesgo, todos con respaldo COT** (antes 23, cinco de ellos sin COT). Archivo: [resultados/escaneo_v6_2026-11-27.json](resultados/escaneo_v6_2026-11-27.json).

Orden del escaneo: por estadísticas COT válidas.

| Activo | Nombre | Estadísticas COT válidas | Sesgo | Etiqueta | Puntos | Estacionalidad | Valoración |
|---|---|---|---|---|---|---|---|
| GC | Oro | 10 | ALCISTA | fuerte | +4 | neutral | infravalorado |
| CC | Cacao | 7 | ALCISTA | moderado | +3 | neutral | en rango |
| ZL | Aceite de soja | 6 | ALCISTA | fuerte | +4 | bajista, frágil | infravalorado |
| HO | Heating oil | 5 | ALCISTA | fuerte | +4 | neutral | infravalorado |
| KC | Café | 4 | ALCISTA | débil | +2 | neutral | en rango |
| YM | Dow Jones | 4 | ALCISTA | moderado | +3 | alcista, válida | en rango |
| BTC | Bitcoin (CME) | 3 | ALCISTA | moderado | +3 | neutral | en rango |
| HG | Cobre | 3 | ALCISTA | fuerte | +5 | alcista, válida | infravalorado |
| RB | Gasolina RBOB | 3 | ALCISTA | débil | +2 | neutral | en rango |
| CL | Petróleo WTI | 2 | ALCISTA | moderado | +3 | alcista, frágil | en rango |
| NZD | Dólar neozelandés | 2 | ALCISTA | moderado | +3 | alcista, válida | en rango |
| SI | Plata | 2 | ALCISTA | moderado | +3 | neutral | en rango |
| CHF | Franco suizo | 1 | ALCISTA | moderado | +3 | alcista, válida | en rango |
| ETH | Ether (CME) | 1 | ALCISTA | débil | +2 | sin datos | en rango |
| GF | Feeder cattle | 1 | BAJISTA | débil | −2 | alcista, frágil | en rango |
| MXN | Peso mexicano | 1 | ALCISTA | débil | +2 | alcista, frágil | en rango |
| PA | Paladio | 1 | ALCISTA | fuerte | +4 | alcista, válida | infravalorado |
| PL | Platino | 1 | ALCISTA | moderado | +3 | neutral | infravalorado |

Neutrales (24):

- **Sin evidencia COT, aunque valoración o estacionalidad votaban** (`sin_evidencia_cot`): ES, NQ, RTY, ZM.
- **Solo votaba la estacionalidad:** CT, DXY, EUR, GBP, NIY.
- **Puntuación insuficiente:** NG y ZC (COT con estacionalidad en contra).
- **Sin ninguna evidencia:** AUD, BZ, CAD, HE, JPY, LE, OJ, SB, ZB, ZF, ZN, ZS, ZW.

Cambios respecto al escaneo de la primera versión: salen CAD, DXY, ES, NIY, RTY y ZC; entra CHF (la valoración ya no contradice a su COT).

`atlas estado` de hoy: todo al día (último informe 2026-11-17; el siguiente, del 24, se publica el lunes 30 por Acción de Gracias).

## 5. Lo que no he podido hacer o comprobar

- **Databento y Norgate:** la interfaz existe y está probada, pero no he conectado ninguno de los dos (no tengo cuenta ni datos suyos).
- **Reglas exactas del método:** la lista de 30 interpretaciones del README sigue pendiente de tu validación; no he cambiado ninguna por mi cuenta.
- **Linux y Python 3.11-3.13:** sigue sin ejecutarse allí.
- **Independencia de BONOS y TIPOS:** van los dos como votos separados, como pediste, aunque se parecen mucho.
