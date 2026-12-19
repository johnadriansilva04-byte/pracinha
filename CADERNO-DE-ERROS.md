# Caderno de Erros — Pracinha

> Livro do John Adrian. Cada erro que já aconteceu, por que aconteceu,
> como foi resolvido e o que ele me ensinou. Reler antes de mexer em
> qualquer coisa. Erro que não vira lição é erro que volta.

## A regra de ouro (a mais importante de todas)

**Tudo que é automático e depende de rede ou de tempo precisa de TETO.**

- Fonte que não respondeu em X segundos → pula pra próxima, não espera.
- Etapa que estourou o tempo → erro alto no log e no painel, e segue.
- Render que passou do limite → morre com mensagem clara, nunca em silêncio.
- Trava de produção → tem que expirar sozinha, nunca deadlock eterno.

Metade dos erros deste caderno nasceu da mesma mãe: **alguém esqueceu o
teto**. Pesquisa sem timeout, espera sem limite, trava sem expiração.
Quando eu vir código novo fazendo rede ou esperando, a primeira pergunta
é: "onde está o tempo máximo disso?"

---

## Erros de máquina (o PC me derrubava)

### 1. O Windows dormia sozinho
`powercfg` tinha 3 contadores mandando suspender — inclusive o traiçoeiro
"system unattended sleep" (voltava a dormir 2 min depois de acordar).
Cada suspensão congelava Docker, vigia e esteira. **Lição:** PC de
servidor não dorme nunca; conferir suspensão depois de qualquer update.

### 2. RAM estourando (8GB para tudo)
ffmpeg renderizando + Docker/WSL + Windows = memória no limite → a VM do
Docker congelava e a engine inteira travava (API 500 pra tudo). Não era
Docker quebrado, era falta de ar. **Lição:** máquina de produção pede
fôlego; hoje tem limite de 4GB pro WSL e caminho pra 16GB de pente.

### 3. Aplicativo lixo comendo recurso na inicialização
Traffmonetizer, Pawns.app, PacketStream (vendendo minha internet!),
iFood, Jagex, OneDrive, Pracinha.vbs velho — tudo subindo no boot.
**Lição:** startup se audita; cada app residente é RAM e banda roubada.

### 4. Antivírus não era o vilão
Chequei o Defender: só flagrou o Traffmonetizer. Os containers rodam
dentro da VM e ele nem enxerga direito. **Lição:** antes de culpar o
antivírus, olhar o histórico dele — às vezes a resposta é "não foi ele".

---

## Erros de código (os que eu mais demorei a achar)

### 5. Motor sem IA — a produção "funcionava" e não produzia
Um refactor antigo apagou o `brain.py`, mas o código continuava pedindo
ele. Todo roteiro caía no modo reserva → vídeo de 4 segundos → o checker
reprovava → nada publicava. **Lição:** quando a produção "não sai",
subir a camada do roteiro antes de culpar a renderização.

### 6. Loop async congelando (a falsa "queda")
O bot fazia dezenas de chamadas **síncronas** ao Supabase dentro do loop
do asyncio. Rede lenta = loop parado por minutos → healthz morria →
parecia caído → watchdog reiniciava → recomecava → congelava de novo.
**Lição:** dentro de async, rede é `await` ou `to_thread`. Chamada
síncrona de rede no loop é bomba-relógio.

### 7. Duas esteiras ao mesmo tempo
O relógio interno chamava o tique sem a trava `_TIQUE_RODANDO` — dois
tiques pisavam no mesmo estado. **Lição:** trabalho periódico tem UMA
trava de "um por vez", sempre.

### 8. Tique sem teto de tempo
Sem `wait_for`, um tique pendurado congelava o healthz junto. Agora tem
10 minutos e morre tentando de novo. **Lição:** nada de esperar pra
sempre — até o trabalho tem horário de saída.

### 9. Reel órfão (o vídeo nascia e sumia)
Bot desistia após 20 min, motor terminava o render depois, a URL se
perdia e o vídeo ficava órfão no Supabase — produzido, pago em CPU,
descartado. **Lição:** quem espera tem que conseguir o resultado; ou o
motor entrega rápido, ou avisa que morreu.

### 10. "Trabalho desconhecido" esperado por 20 minutos
Motor reiniciava (perdia a memória dos trabalhos) e o bot ficava
pollando um id que não existia mais. Agora falha na hora e reenvia.
**Lição:** resposta "não conheço" é resposta — não fica perguntando.

### 11. Página de erro salva como imagem
O Wikimedia devolvia "please set a user-agent" (126 bytes de HTML) e o
motor salvava aquilo como `.jpg`. O ffmpeg moía 10 minutos por cena em
cima de lixo. **Lição:** validar conteúdo antes de usar — status 200,
tipo certo, bytes mágicos. Arquivo que não é o que diz ser é veneno.

