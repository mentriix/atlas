# ATLAS — Informe de cambios (tercera ronda)

Fecha: 2026-11-27. Reglas: `2026-11-27-v9`. Parte del commit `b7148a5` (versión 2 revisada). Todos los números de este informe salen de los archivos de [resultados/](resultados/); los de la versión anterior están en [INFORME_CAMBIOS_v2.md](INFORME_CAMBIOS_v2.md).

## 1. Resumen

| # | Punto | Estado | Commit |
|---|---|---|---|
| 1 | Sesgo bajista | **Hecho: desactivado.** Con el periodo de ajuste no hay ningún umbral de puntos que lo sostenga | `100fff9` |
| 2 | BONOS y TIPOS en valoración | **Hecho:** inverso exacto del tipo y, además, un solo voto entre los dos | `04430f5` |
| 3 | Interpretaciones 2 y 4 | **Hecho:** cuatro alternativas probadas con 2012-2019; ninguna mejora, no se cambia nada. Validación mirada una sola vez, con las reglas finales | `f073e0a` |
| 4 | Rutina diaria | **Hecho:** guiones para Windows y Linux y [RUTINA_DIARIA.md](RUTINA_DIARIA.md) | `ffbc5ec` |
| 5 | Futuros retroajustados | **NO HECHO.** No hay acceso a Norgate ni a Databento en este equipo. Queda preparada y probada la parte que no depende del acceso | `4f64859` |
| 6 | Python 3.11 y 3.12 | **Hecho:** la suite pasa entera, sin tocar código | `7f353e8` |
| 7 | Revisión independiente de `c40a2fd` | **Hecho:** sin fallos críticos; dos defectos nuevos y una corrección que no surtía efecto, corregidos con tests | `76b254d` |

Lo esencial:

- **Sigue sin haber ventaja fuera de muestra.** Con las reglas finales, el sesgo alcista supera a la tasa base en +2,9 / +3,2 / +4,7 puntos en 2012-2019 y en +0,3 / +1,3 / −0,1 en 2020-2026 (error típico ±1,7). Quitar el bajista elimina lo que restaba, pero no crea ventaja.
- **El punto 5 está pendiente de ti:** hace falta una suscripción de Norgate (Databento no tiene historia suficiente). Ver [FUTUROS_RETROAJUSTADOS.md](FUTUROS_RETROAJUSTADOS.md).
- La revisión encontró que el retraso del tipo a 10 años que corregí en la ronda anterior **no cambiaba nada en el backtest**: todos los cortes caen en domingo y el dato del viernes se seguía usando. Ya está corregido y el backtest de este informe lo incluye.
- Al terminar pedí una segunda revisión independiente, esta vez de toda la ronda. No encontró fallos críticos y sus hallazgos están corregidos (apartado 9).
- No he hecho push: no lo pedías en esta ronda.

## 2. Punto 1: sesgo bajista

Pedías quitarlo o exigirle mucho más. Para decidir entre las dos cosas añadí al backtest un desglose por dirección y puntos y miré **solo el periodo de ajuste** (2012-2019), con el bajista todavía permitido. Archivo: [resultados/ronda3_ajuste_2012_2019_bajista.json](resultados/ronda3_ajuste_2012_2019_bajista.json).

Exceso de acierto sobre la tasa base, en puntos porcentuales (error típico entre paréntesis):

| Sesgo bajista con… | Señales | 4 semanas | 8 semanas | 3 meses | Media |
|---|---|---|---|---|---|
| 2 puntos o más (lo que había) | 450 | −0,8 (±2,4) | −1,2 (±2,4) | −0,4 (±2,4) | −0,8 |
| 3 puntos o más | 116 | +3,6 (±4,6) | +3,3 (±4,6) | −1,3 (±4,6) | +1,8 |
| 4 puntos o más | 16 | 0,0 (±12,5) | +7,9 (±12,1) | +10,1 (±11,6) | +6,0 |
| *Alcista con 2 o más, para comparar* | 1.100 | +2,8 (±1,5) | +3,3 (±1,5) | +4,6 (±1,5) | +3,6 |

