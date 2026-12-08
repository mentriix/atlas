# ATLAS: diseño de la interfaz (rediseño del 8-dic-2026)

Estado: **diseño para aprobar.** No hay código de interfaz y en esta ronda no se toca el backend.

La maqueta está en Paper, en el archivo «ATLAS — Terminal de sesgo» de la cuenta del equipo: https://app.paper.design/file/01M9AXY3JPY06SPQRGKXPYQ3CR. Tiene dos páginas:
- **«Rediseño 8-dic»**: la maqueta nueva, con los datos reales del 8-dic-2026 y las reglas `2026-12-08-v12`.
- **«Archivo · ronda 6»**: las nueve pantallas anteriores, archivadas sin borrar.

Por qué se rehízo: a Dan la versión de la ronda 6 le parecía fea y difícil, y la revisión de NEO le daba un 4,5/10. Ninguna pantalla contestaba de un vistazo a «¿qué activos tienen sesgo, hacia dónde, cuánto y por qué?». El fichero de la revisión (`revision-ui-ux-2026-12-08.md`) no estaba en este equipo; se ha trabajado con lo que resume el encargo.

Cada pantalla de Paper mide 1840 de ancho:
- 1440 son la pantalla;
- 400, a la derecha, son el panel «Origen de los datos», que dice de qué comando y campo sale cada cifra. Ese panel no forma parte de la interfaz.

## Principios (no cambian)

1. **Cada cifra sale de un campo real del JSON** de un comando `atlas`. Si un dato no sale de un campo, no está en la pantalla. La interfaz solo traduce y da formato: textos, fechas y colores.
2. **Paso 1, nada más.** Ni zonas, ni entradas, ni stop, ni objetivos.
3. **Independiente del bróker.** La ejecución (`hyperliquid`, `cfd`) se enseña como el dato que es: no hay selector ni comparación de brókeres.
4. **La fuerza no es un ranking.** Se escribe en texto («débil», «moderado», «fuerte»), nunca como barras, estrellas ni orden.
5. **El orden es el del backend** (`escanear.orden`). No hay orden por fuerza ni por puntos: sería un ranking.
6. **«Sin datos» se ve,** en ámbar y con su motivo. Nunca se oculta ni se pone a cero.

## Pantallas

La barra superior es igual en todas:
- a la izquierda, el logo y la palabra «ATLAS»;
- tres entradas: **Sesgos** (inicio), **Historial** y **Activos**;
- a la derecha:
  - el punto de estado: blanco «Al día», o ámbar con el texto de `accion` si `estado.al_dia` es falso;
  - el último COT (`estado.cot.ultimo_disponible`);
  - el menú **⚙ Avanzado** (Backtest, Variantes, Reglas, Estado de datos).

La pantalla activa se marca con fondo `#1B1B21` y un subrayado blanco de 2 px. No hay color de acento.

### 01 · Sesgos (inicio)

Responde a «¿qué activos tienen sesgo, hacia dónde, cuánto y por qué?».

1. **Cabecera:** el corte, la fecha del COT y la última barra de precio, más el buscador de activo.
2. **Franja de resumen** (`atlas escanear → activos[].sesgo`). En una línea: «15 ▲ ALCISTA · 7 ▼ BAJISTA · 32 — NEUTRAL». Debajo, el recuento por clase:

   | Clase | Total | Alcistas | Bajistas | Neutrales |
   |---|---|---|---|---|
   | FUT | 40 | 14 | 7 | 19 |
   | HL | 11 | 1 | 0 | 10 |
   | CRZ | 2 | 0 | 0 | 2 |
   | S/COT | 1 | 0 | 0 | 1 |

