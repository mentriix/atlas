# Arranca la API local y la aplicación de escritorio ATLAS (Windows).
$ErrorActionPreference = "Stop"
$Raiz = Split-Path -Parent $PSScriptRoot
Set-Location $Raiz

$Py = Join-Path $Raiz ".venv\Scripts\python.exe"
if (-not (Test-Path $Py)) { $Py = "py" }

if ($Py -eq "py") {
  py -3 -m pip install -e ".[api,dev]" | Out-Null
} else {
  & $Py -m pip install -e ".[api,dev]" | Out-Null
}

function Test-Api {
  try {
    $r = Invoke-WebRequest -Uri "http://127.0.0.1:8765/api/health" -UseBasicParsing -TimeoutSec 2
    return $r.StatusCode -eq 200
  } catch { return $false }
}

$api = $null
if (-not (Test-Api)) {
  if ($Py -eq "py") {
    $api = Start-Process -FilePath "py" -ArgumentList "-3","-m","atlas","serve","--host","127.0.0.1","--puerto","8765" -PassThru -WindowStyle Hidden
  } else {
    $api = Start-Process -FilePath $Py -ArgumentList "-m","atlas","serve","--host","127.0.0.1","--puerto","8765" -PassThru -WindowStyle Hidden
  }
  for ($i = 0; $i -lt 40; $i++) {
    if (Test-Api) { break }
    Start-Sleep -Milliseconds 250
  }
}

Set-Location (Join-Path $Raiz "apps\atlas-desktop")
if (-not (Test-Path "node_modules")) { npm install }

try {
  npm run tauri dev
} finally {
  if ($api -and -not $api.HasExited) { Stop-Process -Id $api.Id -Force }
}
