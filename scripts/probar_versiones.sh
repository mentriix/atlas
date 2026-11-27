#!/usr/bin/env bash
# Pasa la suite de ATLAS en varias versiones de Python. Necesita uv (https://docs.astral.sh/uv/),
# que descarga los intérpretes que falten. Funciona en Linux, macOS y Git Bash de Windows.
#
#   py311-minimas  Python 3.11 con las versiones MÍNIMAS que declara pyproject.toml
#   py311          Python 3.11 con las últimas versiones de las dependencias
#   py312          Python 3.12 con las últimas versiones
#   py312-instalado  Python 3.12 con el paquete INSTALADO (pip install .), ejecutado fuera del repo
#
# Uso:  scripts/probar_versiones.sh [argumentos de pytest]      (por ejemplo --red)
# Los entornos se crean en .venvs/ (o en $ATLAS_VENVS). Código de salida 1 si algo falla.

set -u
raiz="$(cd "$(dirname "$0")/.." && pwd)"
destino="${ATLAS_VENVS:-$raiz/.venvs}"
export UV_PYTHON_PREFERENCE="${UV_PYTHON_PREFERENCE:-only-managed}"
fallos=0

python_de() {          # ruta del intérprete de un entorno (Scripts en Windows, bin en el resto)
    if [ -x "$1/Scripts/python.exe" ]; then echo "$1/Scripts/python.exe"; else echo "$1/bin/python"; fi
}

entorno() {            # entorno <nombre> <versión de python> <paquetes...>
    nombre="$1"; version="$2"; shift 2
    uv venv --quiet --clear --python "$version" "$destino/$nombre" || return 1    # --clear: siempre desde cero
    uv pip install --quiet --python "$(python_de "$destino/$nombre")" "$@" "pytest>=8" || return 1
}

probar() {             # probar <nombre> <versión> <paquetes...>: suite sobre el código del repo
    nombre="$1"
    if entorno "$@"; then
        py="$(python_de "$destino/$nombre")"
        echo "== $nombre: $("$py" -c 'import sys, pandas, numpy, pyarrow; print("Python", sys.version.split()[0], "pandas", pandas.__version__, "numpy", numpy.__version__, "pyarrow", pyarrow.__version__)')"
        # pipefail: sin él, el código de salida sería el de `tail` y un test roto pasaría por bueno
        (set -o pipefail; cd "$raiz" && PYTHONPATH="$raiz" "$py" -m pytest -q -p no:cacheprovider ${EXTRA[@]+"${EXTRA[@]}"} | tail -n 3) || fallos=1
    else
        echo "== $nombre: no se pudo crear el entorno"; fallos=1
    fi
}

EXTRA=("$@")
probar py311-minimas 3.11 "pandas==2.2.*" "numpy==1.26.*" "pyarrow==16.*" "requests==2.31.*" "pyyaml==6.0.*" tzdata
probar py311 3.11 pandas numpy pyarrow requests pyyaml tzdata
probar py312 3.12 pandas numpy pyarrow requests pyyaml tzdata

# Paquete instalado de verdad (comprueba que los YAML viajan con él y que el comando `atlas` existe)
nombre=py312-instalado
if entorno "$nombre" 3.12 "$raiz"; then
    py="$(python_de "$destino/$nombre")"
    echo "== $nombre: atlas instalado con pip, ejecutado fuera del repositorio"
    (cd "$destino" && "$py" -m atlas.cli reglas > "$destino/$nombre.reglas.json" \
        && "$py" -m atlas.cli activos > "$destino/$nombre.activos.json" \
        && "$py" -c "import json, sys; r = json.load(open(sys.argv[1], encoding='utf-8')); a = json.load(open(sys.argv[2], encoding='utf-8')); assert r['estado'] == 'registrada', r['estado']; print('reglas', r['version'], r['estado'], '| activos', len(a['activos']))" \
              "$destino/$nombre.reglas.json" "$destino/$nombre.activos.json") || fallos=1
else
    echo "== $nombre: no se pudo instalar"; fallos=1
fi

[ "$fallos" -eq 0 ] && echo "TODO BIEN" || echo "HAY FALLOS"
exit "$fallos"
