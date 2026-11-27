# Futuros retroajustados de pago (Norgate o Databento)

## Estado: NO CONECTADO

**No se ha conectado ningún proveedor de pago y el backtest NO se ha repetido con futuros retroajustados.** En el equipo donde se desarrolló ATLAS no hay suscripción, credenciales ni programa de Norgate o de Databento (se buscaron variables de entorno, paquetes de Python y programas instalados). Las credenciales y la suscripción son cosa tuya: ATLAS no las pide ni las guarda, y quien lo desarrolla no debe introducirlas.

Energía y granos siguen midiéndose con el continuo gratuito de Yahoo y su ajuste de roll parcial, con el aviso de siempre en `avisos` y `calidad_*`.

Lo que sí queda hecho, para que conectar sea cuestión de minutos cuando tengas el acceso:

| Pieza | Estado |
|---|---|
| Conversión de ajuste por diferencia a ajuste por ratio (`atlas/datos/retroajuste.py`) | Hecha y probada con contratos sintéticos (`tests/test_retroajuste.py`) |
| Proveedor `csv` con dos archivos exportados (sin ajustar + ajustado por diferencia) | Hecho y probado con archivos sintéticos |
| Proveedor `norgate` (`atlas/datos/norgate.py`) | Escrito y probado con un `norgatedata` **simulado**. **Sin probar contra Norgate real** |
| Proveedor de Databento | No escrito (ver por qué más abajo) |
| Backtest con futuros retroajustados | **No hecho** |

## Por qué hace falta una conversión

Norgate (y casi todos los proveedores) retroajustan **por diferencia**: suman o restan el salto de cada cambio de contrato. Eso conserva los movimientos en puntos, pero no en porcentaje, y los precios antiguos pueden quedar en cero o negativos. ATLAS lo mide todo en porcentaje (casos COT, estacionalidad, valoración), así que necesita el ajuste **por ratio**.

Con las dos series del proveedor (continuo sin ajustar y continuo ajustado por diferencia) el ajuste por ratio se calcula sin heurística: la resta de las dos solo cambia en los cambios de contrato, y ese cambio es el salto entre el contrato nuevo y el viejo. Con él se obtiene el factor de cada tramo. El % diario de la serie resultante es el del contrato que se tenía ese día, también el día del cambio.

**Supuesto sin verificar:** el cálculo es exacto si el proveedor mide el salto con los cierres del último día del contrato viejo, que es la convención habitual. Si Norgate lo midiera el primer día del contrato nuevo, el % del día de cambio de contrato quedaría mal en unas milésimas (los demás días no cambian). Por eso la validación de la primera vez incluye mirar un día de cambio de contrato.

## Qué proveedor

| | Norgate Data | Databento |
|---|---|---|
| Historia | Desde alrededor de 1980 o el primer día del mercado, según su web | El conjunto de CME (`GLBX.MDP3`) empieza el 2010-06-06, según su documentación |
| Serie continua retroajustada | Sí, por diferencia (`&CL_CCB`), y también sin ajustar (`&CL`) | Sus continuos (`CL.c.0`) son contratos encadenados; no me consta que los entregue retroajustados. **Sin verificar**: confírmalo en su documentación de simbología |
| Cómo se accede | Programa propio en Windows + paquete `norgatedata` | API en la nube con clave |
| ¿Sirve para ATLAS? | Sí | Para repetir el backtest, no: la estacionalidad pide 15 años de historia y el backtest empieza en 2012, así que hacen falta precios desde 1997. Con datos desde 2010 la estadística de casos COT perdería además todos los casos anteriores |

Por historia, **Norgate es el que encaja** con lo que ATLAS necesita. Las fechas y características de la tabla salen de las webs de los proveedores; compruébalas antes de contratar.

## Conectar Norgate (cuando tengas la suscripción)

1. Contrata el paquete de futuros de Norgate, instala **Norgate Data Updater**, inicia sesión y deja que descargue la base. Esto lo haces tú.
2. En el entorno de ATLAS:

   ```powershell
   .venv\Scripts\pip install norgatedata
   ```

