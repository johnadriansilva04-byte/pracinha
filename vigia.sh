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
COMPOSE="${VIGIA_COMPOSE:-docker compose -p pracinha --project-directory $BOT_DIR -f $BOT_DIR/docker-compose.local.yml$( [ -f "$BOT_DIR/docker-compose.override.yml" ] && printf ' -f %s' "$BOT_DIR/docker-compose.override.yml" )}"
# Cache de verdade: BuildKit + cache de camadas do host. Nunca --no-cache,
# nunca --pull (base nova so quando o dono rodar atualizar na mao).
export DOCKER_BUILDKIT=1
export COMPOSE_DOCKER_CLI_BUILD=1

log() { echo "[vigia $(date '+%Y-%m-%d %H:%M:%S')] $*"; }
agora() { echo "${VIGIA_AGORA:-$(date +%s)}"; }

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
  # Commit feito NESTA maquina e dado push: HEAD ja e o remoto, entao o
  # diff acima nao ve nada — mas a imagem rodando ainda e a antiga.
  # Compara com o SHA do ultimo deploy registrado.
  deployado="$(cat "/tmp/ultimo-sha-$nome" 2>/dev/null || echo '')"
  if [ "$local_atual" = "$remoto" ] && [ "$local_atual" = "$deployado" ]; then
    return 1
  fi
  if [ "$local_atual" != "$remoto" ]; then
    arquivos="$(git -C "$dir" diff --name-only "$local_atual" "$remoto")"
    log "$nome: main mudou ($local_atual -> $remoto), atualizando"
    git -C "$dir" pull -q --ff-only origin main || { log "$nome: pull --ff-only falhou, NAO forco nada"; return 1; }
    if so_doc_ou_teste "$arquivos"; then
      log "$nome: so doc/teste mudou, sem rebuild nem restart"
      echo "$remoto" > "/tmp/ultimo-sha-$nome"
      return 2
    fi
    return 0
  fi
  # local == remoto mas diferente do deployado: push feito aqui mesmo
  log "$nome: HEAD local ja e o remoto mas a imagem e antiga (push daqui); deployando"
  return 0
}

# Nao reinicia (nem builda pesado) no meio de render. /saude responde
# mesmo renderizando: livre e so com "ocupado": false no corpo.
motor_livre() {
  corpo="$(wget -q -T 5 -O - http://motor:8000/saude 2>/dev/null)" || return 1
  case "$corpo" in *'"ocupado": true'*|*'"ocupado":true'*) return 1 ;; esac
  return 0
}

# Ocupado de verdade (corpo diz ocupado:true) e diferente de sem resposta:
# sem resposta quem trata e o restart do compose/healthz, nao o watchdog.
# Bot no meio da producao (esperando o motor) tambem nao pode ser
# trocado: matar a espera vira "roteiro preso, retomado" (26/12).
bot_produzindo() {
  # Healthz lento/sem resposta NAO e "livre": build pesado e render
  # deixam o bot mudo por segundos e o deploy trocava no meio da
  # producao (26/12: dois episodios em producao ao mesmo tempo).
  # Sem prova de livre, assume produzindo e o deploy espera; bot
  # morto de verdade quem revive e o watchdog abaixo.
  corpo="$(wget -q -T 10 -O - http://bot:8000/healthz 2>/dev/null)" || return 0
  case "$corpo" in *'"produzindo": true'*|*'"produzindo":true'*) return 0 ;; esac
  return 1
}

motor_ocupado() {
  corpo="$(wget -q -T 5 -O - http://motor:8000/saude 2>/dev/null)" || return 1
  case "$corpo" in *'"ocupado": true'*|*'"ocupado":true'*) return 0 ;; esac
  return 1
}

