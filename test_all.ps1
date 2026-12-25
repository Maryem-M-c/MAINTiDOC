param([switch]$Live)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot 'venv\Scripts\python.exe'
if (!(Test-Path $python)) { throw 'venv introuvable.' }
& $python -m unittest discover -s tests -p test_final_local.py -v
if ($LASTEXITCODE -ne 0) { throw 'Echec tests locaux.' }
& $python -m unittest discover -s tests -p test_approval_api_mock.py -v
if ($LASTEXITCODE -ne 0) { throw "Echec tests API simulee." }
if ($Live) {
  & $python tests/smoke_api_final.py
  if ($LASTEXITCODE -ne 0) { throw 'Echec tests integration.' }
}
