# Lista de espera / adoção — alinhamento com o PDF (handoff)

O fluxo de inscrição + beta pago já existe (`inscricao.py`,
`assunto.py`, `app.py`). O PDF novo (já no Supabase) anuncia o funil
com duas palavras-gatilho que o bot ainda não reconhece.

## O que o livro promete (Cap. Fecho)

Quem chamar o Pracinha no direct e escrever **"adotar"** ou
**"prova viva"** deve abrir o fluxo de adoção antecipada:

- nome → e-mail → chave de pagamento (beta, uma vez só, sem mensalidade)
- aprovado → entra na fila de quem recebe o código a partir de
  **4 de maio de 2027** (código + manual de instalação + guia)

## O que falta no código

1. **Gatilhos novos** em `inscricao.PALAVRAS` (ou equivalente):
   `"adotar"`, `"adoção"`, `"adocao"`, `"prova viva"`.
   "prova viva" é a palavra-senha do livro — só a acha quem leu até o
   fim. **Não publicar em post/legenda/story.**
2. Ao abrir por esses gatilhos, o fluxo deve ser o do beta
   (`guardar_passo(sender, "nome")` → `pedir_nome()` → e-mail →
   `criar_link_inscricao`), igual ao que `serie:` já faz.
3. **Renomear "manual" → "Método Pracinha"** nos textos ao cliente
   (lista completa no histórico deste arquivo / spec anterior):
   botões "Comprar o manual"/"Ver o manual", `comercial.py`,
   `arco.py`, mensagem de entrega, `filename=` do PDF
   (`metodo-pracinha.pdf`), cartão do painel "MÉTODO PRACINHA".
   Manter "manual" como gatilho em `palavras.py` para quem já conhece
   o nome antigo.

## Decisões já tomadas (não regredir)

- **Sem palavra-senha obrigatória**: a fila é aberta — o beta pago
  (R$19,99) é o filtro. "prova viva" entra como gatilho EXTRA para
  leitores do livro, não como porteiro.
- **Pago desde já**: a inscrição/beta cobra antecipado; o código só
  é liberado a partir de 4 de maio de 2027, na ordem da fila.
- O livro diz "preço de beta, menos que o de lançamento" — o valor
  exato o bot informa (`preco_inscricao`/`preco_cheio`).

## Flags

- `video-auditoria.mp4` está commitado no git — binário no repo.
  Mover para Supabase/docs e tirar do histórico se der.
- Repo está **privado** — manter assim (o código é o produto).