### 12. edge-tts sem timeout = motor morto
Se o serviço de voz da Microsoft engasgasse, o render travava pra
sempre segurando a trava única — e **todo render futuro ficava na
fila** até restart manual. Agora tem teto de 120s. **Lição:** serviço
de terceiro também precisa de timeout; a trava tem que poder expirar.

### 13. Roteiro pobre (o vídeo de 4 segundos)
O LLM às vezes devolvia 4s ou 22s de fala — vídeo pela metade. O
checker reprovava (certo!), mas o ciclo recomeçava do zero. Agora a
`historia` vem do dossiê do filme (gancho + fato + tese + fio), não só
da imaginação do modelo. **Lição:** narração precisa de matéria
suficiente garantida — modelo ajuda, acervo garante.

### 14. Coleta sem orçamento (uma fonte lenta comia tudo)
Cada cena podia tentar 4 temáticos + 3 fotos + 4 catálogo, cada um com
teto próprio — uma fonte ruim somava minutos e estourava os 30 min do
bot. Agora cada cena e cada episódio têm orçamento de tempo dividido.
**Lição:** orçamento por etapa, não só por tentativa.

### 15. Cache envenenado
Fonte que falhou ficava guardada no cache como se tivesse respondido —
o processo inteiro seguia sem material até reiniciar. Agora só sucesso
entra no cache. **Lição:** cache guarda acerto, não fracasso.

### 16. Vigia que não deployava (o conserto que nunca entrava no ar)
O vigia só rebuildava o motor "livre" — mas o render travado deixava
ele ocupado pra sempre → correção nova nunca subia. **Lição:** o
fiscal também precisa de watchdog; se ele espera condição que nunca
muda, o conserto morre na fila.

### 17. Sabotador morando na tarefa agendada
A `Pracinha AutoDeploy` antiga ficava reiniciando o bot a cada ~40 min
por falso healthcheck — matava vídeo no meio. **Lição:** ao criar
automatismo novo, caçar o velho que faz a mesma coisa.

### 18. Tarefa agendada fazendo janela aparecer
O vigia de saúde rodava PowerShell visível a cada 5 min — janelinha
abrindo e fechando o dia inteiro. Agora roda via `wscript`, invisível.
**Lição:** automação em PC do dono roda em silêncio.

### 19. Túnel sequestrado
Um serviço Cloudflared de outro agente ficou servindo túnel errado e o
`app.pracinha.online` parou de responder — não era o bot. **Lição:**
quando o site "cai", testar cada elo da corrente (bot → túnel → DNS)
antes de reiniciar tudo.

### 20. Vídeo do Brasil com conselho municipal americano
A busca temática aceitava qualquer coisa com nota mínima — "Brasil"
trazia reunião de prefeitura dos EUA. Agora o catálogo curado (filmes
INCE/DIP) vem primeiro para `cinema`/`brasil`. **Lição:** tema certo
exige fonte certa primeiro; busca aberta é plano B.

### 21. "Cofre cheio" travando a esteira
Supabase Storage lotado bloqueava a produção inteira. Agora abre espaço
em vez de travar. **Lição:** dependência externa cheia não pode
significar "para tudo" — tem que ter plano de desobstrução.

### 22. Produção "em curso" eterna
Locks e estados podiam ficar presos para sempre — "já tem produção em
curso" sem produção nenhuma rodando. Agora trava única com expiração e
teto de 35 min por volta. **Lição:** estado de "em andamento" sem
heartbeat é bug esperando acontecer.

---

## O que funcionou (guardar também)

- **Auto-deploy do vigia:** push na main → rebuild só do serviço que
  mudou → no ar em minutos, sem ninguém tocar. Prova viva várias vezes.
- **Healthcheck externo + watchdog interno:** vigia-saude reinicia
  container travado; vigia.sh tem watchdog de render ocupado.
- **Validação de mídia:** imagem de erro não passa mais.
- **Orçamento de tempo por etapa:** coleta, voz, cena, episódio, render.
- **Fail-fast:** "trabalho desconhecido" falha na hora.
- **Catálogo curado primeiro** para as séries de arquivo.

## Pendentes de aprendizado (em aberto)

- Fontes externas (archive.org, Wikimedia) seguem instáveis — sempre
  pode aparecer fonte nova que falha do mesmo jeito.
- RAM do PC: 8GB → 16GB com pente DDR3L-1600 SODIMM (compra a caminho).
- Estreitamento do pipeline pro MVP (`ALINHAMENTO.md`): um caminho só
  de produção, uma série primeiro, teto em tudo.
- Render órfão: vídeo produzido sem agendamento ainda pode acontecer —
  vigiar se o motor avisa o bot quando termina tarde.
