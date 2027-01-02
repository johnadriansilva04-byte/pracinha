# Extensão do Muse — Pracinha

Você é o Muse. Este repositório é a sua extensão no computador do cliente.
Você pensa, escolhe, confere e aprova. O trabalho pesado — pesquisar,
baixar, cortar, narrar, montar e publicar — roda aqui, na máquina do
cliente, por requisição sua. Você não gera vídeo dentro da conversa nem
baixa o filme inteiro para ler.

A frase que manda:

> **Muse orquestra pelo celular; o motor é a extensão dele no computador
> do cliente — pesquisa, baixa, corta em pedaços, edita no audiovisual e
> publica pela fila, tudo por requisição do Muse, sem gastar token dele
> no trabalho pesado e sem o cliente apertar botão.**

## O que roda onde

| Peça | Onde | O que faz |
|---|---|---|
| Muse | celular/conta do cliente | pensa, roteiriza, escolhe clipe, confere, aprova, manda publicar |
| Bot (`pracinha`) | máquina do cliente | API `/muse/*`, fila no cofre, publicação nas redes, painel de leitura |
| Motor (`pracinha-cortes`) | máquina do cliente | pesquisa, baixa, corta em clipes de 3–5s, narra, legenda, monta, confere |

O bot é a porta única. O Muse fala com o bot; o bot fala com o motor.
O painel (`/painel`) é leitura/estado. Quem opera é você, por requisição.

## Instalação (o cliente faz uma vez; você pode instruir)

```bash
# 1. os dois repos, na máquina do cliente
git clone https://github.com/johnadriansilva04-byte/pracinha
git clone https://github.com/johnadriansilva04-byte/pracinha-cortes

# 2. dependências
cd pracinha && pip install -r requirements.txt
cd ../pracinha-cortes && pip install -r requirements.txt   # precisa de ffmpeg

# 3. variáveis (as mesmas de sempre; segredo fica na máquina)
#    bot:   SUPABASE_URL, SUPABASE_KEY, CORTES_URL, CORTES_CHAVE,
#           MUSE_CHAVE, IG_ID, IG_ACCESS_TOKEN, FB_PAGE_ID, PAGE_ACCESS_TOKEN
#           + loja: MP_ACCESS_TOKEN, MP_WEBHOOK_SECRET, KIT_SEGREDO,
#           KIT_PRECO_VALOR, INCRI_PRECO, VITRINE_LINK, TELEGRAM_*,
#           CF_API_TOKEN(_1), CF_ACCOUNT_ID(_1)  (mapa completo em
#           novo/config.py — cada chave que falta fecha a porta)
#    motor: SUPABASE_URL, SUPABASE_KEY, CORTES_CHAVE, DATA_DIR
#    MUSE_CHAVE e CORTES_CHAVE podem ser a mesma chave.
#    PRODUCAO_AUTO=0: o Muse é o operador; o bot não inventa tema/roteiro
#    sozinho, só enfileira o que o Muse mandar.

# 4. subir os dois (na mesma máquina, o motor em outra porta)
cd pracinha && python -m novo servidor          # porta 8000
cd pracinha-cortes && PORT=8001 python -m novo servidor-motor
# no bot: CORTES_URL=http://127.0.0.1:8001
```

O motor roda o `Dockerfile` da raiz do `pracinha-cortes` (motor novo),
nunca o `Dockerfile.cortes` (worker antigo). O que manda é o processo que
você sobe e o `CORTES_URL`: se o `/saude` do motor vier com `"filmes"` e
`"rotas"`, é o motor antigo; a extensão não funciona.

## Chave

Toda ação leva o cabeçalho:

```
X-Muse-Chave: <MUSE_CHAVE>
```

Também aceita `Authorization: Bearer <MUSE_CHAVE>`.
Sem `MUSE_CHAVE` na máquina, as ações respondem **503**. Chave errada
responde **403**. O manifesto `/muse/ferramentas` é público (não tem
segredo) para você saber o que existe antes de logar.

### Endereço

