# Informe de cambios v7: sexta ronda (8-dic-2026)

Reglas **`2026-12-08-v12`**, sin cambios: `reglas_sesgo.yaml` no se toca. Cambian el código de descarga de FRED y la documentación. **Ningún sesgo cambia.**

## Resumen

| # | Encargo | Resultado |
|---|---|---|
| 1 | Las divisas de FRED (`DEXJPUS`, `DEXUSEU`, `DEXUSUK`, `DEXUSAL`, `DEXUSNZ`, `DEXCAUS`, `DEXSZUS`, `DEXMXUS`) terminan el 23-nov | **Causa encontrada, y no está en ATLAS.** La base de datos de la Reserva Federal que alimenta FRED dejó de cargar datos después del 23-nov. La Fed sí publicó la H.10 semanal. **Corregido:** ATLAS completa FRED con esas publicaciones (detalle abajo) |
| 2 | EURJPY frente al CFD de FundedNext | **Descartado** (decisión de Dan): ATLAS es independiente del bróker. Analiza los datos del mercado y da los mejores setups para cualquier plataforma; no se compara con un bróker concreto ni se ajusta a él |
| 3 | Diseño de la interfaz | Propuesta en [docs/frontend/](frontend/README.md) y [maqueta en Paper](https://app.paper.design/file/01M9AXY3JPY06SPQRGKXPYQ3CR), en la cuenta del equipo: nueve pantallas (léeme, 1-7 y sistema de diseño) con los datos reales del 8-dic. Paleta y tipografía rehechas con las tres capturas de referencia de Dan (negro neutro, violeta para la interacción, Inter); todo el texto pasa AA. El diseño antiguo «SD Engine» estaba en esa cuenta y se ha archivado (se puede recuperar desde Archivo). No hay código de interfaz todavía |

## 1. FRED: causa real

Comprobado el 8-dic-2026. No hay suposiciones: cada punto sale de una página o fichero oficial.

1. **Las páginas de FRED** de las ocho series dicen «Updated: Nov 30, 2026» y «Next Release Date: Dec 14». El CSV `fredgraph.csv` tiene la cabecera `last-modified: Mon, 30 Nov 2026 21:16 GMT` y su último dato es del 2026-11-23. FRED se actualizó el 30-nov, pero sin datos nuevos.
2. **El programa de descarga de datos de la Fed** (Data Download Program, fuente de FRED para la H.10) da `ND` (sin dato) en todas las divisas desde el 2026-11-24 hasta el 2026-12-04. Se ve con `https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&series=60f32914ab61dfab590e0e470153e3ae&lastobs=40&filetype=csv&label=include&layout=seriescolumn`.
3. **La Fed sí publicó la H.10 semanal** en su web:
   - `https://www.federalreserve.gov/releases/h10/20261130/`: del 23 al 27-nov (el 26-nov, Acción de Gracias, `ND`).
   - `https://www.federalreserve.gov/releases/h10/20261207/`: del 30-nov al 4-dic.
4. **Las publicaciones coinciden con FRED** al decimal en las semanas que comparten. Por ejemplo, el EUR del 16 al 20-nov es 1.1004, 1.1016, 1.0968, 1.0981 y 1.0981 en las dos fuentes.

**Conclusión:** el hueco está en la base de datos de la Fed que alimenta FRED, no en la descarga de ATLAS. `DGS10` (el tipo a 10 años) no está afectado: llega al 2026-12-04.

## 2. Corrección

En `atlas/datos/precios.py`, `descargar_fred` sigue descargando FRED igual que antes. Si la serie es una de las ocho de la H.10, ahora llama a `completar_con_h10`.

`completar_con_h10` funciona así:

1. Lee las publicaciones semanales de la H.10 desde la última fecha de FRED hasta hoy. Salen los lunes a las 16:15 de Nueva York, o el martes si el lunes es festivo, y una que no existe devuelve 404. Cada página se pide una sola vez por proceso, aunque la usen las ocho series.
2. **Comprueba antes de añadir nada:** en los días que tienen FRED y la H.10, los valores deben ser iguales. Si alguno difiere, no se completa nada.
3. Si no hay ningún día en común, o el hueco pasa de 120 días, no completa.
4. **Un fallo del respaldo no bloquea FRED.** Si la web de la Fed no responde, devuelve un código que no es 200 ni 404, trae un valor no numérico en la fila que interesa o no coincide con FRED, la serie de FRED se guarda tal cual, sin completar, y el motivo queda en `info["h10"]`. Un código distinto de 404 no se toma como «no hay publicación»: completar solo con las publicaciones que sí llegaron dejaría un hueco sin avisar.
5. Solo se convierte a número la fila de la divisa que se busca: una nota o «n.a.» en otro país no impide leer la tabla.
6. Solo añade fechas posteriores a la última de FRED y anteriores a hoy. Los `ND` se saltan: **no se rellena ningún hueco**.
7. La procedencia queda en `info["h10"]` (en la caché, en `fred_DEX*.meta.json`; el parquet no lleva columna de origen):
   - `completado_desde` y `completado_hasta`;
   - el número de barras;
   - las publicaciones leídas;
   - los días comprobados iguales a FRED.

Con los datos de hoy, por ejemplo, `DEXJPUS` gana 8 barras (del 2026-11-24 al 2026-12-04) de 3 publicaciones, con 6 días comprobados iguales a FRED.

El retraso de publicación del catálogo no cambia (`retraso_dias: 7`): con corte del 8-dic, ATLAS solo usa cierres anteriores al 1-dic, es decir, hasta el 30-nov. Los del 1 al 4-dic ya están en la caché, pero no entran hasta cortes posteriores.

**Tests** (`tests/test_h10.py`, con fragmentos reales de las publicaciones del 23-nov, 30-nov y 7-dic en `tests/fixtures/h10/`):
- lectura de la tabla y del año;
- coincidencia con FRED;
- completado sin tocar los datos de FRED;
- error si no coinciden;
- meses al estilo AP («March 2», «April 6», «Sept. 2»);
- un «n.a.» en otra fila no impide leer la que interesa;
- un 503 en una publicación no deja huecos: no se completa nada;
- con la web de la Fed caída, `descargar_fred` guarda FRED tal cual y anota el motivo;
- sin día en común, FRED al día y hueco demasiado grande: no se completa nada;
- `DGS10` no consulta la H.10;
- una prueba en red, con `--red`.

Suite completa con el código final: 574 pasan y 3 se saltan en Python 3.11, 3.12 y 3.12 instalado con pip ([resultado](resultados/tests_python_3.11_3.12.txt)); con `--red`, 577 pasan ([resultado](resultados/tests_red.txt)).

## 3. Qué sesgos cambian

**Ninguno.** Se calculó `atlas sesgo --fecha 2026-12-08` para EUR, GBP, JPY, AUD, NZD, CAD, CHF, MXN, AUDJPY, EURJPY y DXY de dos formas: con la caché anterior (FRED hasta el 23-nov) y con la corregida. Resultado:

- Sesgo, fuerza, puntuación y motivo: iguales en los 11.
- Estacionalidad y valoración: iguales.
- `cierres_hasta` pasa del 2026-11-23 al 2026-11-30 en los ocho futuros de divisas.
- **7 estadísticas de casos COT ganan un caso.** Ninguna cambia `valida` ni `cuenta`:

| Activo | Grupo | Ventana | Horizonte |
|---|---|---|---|
| AUD | commercials | 1A | 8s |
| CAD | minoristas | 6M | 8s |
| CAD | minoristas | 3A | 8s |
| CHF | commercials | 6M | 3m |
| CHF | commercials | 1A | 3m |
| MXN | commercials | 6M | 8s |
| MXN | commercials | 1A | 8s |

El escaneo completo del 8-dic (54 filas) es idéntico antes y después de actualizar solo las series DEX:
- futuros: 15 alcistas, 7 bajistas, 20 neutrales;
- sin COT: 10 neutrales;
- cruces: AUDJPY y EURJPY neutrales.

Datos: [docs/resultados/ronda6_fred_h10_antes_despues.json](resultados/ronda6_fred_h10_antes_despues.json).

## 4. Interfaz

La propuesta de pantallas, la paleta, la tipografía, los componentes, las animaciones y la tecnología está en [docs/frontend/README.md](frontend/README.md). `rust-toolchain.toml` fija la versión estable de Rust comprobada hoy: 1.100.1, edición 2024. No hay código de interfaz: se escribe cuando Dan apruebe el diseño.

## 5. Revisión independiente

Un revisor aparte leyó el completado H.10. No encontró datos inventados, pisados ni duplicados, ni look-ahead nuevo: el dato del lunes X solo entra desde el lunes X+7, cuando la H.10 ya lo ha publicado. Sí encontró fallos de disponibilidad, que podían dejar congeladas las ocho series. Todos están corregidos y tienen test:

- faltaban «March» y «April» en los meses: la actualización habría fallado dos meses al año;
- un fallo de red de la H.10 tumbaba también la descarga de FRED;
- un valor no numérico en cualquier fila de la tabla rompía la lectura;
- cualquier código distinto de 200 se trataba como «no hay publicación» y podía dejar un hueco sin avisar;
- las ocho series pedían las mismas páginas.
