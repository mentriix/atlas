# ATLAS

[![CI](https://github.com/mentriix/atlas/actions/workflows/ci.yml/badge.svg)](https://github.com/mentriix/atlas/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Atlas is a command-line market-bias engine. It computes Step 1 of a Supply & Demand method (*Two Mechanical Steps*) for futures that have a CFTC Commitments of Traders (COT) report, and for symbols without COT that are listed in `atlas/universo.yaml` (stocks, crypto, and related contracts). It prints JSON. It does not send orders and it does not connect to a broker.

Current bias rules: `2026-12-08-v12` (`atlas/reglas_sesgo.yaml`). Package version: `0.1.0`.

**This is not financial advice.** A bias label is context, not an instruction to buy or sell. Atlas does not place trades. Published backtests live in `docs/` and are the record of what was measured; the v10 out-of-sample note in the Spanish section below is the one checked by the test suite. Do not treat the output as a signal.

The rest of this file is the existing Spanish reference (commands, rules, and field definitions). It is kept here because tests compare it with `reglas_sesgo.yaml`.

## Features

- **COT.** Index from 0 to 100 for commercials, funds, and retail, on five windows, plus what price did on earlier dates with the same extreme. Cases that count are the last 15 years.
- **Seasonality.** Percent return by calendar date over 5, 10, and 15 years, with a robustness check.
- **Valuation.** The symbol against the US dollar index (DXY), gold, the 30-year bond, and the 10-year yield.
- **Bias.** `ALCISTA` (bullish), `BAJISTA` (bearish), or `NEUTRAL` (do not trade that symbol on this step), with a strength label and the evidence behind it.
- **Futures in the catalog (42), other than equity indexes.** Only a valid, current COT statistic can hold a bias. Without it the result is `NEUTRAL`.
- **Equity indexes** (ES, NQ, YM, RTY, NIY). Valuation versus bonds is the anchor. Seasonality can add. COT is only a warning. There is no bearish bias.
- **Symbols without COT** (stocks, and crypto with no CME future in the catalog). A bias exists only when seasonality and valuation agree, and it is always marked as lower conviction.
- **FX crosses** without their own future. The cross has a bias only when the two legs both have one and they point opposite ways.
- **Extended universe.** `atlas/universo.yaml` also lists Hyperliquid contracts and CFD symbols from FundedNext's public symbol list, as read on 2026-12-08, when they map to a catalog future, a cross, or an existing series without COT. The Spanish section has the lists and the rules for each mode.
- **Missing data stays missing.** If an input is absent or late, that factor is `sin_datos` and does not vote. Atlas does not fill gaps with invented numbers.
- **No API key** for the default sources: the public CFTC API, Yahoo Finance, and FRED (with Federal Reserve H.10 releases as a checked fallback for FRED foreign exchange).
- **Not included.** Paid back-adjusted futures (Norgate, Databento) are prepared and documented as not connected. The screens in `docs/frontend/` are the earlier design notes. The desktop app lives in `apps/atlas-desktop/` (see `docs/DESKTOP.md`).

## Install

Python 3.11 or newer. A network connection is needed only when you download data (`atlas actualizar`).

```bash
git clone https://github.com/mentriix/atlas.git
cd atlas
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

On Windows (PowerShell): `py -3 -m venv .venv`, then `.venv\Scripts\Activate.ps1`, then `py -3 -m pip install -e ".[dev]"`.

| Variable | Purpose | Default |
|---|---|---|
| `ATLAS_DATA_DIR` | Local parquet cache. Created by `atlas actualizar`. | `./data` |
| `ATLAS_REGLAS` | Alternate `reglas_sesgo.yaml`. | the file shipped in the package |
| `ATLAS_PROVEEDORES` | Comma-separated modules that register extra price providers. | none |

## Usage

Download one symbol, then print a one-line summary (under 1 KB) of its bias:

```bash
atlas actualizar GC
atlas sesgo GC --resumen
```

`GC` is gold. The same command accepts an alias or a price symbol (`atlas sesgo XAUUSD`, `atlas sesgo GC=F`). Other entry points:

```bash
atlas estado
atlas escanear --grupo metales --solo-con-cot
atlas sesgo GC --fecha 2024-03-01
atlas estacional ES --desde 2026-11-26 --hasta 2026-12-23
atlas serve
```

`atlas actualizar` and `atlas escanear` over the full catalog need the network and a filled cache. `atlas estado` does not download. Every JSON payload includes the rule version and fingerprint. Exit codes: `0` ok, `1` something needs attention (a failed download, a scan error, missing data), `2` invalid request.

The command table, inverted FX pairs, the extended universe, and the JSON fields are in the Spanish section below. Daily update scripts: `scripts/rutina_diaria.sh` and `scripts/rutina_diaria.ps1` ([docs/RUTINA_DIARIA.md](docs/RUTINA_DIARIA.md)).

## Tests

```bash
python -m pytest            # frozen fixtures; no network
python -m pytest --red      # also live CFTC, Yahoo, and FRED checks
```

GitHub Actions runs `python -m pytest` on Python 3.11 and 3.12 (see `.github/workflows/ci.yml`). It does not pass `--red`. Tests that need the network are marked `red` and skipped unless that flag is set. The last local run recorded in the repo is `docs/resultados/tests_python_3.11_3.12.txt`.

## License and contributing

MIT License, Copyright 2026 Daniel Racu. See [LICENSE](LICENSE).

Contributions: [CONTRIBUTING.md](CONTRIBUTING.md). Conduct: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Vulnerabilities: [SECURITY.md](SECURITY.md). History of what is in 0.1.0: [CHANGELOG.md](CHANGELOG.md).

---

# ATLAS

Motor de datos **sin interfaz** que calcula el **sesgo** (Paso 1 del método *Two Mechanical Steps* de Supply & Demand) de 42 futuros reales con informe COT y de los activos sin COT de `universo.yaml` (acciones, cripto). Se usa desde la línea de comandos y devuelve JSON. Reglas vigentes: `2026-12-08-v12`.

Combina tres cosas:

1. **COT (CFTC)**: índice 0-100 de Commercials, fondos y minoristas en 5 ventanas, y la estadística de lo que hizo el precio las veces anteriores que se dio el mismo extremo.
2. **Estacionalidad**: rentabilidad en % por fecha de calendario con 5, 10 y 15 años, con prueba de robustez.
3. **Valoración**: activo frente a DXY, oro, bono a 30 años y tipo a 10 años.

El resultado es **ALCISTA**, **BAJISTA** o **NEUTRAL** (neutral = ese activo no se opera), con una etiqueta de fuerza y la lista de evidencias. Tres maneras de llegar a él:

- **Futuros** (los 42 del catálogo salvo los índices): **solo el COT puede sostener un sesgo**. Sin una estadística COT válida y vigente el resultado es NEUTRAL. Los casos COT que cuentan son los de los **últimos 15 años** (`casos.anios_historia`).
- **Índices** (ES, NQ, YM, RTY, NIY), con el **perfil de índices de Bernd**: el ancla es la **valoración frente a los bonos** (periodo 13). La estacionalidad suma, el COT es solo un aviso y nunca hay sesgo bajista.
- **Activos sin COT** (modo `sin_cot`: acciones, cripto sin futuro en el CME): hay sesgo solo si **estacionalidad y valoración coinciden**, y siempre con el aviso de menor convicción.

**El sesgo BAJISTA vuelve a estar activo** desde la v10, por decisión de Dan, con la misma barra que el alcista. En la v9 estaba desactivado porque no superaba la tasa base; el diagnóstico de la ronda 4 no encontró ninguna asimetría en el código del COT (ver el [informe de la cuarta ronda](docs/INFORME_CAMBIOS_v4.md)). La dirección se refiere al futuro: un par que va al revés que su futuro (USDJPY, USDCAD, USDCHF…) sale con el sesgo invertido.

ATLAS **no envía órdenes** ni se conecta a ningún bróker. Tampoco inventa datos: si falta algo o está atrasado, el factor aparece como `sin_datos` y no vota.

Documentos:

- [docs/INFORME_CAMBIOS_v7.md](docs/INFORME_CAMBIOS_v7.md): sexta ronda (vigente). Las divisas de FRED se quedaban en el 23-nov: causa real y corrección con las publicaciones H.10 de la Fed. Ningún sesgo cambia. Propuesta de interfaz en [docs/frontend/](docs/frontend/README.md).
- [docs/INFORME_CAMBIOS_v6.md](docs/INFORME_CAMBIOS_v6.md): quinta ronda. Contraste de todas las citas con los ficheros del método ([tabla](docs/resultados/ronda5_contraste_referencias.md)), diagnóstico de NQ del 20-nov y tres propuestas con su antes/después, sin aplicar.
- [docs/INFORME_CAMBIOS_v5.md](docs/INFORME_CAMBIOS_v5.md): corrección de la cuarta ronda. Símbolos nuevos, cruces de divisas y dos variantes propuestas y apagadas.
- [docs/INFORME_CAMBIOS_v4.md](docs/INFORME_CAMBIOS_v4.md): cuarta ronda. Universo ampliado y modo sin COT, perfil de índices, casos de 15 años, sesgo bajista reactivado y su diagnóstico, y escaneos y backtest con las reglas v10.
- [docs/INFORME_CAMBIOS_v3.md](docs/INFORME_CAMBIOS_v3.md): tercera ronda. Sesgo bajista desactivado, valoración, interpretaciones probadas, revisión independiente y el backtest con las reglas actuales.
- [docs/INFORME_CAMBIOS_v2.md](docs/INFORME_CAMBIOS_v2.md): qué cambió en la segunda versión y su backtest por periodos.
- [docs/RUTINA_DIARIA.md](docs/RUTINA_DIARIA.md): la tarea diaria (`actualizar` + `estado` + `escanear`) y las semanas con festivo.
- [docs/FUTUROS_RETROAJUSTADOS.md](docs/FUTUROS_RETROAJUSTADOS.md): futuros retroajustados de pago. **No conectados todavía**; qué falta y qué está preparado.
- [docs/INFORME_FINAL.md](docs/INFORME_FINAL.md): informe de la primera versión (qué está verificado y con qué prueba, limitaciones de los datos).

> **Aviso sobre el backtest.** Con las reglas v10, fuera de muestra (2020-2026) el sesgo alcista supera a la tasa base en −0,3 / +1,7 / +0,6 puntos a 4 semanas, 8 semanas y 3 meses, y el bajista en −1,1 / +2,4 / −3,1: todo cabe en su error típico (± 1,8 y ± 2,3). No hay ventaja demostrada. ATLAS sirve como filtro de contexto, no como señal de entrada. Detalle en el [informe de la cuarta ronda](docs/INFORME_CAMBIOS_v4.md).

---

## Instalación

Necesita Python 3.11 o superior y conexión a internet para descargar datos. No hace falta ninguna clave de API.

### Windows (PowerShell)

```powershell
git clone https://github.com/mentriix/atlas.git
cd atlas
py -3 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\atlas actualizar
```

### Linux / macOS

```bash
git clone https://github.com/mentriix/atlas.git
cd atlas
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/atlas actualizar
```

Si activas el entorno (`.venv\Scripts\Activate.ps1` en Windows, `source .venv/bin/activate` en Linux), el comando es simplemente `atlas`. También funciona `python -m atlas`.

### Variables de entorno

| Variable | Para qué | Por defecto |
|---|---|---|
| `ATLAS_DATA_DIR` | Carpeta de la caché local (parquet). Se crea al ejecutar `atlas actualizar`. | `./data` |
| `ATLAS_REGLAS` | Ruta a un `reglas_sesgo.yaml` alternativo. | el del paquete |
| `ATLAS_PROVEEDORES` | Módulos propios que registran proveedores de precios (separados por comas). | ninguno |

---

## Comandos

Todos escriben JSON por la salida estándar, y **todas las salidas llevan `reglas`**: versión y huella del `reglas_sesgo.yaml` usado, su `estado` en el historial y la huella del catálogo.

| Comando | Qué hace |
|---|---|
| `atlas actualizar` | Descarga o actualiza el COT y los precios de todo el catálogo (unos 2 minutos). Con nombres detrás, solo esos activos: `atlas actualizar GC ES`. |
| `atlas estado` | Dice si falta algún informe COT que la CFTC ya ha publicado, la fecha del último disponible, cuándo sale el próximo y si hay precios atrasados. No descarga nada. |
| `atlas sesgo GC` | Sesgo de un activo. Acepta el id, un alias o el símbolo de precio: `atlas sesgo XAUUSD`, `atlas sesgo US500`, `atlas sesgo GC=F`, `atlas sesgo USDJPY`. |
| `atlas sesgo GC --fecha 2024-03-01` | El sesgo tal como se habría visto ese día (solo con lo publicado antes). |
| `atlas sesgo GC --resumen` | Una sola línea de menos de 1 KB: sesgo, fuerza, factores que votan, avisos y fechas de los datos. |
| `atlas escanear` | Todos los activos en una tabla: los 42 futuros y los activos sin COT de `universo.yaml`. Opciones: `--fecha`, `--grupo metales`, `--solo-con-cot`, `--minimo-fuerza debil\|moderado\|fuerte`, `--modo futuros\|sin_cot\|cruce`. |
| `atlas estacional ES --desde 2026-11-26 --hasta 2026-12-23` | Estacionalidad de una ventana concreta, con el retorno de cada año. |
| `atlas probar` | Backtest del propio sesgo con cortes de fecha, separado en periodo de ajuste y de validación. Opciones: activos, `--desde`, `--hasta`, `--paso`. Con todo el catálogo tarda unos 20 minutos. |
| `atlas reglas` | Versión y huella de las reglas y su historial. `--registrar "qué ha cambiado"` añade la versión actual. |
| `atlas activos` | Lista el catálogo con sus códigos CFTC y alias, y el universo ampliado (`universo`). |
| `atlas clasificar xyz:GOLD` | Dice con qué se analiza un símbolo: `modo` (`futuros` o `sin_cot`), `referencia` (el futuro del catálogo), `serie`, `motivo` y `estado`. Un símbolo desconocido da error (código 2), nunca un sesgo. |
| `atlas serve` | Arranca la API local FastAPI (`--host`, `--puerto`; por defecto `127.0.0.1:8765`) con sesgos, setups S&D y velas. Requiere `pip install -e ".[api]"`. `atlas actualizar --intradia` descarga 1H/30m/5m de Yahoo. |

**Códigos de salida:** `0` correcto; `1` hay algo que atender (una descarga falló, algún activo dio error al escanear, `atlas estado` encuentra datos que faltan, o las reglas no están registradas); `2` petición no válida (activo desconocido, fecha mal escrita, opción inexistente, reglas mal escritas). En el caso `2` el JSON lleva un campo `error`, también cuando el fallo es de los argumentos.

**Codificación:** en una terminal el JSON se escribe en UTF-8 legible. Si la salida va a un archivo o a otra orden (tubería), los acentos se escapan (`í`) para que PowerShell o cualquier otro intérprete no los estropee; cualquier lector de JSON los recupera.

**Fecha de corte sin `--fecha`:** es la fecha de hoy en Nueva York. Las barras de precio del día en curso nunca se usan.

### Actualización automática

Lo más simple y seguro es una tarea **diaria** que actualice siempre y compruebe después. Está hecha: [scripts/rutina_diaria.ps1](scripts/rutina_diaria.ps1) (Windows) y [scripts/rutina_diaria.sh](scripts/rutina_diaria.sh) (Linux y macOS) ejecutan `atlas actualizar`, `atlas estado` y `atlas escanear --solo-con-cot`, guardan los tres JSON en `salida/AAAA-MM-DD/` y en `salida/ultimo/`, y devuelven `1` si falta algo. Cómo programarla, a qué hora y qué pasa en las semanas con festivo: [docs/RUTINA_DIARIA.md](docs/RUTINA_DIARIA.md).

```powershell
powershell -ExecutionPolicy Bypass -File scripts\rutina_diaria.ps1
```

```bash
scripts/rutina_diaria.sh
```

- `atlas actualizar` tarda unos 2 minutos y también trae los precios del día, que cambian a diario.
- `atlas estado` no descarga nada. Devuelve `0` si la caché tiene el último informe COT publicado y los precios recientes, y `1` si falta algo.
- **Si prefieres actualizar solo una vez por semana, no lo hagas a ciegas en sábado.** El COT sale los viernes a las 15:30 de Nueva York, pero en semanas con festivo sale el lunes siguiente (6 informes con el calendario de 2026). Ese sábado `atlas estado` dirá «al día» con razón, y si no vuelves a actualizar hasta el sábado siguiente pasarás toda la semana sin el informe nuevo. Programa la siguiente ejecución con `cot.proximo_informe.se_publica_utc`, que `atlas estado` siempre devuelve.
- Si no actualizas, ATLAS no usa datos viejos como si fueran actuales: en cuanto falta un informe ya publicado, el COT pasa a `sin_datos` y el sesgo a NEUTRAL, con un aviso.
- En PowerShell 5.1 no redirijas con `>` (escribe UTF-16) ni con `Out-File -Encoding utf8` (añade un BOM que muchos lectores de JSON rechazan); el guion escribe UTF-8 sin BOM.

---

## Activos y alias

42 activos en 7 grupos (`atlas activos` muestra la lista completa):

| Grupo | Activos (id) | Ejemplos de alias |
|---|---|---|
| divisas | EUR, GBP, JPY, AUD, NZD, CAD, CHF, MXN, DXY | EURUSD, GBPUSD, **USDJPY**, **USDCAD**, **USDCHF**, **USDMXN** |
| metales | GC, SI, PL, PA, HG | XAUUSD, XAGUSD, XPTUSD, XPDUSD, COPPER |
| energia | CL, BZ, NG, HO, RB | USOIL, UKOIL, NATGAS |
| indices | ES, NQ, YM, RTY, NIY | US500, NAS100, US30, US2000, JP225 |
| bonos | ZN, ZB, ZF | TNOTE, TBOND |
| agricolas | ZW, ZC, ZS, ZM, ZL, KC, CC, SB, CT, OJ, LE, GF, HE | WHEAT, CORN, COFFEE, COCOA, SUGAR |
| cripto | BTC, ETH (futuros CME) | BTCUSD, ETHUSD |

Se ignoran los sufijos de bróker (`XAUUSD.m`). Los tickers de rentabilidad (`US10Y`, `US30Y`) **no** son alias de los bonos: van al revés que el precio del futuro.

**Pares invertidos** (en negrita): el COT es del futuro de la divisa (JPY), pero el par se cotiza al revés (USDJPY). Si pides `atlas sesgo USDJPY`:

- `sesgo`, `puntuacion`, `factores` y la `direccion` de cada evidencia vienen **ya invertidos** para el par.
- `sesgo_del_futuro` y `puntuacion_del_futuro` dan los del futuro JPY.
- Los textos de las evidencias, los avisos y los bloques `cot`, `estacionalidad`, `valoracion` y `divergencia_fondos` describen el **futuro**. El campo `par_invertido` lo recuerda.

En `atlas estacional USDJPY`, todo describe el futuro y se añade `direccion_del_par`. `atlas escanear` describe siempre el futuro y marca las filas afectadas con `pares_invertidos`.

El catálogo está en [atlas/catalogo.yaml](atlas/catalogo.yaml).

---

## Universo ampliado: acciones, cripto, Hyperliquid y CFD

`atlas/universo.yaml` añade lo que no es uno de los 42 futuros. `catalogo.yaml` sigue siendo solo de futuros con informe COT.

**Regla de clasificación** (decisión de Dan; Bernd analiza en el futuro y ejecuta en el CFD):

- Si el activo tiene un futuro con informe COT en el catálogo, se analiza en **modo `futuros`** con ese futuro: oro, `XAUUSD` y `xyz:GOLD` → GC; `US500` y `xyz:SP500` → ES; `BTC` → el futuro de Bitcoin del CME. Hyperliquid es solo lugar de ejecución.
- Si no, **modo `sin_cot`**: acciones (`AAPL`, `xyz:TSLA`), índices sin futuro COT en el catálogo (`GER40`, con la serie `^GDAXI` y solo largos) y cripto sin futuro en el CME (`SOL`, `XRP`, `BNB`, `DOGE`, `ADA`, `TRX`, `HYPE`).
- Un perpetuo que va al revés que su futuro lleva `invertido: true`: `xyz:JPY` cotiza USDJPY y se da invertido respecto al futuro JPY, igual que el alias `USDJPY`.
- **Modo `cruce`** (cruces de divisas sin futuro: `AUDJPY`, `EURJPY`). Se calcula el sesgo de los futuros de las dos patas, y el cruce tiene sesgo **solo si las dos lo tienen y en direcciones contrarias**: base alcista y cotizada bajista dan cruce ALCISTA; al revés, BAJISTA. Si una pata es neutral o las dos van en la misma dirección, NEUTRAL con `cruce_una_pata_neutral`, `cruce_las_dos_patas_neutrales` o `cruce_las_dos_patas_en_la_misma_direccion`. La fuerza es la de la pata más débil (`sesgo_cruce`). Respaldo: manual de NEO 2.1.4 («se leen los COT de las dos divisas») y su ejemplo de AUDJPY del 25-nov.
- **CFD de las cuentas de fondeo** (FundedNext e IQ Capital). Están los símbolos de la lista pública de FundedNext (fundednext.com/symbols, leída el 8-dic) que tienen un futuro con COT detrás, con `ejecucion: [cfd]`:
  - en modo `futuros`, 20 símbolos: 8 pares con el dólar (`EURUSD`… y, invertidos, `USDCAD`, `USDCHF`, `USDJPY`, `USDMXN`), 5 índices (`SPX500`, `NDX100`, `US30`, `US2000`, `JPN225`), 5 materias primas (`XAUUSD`, `XAGUSD`, `XPTUSD`, `USOUSD`, `UKOUSD`), `BTCUSD` y `ETHUSD`. En `atlas escanear` salen en `tambien_como` / `tambien_como_invertido` de su futuro;
  - en modo `cruce`, 21 cruces: `AUDJPY`, `EURJPY` y 19 más (`EURGBP`, `GBPJPY`, `NZDJPY`…);
  - en modo `sin_cot`, los que ya estaban, con `cfd` añadido: `GER40` (alias `GER30`, el nombre en FundedNext), `XRP`, `ADA`, `DOGE` (alias `DOGUSD`), `AAPL` y `xyz:TSLA`.

  Quedan fuera los CFD sin futuro con COT: pares con SGD, NOK, CNH, DKK, HUF o ZAR; UK100, FRA40, EUSTX50, ESP35, AUS200, HK50 y NIFTY50; LTC, LNK, XLM y XMR, y el resto de acciones. IQ Capital no publica su lista de CFD.
- Un activo con futuro COT **no puede** estar en `universo.yaml` en modo `sin_cot`: ATLAS rechaza el archivo al cargarlo si el símbolo o un alias está en el catálogo, o si su `serie` es la de un futuro del catálogo.

Cada entrada lleva `simbolo`, `nombre`, `grupo`, `alias`, `modo`, `referencia` (modo futuros), `serie` (modo sin_cot), `ejecucion` (`hyperliquid`, `cfd`; informativo) y `estado`:

- `confirmado`: los símbolos de Hyperliquid se comprobaron el 2026-12-07 contra su API pública, y las series de Yahoo con una descarga completa.
- `pendiente_de_confirmar`: no se calcula. `atlas sesgo` devuelve `sin_datos` con `motivo: pendiente_de_confirmar`. Hoy no queda ninguno: `HYPE` se confirmó el 8-dic, porque los cierres diarios de `HYPE32196-USD` en Yahoo coinciden con los de Hyperliquid (razón mediana 1,0001, correlación 0,999).

**Modo `sin_cot`** (bloque `sesgo_sin_cot` de las reglas): estacionalidad (15 años y robustez, igual que en futuros) y valoración (las mismas referencias y `min_referencias`).

- **Hay sesgo solo si las dos votan y coinciden.** La estacionalidad nunca decide sola [Bernd B5, B13]. Respaldo: el equipo opera acciones y ETF con estacionalidad y valoración alineadas (manual de NEO, 2.1.4) y Dan lo confirmó el 2-nov-2026.
- Si falta una, sale NEUTRAL con un `motivo_neutral` explícito: `sin_cot_solo_estacionalidad`, `sin_cot_solo_valoracion`, `sin_cot_sin_evidencia` o `sin_cot_estacionalidad_y_valoracion_se_contradicen`.
- Fuerza con la misma escala de puntos que los futuros y tope `fuerza_maxima: moderado`. Con los pesos por defecto (1 y 1), un sesgo sin COT es siempre **débil** (2 puntos).
- Siempre lleva el aviso «sin_cot: sesgo de menor convicción».
- La salida dice `modo: sin_cot`, `cot: no_aplica` y `divergencia_fondos: no_aplica`, y nunca hay factor `cot`.
- Las cripto tienen menos de 15 años de historia en Yahoo (SOL desde 2020, HYPE desde 2024, el resto desde 2017), así que su estacionalidad sale `sin_datos` y no pueden tener sesgo.
- **Variante propuesta y apagada** (`sesgo_sin_cot.estacionalidad_con_menos_anios: {activo: false, min_anios: 4}`): con `activo: true`, si una serie no tiene 15 años, la estacionalidad se calcula con los que tenga (al menos 4), exigiendo todos esos años y la misma robustez. Sale marcada `menor_robustez` y con un aviso. Pendiente de que Dan decida.

## Cómo se decide el sesgo

Las reglas están en un único archivo legible: [atlas/reglas_sesgo.yaml](atlas/reglas_sesgo.yaml). Se pueden cambiar sin tocar código; una regla mal escrita da un error claro al arrancar.

| Factor | Cuándo vota | Puntos |
|---|---|---|
| COT | Hay al menos una estadística válida y vigente, y todas apuntan al mismo lado | 2 |
| COT reforzado | Además, Commercials y minoristas coinciden | +1 |
| Valoración | Infravalorado o sobrevalorado con 2 votos o más, sin conflicto (BONOS y TIPOS cuentan como un voto) | 1 |
| Estacionalidad | Estado `valida` | 1 |

- Los puntos se suman con signo (alcista +, bajista −).
- **Solo el COT sostiene un sesgo.** Sin COT el resultado es NEUTRAL, con motivo `sin_evidencia_cot` si valoración o estacionalidad votaban, o `la_estacionalidad_nunca_decide_sola`.
- Si el COT y la valoración votan en direcciones opuestas: NEUTRAL.
- Hace falta una puntuación neta de 2 para dar sesgo. Una estacionalidad válida en contra resta 1: COT (2) con estacionalidad contraria queda en 1 y sale NEUTRAL.
- Índices bursátiles: solo ALCISTA o NEUTRAL, y con el perfil de índices (abajo).
- Una divergencia de fondos es un aviso y no cambia la puntuación.
- Sesgo bajista: las mismas reglas y la misma puntuación mínima que el alcista (`sesgo.bajista`).

**Perfil de índices** (`perfil_indices`, activo): en ES, NQ, YM, RTY y NIY el Paso 1 no es el COT sino la valoración frente a los tipos de interés y los bonos [Bernd B9; p13, p14, p49 y p64 de `bernd-youtube-aprendizajes.md`]. El orden «bonos primero» es interpretación: p49 (2023) llama a los bonos «usually the primary asset» y p14 (2026) habla de los tipos.

- Decide la valoración frente a **BONOS** con periodo **13**. Si no hay dato de bonos, decide la de **TIPOS**. DXY y oro se calculan y se muestran, pero no votan.
- Infravalorado (−75 o menos): 2 puntos, ALCISTA débil. Con estacionalidad válida a favor: moderado. La estacionalidad en contra no resta.
- Sin infravaloración: NEUTRAL (`indices_sin_valoracion_a_favor`). Sobrevalorado: NEUTRAL (`el_metodo_no_vende_indices_en_corto`).
- El COT no ancla ni resta: aparece en `avisos`.
- El **ciclo electoral** de EE. UU. (fase del año y ventanas del YAML con su fuente) sale en `ciclo_electoral`. Es solo informativo (`vota: false`); las cifras de sus ventanas coinciden con p15 y p81 de `bernd-youtube-aprendizajes.md` y ATLAS no las ha recalculado. Entre el 10 y el 17 de diciembre de un año de midterm se solapan la ventana de compra y la de venta: sale `conflicto` y no votaría aunque se activara.
- Sin dato de bonos ni de tipos: NEUTRAL con `indices_sin_dato_de_valoracion`. Con el perfil, las divergencias de fondos (que salen del COT) tampoco votan.
- Con `activo: false` los índices se calculan como cualquier futuro (v9).

**La fuerza** (2 = débil, 3 = moderado, 4 o más = fuerte) es una etiqueta **descriptiva** de cuántos factores se alinean. No es una medida de fiabilidad: en el backtest «fuerte» no acierta más que «moderado». Por eso `atlas escanear` no ordena por fuerza.

### Versión de las reglas

Cada cambio en `reglas_sesgo.yaml` debe subir `version`. El historial está en [atlas/reglas_historial.yaml](atlas/reglas_historial.yaml):

```bash
# 1. edita reglas_sesgo.yaml y sube `version`
atlas reglas                                   # estado: version_sin_registrar
atlas reglas --registrar "min_casos pasa de 6 a 8"
```

Si cambias las reglas sin subir la versión:

- `atlas reglas` devuelve `cambiadas_sin_subir_version` (código 1) y se niega a registrar; los tests fallan.
- **Todas las salidas lo delatan:** `reglas.estado` pasa a `cambiadas_sin_subir_version` y `atlas sesgo` añade como primer aviso «REGLAS MODIFICADAS sin subir la versión» (las demás salidas llevan el mismo texto en `aviso_reglas`). En `--resumen` aparecen `reglas_estado` y una `reglas_sha` distinta.

ATLAS avisa pero no se niega a calcular: así puedes probar reglas alternativas con `ATLAS_REGLAS` sin registrar nada.

La versión cubre solo `reglas_sesgo.yaml`. El catálogo también cambia resultados (símbolos, retrasos de publicación: `retraso_dias` en días naturales y `retraso_habiles` en días hábiles para las series que FRED publica más tarde), por eso cada salida lleva además `reglas.catalogo_sha256`. Los cambios en el código (por ejemplo, las reglas de roll) quedan en el historial de git.

---

## Interpretaciones pendientes de validar con las reglas exactas del método

Lo siguiente lo he decidido yo porque el encargo no lo fijaba. Cada punto está en `reglas_sesgo.yaml` (la clave va entre paréntesis) y se cambia sin tocar código.

### COT

| # | Qué | Valor actual | Alternativas |
|---|---|---|---|
| 1 | Cuándo nace un caso histórico (`casos.nace`) | «entrada»: el primer informe en que el índice entra en el extremo (el anterior no lo estaba). Mientras el extremo dura no nacen casos | «cada_informe»: cuenta cualquier informe en extremo (**probado: +2,1 frente a +3,6, no mejora**); contar cada nuevo máximo/mínimo del índice dentro del extremo (no programado) |
| 2 | Cuándo nace la señal actual y cuándo caduca (`casos.caducidad`) | Nace con la publicación del primer informe del extremo actual. **No se renueva mientras el extremo persiste.** Caduca cuando pasa el horizonte desde esa fecha | Renovarla con cada informe que siga en extremo (`casos.nace` = «cada_informe»; **probado: +2,1, no mejora**); no caducar mientras dure el extremo (`casos.caducidad` = `false`; **probado: +2,3, no mejora**); renovarla si el índice marca un nuevo extremo (no programado) |
| 3 | Salir del extremo y volver a entrar | Si la reentrada llega antes de que termine el horizonte de la señal anterior, sigue contando la fecha de la anterior (igual que la muestra histórica, que no admite solapes) | Tratar toda reentrada como señal nueva |
| 4 | Horizontes (`casos.horizontes`, `casos.unidad_horizonte`) | 28, 56 y 91 días de **calendario** desde la entrada | 20, 40 y 65 sesiones (`unidad_horizonte` = «sesiones»; **probado: +2,6, no mejora**); 30, 60 y 90 días (**probado: +2,4, no mejora**); otros horizontes |
| 5 | Entrada de cada caso | Primer cierre con fecha posterior al día de publicación (normalmente el lunes) | El cierre del propio viernes de publicación; la apertura del lunes |
| 6 | Ventanas del índice (`cot.ventanas`) | 26, 52, 104 y 156 semanas y todo el histórico. Una ventana necesita el 80 % de sus informes (`fraccion_minima_muestra`) | Ventanas por número de informes; otro mínimo de muestra |
| 7 | Tras un hueco de informes (`casos.hueco_max_dias`) | Más de 21 días sin informe: no se sabe si el extremo ya existía, así que no nace caso ni cuenta la señal | Tratarlo como entrada nueva |
| 8 | Huecos de precios (`max_espera_entrada_dias`, `tolerancia_salida_dias`) | El caso se descarta si el primer cierre tarda más de 10 días o si no hay cierre a menos de 7 días del final del horizonte | Otros márgenes |
| 9b | Ventana de casos (`casos.anios_historia`) | Solo cuentan los casos nacidos en los **15 años** anteriores a la fecha de corte (decisión de Dan, citando a Bernd; los vídeos citados no están en los ficheros del método: sin contrastar). «Nacido» = fecha de publicación del informe que abrió el caso | Todo el histórico (vacío; era lo de la v9); la fecha del informe en vez de la de publicación |
| 9 | Conflicto dentro del COT | Si hay estadísticas válidas en las dos direcciones, el COT no vota | Que mande Commercials; que gane el lado con más estadísticas |

**Filas 1, 2 y 4, comprobadas con el backtest.** Cada alternativa se probó cambiando una sola clave de las reglas, en el periodo de ajuste 2012-2019 (ojo: `casos.nace` = «cada_informe» cambia a la vez las filas 1 y 2; la prueba limpia de la fila 2 es la de la caducidad). La cifra es el exceso de acierto del sesgo alcista sobre la tasa base, en puntos porcentuales, media de los horizontes de 4 semanas, 8 semanas y 3 meses (error típico: 1,5). La regla actual da +3,6 y ninguna alternativa la mejora, así que no se cambia nada. Las diferencias son del tamaño del error típico: el backtest no demuestra que la regla actual sea mejor, solo que no hay motivo para cambiarla. Tampoco dice cuál es la regla «auténtica» del método. La comprobación única con 2020-2026 está en el [informe de la tercera ronda](docs/INFORME_CAMBIOS_v3.md); los números de cada variante, en `docs/resultados/ronda3_ajuste_2012_2019_variantes_cot.json`, y sus reglas exactas, en `docs/resultados/ronda3_variantes/`.

### Divergencias de fondos

| # | Qué | Valor actual | Alternativas |
|---|---|---|---|
| 10 | Qué es un giro (`divergencias.radio_sesiones`) | Máximo o mínimo diario que ninguna de las 10 sesiones anteriores ni posteriores supera | 5 sesiones (más giros, más ruido); 15 o 20 (menos giros, se confirman más tarde) |
| 11 | Qué dos giros se comparan (`separacion_min_dias`, `busqueda_dias`) | El último giro y el anterior más cercano separado al menos 21 días, dentro de los últimos 270. Si entre ambos hay un giro más extremo, no hay divergencia | Comparar siempre giros consecutivos; otra separación mínima |
| 12 | Alineación con el COT (`alineacion_max_dias`) | El informe cuya fecha (martes) esté a 4 días o menos del giro | El informe publicado inmediatamente después del giro |
| 13 | Vigencia (`vigencia_dias`) | 56 días desde el segundo giro, y solo mientras el precio no lo supere | Otra duración |
| 14 | Peso (`divergencias.peso`) | 0: es un aviso y no puntúa | Que sume o reste puntos |

### Estacionalidad

| # | Qué | Valor actual | Alternativas |
|---|---|---|---|
| 15 | Ventana por defecto (`ventana_dias`) | Las próximas 4 semanas (28 días) desde la fecha de corte | 2, 6 u 8 semanas |
| 16 | Dirección (`min_acierto`, `principal`) | Alcista si al menos el 60 % de los 15 años sube y la media es positiva (bajista al revés) | Otro umbral (70 %, 75 %); usar la mediana; decidir con 10 años |
| 17 | Criterio de robustez (`desplazamientos`, `min_acierto_robustez`, `fallos_permitidos`) | Se repite moviendo la ventana −6, −3, +3 y +6 días. Un desplazamiento «falla» si la media cambia de signo o el acierto baja del 50 %. Con un solo fallo es frágil y no vota | Exigir el mismo 60 % en todos los desplazamientos; permitir un fallo; mover solo ±3 |
| 18 | Contradicción entre históricos (`contradiccion_anula`) | Si 5 o 10 años dan la dirección contraria a 15, se ignora | Exigir que los tres coincidan (hoy basta con que no se contradigan) |
| 19 | «Dos ventanas de la misma semana se anulan» (`subventana_dias`) | Se calcula también la ventana de **14 días** que empieza el mismo día; si da la dirección contraria, se ignora | Otra duración; comparar con la ventana que empieza una semana después |
| 20 | Años mínimos (`min_anios`) | 5 de 5, 8 de 10 y 12 de 15 | Exigir todos |

### Valoración

| # | Qué | Valor actual | Alternativas |
|---|---|---|---|
| 21 | Barras del min-max (`barras_normalizacion`) | 250 | 100 (el del indicador original); 500 |
| 22 | Referencias que votan y cuántos votos hacen falta (`referencias`, `min_referencias`) | DXY, oro, bono (ZB) y tipo a 10 años; hacen falta 2 votos | Exigir 3; que baste 1 |
| 23 | Tipo a 10 años invertido (`referencias.TIPOS.invertir`) | Se compara con el inverso exacto del tipo (1/tipo), para que vaya en el mismo sentido que el bono | No usarlo. **Ojo:** el ROC de un tipo es mucho más volátil que el de un precio, así que este componente refleja sobre todo el movimiento del tipo |
| 23b | Un solo voto entre BONOS y TIPOS (`grupos_de_voto`) | El bono a 30 años y el tipo a 10 años invertido llevan casi la misma información: cuentan como un voto entre los dos. Para decidir hace falta además DXY u oro | Sin grupos (cada referencia, un voto); agrupar otras referencias |
| 24b | Valoración de los índices con el perfil (`perfil_indices.valoracion.referencias`, `perfil_indices.pesos`) | Decide la primera referencia con dato de la lista [BONOS, TIPOS], con periodo 13; pesa 2 (sola da un sesgo débil) y la estacionalidad 1, sin restar. Choca en parte con p13, p14 y p64 (tipos): propuesta P4 del informe v6 | Que cuenten también DXY y oro (p49 los cita como secundarios); exigir bonos y tipos a la vez; otros pesos |
| 24 | Conflicto entre referencias | Si hay referencias en los dos lados, no vota | Que gane la mayoría |

### Sesgo final

| # | Qué | Valor actual | Alternativas |
|---|---|---|---|
| 25 | Pesos de la puntuación (`sesgo.pesos`) | COT 2, refuerzo +1, valoración 1, estacionalidad 1 | Cualquier otro reparto |
| 26 | Quién puede sostener un sesgo (`sesgo.anclas`) | Solo el COT | `[cot, valoracion]`: valoración + estacionalidad darían sesgo débil sin COT |
| 27 | Estacionalidad en contra (`estacionalidad_puede_restar`) | Resta 1 y puede dejar el sesgo en NEUTRAL. Choca en parte con p5 y p6 («tempers it. It does not reverse»): propuesta P1 del informe v6 | `false`: solo suma cuando va a favor |
| 28 | COT contra valoración (`cot_contra_valoracion_neutral`) | NEUTRAL aunque el COT sume más. Fuera de índices Bernd ya no usa la valoración como motor (p1, p46): propuesta P2 del informe v6 | `false`: la valoración contraria solo resta |
| 29 | Mínimo para dar sesgo y niveles (`minimo_para_sesgo`, `fuerza`) | 2 puntos; débil 2, moderado 3, fuerte 4 | Otros umbrales (el backtest no respalda la escala actual) |
| 29d | El retail solo no sostiene un sesgo (`sesgo.cot_exige_commercials`) | **Apagado** (variante propuesta, pendiente de Dan): hoy los minoristas solos pueden sostener un sesgo | Encenderla («true»): sin ninguna estadística de Commercials que cuente, las de minoristas no cuentan (ni alcista ni bajista). El método **no** la respalda: «One voice is not two» (p4): con un solo grupo en extremo el sesgo existe, con convicción moderada |
| 29e | Fuerza de un cruce (`sesgo_cruce.fuerza`) | La de la pata más débil | Otra combinación |
| 29c | Activos sin COT (`sesgo_sin_cot.pesos`, `fuerza_maxima`) | Valoración 1 y estacionalidad 1: con las dos a favor, 2 puntos (débil); tope moderado | Pesos más altos (moderado con las dos); techo de clase por activo |
| 29b | Sesgo bajista (`sesgo.bajista`) | **Permitido**, con el mismo mínimo que el alcista (2), por decisión de Dan (ronda 4). La prueba espejo demuestra que la parte COT del código (índices, casos y señales) es simétrica; no cubre estacionalidad, valoración ni divergencias. Los bajistas sostenidos solo por minoristas son los que peor rinden en la validación (−9,7 ± 4,0), pero en el ajuste no se distinguen del ruido (−2,3 ± 3,5). Cambiarlo es una decisión pendiente de Dan | Desactivarlo (`permitido: false`, como en la v9); que los minoristas solos no sostengan un sesgo (cambiaría también los alcistas) |
| 30 | Frescura (`frescura`) | Precios con más de 10 días de retraso, o un informe COT publicado que falta: el factor no vota | Otros márgenes |

### Datos y backtest

Estas tres no están en `reglas_sesgo.yaml` (viven en el catálogo o en el código), pero también son decisiones mías:

| # | Qué | Valor actual | Alternativas |
|---|---|---|---|
| 31 | Con qué precios se miden los casos y la estacionalidad | Contado cuando existe (índices, divisas, Bitcoin y Ether) y el futuro continuo en el resto | Medir siempre sobre el futuro; medir todo sobre futuros retroajustados de pago |
| 32 | Ajuste de roll de los futuros de Yahoo | Heurística propia: dentro de la ventana de calendario de cada contrato, el primer hueco de apertura mayor que 1 ATR (3 ATR en metales, divisas y bonos) se toma por cambio de contrato y se retroajusta por ratio. Es parcial | Una serie retroajustada del proveedor; no ajustar |
| 33 | Convenciones del backtest | Un corte cada 28 días; entrada en el primer cierre desde el corte; acierto = signo del retorno; tasa base por activo y periodo, solo en cortes con COT | Cortes semanales; excluir de la tasa base los cortes con señal; medir por señal COT en vez de por corte |

Las dos decisiones con más efecto en los resultados son la **2** (no renovar la señal mientras persiste el extremo) y la **4** (horizontes), porque definen qué es una señal COT viva.

---

## Qué significa cada campo del JSON de `atlas sesgo`

### Cabecera

| Campo | Significado |
|---|---|
| `activo`, `nombre`, `grupo` | Activo del catálogo o de `universo.yaml`. |
| `modo` | `futuros`, `sin_cot` o `cruce`. |
| `patas` | Solo en cruces: sesgo, fuerza, puntuación y motivo de cada pata (futuro de la base y de la cotizada). |
| `clasificacion` | Con qué se analiza lo pedido: `modo`, `referencia` (el futuro), `serie`, `motivo`, `estado`, `ejecucion` y `origen` (`catalogo` o `universo`). |
| `perfil`, `ciclo_electoral` | Solo en índices con el perfil activo: referencia de valoración que decide, periodo, y la fase del ciclo electoral con sus ventanas. |
| `solicitado` | El nombre que escribiste (id o alias). |
| `fecha_corte` | Día para el que se calcula. Solo se usan precios **anteriores** a ese día e informes COT **ya publicados**. |
| `es_historico` | `true` si usaste `--fecha`. |
| `sesgo` | `ALCISTA`, `BAJISTA` o `NEUTRAL`. |
| `fuerza` | `fuerte`, `moderado` o `debil` (vacío si es neutral). Etiqueta descriptiva. |
| `puntuacion` | Suma de puntos de los factores (positiva = alcista para el nombre solicitado). |
| `motivo_neutral` | Por qué es neutral: `sin_evidencia`, `sin_evidencia_cot`, `la_estacionalidad_nunca_decide_sola`, `puntuacion_insuficiente`, `cot_y_valoracion_se_contradicen`, `el_metodo_no_vende_indices_en_corto`, `sesgo_bajista_desactivado`, `bajista_exige_mas_evidencia`, `indices_sin_valoracion_a_favor` e `indices_sin_dato_de_valoracion` (perfil de índices), `cruce_una_pata_neutral`, `cruce_las_dos_patas_neutrales`, `cruce_las_dos_patas_en_la_misma_direccion`, `cruce_pata_sin_datos` (cruces), `sin_cot_solo_estacionalidad`, `sin_cot_solo_valoracion`, `sin_cot_sin_evidencia`, `sin_cot_estacionalidad_y_valoracion_se_contradicen`, `pendiente_de_confirmar`. |
| `sesgo_sin_restriccion` | Solo cuando una restricción ha dejado el sesgo en neutral (los índices no se venden en corto; o el bajista, si se desactiva): lo que habría salido sin ella. En un par invertido ya viene dado para el par. |
| `factores` | Los factores que han votado, con su dirección y sus puntos. |
| `evidencias_respecto_a` | Dirección respecto a la que se clasifican las evidencias (útil cuando el sesgo es neutral). `null` si no hay ninguna dirección clara. |
| `evidencias_a_favor` / `evidencias_en_contra` | Evidencias que cuentan, cada una con `factor`, `direccion` y un `texto` legible. Las del COT van agrupadas por grupo y ventana, con sus horizontes. |
| `evidencias_sin_clasificar` | Evidencias válidas cuando no hay dirección de referencia (por ejemplo, COT en conflicto). |
| `avisos` | Lo que conviene saber pero no puntúa: divergencias de fondos, estacionalidad frágil, extremos sin estadística válida, datos atrasados, serie de futuros con ajuste de roll solo parcial. |
| `nota_activo` | Aclaración del catálogo (si la hay). |
| `par_invertido`, `sesgo_del_futuro`, `puntuacion_del_futuro` | Solo al pedir un par invertido. |
| `reglas` | `version` y `sha256` del `reglas_sesgo.yaml` usado, `estado` (`registrada` si coinciden con el historial) y `catalogo_sha256`. |

### `datos`

| Campo | Significado |
|---|---|
| `cot_informe` | Fecha (martes) del último informe COT usado. |
| `cot_publicado` | Día en que la CFTC lo publicó. |
| `precio_hasta` / `precio_fuente` / `calidad_precio` | Última barra, origen y tipo de la serie del futuro (valoración y divergencias). |
| `cierres_hasta` / `cierres_fuente` / `calidad_cierres` | Lo mismo para la serie de estacionalidad y casos (contado si existe). |

Tipos de serie (`calidad_*`):

- `contado`
- `futuro_retroajustado_por_el_proveedor`: serie de un proveedor que ya la entrega bien ajustada (ver «Enchufar otro proveedor de precios»).
- `futuro_continuo_ajuste_parcial_de_roll`: energía, granos, softs y carnes. ATLAS retroajusta los saltos de roll que detecta; en petróleo y granos queda un residuo. **El JSON lleva un aviso.**
- `futuro_continuo_curva_plana_casi_sin_ajuste_de_roll`: metales, bonos y los futuros de divisas e índices. El salto es menor que el ruido diario y casi nunca se ajusta. (En divisas e índices solo aparece en `calidad_precio`: sus casos y su estacionalidad se miden sobre el contado.)
- `futuro_continuo_sin_ajuste_de_roll`: un futuro sin regla de roll. Hoy solo los futuros de Bitcoin y Ether, y solo en `calidad_precio` (sus cierres son el contado). Si fuera la serie de cierres de un activo, su estacionalidad no votaría.

### `cot`

| Campo | Significado |
|---|---|
| `estado` | `con_evidencia` (vota), `sin_extremo`, `sin_evidencia_valida` (hay extremo pero ninguna estadística pasa los filtros o todas han caducado), `conflicto` o `sin_datos`. |
| `motivo` | Si es `sin_datos`: `cot_no_descargado`, `cot_atrasado` (falta el informe que la CFTC ya ha publicado; `informe_esperado` dice cuál), `sin_precios_para_medir_casos` o `cierres_atrasados`. |
| `direccion`, `reforzado` | Dirección del COT. `reforzado` = Commercials y minoristas tienen estadística válida en la misma dirección. |
| `informe`, `publicado`, `origen_publicacion` | Informe usado, su fecha de publicación y cómo se obtuvo esa fecha (`regla_viernes`, `regla_festivo`, `oficial_especial`, `oficial_revision`, `revision_detectada`, `estimacion_conservadora`). |
| `grupos.<grupo>.neto` / `cambio_neto` | Posición neta en contratos y variación semanal. Grupos: `commercials`, `fondos`, `minoristas`. |
| `grupos.<grupo>.indices` | Índice 0-100 en cada ventana: `6M`, `1A`, `2A`, `3A`, `MAX` (todo el histórico). |
| `grupos.<grupo>.extremos` | Ventanas en extremo: `largo` (índice ≥ 80) o `corto` (≤ 20). |
| `grupos.<grupo>.ventanas_en_extremo` | En cuántas de las 5 ventanas hay extremo largo y corto (`de` = ventanas con datos). |
| `casos[]` | Una fila por grupo, ventana en extremo y horizonte: |
| ↳ `senal_desde`, `semanas_en_extremo` | Fecha desde la que cuenta la señal y cuánto dura el extremo actual. |
| ↳ `horizonte`, `vence` | `4s`, `8s` o `3m`, y el día en que esa estadística caduca. |
| ↳ `casos`, `acierto`, `mov_medio` | Veces que se dio antes ese extremo en esa ventana, fracción de aciertos y movimiento medio a favor (0,0113 = +1,13 %). |
| ↳ `valida` | Pasa los tres filtros: ≥ 6 casos, ≥ 60 % de acierto y media a favor. |
| ↳ `caducada` | El horizonte ya pasó desde que nació la señal. |
| ↳ `cuenta` | `valida`, no `caducada` y con inicio conocido: solo estas son evidencia. |
| ↳ `motivo` | Por qué no es válida (`menos_de_6_casos`, `acierto_menor_de_60`, `movimiento_medio_en_contra`, `inicio_incierto`). |

### `divergencia_fondos`

`estado` general: `ok`, `sin_datos` o `sin_rango_diario` (el proveedor no da máximos y mínimos diarios reales para ese activo: platino, paladio y Nikkei).

Dentro, `alcista` (precio con mínimo más bajo y fondos con mínimo más alto) y `bajista` (al revés). Cada una lleva los dos giros (`fecha`, `precio`, `fondos_neto`, `informe`) y su `estado`: `vigente`, `superada` (el precio ya ha ido más allá del segundo giro), `antigua` o `pendiente_de_informe`. Solo la vigente genera aviso. Si aparece `precios_retroajustados_por_roll`, los precios de los giros están en términos del contrato actual y no coinciden con un gráfico sin ajustar.

### `estacionalidad`

| Campo | Significado |
|---|---|
| `desde`, `hasta` | Ventana analizada (por defecto, las próximas 4 semanas). |
| `estado` | `valida` (vota), `fragil`, `contradictoria`, `anulada`, `sin_ajuste_de_roll`, `neutral` o `sin_datos`. |
| `direccion`, `anios_a_favor`, `anios_total`, `media` | Resultado con el histórico principal (15 años). |
| `anios_usados` | Primer y último año de la muestra (por ejemplo `2011-2025`). |
| `historicos` | Subidas, bajadas, media y dirección con 5, 10 y 15 años. |
| `robustez[]` | El mismo cálculo moviendo la ventana −6, −3, +3 y +6 días, y si `funciona`. |
| `subventana` | Ventana corta (14 días) que empieza el mismo día. |

### `valoracion`

| Campo | Significado |
|---|---|
| `estado` | `infravalorado` (alcista), `sobrevalorado` (bajista), `en_rango`, `conflicto` o `sin_datos` (con `motivo`, por ejemplo `precios_atrasados`). |
| `componentes.<REF>.valor` | De −100 a +100 frente a `DXY`, `ORO`, `BONOS` (ZB) y `TIPOS` (DGS10, invertido). ≤ −75 infravalorado; ≥ +75 sobrevalorado. |
| `componentes.<REF>.vota`, `invertida` | Si esa referencia cuenta para la dirección y si se compara con su inverso (1/x). |
| `infravalorado_frente_a` / `sobrevalorado_frente_a` | Referencias en extremo en cada lado. |
| `votos` | Votos en cada lado y cuántos hacen falta (`necesarios`). BONOS y TIPOS cuentan como un solo voto entre los dos. |

---

## Campos de los demás comandos

**`atlas sesgo --resumen`** (una línea, menos de 1 KB): `activo`, `solicitado`, `fecha_corte`, `sesgo`, `fuerza`, `puntuacion`, `motivo_neutral`, `sesgo_del_futuro` (solo en pares invertidos), `factores` (nombre → dirección), `cot_estadisticas_validas`, `datos` (`cot_informe`, `cot_publicado`, `precio_hasta`, `cierres_hasta`), `reglas` (la versión, como texto), `reglas_sha` (primeros 8 caracteres de la huella), `reglas_estado` (solo si las reglas no están registradas), `recortado` (solo en el caso extremo de que ni quitando todos los avisos quepa en 1 KB), `avisos_total` y `avisos`. Si no cabe, los avisos se acortan y después se quitan los últimos; `avisos_total` dice cuántos había.

**`atlas escanear`**: `fecha_corte`, `con_sesgo`, `total`, `analizados`, `filtros`, `orden`, `errores` y `activos[]`. Cada fila, en este orden: `activo`, `nombre`, `grupo`, **`cot_estadisticas_validas`**, `cot` (dirección o estado), **`evidencias`** (una línea por evidencia que cuenta), `estacionalidad`, `valoracion`, y después la etiqueta: `sesgo`, `puntuacion`, `fuerza`, `motivo_neutral`; por último `avisos` (cuántos), `cot_informe`, `precio_hasta` y, en divisas, `pares_invertidos`. Orden de las filas: con sesgo primero y, dentro, por estadísticas COT válidas. Es un orden de lectura, no de fiabilidad: el backtest tampoco respalda que más estadísticas válidas acierten más.

**`atlas estado`**: `al_dia`, `accion`, `cot` (`al_dia`, `informe_esperado`, `informe_esperado_publicado`, `ultimo_disponible`, `mas_atrasado`, `faltan`, `sin_descargar`, `proximo_informe`) y `precios` (`al_dia`, `ultima_barra`, `mas_atrasada`, `atrasadas`, `sin_descargar`).

**`atlas estacional`**: los campos de `estacionalidad` más `serie`, `calidad_serie`, `fecha_corte`, `anios_usados` (lista) y `retorno_por_anio`. Es el mismo cálculo que usa `atlas sesgo`, con los mismos controles de datos atrasados y de roll.

**`atlas probar`**: resultado de todo el intervalo y, en `periodos`, el de cada periodo (`ajuste`, `validacion`). En cada uno: `resultado` (por dirección y `TODOS`), `por_fuerza`, `por_grupo`, `por_activo`, `por_composicion` (qué factores votaron), `por_estadisticas_cot`, `por_direccion_y_puntos` (acumulado: «BAJISTA_3+» son los bajistas con 3 puntos o más), `por_direccion_y_grupo`, `por_direccion_y_composicion` y `tasa_base_por_activo`. Los horizontes a los que se mide son los de `backtest.horizontes_evaluacion`. Cada celda lleva `senales`, `acierto`, `acierto_esperado` (lo que habría acertado esa dirección sin señal en los mismos activos y periodo), `exceso` (la diferencia: lo único que aporta el sesgo), `error_tipico`, `mov_medio` y `mediana`. Lee siempre `advertencias`.

**`atlas reglas`**: `version`, `sha256`, `archivo`, `estado` (`registrada`, `version_antigua`, `version_sin_registrar`, `cambiadas_sin_subir_version`) e `historial`.

**`atlas activos`**: `total` y `activos[]`.

---

## Enchufar otro proveedor de precios (futuros retroajustados)

Los futuros gratuitos de Yahoo solo tienen ajuste de roll parcial. Para usar una serie retroajustada de pago (Databento, Norgate u otra) no hay que tocar el motor:

**A) Sin programar.** Exporta la serie a `<ATLAS_DATA_DIR>/importados/<SIMBOLO>.csv` con las columnas `fecha, apertura, maximo, minimo, cierre` (o `date, open, high, low, close`) y cambia el activo en `catalogo.yaml`:

```yaml
  - id: CL
    precio: {proveedor: csv, simbolo: CL_retro}
```

`atlas actualizar CL` la importa. La serie debe venir ya retroajustada **por ratio** (precios siempre positivos).

Casi todos los proveedores (Norgate entre ellos) retroajustan **por diferencia**, que no conserva los porcentajes. En ese caso exporta dos archivos, `CL_retro.sin_ajustar.csv` y `CL_retro.por_diferencia.csv`, y ATLAS calcula con los dos el ajuste por ratio (`atlas/datos/retroajuste.py`), sin heurísticas. El cálculo es exacto si el proveedor mide el salto de cada cambio de contrato con los cierres del último día del contrato viejo (lo habitual); la primera vez, compara el % de un día de cambio de contrato con el del contrato suelto.

**B) Programando.** Escribe un módulo que registre el proveedor y declara su nombre en `ATLAS_PROVEEDORES`:

```python
# mi_databento.py
from atlas.datos import precios

def descargar(simbolo):
    df = ...   # DataFrame con fecha, apertura, maximo, minimo, cierre
    return df, {"nota": "continuo retroajustado por ratio"}

precios.registrar_proveedor("databento", descargar, tipo_serie="futuro_retroajustado")
```

```yaml
    precio: {proveedor: databento, simbolo: CL.c.0}
```

Para Norgate ya hay un módulo, `atlas.datos.norgate` (`ATLAS_PROVEEDORES=atlas.datos.norgate` y `precio: {proveedor: norgate, simbolo: CL}`): pide el continuo sin ajustar y el ajustado por diferencia y los convierte a ratio. **Está sin probar contra Norgate real** (no había suscripción al escribirlo). Estado, requisitos y pasos: [docs/FUTUROS_RETROAJUSTADOS.md](docs/FUTUROS_RETROAJUSTADOS.md).

Cada proveedor declara qué entrega: `contado`, `futuro` (continuo sin ajustar: ATLAS le aplica su ajuste parcial, cuyas ventanas están calibradas para los continuos de Yahoo) o `futuro_retroajustado` (ATLAS no lo toca y lo declara en `calidad_*`; desaparece el aviso de ajuste parcial).

Lo que entregue cualquier proveedor pasa por la misma limpieza que los incluidos: se descartan la barra del día en curso, los cierres nulos o no positivos y los duplicados, y se ordena por fecha. La fecha de cada barra debe ser la de su **sesión, sin hora**: una marca con hora se rechaza, porque ATLAS no puede saber a qué sesión pertenece (una barra sellada a las 17:00 de la víspera es la sesión de hoy). `info["zona_horaria"]` dice en qué zona está la bolsa y solo sirve para saber qué día es «hoy» allí (por defecto, Nueva York). Las fechas numéricas se rechazan y las filas sin fecha se descartan y se cuentan. Los cierres vacíos de los festivos no dan aviso. Si se descarta algún cierre no positivo (típico de una serie retroajustada por diferencia, no por ratio), `atlas actualizar` lo dice en un campo `aviso`.

---

## Fuentes de datos

| Dato | Fuente | Notas |
|---|---|---|
| COT | API pública de la CFTC (Socrata `6dca-aqww`, Legacy Futures Only). Respaldo: ficheros anuales `deacot{año}.zip` | Oficial |
| Fecha de publicación del COT | Tabla de anuncios de la CFTC (cierres del gobierno, correcciones) + regla de festivos federales | Ver [atlas/datos/publicaciones.py](atlas/datos/publicaciones.py) |
| Precios de futuros | Yahoo Finance (`GC=F`, `ES=F`…) | Continuo del proveedor; los saltos de roll se retroajustan al leer ([atlas/datos/rolls.py](atlas/datos/rolls.py)) |
| Divisas al contado | FRED (Reserva Federal, tipos de cambio H.10) | Para estacionalidad y casos. Se publican los lunes con la semana anterior: con una fecha de corte no se usan hasta 7 días después. Si FRED se queda atrás, se completa con las publicaciones semanales H.10 de la Fed, solo después de comprobar que coinciden con FRED en los días comunes ([informe v7](docs/INFORME_CAMBIOS_v7.md)) |
| Índices de contado | Yahoo (`^GSPC`, `^NDX`, `^DJI`, `^RUT`, `^N225`) | Para estacionalidad y casos |
| Tipo a 10 años | FRED `DGS10` | Oficial. Se publica al día siguiente: con una fecha de corte no se usa el dato del día anterior |

---

## Tests

```bash
python -m pytest            # tests con datos reales congelados; no necesita internet
python -m pytest --red      # añade los contrastes en vivo con la CFTC (unos 4 minutos)
```

**Versiones de Python.** ATLAS pide Python 3.11 o posterior. La suite pasa entera en 3.11 (también con las versiones mínimas declaradas: pandas 2.2, numpy 1.26, pyarrow 16), en 3.12 y en 3.14, y el paquete instalado con `pip install .` funciona fuera del repositorio. Para repetirlo (necesita [uv](https://docs.astral.sh/uv/), que descarga los intérpretes):

```bash
scripts/probar_versiones.sh          # añade --red para los contrastes en vivo
```

El resultado de la última pasada está en `docs/resultados/tests_python_3.11_3.12.txt`.

Los tests usan instantáneas reales guardadas en `tests/fixtures` (filas literales de la CFTC y precios de Yahoo y FRED). Con `--red` se comprueba además que la API de la CFTC y sus ficheros anuales coinciden celda a celda en los 42 futuros.

---

## Estructura

```
atlas/
  catalogo.yaml          activos, códigos CFTC, símbolos y alias
  reglas_sesgo.yaml      todas las reglas del método
  reglas_historial.yaml  una entrada por versión de las reglas
  cli.py                 línea de comandos
  sesgo.py               combinación final y resumen
  estado.py              atlas estado
  backtest.py            atlas probar
  datos/                 cot.py, publicaciones.py, precios.py, rolls.py, almacen.py
  calculo/               cot_indice.py, cot_casos.py, divergencias.py, estacional.py, valoracion.py
tests/                   tests y datos reales congelados
docs/                    especificación, auditoría de la app anterior, informes y resultados
```