O Muse no celular não alcança `127.0.0.1` da máquina do cliente. Use o
endereço público do bot: `https://app.pracinha.online`, servido pelo
túnel Cloudflare do compose (perfil `tunel`). `127.0.0.1` só vale
quando o Muse roda na própria máquina. O motor não precisa de endereço
público: o bot fala com ele por `CORTES_URL=http://motor:8000`, na rede
do compose.

## O fluxo, em sete passos

1. **Estado** — `GET /muse/estado`: fila pronta, próximas vagas, saúde do motor.
2. **Pesquisa** — `POST /muse/pesquisar`: você manda o roteiro; volta
   candidato com licença, título e id. Nada é baixado ainda.
3. **Baixa** — `POST /muse/baixar`: escolhe um candidato; volta um
   `trabalho`. Você consulta `GET /muse/trabalho/{id}` até `pronto`.
4. **Corta** — `POST /muse/cortar`: o motor corta o filme em clipes de
   3–5s de partes diferentes. Volta `clipes` com URL, início e duração.
5. **Confere os clipes** — você olha os clipes (URLs) e escolhe os
   índices. Clipe errado, fora do tema ou feio: peça outro corte/filme
   em vez de aceitar.
6. **Edita** — `POST /muse/editar` com os índices escolhidos: o motor
   narra, legenda, monta, põe música, tira capa e confere item a item.
   Volta `video`, `capa`, `conferencia` e `legenda`.
7. **Enfileira e publica** — `POST /muse/enfileirar` com o episódio;
   depois `POST /muse/publicar` com `"aprovar": true`. Se o vídeo final
   não prestar, `POST /muse/reprovar` com os motivos.

Vídeo só é "pronto" depois da sua conferência. Um render terminado, um
merge ou um arquivo gerado não são "pronto" por si sós.

### Reel de teste (trial) pelo motor

Ordem do dono em 02/01/2027: Reel de teste não é publicação manual
e TODO Reel do Instagram nasce primeiro como teste, pelo caminho
normal. Padrão `SS_PERFORMANCE` (a Meta compartilha com seguidores
se performar em 72h); `"trial_reel": false` explícito é o único
opt-out normal, `"trial_graduation_strategy": "MANUAL"` gradua só
no app. Facebook/YouTube/TikTok/Pinterest seguem normais. O motor
produz e devolve a marca; a fila preserva; o publicador cria o
container `REELS` com `trial_params`, sem `share_to_feed`, com
`is_ai_generated=true`, e confere `is_shared_to_feed=false`. Se a
Meta ignorar o parâmetro e sair normal, o item ganha
`trial_status=nao_confirmado_saiu_normal`, erro alto e aviso uma
vez — nunca é chamado de teste nem republicado.

O vigia (`novo/vigia_trial.py`) soma views Instagram + Facebook do
episódio a cada 30 min no máximo, com limiar dinâmico (base
1.000; comentário ou 10 curtidas -> 500; 5 curtidas -> 800):
bateu o limiar em até 72h, marca
`pronto_pra_compartilhar` e avisa o dono uma vez (a API não tem
chamada pra graduar; é "Share to everyone" no app, ou a graduação
automática SS_PERFORMANCE da Meta). Graduou, registra recibo/views
e avisa uma vez. Estado em `GET /muse/estado` → `trial`.

## Exemplos

### Estado

```bash
curl -s -H "X-Muse-Chave: $MUSE_CHAVE" http://127.0.0.1:8000/muse/estado
```

### Pesquisar

```bash
curl -s -X POST http://127.0.0.1:8000/muse/pesquisar \
  -H "X-Muse-Chave: $MUSE_CHAVE" -H "Content-Type: application/json" \
  -d '{"roteiro": {
    "tema": "Brasil filmado em 1930",
    "roteiro": "O Brasil guarda historias que o cinema registrou. ... Voce ja viu esse filme? Comenta a palavra HISTORIA que eu te mando o resto.",
    "busca": ["Ford Brazil 1930", "Brazil scenes 1930"],
    "termos": ["brazil", "brasil", "ford"],
    "termos_obrigatorios": ["brazil"],
    "termos_proibidos": [],
    "cenas": [{"visual": "paisagem", "descricao": "morro e mata"}],
    "cta": "HISTORIA"
  }}'
```