3. **Filtros, siempre visibles en una fila:** Clase, Dirección y Fuerza.
4. **Con sesgo · 22.** Una fila por activo, con siete columnas y ninguna más:

   | Columna | De dónde sale |
   |---|---|
   | Clase | Calculada (ver «Clase») |
   | Activo | Sigla en 14/600 y `nombre` en 14/400 secundario |
   | Sesgo | `sesgo`, como pastilla: ▲ ALCISTA, ▼ BAJISTA |
   | Fuerza | `fuerza` en texto |
   | Puntos | `puntuacion`, con signo |
   | Por qué | Una línea construida con `evidencias` y `estacionalidad` (ver «Traducciones») |
   | Datos | `cot_informe` y el número de `avisos`, con un punto ámbar si hay alguno |

   - Al pulsar una fila se abre su ficha.
   - Debajo de GC y SI van, con «↳», sus perpetuos de Hyperliquid (`tambien_como`): xyz:GOLD y xyz:SILVER. Dicen «Analizado con GC: comparte su sesgo» y no suman en la franja.
   - Encima de la tabla va el `orden` del backend.
   - Debajo, una sola línea: «La fuerza describe, no ordena. Backtest v12 (42 futuros, 2012–2026) a 8 semanas: exceso de +0,2 (débil), +6,3 (moderado) y +1,0 ± 4,8 (fuerte, 109 señales) puntos». Sale de `backtest → por_fuerza.*.8s` del periodo completo. Por periodos cambia mucho: «fuerte» da −2,1 en ajuste y +5,7 en validación, con pocas señales (59 y 50).
5. **Neutrales · 32, plegados debajo.** Nunca se mezclan con los que tienen sesgo. Se agrupan por `motivo_neutral`, traducido, y cada motivo se despliega por separado:

   | Motivo | Activos |
   |---|---|
   | Sin evidencia | 10 |
   | Sin COT y sin evidencia | 8 |
   | Índice sin valoración a favor | 5 |
   | Sin evidencia de COT | 2 |
   | Solo estacionalidad (no decide sola) | 2 |
   | Puntuación insuficiente | 1 |
   | Cruce con una pata neutral | 1 |
   | Cruce con las dos patas neutrales | 1 |
   | Sin COT, solo estacionalidad | 1 |
   | Sin COT, solo valoración | 1 |

   Al pie se nombran los cuatro perpetuos que también son neutrales por su futuro: xyz:SP500 (ES), xyz:EUR (EUR), xyz:JPY (JPY, al revés) y xyz:XYZ100 (NQ).

Ya no está en el inicio:
- el mapa de calor por grupo;
- el texto de celda que cambiaba de color;
- los KPI de backtest.

### 02 · Activos

El universo completo: las 54 filas de `escanear` y los 6 perpetuos de `tambien_como`, que suman 60. Se filtra por clase y por dirección. En la maqueta está activo el filtro HL, con 17 filas.

Columnas:
- Clase y Activo;
- Grupo;
- «Se analiza con»:
  - el futuro del CME en BTC y ETH;
  - el futuro en los perpetuos xyz;
  - su propia serie en los activos sin COT;
  - sus dos patas en los cruces (AUD y JPY; EUR y JPY);
- Ejecución, de `atlas activos → universo.activos[].ejecucion`;
- Sesgo de hoy.

Los 40 futuros FUT no tienen ejecución definida: se escribe «sin definir». BTC y ETH sí la tienen (`["hyperliquid"]`), porque el universo los lista con el mismo símbolo como perpetuos; por eso salen HL.

El motivo de un «sin datos» (por ejemplo, la estacionalidad de SOL) no viene en `escanear`: sale de `atlas sesgo X` o de la nota del universo.

### 03 · Ficha de activo

Es la mejor pantalla de la ronda 6: se ha mejorado sin rehacerla. La maqueta usa ZB.

- **Cabecera:**
  - clase, sigla y nombre;
  - pastilla de sesgo con la fuerza y los puntos al lado y al mismo tamaño;
  - avisos y fechas de los datos.
- **Por qué**, en dos o tres líneas y antes de cualquier gráfico. Sale de `evidencias_a_favor` y `factores`, traducido:
  - «COT bajista: commercials en extremo corto en 1A, 2A, 3A y MAX (9 estadísticas válidas)»;
  - «Estacionalidad bajista: 11 de 15 años, del 8 dic al 5 ene»;
  - «Valoración en rango: no vota».
- **Fichas de factor:**
  - COT, estacionalidad y valoración, con sus puntos;
  - perfil de índices, que en ZB sale como «No aplica».
