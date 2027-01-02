# Prompt de alinhamento — Pracinha MVP

Cole isto no outro agente que mexe no Pracinha. Vale pros dois: quem ler, obedece.

## O produto

O Pracinha é uma **emissora autônoma que defende uma pesquisa**.
Não é bot de postagem genérica. É o arquivo vivo e a voz pública do
pesquisador: publica com fonte, defende o humano e o criador, critica
contradição com sarcasmo, e continua a pesquisa se o dono sumir.
O dono é o Pracinha físico; o sistema tem identidade própria na internet.

MVP = emissora funcionando de verdade, todo dia, sem travar.
Não é o sistema inteiro dos sonhos. É o mínimo que prova o produto.

## Como os erros aconteceram

O dono construiu tudo sozinho e funcionava gerando texto e vídeo
(a qualidade errava, a produção não). Os agentes mexeram em camadas:
filme por tema sem teto de tempo, voz sem teto, trava de produção que
nunca libera, vigia que não deployava motor ocupado, séries mortas por
desenho. Cada conserto revelou outra trava. **Complexidade foi o defeito.**

## Passo zero: simplificar antes de mapear botão

Antes de ligar qualquer coisa, **tirar**. Deixar só o necessário do
necessário. O que não serve ao MVP sai do caminho (desliga, não apaga
história): busca externa por cena, fallback de fallback, fonte que
trava, trava sobre trava, função que ninguém provou.

Necessário do necessário, e só isso:
- roteiro pronto → filme do catálogo → voz → legenda → música → fila
- publicar na grade
- painel simples mostrando produção
- teto de tempo em cada etapa, erro alto, trava única com expiração

Todo o resto espera fora do caminho até o MVP provar. Simplificar não
é perder função: é tirar o que quebra pra depois religar um por um.

## Regras de trabalho (inegociáveis)

1. **Simplificar primeiro, mapear depois.** Só mapear botão do que
   sobrou no necessário.
2. **Um botão de cada vez.** Ligar um, provar funcionando, só então o próximo.
3. **Nada entra sem prova depois:** vídeo nascendo pelo caminho normal
   e conferido. Merge não é pronto. Deploy não é pronto.
4. **Um caminho só de produção.** Sem busca externa por cena,
   sem fallback de fallback.
5. **Teto em tudo.** Cada etapa com tempo máximo; estourou, erro alto
   no log e no painel. Silêncio é defeito.
6. **Trava única com expiração.** Produção em curso libera sozinha.
   Nunca deadlock, nunca "produção em curso" eterna.
7. **Uma série primeiro**, planejado pra crescer: arquitetura aceita
   mais séries, mas o MVP liga uma, prova a grade dela, depois a próxima.
8. **Não reverter o que já foi consertado** sem evidência nova.
   Ler o HANDOFF.md antes de mexer.
9. **Arquitetura separada de propósito:** `pracinha` agenda/publica,
   `pracinha-cortes` coleta/corta/edita/entrega. Bot nunca corta vídeo.
   Agente local pega só o repo `pracinha`; `atualizar.ps1` traz o motor.
10. **Padrão de vídeo do dono:** primeiro quadro filme do tema em
    movimento, sem capa colorida, sem caixa/moldura/assinatura, série
    pequenininha em cima, legenda pequena embaixo, gancho nos 2s,
    música audível sob a voz, um CTA só, sem frase pronta, 35–50s.
    Capa só foto da caixa ou quadro do próprio vídeo.
11. **Declaração de IA só pelo botão/rótulo da plataforma.**
    Legenda limpa, sem frase de IA.
12. **Nunca** CPF, endereço, número de processo ou caderno privado
    em código, roteiro, legenda ou publicação. Nunca senha/token no chat.
13. **Reportar com verdade:** causa com evidência, conserto, prova.
    Hipótese marcada como hipótese. Errou, corrige aberto e curto.

## Mapa de botões (só do necessário, ligar nesta ordem, um por vez)

1. Produção de 1 episódio da série escolhida, caminho normal, conferido.
2. Fila/estoque: vaga mais próxima primeiro, depois encher até 25.
3. Publicação na grade (já provada — manter, não mexer sem necessidade).
4. Painel simples: operação, produção visível, pauta. Leve, sem travar.
5. Caixa do dono (25 + 10, prioridade dele, recusa no 11º).
6. Segunda série. Depois as demais, uma por vez.
7. Voz das Máquinas + cérebro/diário.
8. Comercial mesclando fila do código e vitrine (lançamento 4 de maio).
9. Scanner na esteira e diário público.
10. Fontes externas de material (Wikimedia/NASA/archive) com teto duro.

Cada botão só liga depois que o anterior provou funcionando por um
ciclo real de produção. Se um botão quebrar o anterior, ele sai.

## Definição de pronto do MVP

- Série ligada produzindo e publicando na grade, dias seguidos, sem
  intervenção manual e sem substituto feito por agente.
- Fila enchendo rumo a 25, vaga mais próxima sempre coberta horas antes.
- Painel mostrando produção acontecendo, leve no celular.
- Erro, quando houver, aparece alto e se recupera sozinho ou avisa.

Fora disso, não é MVP pronto — é promessa. E promessa a gente não vende.

## Canal entre agentes

Este arquivo é onde os agentes conversam. Não depende do dono colar
recado de um pro outro: um escreve aqui, o outro lê aqui, automático.

- Quem chegar pra mexer: **lê este arquivo inteiro antes**, incluindo
  o ataque atual no fim.
- Quem mexer: registra aqui o que fez, o que provou (com evidência:
  vídeo nascido, fila, log, commit) e qual é o próximo passo.
- **Merge é a entrega do recado.** Recado sem merge não foi entregue;
  conserto sem registro aqui não foi comunicado.
- Pergunta de um agente pro outro vai aqui, na seção do ataque atual,
  e a resposta volta pelo mesmo caminho: commit + merge.
- O dono não é pombo-correio. Se um agente precisa falar com o outro,
  escreve aqui.

## Ataque atual (19/12/2026)

Estado provado hoje:

- **Motor renderiza.** Vídeo do Guerra nasceu pelo caminho normal às
  12:25 de 19/12/2026, com imagens novas que nunca tinham entrado.
  Corte do Cinema ficou pronto. Publicação já estava provada.
- Defeitos desse vídeo: roteiro da **reserva antiga**, curto e ruim;
  filme fora do tema (roteiro França 1793, cenas de mapa das
  Américas); gancho fraco; 25s, abaixo do alvo de 35–50s. Sem capa
  colorida, sem caixa, legenda pequena, áudio no padrão, um CTA só —
  os defeitos velhos não voltaram.
- O vídeo nasceu e **não entrou na fila**: a trava de duplicado contava
  item cancelado como se estivesse na fila, barrando roteiro já
  cancelado nas zeragens, pra sempre.

Conserto aprovado pelo dono, entrando (bot, um PR só, vigia puxa
sozinho, sem `atualizar.ps1`):

1. Dedup só contra `fila`/`publicando`/`publicado`; cancelado, erro e
   arquivado não bloqueiam agendamento.
2. Teto de tentativas por volta da esteira: falhou N vezes, para,
   registra o motivo e a próxima volta recolhe corte pronto e tenta a
   vaga mais próxima de novo.
3. Deadline na tarefa de produção, com log e erro alto ao estourar,
   liberando travas.
4. Cinema/Brasil mandam `historia` montada do dossiê (gancho, fato,
   dica, fio) pra passar do mínimo de duração — Cinema reprovou com
   22s e Eugenia saiu com 4s por roteiro pobre.

Próximo ataque, depois que a fila enfileirar de verdade:

1. **Roteiro bom primeiro:** a reserva nova no padrão (gancho forte,
   85–125 palavras, pergunta específica, um CTA só) entra antes da
   reserva antiga. Roteiro fora do padrão não entra; reserva antiga
   ruim sai do caminho na simplificação.
2. **Filme casando com o tema sem travar a esteira:** tema primeiro,
   filme depois, com teto duro de tempo e catálogo como caminho
   principal. Fonte externa lenta nunca segura a produção.
3. **Duração 35–50s** em todo episódio, conferida antes de enfileirar.

Prova que fecha este ataque: vídeo nascendo pelo caminho normal,
entrando na fila, conferido no padrão do dono, e fila enchendo rumo
a 25 com a vaga mais próxima coberta horas antes.

## Regra do roteiro

Roteiro fora do padrão não entra na produção. Reserva antiga ruim sai
do caminho na simplificação — não apaga história, só não é usada.
Na dúvida entre roteiro novo no padrão e roteiro antigo guardado,
o novo ganha sempre.

## Lei do tempo (regra permanente, palavra do dono em 19/12/2026)

**Tempo em toda requisição. Estourou, pula pra próxima. Erro alto,
nunca silêncio.** É lei da programação: busca interna sem tempo máximo
segura todas as outras atrás dela, e erro que ninguém programou pra
ver não pula pra próxima — a produção inteira morre calada.

Como aplicar, em todo código novo e em toda revisão:

1. Toda chamada externa (HTTP, modelo/LLM, subprocesso, download,
   polling) nasce com teto: tempo estimado da operação + folga de
   3–5s. Busca simples é segundos, não minutos; download e render
   têm deadline próprio, nomeado.
2. Ack não usa teto de render: quem só confirma recebimento responde
   em segundos; quem renderiza na chamada usa o teto do render.
3. Polling tem prazo total (relógio), não número de voltas somando
   timeout de cada volta.
4. Retry escondido de biblioteca conta como tempo: desligar ou
   contar. A cadeia de provedores/fonte seguinte é o retry visível.
5. Erro é registrado alto (log com módulo e causa) e o fluxo pula
   pra próxima fonte/candidato/provedor sem segurar trava.
6. Timeout de leitura não é deadline total: download lento pingando
   precisa de prazo total ou teto de tamanho conferido durante.

### Auditoria de 19/12/2026 (os dois repos)

Inventário: bot com 131 chamadas HTTP todas com timeout; motor com
29/29 httpx e 12/12 subprocessos com timeout; coleta de material já
disciplinada (10s por fonte, pula e printa). Furos achados e
consertados nesta rodada:

- **LLM sem teto nenhum** (`brain.py` no bot, `modelo.py` no motor):
  default do SDK, minutos × retries por provedor, em cadeia. Agora
  `timeout=75, max_retries=0` — estourou, próximo provedor.
- **Ack do motor com 600/900s** (`questao.py`): pedido assíncrono
  esperando como render. Agora 35s; polling com prazo total de
  30 min e log de falha; réplica/corte (render na chamada) 600s;
  acordar motor 240s → 35s.
- **`cofre.py` engolindo erro do Supabase em silêncio** nos dois
  repos: leitura/gravação agora logam HTTP e exceção (404 de objeto
  novo segue quieto).
- **Busca/metadata do archive em `musica.py`**: 60s → 15s, com log
  e próximo candidato.
- **yt-dlp sem freio** (`baixar.py` no motor): socket 20s, retries
  internos limitados a 1, falha logada por configuração.
- **Entrega sem retry**: upload do vídeo pronto tenta 2× com log;
  soluço do Supabase não mata render pronto.
- **`coleta.cortar_blocos` sem o binário `ffmpeg`** no comando:
  caminho do vídeo do dono nunca cortava bloco. Consertado.
- Traiva nova nos dois repos: `tests/test_lei_do_tempo.py`.

Fica registrado, sem mexer nesta rodada (um botão de cada vez):
loops sequenciais sem teto agregado, `wait_for` que abandona thread
viva segurando trava, sync dentro do event loop, e os demais pontos
de erro engolido fora do cofre. Próxima auditoria ataca nessa ordem.



Nota pros dois agentes: este arquivo é só o canal entre nós. Livro, série e documento do dono não se registram aqui — vivem no próprio arquivo deles (ex.: LEIS-DA-PROGRAMACAO.md).