- Ningún umbral supera su propio error típico. Con 3 puntos la media es +1,8 con un error de ±4,6; con 4 puntos son 16 señales.
- Por grupos tampoco hay nada que salvar: metales +2,4 (48 señales), agrícolas +1,4 (208), divisas −2,1 (76), energía −3,3 (71), bonos −7,7 (47).
- «Exigirle mucho más» sería elegir un umbral sin respaldo, así que **lo he quitado**: `sesgo.bajista.permitido: false`.

Tres matices para leer esto con justicia:

- Lo que se decidió con 2012-2019 es **cómo** actuar (quitar o subir el umbral). La decisión de actuar venía de tu encargo, que ya se apoyaba en la validación. Por eso el resultado «todos» de 2020-2026 sin bajistas ya no es una prueba fuera de muestra de esta regla: mejora porque se quitó justo lo que allí restaba.
- En el ajuste el bajista no «resta»: −0,8 ± 2,4 no se distingue de cero. Simplemente no aporta. Donde restaba de verdad era en la validación (−5,5 / −2,9 / −5,3).
- Con el mismo listón, el alcista con 4 puntos o más tampoco pasaría (60 señales, −10,9 ± 6,4 a 4 semanas). No hay regla que tocar ahí: «fuerte» es solo una etiqueta y ya está declarada como descriptiva.

Repetido con el código final de la ronda (tras corregir el retraso del tipo a 10 años), el bajista da −0,9 con 448 señales, +1,8 con 3 puntos o más (116) y +6,0 con 4 o más (16): la misma lectura.

Qué cambia en la práctica:

- Lo que habría sido bajista sale `NEUTRAL` con `motivo_neutral: sesgo_bajista_desactivado` y `sesgo_sin_restriccion: BAJISTA`. Los factores y las evidencias siguen en el JSON: NEO puede ver que el COT apunta a la baja, pero ATLAS no lo da como sesgo.
- La restricción se aplica a la dirección del **futuro**, que es lo que mide el backtest. En un par que va al revés que su futuro (USDJPY, USDCAD, USDCHF…) lo desactivado es el sesgo alcista del par; el bajista del par (futuro alcista) sigue saliendo.
- Para reactivarlo: `permitido: true`. He dejado `minimo_para_sesgo: 4` para ese caso, marcado como interpretación sin validar.
- En el escaneo de hoy solo afecta a GF (feeder cattle), que pasa de BAJISTA débil a NEUTRAL.

## 3. Punto 2: BONOS y TIPOS

Dabas a elegir entre el inverso exacto y un solo voto. He hecho las dos cosas, porque resuelven problemas distintos:

- **Inverso exacto.** El tipo invertido se calculaba cambiando el signo del ROC; ahora es el ROC de 1/tipo, que es lo que significa «invertir» una serie.
- **Un solo voto** (`valoracion.grupos_de_voto: [[BONOS, TIPOS]]`). El bono a 30 años y el tipo a 10 años invertido cuentan lo mismo, y con `min_referencias: 2` bastaba con ellos dos para decidir. Ahora entre los dos suman un voto, y hace falta además el dólar o el oro.

La salida de valoración lleva un campo nuevo, `votos` (`infravalorado`, `sobrevalorado`, `necesarios`).

Ejemplo de hoy: el Russell 2000 (RTY) está infravalorado frente a BONOS (−95) y TIPOS (−76), pero no frente al dólar (−73, sin llegar a −75) ni al oro (+41). Antes eso eran dos referencias y la valoración votaba; ahora es un voto de los dos necesarios y queda `en_rango`.

En el backtest, las señales alcistas con la valoración a favor son 40 en el ajuste y 27 en la validación. Son demasiado pocas para decir si el cambio mejora o empeora algo.

