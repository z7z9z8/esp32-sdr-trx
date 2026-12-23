# Run from a checkout, or next to a downloaded release wheel.
[CmdletBinding()]
param([string]$PythonVersion = '3.12', [string]$Wheel)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    $python = '.\.venv\Scripts\python.exe'
    if (-not $Wheel -and -not (Test-Path .\pyproject.toml)) {
        $files = @(Get-ChildItem -File -Filter 'esp32_sdr_trx-*.whl')
        if ($files.Count -ne 1) { throw 'Place one esp32_sdr_trx wheel next to this script or specify -Wheel.' }
        $Wheel = $files[0].FullName
    }
    if (-not (Test-Path $python)) {
        & py "-$PythonVersion" -m venv .venv
        if ($LASTEXITCODE) { throw 'Cannot create virtual environment. Check py -0p.' }
    }
    if ($Wheel) {
        & $python -m pip install (Resolve-Path -LiteralPath $Wheel).Path
    } else {
        & $python -m pip install -e .
    }
    if ($LASTEXITCODE) { throw 'Installation failed.' }
    & $python -c 'from espdr import board; print(board.image_path(board.RX)); print(board.image_path(board.TX))'
    if ($LASTEXITCODE) { throw 'Missing firmware.' }
    foreach ($mode in 'rx','tx') {
        & $python -m "espdr.cli_$mode" --selftest
        if ($LASTEXITCODE) { throw "$mode self-test failed." }
    }
    Write-Host 'Ready. Run .\.venv\Scripts\espdr-rx.exe -h for help.'
} finally {
    Pop-Location
}
