# Leis da Programação

> Livro de John Adrian da Silva do Rosário.
>
> Cada lei aqui nasceu de um erro real, descoberto na prática. Erro
> banal, episódio isolado e problema só de uma máquina **não entram**:
> só entra a lição generalizada, a regra que vale para qualquer sistema.
> O episódio, quando aparece, é só exemplo curto dentro da lei.
>
> Lei nova só entra quando o erro ensina algo universal. Reler antes de
> mexer em qualquer coisa: erro que não vira lei é erro que volta.

---

## Lei 1 — Toda requisição tem tempo máximo e chave única

**Enunciado:** tudo que depende de rede ou de tempo precisa de teto.
Requisição sem tempo máximo não é requisição: é uma espera que pode
nunca acabar. Estourou o teto, pula para a próxima e registra o erro
alto, no log e no painel. Nunca em silêncio.

**Complemento (19/12/2026):** timeout não prova que a ação falhou — o
trabalho pode ter terminado e só a resposta se perdido. Por isso toda
ação que não pode acontecer duas vezes carrega uma chave única e
estável: estourou o tempo, confere pela chave se já fez antes de
tentar de novo. Nunca repetir às cegas.

**Por que quebra sem ela:** quem espera sem limite segura tudo que está
atrás. Uma fonte lenta não gera erro, gera silêncio — e o sistema
inteiro morre calado, parecendo que só está "demorando". Metade das
travas já vistas nasceu da mesma mãe: alguém esqueceu o teto.

**Como aplicar:**

- Toda chamada de rede, serviço de terceiro, subprocesso e espera tem
  timeout explícito, com folga curta sobre o tempo normal (segundos,
  não minutos de esperança).
- Estourou: erro visível e próximo candidato, próxima fonte, próxima
  tentativa. Não fica perguntando para quem já morreu.
- Trava e estado de "em andamento" também têm teto e expiram sozinhos.
- Chave única estável por episódio/trabalho, a mesma em toda
  retentativa e depois de reiniciar; recibo gravado na hora em que a
  ação sai, para a retentativa conferir em vez de duplicar.
- Diante de código novo fazendo rede ou esperando, a primeira pergunta
  é: "onde está o tempo máximo disso?"

## Lei 2 — Orçamento é por etapa, não só por tentativa

**Enunciado:** não basta cada tentativa ter teto; a etapa inteira tem
orçamento de tempo, dividido entre as tentativas.

**Por que quebra sem ela:** dez tentativas "rápidas" em sequência somam
uma etapa lenta que estoura o limite de quem espera do outro lado. Cada
parte parecia certa; o todo quebrou.

**Como aplicar:** defina o orçamento da etapa e do trabalho inteiro;
reparta entre os candidatos; acabou o orçamento, segue com o que tem
ou falha alto — nunca consome o tempo da etapa seguinte.

## Lei 3 — Trabalho repetido tem uma trava só, e ela expira

**Enunciado:** trabalho periódico ou concorrente sobre o mesmo estado
tem uma única trava de "um por vez", e essa trava tem expiração.

**Por que quebra sem ela:** sem trava, duas execuções pisam no mesmo
estado e se sabotam. Com trava sem expiração, um processo morto deixa
"produção em curso" eterna sem produção nenhuma — e até o conserto
fica esperando uma condição que nunca muda.

**Como aplicar:** uma trava por recurso; estado de "em andamento" com
heartbeat ou prazo; passou do prazo, a trava cai e o próximo ciclo
retoma. Quem vigia também precisa de vigia.

## Lei 4 — Dentro de async, rede não bloqueia o loop

**Enunciado:** em código assíncrono, chamada de rede é `await` ou roda
fora do loop. Chamada síncrona de rede dentro do loop é bomba-relógio.

**Por que quebra sem ela:** rede lenta congela o loop inteiro por
minutos: o serviço parece caído, o healthcheck morre, o watchdog
reinicia, e o ciclo recomeça congelando de novo. É a falsa queda.

**Como aplicar:** nenhuma chamada bloqueante no loop; leitura repetida
do mesmo estado se faz uma vez só, fora do caminho quente; trabalho
pesado vai para thread ou processo separado, com teto (Lei 1).

## Lei 5 — Valide o conteúdo antes de usar

**Enunciado:** arquivo e resposta só entram no sistema depois de
provarem que são o que dizem ser: status certo, tipo certo, tamanho e
assinatura compatíveis.

**Por que quebra sem ela:** página de erro salva como imagem, resposta
vazia tratada como sucesso — o sistema gasta minutos processando lixo
e o erro aparece longe da causa.

**Como aplicar:** confira status, tipo e bytes antes de gravar ou
processar; conteúdo inválido é descartado na porta, com erro alto, e o
fluxo tenta a próxima fonte.

## Lei 6 — Cache guarda acerto, não fracasso

**Enunciado:** só sucesso entra no cache. Falha guardada como se fosse
resposta envenena o processo inteiro.

**Por que quebra sem ela:** uma fonte que falhou uma vez passa a
"responder" falha para sempre, sem nova tentativa, até alguém
reiniciar na mão.