## 4. Punto 3: cuándo nace y caduca la señal COT, y los horizontes

Programé las alternativas como opciones de `reglas_sesgo.yaml` (`casos.nace`, `casos.caducidad`, `casos.unidad_horizonte`, `casos.horizontes`) y las probé **cambiando una sola clave cada vez y solo con 2012-2019**. Para que fueran comparables, el backtest mide siempre a 28, 56 y 91 días (`backtest.horizontes_evaluacion`), aunque la variante use otros horizontes para sus casos.

Criterio, fijado antes de mirar los resultados: cambiar la regla solo si la alternativa mejora la media del exceso alcista en al menos un error típico (1,5 puntos) y en dos de los tres horizontes.

| Variante (periodo de ajuste) | Señales alcistas | 4 semanas | 8 semanas | 3 meses | Media |
|---|---|---|---|---|---|
| **Actual:** nace al entrar en el extremo, caduca al pasar el horizonte, 28/56/91 días | 1.093 | +2,9 | +3,2 | +4,7 | **+3,6** |
| Cuenta cada informe en extremo (`nace: cada_informe`) | 1.189 | +1,5 | +1,8 | +3,0 | +2,1 |
| Sin caducidad mientras dura el extremo | 1.269 | +2,2 | +2,1 | +2,8 | +2,3 |
| Horizontes de 20, 40 y 65 sesiones | 1.075 | +2,0 | +2,3 | +3,6 | +2,6 |
| Horizontes de 30, 60 y 90 días | 1.090 | +1,0 | +2,6 | +3,6 | +2,4 |

Archivo: [resultados/ronda3_ajuste_2012_2019_variantes_cot.json](resultados/ronda3_ajuste_2012_2019_variantes_cot.json), con la huella de las reglas de cada pasada. Los YAML exactos de cada variante están en [resultados/ronda3_variantes/](resultados/ronda3_variantes/), para poder repetirlas.

- La tabla es la **repetición con el código final** de la ronda (solo ajuste, sin tocar la validación). La decisión la tomé con una primera pasada, anterior a la corrección del retraso del tipo a 10 años, que daba +3,6 / +2,1 / +2,3 / +2,5 / +2,3. La conclusión es la misma. Los comentarios de `reglas_sesgo.yaml` citan las cifras de la primera pasada; difieren de estas en 0,1 puntos como mucho.
- `nace: cada_informe` no aísla la interpretación 2: esa clave cambia a la vez qué casos entran en la estadística histórica (interpretación 1) y la renovación de la señal actual (interpretación 2). La prueba limpia de la interpretación 2 es la de «sin caducidad».

- **Ninguna alternativa mejora a la actual. No se cambia nada.**
- Las diferencias (de 1,0 a 1,5 puntos) son del tamaño del error típico. El backtest no demuestra que la regla actual sea mejor; solo dice que no hay motivo para cambiarla.
- Ninguna variante hace funcionar el sesgo bajista (entre −2,0 y +0,2 de media).
- El backtest tampoco puede decir cuál es la regla «auténtica» del método. Eso sigue pendiente de contrastar con el material de Bernd.

**Comprobación única con 2020-2026.** Como la decisión fue no cambiar, lo que se comprueba es la regla actual con las reglas finales. La validación se ha ejecutado una vez, al final, y las cuatro alternativas no se han pasado por ella:

| Reglas finales (v9) | Señales alcistas | 4 semanas | 8 semanas | 3 meses | Media |
|---|---|---|---|---|---|
| Ajuste 2012-2019 | 1.093 | +2,9 (±1,5) | +3,2 (±1,5) | +4,7 (±1,5) | +3,6 |
| Validación 2020-2026 | 853 | +0,3 (±1,7) | +1,3 (±1,7) | −0,1 (±1,7) | +0,5 |

La ventaja del periodo de ajuste no se sostiene fuera de muestra, igual que en la versión 2.

