# Changelog

All notable changes to Atlas are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

The package version in `pyproject.toml` is `0.1.0`. The bias rules have their own version string inside `atlas/reglas_sesgo.yaml` (current: `2026-12-08-v12`), recorded in `atlas/reglas_historial.yaml`. Those are not the same number.

## [Unreleased]

### Added

- Quantitative Supply & Demand zone detector (Paso 2) with freshness, departure, profit-margin ≥ 1:3 and arrival filters.
- Multi-timeframe scanner (`1W`…`5m`) and local FastAPI (`atlas serve`).
- Desktop app in `apps/atlas-desktop/` (Tauri v2 + React + Lightweight Charts).

## [0.1.0] - 2026-12-16

First packaging of the engine for a public release. There is no `v0.1.0` git tag until one is created. The behavior below is what the history on `main` already contains, from the first commit on 2026-11-26 through `1b9e889` on 2026-12-08 (50 commits). This entry does not add trading behavior.

### Added

- Command-line package `atlas-sesgo` (`atlas` / `python -m atlas`) that prints JSON and does not send orders.
- Public market data, with no API key: CFTC Commitments of Traders (Socrata, with annual zip files as backup), Yahoo Finance prices, FRED, and Federal Reserve H.10 releases used only to fill FRED foreign-exchange series after they match on shared dates.
- Catalog of 42 futures with a COT report (`atlas/catalogo.yaml`), plus an extended universe (`atlas/universo.yaml`) for names without that report: stocks, crypto, Hyperliquid symbols, FX crosses, and CFD symbols taken from FundedNext's public list as read on 2026-12-08.
- COT index on five windows, historical COT cases, calendar seasonality (5, 10, and 15 years) with a robustness check, valuation against DXY, gold, the 30-year bond, and the 10-year yield, and fund-divergence warnings.
- Bias labels `ALCISTA`, `BAJISTA`, and `NEUTRAL`. For the futures catalog, only COT can hold a bias, except the equity-index profile (ES, NQ, YM, RTY, NIY), where valuation versus bonds is the anchor. Names without COT need seasonality and valuation to agree, and are marked as lower conviction. Missing or stale inputs are `sin_datos` and do not vote.
- Commands: `actualizar`, `estado`, `sesgo` (including `--resumen`), `escanear` (including `--solo-con-cot` and `--minimo-fuerza`), `estacional`, `probar` (backtest split into a 2012–2019 fit window and a 2020-onward check), `reglas`, `activos`, `clasificar`.
- Rule file with a version and fingerprint on every JSON output, and a history of rule versions from `2026-11-27-v2` through `2026-12-08-v12`.
- Daily routine scripts (`scripts/rutina_diaria.sh`, `scripts/rutina_diaria.ps1`) that run update, status, and a COT scan.
- A hook for extra price providers. A back-adjusted futures path for Norgate and Databento is sketched and documented as not connected (`docs/FUTUROS_RETROAJUSTADOS.md`).
- Test suite under `tests/` (25 modules) on frozen CFTC, Yahoo, and FRED fixtures. Live downloads are opt-in via `pytest --red`.
- Change reports, scans, and saved backtests in `docs/`.
- Interface mockups and notes in `docs/frontend/`. There is no UI code in the repository. `rust-toolchain.toml` only pins a Rust toolchain for that future work.
- MIT License (Copyright 2026 Daniel Racu), GitHub Actions CI for the offline suite on Python 3.11 and 3.12, and the community files in this tree (contributing guide, code of conduct, security policy, issue and pull request templates).

### Notes from the recorded backtests

The reports in `docs/INFORME_CAMBIOS_*.md` are the source for measured numbers. The v10 out-of-sample check (2020–2026), quoted in the Spanish section of the README, did not show an edge outside its typical error. Later rule versions v11 and v12 record that the 42 futures' bias labels did not change for the edits those versions describe. Atlas is a context filter, not an entry signal, and not financial advice.

The link for this version will be the `v0.1.0` tag once that tag exists. It does not exist yet.
