#!/bin/sh
# Vigia de auto deploy: a cada poucos minutos confere se a main mudou nos
# dois repos (pracinha e pracinha-cortes). Mudou codigo -> pull --ff-only,
# BUILD primeiro (servico velho segue no ar) e so depois troca rapida,
# SO do servico afetado. Mudou so doc/teste -> pull e nada de rebuild:
# build pesado a toa derrubava a maquina do dono de madrugada.
# Roda como servico `vigia` do docker-compose.local.yml.
set -u

INTERVALO="${VIGIA_INTERVALO_SEG:-300}"
BOT_DIR="${BOT_DIR:-/repos/pracinha}"
MOTOR_DIR="${MOTOR_DIR:-/repos/pracinha-cortes}"
COMPOSE="docker compose -p pracinha --project-directory $BOT_DIR -f $BOT_DIR/docker-compose.local.yml"
# Cache de verdade: BuildKit + cache de camadas do host. Nunca --no-cache,
# nunca --pull (base nova so quando o dono rodar atualizar na mao).
export DOCKER_BUILDKIT=1
export COMPOSE_DOCKER_CLI_BUILD=1

log() { echo "[vigia $(date '+%Y-%m-%d %H:%M:%S')] $*"; }

git config --global --add safe.directory "$BOT_DIR" 2>/dev/null || true
git config --global --add safe.directory "$MOTOR_DIR" 2>/dev/null || true
git config --global core.autocrlf true 2>/dev/null || true

# So doc/teste nao muda o servico rodando: nao vale rebuild nem restart.
so_doc_ou_teste() {
  [ -z "$1" ] && return 0
  echo "$1" | grep -qvE '(^docs/|^tests/|\.md$|^\.github/|^marca/)' && return 1
  return 0
}

# Retornos: 0 = codigo mudou, precisa deploy; 2 = so doc/teste, ja puxado;
# 1 = nada a fazer / nao mexi.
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
  arquivos="$(git -C "$dir" diff --name-only "$local_atual" "$remoto")"
  log "$nome: main mudou ($local_atual -> $remoto), atualizando"
  git -C "$dir" pull -q --ff-only origin main || { log "$nome: pull --ff-only falhou, NAO forco nada"; return 1; }
  if so_doc_ou_teste "$arquivos"; then
    log "$nome: so doc/teste mudou, sem rebuild nem restart"
    return 2
  fi
  return 0
}

# Nao reinicia (nem builda pesado) no meio de render.
motor_livre() {
  wget -q -T 5 -O /dev/null http://motor:8000/saude 2>/dev/null
}

# Build primeiro com o servico velho NO AR; so com a imagem pronta troca.
# Build falhou -> servico velho continua. --no-deps: nao recria o outro.
deploy() {
  servico="$1"
  log "$servico: buildando imagem nova (servico atual segue no ar)"
  if ! $COMPOSE build "$servico"; then
    log "$servico: build falhou, servico velho CONTINUA no ar"
    return 1
  fi
  log "$servico: imagem pronta, trocando so ele"
  if $COMPOSE up -d --no-build --no-deps "$servico"; then
    log "$servico: no ar com a main nova"
    return 0
  fi
  log "$servico: troca falhou, veja os logs"
  return 1
}

log "vigia no ar: conferindo a main dos dois repos a cada ${INTERVALO}s"
while true; do
  mudou_bot=0; mudou_motor=0
  atualizar_repo "$BOT_DIR" "bot"; [ $? = 0 ] && mudou_bot=1
  atualizar_repo "$MOTOR_DIR" "motor"; [ $? = 0 ] && mudou_motor=1

  if [ "$mudou_motor" = 1 ]; then
    if motor_livre; then
      deploy motor || touch /tmp/motor-pendente
    else
      log "motor: main nova puxada, mas motor ocupado/renderizando; deploy no proximo ciclo"
      touch /tmp/motor-pendente
    fi
  fi
  if [ "$mudou_motor" = 0 ] && [ -f /tmp/motor-pendente ] && motor_livre; then
    log "motor: deployando a main nova que estava pendente"
    deploy motor && rm -f /tmp/motor-pendente
  fi
  if [ "$mudou_bot" = 1 ]; then
    deploy bot
  fi
  sleep "$INTERVALO"
done