## 5. Backtest con las reglas finales

`atlas probar` con las reglas v9: 42 activos, un corte cada 28 días, 8.190 cortes (4.410 de ajuste y 3.780 de validación). Archivo: [resultados/backtest_v9_periodos.json](resultados/backtest_v9_periodos.json).

Cómo leerlo: **exceso** es el acierto menos lo que habría acertado esa dirección sin ninguna señal en los mismos activos y periodo, en puntos porcentuales. El error típico es ingenuo y optimista, porque las señales no son independientes.

### Antes y después

| Periodo | Reglas | Sesgo | Señales | Exceso a 4 sem. / 8 sem. / 3 meses |
|---|---|---|---|---|
| Ajuste | v6 (versión 2) | alcista | 1.100 | +2,7 / +3,2 / +4,5 |
| | | bajista | 450 | −0,8 / −1,2 / −0,4 |
| | | todos | 1.550 | +1,7 / +2,0 / +3,1 |
| | **v9** | alcista = todos | 1.093 | **+2,9 / +3,2 / +4,7** |
| Validación | v6 (versión 2) | alcista | 851 | +0,3 / +1,2 / −0,2 |
| | | bajista | 307 | −5,5 / −2,9 / −5,3 |
| | | todos | 1.158 | −1,2 / +0,1 / −1,6 |
| | **v9** | alcista = todos | 853 | **+0,3 / +1,3 / −0,1** |

- Aciertos brutos del alcista en validación: 54,5 % / 57,0 % / 57,1 %, frente a un esperado de 54,2 % / 55,7 % / 57,2 %. Acierta más de la mitad porque en ese periodo casi todo subió.
- El conjunto de señales deja de restar en validación (de −1,2 / +0,1 / −1,6 a +0,3 / +1,3 / −0,1) solo porque ya no están las bajistas. Las alcistas son prácticamente las mismas que antes.
- Las cifras del alcista se mueven una o dos décimas respecto a la versión 2 por tres motivos: el cambio de la valoración (punto 2), el retraso corregido del tipo a 10 años (punto 7) y que la caché se ha actualizado hoy.

### Por grupo (señales: exceso a 4 sem. / 8 sem. / 3 meses)

| Grupo | Ajuste 2012-2019 | Validación 2020-2026 |
|---|---|---|
| agrícolas | 358: +3,3 / +5,8 / +5,0 | 268: +0,5 / +0,4 / −1,2 |
| metales | 178: −0,5 / 0,0 / +6,8 | 147: +2,4 / +0,4 / −1,1 |
| divisas | 201: +6,2 / +3,1 / +4,8 | 118: −2,5 / −0,2 / −0,2 |
| energía | 139: +4,5 / +7,9 / +7,7 | 144: −0,2 / +4,4 / −0,9 |
| índices | 129: +0,5 / −1,4 / +1,6 | 120: +2,4 / +3,6 / +3,2 |
| bonos | 88: +1,3 / −0,7 / −1,7 | 33: −6,8 / −2,7 / −3,0 |
| cripto | sin señales | 23: +0,8 / −2,0 / +10,0 |

El error típico de cada celda va de ±2,6 (agrícolas) a ±10 (cripto). Ningún grupo es positivo de forma consistente en los dos periodos y los tres horizontes. Energía y agrícolas, los grupos que mejor salían en el ajuste, son justo los que se miden con futuros de ajuste de roll parcial: es la razón del punto 5.

### Por factores que votaron

| Composición | Ajuste | Validación |
|---|---|---|
| solo COT | 621: +4,2 / +2,9 / +5,8 | 533: −1,4 / −0,8 / −1,2 |
| COT reforzado | 239: +3,0 / +7,2 / +5,6 | 135: 0,0 / +2,9 / −0,6 |
| COT + estacionalidad | 149: +2,7 / +0,9 / +2,3 | 127: +3,9 / +7,1 / +2,0 |
| COT reforzado + estacionalidad | 44: −4,9 / +0,4 / −2,1 | 31: −5,3 / −7,3 / −8,7 |
| con valoración a favor (4 composiciones) | 40 señales en total | 27 señales en total |

