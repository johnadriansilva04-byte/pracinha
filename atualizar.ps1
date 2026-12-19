# Atualiza TUDO com um comando só: bot (este repo) + motor (pracinha-cortes).
# O agente local só precisa deste repo; o motor é buscado/atualizado aqui.
# Uso (PowerShell, dentro da pasta pracinha):  .\atualizar.ps1
$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $MyInvocation.MyCommand.Path
$motor = Join-Path (Split-Path -Parent $raiz) "pracinha-cortes"

Write-Host "== Bot (pracinha) =="
git -C $raiz pull --ff-only

if (Test-Path (Join-Path $motor ".git")) {
    Write-Host "== Motor (pracinha-cortes): atualizando =="
    git -C $motor pull --ff-only
} else {
    Write-Host "== Motor (pracinha-cortes): clonando ao lado =="
    git clone https://github.com/johnadriansilva04-byte/pracinha-cortes.git $motor
}

if (-not (Test-Path (Join-Path $motor ".env"))) {
    Write-Warning "Falta $motor\.env - copie o .env.example do motor e ponha a MESMA CORTES_CHAVE do bot."
}
if (-not (Test-Path (Join-Path $raiz ".env"))) {
    Write-Warning "Falta $raiz\.env - copie o .env.example e preencha as chaves."
}

Write-Host "== Subindo bot + motor + vigia (auto deploy) =="
docker compose -f (Join-Path $raiz "docker-compose.local.yml") up -d --build

Write-Host "== Conferindo saude =="
Start-Sleep -Seconds 5
try { Invoke-WebRequest -UseBasicParsing http://localhost:8000/healthz | Out-Null; Write-Host "bot   OK  http://localhost:8000/painel" }
catch { Write-Warning "bot ainda nao respondeu em :8000/healthz - veja: docker compose -f docker-compose.local.yml logs bot" }
try { Invoke-WebRequest -UseBasicParsing http://localhost:8001/saude | Out-Null; Write-Host "motor OK  http://localhost:8001/saude" }
catch { Write-Warning "motor ainda nao respondeu em :8001/saude - veja: docker compose -f docker-compose.local.yml logs motor" }
