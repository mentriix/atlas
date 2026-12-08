# ATLAS: diseño de la interfaz (propuesta, ronda 6)

Estado: **diseño para aprobar.** No hay código de interfaz. El backend sigue en Python y no se reescribe.
La maqueta está en Paper, en el archivo «ATLAS — Terminal de sesgo» de la cuenta del equipo (https://app.paper.design/file/01M9AXY3JPY06SPQRGKXPYQ3CR), con datos reales del 8-dic-2026.

Estado de la maqueta: completa. Son nueve artboards en una fila, que se leen de izquierda a derecha:
- 00 · Léeme: qué es cada pantalla y las tres reglas del diseño;
- de la 01 a la 07, las siete pantallas (la 05, historial, marcada como propuesta);
- 08 · Sistema de diseño.

La paleta y la tipografía siguen las tres capturas de referencia de color y tipografía del 8-dic (solo se han tomado de ellas el color y la letra, no el contenido): casi negro, tarjetas con filete suave, violeta para la interacción e Inter. Sustituyen a la primera versión («pista de aterrizaje de noche», Geist), que se descartó. El primer archivo de Paper (01M9AVPT1K66H5XRJ6MDHT4621) se quedó en otra cuenta y ya no se usa.

## Principios

1. **La interfaz solo enseña lo que devuelve el backend.** Cada cifra sale de un campo de la salida JSON de un comando `atlas`, y aquí se dice de cuál. No se calcula nada nuevo en la interfaz. La excepción son los formatos: porcentajes, fechas y colores.
2. **Paso 1, nada más.** ATLAS no calcula zonas, entradas, stop, objetivos ni R:R (Paso 2), así que no aparecen.
3. **Independiente del bróker.** No hay selector de bróker ni comparación con CFD. Lo que el universo llama `ejecucion` o `tambien_como` se enseña como el dato que es.
4. **La fuerza no es un ranking.** `fuerza` es una etiqueta descriptiva (débil, moderado, fuerte) y se escribe en texto, nunca como barras, estrellas ni orden. En el backtest v12, a 8 semanas, el exceso por fuerza es: débil +0,2, moderado +6,3, fuerte +1,0 puntos. Más fuerza no acierta más.
5. **El orden es el del backend:** `escanear.orden` («con sesgo primero; dentro, por estadísticas COT válidas»). La interfaz copia esa frase en la cabecera de la tabla y no la reordena por fuerza ni por puntuación. El usuario puede ordenar a mano por cualquier columna, pero el orden por defecto es siempre el del backend.
6. **«Sin datos» se ve.** Un factor `sin_datos` se dibuja en ámbar, con su `motivo`. No se oculta ni se pone a cero.

## Pantallas

Ventana de referencia: 1440 de ancho, con el contenido centrado en 1200. Arriba hay una barra de navegación con las siete pantallas, el estado (punto verde «Al día» o ámbar) y el último informe COT.

No hay barra de estado abajo: el punto de la barra superior resume `estado` y, al pulsarlo, lleva a la pantalla 7. Allí están:
- la versión de las reglas, su sha y su estado (`reglas.version`, `reglas.sha256`, `reglas.estado`);
- el último informe COT (`estado.cot.ultimo_disponible`);
- la última barra de precio (`estado.precios.ultima_barra`);
- el próximo informe (`estado.cot.proximo_informe.se_publica_utc`, en hora local).

### 1. Mercado (`atlas escanear` + `atlas estado`)

- **Contadores** por modo y sesgo. Con los datos del 8-dic:
  - futuros: 15 alcistas, 7 bajistas, 20 neutrales;
  - sin COT: 10 neutrales;
  - cruces: 2 neutrales.
  
  Se cuentan sobre `activos[].modo` y `activos[].sesgo`. El total, 54, es `total`.
- **Mapa de calor por grupo** (`activos[].grupo`): una celda por activo. El color es el sesgo, verde o rojo. La intensidad es la **puntuación** (`puntuacion`; en futuros va de −5 a +5: COT 2, refuerzo 1, valoración 1 y estacionalidad 1, según `sesgo.pesos` de las reglas), que es un dato del backend. La fuerza no da color. Las neutrales van en gris y llevan su `motivo_neutral` al pasar el ratón.
- **Frescura**: `estado.al_dia` y `estado.accion`, `cot.informe_esperado`, `cot.activos_al_dia`/`cot.activos`, `precios.mas_atrasada` y `precios.atrasadas`.
- **Cuenta atrás al próximo COT**: `cot.proximo_informe` (informe del 8-dic, se publica el viernes 11-dic a las 20:30 UTC).

### 2. Setups (tabla del escaneo)

La tabla de `escanear.activos`, en el orden del backend.

Columnas:
- activo y nombre;
- grupo y modo;
- sesgo;
- puntuación;
- fuerza, en texto;
- estadísticas COT válidas (`cot_estadisticas_validas`);
- COT (`cot`);
- estacionalidad (`estacionalidad`, «dirección / estado»);
- valoración (`valoracion`);
- avisos (`avisos`, un número);
- frescura (`cot_informe`, `precio_hasta`).

Filtros, que son los del propio comando:
- `--grupo`;
- `--modo`;
- `--solo-con-cot`;
- `--minimo-fuerza` (es un filtro del backend, no un orden).

Al pie va `orden` literal y, si los hay, `errores`.

### 3. Activo (`atlas sesgo <activo>` + `--fecha`)

**Cabecera:**
- `activo`, `nombre`, `grupo`, `modo`;
- sesgo en grande, con `puntuacion` y `fuerza`;
- `motivo_neutral` si lo hay;
- `factores` como tres fichas (COT, estacionalidad, valoración) con sus puntos;
- `datos` (informe COT, publicado, precio hasta, calidad del precio).

**COT:**
- Gráfico del índice COT a 52 semanas con bandas de extremo en ≥ 80 y ≤ 20 (`cot.extremo_alto`/`extremo_bajo` de las reglas). Una línea por grupo: commercials, fondos y minoristas.
- Tabla de grupos con `neto`, `cambio_neto`, `lectura` e índices 6M/1A/2A/3A/MAX, con los extremos marcados.
- `reforzado` y `divergencia_fondos`.

**Casos COT:** la tabla de `cot.casos`, con estas columnas:
- grupo, ventana y horizonte;
- casos, acierto y movimiento medio;
- vence;
- `valida`, `cuenta`;
- `motivo` si no cuenta.

Las filas que no cuentan van atenuadas, no ocultas.

**Estacionalidad:**
- ventana `desde`–`hasta`, `estado` y `direccion`;
- los históricos de 5, 10 y 15 años (`historicos.*`: subidas/bajadas, media y mediana) como tres barras partidas;
- `robustez` (desplazamientos de −6, −3, +3 y +6 días) como cuatro puntos;
- la `subventana`.

**Valoración:** los componentes DXY, ORO, BONOS y TIPOS (`valoracion.componentes`). Para cada uno: un riel de −100 a +100 con el valor, las marcas de ±75, `lectura` y `fecha`. Si el componente no aplica, sale su `motivo` (por ejemplo, «es_el_propio_activo»). Debajo, los votos frente a los `necesarios`.

**Perfil de índices** (solo índices): `perfil` (decide por BONOS/TIPOS, periodo 13) y `ciclo_electoral`.

**Línea de tiempo del sesgo:** `atlas sesgo <activo> --fecha F --resumen`, un corte por semana durante las últimas 13 semanas. Cada corte es una celda con su sesgo y su `motivo_neutral`. Es el mismo cálculo que el backtest, sin mirar al futuro.

**Pendiente en el backend:** la serie histórica del índice COT no sale hoy en ninguna salida JSON. Existe en el cálculo (`tabla_indices`), pero no se exporta. Para el gráfico hace falta exponerla, por ejemplo con un `atlas cot <activo> --semanas 52`. En la maqueta, la serie se ha sacado de esa misma función con los datos reales de ZB. Es una propuesta de comando nuevo, sin hacer.

### 4. Cruces y sin COT

**Cruces** (`modo: cruce`, de `atlas sesgo AUDJPY`):
- las dos patas lado a lado (`patas.base`, `patas.cotizada`), cada una con su sesgo, puntuación, estadísticas COT válidas y avisos;
- en medio, la regla: «hace falta que vayan en direcciones contrarias»;
- el resultado y su `motivo_neutral` (`cruce_una_pata_neutral`, `cruce_las_dos_patas_neutrales`...).

**Sin COT** (`modo: sin_cot`): solo estacionalidad y valoración. Sale el `aviso` de menor convicción y el estado de la clasificación (`pendiente_de_confirmar` si lo hay).

### 5. Historial de escaneos (**propuesta**: no existe en el backend)

No hay comando de historial. La propuesta es que la interfaz guarde la salida JSON de cada `atlas escanear` en su carpeta de datos, con la fecha y la versión de reglas, y muestre:
- una cuadrícula activo × fecha con el sesgo;
- los cambios entre dos escaneos.

No toca el backend. Si se quiere en el backend, sería un `atlas escanear --guardar`, y lo tendría que decidir Dan.

Datos de prueba para dibujarla: 13 escaneos semanales con `atlas escanear --fecha` (del 15-sep al 8-dic-2026, reglas v12, sin errores). Entre dos semanas seguidas cambian de sesgo entre 4 y 11 de los 54 activos. Los alcistas pasan de 5 a 15 y los bajistas de 11 a 7. Ojo: son cortes recalculados hoy, no escaneos guardados en su día; el COT histórico es la versión actual de la CFTC, como en el backtest.

### 6. Backtest y variantes (`atlas probar`, ficheros de `docs/resultados/`)

**Cabecera:** periodo, `cortes_evaluados`, `fechas_con_alguna_senal` y las `advertencias` literales, siempre visibles.

**Exceso:** se enseña el exceso, es decir, `exceso` ± `error_tipico`, no el acierto. Las advertencias del propio backtest lo piden.
- Por dirección y horizonte, separando ajuste (2012–2019) y validación (2020–2026).
- Por grupo y por fuerza. La de fuerza va con la nota del principio 4.

**Variantes:** lista de las variantes de `reglas_sesgo.yaml` con su estado (las dos están apagadas, pendientes de Dan):
- `cot_exige_commercials: false`;
- `sesgo_sin_cot.estacionalidad_con_menos_anios.activo: false`.

Cada una enlaza a su escaneo y su backtest guardados.

### 7. Estado y reglas (`atlas estado`, `atlas reglas`)

**Estado:** todo `atlas estado`. Para COT, precios y universo: `al_dia`, `faltan`, `atrasadas` y `sin_descargar`. Además, `accion` y un botón «Actualizar», que lanza `atlas actualizar`.

**Reglas:**
- versión, sha y estado;
- el historial de versiones (11 entradas), con su `cambio`;
- `catalogo_sha256`.

Si `reglas.estado` es `cambiadas_sin_subir_version`, sale un banner rojo fijo en todas las pantallas.

## Paleta

La paleta sale de las tres capturas de referencia que mandó Dan el 8-dic. De ellas se ha tomado solo el color y la letra; el contenido no (no hay zonas, ni barras de fuerza, ni logotipo ajeno). Es un negro neutro, con un violeta para la interacción y los tres colores de dato.

| Rol | Hex | Uso |
|---|---|---|
| Fondo | `#09090B` | lienzo de la ventana |
| Superficie | `#111113` | tarjetas |
| Superficie elevada | `#18181B` | cabeceras de tabla, barra de navegación, campos |
| Filete | `#232329` | bordes de tarjeta y separadores de fila |
| Filete suave | `#1B1B20` | separadores dentro de una tarjeta |
| Texto | `#F4F4F5` | cifras y texto principal |
| Texto secundario | `#A1A1AA` | descripciones y etiquetas de KPI |
| Texto terciario | `#8A8A93` | cabeceras de columna, notas al pie |
| Violeta | `#7050F5` | pantalla activa, botón principal, foco |
| Violeta texto / fondo | `#A996FF` / `#211C3A` | pastillas informativas |
| Alcista / fondo | `#4ADE80` / `#13291D` | sesgo alcista |
| Bajista / fondo | `#F87171` / `#2D1719` | sesgo bajista |
| Aviso, sin datos / fondo | `#FBBF24` / `#2A2110` | `sin_datos`, desactualizado |
| Neutral (fondo) | `#1E1E23` | sesgo neutral |

Reglas:
- **El violeta nunca es un dato.** Solo marca la pantalla activa, el foco y la acción principal. El color de dato es el del sesgo.
- **Contraste** (WCAG; fondo / superficie / elevada):
  - texto 18,1 / 17,2 / 16,1:1;
  - secundario 7,8 / 7,4 / 6,9:1;
  - terciario 5,8 / 5,5 / 5,2:1, y 4,85:1 sobre el fondo neutral: pasa AA. No se usa en cifras.
  - Verde 11,4:1, rojo 7,2:1 y ámbar 11,9:1 sobre el fondo.
  - Pastillas (texto sobre su fondo): verde 8,8:1, rojo 6,1:1, ámbar 9,5:1, neutral 6,5:1.
  - Texto blanco sobre el violeta: 5,05:1.
- **Rojo y verde nunca van solos:** siempre llevan la palabra (Alcista/Bajista) o el signo (+/−), para quien no distingue los dos colores.
- **Mapa de calor:** la intensidad es la puntuación. El color del sesgo se mezcla con la superficie al 18 %, 32 %, 50 %, 80 % y 92 % para |1| a |5|. El texto de la celda cambia para no bajar de 4,9:1: color del sesgo en |1|, blanco en |2| y |3|, negro (`#09090B`) en |4| y |5|.

## Tipografía

- **Inter** para todo, con números tabulares (`font-variant-numeric: tabular-nums`) en las cifras para que las columnas no bailen.
- Siete tamaños, nada más. Ningún texto baja de 12 px.

| Uso | Tamaño | Peso |
|---|---|---|
| Cifra de KPI | 28 | 600 (−0,02 em) |
| Título de pantalla | 24 | 700 |
| Título de sección | 18 | 600 |
| Título de tarjeta | 16 | 600 |
| Texto | 14 | 400 |
| Texto de tabla y celda | 13 | 400–600 |
| Etiqueta, cabecera de columna, pastilla | 12 | 500–600 |

## Retícula y espaciado

- Ventana de 1440; el contenido va centrado en 1200, con márgenes de 120.
- Base de 4 px. Los espacios son 4, 8, 12, 16, 24 y 32: 16 entre tarjetas, 32 entre bloques y 24 de relleno dentro de cada tarjeta.
- Tarjetas con radio de 16 y filete de 1 px. Cada bloque de datos va en su tarjeta, con título y una línea que dice qué muestra.
- Tablas: cabecera de 40 px sobre la superficie elevada y filas de 44 px con filete suave. Las columnas numéricas van alineadas a la derecha y con anchura fija, para que las cifras formen carriles verticales.

## Componentes

| Componente | Datos | Notas |
|---|---|---|
| Barra de navegación | pantallas, `estado`, último informe COT | Arriba, 60 px. Pantalla activa sobre fondo violeta; punto verde «Al día» o ámbar |
| KPI | recuento o cifra | Etiqueta 13, cifra 28, nota 12 |
| Pastilla de sesgo | `sesgo` | Palabra sobre su fondo, 24 px de alto |
| Celda de mapa | `activo`, `sesgo`, `puntuacion` | 64 × 48, radio 10; intensidad por puntuación |
| Ficha de factor | `factores.cot/estacionalidad/valoracion` | Dirección, puntos y estado; ámbar si `sin_datos` |
| Riel de valoración | `componentes.X.valor` | −100…+100, marcas en ±75, punto del valor |
| Barra partida | `historicos.N.subidas/bajadas` | Verde y rojo proporcionales, con la cifra encima |
| Fila de caso COT | `cot.casos[]` | Atenuada si `cuenta: false`, con el `motivo` |
| Gráfico COT | serie del índice (pendiente de exponer) | Bandas de 80 y 20 sombreadas; marca de la señal |
| Línea de tiempo | `sesgo --fecha --resumen` | Celdas semanales con el color del mapa; la de hoy con borde violeta |

**Estados de cada componente:**
- Con datos.
- `sin_datos`: ámbar y el motivo.
- Cargando: esqueleto con la forma final, sin spinner.
- Error: el texto del backend, recortado a 200 caracteres como en `errores`.
- Desactualizado: cuando `al_dia` es falso, el punto de la barra de navegación pasa a ámbar y sale el texto de `accion`.

## Animaciones

Son rápidas y nunca decorativas. Si el sistema pide reducir el movimiento, todas pasan a 0 ms y se queda solo el cambio de opacidad.

| Qué | Duración | Curva |
|---|---|---|
| Cambio de pantalla (fundido + desplazamiento de 8 px) | 180 ms | `cubic-bezier(0.2, 0, 0, 1)` |
| Hover de fila o celda | 80 ms | `linear` |
| Entrada del mapa de calor (escalonada por grupo, 12 ms entre celdas) | 240 ms | `cubic-bezier(0.2, 0, 0, 1)` |
| Cambio de sesgo tras un escaneo nuevo (pulso del borde) | 600 ms, 1 vez | `cubic-bezier(0.3, 0, 0.2, 1)` |
| Dibujo de líneas del gráfico COT | 320 ms | `cubic-bezier(0.4, 0, 0.2, 1)` |
| Cruz del cursor en gráficos | sin animación (sigue al ratón a 60 fps o más) | — |
| Cifras que cambian (sin contadores animados: el valor cambia de golpe y su color destella) | 400 ms | `ease-out` |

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
| Gráficos | uPlot (series), canvas propio (mapa de calor), ECharts si hace falta algo más | `egui_plot`: suficiente pero básico | Pocos: hay que dibujarlos | Hay que dibujarlos | Hay que dibujarlos |
| Animaciones | CSS y Svelte (transiciones nativas) | A mano, fotograma a fotograma | Limitadas | Buenas, declarativas | A mano |
| Desarrollo | Rápido; componentes reutilizables | Rápido para herramientas, lento para pulir | Medio | Medio | Lento: API sin estabilizar y poca documentación |
| Mantenimiento | Tauri 2 es estable desde 2024 | Una versión 0.x cada pocos meses, con cambios de API | 0.x, con cambios de API | 1.x estable | 0.x, con cambios de API |
| Portabilidad | Windows, macOS y Linux con el mismo código | Las tres | Las tres | Las tres y embebido | Por comprobar fuera de macOS y Linux antes de elegirla |

**Recomendación: Tauri 2 + Svelte 5 + TypeScript, con uPlot para las series y un canvas propio para el mapa de calor.**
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

**Caché:** la interfaz guarda la última salida de cada comando en su carpeta de datos, para abrir al instante y refrescar después. De esa misma caché sale el historial de la pantalla 5, que es una propuesta.

**Alternativas descartadas por ahora:**
- **Una API HTTP local (FastAPI):** añade un servidor que arrancar y vigilar, y no aporta nada mientras los comandos tarden segundos.
- **Leer los JSON de `docs/resultados/`:** son fotos para informes, no datos vivos. Solo valen para la pantalla de backtest.

**El backend no se reescribe en Rust.** Solo se planteará si una medición lo pide: por ejemplo, si `atlas escanear` tardara demasiado para usarlo de forma interactiva.
