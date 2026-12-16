# Contributing to Atlas

Thanks for looking at the project. Atlas is a command-line engine that computes a market bias from public data. It does not send orders.

## Ground rules

- Do not invent results, users, or data. If a figure is missing or stale, the code reports `sin_datos` and that factor does not vote.
- Do not change trading or bias rules in passing. The rules live in `atlas/reglas_sesgo.yaml`. A change there needs a new `version`, an entry from `atlas reglas --registrar`, and an update to the Spanish reference in `README.md` when that reference cites the value. Tests in `tests/test_documentacion.py` and `tests/test_reglas_version.py` enforce this.
- The detailed method write-up is in Spanish, in `README.md` below the English introduction, and in `docs/`. Keep those statements true when you change behavior.
- A user interface is only a design in `docs/frontend/`. There is no UI code in this repository. `rust-toolchain.toml` pins a toolchain for that future work; the engine is Python.

## Setup

Python 3.11 or newer. No API key is required for the public CFTC, Yahoo Finance, and FRED sources.

```bash
git clone https://github.com/mentriix/atlas.git
cd atlas
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

On Windows, create the environment with `py -3 -m venv .venv` and use `.venv\Scripts\activate`.

## Tests

```bash
python -m pytest            # frozen fixtures; no network
python -m pytest --red      # also live checks against CFTC, Yahoo, and FRED
```

GitHub Actions runs the first command on Python 3.11 and 3.12. It does not pass `--red`. The live tests are marked `red` and skipped unless that flag is set (`tests/conftest.py`). Run `--red` locally when you change download or parsing code and you have a network connection. Those checks take several minutes.

`scripts/probar_versiones.sh` repeats the suite on more than one interpreter when [uv](https://docs.astral.sh/uv/) is installed.

## Pull requests

- Describe what changed and how you tested it.
- Say whether `atlas/reglas_sesgo.yaml` changed. If it did, include the new rule version.
- Keep the diff limited to the behavior you are changing.
- The project is licensed under the MIT License. By contributing, you agree that your contribution is licensed under the same license.

Issues and pull requests use the templates in `.github/`.

## Conduct

This project follows the [Contributor Covenant](CODE_OF_CONDUCT.md). Report unacceptable behavior as that file describes.

## Security

See [SECURITY.md](SECURITY.md). Do not open a public issue for a vulnerability.
