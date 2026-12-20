# Pracinha — venda, instalação e mês pronto

## O que é
Robô de automatização, ferramenta complementar do Muse. O código roda na
máquina do cliente: baixa, organiza, corta, narra, publica e responde
comentário. O Muse só comanda e roteiriza — por isso o limite dura a semana
inteira (renova toda semana). Outras ferramentas são mensalidade; aqui o
cliente compra o código uma vez. Preço: hipótese R$ 697–997, decisão do dono.

## Passo a passo da venda (falar assim no chat)
1. "Manda direct aqui e adquire o código. Você não faz nada: o próprio
   Muse instala por você."
2. Cliente abre o Muse dele e loga a conta do GitHub dele.
3. Pagou → libera o código: dono adiciona o GitHub do cliente como
   colaborador/leitor dos repositórios privados `pracinha` e
   `pracinha-cortes` (ou transfere cópia pro GitHub dele). Sem pagamento,
   sem acesso — repositório privado é a fechadura. Chave única por cliente:
   conferiu pagamento pela chave, libera uma vez, nunca duplicar.
4. Cliente fala pro Muse dele: "baixa o Pracinha do meu GitHub, lê o
   TREINAMENTO-IA.md e o MANUAL-ADOCAO.md e instala pra mim".
5. O Muse dele instala, gera as chaves do próprio cliente (dono nunca vê),
   liga a grade e produz o primeiro ciclo conferido.

## Ferramentas que a instalação precisa (cliente só baixa)
- Muse (comanda, roteiriza, orquestra — gasta pouco token)
- GitHub do cliente (código mora lá; é assim que o Muse dele enxerga)
- Agente local no computador do cliente (o "David": executa ordens na
  máquina — baixar, cortar, renderizar; ordens dele estão no
  TREINAMENTO-IA.md e no ALINHAMENTO.md)
- Docker (sobe bot + motor + vigia de uma vez)
- Supabase do cliente (cofre: fila, vídeos prontos, diário)
- Meta/Instagram/Facebook do cliente (publica e responde comentário)
- Túnel (cloudflared) só se quiser painel/webhook de fora

## Código só no ar quando produz
Produção é em lote: um dia com o computador ligado baixa e produz a semana
ou o mês inteiro (7 séries × 7 vídeos/dia = 210/mês). Produzido e agendado,
o computador pode desligar — quem publica no horário é o agendamento.
Ligar de novo só pra produzir o próximo lote e conferir comentários.
Limite honesto: hoje a fila tem ~13 prontos (≈2 dias) e o estoque-alvo é 25;
mês inteiro exige subir o estoque, roteiros de reserva por série (hoje 1–6
por série) e espaço no cofre. Não prometer mês pronto antes de provar.

## Séries e propaganda (grade fixa)
07 Brasil · 09 Personagens · 12 Guerra · 15 Comercial (propaganda: código +
vitrine Shopee/link do cliente) · 18 Memes · 20 Leis da Programação ·
21 Voz das Máquinas. Comercial vende o próprio peixe (adotar um Pracinha)
e o link que o cliente quiser.

## Personagem vivo
Olhos lâmina azuis, sorriso crescente, Cruzeiro do Sul, chuva de código.
Nos vídeos ele se mexe: boca abre com a voz, olho pisca, corpo balança,
chuva cai e abre carreiro. Nada de retrato parado.
