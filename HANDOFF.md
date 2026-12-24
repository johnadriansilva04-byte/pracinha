# Handoff — Pracinha (bot + motor de cortes)

> **Antes de mexer, leia [ALINHAMENTO.md](ALINHAMENTO.md)** — prompt de alinhamento do dono: simplificar, um botão de cada vez, MVP emissora autônoma.

Estado em 19/12/2026 ~09h. Escrito para quem assumir: leia antes de mexer.

## Arquitetura

- Windows local → WSL (VM Docker, limitada a 4GB via `C:\Users\johna\.wslconfig`) → Docker
- Containers: `pracinha-bot-1` (FastAPI + painel + fila), `pracinha-motor-1` (ffmpeg/voz/coleta), `pracinha-vigia-1` (auto-deploy a cada 5 min)
- Tarefa agendada `Pracinha Vigia Saude` (invisível, a cada 5 min): reinicia container após 3 falhas de healthz — log em `vigia-saude.log`
- Suspensão/hibernação do Windows DESLIGADAS de propósito (máquina precisa ficar ligada)
- Deploy: push na `main` → vigia detecta em ≤5 min e rebuilda **só o serviço que mudou**; se o motor estiver renderizando (`/saude` → `ocupado:true`), ele espera

## O que já foi corrigido (não reverter sem motivo)

- **Loop async não congela mais**: todas as leituras/escritas do Supabase (`cofre`, `posts`, `lotes`, `estoque`, `questao`) rodam via `asyncio.to_thread` no `app.py`, `estoque.py`, `questao.py`. Sem isso, Supabase lento = healthz morre = "caiu".
- **Tique protegido**: `_TIQUE_RODANDO` (single-flight) + `asyncio.wait_for(600)` + marcadores `[tique] passo: ...` no log.
- **Motor tem IA de novo**: `pracinha-cortes/modelo.py` com cadeia Cloudflare conta1 → conta2 → Gemini (`LLM_RESERVA_*` no `.env`).
- **Catálogo primeiro para `cinema`/`brasil`**: `coleta.py` — filmes INCE/DIP curados antes de busca aberta (evitava conselho municipal americano em vídeo do "Brasil que Podia Ser").
- **Reel fail-fast**: `/reel/{id}` com "trabalho desconhecido" falha na hora em vez de pollar 20 min.
- **Mídia de erro não entra mais**: `coleta.foto_em_movimento`, `video._clipe_da_foto`, `video._clipe_do_autor` validam status 200 + content-type + magic bytes. Antes, página de erro do Wikimedia virava `.jpg` e o ffmpeg moía 10 min por cena.
- **edge-tts com teto**: `narracao.falar_sincrono` tem `wait_for(240)` + `result(300)`. Sem isso, um stream travado segurava `_TRAVA_RENDER` para sempre = motor morto até restart manual.
- **Espera do reel**: bot espera até 30 min (`_esperar_reel` 120×15s).
- **Roteiro logado**: motor imprime `[reel] roteiro: pergunta | historia` no início do trabalho.

## Corrigido em 19/12 (esteira calada / cinema morto / deadlock de deploy)

- **Esteira nunca cala**: `estoque.puxar()` registra todo motivo (folga/cofre/cota/forja/vaga urgente/falha de cada vaga) em log + `estoque.ESTADO` + `questao.ESTADO["motivo"]`; painel e `/painel/forja` mostram. Tique não descarta mais o retorno nem cria 3 tarefas competindo pelos locks: uma produção única (`app._disparar_producao`), `gerar`/`_video_no_motor` falham rápido com a forja/motor ocupados em vez de empilhar esperando lock por 30 min.
- **Cinema/brasil**: catálogo esgotado (episódios 1-13 de 13) abria nada e devolvia `None` calado — 07h/15h mortos. Agora `cinema.proximo_episodio` abre temporada nova com ângulo novo, numeração continua (14, 15...), log claro; `questao.do_dia` não deixa a conta de `questoes.json` mandar em cinema/brasil.
- **Watchdog do vigia**: motor `ocupado:true` continuamente por >40 min (acima dos 30 min que o bot espera) = render travado: vigia reinicia só o motor e deploya a main pendente, com cooldown de 1h. Sem isso, deploy do conserto ficava pendente pra sempre atrás do render morto.
- Dedup por similaridade + legenda reserva + comercial mesclando vitrine + rota `/instalar` entraram junto (dedup da fila com `minimo=8` para legenda curta não barrar encher as 25).