- **Gráfico del índice COT**, con la etiqueta ámbar **«Pendiente de backend»**. ATLAS no exporta esa serie: la propuesta es `atlas cot ZB --semanas 52`, sin hacer. Los valores de la maqueta salen de la caché, así que este gráfico es la única excepción al principio 1 y lo dice. Las barras van en gris: blancas si están en extremo (≤ 20 o ≥ 80) y gris terciario si no. Nada de rojo ni verde, porque un extremo no es una dirección: depende de la lectura del grupo.
- **COT por grupo:** neto, cambio, índice 1A y lectura (traducida, ver «Traducciones»).
- **Casos COT:** las 15 filas de `cot.casos`. Las 6 que no cuentan van atenuadas, con su motivo traducido.
- **Estacionalidad:**
  - históricos de 5, 10 y 15 años como barras partidas;
  - robustez de −6, −3, +3 y +6 días.
- **Valoración:** rieles de −100 a +100.
- **Últimas 13 semanas** (`atlas sesgo ZB --fecha`), con celdas del color de la dirección y la de hoy con borde blanco.

**Ficha de cruce (03b, AUDJPY):**
- la clase CRZ;
- el «por qué» («Cruce con una pata neutral: el futuro AUD es alcista y el futuro JPY, neutral. Un cruce solo tiene sesgo si sus dos patas van en direcciones contrarias»);
- las dos patas, con su sesgo y sus avisos literales;
- la ejecución (CFD), de `clasificacion.ejecucion`: `atlas sesgo` sí la trae;
- la nota del universo.

Cruces y Sin COT ya no tienen pantalla propia: son filtros de clase y su detalle va en la ficha.

### 04 · Historial (solo cambios)

Ya no hay cuadrícula de activo × fecha. Solo salen los **cambios de sesgo entre dos cortes**, agrupados por fecha, la más reciente arriba.

Cada línea lleva:
- la clase;
- el activo;
- el cambio en pastillas (`NEUTRAL → ALCISTA`);
- la **causa en una frase**: qué campos del resumen de `escanear` cambiaron (`cot`, `estacionalidad`, `valoracion`), traducidos y en ese orden. Reglas para escribirla:
  - si cambian varios, van todos («COT, estacionalidad y valoración cambian», como RB el 24 nov);
  - un cambio de estado sin cambio de dirección también es causa («la estacionalidad en contra pasa de válida a frágil», como HO el 24 nov);
  - en los cruces, qué pata cambió. La pata solo viene como texto en `evidencias` («Pata base AUD: …»), así que se lee de ahí.

Por defecto ocupa una pantalla de alto:
- el 8 dic va desplegado, con 10 cambios;
- el 1 dic (11), el 24 nov (9) y el 17 nov (8) van plegados;
- «Ver más» abre las 8 semanas anteriores (59 cambios).

Es una **propuesta**: no hay comando de historial. Son cortes recalculados con `atlas escanear --fecha`, no escaneos guardados en su día. La pantalla lo dice en una línea.

Recuento de cambios por semana:

| Semana | 22 sep | 29 sep | 6 oct | 13 oct | 20 oct | 27 oct | 3 nov | 10 nov | 17 nov | 24 nov | 1 dic | 8 dic |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Cambios | 6 | 10 | 9 | 4 | 7 | 8 | 6 | 9 | 8 | 9 | 11 | 10 |

### 05 · Avanzado

Se abre desde el menú ⚙ de la barra. Tiene un menú lateral con cuatro apartados:
- **Backtest:** exceso ± error típico, ajuste frente a validación, por grupo, por fuerza y las advertencias literales;
- **Variantes:** las dos, apagadas;
- **Reglas:** versión, huella, catálogo e historial de 11 versiones;
- **Estado de datos:** COT, precios y universo.

El contenido es el de la ronda 6, sin retoques. Lo único que cambia es el color: el verde ya no marca «al día» (el verde solo significa alcista).

### 06 · Sistema de diseño

Reúne:
- la paleta;
- la tabla de contraste, calculada en la propia página con la fórmula WCAG;
- las clases y las pastillas de sesgo;
- la tipografía;
- los cuatro estados (con datos, sin datos, cargando, error);
- el menú Avanzado abierto;
- las animaciones.

## Clase

Una sola etiqueta de clase por fila, por este orden de prioridad:

1. **HL · Hyperliquid:** símbolo `xyz:*`, o `ejecucion` incluye `hyperliquid`. Entran BTC, ETH, SOL, XRP, BNB, DOGE, ADA, TRX, HYPE, AAPL y xyz:TSLA. Si se analiza con un futuro, la fila lo dice («analizado con el futuro BTC del CME», «analizado con GC»).
2. **CRZ · Cruce:** `modo = cruce` (AUDJPY y EURJPY).
3. **S/COT · Sin COT:** `modo = sin_cot` y no Hyperliquid. Hoy solo GER40. Significa «menos evidencia».
4. **FUT · Futuros:** el resto de los 42 futuros del catálogo (40).

Los perpetuos que se analizan con un futuro (xyz:GOLD, xyz:SILVER, xyz:SP500, xyz:EUR, xyz:JPY, xyz:XYZ100) no son filas del escaneo: salen de `tambien_como` y `tambien_como_invertido`. Se enseñan como filas HL aparte que comparten el sesgo de su futuro, al revés en xyz:JPY. Su futuro sigue siendo FUT.

| Clase | Color | Pastilla | Forma |
|---|---|---|---|
| FUT | `#60A5FA` sobre `#1E2A3A` | «FUT» | Rectangular |
| HL | `#E879F9` sobre `#34223A` | «◆ HL» | Esquinas cortadas y rombo. Es la más llamativa a propósito |
| CRZ | `#22D3EE` sobre `#153139` | «× CRZ» | Redonda, con aspa |
| S/COT | `#C9B79C` sobre `#2F2C2B` | «S/COT» | Borde discontinuo |

La clase no usa verde ni rojo, que son del sesgo. Sale como pastilla pequeña en cada fila, en los filtros y en la ficha.

**Decisiones de Dan:**
- **La clase de BTC y ETH.** Son futuros del CME con COT y, con el mismo símbolo, perpetuos de Hyperliquid. Con la regla salen HL.
- **Los futuros con perpetuo HL.** GC, SI, ES, EUR, JPY y NQ se quedan FUT y sus perpetuos van en fila aparte. Falta confirmar que es lo que Dan quiere.
- **El nombre de la clase HL.** Es un sitio de ejecución, y la clase más llamativa: roza el principio «independiente del bróker». Además mezcla dos activos con COT (BTC, ETH) con nueve sin COT. Alternativa: llamarla «Perpetuo» y dejar el bróker solo en la columna Ejecución.
- **Si `escanear` debe traer `ejecucion`.** Hoy no la trae: la clase se calcula cruzando con `atlas activos` (`atlas sesgo` sí la trae, en `clasificacion.ejecucion`).
  - El cambio mínimo propuesto es un campo por fila de `escanear`: `"ejecucion": ["hyperliquid"] | ["cfd"] | null`. Sería `null` en los 40 futuros FUT, que no tienen ese dato, y `["hyperliquid"]` en BTC y ETH.
  - No toca `reglas_sesgo.yaml` ni ningún sesgo.
  - No se ha hecho.

## Traducciones

La interfaz no enseña códigos del backend.

**Motivo neutral** (`motivo_neutral`):

| Código | Texto |
|---|---|
| `sin_evidencia` | Sin evidencia |
| `sin_evidencia_cot` | Sin evidencia de COT |
| `sin_ancla` | Sin factor ancla |
| `sin_cot_sin_evidencia` | Sin COT y sin evidencia |
| `sin_cot_solo_estacionalidad` | Sin COT, solo estacionalidad |
| `sin_cot_solo_valoracion` | Sin COT, solo valoración |
| `sin_cot_estacionalidad_y_valoracion_se_contradicen` | Sin COT, factores en contra |
| `indices_sin_valoracion_a_favor` | Índice sin valoración a favor |
| `indices_sin_dato_de_valoracion` | Índice sin dato de valoración |
| `la_estacionalidad_nunca_decide_sola` | Solo estacionalidad (no decide sola) |
| `puntuacion_insuficiente` | Puntuación insuficiente |
| `cot_y_valoracion_se_contradicen` | COT y valoración en contra |
| `cruce_una_pata_neutral` | Cruce con una pata neutral |
| `cruce_las_dos_patas_neutrales` | Cruce con las dos patas neutrales |
| `cruce_pata_sin_datos` | Cruce con una pata sin datos |
| `cruce_las_dos_patas_en_la_misma_direccion` | Cruce con las dos patas en la misma dirección |
| `el_metodo_no_vende_indices_en_corto` | Índice: el método no vende en corto |
| `sesgo_bajista_desactivado` | Bajista desactivado en las reglas |
| `bajista_exige_mas_evidencia` | Bajista: falta evidencia |
| `pendiente_de_confirmar` | Pendiente de confirmar (ámbar) |