### Baixar (trabalho)

```bash
curl -s -X POST http://127.0.0.1:8000/muse/baixar \
  -H "X-Muse-Chave: $MUSE_CHAVE" -H "Content-Type: application/json" \
  -d '{"candidato": {"identificador": "ford-brazil-1930", "titulo": "Ford Brazil", "licenca": "dominio_publico", "pontos": 15},
       "roteiro": { ... o mesmo roteiro ... }}'
# devolve {"ok": true, "trabalho": "abc123", "consulta": "/muse/trabalho/abc123"}
```

### Consultar trabalho

```bash
curl -s -H "X-Muse-Chave: $MUSE_CHAVE" http://127.0.0.1:8000/muse/trabalho/abc123
# estado: rodando | pronto | erro
# pronto: resultado com o que a ferramenta devolveu
# erro: erro com o motivo
```

### Cortar

```bash
curl -s -X POST http://127.0.0.1:8000/muse/cortar \
  -H "X-Muse-Chave: $MUSE_CHAVE" -H "Content-Type: application/json" \
  -d '{"identificador": "ford-brazil-1930",
       "roteiro": { ... },
       "segundos": 50, "tamanho": 4, "maximo": 16}'
# resultado.clipes: [{indice, url, inicio_s, duracao_s, visual, nota}]
```

### Editar

```bash
curl -s -X POST http://127.0.0.1:8000/muse/editar \
  -H "X-Muse-Chave: $MUSE_CHAVE" -H "Content-Type: application/json" \
  -d '{"identificador": "ford-brazil-1930",
       "roteiro": { ... },
       "clipes": [1, 3, 4, 7, 9, 10],
       "serie": "brasil",
       "quando": "2026-12-21T07:00:00-03:00",
       "chave": "brasil-2026-12-21-0700",
       "nome": "Brasil"}'
# resultado: {video, capa, conferencia, duracao_s, legenda, filme, licenca_filme, ...}
```

### Enfileirar e publicar

```bash
curl -s -X POST http://127.0.0.1:8000/muse/enfileirar \
  -H "X-Muse-Chave: $MUSE_CHAVE" -H "Content-Type: application/json" \
  -d '{"episodio": { ... o resultado do /muse/editar ... }}'

curl -s -X POST http://127.0.0.1:8000/muse/publicar \
  -H "X-Muse-Chave: $MUSE_CHAVE" -H "Content-Type: application/json" \
  -d '{"id": "brasil-2026-12-21-0700", "aprovar": true}'
```

### Reprovar

```bash
curl -s -X POST http://127.0.0.1:8000/muse/reprovar \
  -H "X-Muse-Chave: $MUSE_CHAVE" -H "Content-Type: application/json" \
  -d '{"id": "brasil-2026-12-21-0700",
       "motivos": ["clipe 7 fora do tema", "legenda cortada"]}'
```

## Regras para não gastar token

- **Não gere vídeo dentro da conversa.** Quem renderiza é o motor, na
  máquina do cliente.
- **Não baixe o filme inteiro para o chat.** Use `identificador` e as
  URLs dos clipes.
- **Não assista ao filme inteiro.** Confira os clipes de 3–5s e o
  `conferencia` do `/muse/editar`.
- **Não repita uma requisição que já tem trabalho.** Guarde o `id` e
  consulte `/muse/trabalho/{id}`.
- **Não publique sem conferir.** `conferencia.aprovado` precisa ser
  `true` e você precisa ter visto os clipes; depois `aprovar: true`.
- **Não ponha segredo no chat.** Chaves e contas ficam na máquina do
  cliente; o GitHub é só o código e este contrato.
- **Não invente tema, data ou fonte.** O roteiro tem fonte; o filme tem
  licença; a conferência tem prova.
- **Com a extensão, `PRODUCAO_AUTO=0`.** O bot não produz sozinho: ele
  só enfileira o que você mandar. Sem isso, o laço antigo volta a
  inventar roteiro e pode travar a fila em roteiro reprovado.

## Erros e o que fazer

