#!/usr/bin/env bash
# Rutina diaria de ATLAS (Linux / macOS). Ver docs/RUTINA_DIARIA.md.
#
#   1. atlas actualizar   descarga COT y precios (siempre: los precios cambian a diario)
#   2. atlas estado       comprueba que no falta ningún informe COT ya publicado
#   3. atlas escanear     guarda el escaneo del día
#
# Deja los JSON en <carpeta de salida>/<AAAA-MM-DD>/ y una copia en <carpeta de salida>/ultimo/.
# Código de salida: 0 = todo al día; 1 = faltan datos o hubo errores de descarga (mirar estado.json).
#
# Uso:  scripts/rutina_diaria.sh [carpeta_de_salida]

set -u
raiz="$(cd "$(dirname "$0")/.." && pwd)"
salida="${1:-$raiz/salida}"
atlas="$raiz/.venv/bin/atlas"
[ -x "$atlas" ] || atlas="$raiz/.venv/Scripts/atlas.exe"     # Git Bash en Windows
[ -x "$atlas" ] || atlas="atlas"          # entorno ya activado o atlas en el PATH

dia="$(date +%F)"
carpeta="$salida/$dia"
mkdir -p "$carpeta" "$salida/ultimo"

cd "$raiz" || exit 1
"$atlas" actualizar > "$carpeta/actualizar.json"; codigo_actualizar=$?
"$atlas" estado > "$carpeta/estado.json"; codigo_estado=$?
"$atlas" escanear --solo-con-cot > "$carpeta/escaneo.json"; codigo_escaneo=$?
cp "$carpeta"/*.json "$salida/ultimo/"

[ "$codigo_actualizar" -eq 0 ] || echo "ATLAS: alguna descarga ha fallado (ver $carpeta/actualizar.json)" >&2
[ "$codigo_estado" -eq 0 ] || echo "ATLAS: faltan datos (ver $carpeta/estado.json)" >&2
[ "$codigo_escaneo" -eq 0 ] || echo "ATLAS: el escaneo ha dado errores (ver $carpeta/escaneo.json)" >&2
if [ "$codigo_actualizar" -ne 0 ] || [ "$codigo_estado" -ne 0 ] || [ "$codigo_escaneo" -ne 0 ]; then
    exit 1
fi
exit 0