Los cinco últimos no salen el 8 dic, pero sí en el historial (los dos primeros: AUDJPY el 22 y el 29 sep; NIY y NQ el 6 oct) o los puede dar el código (`sesgo.py`, `cli.py`).

**Estacionalidad** (`estacionalidad`, «dirección / estado»):

| Código | Texto |
|---|---|
| `valida` | válida |
| `fragil` | frágil (no vota) |
| `anulada` | anulada (no vota) |
| `contradictoria` | contradictoria (no vota) |
| `neutral` | sin patrón |
| `sin_ajuste_de_roll` | sin ajuste de roll (no vota, ámbar) |
| `sin_datos` | sin datos (ámbar) |
| `-` (dirección) | sin dirección |
| `-` (sin «/», en los cruces) | «—»: se mira en las patas |

**COT** (`cot`; en la fila es `direccion` o, si no hay, `estado`):

| Código | Texto |
|---|---|
| `alcista`, `bajista` | alcista, bajista |
| `sin_evidencia_valida` | sin evidencia válida |
| `sin_extremo` | sin extremo |
| `conflicto` | en conflicto |
| `no_aplica` | no aplica |
| `ver_patas` | ver patas |
| `sin_datos` | sin datos (ámbar), con su motivo en la ficha: `cot_no_descargado` «COT no descargado», `sin_informes_publicados` «sin informes publicados», `sin_precios_para_medir_casos` «sin precios para medir los casos», `cierres_atrasados` «cierres atrasados» |

**Lectura de cada grupo COT** (`lectura`, en la ficha):

| Código | Texto |
|---|---|
| `a_favor` | A favor (se lee en su dirección) |
| `contraria` | Contraria (se lee al revés) |
| `ninguna` | No se usa |

El extremo se escribe «extremo largo» o «extremo corto»; los horizontes, «4 semanas», «8 semanas» y «3 meses»; las ventanas (6M, 1A, 2A, 3A, MAX) se dejan como están.

**Valoración** (`valoracion`):

| Código | Texto |
|---|---|
| `en_rango` | en rango |
| `infravalorado` | infravalorado |
| `sobrevalorado` | sobrevalorado |
| `conflicto` | en conflicto (no vota) |
| `sin_datos` | sin datos (ámbar) |
| `-` | «—» (cruces: se mira en las patas) |

`conflicto` sale en el historial (CAD el 6 oct, ZN el 27 oct, GER40 el 24 nov).

**Casos COT** (`cot.casos[].motivo`). Puede traer varios códigos separados por comas (en ZB: `acierto_menor_de_60,movimiento_medio_en_contra`): se traducen uno a uno y se unen con « · ».

| Código | Texto |
|---|---|
| `acierto_menor_de_N` | acierto < N % |
| `menos_de_N_casos` | menos de N casos |
| `movimiento_medio_en_contra` | movimiento medio en contra |
| `sin_casos` | sin casos |
| `inicio_incierto` | inicio de la señal incierto |
| `sin_commercials` | sin commercials |

`caducada` no es un motivo: es un campo aparte (`true` si el horizonte ya pasó desde que nació la señal). Se escribe «caducada» al lado del motivo. En ZB, el caso 6M a 4 semanas.

**«Por qué» en la tabla de inicio.** Es una línea:
- Parte de COT, construida con las `evidencias` que empiezan por «COT»:
  - un solo grupo: «COT: commercials en extremo corto»;
  - dos grupos: «COT: commercials y minoristas en extremo». La pastilla da la dirección del sesgo, no el extremo de cada grupo: ese detalle (largo o corto, y la lectura) va en la ficha.
