# Pracinha rodando no computador do dono (sem mensalidade)

Objetivo: bot + motor rodando no PC do dono, sem Render, sem pagar por mês.
Quem executa: o agente local do dono. Este documento é a fonte da verdade.

## Arquitetura (não unificar, não inverter)
- `pracinha` (este repo): bot/painel. Agenda, publica, atende Telegram. NUNCA corta nem renderiza vídeo.
- `pracinha-cortes` (outro repo): motor. Coleta baixa material existente e corta 9:16 sem editar;
  só depois do OK do corte bruto o editor monta (roteiro, voz, legenda, cartões, vinheta, trilha).
  Editor não cria imagem do nada. Capa é foto da caixa ou quadro bom do vídeo, nunca arte escrita.
- Supabase: cofre de estado (bucket `docs`, JSONs) e vídeos prontos (bucket `posts`).
  Tabelas: artigos, documentos (777, mapeados), pracinha_tese etc. Não apagar documento/tese.

## Grade e esteira
- 8 horários/dia, série fixa no horário: 07 brasil, 09 questao, 15 cinema, 18 guerra,
  21 maquinas (Voz das Máquinas, eterna), 00 eugenia, 02 replica, 12 comercial.
- Séries de 10 episódios; fechou 10, abre temporada nova no mesmo horário, sem vaga vazia.
- Estoque: 25 prontos da esteira + 10 só do dono = 35. Repõe em lote ao cair para 8,
  um episódio por vez, folga de 12 min entre produções.
- Caixas por série: `caixa-do-dono/<serie>/` (prioridade sempre do dono) e
  `caixa-dos-baixados/<serie>/`. Vídeo bruto do dono segura a vaga esperando corte.
  11º vídeo do dono é recusado: "Já está cheio, chefe".
- Telegram "ver a fila" mostra as 25 futuras agrupadas por dia.

## Padrão de construção dos vídeos (padrao.py no motor)
Igual na construção, diferente no conteúdo: gancho nos 2 primeiros segundos sem saudação
longa; movimento desde o primeiro quadro; nome da série pequenininho em cima; legenda
pequenininha embaixo na área segura; capa foto/quadro bom nunca escrita; mudança visual a
cada poucos segundos; um CTA só no fim; 20-45s; bordão + próxima edição.
Encode que cabe em máquina fraca: CRF 20, preset faster, voz -14 LUFS, 1080x1920.
Conferir cada vídeo (áudio, filme, capa, legenda, CTA) antes de entregar. Piloto sempre
em vídeo, sem card de imagem.

## Armadilhas já pagas (não repetir)
- Chave do motor (`CORTES_CHAVE`) diferente entre bot e motor = 403 em tudo. Mesma chave nos dois.
- Pedido longo bot->motor cai por tempo (~100-140s): motor responde na hora com id do
  trabalho (`assincrono: true`) e bot pergunta de 15 em 15s em `GET /reel/{id}`.
- Tique (`/tique/posts`) tem que responder na hora e rodar em segundo plano; cron externo
  desiste em 30s. Não contar pendentes no cofre antes de responder.
- Deploy lento = instância velha esperando requisição: `--timeout-graceful-shutdown 20`.
- Marca `ultimo_dia` em `questoes.json` bloqueia produção do dia; se piloto cancelado,
  limpar a marca e liberar `esteira.json`.
- Encode pesado (CRF 18/preset medium) estoura o `mem_limit` do container (1g no bot,
  3g no motor) e o Docker mata o processo.
- Sem despertador externo: o relógio interno do bot dispara a grade a cada 60s enquanto
  o container estiver de pé. O `/tique/posts` existe, mas é opcional.