**Como aplicar:** cacheie resultado válido; falha tem, no máximo,
espera curta antes de tentar de novo — nunca vira verdade permanente.

## Lei 7 — Resposta negativa também é resposta

**Enunciado:** "não conheço", "não existe", "não deu" são respostas
finais. Quem recebe uma delas falha na hora e recomeça limpo; não fica
perguntando a mesma coisa esperando outra resposta.

**Por que quebra sem ela:** consultar um trabalho que já não existe,
por minutos, queima o tempo de quem espera e esconde o erro real: o
outro lado reiniciou e perdeu o estado.

**Como aplicar:** erro terminal encerra a espera e dispara nova
tentativa do zero; trabalho assíncrono guarda estado recuperável para
o resultado não nascer órfão — produzido, pago e descartado.

## Lei 8 — Entrada garantida antes de processo caro

**Enunciado:** processo nenhum corrige entrada vazia ou pobre. Antes
de gastar render, modelo ou rede, garanta matéria suficiente e
verifique se a peça que gera a entrada ainda existe.

**Por que quebra sem ela:** roteiro curto gera vídeo curto, o checker
reprova certo, e o ciclo recomeça do zero gastando tudo de novo. Pior:
quando a peça geradora some num refactor, o sistema "funciona" em modo
reserva e não produz nada, sem erro alto.

**Como aplicar:** entrada vem de fonte garantida (acervo, dossiê,
dados), modelo ajuda mas não é a única fonte; valide a entrada antes
do processo caro; dependência que sumiu falha alto, não cai em reserva
silenciosa.

## Lei 9 — Fonte certa primeiro, busca aberta é plano B

**Enunciado:** para tema definido, a fonte curada e conhecida vem
antes da busca aberta. Busca aberta só entra quando a curada não
rende, e com teto (Lei 1).

**Por que quebra sem ela:** busca aberta aceita qualquer coisa com nota
mínima e entrega material fora do tema — o sistema produz, mas produz
errado, e ninguém percebe até ver o resultado.

**Como aplicar:** ordem de fontes da mais confiável para a menos;
critério de casamento com o tema antes de aceitar; material fora do
tema é rejeitado, não aproveitado "porque já baixou".

## Lei 10 — Dependência cheia ou caída não para tudo

**Enunciado:** quando uma dependência externa lota, cai ou recusa, o
sistema tem plano de desobstrução ou degrada com aviso. "Para tudo"
não é plano.

**Por que quebra sem ela:** armazenamento cheio, cota estourada ou
serviço fora do ar viram paralisia total, mesmo com todo o resto são.

**Como aplicar:** limpe o que é descartável antes de travar; reduza o
ritmo ou a qualidade com registro alto; retome sozinho quando a
dependência voltar.

## Lei 11 — Automatismo novo caça o velho

**Enunciado:** ao criar uma automação, procure a antiga que faz a mesma
coisa e desligue. Dois automatismos sobre o mesmo recurso se sabotam.

**Por que quebra sem ela:** o vigia velho reinicia o que o novo acabou
de subir, a tarefa antiga desfaz o conserto novo — e o erro parece
fantasma, porque ninguém lembra que o velho existe.

**Como aplicar:** inventário do que já roda sozinho antes de ligar o
novo; um dono por função; automação em máquina do usuário roda em
silêncio, sem janela aparecendo.

## Lei 12 — O ambiente é parte do sistema

**Enunciado:** máquina que roda produção não dorme, não disputa recurso
com lixo e tem fôlego para o trabalho. Ambiente não auditado é defeito
do sistema, não azar.

**Por que quebra sem ela:** suspensão do sistema operacional congela
tudo junto; memória no limite trava a engine inteira; aplicativo
residente rouba RAM e banda no boot. O código estava certo e mesmo
assim nada andava.

**Como aplicar:** auditar suspensão, inicialização e consumo antes de
culpar o código; limite de recurso por serviço; conferir o ambiente
depois de qualquer atualização grande.

## Lei 13 — Diagnóstico por elos, não por chute

**Enunciado:** quando algo "cai", teste cada elo da corrente antes de
reiniciar tudo ou culpar um culpado favorito.

**Por que quebra sem ela:** o site fora do ar pode ser o túnel, não o
serviço; o antivírus pode não ser o vilão. Reiniciar tudo apaga a
evidência e o erro volta sem nome.

**Como aplicar:** prove onde a corrente quebra (serviço, túnel, DNS,
dependência), com log e medição; hipótese é marcada como hipótese até
a evidência decidir; causa só depois de conferir.

---

## Como uma lei entra neste livro

1. O erro aconteceu de verdade e foi descoberto na prática.
2. A lição foi generalizada: vale para qualquer sistema, não só para
   este episódio, esta máquina ou este dia.
3. A lei é escrita com enunciado, por que quebra sem ela e como
   aplicar. O episódio entra, no máximo, como exemplo curto.

Erro que não passa nesse filtro não entra. Este livro não é diário de
ocorrências: é o conjunto de regras universais que o autor aprendeu
apanhando — para não apanhar duas vezes do mesmo jeito.