- Después, separados por «·»:
  - «estacionalidad N/M años» si la estacionalidad vota a favor del sesgo, y «estacionalidad en contra N/M años» si vota en contra. N y M salen de la evidencia «Estacionalidad X: N de M años» (en la ficha, de `anios_a_favor` y `anios_total`). El 8 dic todas las que votan van a favor; en cortes anteriores no (SB el 15 sep, ZM el 29 sep, MXN el 27 oct, HO y RB el 10 nov, NG el 1 dic);
  - «infravalorado» o «sobrevalorado» si vota la valoración;
  - «estacionalidad frágil / anulada / contradictoria» si hay estacionalidad pero no vota.

Las líneas más largas (por ejemplo, HO) pasan a dos renglones dentro de la fila de 48 px. En los neutrales, el «por qué» es el motivo traducido.

## Paleta (fija)

Los valores son de NEO. No se cambian sin recalcular el contraste. No hay color de acento: el violeta de la ronda 6 sale.

| Rol | Hex | Contraste sobre fondo / tarjeta |
|---|---|---|
| Fondo | `#0A0A0C` | — |
| Tarjeta | `#121216` | — |
| Elevada (cabeceras, campos, pestaña activa) | `#1B1B21` | — |
| Hover / fila seleccionada | `#25252D` | — |
| Filete | `#32323C` | 1,56 / 1,47 (separa; no es texto) |
| Texto | `#F5F5F7` | 18,17 / 17,16 |
| Texto secundario | `#B4B4BE` | 9,62 / 9,09 |
| Texto terciario (solo notas, nunca cifras) | `#9494A0` | 6,60 / 6,23 |
| ALCISTA (pastilla `#1B3327`) | `#4ADE80` | — / 10,72; sobre su pastilla 7,78 |
| BAJISTA (pastilla `#382326`) | `#FF7A7A` | — / 7,40; sobre su pastilla 5,79 |
| NEUTRAL (contorno y texto, sin relleno) | `#A8A8B3` | — / 7,93 |
| FUT (pastilla `#1E2A3A`) | `#60A5FA` | — / 7,35; sobre su pastilla 5,71 |
| HL (pastilla `#34223A`) | `#E879F9` | — / 7,59; sobre su pastilla 5,94 |
| CRZ (pastilla `#153139`) | `#22D3EE` | — / 10,34; sobre su pastilla 7,59 |
| S/COT (pastilla `#2F2C2B`, borde discontinuo) | `#C9B79C` | — / 9,55; sobre su pastilla 7,08 |
| Aviso / sin datos (pastilla `#372E18`) | `#FBBF24` | 11,85 / 11,19 |

El contraste está calculado con la fórmula WCAG 2.x, (L1 + 0,05) / (L2 + 0,05). Se ha hecho dos veces: en la página 06 de la maqueta y en un script aparte. Coincide con los valores de NEO. Todas las cifras de la tabla pasan, menos el filete:
- texto: 4,5:1 o más;
- contornos, barras y puntos que llevan información: 3:1 o más.

El filete (1,56 y 1,47) no llega a 3:1 y se acepta: solo separa capas, no lleva información. Nada se distingue únicamente por él.

Las pastillas son el color al 16 % sobre la tarjeta. La de aviso (`#372E18`) no venía en la tabla de NEO: se ha calculado igual, y el ámbar sobre ella da 8,03:1.

Reglas:
- **Un color = un significado:**
  - verde y rojo, dirección;
  - azul, magenta, cian y arena, clase;
  - ámbar, aviso o sin datos.
  
  Ningún otro uso. Por eso el estado «Al día» va con punto blanco y no verde.
- **Rojo y verde nunca van solos:** las pastillas llevan palabra y signo (▲ ALCISTA, ▼ BAJISTA, — NEUTRAL). Donde no hay pastilla, el color va con su texto al lado: la barra partida con «N de M años bajan», cada celda de las 13 semanas con la puntuación con signo, y la barra de fila con la pastilla de la misma fila.
- **El color de la fila solo expresa dirección,** con una barra de 3 px a la izquierda. El fondo de la fila no cambia, salvo en hover.
- **Las capas se separan por filete, no por tono:** entre capas contiguas el contraste es de 1,06 a 1,13:1 (fondo y elevada, 1,15; fondo y hover, 1,30).

## Tipografía y espaciado

- **Inter**, con números tabulares en las cifras, que van alineadas a la derecha.