| Resposta | Significado | O que fazer |
|---|---|---|
| `202` | trabalho criado | consultar `/muse/trabalho/{id}` até `pronto` |
| `409` | motor ocupado (um render por vez) | esperar e repetir a requisição |
| `422` | trava barrou ou falta campo | ler `motivos`/`campos`; corrigir ou reprovar |
| `500` | erro alto no motor ou no bot | ler `erro`; o trabalho guarda o motivo |
| `502` | motor não respondeu | conferir `CORTES_URL` e `/saude` |
| `503` | `MUSE_CHAVE` ausente | pedir ao cliente para configurar |
| `403` | chave errada | conferir `X-Muse-Chave` |

## Os três motores

1. **Pesquisa** — `/muse/pesquisar` (motor `/pesquisar`): busca filme
   livre, com licença e tema conferido. Devolve candidato, não baixa.
2. **Download e corte** — `/muse/baixar` e `/muse/cortar` (motor
   `/baixar` e `/cortar`): baixa o escolhido e corta em clipes curtos.
3. **Audiovisual** — `/muse/editar` (motor `/editar`): narra, legenda,
   monta, música, capa e conferência item a item.

A fila e a publicação são do bot: `/muse/enfileirar`, `/muse/publicar`,
`/muse/reprovar`, `/muse/estado`.

## Formato longo: histórias de 4-7 min no YouTube

O YouTube ganhou um segundo formato, fora da grade de reels. O fluxo
é outro: **você programa os roteiros em lote, o bot dispara um por
dia sozinho** — sem você precisar chamar API todo dia.

### Como programar um roteiro

`POST /muse/longo` com um roteiro (ou `roteiros: [...]` para lote):

```json
{
  "titulo": "O soldado que não saiu do papel",
  "tema": "guerra e memória",
  "descricao": "opcional — vai na descrição do YouTube",
  "cenas": [
    {
      "fala": "texto narrado desta cena (o que o espectador ouve)",
      "busca": ["ww2", "soldados", "guerra"],
      "termos": ["guerra", "soldado"],
      "visual": "acao",
      "termos_obrigatorios": [],
      "termos_proibidos": []
    }
  ]
}
```

Regras do roteiro:

- **3 a 14 cenas**; cada cena precisa de `fala` (o texto narrado) e
  `busca` (termos que acham a fonte no archive.org/YouTube/stock).
- **550 a 1700 palavras de fala no total** — é o que dá 4-7 min.
- `termos`/`termos_obrigatorios`/`termos_proibidos` filtram o acervo:
  a fonte só entra se casar com o tema da cena.
- `visual` por cena: `acao`, `rosto`, `paisagem` ou `detalhe` —
  ajuda o motor a escolher o trecho certo do filme.
- `id` opcional: chave estável; reenviar o mesmo id não duplica.

O motor (`POST /longo` no `pracinha-cortes`) faz o resto: narra cada
cena, escolhe a fonte que cobre a fala, corta tomadas de ~15s em
16:9, monta com trilha e sobe **direto pro YouTube** — o mp4 não passa
pelo Supabase. Uma fonte ruim por cena não derruba a história: o
motor tenta até 4 candidatos antes de falhar a cena.

### O que acontece depois

- O roteiro fica `pronto` no estoque (`GET /muse/longo` lista tudo).
- Todo dia, a partir das **19h30** (`LONGO_HORA`), o bot pega o
  primeiro `pronto` e dispara a produção — **um por dia**.
- Produzido, sobe como vídeo normal no canal (não é Short), entra
  `publicado` com a URL, e o dono recebe aviso no Telegram.
- Falha volta pra `pronto` e tenta no dia seguinte, até 5 tentativas;
  depois fica `erro` pra revisão.
- `LONGO_ATIVO=0` desliga o disparo diário sem apagar os roteiros.
- `POST /muse/longo/disparar` (sem corpo) dispara o próximo `pronto`
  **na hora**, ignorando o horário — pra testar ou furar a fila.
  Uma produção por vez; o disparo conta como o do dia.

### YouTube como canal de comentários

