param(
    [string]$BuildDir = "build/ci",
    [string]$OutDir = "dist"
)
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$exe = Join-Path $BuildDir "QuantaDesktop.exe"
if (-not (Test-Path $exe)) { throw "QuantaDesktop.exe not found" }
$stage = Join-Path $BuildDir "stage"
if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
New-Item -ItemType Directory -Force -Path $stage | Out-Null
Copy-Item $exe $stage
$deploy = (Get-Command windeployqt).Source
& $deploy --release --no-translations --compiler-runtime --dir $stage (Join-Path $stage "QuantaDesktop.exe")
if ($LASTEXITCODE -ne 0) { throw "windeployqt failed" }
Copy-Item (Join-Path $PSScriptRoot "quanta.ico") $stage
$zip = Join-Path $OutDir "Quanta-Windows-x64.zip"
if (Test-Path $zip) { Remove-Item -Force $zip }
Compress-Archive -Path (Join-Path $stage "*") -DestinationPath $zip -CompressionLevel Optimal
Write-Output "Wrote $zip"
