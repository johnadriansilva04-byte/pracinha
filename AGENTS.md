# Pracinha

Bot de Instagram/Facebook que atende no direct, vende o Método Pracinha pelo
Mercado Pago e publica vídeos sozinho. O painel do dono é a mesma aplicação:
uma página só, servida em `/painel`.

## Como rodar

Roda na máquina do dono (Windows → WSL → Docker Compose), com endereço público
`https://app.pracinha.online` pelo túnel Cloudflare. Fonte da verdade do deploy:
[`docs/OPERACAO-LOCAL.md`](docs/OPERACAO-LOCAL.md).

```bash
./atualizar.sh          # Windows: .\atualizar.ps1
```

Sobe bot (porta 8000), motor (`pracinha-cortes`, porta 8001), o vigia de auto
deploy e, com `TUNNEL_TOKEN` no `.env`, o túnel. O container do bot roda
`python -m novo servidor` (veja o `Dockerfile`); o `app.py` é a geração antiga e
não é o que está no ar.

## Como testar

```bash
python -m pytest -q
```

A suíte não fala com Supabase, Mercado Pago nem modelo de verdade: `tests/conftest.py`
apaga as chaves e isola os arquivos de estado em `tmp_path`. Se um teste precisar de
rede, ele está errado. Um teste novo entra no arquivo do módulo que ele cobre
(`tests/test_<modulo>.py`).

## Mapa dos módulos

- `painel.py`: monta os números do painel; `painel_arte.py` guarda o HTML/CSS/JS.
- `cofre.py`: lê e grava os JSONs no Supabase Storage. Todo módulo delega para cá.
- `posts.py`, `cortes.py`, `lotes.py`, `inventario.py`: fila, pedidos e esteira.
- `brain.py`, `inspecao.py`, `palavras.py`: resposta do bot e defesa contra prompt.
- `metodo.py`, `pagamento.py`, `vendas.py`: produto, checkout e entrega.
- `MORTO.md`: mapa do código morto (a geração antiga já saiu do repo).
- `novo/extensao.py`: API `/muse/*` da extensão do Muse (pesquisa, baixa,
  corta, edita, enfileira, publica, longo, sentinela). Contrato em
  `EXTENSAO-MUSE.md` e schema em `extensao-muse.openapi.json`; o
  painel continua leitura.
- `novo/presenca.py`, `novo/emergencia.py`: protocolo de presença
  semanal no Telegram (botões SIM/NÃO, 24h) e a sentinela que publica
  os vídeos de `emergencia/` do bucket público quando o dono some.
  Os módulos da raiz com o mesmo nome (`presenca.py`, `ausencia.py`,
  `emergencia.py`) são da geração antiga — não rodam no ar.

## Convenções

- Código, nomes e mensagens em português do Brasil; docstring curta explicando o
  porquê, não o como.
- Estado persistente: `def _ler()` e `def _gravar()` delegando para `cofre.ler` /
  `cofre.gravar`. Sem nuvem configurada, `_ler` devolve o vazio do tipo (ou o
  `padrao` que o módulo mantém em memória). Nunca levante exceção por falta de nuvem.
- Rede só com `httpx`; todo cliente tem timeout. Em teste, o cliente do app é
  trocado por `httpx.MockTransport`.
- Nada de publicar duas vezes: a fila usa `posts.reservar` e os canais já feitos
  ficam em `canais_ok`.
- Segredo que falta fecha a porta (403), não abre.

## Deploy

Local, sem serviço de nuvem. Não existe `render.yaml`, não existe plano free,
não existe hibernação. O que manda:

- `docker-compose.local.yml` — bot, motor, vigia e (opcional) túnel.
- `Dockerfile` deste repo — bot novo (`python -m novo servidor`).
- `Dockerfile` do `pracinha-cortes` — motor novo (`python -m novo servidor-motor`).
  O `Dockerfile.cortes` é o worker antigo e não tem `/pesquisar`, `/baixar`,
  `/cortar` nem `/editar`.
- `vigia.sh` — a cada 5 min confere a main dos dois repos e troca só o serviço
  que mudou, com o serviço velho no ar até o novo buildar.
- Endereço público: `https://app.pracinha.online` (túnel Cloudflare, perfil
  `tunel`). O motor não precisa de endereço público: o bot fala com ele por
  `CORTES_URL=http://motor:8000`, na rede do compose.
- `/healthz` (bot) e `/saude` (motor) são para o healthcheck do compose e para
  o vigia — não para acordar nuvem.

Variáveis em `.env.example`, uma cópia em cada repo.

## Produção de episódios (sob comando)

`PRODUCAO_AUTO=0`: a esteira não produz sozinha — ninguém gasta API de IA
sem ordem. Quem produz é quem foi mandado: o agente escreve o roteiro com
a própria IA/token e dispara o motor local (render 100% local, sem LLM).

Contrato do roteiro (JSON, validado por `novo/roteiros.aprovar`):

- `tema` str — assunto do episódio
- `roteiro` str — texto falado, 85-125 palavras, exatamente um
  "Comenta a palavra X", pelo menos uma pergunta, sem "sim ou não"
- `busca` list[str], `termos` list[str] — pra achar e pontuar a fonte livre
- `cenas` list — cada uma com `visual` em `acao|rosto|paisagem|detalhe`
- `cta` str opcional

Voz do roteiro: a narração fala como a equipe ("a gente estuda", "nosso
método"), nunca cita o dono em terceira pessoa ("o Dr. Fulano estuda") —
o personagem é o Pracinha, não uma pessoa nomeada.

Tema do YouTube (diretriz do dono, 24/12): o canal foca em
**desigualdade e descobertas intelectuais não reconhecidas** — a lógica
do vídeo da Ada Lovelace/injustiça epistêmica que performou. História,
filosofia, ciência e os esquecidos que mereciam crédito. O algoritmo
premia segmento fixo: não variar o tema dos vídeos do YouTube. No
Instagram a grade variada e os comerciais (Shopee etc.) continuam
iguais — a segmentação é só do conteúdo do canal.

Disparo (de dentro do container do bot):

```bash
docker exec pracinha-bot-1 python -m novo produzir \
  --serie=personagens --quando=2026-12-26T09:00:00-03:00 \
  --roteiro=/tmp/roteiro.json
```

`--quando` é o horário ISO da grade (`novo/grade.py`: 9h personagens,
12h guerra, 15h comercial, 18h memes, 20h leis). O episódio pronto entra
na fila e publica sozinho no horário. Implementação: `novo/manual.py`.
