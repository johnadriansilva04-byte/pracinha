#!/bin/sh
# Vigia de auto deploy: a cada poucos minutos confere se a main mudou nos
# dois repos (pracinha e pracinha-cortes). Mudou -> pull --ff-only e
# rebuilda/reinicia SO o servico afetado. Merge na main acorda a maquina
# sozinho; ninguem precisa rodar atualizar.ps1 na mao de novo.
# Roda como servico `vigia` do docker-compose.local.yml.
set -u

INTERVALO="${VIGIA_INTERVALO_SEG:-300}"
BOT_DIR="${BOT_DIR:-/repos/pracinha}"
MOTOR_DIR="${MOTOR_DIR:-/repos/pracinha-cortes}"
COMPOSE="docker compose -p pracinha --project-directory $BOT_DIR -f $BOT_DIR/docker-compose.local.yml"

log() { echo "[vigia $(date '+%Y-%m-%d %H:%M:%S')] $*"; }

git config --global --add safe.directory "$BOT_DIR" 2>/dev/null || true
git config --global --add safe.directory "$MOTOR_DIR" 2>/dev/null || true
# Checkout Windows entrega CRLF; sem isso o git do container ve o repo
# inteiro como modificado e o vigia trava achando que ha alteracao local.
git config --global core.autocrlf true 2>/dev/null || true

# Devolve 0 se a main remota esta na frente e o pull foi feito.
atualizar_repo() {
  dir="$1"; nome="$2"
  [ -d "$dir/.git" ] || { log "$nome: repo nao encontrado em $dir, pulando"; return 1; }
  if [ -n "$(git -C "$dir" status --porcelain)" ]; then
    log "$nome: alteracoes locais nao commitadas, NAO mexo (resolva na mao)"
    return 1
  fi
  git -C "$dir" fetch -q origin main 2>/dev/null || { log "$nome: fetch falhou (sem rede?), tento no proximo ciclo"; return 1; }
  local_atual="$(git -C "$dir" rev-parse HEAD)"
  remoto="$(git -C "$dir" rev-parse origin/main)"
  [ "$local_atual" = "$remoto" ] && return 1
  log "$nome: main mudou ($local_atual -> $remoto), atualizando"
  git -C "$dir" pull -q --ff-only origin main || { log "$nome: pull --ff-only falhou, NAO forco nada"; return 1; }
  return 0
}

# Trava simples: nao reinicia no meio de trabalho. Se o motor nao responde
# saude (provavel render pesado ou subida), espera o proximo ciclo.
motor_livre() {
  wget -q -T 5 -O /dev/null http://motor:8000/saude 2>/dev/null
}

log "vigia no ar: conferindo a main dos dois repos a cada ${INTERVALO}s"
while true; do
  mudou_bot=0; mudou_motor=0
  atualizar_repo "$BOT_DIR" "bot" && mudou_bot=1
  atualizar_repo "$MOTOR_DIR" "motor" && mudou_motor=1

  if [ "$mudou_motor" = 1 ]; then
    if motor_livre; then
      log "motor: rebuildando e reiniciando so o motor"
      $COMPOSE up -d --build motor && log "motor: no ar com a main nova" || log "motor: compose falhou, veja os logs"
    else
      log "motor: main nova puxada, mas motor ocupado/sem saude; reinicio no proximo ciclo"
      touch /tmp/motor-pendente
    fi
  fi
  if [ "$mudou_motor" = 0 ] && [ -f /tmp/motor-pendente ] && motor_livre; then
    log "motor: reiniciando com a main nova que estava pendente"
    $COMPOSE up -d --build motor && rm -f /tmp/motor-pendente && log "motor: no ar com a main nova"
  fi
  if [ "$mudou_bot" = 1 ]; then
    log "bot: rebuildando e reiniciando so o bot (vigia segue vivo)"
    $COMPOSE up -d --build bot && log "bot: no ar com a main nova" || log "bot: compose falhou, veja os logs"
  fi
  sleep "$INTERVALO"
done
