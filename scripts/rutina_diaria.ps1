# Rutina diaria de ATLAS (Windows). Ver docs/RUTINA_DIARIA.md.
#
#   1. atlas actualizar   descarga COT y precios (siempre: los precios cambian a diario)
#   2. atlas estado       comprueba que no falta ningún informe COT ya publicado
#   3. atlas escanear     guarda el escaneo del día
#
# Deja los JSON en <carpeta de salida>\<AAAA-MM-DD>\ y una copia en <carpeta de salida>\ultimo\.
# Código de salida: 0 = todo al día; 1 = faltan datos o hubo errores de descarga (mirar estado.json).
#
# Uso:  powershell -ExecutionPolicy Bypass -File scripts\rutina_diaria.ps1 [-Salida C:\ruta\salida]

param(
    [string]$Salida = (Join-Path (Split-Path $PSScriptRoot -Parent) "salida")
)

$ErrorActionPreference = "Stop"
$raiz = Split-Path $PSScriptRoot -Parent
$atlas = Join-Path $raiz ".venv\Scripts\atlas.exe"
if (-not (Test-Path $atlas)) { $atlas = "atlas" }          # entorno ya activado o atlas en el PATH

$dia = Get-Date -Format "yyyy-MM-dd"
$carpeta = Join-Path $Salida $dia
$ultimo = Join-Path $Salida "ultimo"
New-Item -ItemType Directory -Force -Path $carpeta, $ultimo | Out-Null

function Guardar([string]$nombre, [string[]]$argumentos) {
    # UTF-8 sin BOM: en PowerShell 5.1 la redirección con > escribiría UTF-16 y Out-File añadiría
    # un BOM que muchos lectores de JSON rechazan
    # @(...): si la orden no escribe nada (un fallo antes de imprimir) queda una lista vacía, no $null.
    # Así se guarda un archivo vacío, se sigue con los demás pasos y el código de salida lo delata;
    # con $null, WriteAllLines abortaba el guion y `ultimo` se quedaba con los JSON del día anterior.
    $lineas = [string[]]@(& $atlas @argumentos)
    $codigo = $LASTEXITCODE
    if ($null -eq $lineas) { $lineas = [string[]]@() }
    if ($null -eq $codigo) { $codigo = 1 }
    [System.IO.File]::WriteAllLines((Join-Path $carpeta $nombre), $lineas, (New-Object System.Text.UTF8Encoding $false))
    return $codigo
}

Push-Location $raiz
try {
    $codigoActualizar = Guardar "actualizar.json" @("actualizar")
    $codigoEstado = Guardar "estado.json" @("estado")
    $codigoEscaneo = Guardar "escaneo.json" @("escanear", "--solo-con-cot")
} finally {
    Pop-Location
}
Copy-Item (Join-Path $carpeta "*.json") $ultimo -Force

if ($codigoActualizar -ne 0) { Write-Warning "ATLAS: alguna descarga ha fallado (ver $carpeta\actualizar.json)" }
if ($codigoEstado -ne 0) { Write-Warning "ATLAS: faltan datos (ver $carpeta\estado.json)" }
if ($codigoEscaneo -ne 0) { Write-Warning "ATLAS: el escaneo ha dado errores (ver $carpeta\escaneo.json)" }
if (($codigoActualizar -ne 0) -or ($codigoEstado -ne 0) -or ($codigoEscaneo -ne 0)) { exit 1 }
exit 0