| Uso | Tamaño / peso |
|---|---|
| Título de pantalla | 24 / 700 |
| Título de apartado (Avanzado) | 20 / 700 |
| Sección | 18 / 600 |
| Título de tarjeta | 16 / 600 |
| Sigla de activo | 14 / 600 |
| Filas, cifras, nombres y texto | 14 / 400–600 |
| Cabeceras de columna y etiquetas | 12 / 600, en mayúsculas con +0,05 em |

- Nada por debajo de 12 px. Cifras y filas a 14 px.
- Filas de tabla de 48 px. Base de 4 px; espacios de 4, 8, 12, 16, 24 y 32.
- Ventana de 1440 con el contenido en 1200 y márgenes de 120. Tarjetas y tablas con radio de 12 y filete de 1 px.

## Componentes

| Componente | Datos | Notas |
|---|---|---|
| Barra superior | `estado.al_dia`, `estado.cot.ultimo_disponible` | 56 px. Logo y «ATLAS», tres entradas y ⚙ Avanzado |
| Pastilla de clase | clase calculada | 22 px, 12/700 en su color, con forma propia |
| Pastilla de sesgo | `sesgo` | 28 px, 14/600. Alcista y bajista con relleno al 16 %; neutral solo con contorno |
| Barra de fila | `sesgo` | 3 px a la izquierda, color de la dirección |
| Ficha de factor | `factores.*` | Puntos en 24/700, dirección en pastilla pequeña. Si no aplica, borde discontinuo |
| Riel de valoración | `componentes.X.valor` | −100…+100 y punto del valor |
| Barra partida | `historicos.N` | Verde (suben) y rojo (bajan), proporcionales |
| Fila de caso COT | `cot.casos[]` | Atenuada si `cuenta` es falso, con el motivo traducido |
| Gráfico COT | serie del índice (pendiente de backend) | Barras en blanco si ≤ 20 o ≥ 80 (extremo) y en gris terciario si no; sin rojo ni verde. Etiqueta ámbar «Pendiente de backend» |
| Línea de 13 semanas | `sesgo --fecha` | Celda con el color de la dirección; la de hoy con borde blanco |
| Motivo neutral plegado | `motivo_neutral` | Botón con ▸, el texto y el recuento |

**Estados:**
- **Con datos.**
- **Sin datos:** pastilla ámbar con el motivo. En la maqueta, la estacionalidad de SOL: Yahoo solo tiene datos desde 2020-04.
- **Cargando:** esqueleto con la forma final, sin spinner.
- **Error:** el texto de `escanear → errores[activo]`, recortado a 200 caracteres, en ámbar. El 8-dic no hubo errores: la maqueta solo enseña el formato.
- **Desactualizado:** el punto de la barra pasa a ámbar, con el texto de `accion`.

## Animaciones

Son rápidas y nunca decorativas. Con «reducir movimiento», todas pasan a 0 ms.

| Qué | Duración | Curva |
|---|---|---|
| Cambio de pantalla (fundido + 8 px) | 180 ms | `cubic-bezier(0.2, 0, 0, 1)` |
| Hover de fila | 80 ms | `linear` |
| Desplegar un motivo neutral o una fecha del historial | 200 ms | `cubic-bezier(0.2, 0, 0, 1)` |
| Cambio de sesgo tras un escaneo nuevo (pulso de la barra de la fila) | 600 ms, una vez | `cubic-bezier(0.3, 0, 0.2, 1)` |
| Dibujo del gráfico COT | 320 ms | `cubic-bezier(0.4, 0, 0.2, 1)` |
| Cruz del cursor en gráficos | sin animación | — |

Desaparece la entrada escalonada del mapa de calor, porque ya no hay mapa.

## Tecnología

Versiones comprobadas el 8-dic-2026 en crates.io, npm y `static.rust-lang.org`:

| Pieza | Versión |
|---|---|
| Rust estable | 1.100.1, edición 2024 (fijada en `rust-toolchain.toml`) |
| Tauri | 2.13.0 (`@tauri-apps/api` y `@tauri-apps/cli` 2.13.0; `tauri-plugin-shell` 2.6.0) |
| egui / eframe | 0.38.0 (`egui_plot` 0.39.0) |
| iced | 0.14.0 |
| Slint | 1.19.1 |
| GPUI | 0.2.2 |
| wgpu | 31.0.1 |
| Svelte | 5.60.2 |
| Vite | 8.4.2 |
| TypeScript | 7.0.2 |
| uPlot | 1.6.32 |
| Lightweight Charts | 5.3.0 |
| ECharts | 6.1.0 |