# Watchdog do render travado: motor ocupado CONTINUAMENTE alem do teto de
# espera do bot (60 min) e render morto segurando a trava. Sem isto era
# deadlock de deploy: vigia so deploya motor livre, ocupado pra sempre =
# conserto pendente pra sempre e o motor nunca se recupera sozinho.
MOTOR_TRAVADO_SEG="${VIGIA_MOTOR_TRAVADO_SEG:-5400}"
WATCHDOG_COOLDOWN="${VIGIA_WATCHDOG_COOLDOWN_SEG:-3600}"
OCUPADO_DESDE="${VIGIA_MOTOR_OCUPADO_DESDE:-/tmp/motor-ocupado-desde}"
ULTIMO_WATCHDOG="${VIGIA_ULTIMO_WATCHDOG:-/tmp/ultimo-watchdog-motor}"
MOTOR_PENDENTE="${VIGIA_MOTOR_PENDENTE:-/tmp/motor-pendente}"

vigiar_motor_travado() {
  if ! motor_ocupado; then
    rm -f "$OCUPADO_DESDE"
    return 0
  fi
  if [ ! -f "$OCUPADO_DESDE" ]; then
    agora > "$OCUPADO_DESDE"
    log "motor: ocupado, comecando a contar (watchdog em ${MOTOR_TRAVADO_SEG}s se nao liberar)"
    return 0
  fi
  desde="$(cat "$OCUPADO_DESDE" 2>/dev/null || echo 0)"
  ocupado_ha=$(( $(agora) - desde ))
  [ "$ocupado_ha" -lt "$MOTOR_TRAVADO_SEG" ] && return 0
  ultimo="$(cat "$ULTIMO_WATCHDOG" 2>/dev/null || echo 0)"
  if [ $(( $(agora) - ultimo )) -lt "$WATCHDOG_COOLDOWN" ]; then
    log "motor: ocupado ha ${ocupado_ha}s, mas watchdog em cooldown (${WATCHDOG_COOLDOWN}s); nao vira ciclo de restart"
    return 0
  fi
  log "motor: OCUPADO ha ${ocupado_ha}s (teto ${MOTOR_TRAVADO_SEG}s, acima dos 60 min que o bot espera): render travado, reiniciando SO o motor"
  agora > "$ULTIMO_WATCHDOG"
  rm -f "$OCUPADO_DESDE"
  if [ -f "$MOTOR_PENDENTE" ]; then
    log "motor: deployando a main pendente que o render travado segurava"
    if deploy motor forcar; then
      rm -f "$MOTOR_PENDENTE"
    else
      log "motor: deploy pendente falhou apos watchdog; reiniciando o motor mesmo assim"
      $COMPOSE restart motor || log "motor: restart do watchdog falhou, veja os logs"
    fi
  else
    $COMPOSE restart motor && log "motor: reiniciado pelo watchdog" || log "motor: restart do watchdog falhou, veja os logs"
  fi
  agora > "/tmp/ultimo-deploy-motor"
}

# Cooldown: merge atras de merge de madrugada virava queda atras de
# queda. No maximo um deploy por servico a cada 10 min; o resto espera.
COOLDOWN="${VIGIA_COOLDOWN_SEG:-900}"
pode_deployar() {
  marca="/tmp/ultimo-deploy-$1"
  [ -f "$marca" ] || return 0
  ultimo="$(cat "$marca" 2>/dev/null || echo 0)"
  [ $(( $(agora) - ultimo )) -ge "$COOLDOWN" ]
}