3. Declara el proveedor (en la misma sesión, o como variable de entorno permanente):

   ```powershell
   $env:ATLAS_PROVEEDORES = "atlas.datos.norgate"
   ```

4. En `atlas/catalogo.yaml`, cambia la línea `precio:` de cada activo de energía y granos. El símbolo es la raíz del mercado en Norgate, sin `&` ni sufijo:

   ```yaml
     - id: CL
       precio: {proveedor: norgate, simbolo: CL}
   ```

   Activos afectados: energía `CL`, `BZ`, `NG`, `HO`, `RB`; granos `ZW`, `ZC`, `ZS`, `ZM`, `ZL`. La raíz suele coincidir con el id de ATLAS, pero **compruébala en el buscador de símbolos de Norgate** (no he podido verificarlas, y el Brent puede llamarse de otra forma).
5. Descarga y comprueba un activo antes de cambiar el resto:

   ```powershell
   .venv\Scripts\atlas actualizar CL
   ```

   ```powershell
   .venv\Scripts\atlas sesgo CL
   ```

   En la salida, `datos.calidad_precio` debe decir `futuro_retroajustado_por_el_proveedor` y debe desaparecer el aviso de ajuste parcial.
6. **Primera vez: valida el adaptador.** Como no se ha probado contra Norgate real:
   - El número de cambios de contrato debe ser el esperable (en `CL`, 12 al año).
   - En un tramo sin cambios de contrato, la variación diaria en % debe coincidir con la del contrato suelto en el gráfico de Norgate.
   - **En un día de cambio de contrato**, la variación en % debe coincidir con la del contrato nuevo (cierre de hoy entre su propio cierre de ayer). Si no coincide, Norgate mide el salto con otra convención y hay que ajustar `atlas/datos/retroajuste.py` antes de usar la serie.
   - Si `atlas actualizar` da un error que nombra columnas o símbolos, el fallo está en `atlas/datos/norgate.py` (nombres de `SIN_AJUSTAR`, `POR_DIFERENCIA` o de las columnas): son pocas líneas.
7. Repite el backtest y guarda el resultado:

   ```powershell
   .venv\Scripts\atlas probar | Out-File -Encoding utf8 docs\resultados\backtest_norgate.json
   ```

   Compara energía y agrícolas con `docs/resultados/backtest_v9_periodos.json` (campo `por_grupo` de cada periodo). Es una comparación de **datos**, no un motivo para retocar reglas: las reglas se deciden solo con 2012-2019.

Cambiar el catálogo cambia el `catalogo_sha256` que llevan todas las salidas: así se distingue con qué precios se calculó cada resultado.

## Sin programar: dos archivos CSV

Si prefieres exportar a mano desde Norgate (o desde cualquier otro proveedor que ajuste por diferencia), deja en `<ATLAS_DATA_DIR>/importados/` dos archivos por activo, con las columnas `Date, Open, High, Low, Close`:

- `CL_n.sin_ajustar.csv`: el continuo sin ajustar.
- `CL_n.por_diferencia.csv`: el continuo retroajustado por diferencia.

y en el catálogo:

```yaml
    precio: {proveedor: csv, simbolo: CL_n}
```

Las dos series deben tener exactamente las mismas fechas. Si no casan, ATLAS lo rechaza y dice por qué; no rellena ni interpola. Si ya tienes una serie retroajustada **por ratio**, basta un solo archivo `CL_n.csv`.

## Databento

No se ha escrito adaptador. Además de la historia corta, sus continuos habría que retroajustarlos descargando cada contrato y calculando el salto de cada cambio, y eso no se puede escribir de forma fiable sin una clave con la que probarlo. Si aun así quieres usarlo para el escaneo diario (no para el backtest), el camino es el de los dos CSV o un módulo propio con `registrar_proveedor` (README, «Enchufar otro proveedor de precios»).
