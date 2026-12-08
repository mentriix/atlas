# ATLAS: diseño de la interfaz

Estado: **diseño para aprobar.** No hay código de interfaz y el backend no cambia.

La maqueta está en Paper, archivo «ATLAS — Terminal de sesgo»: https://app.paper.design/file/01M9AXY3JPY06SPQRGKXPYQ3CR, página **«ATLAS»**. Son seis pantallas de 1440 de ancho, solo con lo que verá la aplicación, sin notas ni textos explicativos. Usan los datos reales del 8-dic-2026 y las reglas `2026-12-08-v12`.

La página «Archivo · ronda 6» guarda las pantallas anteriores.

Este documento es la referencia de la maqueta: de dónde sale cada cifra, cómo se traduce cada código y qué estilo se usa. Nada de esto va dentro de la aplicación.

## Principios (no cambian)

1. **Cada cifra sale de un campo real del JSON** de un comando `atlas`. Si un dato no sale de un campo, no está en la pantalla. La interfaz solo traduce y da formato: textos, fechas y colores.
2. **Paso 1, nada más.** Ni zonas, ni entradas, ni stop, ni objetivos.
3. **Separado por dónde se opera, sin comparar.** Futuros, Hyperliquid y CFD van en pantallas distintas porque así lo pide Dan. No hay selector ni comparación de brókeres.
4. **La fuerza no es un ranking.** Se escribe en texto («Débil», «Moderado», «Fuerte»), nunca como barras, estrellas ni orden.
5. **El orden es el del backend** (`escanear.orden`): dentro de cada grupo, primero los que tienen sesgo y después los neutrales. No hay orden por fuerza ni por puntos.
6. **«Sin datos» se ve,** en ámbar y con su motivo. Nunca se oculta ni se pone a cero.
7. **Sin relleno.** Ni subtítulos que expliquen la pantalla, ni notas al pie, ni textos de ayuda. El detalle de cada activo está en su ficha.

## Pantallas

Barra superior, igual en todas:
- a la izquierda, el logo y «ATLAS»;
- las pestañas **Futuros · Hyperliquid · CFD · Historial**, con la activa en violeta;
- a la derecha:
  - el punto de estado «Al día» (`estado.al_dia`); en ámbar, con el texto de `accion`, si no lo está;
  - el último COT (`estado.cot.ultimo_disponible`);
  - el botón ⚙ de Avanzado.

### 1 · Futuros (inicio)

Los 40 futuros del catálogo que no tienen otra ejecución (`atlas escanear`).

1. Título y, a la derecha, «COT 1 dic · precios 7 dic» (`cot_informe`, `precio_hasta`).
2. Tres tarjetas de recuento: alcistas 14, bajistas 7 y neutrales 19 (`activos[].sesgo`).
3. Filtro de dirección (Todos 40 · Alcistas 14 · Bajistas 7 · Neutrales 19) y buscador.
4. Seis secciones por grupo (`activos[].grupo`) en dos columnas:
   - izquierda: Divisas (9), Energía (5) y Metales (5);
   - derecha: Agrícolas (13), Índices (5) y Bonos (3).

   Cada sección lleva su recuento a la derecha (▲ alcistas, ▼ bajistas, — neutrales) y una tabla de cuatro columnas:

   | Columna | Campo |
   |---|---|
   | Activo | `activo` en negrita y `nombre` en gris |
   | Sesgo | `sesgo`, en pastilla: ▲ Alcista, ▼ Bajista o Neutral |
   | Fuerza | `fuerza` («—» si es neutral) |
   | Puntos | `puntuacion`, con signo |

Al pulsar una fila se abre su ficha.

### 2 · Hyperliquid

Lo que se opera en Hyperliquid: 11 filas de `escanear` con `ejecucion` en Hyperliquid y los 6 perpetuos que se analizan con un futuro (`tambien_como`, `tambien_como_invertido`). Total 17: 3 alcistas, 0 bajistas y 14 neutrales.