«COT + estacionalidad» sigue siendo la única combinación positiva en los dos periodos y los tres horizontes, con unas 140 señales por periodo y un error de ±4 puntos. Es una observación, no una conclusión, y no he tocado ninguna regla por ella.

### Por etiqueta de fuerza

| Etiqueta | Ajuste | Validación |
|---|---|---|
| débil | 636: +4,0 / +3,1 / +5,8 | 540: −1,7 / −1,1 / −0,9 |
| moderado | 396: +3,1 / +4,0 / +3,9 | 272: +3,5 / +6,0 / +1,5 |
| fuerte | 61: −10,6 / −0,3 / −2,5 | 41: +5,0 / +0,7 / −0,8 |

La etiqueta sigue sin ordenar las señales: «fuerte» es la peor en el ajuste y no destaca en la validación. Se mantiene como etiqueta descriptiva.

### Cautelas

- Solo hay 104 fechas distintas con señal en el ajuste y 90 en la validación; las señales de una misma fecha y las de horizontes solapados no son independientes.
- Energía, granos, softs y carnes se miden con futuros de Yahoo con ajuste de roll parcial.
- En el corte del 2-dic-2012 ningún activo tiene COT utilizable: la CFTC corrigió el informe del 27-nov el 5-dic y el dato original no se conserva. ATLAS lo dice ahora en el JSON (`detalle: informe_corregido_despues_por_la_cftc`).

## 6. Punto 4: rutina diaria

- [scripts/rutina_diaria.ps1](../scripts/rutina_diaria.ps1) (Windows) y [scripts/rutina_diaria.sh](../scripts/rutina_diaria.sh) (Linux, macOS, Git Bash): `atlas actualizar`, `atlas estado` y `atlas escanear --solo-con-cot`. Guardan los tres JSON en `salida/AAAA-MM-DD/` y en `salida/ultimo/`, en UTF-8 sin BOM, y devuelven `1` si falta algo.
- [RUTINA_DIARIA.md](RUTINA_DIARIA.md): cómo programarla, a qué hora, el ejemplo real de esta semana (Acción de Gracias) día a día y qué pasa si un día no se ejecuta.
- Probados a mano los dos guiones sobre una copia de la caché: código 0 y tres JSON válidos.
- Corrección de un dato del README: con el calendario de 2026 son **seis** los informes que se publican en lunes por festivo, no cinco (faltaba el de Año Nuevo). Un test compara ahora la tabla del documento con el calendario de ATLAS.

## 7. Punto 5: futuros retroajustados — NO HECHO

**No he conectado Norgate ni Databento y no he repetido el backtest con futuros retroajustados.** En este equipo no hay suscripción, credenciales ni programa de ninguno de los dos, y las credenciales no debo introducirlas yo.

Lo que he podido averiguar y dejar hecho:

- **Databento no sirve para repetir el backtest.** Su conjunto de CME empieza en junio de 2010, según su documentación, y ATLAS necesita precios desde 1997 (15 años de estacionalidad antes de 2012).
- **Norgate sí encaja** (historia desde alrededor de 1980, según su web), pero retroajusta por diferencia, y ATLAS mide en porcentaje. Usar su serie tal cual falsearía los porcentajes antiguos.
- Por eso he escrito y probado la conversión a ajuste por ratio (`atlas/datos/retroajuste.py`). No usa heurísticas: las fechas y los saltos de cada cambio de contrato salen de restar el continuo sin ajustar al ajustado. Es exacta si el proveedor mide el salto con los cierres del último día del contrato viejo, que es lo habitual; **qué convención usa Norgate no lo he podido verificar**. Si usara la otra, el % del día de cambio de contrato quedaría mal en unas milésimas (el resto de días no cambia). Es una de las comprobaciones de la primera vez.
- El proveedor `csv` acepta ahora la pareja de archivos (sin ajustar y ajustado por diferencia), para quien prefiera exportar a mano.
- Hay un proveedor `norgate` (`atlas/datos/norgate.py`) probado con un `norgatedata` simulado. **No está probado contra Norgate real.**

