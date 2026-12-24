# Instalação — Pracinha Publisher

Guia para quem recebe o pacote e quer rodar o próprio Pracinha.
Tudo aqui é passo a passo: cada `.env` é seu, criado do zero.

## O que você recebe

Dois repositórios irmãos (clonar os dois na mesma pasta):

```
pratica/            ← o bot (atendimento, vendas, publicação, painel)
pracinha-cortes/    ← o motor (pesquisa, vídeo, narração, render)
```

Requisitos na máquina: **Docker Desktop** e **ffmpeg** (já vem na imagem
do motor — você não instala nada além do Docker).

## Passo 1 — Clonar

```bash
git clone <url-do-repo-pracinha> pratica
git clone <url-do-repo-pracinha-cortes> pracinha-cortes
```

Os dois precisam ficar lado a lado: o compose do bot builda o motor a
partir de `../pracinha-cortes`.

## Passo 2 — Subir o Supabase (o cofre)

1. Crie um projeto grátis em https://supabase.com
2. Anote **Project URL** e **service_role key** (Settings → API)
3. Crie um bucket público chamado `posts` (Storage → New bucket →
   public) — é onde os vídeos prontos ficam

## Passo 3 — Preencher o `.env` do bot

```bash
cp .env.example .env
```

Obrigatórios para o bot funcionar de verdade:

| Variável | Onde conseguir |
|---|---|
| `SUPABASE_URL` / `SUPABASE_KEY` | seu projeto Supabase (passo 2) |
| `PAINEL_SENHA` | invente uma senha forte (16+ chars) — é a senha do seu painel |
| `META_VERIFY_TOKEN` | invente uma string aleatória |
| `APP_SECRET` | invente 32+ caracteres aleatórios |
| `POSTS_SEGREDO` / `PAINEL_SEGREDO` / `KIT_SEGREDO` | strings aleatórias suas |
| `PUBLIC_URL` | o endereço público do seu bot (ex: `https://seu-dominio.com`) |

Opcionais por canal (sem eles, o canal fica desligado e o resto funciona):

| Canal | Variáveis | Como conseguir |
|---|---|---|
| Instagram/Meta | `IG_ID`, `IG_ACCESS_TOKEN`, `FB_PAGE_ID`, `PAGE_ACCESS_TOKEN`, `APP_ID`, `OAUTH_STATE`, `OAUTH_REDIRECT_URI` | Meta for Developers → seu app → token de longa duração |
| YouTube | (nenhuma no .env — a autorização é pelo navegador) | suba o bot, abra `PUBLIC_URL/youtube/auth`, autorize com sua conta Google |
| Pinterest | `PINTEREST_APP_ID`, `PINTEREST_APP_SECRET`, `PINTEREST_BOARD_ID` | developers.pinterest.com → seu app → depois `/pinterest/auth` |
| Mercado Pago | `MP_ACCESS_TOKEN`, `MP_WEBHOOK_SECRET`, `KIT_PRECO_VALOR` | painel do MP → credenciais de produção |
| Cérebro (LLM) | `MODEL_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` | qualquer provedor compatível com OpenAI; sem chave o bot responde com texto padrão |
| Telegram (avisos) | `TELEGRAM_TOKEN`, `TELEGRAM_SECRET`, `TELEGRAM_DONO` | @BotFather → token; DONO = seu chat_id |

## Passo 4 — Preencher o `.env` do motor

```bash
cd ../pracinha-cortes && cp .env.example .env
```

| Variável | Valor |
|---|---|
| `SUPABASE_URL` / `SUPABASE_KEY` | **as mesmas** do bot |
| `POSTS_BUCKET` / `POSTS_BUCKET_PUBLICO` | **as mesmas** do bot |
| `CORTES_CHAVE` | invente uma chave forte — **tem que ser IGUAL** ao `CORTES_CHAVE` do `.env` do bot |
| `PEXELS_KEY` / `PIXABAY_KEY` | grátis em pexels.com/api e pixabay.com/api-key — fontes de vídeo |

## Passo 5 — Subir

```bash
cd pratica
docker compose -f docker-compose.local.yml up -d --build
```

Isso sobe: bot (porta 8000), motor (8001), vigia de auto-deploy e,
se `TUNNEL_TOKEN` estiver no `.env`, o túnel Cloudflare.

Verifique:

```bash
curl http://localhost:8000/healthz   # bot
curl http://localhost:8001/saude     # motor
```

## Passo 6 — Endereço público (opcional mas recomendado)

Sem túnel/domínio, o bot só existe na sua máquina — webhooks da Meta,
YouTube e Pinterest não alcançam. Opções:

- **Cloudflare Tunnel** (grátis): `cloudflared tunnel` com um token —
  veja `config-tunnel-bot.yml` como referência
- **VPS**: suba os containers lá e aponte o domínio

Depois de ter `PUBLIC_URL` no ar, autorize os canais:

- YouTube: `https://SEU-DOMINIO/youtube/auth`
- Pinterest: `https://SEU-DOMINIO/pinterest/auth`

## Passo 7 — Produzir o primeiro vídeo

A produção é **manual por contrato**: quem escreve o roteiro (você ou
uma IA) dispara o motor local:

```bash
docker exec <container-do-bot> python -m novo produzir \
  --serie=personagens --quando=2026-12-26T09:00:00-03:00 \
  --roteiro=/tmp/roteiro.json
```

O contrato do roteiro (JSON) está no `AGENTS.md`, seção "Produção de
episódios". O vídeo pronto entra na fila e publica sozinho no horário
da grade (`novo/grade.py`: 9h personagens, 12h guerra, 15h comercial,
18h memes, 20h leis, 19h30 longo do YouTube).

## O que NÃO vem no pacote

- Suas contas (Instagram, YouTube, Pinterest, Mercado Pago, Supabase)
  — são suas, criadas nos passos acima
- O `.env` — você cria do zero, é o que separa "código" de "operação"
- Os vídeos produzidos — o motor gera na sua máquina, sem nuvem de vídeo

Dúvida em qualquer passo: o `AGENTS.md` explica a arquitetura e o
`docs/OPERACAO-LOCAL.md` explica o deploy local em detalhe.
