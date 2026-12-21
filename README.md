# Pracinha

> **Onde roda:** na máquina do dono (Windows → WSL → Docker Compose), sem nuvem e
> sem mensalidade. Endereço público: **https://app.pracinha.online**, pelo túnel
> Cloudflare do compose. Fonte da verdade: [`docs/OPERACAO-LOCAL.md`](docs/OPERACAO-LOCAL.md).
> Não existe Render, não existe plano free, não existe hibernação.

> **Fila nova + extensão do Muse (local):** rode o bot com
> `python -m novo servidor` e o motor com
> `PORT=8001 python -m novo servidor-motor`. O `uvicorn app:app` abaixo
> é a geração antiga: ele não tem `/muse` nem a fila nova.

> **Antes de mexer, leia [ALINHAMENTO.md](ALINHAMENTO.md)** — prompt de alinhamento do dono: simplificar, um botão de cada vez, MVP emissora autônoma.
>
> **Quer adotar um Pracinha? Leia o [MANUAL-ADOCAO.md](MANUAL-ADOCAO.md)** — o que ele faz, o funil de três coisas e o preço (hipótese, não decidido).
>
> **IA nova aqui? Faça o [TREINAMENTO-IA.md](TREINAMENTO-IA.md)** — curso em conversa pra percorrer o código, as ferramentas e o projeto antes de mexer.

Atendimento automático das DMs do Instagram (`@el_john_john04`) e da página do Facebook,
com venda do "Método Pracinha — manual analítico" por Mercado Pago.

## O que faz

- Responde DM e comentário (texto, imagem, áudio não), com resposta humana e fallback.
- Qualifica a conversa: detecta intenção de compra, manda a capa, o botão de pagamento e o link.
- Entrega o PDF depois do pagamento (anexo no direct ou link assinado com validade de 24h).
- Fila de lembretes: follow-up de 60 min e Pix parado de 40 min (cancela quando a pessoa paga).
- Pede o WhatsApp para o Dr. John retornar e guarda o lead.
- Painel do dono em `/painel`: funil, conversas, raio-x, laboratório, posts, pausar bot e responder na mão.
- Fila de posts do feed: o dono joga foto + legenda no painel e o sistema publica sozinho
  nos horários configurados (`POST_HORARIOS`, padrão `08:00,12:00,19:00`, fuso de Brasília).
  Foto pode ser enviada pelo painel (vai para o bucket `posts` do Supabase) ou colada como URL.

## Como rodar

```bash
pip install -r requirements.txt
# bot novo (fila + extensão do Muse + painel):
python -m novo servidor
# bot antigo (app.py, sem /muse):
uvicorn app:app --reload
```

Variáveis obrigatórias: `META_VERIFY_TOKEN`, `IG_ID`, `IG_ACCESS_TOKEN`, `APP_SECRET`,
`PUBLIC_URL`, `SUPABASE_URL`, `SUPABASE_KEY`, `MP_ACCESS_TOKEN`, `MP_WEBHOOK_SECRET`,
`KIT_PRECO_VALOR`. Opcionais: `PAINEL_SENHA`, `ALERTA_WEBHOOK`, `DATA_DIR`, `DRY_RUN`,
`OFFER_AUDITORIA_PRECO`, `POST_HORARIOS`, `POSTS_SEGREDO`. Opcionais de posts:
`POST_HORARIOS` (lista `HH:MM` separada por vírgula) e `POSTS_SEGREDO` (chave do tique
externo; sem ela vale `PAINEL_SENHA`).

## Publicação agendada no Instagram

O relógio dos posts é o laço interno (`_loop_agenda`), que roda a cada 60 s
enquanto o container estiver de pé. Como o compose usa `restart: unless-stopped`,
não precisa de cron externo nem de despertador: o bot está sempre acordado.

O endpoint `GET /tique/posts` continua existindo para quem quiser disparar a
grade de fora (por exemplo, depois de um deploy). Ele responde na hora e roda em
segundo plano — a resposta é `{"ok": true, "rodando": true}`, e não a contagem de
pendentes.

Sem `POSTS_SEGREDO` o tique é aberto — ele só publica post cuja hora já passou,
então não dá para adiantar publicação por ele. Definindo `POSTS_SEGREDO`, o tique
passa a exigir `?chave=...`.

A fila fica no bucket `docs` do Supabase (`fila-posts.json`), porque o container
é recriado a cada deploy do vigia e o disco vai junto. Antes de publicar, o post é
reservado (`status=publicando`), para que dois pedidos simultâneos não publiquem
o mesmo post duas vezes.

O token do Instagram precisa da permissão `instagram_content_publish` e o `IG_ID` deve
ser o ID numérico do usuário profissional (não `me`) para a publicação funcionar.

## Aviso quando o bot falha

Quando um envio é recusado, a fila de lembretes trava ou uma rota estoura, o bot manda uma
mensagem no WhatsApp do dono com o tipo do erro. O número fica em `ALERTA_WHATSAPP`
(padrão `554899880030`, o número que o CallMeBot ativou) e precisa de um canal configurado:

- **CallMeBot** (grátis, 2 minutos): mande `I allow callmebot to send me messages` para
  `+34 644 66 32 62` no WhatsApp, receba a chave e coloque em `CALLMEBOT_KEY`.
- **WhatsApp Cloud API**: `WA_PHONE_ID` + `WA_TOKEN`.
- **Sem WhatsApp**: `ALERTA_WEBHOOK` (Discord, Slack, Telegram) recebe o mesmo texto.

O mesmo aviso não repete por 5 minutos, para não virar enxurrada quando a Meta cai.

## Limites conhecidos

- Roda em **uma instância só**: dedup de mensagem, histórico curto, limite de ritmo e mute
  ficam em memória. O estado do WhatsApp e a fila de lembretes vão para arquivo.
- Áudio não é transcrito: o modelo usado só entende texto.
- O arquivo de estado vive no disco do container, que é recriado a cada deploy do vigia.

## Testes

```bash
python -m pytest tests -q
```

Nenhum teste fala com Supabase, Mercado Pago ou modelo de verdade (`tests/conftest.py`).

## Extensão do Muse (sem gastar token no trabalho pesado)

O Muse orquestra pelo celular e chama a API local `/muse/*`; o bot
enfileira e publica, o motor (`pracinha-cortes`) pesquisa, baixa, corta
em clipes de 3–5s, narra, monta e confere. O contrato completo, com os
exemplos e as regras de token, está em [`EXTENSAO-MUSE.md`](EXTENSAO-MUSE.md);
o schema para importar as ferramentas está em
[`extensao-muse.openapi.json`](extensao-muse.openapi.json).

```bash
python -m novo servidor          # bot + API /muse + painel
# motor, no outro repo:
python -m novo servidor-motor    # /pesquisar, /baixar, /cortar, /editar
```

Chave: `X-Muse-Chave` (fallback `CORTES_CHAVE`/`PAINEL_SENHA`). Sem
chave configurada, ação responde 503; publicar exige `"aprovar": true`.
O painel em `/painel` é leitura/estado: quem opera é o Muse.

## Documentos

- `docs/APP_REVIEW.md` — SQL do banco, permissões da Meta, roteiro do vídeo de revisão.
- `AGENTS.md` — convenções para quem for mexer no código.
