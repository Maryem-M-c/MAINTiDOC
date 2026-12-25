$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot 'venv\Scripts\python.exe'
if (!(Test-Path $python)) { throw 'venv introuvable.' }
try { Invoke-RestMethod 'http://127.0.0.1:6333/collections' -TimeoutSec 5 | Out-Null }
catch { throw 'Qdrant indisponible. Demarrez votre conteneur Qdrant habituel (ne creez pas de nouvelle base).' }
Start-Process -FilePath $python -WorkingDirectory $PSScriptRoot -ArgumentList '-m','uvicorn','api.main:app','--host','127.0.0.1','--port','8000','--workers','1'
Start-Process -FilePath $python -WorkingDirectory $PSScriptRoot -ArgumentList '-m','streamlit','run','app/streamlit_app.py','--server.address','127.0.0.1','--server.port','8501'
Write-Host 'Attendez le chargement du modele, puis ouvrez http://localhost:8501'
