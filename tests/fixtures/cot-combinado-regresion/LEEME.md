# Instantáneas heredadas de la app auditada (solo regresión aritmética)

Estos 11 archivos vienen de `TradingEngine/tests/fixtures/master-cot`.

**No son el informe que usa ATLAS.** Son filas literales del informe COT *Legacy Futures + Options Combined* (conjunto `jun7-fc8e` de la CFTC). ATLAS trabaja con *Legacy Futures Only* (`6dca-aqww`). El bloque `expected` (índices, mínimos, máximos) tampoco es un dato de la CFTC: lo calculó el motor anterior.

Sirven para una sola cosa: comprobar que la aritmética del índice de ATLAS (ventanas, min-max, extremos) da lo mismo que el motor auditado sobre las mismas filas.

El contraste con el informe correcto está en:

- `tests/fixtures/cot-2026-11-17/`: filas literales de `6dca-aqww` para oro, EUR y S&P 500, descargadas el 2026-11-26.
- Los tests `--red`, que comparan la API con los ficheros anuales oficiales para los 42 futuros.
