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
# Build primeiro (com cache), troca depois: servico velho nao cai a toa.
# Tunel so entra se o dono pos TUNNEL_TOKEN no .env (perfil opcional).
$compose = Join-Path $raiz "docker-compose.local.yml"
$extra = @()
$ovr = Join-Path $raiz "docker-compose.override.yml"
if (Test-Path $ovr) { $extra = @("-f", $ovr) }
$perfil = @()
$envBot = Join-Path $raiz ".env"
if ((Test-Path $envBot) -and (Select-String -Path $envBot -Pattern "^TUNNEL_TOKEN=.+" -Quiet)) {
    $perfil = @("--profile", "tunel")
    Write-Host "TUNNEL_TOKEN achado no .env: tunel entra junto"
}
docker compose -f $compose @extra @perfil build
docker compose -f $compose @extra @perfil up -d --no-build

Write-Host "== Conferindo saude =="
Start-Sleep -Seconds 5
try { Invoke-WebRequest -UseBasicParsing http://localhost:8000/healthz | Out-Null; Write-Host "bot   OK  http://localhost:8000/painel" }
catch { Write-Warning "bot ainda nao respondeu em :8000/healthz - veja: docker compose -f docker-compose.local.yml logs bot" }
try { Invoke-WebRequest -UseBasicParsing http://localhost:8001/saude | Out-Null; Write-Host "motor OK  http://localhost:8001/saude" }
catch { Write-Warning "motor ainda nao respondeu em :8001/saude - veja: docker compose -f docker-compose.local.yml logs motor" }

# Pausa no fim: a janela NAO fecha sozinha na cara do dono.
Read-Host "Pronto. Aperta Enter pra fechar"