Mismas tarjetas, filtro y tabla que Futuros, en tres secciones:
- **Cripto (9):** BTC, ETH, SOL, XRP, BNB, DOGE, ADA, TRX y HYPE. En BTC y ETH el nombre lleva «· CME» porque se analizan con el futuro del CME y su COT.
- **Materias primas, índices y divisas (6):** xyz:GOLD, xyz:SILVER, xyz:SP500, xyz:EUR, xyz:JPY y xyz:XYZ100. El nombre lleva el futuro con el que se analiza («Oro · GC»; «Yen · JPY inverso», porque cotiza USDJPY). Comparten el sesgo de ese futuro.
- **Acciones (2):** AAPL y xyz:TSLA.

### 3 · CFD

Lo que se opera por CFD: 3 filas, las tres neutrales.
- **Cruces:** AUDJPY y EURJPY, con dos columnas para las patas (base y cotizada), cada una con su sesgo. AUDJPY: AUD alcista y JPY neutral. EURJPY: las dos neutrales.
- **Índices:** GER40 (DAX), sin COT.

### 4 · Ficha de activo (ejemplo: ZB)

`atlas sesgo ZB`.
- **Cabecera:** mercado y grupo, sigla y nombre; a la derecha, sesgo, fuerza y puntos.
- **Por qué:** una fila por factor con su detalle y sus puntos (`factores`, `evidencias_a_favor`):
  - COT −2: commercials en extremo corto en 1A, 2A, 3A y MAX · 9 estadísticas válidas;
  - Estacionalidad −1: bajista 11 de 15 años · del 8 dic al 5 ene;
  - Valoración 0: en rango.
- **COT por grupo:** neto, cambio, índice 1A y lectura (traducida).
- **Casos COT:** matriz de ventana (6M, 1A, 2A, 3A, MAX) por horizonte (4 semanas, 8 semanas, 3 meses). Cada celda lleva el acierto y el número de casos. Las que cuentan van resaltadas; las que no, atenuadas. Arriba, «9 de 15 cuentan».
- **Estacionalidad:** 5, 10 y 15 años en barras partidas (verde, años que suben; rojo, años que bajan), con «N de M bajan» al lado.
- **Valoración:** un riel de −100 a +100 por referencia, con su valor.
- **Últimas 13 semanas** (`atlas sesgo ZB --fecha`): una celda por semana con la puntuación; la de hoy con borde blanco.

El gráfico del índice COT sale de la ficha hasta que ATLAS exporte esa serie (`atlas cot ZB --semanas 52`, propuesto y sin hacer).

### 5 · Historial

Solo los cambios de sesgo entre un corte semanal y el anterior (`atlas escanear --fecha`), del más reciente al más antiguo.
- Cada semana es una tarjeta con su fecha y el número de cambios.
- Cada fila: sigla y mercado (Futuros, Hyperliquid o CFD), el cambio en pastillas (Neutral → ▲ Alcista) y la causa.
- Desplegadas, las dos últimas semanas (8 dic, 10 cambios; 1 dic, 11). Plegadas debajo, 24 nov (9), 17 nov (8), 10 nov (9) y 3 nov (6). Al final, «Ver más semanas».

La causa dice qué campos del resumen cambiaron (`cot`, `estacionalidad`, `valoracion`), traducidos y en ese orden:
- si cambian varios, van todos;
- un cambio de estado sin cambio de dirección también es causa («estacionalidad alcista válida → alcista frágil»);
- en los cruces, qué pata cambió. La pata solo viene como texto en `evidencias` («Pata base AUD: …»).

No hay comando de historial: son cortes recalculados con `atlas escanear --fecha`, no escaneos guardados en su día.

Recuento de cambios por semana:

| Semana | 22 sep | 29 sep | 6 oct | 13 oct | 20 oct | 27 oct | 3 nov | 10 nov | 17 nov | 24 nov | 1 dic | 8 dic |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Cambios | 6 | 10 | 9 | 4 | 7 | 8 | 6 | 9 | 8 | 9 | 11 | 10 |

### 6 · Avanzado

Se abre con ⚙. Cuatro apartados: **Backtest**, Variantes, Reglas y Datos. La maqueta enseña Backtest:
- dos tarjetas: exceso a 8 semanas en ajuste (+2,2; 2012–2019, 1418 señales) y en validación (+1,9; 2020–2026, 1246 señales);
- tabla por fuerza: débil +0,2 ± 1,2 (1742), moderado +6,3 ± 1,7 (813), fuerte +1,0 ± 4,8 (109);
- tabla por grupo, con el número de señales en ámbar si son menos de 100 (Índices 30, Cripto 29).