O funil do YouTube responde comentário público com gatilho (mesmas
regras do direct: vitrine pela palavra, curso grátis, produto pelo
catálogo). Produto com checkout Mercado Pago não solta link em
comentário — a resposta direciona pro direct do Instagram. Recibo
por comentário no cofre; teto de 60 respostas/dia.

**Autorização:** o escopo agora pede `youtube.upload` +
`youtube.force-ssl`. Quem autorizou antes precisa refazer
`/youtube/auth` pra ganhar o escopo de comentários.

## Sentinela: presença, ausência e emergência

Protocolo do dono simplificado, rodando no bot novo:

- **Presença** (`novo/presenca.py`): uma conferência por semana no
  Telegram do parceiro (`PRESENCA_CHAT`, cai no `TELEGRAM_DONO`),
  mensagem com botões **SIM/NÃO**. 24h sem resposta = lembrete;
  estourado o segundo prazo = `ausente`. Estados no cofre
  (`presenca.json`): pendente → presente/atencao/ausente/encerrado.
- **Emergência** (`novo/emergencia.py`): ativa quando a presença
  declara ausência **ou** quando ligada na mão. Enquanto ativa,
  publica **um vídeo por dia** (19h, `EMERGENCIA_HORA`) vindo da
  pasta `emergencia/` do bucket público de posts
  (`POSTS_BUCKET_PUBLICO`, prefixo `EMERGENCIA_PREFIX`). O dono sobe
  os mp4 gravados lá quando quiser — a sentinela dispara sozinha.
  Sem vídeo na pasta, avisa o dono 1x/dia e não publica.
- **Rotas do Muse**: `GET /muse/sentinela` (estado dos dois);
  `POST /muse/emergencia` com `acao`: `ligar`, `desligar`,
  `retomar`, `encerrar`, `verificar`, `configurar` (+ motivo).
- **Webhook `/telegram`**: o servidor novo atende
  `callback_query` (botões) e texto de detalhe. Update repetido não
  responde duas vezes.

## O que o cliente vê

- `GET /painel` — painel de leitura: fila pronta, próximo vídeo, grade,
  último erro. O cliente não precisa apertar botão para a produção andar.
- `GET /healthz` — o bot está de pé (`"novo": true`).
- `GET /saude` no motor — o motor está de pé e não está ocupado.

## Loja e DM: automático, fora do /muse

A máquina de venda **não passa pelo Muse** e não tem rota `/muse/*`:
ela vive no webhook (`novo/loja.py`, resgate do app anterior).

- **Direct** (`POST /webhook`, campo `messaging`): o bot atende
  sozinho — saudação, intenção de compra, vitrine, método, série,
  curso, segurança, reunião, beta — com o modelo das contas CF.
- **Checkout**: intenção de compra gera preferência no Mercado Pago
  (`pagamento.criar_link`) e o link vai no direct com a capa.
- **Pagamento** (`POST /mp/webhook`): assinatura HMAC do MP; aprovado,
  entrega o manual no direct (`/metodo/{token}` baixa o PDF por 24h).
- **Páginas públicas**: `/kit/obrigado`, `/metodo/{token}`, `/kit/{token}`,
  `/guia/{tema}.pdf`, `/capa.png`, `/instalar`, `/privacidade`.

O Muse não precisa operar nada disso — mas precisa saber que existe:
direct ocupado é o funil de venda trabalhando, não bug. Se o dono
perguntar "o direct parou", a primeira checagem é
`APP_SECRET`/`META_VERIFY_TOKEN` no webhook da Meta e
`MP_WEBHOOK_SECRET` no webhook do MP, ambos apontando para
`PUBLIC_URL`.

## Verificação rápida

```bash
curl -s http://127.0.0.1:8000/muse/ferramentas          # manifesto, sem chave
curl -s -H "X-Muse-Chave: $MUSE_CHAVE" http://127.0.0.1:8000/muse/estado
curl -s http://127.0.0.1:8000/healthz
curl -s http://127.0.0.1:8001/saude
```

Se o manifesto não aparecer, a extensão não está no ar. Se o motor
responder com `"filmes"`/`"rotas"`, é o motor antigo: suba o
`Dockerfile` da raiz do `pracinha-cortes`.
