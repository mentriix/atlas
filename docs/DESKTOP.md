# ATLAS Desktop

Aplicación nativa (Tauri v2 + React) sobre el motor Python. No envía órdenes.

## Qué hace

1. **Paso 1** — sesgo COT / estacionalidad / valoración (`/api/sesgos`).
2. **Paso 2** — zonas de oferta y demanda, entrada, stop, objetivo y R:R (`/api/setups`, `/api/chart/{symbol}`).
3. Marcos: `1W` `4D` `2D` `1D` `4H` `1H` `30m` `10m` `5m`. 2D/4D/1W salen de barras diarias reales. 4H sale de 1H; 10m de 5m. Si falta intradía, la API lo declara y no inventa velas.

## Desarrollo

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[api,dev]"
atlas actualizar
atlas actualizar --intradia    # opcional, Yahoo 1H/30m/5m
scripts/run-desktop.sh
```

Windows (PowerShell):

```powershell
py -3 -m venv .venv
.venv\Scripts\python -m pip install -e ".[api,dev]"
.venv\Scripts\atlas actualizar
powershell -ExecutionPolicy Bypass -File scripts\run-desktop.ps1
```

Solo la API: `atlas serve` en `http://127.0.0.1:8765`. Solo el frontend: `cd apps/atlas-desktop && npm run dev`.

## Instaladores

El workflow `.github/workflows/build-desktop.yml` genera:

- Windows: `.msi` y `.exe` (NSIS)
- Linux: `.deb` y AppImage

En Windows hace falta Python 3.11+ en el PATH (`py -3` o `python`) porque la app arranca `atlas serve` como sidecar. Si la API ya está en marcha, se conecta a ella.

## API

| Ruta | Uso |
|---|---|
| `GET /api/health` | estado |
| `GET /api/sesgos` | tablero Paso 1 |
| `GET /api/setups?tf=1D&clase=FUT` | setups Paso 1+2 |
| `GET /api/chart/{symbol}?tf=1D` | velas, zonas, entrada/SL/TP |
| `GET /api/activo/{symbol}` | ficha |
| `GET /api/activos` | universo |