Sale de `docs/resultados/backtest_v12_periodos.json` (`por_fuerza`, `por_grupo`, `periodos`). Variantes, Reglas y Datos tienen el contenido de la ronda 6 sin cambios.

## Mercado de cada activo

Cada fila va a una sola pantalla, por este orden:

1. **Hyperliquid:** símbolo `xyz:*`, o `ejecucion` incluye `hyperliquid` (`atlas activos → universo.activos[].ejecucion`). Entran BTC, ETH, SOL, XRP, BNB, DOGE, ADA, TRX, HYPE, AAPL y xyz:TSLA, más los 6 perpetuos de `tambien_como`.
2. **CFD:** `modo = cruce` (AUDJPY, EURJPY) o `ejecucion = ["cfd"]` sin COT (GER40).
3. **Futuros:** el resto (40).

Nombres en pantalla: se quita lo que ya dice la sección. «Bitcoin (CME)» pasa a «Bitcoin · CME»; «Oro (perpetuo XYZ en Hyperliquid)» a «Oro · GC»; «DAX (índice alemán, sin futuro con COT en el catálogo)» a «DAX»; «Hyperliquid (token HYPE)» a «Hyperliquid»; los cruces pierden «(cruce)».

**Decisiones de Dan:**
- **BTC y ETH** son futuros del CME con COT y, con el mismo símbolo, perpetuos de Hyperliquid. Con la regla van a Hyperliquid. ¿Se quedan ahí?
- **GC, SI, ES, EUR, JPY y NQ** están en Futuros, y sus perpetuos en Hyperliquid, con el sesgo del futuro. ¿Es lo que quiere?
- **Si `escanear` debe traer `ejecucion`.** Hoy no la trae: el mercado se calcula cruzando con `atlas activos` (`atlas sesgo` sí la trae, en `clasificacion.ejecucion`).
  - El cambio mínimo propuesto es un campo por fila de `escanear`: `"ejecucion": ["hyperliquid"] | ["cfd"] | null`. Sería `null` en los 40 futuros y `["hyperliquid"]` en BTC y ETH.
  - No toca `reglas_sesgo.yaml` ni ningún sesgo.
  - No se ha hecho.

El motivo de un «sin datos» (por ejemplo, la estacionalidad de SOL) no viene en `escanear`: sale de `atlas sesgo X` o de la nota del universo, y se ve en la ficha.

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

## Paleta

Negro neutro con violeta solo para la interacción (la paleta de la ronda 6, que es la que gusta a Dan). La paleta de NEO del primer rediseño del 8-dic se descartó.

| Rol | Hex | Contraste sobre fondo / tarjeta / elevada |
|---|---|---|
| Fondo | `#09090B` | — |
| Tarjeta | `#111113` | — |
| Elevada (barra de filtros, cabeceras de tabla, buscador) | `#18181B` | — |
| Filete | `#232329` | separa; no lleva información |
| Filete suave (entre filas) | `#1B1B20` | — |
| Texto | `#F4F4F5` | 18,10 / 17,16 / 16,12 |
| Texto secundario | `#A1A1AA` | 7,76 / 7,36 / 6,91 |
| Texto terciario (cabeceras, neutrales) | `#8A8A93` | 5,81 / 5,51 / 5,18 |
| Violeta (pestaña activa, logo) | `#7050F5` | blanco sobre violeta 5,05 |
| Alcista (pastilla `#13291D`) | `#4ADE80` | 11,42 / 10,82 / 10,17; sobre su pastilla 8,84 |
| Bajista (pastilla `#2D1719`) | `#F87171` | 7,19 / 6,82 / 6,40; sobre su pastilla 6,08 |
| Neutral (pastilla `#1E1E23`) | texto `#A1A1AA` | 6,48 |
| Aviso, sin datos | `#FBBF24` | 11,92 / 11,30 / 10,61 |

Contraste calculado con la fórmula WCAG 2.x, (L1 + 0,05) / (L2 + 0,05). Todo el texto pasa de 4,5:1.