Qué hace falta de tu parte y los pasos exactos: [FUTUROS_RETROAJUSTADOS.md](FUTUROS_RETROAJUSTADOS.md).

## 8. Punto 6: Python 3.11 y 3.12

| Entorno | Resultado |
|---|---|
| Python 3.11.15 con las versiones mínimas declaradas (pandas 2.2.3, numpy 1.26.4, pyarrow 16.1.0) | toda la suite pasa |
| Python 3.11.15 con las últimas (pandas 3.1.1, numpy 2.4.6) | toda la suite pasa |
| Python 3.12.13 con las últimas (pandas 3.1.1, numpy 2.5.5) | toda la suite pasa |
| Python 3.12 con el paquete instalado con `pip install .`, fuera del repositorio | `atlas reglas` y `atlas activos` funcionan |
| Python 3.14.4 (entorno de desarrollo) | toda la suite pasa |

No ha hecho falta cambiar código. `scripts/probar_versiones.sh` lo repite con uv. La salida literal de la última pasada, con el número de tests, está en [resultados/tests_python_3.11_3.12.txt](resultados/tests_python_3.11_3.12.txt).

## 9. Punto 7: revisión independiente de `c40a2fd`

Un revisor sin acceso a mis conclusiones revisó las correcciones de ese commit sobre una copia, comparándola con el commit anterior y con 39 mutaciones del código. Veredicto: **ningún fallo crítico**; dos defectos nuevos, una corrección que no surtía efecto donde más importaba y varios tests que no protegían lo que decían.

| Hallazgo | Gravedad | Qué he hecho |
|---|---|---|
| El retraso del tipo a 10 años era de 1 día natural: en cortes de sábado, domingo y lunes se seguía usando el dato del viernes, que FRED publica el lunes por la tarde. Los 195 cortes del backtest son domingo, así que la corrección anterior no cambiaba nada en él | Importante | Retraso en días **hábiles** (`retraso_habiles: 1`), con festivos federales. El backtest de este informe ya lo lleva |
| Falsa alarma nueva: el 30-dic-2014 ATLAS daba por atrasado un COT completo y dejaba todo en NEUTRAL. La regla «el informe puede ir fechado en lunes» acertaba en 2008 y 2020 y fallaba en 2014 | Importante | Fuera la regla. Los dos informes fechados en lunes van como datos (`INFORMES_FECHADOS_EN_LUNES`) y `atlas estado` usa el mismo calendario |
| `atlas actualizar` podía quedarse colgado sin mensaje si un módulo de `ATLAS_PROVEEDORES` usaba un proveedor incluido al cargarse | Importante | Cerrojo reentrante. Un módulo que falla se importa una vez, no una por serie |
| Un proveedor que sella las barras con hora (apertura de la víspera) hacía que la barra en curso se guardara como cierre de ayer | Importante | Las fechas con hora se rechazan con un error claro; ATLAS no adivina la sesión |
| Se podía quitar todo el retraso de FRED del código sin que fallara ningún test | Importante (tests) | Tests de punta a punta por el CLI y sobre el cálculo real de casos |
| El aviso de «cierres no positivos» saltaba en casi todas las descargas (contaba los festivos) | Menor | Solo avisa de cierres cero o negativos |
| Fechas numéricas leídas como 1970; filas sin fecha descartadas sin contarlas; metadatos del proveedor que pisaban los de ATLAS | Menor | Error claro, contador nuevo y claves reservadas |
| `ya_limpio` permitía a un proveedor externo saltarse la limpieza | Menor | Ya no es una opción pública |
| Reglas ilegibles o YAML roto daban una traza de Python; `atlas activos` lo callaba | Menor | Error en JSON con código 2; `reglas.estado: no_validas` |
| Fuera de `atlas sesgo` no había texto de aviso con las reglas modificadas | Menor | Campo `aviso_reglas` en las demás salidas |
| `datos.cierres_hasta` no tenía en cuenta el retraso de publicación | Menor | Muestra solo lo que ya se conocía en la fecha de corte |
| El último recurso del resumen tiraba `solicitado`, `sesgo_del_futuro` y `reglas_estado` | Menor (inalcanzable con datos reales) | Se conservan y se marca `recortado` |
| `atlas estado` anunciaba como próximo un informe que nunca existió (dic-2020) | Menor | Mismo calendario que el informe esperado |