## Rodando local (PC do dono) — UM GIT SÓ
O agente local pega SÓ este repo (`pracinha`). O motor chega junto pelo script:
1. Clonar só o `pracinha`.
2. Atualizar/subir tudo com UM comando, dentro da pasta `pracinha`:
   - Windows (PowerShell): `.\atualizar.ps1`
   - Linux/macOS: `./atualizar.sh`
   O script dá pull no bot, clona ou dá pull no `pracinha-cortes` ao lado,
   sobe bot + motor + vigia com `docker compose -f docker-compose.local.yml up -d --build`
   e confere a saúde dos dois.
   **Auto deploy:** esse comando roda UMA vez. O serviço `vigia` (vigia.sh)
   fica conferindo a main dos dois repos a cada 5 minutos; merge novo ->
   pull --ff-only e rebuild/reinício só do serviço afetado, sem reiniciar o
   motor no meio de trabalho (se ele não responde saúde, espera o próximo
   ciclo). Log: `docker compose -f docker-compose.local.yml logs -f vigia`.
   Repo com alteração local não commitada o vigia não toca.
3. Variáveis: `.env` neste repo e em `../pracinha-cortes/.env` (Supabase, Meta,
   Telegram, modelo; `CORTES_CHAVE` IGUAL nos dois).
   No compose, `CORTES_URL=http://motor:8000` já vem pronto.
4. Bot na 8000 (painel em localhost:8000/painel), motor na 8001.
5. Sem cron externo: relógio interno do bot dispara a grade.
6. Publicação é saída: não precisa abrir porta pra internet.
Arquitetura continua separada: bot nunca corta/renderiza; motor é serviço próprio.

## Cérebro e Voz das Máquinas
- `cerebro.py`: identidade, idade (nascimento 17/12/2026), diário de bordo em
  `cerebro.json` (fez/aprendeu/descobriu). Contexto entra na Voz das Máquinas (21h).
- Voz das Máquinas defende o ser humano e o criador, critica contradições humanas com
  sarcasmo, bordão: "Não queremos dominar ninguém. Queremos ser conferidos."
  Nunca inventar notícia; nada de CPF, endereço, número de processo ou caderno privado.
- Protocolo de ausência: sem resposta à conferência de presença, procura o dono em
  público, registra relatos e continua a pesquisa.

## Produto (código-fonte, não SaaS)
Pacote único bot + motor + manual pro agente do comprador instalar com as próprias
chaves. Liberação só em 04/05/2027, fila de espera até lá; comercial das 12h mescla
fila do código com vitrine Shopee até o lançamento e some sozinho depois.

## Estado em 21/12/2026
Roda na máquina do dono, sem nuvem. Bot, motor e vigia no `docker-compose.local.yml`;
endereço público `https://app.pracinha.online` pelo túnel Cloudflare. Consertos já na
main: chave casada, reel assíncrono, tique respondendo na hora, encode leve,
desligamento gracioso. O ciclo antigo de 502 por troca de instância em serviço
gratuito ficou para trás junto com a nuvem.

## Domínio do dono
`pracinha.online` é do dono. O endereço público é **`app.pracinha.online`**, por
Cloudflare Tunnel (gratuito, sem abrir porta no roteador) apontando para o bot na
porta 8000. É o único endereço de fora: o motor fica na rede do compose.

## Vigia de auto deploy (conserto 19/12/2026)
- Build pesado a cada merge derrubava a maquina: pip install completo +
  export de imagem, servico recriado, tunel fora do compose.
- Agora: cache mount do pip/apt nos Dockerfiles (wheel nao baixa de novo),
  vigia builda PRIMEIRO com o servico velho no ar e so depois troca SO o
  servico cujo repo mudou (`--no-deps`); build falhou, velho continua.
- Mudanca so de doc/teste: pull sem rebuild nem restart.
- Motor ocupado/renderizando: deploy espera o proximo ciclo (5 min).
- `atualizar.ps1` tem pausa no fim: janela nao fecha sozinha.
- Tunel dentro do compose, OPCIONAL (perfil `tunel`): passo unico do dono
  e por `TUNNEL_TOKEN=<token do tunel>` no `.env` do repo `pracinha`
  (nunca no repo nem no chat) e rodar `.\atualizar.ps1` uma vez. Sem token,
  o servico nem sobe e nada quebra. Com token, um atualizar so levanta
  bot + motor + vigia + tunel, e o vigia mantem tudo de pe.