Reglas:
- **El violeta nunca es un dato.** Solo marca la pestaña activa y el logo.
- **Verde y rojo solo son dirección,** y nunca van solos: las pastillas llevan ▲ o ▼ y la palabra; las barras partidas, «N de M bajan»; las celdas de 13 semanas, la puntuación con signo. El punto verde de «Al día» es la única excepción y lleva su texto.
- **Ámbar:** sin datos, desactualizado y pocas señales.

## Tipografía y espaciado

**Inter**, con números tabulares en las cifras, que van alineadas a la derecha.

| Uso | Tamaño / peso |
|---|---|
| Cifra de recuento | 32 / 700 |
| Título de pantalla | 28 / 700 |
| Sigla en la ficha | 32 / 700 |
| Título de sección | 18 / 600 |
| Texto, filas y cifras | 14 / 400–600 |
| Cabeceras de columna, recuentos de filtro | 13 / 500 |

- Nada por debajo de 13 px.
- Ventana de 1440, contenido en 1200 con márgenes de 120. Barra superior de 64.
- Espacios: 32 entre bloques, 16 entre tarjetas, 24 de relleno lateral.
- Tarjetas con radio de 16 y filete de 1 px. Tablas: cabecera de 40–44 px sobre la elevada, filas de 52–56 px con filete suave.
- Secciones de lista en dos columnas iguales.

## Componentes

| Componente | Datos | Forma |
|---|---|---|
| Barra superior | `estado.al_dia`, `estado.cot.ultimo_disponible` | 64 px. Logo, cuatro pestañas (activa en violeta), estado, COT y ⚙ |
| Tarjeta de recuento | `activos[].sesgo` | Etiqueta 14 y cifra 32 en el color de la dirección |
| Filtro de dirección | recuentos | Segmentos con el número al lado; el activo, más claro |
| Sección de grupo | `activos[].grupo` | Título 18, recuento ▲ ▼ — a la derecha, tabla de cuatro columnas |
| Pastilla de sesgo | `sesgo` | 26 px, redonda; 32 px en la ficha |
| Fila de factor | `factores.*` | Nombre, detalle y puntos |
| Matriz de casos COT | `cot.casos[]` | 5 × 3 celdas; acierto y casos; atenuada si `cuenta` es falso |
| Barra partida | `historicos.N` | Verde y rojo proporcionales |
| Riel de valoración | `componentes.X.valor` | −100…+100 y punto del valor |
| Línea de 13 semanas | `sesgo --fecha` | Celda con la puntuación; la de hoy con borde blanco |
| Semana del historial | cambios del corte | Tarjeta desplegada o fila plegada con el número de cambios |

**Estados:**
- **Con datos.**
- **Sin datos:** texto ámbar con el motivo, en la ficha.
- **Cargando:** esqueleto con la forma final, sin spinner.
- **Error:** el texto de `escanear → errores[activo]`, recortado a 200 caracteres, en ámbar. El 8-dic no hubo errores.
- **Desactualizado:** el punto de la barra pasa a ámbar, con el texto de `accion`.

## Animaciones

Rápidas y nunca decorativas. Con «reducir movimiento», todas pasan a 0 ms.

| Qué | Duración | Curva |
|---|---|---|
| Cambio de pestaña (fundido + 8 px) | 180 ms | `cubic-bezier(0.2, 0, 0, 1)` |
| Hover de fila | 80 ms | `linear` |
| Desplegar una semana del historial | 200 ms | `cubic-bezier(0.2, 0, 0, 1)` |
| Cambio de sesgo tras un escaneo nuevo (pulso de la pastilla) | 600 ms, una vez | `cubic-bezier(0.3, 0, 0.2, 1)` |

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

**Caché:** la interfaz guarda la última salida de cada comando en su carpeta de datos, para abrir al instante y refrescar después. De esa misma caché saldría el historial (pantalla 5), que es una propuesta.

**Alternativas descartadas por ahora:**
- **Una API HTTP local (FastAPI):** añade un servidor que arrancar y vigilar, y no aporta nada mientras los comandos tarden segundos.
- **Leer los JSON de `docs/resultados/`:** son fotos para informes, no datos vivos. Solo valen para la pantalla de backtest.

**El backend no se reescribe en Rust.** Solo se planteará si una medición lo pide: por ejemplo, si `atlas escanear` tardara demasiado para usarlo de forma interactiva.
