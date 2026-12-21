# Instalação — o Pracinha no seu nome

Este arquivo é a especificação da instalação. Quem lê é o agente de IA que vai
montar o sistema: cada passo tem o resultado esperado, para o agente conferir se
deu certo antes de seguir.

São dois serviços **na máquina do dono** (Docker Compose), um projeto no Supabase
e dois aplicativos na Meta. Não existe passo de nuvem: nada de Render, nada de
plano free, nada de hibernação. O endereço público é `https://app.pracinha.online`,
apontado por um túnel Cloudflare para a porta 8000 da própria máquina.

## O que você vai precisar

- Docker com Compose (no Windows, Docker Desktop com WSL2).
- Conta no GitHub, no Supabase e no Mercado Pago.
- Página do Facebook e conta do Instagram profissional (para o chat).
- Uma chave de modelo compatível com a API da OpenAI (Cloudflare, OpenAI ou outra).
- O código deste repositório. O motor (`pracinha-cortes`) é clonado pelo script.
- O domínio `pracinha.online` e um túnel Cloudflare, se quiser painel e webhook de fora.

## Passo 1 — Supabase

1. Crie um projeto. Guarde `SUPABASE_URL` e a chave de serviço em `SUPABASE_KEY`.
2. Abra o SQL Editor e rode `sql/esquema.sql`. Resultado: as tabelas `leads`,
   `compras` e `mensagens` aparecem no Table Editor, vazias.
3. Em Storage, crie dois buckets:
   - `posts`, **público** — recebe as imagens e os vídeos dos posts.
   - `docs`, **privado** — guarda o PDF do kit, entregue por link assinado.
4. Suba o PDF do kit em `docs` com o nome `metodo-pracinha-manual-analitico.pdf`
   (ou ajuste `KIT_OBJETO`).

## Passo 2 — subir bot e motor na máquina

Um comando só, dentro da pasta `pracinha`:

```bash
./atualizar.sh          # Windows: .\atualizar.ps1
```

O script dá pull neste repo, clona ou atualiza o `pracinha-cortes` ao lado e sobe
bot + motor + vigia com `docker-compose.local.yml`. O bot fica na porta 8000 e o
motor na 8001. O vigia confere a main dos dois repos a cada 5 minutos e troca só
o serviço que mudou.

Preencha `.env` neste repo **e** em `../pracinha-cortes/.env`. `CORTES_CHAVE`
precisa ser **o mesmo valor nos dois**; chave diferente = 403 em tudo.

Variáveis obrigatórias:

| Variável | Para que serve |
| --- | --- |
| `SUPABASE_URL`, `SUPABASE_KEY` | banco e Storage |
| `PUBLIC_URL` | `https://app.pracinha.online` |
| `PAINEL_SENHA` | senha do painel e do endpoint de publicação |
| `POSTS_SEGREDO` | assina os links de publicação do painel |
| `META_VERIFY_TOKEN` | verificação do webhook da Meta |
| `APP_SECRET` | valida a assinatura das mensagens da Meta |
| `IG_ID`, `IG_ACCESS_TOKEN` | publicar e responder no Instagram |
| `PAGE_ID`, `PAGE_ACCESS_TOKEN` | página do Facebook |
| `LLM_MODEL`, `LLM_BASE_URL`, `CF_API_TOKEN` ou `MODEL_API_KEY` | modelo que escreve as legendas |
| `CORTES_URL`, `CORTES_CHAVE` | motor de vídeo: `CORTES_URL=http://motor:8000` |
| `MP_ACCESS_TOKEN`, `MP_WEBHOOK_SECRET` | Mercado Pago |
| `KIT_PRECO_VALOR`, `KIT_SEGREDO` | preço do kit e assinatura do link de entrega |
| `MANUAL_LINK` | link do manual que o chat oferece (opcional) |

Resultado esperado: `GET http://localhost:8000/healthz` responde 200, o painel abre
em `http://localhost:8000/painel` e `GET http://localhost:8001/saude` responde `ok`.

O motor é quem grava todo vídeo: corta filme do acervo em 9:16, monta o reel com
narração e sobe o mp4 no bucket `posts`. O bot só pede e recebe o endereço. O
`Dockerfile` do `pracinha-cortes` roda `python -m novo servidor-motor`; o
`Dockerfile.cortes` é o worker antigo e não tem `/pesquisar`, `/baixar`, `/cortar`
nem `/editar` — não use.

## Passo 3 — endereço público (túnel Cloudflare)

O Muse no celular e os webhooks da Meta não alcançam `127.0.0.1`. O caminho é o
túnel do próprio compose:

1. Crie o túnel no painel Cloudflare apontando para `http://bot:8000`.
2. Aponte `app.pracinha.online` para esse túnel.
3. Ponha `TUNNEL_TOKEN=<token do túnel>` no `.env` deste repo (nunca no repo nem
   no chat) e rode `./atualizar.sh` de novo.

Sem token o serviço `tunel` nem sobe e nada quebra — só não há acesso de fora. Com
token, um comando levanta bot + motor + vigia + túnel, e o vigia mantém tudo de pé.
Não abra porta no roteador.

Resultado esperado: `https://app.pracinha.online/healthz` responde 200 de fora.

## Passo 4 — Meta

1. Crie o aplicativo no Meta for Developers, tipo empresa.
2. Adicione o produto Instagram Graph API e conecte a conta profissional.
3. Webhook: `https://app.pracinha.online/webhook`, com o mesmo
   `META_VERIFY_TOKEN` das variáveis. Assine os eventos de mensagem.
4. Peça as permissões de mensagem e de publicação de conteúdo.
5. Gere o token de longa duração e ponha em `IG_ACCESS_TOKEN`.

Resultado esperado: mandar "oi" no direct faz o bot responder em segundos.

## Passo 5 — Mercado Pago

1. Crie a aplicação e copie o access token para `MP_ACCESS_TOKEN`.
2. Webhook de pagamento para `https://app.pracinha.online/mp/webhook`.
3. Guarde o segredo do webhook em `MP_WEBHOOK_SECRET`.

Resultado esperado: uma compra de teste aparece em `compras` e o comprador
recebe o link assinado do PDF.

## Passo 6 — Conferir se está tudo de pé

- `GET /healthz` → 200 (local e pelo domínio).
- `GET /saude` no motor → `ok`.
- `docker compose -f docker-compose.local.yml ps` → bot, motor e vigia `healthy`.
- Painel: contadores de leads, inscritos, compras e receita aparecem.
- Um post de teste sai com imagem ou vídeo do bucket `posts`.

Se algum passo falhar, o motivo aparece no log do serviço:
`docker compose -f docker-compose.local.yml logs -f bot` (ou `motor`). Cada módulo
imprime o que faltou antes de desistir.
