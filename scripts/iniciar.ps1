$ErrorActionPreference='Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
docker compose up --build -d
if ($LASTEXITCODE -ne 0) { throw 'Falha ao iniciar serviços.' }
for ($i=0; $i -lt 120; $i++) {
    try { if ((Invoke-RestMethod 'http://127.0.0.1:8014/workflow').pronto) { return } } catch { Start-Sleep -Seconds 1 }
}
throw 'O workflow não ficou pronto.'