# Build primeiro com o servico velho NO AR; so com a imagem pronta troca.
# Build falhou -> servico velho continua. --no-deps: nao recria o outro.
deploy() {
  servico="$1"; forcar="${2:-}"
  if [ "$forcar" != "forcar" ] && ! pode_deployar "$servico"; then
    log "$servico: deploy segurado pelo cooldown (${COOLDOWN}s), fica pro proximo ciclo"
    return 2
  fi
  # Producao comecou entre a checagem e agora? Nao builda pesado nem
  # troca: deploy espera o render terminar (causa dos "retomado" em
  # sequencia em 26/12/2026 — push atras de push reiniciando no meio).
  if [ "$forcar" != "forcar" ] && ! motor_livre; then
    log "$servico: motor entrou em producao, deploy adiado sem interromper render"
    return 2
  fi
  if [ "$forcar" != "forcar" ] && bot_produzindo; then
    log "$servico: bot produzindo, deploy adiado sem interromper producao"
    return 2
  fi
  log "$servico: buildando imagem nova (servico atual segue no ar)"
  if ! $COMPOSE build "$servico"; then
    log "$servico: build falhou, servico velho CONTINUA no ar"
    return 1
  fi
  # Build leva minutos no hardware fraco: producao pode ter comecado
  # durante o build. Recheca NA HORA da troca — trocar com render em
  # andamento mata a espera do bot e o episodio volta como "retomado".
  if [ "$forcar" != "forcar" ] && ! motor_livre; then
    log "$servico: imagem pronta, mas motor renderizando; troca adiada, render intacto"
    return 2
  fi
  if [ "$forcar" != "forcar" ] && bot_produzindo; then
    log "$servico: imagem pronta, mas bot produzindo; troca adiada, producao intacta"
    return 2
  fi
  log "$servico: imagem pronta, trocando so ele"
  if $COMPOSE up -d --no-build --no-deps "$servico"; then
    agora > "/tmp/ultimo-deploy-$servico"
    dir="${BOT_DIR}"; [ "$servico" = "motor" ] && dir="${MOTOR_DIR}"
    git -C "$dir" rev-parse HEAD > "/tmp/ultimo-sha-$servico" 2>/dev/null || true
    log "$servico: no ar com a main nova"
    return 0
  fi
  log "$servico: troca falhou, veja os logs"
  return 1
}

# Teste da logica sem entrar no loop: VIGIA_SO_FUNCOES=1 . ./vigia.sh
if [ "${VIGIA_SO_FUNCOES:-}" = "1" ]; then
  return 0 2>/dev/null || exit 0
fi

log "vigia no ar: conferindo a main dos dois repos a cada ${INTERVALO}s"
while true; do
  mudou_bot=0; mudou_motor=0
  atualizar_repo "$BOT_DIR" "bot"; [ $? = 0 ] && mudou_bot=1
  atualizar_repo "$MOTOR_DIR" "motor"; [ $? = 0 ] && mudou_motor=1

  if [ "$mudou_motor" = 1 ]; then
    if motor_livre; then
      deploy motor || touch "$MOTOR_PENDENTE"
    else
      log "motor: main nova puxada, mas motor ocupado/renderizando; deploy no proximo ciclo"
      touch "$MOTOR_PENDENTE"
    fi
  fi
  vigiar_motor_travado
  if [ "$mudou_motor" = 0 ] && [ -f "$MOTOR_PENDENTE" ] && motor_livre; then
    log "motor: deployando a main nova que estava pendente"
    deploy motor && rm -f "$MOTOR_PENDENTE"
  fi
  # Deploy do bot no meio de render mata a espera HTTP da producao
  # (ciencia retomado em 25/12/2026): bot tambem espera motor livre.
  if [ "$mudou_bot" = 1 ]; then
    if motor_livre; then
      deploy bot || touch /tmp/bot-pendente
    else
      log "bot: main nova puxada, mas motor renderizando; deploy no proximo ciclo"
      touch /tmp/bot-pendente
    fi
  fi
  if [ "$mudou_bot" = 0 ] && [ -f /tmp/bot-pendente ] && motor_livre; then
    log "bot: deployando a main nova que estava pendente"
    deploy bot && rm -f /tmp/bot-pendente
  fi
  # Entre ciclos, vigia a saude do bot: processo travado (loop preso)
  # nao morre sozinho e o restart do compose nao pega. Tres falhas
  # seguidas = reinicia SO o bot, com cooldown pra nao virar ciclo.
  falhas=0; esperado=0
  while [ "$esperado" -lt "$INTERVALO" ]; do
    sleep 30; esperado=$((esperado + 30))
    vigiar_motor_travado
    if wget -q -T 5 -O /dev/null http://bot:8000/healthz 2>/dev/null; then
      falhas=0
    else
      falhas=$((falhas + 1))
      log "bot: healthz nao respondeu ($falhas/3)"
      # Bot esperando render nao e bot travado: nunca reinicia o bot
      # com o motor ocupado, senao mata a producao em andamento.
      if [ "$falhas" -ge 3 ] && pode_deployar bot && motor_livre; then
        log "bot: travado, reiniciando so ele"
        $COMPOSE restart bot && agora > /tmp/ultimo-deploy-bot
        falhas=0
      fi
    fi
  done
done