Comprobación de los arreglos: 24 mutaciones del código (quitar cada arreglo por separado) hacen fallar la suite. En la primera pasada sobrevivió una, la guarda que evita recargar los módulos al reentrar, y añadí el test que faltaba. Los tests nuevos están en `tests/test_revision_c40a2fd.py`.

Lo que **no** he corregido de esa revisión, por ser menor o de diseño:

- Una caché de un proveedor externo escrita antes de la limpieza, cuya primera barra ahora se descarta, queda rechazada por la guarda de «descarga más corta». No existe ninguna caché así (solo se han usado Yahoo, FRED y `csv`); si ocurriera, se arregla borrando ese archivo de la caché.
- Un módulo que envuelve a un proveedor incluido pasa dos veces por la limpieza y los contadores de barras descartadas de la primera se pierden. Los datos guardados son correctos.
- Cuatro falsas alarmas de COT atrasado anteriores a `c40a2fd` (2007, 2012, 2013 y 2019), ligadas a correcciones de la CFTC y a fechas de informe atípicas. Solo se ven con `--fecha` en esos días; la de 2012 se explica ahora en el JSON.
- Los mensajes de error de argumentos salen en inglés (son los de la biblioteca) y `--help` escribe texto, no JSON.
- `catalogo_sha256` no tiene historial: delata un cambio de catálogo, pero no dice cuál es el registrado.

### Revisión independiente de esta ronda

Como en las rondas anteriores, al terminar pedí a otro revisor que mirase todo lo de esta (los ocho commits), sin darle mis conclusiones. Recalculó desde los JSON las cifras del informe y del README (todas cuadran), comprobó que las reglas por defecto se comportan igual que antes de la ronda y que las variantes no miran al futuro, y probó 23 mutaciones. **Sin fallos críticos.** Lo que encontró y lo que he hecho:

| Hallazgo | Qué he hecho |
|---|---|
| El guion de Windows abortaba si un paso de `atlas` terminaba sin escribir nada, y `salida\ultimo` se quedaba con los JSON del día anterior | Guarda un archivo vacío, sigue con los demás pasos y devuelve 1 |
| Seis mutaciones sobrevivían: nada comprobaba que la salida completa lleve `sesgo_sin_restriccion`, ni el voto único en el lado sobrevalorado, ni que el backtest mida con sus propios horizontes, ni tres detalles de las variantes | Tests nuevos (`tests/test_revision_ronda3.py`); las seis, y otras cuatro de los arreglos de esta tabla, hacen fallar ahora la suite |
| La tolerancia del retroajuste era absoluta con precios menores que 1 (un salto pequeño en el yen se ignoraba) | Tolerancia relativa al precio |
| «Exacto y sin heurística» en el retroajuste valía solo con una convención del proveedor sin verificar | Dicho en el código, el README y los documentos |
| El detalle «informe corregido después por la CFTC» no llegaba al JSON y el aviso mandaba ejecutar `atlas actualizar` | Llega al JSON y el aviso lo explica |
| El resumen de variantes no llevaba huella de reglas, los YAML no estaban en el repo y las variantes no se habían repetido tras el punto 7 | Repetidas con el código final, con huellas y con los YAML guardados (apartado 4) |
| «Cambiando una sola cosa» no era exacto para `cada_informe`; la decisión de quitar el bajista nació de la validación | Matices añadidos en los apartados 2 y 4 |
| El informe citaba 399 tests cuando el último commit ya tenía 400 | Las cifras de tests remiten ahora a los archivos de resultados |