### Opciones

| | Tauri 2 + Svelte 5 + uPlot | egui (eframe) | iced | Slint | GPUI |
|---|---|---|---|---|---|
| Fluidez | Alta. El WebView pinta con GPU y uPlot dibuja series de miles de puntos en milisegundos sobre canvas | Muy alta: modo inmediato sobre wgpu | Alta (wgpu) | Alta | Muy alta (la usa Zed) |
| Calidad visual | La mejor: tipografía, filetes y transparencias como en la maqueta | Correcta, con aspecto de herramienta. Cuesta mucho llegar a la maqueta | Buena, con estilos limitados | Buena, con su propio lenguaje de estilos | Muy buena, pero hay que construirlo todo |
| Gráficos | uPlot (series), ECharts si hace falta algo más | `egui_plot`: suficiente pero básico | Pocos: hay que dibujarlos | Hay que dibujarlos | Hay que dibujarlos |
| Animaciones | CSS y Svelte (transiciones nativas) | A mano, fotograma a fotograma | Limitadas | Buenas, declarativas | A mano |
| Desarrollo | Rápido; componentes reutilizables | Rápido para herramientas, lento para pulir | Medio | Medio | Lento: API sin estabilizar y poca documentación |
| Mantenimiento | Tauri 2 es estable desde 2024 | Una versión 0.x cada pocos meses, con cambios de API | 0.x, con cambios de API | 1.x estable | 0.x, con cambios de API |
| Portabilidad | Windows, macOS y Linux con el mismo código | Las tres | Las tres | Las tres y embebido | Por comprobar fuera de macOS y Linux antes de elegirla |

**Recomendación: Tauri 2 + Svelte 5 + TypeScript, con uPlot para las series.**
- Es la única opción que llega a la maqueta sin dibujar a mano cada componente.
- Con estos volúmenes de datos, la fluidez sobra: como máximo 1.946 informes COT por activo en la caché actual y 54 activos por escaneo.
- **No hace falta una capa WebGPU para los gráficos** con estos volúmenes. Si una medición dice lo contrario (menos de 60 fps en un gráfico real), se cambia ese gráfico concreto por uno en WebGL o WebGPU, sin tocar el resto.
- Según el principio de no usar HTML plano, la interfaz va en componentes Svelte tipados, con el núcleo en Rust.

### Conexión con el backend Python

**Recomendada: proceso local por comando.**

1. El núcleo Rust de Tauri lanza el CLI con `tauri-plugin-shell`: `atlas escanear`, `atlas sesgo X`, `atlas estado`... Puede ser el ejecutable del entorno virtual o uno empaquetado como *sidecar*.
2. Lee la salida JSON (stdout) y el código de salida (0/1).
3. La convierte en tipos con `serde`, con los mismos nombres de campo que el JSON, y se la pasa a la interfaz.

**Por qué esta forma:**
- No hace falta servidor, puerto ni API nueva.
- El CLI ya devuelve JSON y ya es el contrato.
- Si el backend cambia un campo, falla la conversión de tipos y no la pantalla en silencio.

**Comandos largos** (`actualizar`, `probar`): se lanzan en segundo plano, con un indicador sin porcentaje (el CLI no da progreso) y la opción de cancelar.

**Caché:** la interfaz guarda la última salida de cada comando en su carpeta de datos, para abrir al instante y refrescar después. De esa misma caché saldría el historial (pantalla 04), que es una propuesta.

**Alternativas descartadas por ahora:**
- **Una API HTTP local (FastAPI):** añade un servidor que arrancar y vigilar, y no aporta nada mientras los comandos tarden segundos.
- **Leer los JSON de `docs/resultados/`:** son fotos para informes, no datos vivos. Solo valen para la pantalla de backtest.

**El backend no se reescribe en Rust.** Solo se planteará si una medición lo pide: por ejemplo, si `atlas escanear` tardara demasiado para usarlo de forma interactiva.
