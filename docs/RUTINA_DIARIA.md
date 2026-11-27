# Rutina diaria de ATLAS

Una tarea automática al día que deja los datos al día y guarda el escaneo. Sirve igual en una semana normal que en una con festivo, sin tener que acordarse de nada.

## Qué hace

| Paso | Orden | Para qué |
|---|---|---|
| 1 | `atlas actualizar` | Descarga COT y precios. Se ejecuta **siempre**: los precios cambian cada día y la descarga tarda unos 2 minutos |
| 2 | `atlas estado` | Comprueba, sin descargar nada, que la caché tiene el último informe COT que la CFTC ya ha publicado y que los precios son recientes |
| 3 | `atlas escanear --solo-con-cot` | Guarda el escaneo del día |

Los tres JSON quedan en `salida/AAAA-MM-DD/` y una copia en `salida/ultimo/`, que es la carpeta que debe leer NEO.

**Código de salida:** `0` si todo está al día; `1` si alguna descarga falló, si `atlas estado` dice que falta algo o si el escaneo dio errores. Con `1`, mirar `estado.json`: el campo `accion` dice qué pasa.

## Los guiones

- Windows: [scripts/rutina_diaria.ps1](../scripts/rutina_diaria.ps1)
- Linux y macOS: [scripts/rutina_diaria.sh](../scripts/rutina_diaria.sh)

Los dos usan el `atlas` del entorno `.venv` del repositorio si existe y, si no, el que haya en el PATH. Admiten otra carpeta de salida como argumento.

### Programarlo en Windows

Una vez, desde PowerShell, en la carpeta del repositorio:

```powershell
schtasks /Create /TN "ATLAS rutina diaria" /SC DAILY /ST 23:30 /TR "powershell -NoProfile -ExecutionPolicy Bypass -File `"$PWD\scripts\rutina_diaria.ps1`""
```

Para probarlo a mano:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\rutina_diaria.ps1
```

### Programarlo en Linux

```bash
chmod +x scripts/rutina_diaria.sh
( crontab -l 2>/dev/null; echo "30 23 * * * $PWD/scripts/rutina_diaria.sh >> $PWD/salida/rutina.log 2>&1" ) | crontab -
```

## A qué hora

El COT se publica a las **15:30 de Nueva York** (21:30 en la España peninsular; 20:30 en las semanas de marzo y de finales de octubre en que el cambio de hora de EE. UU. y el de Europa no coinciden). Programa la tarea **después de esa hora**: las 23:30 de España van bien todo el año. Si la programas por la mañana también funciona, pero verás el informe nuevo un día más tarde.

## Semanas con festivo: por qué la tarea debe ser diaria

En una semana normal el informe con datos del martes sale el viernes. Si hay un festivo federal entre el martes y el viernes, la CFTC lo publica más tarde, normalmente el lunes. Con el calendario de 2026 les pasa a seis informes:

| Informe (martes) | Se publica | Festivo |
|---|---|---|
| 2026-06-16 | lunes 2026-06-22 | Juneteenth |
| 2026-06-30 | lunes 2026-07-06 | 4 de julio |
| 2026-11-10 | lunes 2026-11-16 | Veteranos |
| 2026-11-24 | lunes 2026-11-30 | Acción de Gracias |
| 2026-12-22 | lunes 2026-12-28 | Navidad |
| 2026-12-29 | lunes 2027-01-04 | Año Nuevo |

Estas fechas salen de la regla de festivos de ATLAS (`atlas/datos/publicaciones.py`); si la CFTC anuncia otra cosa, manda su calendario oficial. No hace falta sabérselas: `atlas estado` dice siempre cuándo sale el siguiente (`cot.proximo_informe`).

Ejemplo real, la semana de Acción de Gracias de 2026:

| Día | Qué ocurre | `atlas estado` |
|---|---|---|
| Martes 24-nov | Fecha de las posiciones del informe | Al día: el último publicado es el del 17 |
| Jueves 26-nov | Festivo | Al día |
| Viernes 27-nov | **No hay informe** (un viernes normal sí lo habría) | Al día. `cot.proximo_informe.se_publica` = 2026-11-30 |
| Sábado 28-nov | — | Al día (correcto: no falta nada) |
| Lunes 30-nov, 15:30 NY | La CFTC publica el informe del 24 | Desde ese momento: **falta** el informe del 24 |
| Lunes 30-nov, tarea de la noche | `atlas actualizar` lo descarga | Al día otra vez |

Una tarea que solo se ejecutara los sábados habría visto «al día» el 28 y no habría vuelto a mirar hasta el 5 de diciembre: toda la semana sin el informe nuevo. Con la tarea diaria, el retraso máximo es de unas horas.

Si aun así prefieres ejecutar a mano una vez por semana, no lo hagas a ciegas en sábado: usa `cot.proximo_informe.se_publica_utc`, que `atlas estado` devuelve siempre, para saber cuándo toca.

## Qué pasa si un día no se ejecuta

ATLAS no usa datos viejos como si fueran actuales:

- En cuanto falta un informe COT que la CFTC ya ha publicado, el COT pasa a `sin_datos` (`cot_atrasado`) y, como solo el COT sostiene un sesgo, **todo queda NEUTRAL** con un aviso.
- Si los precios tienen más de 10 días, la valoración y las divergencias pasan a `sin_datos`.

Es decir, saltarse la rutina deja ATLAS callado, no equivocado. `atlas estado` devuelve `1` y dice qué falta.

## Qué pasa si una descarga falla

- Si falla un activo (la CFTC o Yahoo no responden), se conserva la caché anterior de ese activo y `actualizar.json` lo lista en `errores`. El resto se actualiza.
- Una descarga más corta que la caché (menos historia) se rechaza y se conserva lo que había.
- Al día siguiente la rutina lo vuelve a intentar sola.

## Cierres del gobierno de EE. UU.

Si la CFTC deja de publicar (ocurrió en 2013, 2018-19 y 2025), `atlas estado` devolverá `1` todos los días y el sesgo quedará en NEUTRAL: es lo correcto, porque no hay posicionamiento reciente. Cuando la CFTC anuncie el calendario de recuperación hay que añadir sus fechas a `atlas/datos/publicaciones.py` (tabla `OFICIAL_ESPECIAL`).

## Comprobación rápida a mano

```bash
atlas estado        # ¿falta algo? ¿cuándo sale el próximo informe?
atlas reglas        # ¿las reglas son las registradas?
atlas sesgo GC --resumen
```
