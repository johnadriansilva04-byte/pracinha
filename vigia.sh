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

# Nao reinicia (nem builda pesado) no meio de render. /saude responde
# mesmo renderizando: livre e so com "ocupado": false no corpo.
motor_livre() {
  corpo="$(wget -q -T 5 -O - http://motor:8000/saude 2>/dev/null)" || return 1
  case "$corpo" in *'"ocupado": true'*|*'"ocupado":true'*) return 1 ;; esac
  return 0
}

# Cooldown: merge atras de merge de madrugada virava queda atras de
# queda. No maximo um deploy por servico a cada 10 min; o resto espera.
COOLDOWN="${VIGIA_COOLDOWN_SEG:-600}"
pode_deployar() {
  marca="/tmp/ultimo-deploy-$1"
  [ -f "$marca" ] || return 0
  ultimo="$(cat "$marca" 2>/dev/null || echo 0)"
  [ $(( $(date +%s) - ultimo )) -ge "$COOLDOWN" ]
}

# Build primeiro com o servico velho NO AR; so com a imagem pronta troca.
# Build falhou -> servico velho continua. --no-deps: nao recria o outro.
deploy() {
  servico="$1"
  if ! pode_deployar "$servico"; then
    log "$servico: deploy segurado pelo cooldown (${COOLDOWN}s), fica pro proximo ciclo"
    return 2
  fi
  log "$servico: buildando imagem nova (servico atual segue no ar)"
  if ! $COMPOSE build "$servico"; then
    log "$servico: build falhou, servico velho CONTINUA no ar"
    return 1
  fi
  log "$servico: imagem pronta, trocando so ele"
  if $COMPOSE up -d --no-build --no-deps "$servico"; then
    date +%s > "/tmp/ultimo-deploy-$servico"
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
    deploy bot || touch /tmp/bot-pendente
  fi
  if [ "$mudou_bot" = 0 ] && [ -f /tmp/bot-pendente ]; then
    deploy bot && rm -f /tmp/bot-pendente
  fi
  # Entre ciclos, vigia a saude do bot: processo travado (loop preso)
  # nao morre sozinho e o restart do compose nao pega. Tres falhas
  # seguidas = reinicia SO o bot, com cooldown pra nao virar ciclo.
  falhas=0; esperado=0
  while [ "$esperado" -lt "$INTERVALO" ]; do
    sleep 30; esperado=$((esperado + 30))
    if wget -q -T 5 -O /dev/null http://bot:8000/healthz 2>/dev/null; then
      falhas=0
    else
      falhas=$((falhas + 1))
      log "bot: healthz nao respondeu ($falhas/3)"
      if [ "$falhas" -ge 3 ] && pode_deployar bot; then
        log "bot: travado, reiniciando so ele"
        $COMPOSE restart bot && date +%s > /tmp/ultimo-deploy-bot
        falhas=0
      fi
    fi
  done
done
