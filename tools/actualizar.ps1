# Actualizacion diaria desde el PC.
# El DANE no responde a los servidores de GitHub, asi que el PC baja los precios
# y sube el resumen (carpeta datos). Al recibirlo, GitHub arma las paginas y las publica.
#
# Uso manual:  powershell -ExecutionPolicy Bypass -File tools\actualizar.ps1

$ErrorActionPreference = "Continue"
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $raiz
$registro = Join-Path $raiz "tools\cache\actualizar.log"
New-Item -ItemType Directory -Force (Split-Path $registro) | Out-Null

function Anotar($texto) {
    $linea = "{0}  {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm"), $texto
    Add-Content -LiteralPath $registro -Value $linea -Encoding utf8
    Write-Output $linea
}

Anotar "Empieza"
python tools/datos.py
if ($LASTEXITCODE -ne 0) { Anotar "El DANE fallo; no se sube nada hoy"; exit 1 }

python tools/datos_mx.py
if ($LASTEXITCODE -ne 0) { Anotar "Mexico fallo; se sube solo Colombia" }

git add datos
git diff --cached --quiet
if ($LASTEXITCODE -eq 0) { Anotar "Sin precios nuevos"; exit 0 }

git commit -q -m ("Precios del " + (Get-Date -Format "yyyy-MM-dd"))
git push -q
if ($LASTEXITCODE -ne 0) { Anotar "No se pudo subir a GitHub"; exit 1 }
Anotar "Subido; GitHub publica en unos minutos"