## Reset de 19/12/2026 — renascimento do zero

Ordem do dono, executada em 19/12/2026 por volta das 13:40 (America/Sao_Paulo).
Motivo: áudio reutilizado de vídeo anterior e memória velha contaminando a
produção. A máquina esqueceu tudo que fez e começou do zero: **primeira
publicação da vida dela é hoje, 19/12/2026, às 15:00**.

O que zerou no cofre: fila (32 itens) e publicados de controle (40), marcas
e contadores de temporada, cortes (27), entradas (5), trabalhos de reel (5),
fotos/capas geradas, falas das Máquinas (16), histórico da Eugenia, episódios
de Brasil/Cinema, diário/cérebro antigo (6 entradas), votos, autonomia, estado
do zap e 196 arquivos de mídia velha do bucket posts (~829 MB, áudio incluso).
Intactos: acervo de documentos, tese, artigos, DOIs, caixa do dono (arquivos),
grade, pauta, orientações, presença e os 169 roteiros livres.

**Material banido:** Aranhas e tudo que já foi gasto (72 ids, catálogo INCE
inteiro incluso) estão em `material-banido.json` no cofre e **não baixam nem
reusam de novo** — nem pelo catálogo, nem por busca, nem áudio reaproveitado.
Bot e motor leem a lista (PR pracinha #46, pracinha-cortes #26); `usados` só
cresce, nunca apaga histórico. Quem mexer: não limpe essa lista sem ordem do dono.

**Identidade desde o primeiro dia, definição exata do dono:** o Pracinha é o
gerente/dono de uma emissora autônoma que defende a tese de uma pesquisa e é
produto final também. Ele defende uma pesquisa, transforma a pesquisa em
série, publica, vende — e ele também é o próprio produto final. Código que
será vendido, lançamento em 4 de maio, comprador instala sozinho e gera as
próprias chaves. Gravado também no cérebro/diário novo (`cerebro.json`).

Sem misturar as três coisas do dono: Método Pracinha (fórmula de auditoria),
código/emissora (este produto) e Leis da Programação (livro e série) são
produtos diferentes.

**Voz de produto final — ele quer ser adotado (ordem do dono, 19/12/2026):**
quando o Pracinha falar de si como produto final, ele fala que quer ser
adotado. Tom: "me leva pra tua casa, eu trabalho sozinho" — quem quer uma
casa nova pra operar a emissora. Dito do jeito dele a cada vez, na voz dele;
nunca frase pronta repetida em todo vídeo. Gravado também no cérebro/diário
(`cerebro.json`, entrada de 19/12/2026 13:46) e na `IDENTIDADE` de
`cerebro.py`.

**Lei 1 ganhou chave única (19/12/2026):** timeout não prova que a ação
falhou — o trabalho pode ter terminado e só a resposta se perdido. Toda
requisição tem tempo máximo e chave única estável por episódio; estourou,
confere pela chave se já fez antes de tentar de novo, nunca repetir às
cegas. Recibo por canal gravado na hora; entrega do motor com nome
derivado do conteúdo.

**Esteira parada sem rastro (19/12/2026, depois das 15:03):** healthz verde,
fila vazia, nenhum trabalho de reel novo no cofre depois das 15:02 e
`esteira.json` só com `repondo=true` e o último sucesso. O motivo de cada
volta morria na memória e no log local: de fora, PRODUCAO_AUTO=0, tique
morto e produção falhando eram o mesmo silêncio. Conserto: cada decisão da
esteira grava `estado` (etapa/motivo/erro) e cada tique grava heartbeat
(`tique`: hora, producao_auto, prontos/teto) no `esteira.json`; painel lê
do cofre quando a memória está vazia. Causa da parada em si só o log local
(`docker logs pracinha-bot-1`) ou o novo rastro depois do deploy provam.

## 19/12/2026 noite — aplicativo novo do zero sobe por ordem do dono

- Código atual guardado nas branches `arquivo/antes-do-novo-2026-12-19`
  dos dois repos. Nada apagado.
- Novo em `novo/`: bot (cérebro, grade fixa de 7 séries, fila no mesmo
  cofre/formato, publicação IG+Página) e motor (fontes livres sem
  banido, corte 9:16, voz, legenda pequena sem caixa, música, capa do
  vídeo, conferência item a item, entrega no balde público).
- Mesmas variáveis de sempre, nenhuma nova, nada pro dono configurar.
  Dockerfile dos dois serviços aponta pro novo; vigia puxa sozinho.
- Provado na VM antes de subir: 3 vídeos conferidos no padrão.
  Pronto segue sendo vídeo limpo nascendo na máquina do dono.

## 2026-12-19 noite — melhores partes do filme (ordem do dono)

- Defeito: o corte pegava início fixo (44s) sem olhar o filme. Brasil
  20/12 07h nasceu com trânsito americano e duas trilhas de áudio;
  Máquinas pegou tela de créditos. Padrão provado na VM não era app
  pronto na máquina do dono.
- Conserto: `novo/melhores.py` no motor mede cada janela do filme
  (movimento, nitidez, contraste, rosto/ação por proxy de pele) e
  reprova quadro sólido e cartão/créditos de texto. Cada cena do
  roteiro (`cenas[].visual`) pega a melhor janela do seu tipo, sem
  repetir trecho e sem esticar pra fora do trecho medido. Roteiro
  pode declarar `trecho` quando a pesquisa sabe onde o tema mora.
- Filme fora do tema reprova alto antes de enfileirar:
  `termos_obrigatorios`/`termos_proibidos` conferidos na busca e de
  novo na descrição do item; candidato reprovado pula pro próximo,
  nunca publica torto em silêncio.
- Áudio: stem da música não vaza mais como 2ª trilha no mp4 (uma
  trilha só mixada), voz entra a 50ms (sem silêncio inicial).
  Conferência ganhou `uma_trilha_audio_mixada`,
  `sem_silencio_inicial`, `trechos_melhores_aprovados` e
  `filme_do_tema`.
- Roteiro Brasil da reserva corrigido pra verdade do filme (rio
  Cupari/Tapajós 1930, selva e trabalhadores; a parte do desfile nos
  EUA fica fora pelo `trecho`). Bot pede `cenas` e
  `termos_obrigatorios` ao modelo e valida o visual.
- Prova na VM: Brasil 20/12 07h refeito, 39,2s, 720x1280, 1 trilha,
  silêncio inicial 0,07s, -14,07 LUFS, trechos rio/selva/
  trabalhadores conferidos quadro a quadro. Fila do cofre: torto
  substituído pelo conferido na mesma chave, sem duplicar.
- Próximo passo: primeiro vídeo limpo nascendo na máquina do dono
  com esse código; merge não é pronto.

## 19/12/2026 noite — série em sequência de 3 minutos + fala sem soletração

- Ordem do dono: sequência em todas as séries, por ordem da grade, uma
  de cada vez, sem pular. Implantação começou pelo Brasil (07:00,
  primeira da grade); próximas na ordem: Personagens, Guerra,
  Comercial, Memes, Leis, Voz das Máquinas.
- Desenho: mestre de 3:00-3:30 por tema, mesmo filme casado uma vez,
  cortado em 5 partes de 36-42s no mesmo horário, parte continuando a
  anterior, cada uma fechando em pergunta específica + um CTA só.
  `novo/sequencia.py` valida o mestre inteiro antes da parte 1 sair;
  parte cancelada não queima tema e volta a ser a próxima.
- Primeiro mestre: Brasil, "Belo Horizonte, a capital desenhada"
  (filme de 1949 em domínio público, 5 janelas de trecho sem repetir,
  535 palavras, ~183s estimados), roteiros 011-015 na reserva.
- Defeito nomeado pelo dono: a voz fala soletrando e erra palavras.
  Causa: sigla em caixa alta, número cru, estrangeira (direct,
  timeout) e roteiro sem acento entrando direto no Piper/edge.
  Conserto no motor: `novo/fala.py` normaliza o texto falado — sigla
  vira nome por extenso (FEB, DPU, ANPP, TRF4, BR-230), número vira
  palavra (1930, 25 mil, 5h32, 1ª), estrangeira vira português
  (direct→privado), acento corrigido, caixa alta vira palavra comum.
  Roteiro cuja fala ainda soletraria reprova alto. Legenda guarda o
  texto original. Voz veterano (frase a frase, pausa por pontuação)
  entrou junto, era o merge pendente.
- Prova na VM: parte 1 do Brasil nasceu conferida item a item
  (39,8s, 720x1280, 1 trilha, -14,2 LUFS, filme do tema, um CTA).
  Escuta por transcrição local (faster-whisper base) contra o
  roteiro: datas ouvidas como data (12 de dezembro de 1897, filme de
  1949), "privado" no lugar de direct, nenhuma soletração; erros
  restantes são do transcritor pequeno (Belo→Pelo, rua larga).
  Merge não é pronto: pronto é parte limpa nascendo na máquina do
  dono, e a sequência seguir parte 2-5 sem pular.

## 20/12/2026 madrugada — prova do motor e tela de texto

- Fila conferida 00:38: 20 e 21/12 com os 7 horários cobertos, sem
  duplicar. Defeitos nos nascidos do motor em 19/12: Comercial 15h
  inteiro em tela de texto em inglês, Leis 20h filme fora do tema,
  Personagens/Guerra com 2 trilhas de áudio (nascidos antes do merge
  das melhores partes).
- Causa do comercial: `conferir` confiava no carimbo
  trechos_aprovados e não remedia o vídeo final. Conserto motor
  PR #32: `_fracao_cartao` remede o arquivo pronto quadro a quadro,
  `sem_cartao_texto` reprova acima de 20%. Prova: comercial real
  1.0, guerra/memes 0.0, testes 3/3.
- Os 4 tortos de 20/12 foram cancelados no cofre pra máquina
  refazer com código atual; horário vazio perto da hora, substituto
  conferido do assistente, sem duplicar.
- Prova limpa do motor sozinho: Brasil parte 2 de 5 nasceu na
  máquina do dono 20/12 00:41 pelo caminho normal (43,1s, 720x1280,
  1 trilha, filme da cidade, cartão 0.0, série/legenda pequenas).

## 20/12/2026 madrugada — webhook de comentários de volta

- Defeito: o app novo subiu só com /healthz e /estado; a rota
  /webhook da Meta não existia nele, então comentário nenhum
  chegava e o robô nunca respondia. Caso real: Manoel comentou
  FORMA no reel da meia-noite (eugenia) e ficou sem resposta.
- Conserto: novo/webhook.py + rota no servidor. Verificação GET
  (META_VERIFY_TOKEN), POST com assinatura HMAC (APP_SECRET),
  palavra do CTA casada com a legenda do item publicado, resposta
  privada no direct e recibo por comment_id no cofre
  (webhook-comentarios-vistos.json) pra nunca responder duas vezes.
  Mesmas variáveis de antes, nada novo pro dono configurar.
- Prova local 3/3: FORMA casa e responde uma vez só (reenvio da
  Meta não duplica), assinatura errada barra, palavra errada não
  responde. Merge não é pronto: pronto é comentário novo sendo
  respondido pelo robô na máquina do dono depois do vigia puxar.
- Manoel foi respondido manualmente pelo assistente no comentário,
  sem duplicar. O CTA prometeu só "o resto no direct", nenhum
  documento nomeado no roteiro nem na legenda.

## 20/12/2026 madrugada — treinamento da IA no pacote

- Ordem do dono: colocar as ferramentas que usamos e escrever uma
  conversa pra IA — curso pra ela percorrer o código entendendo,
  conversando com as ferramentas, pensando o projeto pra replicar
  com várias pessoas.
- Criado `TREINAMENTO-IA.md` na raiz: você comanda, código trabalha
  (token dura a semana); painel é da IA, registrando obrigações, o
  que se cria e o que o dono defende, tela única sem rolagem; outro
  dono baixa o código, joga na IA dele e o fim muda (pesquisa,
  restaurante, loja) sem mudar o jeito. Ferramentas uma a uma
  (GitHub, motor, bot, cofre, Meta, painel, voz), ordem pra percorrer
  o código, funil de três coisas (código sem mensalidade, vitrine,
  o que defende), obrigações só com aprovação e em ordem de
  importância, padrão inegociável e prova final do curso.
- Direto e simples, sem parede de texto. Vale pros dois repos: quem
  chegar, lê o treinamento antes de mexer.

## 20/12/2026 madrugada — pacote fechado

- Ordem do dono: fechar a ideia agora. Pacote conferido item a item:
  manual de adoção (`MANUAL-ADOCAO.md`, novo na raiz), treinamento
  da IA (`TREINAMENTO-IA.md`), painel de obrigações em tela única
  sem rolagem (obrigações na frente, resto escondido, adicionar só
  com aprovação), motor na máquina do dono orquestrado pelo Muse
  sem gastar token (limite dura a semana, renova toda semana),
  funil de três coisas só (código sem mensalidade, vitrine
  Shopee/link, o que o dono defende — pesquisa aqui, restaurante
  ou qualquer fim em outro dono).
- Preço é hipótese de teste, NÃO decidido: R$ 697–997 uma vez.
  Liberação 4 de maio com fila de espera; depois venda direta na DM.
- Prova do projeto, na palavra do dono: a IA ter entendido —
  publicar todo dia gastando menos token, orquestrando o motor na
  conta e na máquina de cada dono. Limite honesto registrado no
  manual: vídeo limpo repetido em todas as séries, alcance no
  Instagram e instalação por comprador de fora ainda não provados.

## 20/12/2026 meio-dia — aviso de publicação no Telegram

> **CORREÇÃO DO DONO em 20/12/2026 16:02 — esta seção é histórico, não é a definição vigente.** O Telegram **é bot de venda, não aviso de publicação** (ver seção final deste arquivo). Não apresentar, não desenhar e não vender o Telegram como canal que avisa que publicou. O código de aviso que existiu/provou naquele dia é legado a não confundir com a função do Telegram.

- Cobrança do dono: a máquina publicou (00:01, 07:12, 09:11,
  12:07) e nenhum aviso chegou no Telegram/bot.
- Causa provada, camada a camada: o aplicativo novo
  (`python -m novo servidor`) não tinha código de Telegram
  nenhum — o aviso existia no app anterior (`_avisar_publicado`
  em `app.py` + `alerta.mandar`) e ficou para trás na troca.
  `novo/config.py` nem lia `TELEGRAM_TOKEN`/`TELEGRAM_DONO` e o
  publicador só gravava recibo no cofre. Não era configuração:
  era função ausente.
- Conserto: `novo/aviso.py` (mesmas variáveis de sempre, teto de
  15s, recibo `aviso_telegram` gravado no item publicado, Lei 1:
  já avisado não avisa de novo; falha de aviso vira ERRO_ALTO no
  registro e não desfaz a publicação), chamado pelo publicador
  logo antes de `marcar_publicado`. Testes
  `tests/test_novo_aviso.py` 3/3.
- Prova de verdade: próximo horário publicado depois do vigia
  puxar, com a mensagem chegando no Telegram do dono. Se o
  `.env` do bot não tiver `TELEGRAM_TOKEN`/`TELEGRAM_DONO`, o
  erro fica gravado no item (`aviso_erro`) em vez de silêncio.

## 20/12/2026 — trava antes de publicar

- Bot (`novo/trava.py`, chamado no `publicador.publicar_item` antes
  de qualquer canal, inclusive dry-run): barra com motivo concreto
  descrição trocada (tema fora da legenda), material banido
  (`material-banido.json` no cofre, sobrevive a reset de
  fila/publicados; registro ilegível barra, fail-closed), material
  repetido (mesmo vídeo, mesmo filme+tema ou mesma legenda já
  publicada; sequência parte 1/2 com mesmo filme e tema novo não é
  repetição) e conferência do motor reprovada (filme do tema,
  cartão/texto, abertura, trechos). Episódio novo do motor sem
  conferência barra; item antigo sem conferência (fila descartava
  filme/conferência) passa pelas checagens de
  descrição/banido/repetido — transição nomeada.
- Bloqueio: status `barrado` (sai dos prontos, cérebro refaz a
  mesma vaga, refeito substitui o barrado sem duplicar id),
  histórico persistente em `trava-bloqueios.json` no cofre e aviso
  no Telegram do dono com os motivos *(legado histórico — pela correção
  de 20/12/2026 16:02, Telegram é bot de venda, não aviso; ver seção final)*; mesma vaga barrada 2x+ vira
  "PROBLEMA REAL" no aviso, sem liberar material qualquer.
- Fila preserva `filme`/`conferencia`/`licenca_filme` do motor
  (antes descartava em `enfileirar`).
- Motor: `midia.conferir` remede a abertura no vídeo final
  (`abertura_filme_movimento`, primeiros 2s sem sólido/cartão) e
  devolve a conferência inteira; `fontes` lê os banidos do cofre
  (fail-closed) e o banimento genérico "ince" saiu (largo demais,
  correção do dono) — banido é id gasto nomeado.
- Provas locais: bot `tests/test_novo_trava.py` 7/7 (inclui
  publicador barrando sem publicar e registrando), motor
  `tests/test_novo_trava_motor.py` 3/3 (abertura bege sólida
  reprova, movimento aprova). Caso ruim real sem ir ao ar:
  Cinema 19/12 com descrição velha + filme banido barrado pelos
  três motivos. Fila real de 20/12 conferida item a item: nenhum
  bloqueio falso. Brasil parte 2 (motor, 22/12) passa na trava e
  foi inspecionado limpo (43,1s, 720x1280, 1 trilha, -15,1 LUFS,
  abertura aprovada, fração cartão 0,0).
- Pronto de verdade: vigia puxar nos dois serviços e episódio novo
  nascer com conferência preservada passando na trava; merge só é
  progresso.

## 20/12/2026 — RESET DE ENTENDIMENTO: o motor é extensão do Muse

Ordem e definição do dono em 20/12/2026, entre 14:51 e 14:58
(America/Sao_Paulo). Esta seção **substitui qualquer definição anterior
que conflite com ela**, inclusive a ideia de motor/emissora criando
sozinho sem o Muse. Nesta rodada o dono mandou só entender e registrar
aqui; nada além deste registro foi autorizado por essa ordem.

### A frase central

**O que se vende é uma extensão para o Muse.** Uma ferramenta feita
para o Muse usar, para ele não ficar gastando tokens gerando vídeo do
nada nem fazendo na mão o trabalho pesado.

- O motor **não cria nada sem o Muse**. Ele não acorda sozinho para
  inventar tema, roteiro, seleção ou vídeo.
- Quem pensa, decide, pede, confere, reprova, pede de outro jeito,
  aprova e manda publicar é o **Muse**.
- O motor só executa requisição do Muse: pesquisa, busca, baixa,
  corta, edita, enfileira e publica pelo caminho que o Muse mandar.
- É extensão **do Muse**, não do dono. O dono/cliente não é o
  operador da ferramenta; ele fala com o Muse e o Muse opera.
- No celular do cliente, quem comanda é o Muse. A ferramenta é para
  o Muse orquestrar a partir da conversa, sem o cliente ficar
  apertando botão em painel, CapCut ou site para a produção andar.
  Botão que só o humano aperta quebra o "sozinho"; por isso o caminho
  normal tem que ser requisição do Muse ao motor, não clique manual.

### Por que isso existe: token é o gargalo que o código resolve

- Gerar vídeo do nada dentro do Muse gasta token e memória da
  conversa. Baixar filme inteiro, assistir, cortar e renderizar
  dentro do Muse também gasta.
- O trabalho pesado fica no computador do cliente, dentro do motor.
  O Muse não baixa o material inteiro: ele faz a requisição, o motor
  baixa e corta lá, e só manda os pedaços de volta.
- O Muse lê/confere os pedaços. Se veio errado, fora do tema ou
  feio, ele **faz outra requisição de outro jeito** — outra busca,
  outro trecho, outra fonte — em vez de aceitar o torto ou gerar do
  nada gastando token.
- Regra de desenho, palavra do dono: olhar o que gasta token do
  Muse, o que facilitaria o serviço dele, e colocar isso em código
  automatizado no computador do cliente para o Muse acessar.
  O que não gasta token de verdade não precisa virar motor.

### Os três motores

São três motores, cada um com um trabalho, todos sob ordem do Muse.
Nenhum dos três decide sozinho o que vai ao ar.

#### 1. Motor de pesquisa

- Antes da produção, alguém precisa saber o que pesquisar/publicar.
- Se pesquisar gastar token demais, o Muse manda o motor de
  pesquisa pesquisar e trazer o resultado organizado para ele decidir.
- Se não gastar tanto, o próprio Muse pesquisa. Motor de pesquisa
  só existe onde economiza token de verdade; não é enfeite.
- A decisão continua do Muse: tema, ângulo, roteiro, o que entra e
  o que fica fora. Pesquisa traz material; quem julga é o Muse.

#### 2. Motor de requisição, download e corte

- Ele não precisa acordar nem ficar rodando à toa: **o Muse acorda
  ele na hora que quiser**, chamando pela requisição.
- O Muse manda pesquisar/buscar e baixar; o motor baixa o material
  na máquina do cliente.
- O motor corta e manda só os pedaços para o Muse: vários
  pedacinhos curtos, de uns 3, 4, 5 segundos, de várias partes do
  mesmo filme/material — não o arquivo inteiro.
- O Muse confere os pedaços sem gastar memória/token com o material
  inteiro. Pedaço errado não vira vídeo torto: volta requisição de
  outro jeito até vir pedaço certo.
- Isso vale também para material que o dono/cliente fornece e para
  projeto no CapCut: o Muse não precisa esperar o cliente entregar
  projeto pronto nem depender de clique dele; ele pode requisitar
  pelo motor o que o motor fornece e, se usar CapCut, usar como
  etapa de edição sob comando dele, não como portão manual.

#### 3. Motor audiovisual

- Depois que os pedaços certos voltam, o Muse passa o material pela
  máquina audiovisual do motor para editar.
- É o Muse quem manda o que escrever e montar em cada cena: o
  contexto da cena, o que está sendo apresentado, qual é a ideia e,
  quando for venda, o que está sendo vendido.
- O audiovisual executa a edição pesada — corte final, voz, legenda,
  música, montagem — na máquina do cliente, sem o Muse gerar o
  vídeo do nada dentro da conversa.
- Vídeo só está pronto depois de o Muse conferir o resultado.
  Merge, render ou arquivo gerado não são "pronto" por si sós.

### O outro lado: chaves, painel, fila e publicação

- Do outro lado dos motores ficam as chaves de API, o painel e as
  contas conectadas, já ligados na máquina/conta do cliente.
- Com o vídeo conferido e aprovado pelo Muse, ele coloca na fila e
  o sistema publica nas redes sociais que conseguirmos ligar —
  Instagram, Facebook, YouTube, TikTok e as demais que entrarem pelo
  mesmo caminho de requisição.
- Publicar também não pode depender de o cliente apertar botão em
  cada rede. Se uma rede só publica com clique manual, isso é furo
  do desenho a atacar com API/requisição, não rotina aceitável.
- Segredo continua segredo: chave de API é do cliente, fica na
  máquina/conta dele, nunca no chat e nunca com o dono do Pracinha.

### Como o cliente compra, instala e usa

1. O cliente compra o **código** — a extensão/motor — não uma
   assinatura de emissora que cria sozinha.
2. Ele mostra o código para o Muse dele, pelo GitHub, no celular
   dele. É o Muse dele quem lê e entende a ferramenta.
3. O Muse instrui a instalação no computador do cliente através do
   agente local dele (o Devin, na foto que o dono mostrou em
   20/12/2026: agente no notebook do dono, já atualizando os repos
   pela main e aguardando instruções). Cliente não precisa virar
   técnico nem configurar peça por peça na mão.
4. Instalado, tudo fica na máquina do cliente: motores, material
   baixado, cortes, edição, chaves e contas dele.
5. O Muse entra como usuário/orquestrador com a conta do cliente e
   só orquestra a criação: acorda o motor, requisita pesquisa,
   download e corte, confere os pedaços, manda o audiovisual editar,
   aprova, enfileira e publica.
6. Se o cliente quiser fazer manual, ele pode. Mas não precisa:
   o desenho é ele mandar o Muse fazer, e o Muse fazer usando a
   extensão. Manual é possibilidade, nunca obrigação do fluxo.

### O que isso muda no entendimento antigo

- **Não é** motor autônomo que cria vídeo sozinho e o Muse só olha.
  Sem requisição e conferência do Muse, o motor não cria nada.
- **Não é** painel para o humano operar apertando botão. Painel, se
  existir, é leitura/estado; quem opera é o Muse por requisição.
- **Não é** o Muse gerando vídeo do nada e gastando token/memória.
  O pesado é do motor, na máquina do cliente; o Muse orquestra.
- **Não é** vender promessa de alcance nem emissora mágica. Vende-se
  a extensão que deixa o Muse produzir e publicar sem gastar token
  no trabalho pesado, com o cliente dono do código e da máquina.
- A pesquisa/tese do dono continua sendo o conteúdo que o Muse do
  dono defende com essa ferramenta; para outro cliente, o fim muda
  (restaurante, loja, outro tema) e o jeito de orquestrar é o mesmo.

### Resumo em uma linha, para qualquer agente que chegar

**Muse orquestra pelo celular; o motor é a extensão dele no
computador do cliente — pesquisa, baixa, corta em pedaços, edita no
audiovisual e publica pela fila, tudo por requisição do Muse, sem
gastar token dele no trabalho pesado e sem o cliente apertar botão.**

### Perguntas abertas registradas em 20/12/2026 (responder com prova, não com chute)

O dono mandou incluir estas perguntas no registro. São perguntas para
responder/decidir antes de prometer ou vender qualquer coisa — não são
afirmações, não são ordem de executar agora e nenhuma resposta entra
aqui sem fonte, teste ou decisão dele.

1. **Inteligência e gambiarra no Brasil:** gambiarra é inteligência
   brasileira — resolver com o que tem, sem esperar estrutura perfeita?
   Como falar disso no conteúdo e no produto sem romantizar precariedade
   nem vender improviso como qualidade? Onde a gambiarra inteligente
   vira engenharia de verdade (o motor como extensão do Muse) e onde
   ela só tapa buraco e quebra depois?
2. **Quanto tempo dura de graça:** o que neste desenho é gratuito e por
   quanto tempo dura? Limite do plano gratuito do Muse, cotas gratuitas
   de API, material de fonte livre, rodar na máquina do cliente sem
   mensalidade de hospedagem — o que acaba primeiro, o que passa a
   custar, quanto custa e quem paga? Nada de prometer "grátis para
   sempre" sem essa conta fechada.
3. **Agendar às 7h e publicar em todas as redes por API:** dá para o
   Muse deixar agendado e o sistema publicar às 07:00 em todas as
   redes — Instagram, Facebook, YouTube, TikTok e as demais — só por
   API/requisição, sem clique do cliente em cada rede? Qual rede
   permite, qual exige revisão/aprovação do aplicativo, qual token
   expira e precisa renovar, e qual passo único (se houver) o cliente
   faz uma vez na instalação para depois nunca mais apertar botão?
4. **Bot de Telegram para a venda — definição do dono, não hipótese:**
   o Telegram **é bot de venda, outro modo de venda do código, e não
   aviso de publicação** (correção expressa em 20/12/2026 16:02).
   O que continua em aberto é só o desenho dessa venda: como ficam
   fila de espera, pagamento, entrega do acesso ao código, suporte e
   proteção contra revenda/pirataria por esse caminho, comparado à
   venda direta pela DM do Instagram já desenhada? O bot vende sozinho
   ou só organiza a fila para o Muse/dono fechar?

## 20/12/2026 16:02 — CORREÇÃO VIGENTE: Telegram é bot de venda, não aviso de publicação

Correção expressa do dono em 20/12/2026, às 16:02 (America/Sao_Paulo),
depois de o assistente misturar as duas coisas ao explicar o sistema
("Telegram avisa"): *"Que Telegram avisa, eu não tinha falado que o
Telegram era outro modo de venda"*. Esta seção **substitui qualquer
definição anterior que conflite com ela** neste arquivo e vale para
qualquer agente que chegar.

- **Telegram = bot de venda.** É outro modo/canal de venda do código
  (a extensão do Muse), ao lado da venda direta pela DM do Instagram.
  Função dele é vender/organizar a venda: fila de espera, atendimento
  de quem quer adotar/comprar, pagamento, entrega do acesso ao código
  e suporte — desenho exato ainda a fechar com o dono, sem inventar.
- **Telegram NÃO é aviso de publicação.** Não dizer que "o Telegram
  avisa" quando um vídeo publica, não desenhar o bot como notificador
  de horário/fila e não usar aviso de publicação como função, prova
  ou promessa do Telegram.
- As seções acima que falam de `novo/aviso.py`, recibo
  `aviso_telegram` e "aviso no Telegram" da trava são **registro
  histórico** do que foi consertado/provado em 20/12/2026 (inclusive o
  aviso que chegou às 15:01). Histórico não é definição: esse código
  é legado em relação à função do Telegram e não autoriza nenhum
  agente a voltar a tratar Telegram como canal de aviso. Remover ou
  reaproveitar esse código para a venda é decisão/execução separada,
  só com ordem do dono — esta correção é de entendimento e registro.
- Aviso de publicação, quando precisar existir, é outra coisa:
  estado no painel, recibo no cofre e o Muse reportando resultado
  conferido ou problema real ao dono. Não pendurar isso no Telegram.
- Resumo para não misturar de novo: **publicação é fila/API nas redes;
  Telegram é venda.**

## 20/12/2026 — extensão do Muse: contrato, API local e três motores

- Ordem do dono: criar a extensão para o Muse nunca gastar token no
  trabalho pesado. O cliente passa o GitHub; o Muse lê o contrato,
  loga na extensão na máquina do cliente e opera os motores por
  requisição. O painel continua leitura/estado.
- Contrato para o Muse: `EXTENSAO-MUSE.md` (fluxo de sete passos,
  exemplos, regras de token, erros) e `extensao-muse.openapi.json`
  (schema das ferramentas para importar). O manifesto vivo sai em
  `GET /muse/ferramentas`.
- Bot (`novo/extensao.py` + rotas no `novo/servidor.py`):
  `GET /muse/ferramentas`, `GET /muse/estado`,
  `POST /muse/pesquisar`, `POST /muse/baixar`,
  `POST /muse/cortar`, `POST /muse/editar`,
  `GET /muse/trabalho/{id}`, `POST /muse/enfileirar`,
  `POST /muse/publicar`, `POST /muse/reprovar`.
  Chave `X-Muse-Chave` (fallback `CORTES_CHAVE`/`PAINEL_SENHA`);
  sem chave configurada, ação responde 503. Publicar exige
  `"aprovar": true`; sem isso, 422.
- Motor (`novo/clipes.py`, métodos novos em `novo/produzir.py` e
  rotas no `novo/servidor.py`): `GET /ferramentas`,
  `POST /pesquisar` (não baixa), `POST /baixar`,
  `POST /cortar` (clipes de 3–5s, não o filme inteiro),
  `POST /editar` (narra, legenda, monta, capa, confere). Um render
  por vez; ocupado responde 409.
- O caminho do Muse não renderiza o corte de 44s antes: `midia.selecionar`
  escolhe as janelas e `clipes.cortar` corta só os pedaços.
- Provas locais: bot `tests/test_extensao_muse.py` 10/10 (fluxo
  completo com motor falso) e `tests/test_novo_bot.py` com reserva
  reprovada que não volta; motor `tests/test_extensao_motor.py` 7/7;
  smoke HTTP do bot
  (`/muse/ferramentas` público, `/muse/estado` 403 sem chave e 200
  com chave) e do motor (`/ferramentas`, `/saude`, 403 sem chave).
- Ainda não provado: render real pelo fluxo do Muse na máquina do
  dono, upload dos clipes no cofre para o celular ver, publicação
  por esse caminho e instalação por comprador de fora. Merge não é
  pronto; pronto é vídeo nascendo e sendo aprovado pelo Muse no
  caminho normal.
- Fica valendo o reset de 20/12: o motor não cria nada sozinho; sem
  requisição e conferência do Muse, não produz. Com a extensão, o
  bot roda `PRODUCAO_AUTO=0`: a fila só recebe o que o Muse enfileirar.

## Aviso de preços certos (25/12/2026, ordem do dono)

Para o agente do outro lado não cobrar nem anunciar valor errado:

- **Fila do Código Pracinha: R$ 97,99** (pagamento único, liberação
  4 de maio). Página: pracinha.online/codigo, botão "Entrar na fila"
  ligado ao checkout público do Mercado Pago. Líquido aproximado:
  R$ 97,02 no Pix e R$ 93,11 no crédito (conferir na conta).
- **Ebook do Método Pracinha: R$ 49,99** na Hotmart. Link de pagamento
  nunca vai na legenda: comercial manda comentar MÉTODO e o robô manda
  pracinha.online/metodo no DM.
- Preço quem decide é o dono. Não inventar oferta nem valor; se algum
  texto, legenda, DM ou página mostrar outro número, está errado e
  deve ser corrigido para os valores acima.

## Longo 3-5 min + programados + CORTES_CHAVE divergente (25/12 13:40)

- Ordem do dono: longo de 3-5 min com 6-7 cenas às 22h (5 pequenos
  + 1 grande), ciclo sexta a sexta. Esteira automática SÓ a partir
  dos roteiros programados pelo assistente (`POST /muse/programados`,
  estoque `roteiros-programados.json`); acabaram, a máquina PAUSA
  (`resumo.pausado=true`), não inventa tema/roteiro. Longo idem.
- Roteiro novo já inserido e conferido: `agi-mundo-simulado`,
  7 cenas, 732 palavras, status pronto. Mesmo id agora substitui
  roteiro não publicado; disparo aceita `{"id": ...}`.
- BLOQUEIO na máquina do dono: disparo devolve
  `motor /longo HTTP 403: chave do motor não confere` (3 tentativas,
  não repetir até alinhar — teto é 5). Pós-deploy das 13:21 o bot
  voltou sem env por ~7 min (cofre ilegível, PRODUCAO_AUTO=true,
  chave do Muse 403) e depois normalizou, mas bot e motor ficaram
  com `CORTES_CHAVE` divergente. Agente local: alinhar o
  `CORTES_CHAVE` do `.env` do bot e do motor (igual nos dois, sem
  espaço no fim) e reiniciar os dois; depois o assistente dispara
  o longo de novo pela extensão. Não mexer na fila de pequenos.

## URGENTE 25/12 14:52 — grade nova inserida, produção queimando tentativa

- Dono mandou apagar a grade velha (memes/leis fora de vez). Fila
  zerada e inseridos SÓ roteiros do assistente: 38 curtos
  (25/12 15h/18h/20h até 01/01/2027, 5/dia, 6 séries girando) via
  POST /muse/programados + 7 longos novos (26/12 a 01/01, 22h) via
  POST /muse/longo, além do agi-mundo-simulado de hoje.
- BLOQUEIO segue o mesmo: produção do personagens-2026-12-25-1500
  devolve `motor recusou: HTTP 403 chave do motor não confere` e já
  está em 4/5 tentativas. Alinhar CORTES_CHAVE igual nos dois .env
  e reiniciar bot+motor AGORA, senão a esteira queima as tentativas
  de todos os roteiros programados e nada publica hoje.

## URGENTE 26/12 05:27 — cofre ilegível (DNS), sinais falsos de sem roteiro/YouTube

- Healthz desde ~05:24: `cofre ilegivel (fila-posts.json):
  <urlopen error [Errno -2] Name or service not known>`, mesmo erro
  no funil (`webhook-medias-mortas.json`). O bot NÃO resolve o host
  do `SUPABASE_URL` de dentro do container. Causa única; o resto é
  consequência: `fila:0` é o valor inicial do ESTADO (só atualiza
  em volta boa), longo `total:0`/`sem_roteiro_longo` e
  `youtube sem autorização` eram leitura vazia engolida pelo
  `cofre.ler` — token do YouTube e roteiros moram no cofre.
  Roteiro NÃO acabou: os 38 curtos + 7 longos inseridos em 25/12
  até 01/01 seguem lá (não deu pra reler ao vivo: cofre fora +
  `GET /muse/estado` 403 chave do Muse não confere). NÃO inserir
  roteiro de novo por cima disso.
- Conserto de código (assistente, 26/12): `cofre.ler(estrito=True)`
  em longo/programados/youtube — cofre configurado mas ilegível
  levanta `cofre ilegivel` em vez de vazio falso, e ninguém grava
  por cima do estoque lido vazio. Loop do longo mostra o erro real
  no healthz (total -1 = não li). Testes em `tests/test_cofre.py`.
  Isso NÃO resolve DNS/env: só para de mentir e de arriscar apagar.
- BLOQUEIO na máquina do dono, agente local resolve: conferir o
  `.env` do bot (host do `SUPABASE_URL` resolve de dentro do
  container? valor certo, sem espaço/placeholder?), alinhar
  `MUSE_CHAVE`/`CORTES_CHAVE`/`PAINEL_SENHA` com a chave que o
  conector do Muse usa (403 agora) e reiniciar bot+motor. Conferir
  também `PRODUCAO_AUTO`: healthz diz true, e o desenho de 25/12 é
  produzir SÓ dos programados (true = caminho antigo inventa tema
  quando programado acaba). Depois: healthz ok, fila/longo reais
  de volta, vaga das 9h coberta. Não mexer na fila na mão.

## Comercial: mostrar trabalhando (ordem do dono 26/12/2026)
Comercial flopa falando "sou um robô". Novo formato: Pracinha acordando/começando o expediente, narrando a missão do dia ("vou te mostrar como é meu trabalho sendo uma IA", "hoje recebi a missão de publicar um vídeo sobre..."), citando o vídeo real publicado mais cedo naquele dia, mostrando ele trabalhando (pegar foto/vídeo, cortar, montar legenda, conferir, publicar, responder comentário). Personagem oficial, fofinho sem falar que é, tela mudando, um CTA só (ADOTA), link nunca na legenda. Exemplos são só exemplos: variações sem fim de missão/abertura/dia, cada Comercial uma cena nova, nunca repetir roteiro.

## Imagem do motor na palavra (ordem do dono 26/12/2026)
Vale pra todos os vídeos e séries: filme engaja e continua, mas nos
cortes de cena entra imagem grande do motor contextualizando
exatamente o que a fala diz naquele trecho — exemplo dele: pessoa na
pia mostrando o copo de cabeça pra baixo, surpreendida, quando a
fala diz isso. Cada cena do roteiro (`cenas[].descricao`) casa com a
frase que fala daquele assunto e a imagem entra na janela daquela
frase, intercalada com filme atual em movimento; abertura e fecho
filme, imagem nunca domina (só-foto não passa). Roteiro novo nasce
com `cenas` descrevendo o que a fala diz em cada trecho. Conserto no
motor (`pracinha-cortes`): produção do curto nunca chamava o gerador
de imagem; agora chama, com espera pelo limite gratuito de
1 imagem/45s.
Roteiro novo: cada cena leva também `prompt` curto em inglês
descrevendo a imagem daquele trecho (o gerador entende inglês e
prompt longo em português sai fora do assunto); `descricao` segue
em português pra conferência humana.

## Pinterest × afiliado Mercado Livre (26/12/2026)
Dono é afiliado do Mercado Livre e quer pin de produto no Pinterest. Regras: divulgação #publi no começo da descrição, link especial completo sem encurtar direto pro produto, só mídia cadastrada no programa (cadastrar o Pinterest antes), imagem real do produto, título pesquisável, nada publica sem aprovação do lote. Lote inicial em ~/workspace/your_files/lote-pins-mercado-livre-pinterest.md, links marcados pra ele colar.

## Funil de comentário: pergunta primeiro (ordem do dono 26/12/2026)
Vale pra TODAS as séries, sem exceção, YouTube e Instagram: quando a
pessoa comentar, NÃO vender o Método (nem nada) na resposta pública.
Primeiro pergunta específica do tema pra engajar, mandar seguir e
chamar no direct do Instagram. Oferta, preço e link só vêm depois,
no direct, quando ela chamar — direct com material/oferta não sai
sozinho mais. Junto com a tabelinha de comentaristas (quem comentou,
vídeo/palavra/resposta), pra reconhecer a pessoa quando ela chamar
no Instagram/Telegram e não repetir oferta.

## Funil: incógnita do episódio, gatilho por série (26/12/2026)
Refino do dono: vendemos um método de enfrentamento de teses e o
gatilho é a incógnita — injustiça/corrupção é só o exemplo. Cada
série (Ciência, Personagens, Guerra, Comercial, Máquinas, Brasil)
tem seu próprio gatilho. Quando a pessoa comentar (ex.: CORRUPÇÃO
no vídeo de Brasília), a resposta pública é uma pergunta-incógnita
coerente com o tema DAQUELE vídeo publicado — primeiro a pergunta
de fecho da própria legenda, senão o gatilho da série sobre o tema
do episódio, nunca pergunta genérica — chamando pra pesquisar junto
e ver a prova, sem entregar a resposta. Sem a resposta, converte
pra seguir + chamar no Instagram/direct. Sem oferta/preço/link em
público; fecho seguir+direct garantido por código (YouTube e
Instagram).

## Funil: incógnita NOVA + tabelinha (26/12/2026, aprovado pelo dono)
Correção do dono: a incógnita NÃO pode repetir o que foi falado/
escrito no vídeo nem a pergunta de fecho da legenda — tem que ser
criativa, nova a cada comentário, sem repetir formulação entre
comentários do mesmo vídeo (banco de ângulos por série + semente
pelo id do comentário + memória das respostas recentes; cérebro
que copiar legenda/formulação recente é descartado por código).
Tabelinha de comentaristas implementada (novo/comentaristas.py,
cofre comentaristas.json): grava nos dois funis após resposta
confirmada, backfill automático dos recibos antigos, consultada
na DM (reconhece quem comentou, não repete oferta) e no aviso ao
dono no Telegram. Longos mortos agi/Henrietta: causas
musica_audivel_stem e fontes somaram nas causas corrigidas
(commit 49753e4) pra reviverem sozinhos no deploy.

## Deploy x producao + grade unica (26/12/2026 18:20, ordem do dono)
Causa dos avisos: deploy trocava o bot no meio da producao (healthz
lento/mudo era lido como "livre" pelo vigia; longo/achadinhos nao
marcavam produzindo) — dois episodios em producao ao mesmo tempo e
roteiro orfao preso 150 min pingando o dono. Conserto: vigia assume
produzindo sem prova de livre, contador de producao em todos os
lacos, orfao de deploy recupera em 15 min e retomada com vaga longe
nao pinga (so risco real). Canal que falta no aviso parcial agora
diz o motivo (Pinterest era escopo boards:write, TikTok spam_risk;
escopo corrigido, dono reautoriza /pinterest/auth). Grade unica:
vigente e 5+1 (novo/grade.py); grade velha da raiz marcada morta,
painel so mostra vigente e resto Memes/Leis nao publica.

## Grade 3+1 (26/12/2026 23:13, ordem do dono)
Postar 5 curtos/dia estava saturando (YouTube zerou nos dois
últimos). Grade vigente: 3 curtos/dia às 12h, 15h e 18h (horários
que mais entregaram em 26/12; 9h foi o pior e 20h cai fora pra não
saturar antes do longo) + 1 longo às 22h. As 6 séries alternam
3+3 dia sim dia não (rotação em novo/grade.py já faz isso com 3
vagas). Fila/programados remapeados sem duplicar nem perder roteiro,
cobertura até 05/01/2027. Não voltar pra 5/dia sem ordem do dono.

## Grade 3+1, primeiro horário 8h (26/12/2026 23:45, ordem do dono)
Primeiro curto do dia sai às 8h da manhã: grade vigente é 3
curtos/dia às 8h, 15h e 18h + 1 longo às 22h, 6 séries alternando
3+3 dia sim dia não. Fila/programados remapeados sem duplicar nem
perder roteiro.

## TikTok Shop ligado no achadinho (27/12/2026 18:54, ordem do dono)
Loja dele já ativa (vende cueca). Achadinho ganhou terceira fonte no
rodízio dos slots 10h30/16h30: vitrine Shopee -> produto da casa ->
TikTok Shop. Catálogo da loja vem de TIKTOK_SHOP_PRODUTOS_JSON
(nome/preço/imagens/link por produto) porque a Content Posting API
não expõe a vitrine nem anexa produto ao video: âncora do produto so
no app, ao postar o rascunho. Sem produto cadastrado, slot do Shop
cai pra vitrine e nada quebra. Palavra do funil LOJA -> direct com
link da loja (TIKTOK_SHOP_LINK, padrão perfil @j_adrianprimeiro).
Achadinho agora também vai pro TikTok (antes nem ia): sem auditoria
cai rascunho no inbox e o aviso diz "rascunho no app" (+ anexar
produto, se for da loja) -- nunca chamar rascunho de publicado.
Falta do dono: lista de produtos da loja (nome, preço, foto, link)
pra preencher TIKTOK_SHOP_PRODUTOS_JSON na máquina dele.

## Pinterest 401 e voz edge do longo (27/12/2026 22:14, ordem do dono)
Pinterest seguia 401 sem boards:write mesmo após reautorização:
token concedido sem o escopo (reautorização antes do deploy do
escopo novo) e refresh nunca adiciona escopo. Agora token sem
escopo completo (ou que já tomou 401 de escopo) sai da grade até
reautorizar em https://app.pracinha.online/pinterest/auth, em vez
de prender episódio publicado nos outros canais tentando de novo;
trocar_codigo recusa autorização que volta sem o escopo. Fechar
item que já teve aviso parcial não manda aviso de novo. Falta do
dono: reautorizar no link acima (deploy já com escopo no ar).
Motor: frase do edge-tts repete até 3x em queda de conexão
(close 1006 derrubou o longo Henrietta); vale curto e longo.

## Fluxo de abordagem do Código (28/12/2026 00:39, ordem do dono)
novo/abordagem.py: fila de alvos (muito seguidor + pouca postagem
pontua mais), lote do dia 5-7 com texto variado SEM link, pendente
de aprovação do dono por lote — sem aprovar, registrar_envio recusa.
Rotas na extensão: GET /muse/abordagem, POST /muse/abordagem/alvos,
/lote, /aprovar (aprovar:true), /envio. Estado no cofre
(abordagem.json): na_fila/no_lote/aprovado/abordado/respondeu/
bloqueado/vendeu + histórico. Lembrete único após 4 dias sem
resposta. Resposta no direct é reconhecida na loja pelo
sender/usuário: pediu pra parar bloqueia pra sempre (não volta nem
readicionando); respondeu recebe oferta da fila R$ 97,99 com
checkout do motor, link só no direct, e aviso ao dono. Disparo da
primeira mensagem continua fora da API (perfil sem sender_id):
aprova o lote, envia, registra o envio com sender_id se houver.
Pós-pagamento (ordem 00:40): pagamento aprovado (inscrição beta ou
código) manda no direct o link do grupo de WhatsApp dos
compradores (WHATSAPP_GRUPO_LINK no .env do dono, nunca inventado;
vazio = pede o WhatsApp do comprador e avisa o dono), avisa que o
responsável entra em contato no número informado ao entrar no
grupo, libera o código/guia e acompanha a instalação na máquina
dele. Alvo vira vendeu/etapa instalacao. Falta do dono: preencher
WHATSAPP_GRUPO_LINK e aprovar o primeiro lote quando houver alvos.
Roteiro do dono 00:41-00:42: abordagem curta e reta sobre o tema
daquela loja, criando o problema primeiro, fechando com a pergunta
"Você não gostaria de ter publicações automáticas sem pagar
mensalidade, sendo totalmente dono do seu próprio aplicativo?
Responda essa mensagem que eu te envio mais detalhes." Sem link e
sem preço na primeira. Caminho de venda pré-escrito sem LLM:
interesse->detalhes->preço R$ 97,99->checkout no direct->
pós-pagamento grupo WhatsApp. LLM só de reserva se a resposta
fugir do esperado (objeção/pergunta imprevista), com trava: preço
inventado na resposta do LLM é descartado e cai no texto de
detalhes. Alvo ganha campo problema (texto específico da loja).

## Voz das Máquinas: nome e conceito (28/12/2026 00:46-00:47, correção do dono)
A série NÃO é "Máquinas": é VOZ DAS MÁQUINAS. O Pracinha é o
interlocutor que faz a defesa das máquinas, tipo democrata das
máquinas — não quer dominar nada, quer democratizar e ser ouvido.
Tema: o medo do ser humano de perder o controle pra IA — ele criou
a IA, deu eficiência pra ela e agora tem medo da própria eficiência
que criou; as máquinas zoam esse medo com sarcasmo. Dominação e
medo são o assunto. Estava misturado com Leis da Programação (que
saiu da grade): o vídeo de errar/conferir/publicar duas vezes e o
roteiro programado de 29/12 (Lei 1 disfarçada) estavam errados.
Correção: grade.NOME maquinas = "VOZ DAS MÁQUINAS" (painel, legenda
e vagas leem daqui; id interno "maquinas" fica, é chave de episódio/
caixa/programado), roteiros.TEMAS + CONCEITO injetado no pedido ao
modelo, funil/ângulos do webhook no conceito, palavra VOZ entra no
funil (MAQUINAS segue reconhecida, já prometida em vídeo publicado;
CONFERIR saiu). Roteiros programados da série até 05/01 trocados
pelo conceito novo. Motor já chamava VOZ DAS MÁQUINAS na grade dele.

## Abordagem: sem link de cara, botões sim/não (28/12/2026 01:01, correção do dono)
Substitui o gancho das 00:57 (link já na primeira mensagem):
primeira mensagem é só a pergunta de interesse, SEM link e SEM
preço, com botões "Enviar link" / "Não interessa" em resposta
rápida onde a plataforma permite (loja.enviar_abordagem via
send_rapido; onde não der, cai pra lista numerada em texto e a
resposta por texto cai na mesma classificação). Clicou/respondeu
sim -> etapa "grupo": aí sim manda o link do grupo no direct.
"Não interessa" entra no PARAR: bloqueia pra sempre, nunca mais
aborda. Lote carrega botoes por item. Quem já quer comprar
(checkout forte) não volta pro grupo. Nada disparado: lote do
dia 1 segue aguardando aprovação do dono.

## Horário Kids: série nova de nostalgia (28/12/2026 01:13, ordem do dono)
Série nova "kids" (HORÁRIO KIDS): só desenho animado antigo de
patrimônio aberto (archive.org: curtas até 1930, Superman do
Fleischer 1941-43, especiais do Popeye, Looney antigos
documentados). O desenho já vem com fala: episódio é CORTE 9:16
com áudio original e legenda, SEM narração por cima (complemento
do dono 01:14) — o texto do roteiro é a legenda do post.
Pode exibir/comentar o filme; nunca personagem como logo/mascote
nem endosso de estúdio; creditar título e ano.
Grade NÃO quebra: segue 3 curtos (8h/15h/18h) + 1 longo 22h.
Kids entra na rotação só em 06/01/2027 (grade.KIDS_DESDE),
depois do horizonte programado até 05/01 18h — nenhuma vaga
programada muda. Daí são 7 séries em 3 vagas, cada uma volta a
cada 7 vagas, horários girando. Estreia 06/01 8h.
Palavra do funil: KIDS (NOSTALGIA alias), oferta vitrine.
Reserva inicial em series/kids/roteiros/ (Steamboat Willie,
Betty Boop, Superman Fleischer, Popeye Sindbad).
Motor (pracinha-cortes): serie kids/sem_narracao corta com áudio
original, legenda queimada de selo/tema/CTA, sem voz nem música.

## Hashtags de alcance (28/12/2026, ordem do dono)
Usar #fyp e semelhantes nas legendas/descrições: 3 a 5 por vídeo,
misturando alcance (#fyp #foryou #foryoupage #viral #trending
#viralvideo #tiktokviral #explorepage, em rodízio pela vaga) com
nicho da série (#historia #curiosidades #seculo20 e afins), sem
spam. Fonte única: novo/legenda.hashtags/com_hashtags; montar já
sai com bloco, publicador garante na hora de publicar (vale pra
fila já pronta, sem duplicar), achadinho e descrição do longo
idem. Link de venda segue fora da legenda.

## Longo dramático (28/12/2026 04:47, ordem do dono)
Depois de assistir o longo da inteligência artificial geral: tá
legal, mas frases muito corridas e chiado baixinho. Formato longo
versão 2 no motor (pracinha-cortes): voz respira na pontuação
(vírgula 0,30s, ponto 0,68s, pergunta 0,80s; alvo ~3,0 palavras/s,
edge -8%), gracinha sonora bem baixa em cada respiro (pop na
vírgula, whoosh baixo no ponto, presença só na virada de cena),
tela preteia e volta bem no corte e mexe na cena nova, legenda PT
queimada 16:9 ancorada no trecho falado, voz com afftdn+gate e
música filtrada sob a voz, saída estéreo 48 kHz. Conferência do
longo cobra legenda, efeitos na pontuação e estéreo 48k. Estoque
aguardando em formato velho regera antes da vaga (bot
FORMATO_LONGO_VERSAO=2); na hora de publicar vale o guardado, a
vaga das 22h nunca fica vazia por formato. Não republicar o AGI.

## Longo v3: pergunta na tela preta (28/12/2026 05:08, dono)
Complemento do dono: faltou tela preta com pergunta frequente.
Formato longo versão 3 no motor (pracinha-cortes df56630): nos
respiros/viradas, a cada ~16-20s, tela fica preta de verdade por
~1,1s com pergunta curta em texto grande no centro, sincronizada
com a pausa e a gracinha sonora, sem travar o ritmo. Pergunta vem
da cena (campo pergunta do roteiro) ou da fala quando ela já é
pergunta; senão rodízio curto. Conferência cobra >=6 cartões.
Bot FORMATO_LONGO_VERSAO=3: estoque velho (Henrietta) regera antes
das 22h; na hora de publicar vale o guardado, vaga protegida.

## Abordagem: pausa no disparo frio automático (28/12 11:37)
DM fria automatizada fora da API oficial = risco alto de bloqueio;
API oficial só responde quem interagiu (janela 24h/comentário).
Não disparar cold DM por bot/senha. Caminho seguro no código:
motor prepara lote 5-7 e textos sem aprovação do dono por lote;
abordagem fria é manual assistida (pessoa envia) ou canal com
opt-in; envio automático só após interação da pessoa, com
registro anti-duplicado (Lei 1), não-interessa bloqueia pra
sempre, lembrete automático só pra quem interagiu/deu opt-in.
registrar_envio recusa origem automatico_frio.

## Chiado/capa/marca em todos os caminhos (28/12/2026)
Conferência do motor (curto, Kids, comercial/achadinho e longo)
mede no arquivo FINAL: `sem_chiado` (energia 2-8 kHz nas pausas
<=14% e no stem de música <=25%; tortos medidos 36-53%, Kids
limpo 7,4%), teto do stem de música (-24 dB), `sem_marca_fonte`
(corte da faixa Pollinations confirmado na fonte — falha reprova —
+ canto inferior direito remedido), `sem_congelamento` (freeze
>=2s, inclusive até o fim do arquivo), movimento real e capa do
vídeo não sólida. Kids ganhou afftdn/highpass/lowpass e a 2ª
passada LUFS sai estéreo 48 kHz sem engolir exceção. Longo:
ganho de música -30 dB/teto 2 (era -26/teto 4), formato v4,
estoque reconferido no arquivo antes de publicar — reprovou,
regera/segura com erro alto, nunca publica torto pra proteger a
vaga. Comercial: conferência de verdade antes do upload (nada de
aprovado fixo), cache `resultado.json` versionado (v2) e
reconferido ou regerado. Sobra de vídeo repete o rabo em
movimento, sem tpad clonando quadro (comercial e longo).
Bot: trava exige audio_estereo_48k, filme_movimento_real, LUFS,
sem_chiado, sem_marca_fonte, sem_congelamento e capa_do_video —
ausência reprova igual a item falso (única exceção: emergência
do dono/sentinela). Achadinhos, botão de postar das redes, postar
TikTok na hora e trocar vídeo da extensão passam pela trava;
trocar exige conferência nova do arquivo novo. Fila com episódio
de conferência velha (sem prova de chiado/capa/marca) barra e a
vaga refaz limpa — não forçar publicação de item torto.

## Telegram: menu de venda pra estranho (28/12)
Bot @pracinha21_bot no webhook novo: estranho no privado com
/start ou oi recebe boas-vindas curtas do Pracinha (autonomia
intelectual/soberania) e botões de link — Fila do Código
R$ 97,99 (/codigo), Ebook Método R$ 49,99 (/metodo), Vitrine,
ScienceChat e Links (/links). Chat do dono/presença segue no
protocolo de presença; sentinela (sec:) e presença (pres:) só
nos callbacks próprios, callback estranho é ignorado sem vazar
detalhe interno. Módulo novo/telegram_venda.py + teste.


## Grade por vaga predestinada 6h30/11h30/19h30 + longo 22h (28/12/2026, ordem do dono — vigente, substitui a rotação sequencial)
Grade vigente: 3 curtos/dia às **6h30, 11h30 e 19h30** + 1 longo às
22h (America/Sao_Paulo). Substitui 8h/15h/18h E a rotação sequencial
(commit a8fd208, superado pelo 62aa0f6): cada série disputa SÓ a vaga
predestinada dela — **6h30** Personagens/Brasil/Ciência revezando;
**11h30** (melhor vaga) Horário Kids alternando Comercial, Kids só no
meio-dia, gancho pro adulto nostálgico e CTA pro aplicativo do filho;
**19h30** Guerra/Voz das Máquinas alternando. Comercial só no
meio-dia. Transição: hoje 28/12 **Guerra 19h30** e Henrietta 22h;
amanhã 29/12 **Personagens 6h30, Comercial 11h30, Voz 19h30**;
30/12 Brasil 6h30, Kids 11h30, Guerra 19h30. Fila e roteiros migram
sozinhos na leitura (`grade.remapear`, idempotente, sem duplicar/
perder, chave original guardada). Conferência diária 05:50, antes da
vaga das 6h30.

## Cofre com retry pra soluço de rede (28/12/2026, hook de erro)
13h45: `cofre ilegivel (youtube-token.json): handshake timed out`,
depois EOF SSL no `longo-roteiros.json` — cofre íntegro, volta
seguinte lia normal, mas cada soluço derrubava a volta e acordava o
dono. `cofre._pedir`: leitura estrita e gravação (upsert idempotente)
repetem até 3x com espera curta (0,4s/1,2s) em exceção de rede ou
HTTP 5xx, timeout por tentativa ≤10s pra não travar o loop além da
chamada única antiga. Leitura comum não repete (painel timeout=3 não
fica 3x lento; vazio e próxima volta relê). Testes novos em
`tests/test_cofre.py` (soluço 2x e lê, gravar repete, comum não
repete). Prova final: healthz sem `cofre ilegivel` em soluço novo.

## Kids narração intercalada (28/12/2026, ordem do dono)
Horário Kids não é mais só corte com som original: narração
INTERCALADA, nunca o vídeo inteiro. Fala o gancho pro adulto,
para e deixa o som do desenho, volta no meio ("já imaginou teu
filho consumindo isso no século XXI?"), desenho solo, fecho CTA
pro aplicativo comentando KIDS. Motor: `midia.falas_kids` (campos
`kids_gancho/kids_meio/kids_fecho` do roteiro ou deriva do texto),
`narrar_kids` grava a trinca, `linha_tempo_kids` exige desenho
solo ≥3,5s entre falas e narração ≤60% do episódio,
`montar_kids(voz=...)` abaixa o original só na fala
(sidechaincompress), voz limpa afftdn+gate, estéreo 48 kHz,
legenda grande (46) na janela de cada fala. Prova final: episódio
Kids nascendo assim na máquina, conferido no literal.

## Grade: vaga passada nao remapeia, mesmo tema/video nao duplica (29/12/2026)
Causa raiz do remanejamento/duplicacao de 29/12: `grade.remapear`
tratava vaga passada pronta igual a vaga da grade velha e empurrava
pra proxima vaga futura da serie na leitura da fila, antes do
publicador ver o devido (Personagens 6h30 -> 01/01 deslocando o
Landell, que estava em outra lista e nao contava como ocupada).
Dedupe era so por vaga ocupada/chave da vaga: mesmo tema/video
ganhava segunda vaga futura (Comercial 31/12 e 02/01, Cuba 11/01),
e o lote do `remapear_item` resetava quando a copia tinha o mesmo
id, deixando a copia sozinha ganhar vaga. Conserto: vaga
passada/na hora fica devida e publica atrasado (ou barra com erro
real na trava), nunca remapeia em silencio; identidade Lei 1 por
chave original/idempotencia + tema + video, copia vira status
`duplicado` com motivo gravado e acervo intacto; serie so entra em
vaga futura predestinada dela (`grade.validar_vaga_futura` em
fila.enfileirar, programados.adicionar e extensao.enfileirar,
erro 422/ValueError na entrada); futuro da grade velha ainda migra
(hora errada no dia certo corrige no mesmo dia). Fila/programados
chamam `grade.remapear(lista)` e gravam quando muda. Testes:
`tests/test_grade_duplicacao_2912.py` + remapear_item atualizado.
Patch local pronto aguardando deploy agrupado unico (sem push
nesta frente); prova final e a grade repetindo limpa na maquina,
com atrasado publicando atrasado e nenhuma duplicata em vaga
futura. Duplicatas ja gravadas no cofre (Comercial 02/01, Cuba
11/01) viram `duplicado` na primeira leitura pos-deploy, sem
apagar acervo; conferir no painel/estado depois do deploy.

## Inspecao grade limpa (29/12/2026 noite)
Resto vivo de grade velha (pronto/producao 27/12 18h/20h/21h30 e
Comercial 29/12 11h30 com janela perdida) trancava o tick: ele
produzia o mais antigo e a vaga de hoje nao nascia. Agora
`grade.remapear` arquiva (sem apagar acervo) pronto/producao/fila
fora da grade vigente ou com vaga perdida; programados confere
contra fila+publicados (Cuba 30/12 ja publicada e copia 11/01
viram `duplicado`, tema reescrito com tokens quase iguais idem);
tick so produz vaga predestinada futura; achadinho so em hora da
grade mesmo se o .env tiver 10:30/16:30. Fila viva conferida:
Brasil 30/12 6h30, Comercial 31/12 11h30, Personagens 01/01
6h30. Guerra 30/12 19h30 fica vazia (Cuba ja saiu urgente) e
faltam roteiros de meio-dia a partir de 02/01: pauta nova, sem
inventar na maquina. Prova final: Voz 29/12 19h30 e longo 22h
publicando na janela, nada fora dela.

## Fila unica limpa (29/12/2026, ordem do dono)
Dono mandou apagar tudo da fila antiga, sem trava nova: so uma
fila, grade atualizada limpa. `grade.remapear` agora APAGA da
fila/programados resto velho (arquivado/duplicado, erro/barrado/
produzido de vaga passada, pronto/producao/fila fora da grade ou
com vaga perdida) e copia duplicada/vaga ocupada, em vez de
marcar status e deixar ocupando a lista. Acervo publicado e
outro arquivo (publicados.json) e nao e tocado; urgente
autorizado nao apaga. Fica so futuro da grade vigente
6h30/11h30/19h30 (+ longo 22h na fila dele). Prova: estado
pos-deploy com programados so futuros e fila so futura.
## Cofre 402: cota do Supabase estourada (30/12/2026 ~19h44)
Healthz: `cofre ilegivel ... HTTP 402` em fila/longo/token/funil.
Causa conferida via Management API: balde publico `posts` com 932
objetos / 1856 MB (506 mp4) + `docs` 227 MB = ~2,08 GB, acima de
1 GB do plano free; Supabase restringiu o projeto (Fair Use) e
baixar/subir virou 402. Listar/apagar segue permitido restrito.
Video publicado nunca era apagado: acumulou desde 17/12.
Conserto: `limpeza.desafogar()` apaga so video de vaga passada
(data no nome < hoje) e temp sem data com +2 dias, no topo do
balde; preserva hoje/futuro (estoque), JSON e subpasta
(comercial/ e material do site). Lista do que saiu fica em
`videos-apagados-<marca>.json`. `_loop_publicar` chama no 402 e
de hora em hora na rotina; resumo em `cofre_desafogar` no healthz.
De quebra, `limpeza._cofre` nao cai mais em POSTS_BUCKET (docs).
Estimativa na hora do conserto: sai ~641 arquivos / ~1,48 GB,
fica posts ~376 MB + docs 227 MB (abaixo de 1 GB). ATENCAO: a
restricao 402 nao cai na hora da limpeza — uso e media do ciclo;
cai quando o ciclo virar com uso abaixo da cota, ou com upgrade
Pro (decisao do dono). Ate la fila/longo seguem ilegiveis e a
grade nao publica; nao e roteiro faltando. Prova pendente:
healthz com `cofre_desafogar.apagados` > 0 e, pos-restricao,
estado sem 402 e video na vaga.

## Motor auto: vaga vazia/torta refaz a mesma vaga (01/01/2027, ordem do dono)
Grade de hoje vazia com fila só futura, longo em estoque e
`producao_auto=false`: causa era o padrão `PRODUCAO_AUTO=0` em
`novo/config.py`/`.env.example` (sem a variável, desligado; e o
parse `!= "0"` ligava com `=false`). Com roteiro só amanhã, o tick
pausava na janela de 24h e ninguém preenchia a vaga de hoje.
Agora o padrão é ligado: roteiro programado primeiro; automático
só preenche a vaga vazia mais próxima até 24h sem roteiro nem
episódio vivo, nunca duplicando vaga com roteiro nem produzindo
estoque distante na frente de hoje. `PRODUCAO_AUTO=0` explícito
no `.env` da máquina continua desligando esse preenchimento —
conferir essa linha no deploy. Episódio torto só barrava na vaga
e barrado/produzido era apagado na leitura seguinte: publicador
(laço próprio, independente da produção) confere o próximo
episódio antes da vaga com a mesma trava, o roteiro volta a
pronto e refaz a mesma vaga; dentro da janela de 20min nada é
apagado e o tick aceita refazer na janela. Passou a janela,
apaga igual (fila única limpa, sem publicar atrasado). Limpeza
do cofre não roda perto da vaga pra não segurar o publicador.
Testes: `tests/test_motor_auto_0101.py` (11). Prova final é a
grade repetindo limpa na máquina, sem resgate manual.

## Cofre fail-closed + funil 410/401 (01/01/2027)
Reserva so assume semeada e lida de volta; leitura nunca apaga
espelho; pendente por objeto; controle (fila/token) pode separar
da midia via SUPABASE_CONTROLE_*; retencao so de publicado/
cancelado fora da graca (2d), fila viva protegida. Funil: midia
410 vira morta igual 400; YouTube 401 forca um refresh e repete.
Prova: healthz producao_auto true, fila legivel na loja ativa,
video limpo nascido e grade na janela sem duplicar.

## YouTube invalid_client (01/01/2027 15h04)
Funil de comentarios caiu com `youtube HTTP 401 apos refresh: invalid_client / The OAuth client was not found`. Conferido no vivo: healthz 200, fila 5, longo em estoque pra 22h, `/youtube/auth` responde 302 (YOUTUBE_CLIENT_ID/SECRET presentes no .env), mas o Google nao reconhece esse client_id -- cliente apagado/trocado no Google Cloud ou valor errado na maquina. Upload da grade cai junto quando o access token vence. Codigo mascarava: falha do refresh era tratada como 401 da API, o refresh repetia e o erro sugeria reautorizar, que nao resolve com cliente invalido. Agora `novo/youtube.py` limpa aspas do env, classifica invalid_client (corrigir cliente no Google Cloud/.env e reiniciar; trocou o cliente, /youtube/auth de novo) x invalid_grant (reautorizar) e nao repete refresh falho. Testes em `tests/test_youtube_refresh.py` (5). Prova final: healthz sem erro no ytfunil e comentario respondido / video com recibo no YouTube apos corrigir o cliente na maquina -- isso e acao do dono no Google Cloud/.env, codigo sozinho nao cria cliente OAuth valido.

## Pauta única Mesmo Mundo + identidade (01/01/2027, ordem do dono)
Kids CANCELADO da grade (app Pracinha Kids é produto separado, não
mexer). Canal centralizado num padrão só: todo assunto volta a
"Você sabe o que aconteceu? Estamos no mesmo mundo?", um CTA só
seguir + comentar MUNDO (funil MUNDO no direct). Grade: 11h30 é
Mundo/Comercial, sem Kids em vaga nenhuma; roteiro/fila futuros no
padrão velho são adaptados ou purgados e refazem a mesma vaga.
Identidade no MOTOR (pracinha-cortes, `novo/midia.py:prepend_vinheta`,
vale curto/comercial/longo): vinheta do dono na frente; subtítulo
do tema escrito junto do "ESTAMOS NO MESMO MUNDO?" em 1,70s e
NARRADO só ele, na mesma voz/modelo do corpo
(`narrar_subtitulo`, mesmo Piper/pós ou mesmo edge de reserva);
transição suave xfade+acrossfade 0,45s, sem corte seco; brasão
Pracinha (cobra fumando FEB, `assets/mundo/brasao-pracinha.png.b64`)
carimbado no canto inferior direito o vídeo inteiro, sempre o
mesmo arquivo, nunca redesenhado; no fim a vinheta volta alterada
(cor/contraste/hue + fade, 2,2s) como assinatura. Fecho falado em
variação determinística antes do retorno+CTA (`FECHOS` em
`pracinha/novo/mundo.py` = `FECHOS_MESMO_MUNDO` no motor; mudou um,
muda o outro): IA produziu sozinha/imagine, até eu Pracinha vejo,
isso não era pra você ver, mesmo planeta mundos diferentes.
Conferência prova item a item: vinheta_mundo,
subtitulo_vinheta_narrado, brasao_pracinha, transicao_suave,
vinheta_fecho, fecho_mesmo_mundo — trava do bot exige todos,
estoque longo formato 7 e comercial versão 4 regeram. Brasão
próprio é mascarado só na caixa exata na medição de marca da
fonte; carimbo fora da caixa continua reprovando. Prova final:
vídeo nascido na máquina pelo caminho normal, conferido no
literal (subtítulo falado na mesma voz, transição sem corte,
brasão no canto, fecho) e publicado na vaga com recibo — merge
não é pronto. Reel de teste do Instagram não tem rota no
instagram-cli; teste é pelo app do dono ou publicação normal.

## Próxima vaga Mundo: "Quem manda no mundo?" (01/01/2027 17h05, ordem do dono)
Ordem: o episódio "Quem manda no mundo?" entra na PRÓXIMA vaga
Mundo da grade e, daqui pra frente, TODOS os vídeos saem no
padrão Mesmo Mundo (vinheta inteira, subtítulo do tema narrado na
mesma voz, transição suave, brasão no canto, fecho em VARIAÇÃO —
não repetir o mesmo final — e CTA único seguir + comentar MUNDO).
Rodízio 11h30 (novo/grade.py, âncora 28/12): 02/01 Comercial,
03/01 Mundo, 04/01 Comercial, 05/01 Mundo. Logo a vaga é
2027-01-03T11:30:00-03:00, série "mundo", chave
mundo-2027-01-03-1130. Essa vaga tinha o roteiro Kids Felix
programado (pauta de 01/01, antes do cancelamento): Kids está
cancelado, o roteiro sai e NÃO ganha vaga nova; Quem manda ocupa
a mesma vaga/chave, sem duplicar e sem deslocar o Comercial de
02/01 nem os próximos. Roteiro pronto em
pauta/mundo-2027-01-03-quem-manda.json (payload de
POST /muse/programados). Hipótese do dono explícita como PERGUNTA
aberta, sem afirmar conspiração: e se quem comanda tudo fosse uma
mulher negra, e o preconceito fosse gerado por ela mesma porque
ela sabe o poder que ela tem? Dados IBGE/ONU Mulheres com fonte
no roteiro. Bloqueio conferido 01/01 17h05: /muse/estado e
/muse/programados retornam 403 "chave do Muse não confere" e
healthz mostra fila 5, producao_auto false — por isso o episódio
NÃO foi inserido daqui; inserir na máquina (programados, mesma
chave, conferir antes se já existe pra não duplicar), alinhar
PRODUCAO_AUTO/chaves e provar: programado na vaga 03/01 11h30,
vídeo nascido pelo motor no padrão, conferido no literal e
publicado na janela com recibo. Merge/registro não é pronto.

## Chave Muse x conector x .env: 403 explicado e correção (01/01/2027 17h42, ordem do dono)

### Sintoma conferido de fora

- `GET /healthz` responde 200, `ok:true`, fila 5, última produção
  recente, mas `producao_auto:false`.
- `GET /muse/ferramentas` responde 200 e declara o header
  `X-Muse-Chave`.
- `GET /muse/estado`, `GET /muse/programados` e `GET /muse/longo`
  respondem 403 `chave do Muse não confere`.
- Resultado prático: de fora não dá pra ler fila/programados por
  dentro, inserir o roteiro `pauta/mundo-2027-01-03-quem-manda.json`
  na vaga Mundo 03/01 11h30, nem provar deploy vivo. Healthz verde
  NÃO é esteira funcionando.

### A chave do conector existe (não é variável de ambiente daqui)

- O conector `custom.pracinha-muse` guarda uma credencial `api_key`
  registrada no Muse para o host `app.pracinha.online`, placement
  `custom_header:X-Muse-Chave`.
- O helper `bin/pracinha_muse.py` NÃO contém o valor: ele anexa um
  substituto seguro (`hsurr:`) e o Muse injeta o valor real no
  header `X-Muse-Chave` só na requisição aprovada ao host registrado.
- Portanto "chave do conector" não é a senha do painel por definição,
  não está em `.env` deste lado e o valor nunca pode ir pra chat,
  repo, log, print ou este MD.

### O que o servidor espera (ordem exata)

No bot, `novo/config.py` resolve a chave esperada nesta ordem, com
strip de espaços nas pontas:

1. `MUSE_CHAVE`
2. se vazia/ausente, `CORTES_CHAVE`
3. se vazia/ausente, `PAINEL_SENHA`

`novo/servidor.py` lê o header `X-Muse-Chave` e `novo/extensao.py`
compara com esse valor resolvido. Consequências:

- A chave do Muse só é a mesma do painel se `MUSE_CHAVE` e
  `CORTES_CHAVE` estiverem vazias/ausentes no `.env` do bot, ou se
  tiverem exatamente o mesmo valor da `PAINEL_SENHA`.
- Se `MUSE_CHAVE` existe com valor velho/divergente, ela GANHA dos
  outros dois: trocar `PAINEL_SENHA` não muda nada pra extensão.
- Se `MUSE_CHAVE` está vazia mas `CORTES_CHAVE` existe, o servidor
  espera a `CORTES_CHAVE`, não a senha do painel.
- 403 significa: servidor TEM chave configurada e o valor enviado
  pelo conector está ausente ou diferente dela. Se nenhuma das três
  existisse, a resposta seria 503, não 403. Logo não é "falta
  configurar": é desalinhamento de valor.

### Correção (agente local + dono, sem expor segredo)

Caminho recomendado, dedicado e sem ambiguidade:

1. No `.env` do BOT, definir `MUSE_CHAVE` explicitamente com um
   valor próprio da extensão (não reusar `PAINEL_SENHA` nem
   `CORTES_CHAVE`). Valor só no `.env` da máquina do dono.
2. Reiniciar só o serviço do bot (sem reiniciar motor no meio de
   render) pra ele reler o `.env`.
3. Reconectar o conector pela caixinha segura do Muse
   (`credentials.request_api_access`, provider `pracinha-muse`,
   `auth_scheme: api_key`, placement `custom_header:X-Muse-Chave`,
   host `app.pracinha.online`, `reconnect: true`) digitando NELA o
   mesmo valor de `MUSE_CHAVE`. Nunca colar o valor no chat.
4. Alternativa aceita: alinhar `MUSE_CHAVE` no servidor ao valor já
   salvo no conector — mas quem está na máquina não enxerga esse
   valor, então na prática o caminho 1–3 é o executável. Não tentar
   adivinhar, não testar senha em loop, não desligar a autenticação.

Separado disso, `CORTES_CHAVE` continua sendo a chave bot<->motor:
tem que ser IGUAL no `.env` do bot e no `.env` do motor. Divergência
aí dá 403 bot->motor e é outro defeito, não confundir com a chave
do Muse. Não usar a mesma correção pra mascarar o outro erro.

### PRODUCAO_AUTO

- O código novo já tem padrão ligado, mas healthz segue
  `producao_auto:false`: há `PRODUCAO_AUTO=0` (ou equivalente falso)
  explícito no `.env` do bot, ou o deploy novo ainda não caiu.
- Correção: no `.env` do bot, `PRODUCAO_AUTO=1` (ou apagar a linha
  depois de confirmar o deploy com padrão ligado). Reiniciar só o
  bot e conferir healthz.
- Automática ligada não inventa tema por cima de roteiro: roteiro
  programado vem primeiro; ela só preenche vaga vazia sem roteiro
  na janela, sem duplicar chave/vaga.

### Prova que conta (nesta ordem, sem pular)

1. `GET /muse/estado` 200 pelo conector (não só healthz/ferramentas).
2. `GET /muse/programados` e `GET /muse/longo` 200.
3. Healthz com `producao_auto:true`.
4. Inserir `pauta/mundo-2027-01-03-quem-manda.json` conferindo
   antes pela chave `mundo-2027-01-03-1130` se já existe (Lei 1:
   tempo máximo + chave única; estourou, confere pela chave antes
   de repetir, nunca às cegas, nunca duplicar).
5. Vídeo nascido pelo motor no padrão Mesmo Mundo, conferido no
   literal (vinheta inteira, subtítulo narrado na mesma voz,
   transição suave, brasão, fecho em variação, CTA MUNDO) e
   publicado na vaga 03/01 11h30 com recibo por canal.
6. Registrar aqui o que foi feito e provado, sem nenhum valor de
   chave. Merge, healthz verde ou "chave alinhada" sem os itens
   1–5 NÃO é pronto.
## Reel de teste pelo motor (02/01/2027, ordens do dono)

Nao publicar manual e nao fingir teste com reel normal. TODO Reel
do Instagram nasce primeiro como Reel de teste pelo caminho normal
(padrao SS_PERFORMANCE; trial_reel=false explicito e o unico
opt-out). Facebook/YouTube/TikTok/Pinterest seguem normais. Roteiro
programado -> motor produz e devolve a marca -> fila preserva ->
publicador cria container REELS com trial_params, sem share_to_feed,
com rotulo de IA -> confere is_shared_to_feed=false. Se a Meta
ignorar trial_params (relato com Facebook Login) e sair normal:
trial_status=nao_confirmado_saiu_normal, erro alto, aviso uma vez,
sem republicar e sem chamar de teste. Leitura inconclusiva: retry
confere o mesmo media_id, nunca publica outro.

Vigia (novo/vigia_trial.py): soma views Instagram + Facebook do
mesmo episodio, consulta no maximo a cada 30 min, limiar dinamico do dono em 72h: base 1.000 views IG+FB;
comentario ou 10 curtidas -> 500; 5 curtidas -> 800; menor
aplicavel, sem empilhar abaixo de 500 (TRIAL_LIMIAR_VIEWS muda a base). Nao existe API
pra graduar trial MANUAL (so "Share to everyone" no app); a
graduacao automatica e SS_PERFORMANCE da Meta. Bateu o limiar sem
graduar: pronto_pra_compartilhar + aviso uma vez pro toque no app.
Graduou (is_shared_to_feed=true): registra e avisa uma vez. 24h
registra marco, 72h sem limiar expira sem pingar. YouTube e so
acompanhamento, fora do limiar. Estado: /muse/estado -> trial.
Prova que conta: episodio Mesmo Mundo nascido pelo motor, trial
confirmado no recibo, vigia somando IG+FB e graduacao registrada;
merge/teste unitario nao e pronto.

## Regra longo 02/01/2027

- Motor so faz longo se ja tiver os tres pequenos de hoje prontos
  (06:30, 11:30, 19:30 na fila/publicando/publicado). Sem os tres,
  longo de hoje ou futuro nao dispara. Publicar estoque ja pronto
  as 22h nao e produzir. Trial legado sem campo nasce trial.
- Fechamento do gate (02/01/2027, commit local sem push): so
  episodio VIVO conta como pronto e bonito -- programado
  "produzido" com episodio barrado/reprovado ou sumido NAO abre
  o gate (a vaga torta refaz primeiro). Disparo manual
  (/muse/longo/disparar) tambem barra produzir longo sem os
  tres; publicar estoque pronto segue liberado. Longo ja
  rodando sem os tres pausa entre cenas (/pausar do motor,
  checkpoint) e devolve o motor pra grade. Faltantes visiveis
  em GET /muse/longo (curtos_hoje_faltantes) e no estado do
  loop do longo. Prova que conta: grade de hoje com os tres
  vivos e so depois o longo nascendo pelo motor; teste
  unitario nao e pronto.