## Riscos conhecidos / pontos fracos

1. **Wikimedia/Openverse instável**: devolve "robot policy" / 403 com frequência. A validação rejeita rápido agora, mas a fonte continua rendendo pouco — se faltar material, avaliar user-agent ou reduzir peso do Commons.
2. **archive.org**: 401/403 e timeouts frequentes; cada falha custa uma tentativa. Considerar mais fontes ou timeout menor por item.
3. **Render órfão**: se o render passar de 30 min, o bot desiste mas o motor termina o trabalho — a URL se perde e `_TRABALHOS` é memória (some no restart). Melhoria possível: persistir trabalhos ou o bot reconsultar por id salvo.
4. **Estoque estava 0/25**: verificar se é real (posts expirados/fila drenada) ou leitura errada do cofre.
5. **Supabase flaky**: SSL EOF/timeouts seguem ocorrendo; mitigado com threads, mas a latência continua — tiques longos são normais.
6. **RAM continua no limite**: 8GB total, WSL com 4GB. Se o WSL travar, só restart do Docker resolve — o vigia-saude reinicia containers, não a VM.
7. ~~**Dedup é literal**~~: corrigido com dedup por similaridade leve (`similaridade.py`: normalização + palavras significativas/Jaccard) na escolha da notícia (`questao.py`, título guardado na memória), na fila (`posts.py`, corpo sem rodapé, janela de 24h, e frase parafraseada na legenda) e na pauta de comentários (`aprendizado.py`). Limite: sinônimo passa ("carro" x "automóvel"); título só entra na memória daqui pra frente.
8. ~~**Legenda fallback fraca**~~: corrigido — sem `legenda` do LLM, `questao._legenda_reserva` monta caso (história ou fato+dica) + pergunta + um CTA só, nunca a pergunta crua.

## Verificação rápida

```bash
docker logs pracinha-bot-1 --tail=50
docker logs pracinha-motor-1 --tail=50
docker logs pracinha-vigia-1 --tail=20
curl http://localhost:8000/healthz   # dentro do container ou via túnel
```

Testes: `python -m pytest -q` em cada repo (suíte não fala com rede de verdade).

## Regras do projeto (AGENTS.md)

- Código, nomes e mensagens em português do Brasil.
- Estado persistente via `cofre.ler`/`cofre.gravar`; nunca levantar exceção por falta de nuvem.
- Rede só com `httpx`, todo cliente com timeout.
- Nada de publicar duas vezes: `posts.reservar` + `canais_ok`.

## Pendências anotadas

- **Pinterest (aguardando dono)**: app criado em developers.pinterest.com
  (App ID `1661082`, já no `.env` como `PINTEREST_APP_ID`). Falta:
  1. App Secret — só aparece quando o acesso "trial" for aprovado;
  2. Redirect URI `https://app.pracinha.online/pinterest/callback` no painel do app;
  3. Escopos `boards:read`, `pins:read`, `pins:write`, `boards:write`;
  4. Depois disso: dono abre `/pinterest/auth` uma vez e o canal entra na grade
  (`novo/pinterest.py` já publica Pin de imagem com link pro YouTube).
- **TikTok**: adiado pelo dono. App existe no portal (client key
  `awqwzabu56h7ks0n`); quando voltar, o caminho é Content Posting API +
  revisão com vídeo demo.
- **YouTube comentários**: funil já responde comentários (`youtube.force-ssl`
  precisa de novo `/youtube/auth` do dono se ainda não foi refeito).