Pendiente de que lo decidas tú: la restricción del bajista se aplica a la dirección del futuro, así que un par invertido como USDCHF puede salir BAJISTA (futuro alcista) y nunca ALCISTA, y cuando lo desactivado es el alcista del par el motivo se llama igualmente `sesgo_bajista_desactivado`. Está documentado; si prefieres otro nombre u otro criterio para los pares, es un cambio pequeño.

No corregido: la regla «si el martes es festivo, el informe lleva fecha del lunes» no coincide con la serie real en seis semanas desde 1995 (el informe llevó fecha del propio martes). Solo cambia en un día la etiqueta del informe esperado, sin falsas alarmas; queda anotado en el código.

## 10. `atlas escanear` de hoy

Fecha de corte 2026-11-27, reglas v9. **17 de 42 con sesgo, todos alcistas y con respaldo COT.** Archivo: [resultados/escaneo_v9_2026-11-27.json](resultados/escaneo_v9_2026-11-27.json).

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
| MXN | Peso mexicano | 1 | ALCISTA | débil | +2 | alcista, frágil | en rango |
| PA | Paladio | 1 | ALCISTA | fuerte | +4 | alcista, válida | infravalorado |
| PL | Platino | 1 | ALCISTA | moderado | +3 | neutral | infravalorado |

Neutrales (25):

- **Sesgo bajista desactivado:** GF (su COT apunta a la baja; `sesgo_sin_restriccion: BAJISTA`).
- **Sin evidencia COT, aunque valoración o estacionalidad votaban:** ES, NQ, ZM.
- **Solo votaba la estacionalidad:** CT, DXY, EUR, GBP, NIY, RTY.
- **Puntuación insuficiente:** NG y ZC.
- **Sin ninguna evidencia:** AUD, BZ, CAD, HE, JPY, LE, OJ, SB, ZB, ZF, ZN, ZS, ZW.

Cambios respecto al escaneo de la versión 2 (mismo día): GF pasa de BAJISTA a NEUTRAL (punto 1) y la valoración de RTY deja de votar (punto 2). El resto es idéntico.

`atlas estado`: todo al día. Último informe COT, el del 17-nov; el del 24 se publica el lunes 30 por Acción de Gracias.

## 11. Lo que no he hecho o no he podido comprobar

- **Punto 5.** Sin acceso a Norgate o Databento no hay backtest con futuros retroajustados, y el proveedor `norgate` no se ha probado contra el servicio real.
- **Calendario de FRED.** Que el tipo a 10 años se publica al día hábil siguiente por la tarde, y los tipos de cambio los lunes con la semana anterior, es la premisa con la que se fijaron los retrasos. No la he verificado en la web de FRED; el indicio a favor es que hoy, viernes, la caché de DGS10 llega al martes 24.
- **Reglas del método.** El backtest dice qué variante acierta más, no cuál es la de Bernd. Las interpretaciones del README siguen pendientes de contrastar con su material; las filas 1, 2 y 4 llevan ahora el resultado de la prueba.
- **Tests con red.** Sí se han pasado: `pytest --red` pasa entero sobre el código final, con el contraste en vivo entre la API de la CFTC y sus ficheros anuales en los 42 futuros ([resultados/tests_red.txt](resultados/tests_red.txt)). Lo que no existe es una prueba contra Norgate o Databento.
- **Push.** No he subido nada a `origin`; los commits de esta ronda están en local.
