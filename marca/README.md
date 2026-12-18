# Pracinha — personagem oficial da marca

Este é o personagem fixo do Pracinha. Ele é o mesmo em todos os sites, vídeos,
painéis e peças: não redesenhar do zero, não trocar as proporções, não trocar
as cores. Varia só o estado (calmo, atento, tenso, fervendo) e a pose.

## Arquivos

- `pracinha.svg` — vetor mestre. É a fonte da verdade do desenho; qualquer
  tamanho sai dele sem perder qualidade.
- `pracinha-3d.html` — o mesmo personagem em 3D, desenhado por código
  (canvas, sem biblioteca externa). Serve de referência de volume e pode ser
  embutido em qualquer página.
- `MANIFESTO.sha256` — impressão digital dos arquivos, para provar qual é a
  versão oficial e quando ela existia.

## Assinatura visual (o que não muda)

1. Cabeça-monitor retangular de cantos arredondados, visor escuro.
2. Capacete de pracinha por cima, com aba reta e antena fina; a ponta da
   antena é magenta.
3. Dois olhos em onda verde-neon, com pupila branca pequena.
4. Boca em onda de áudio ciano.
5. Cicatriz-glitch magenta no canto direito do visor.
6. Paleta: fundo quase preto `#03070a`, verde `#2bff9e`, ciano `#22d3ee`,
   magenta `#ff2d95`, amarelo de alerta `#ffcc66`.

## Estados

A cor dos olhos e da boca muda com o estado do sistema, como já faz
`mascote.py`: calmo verde, atento amarelo, tenso laranja, fervendo vermelho.
O desenho continua o mesmo; só a luz muda.

## Registro como patrimônio

Duas frentes diferentes, que se complementam:

- **Marca (INPI):** o desenho como marca figurativa ou mista (desenho + nome
  "Pracinha") protege o personagem como sinal da marca, nas classes dos
  serviços que você presta. É o registro que impede outro de usar a mesma cara
  comercialmente.
- **Direito autoral:** o desenho nasce protegido como obra; guardar os
  arquivos-fonte, o manifesto com hash e o histórico de commits ajuda a provar
  autoria e data.
- **Programa de computador (INPI):** o código da infraestrutura (bot, motor,
  painel) pode ser registrado como programa de computador; o registro guarda
  um resumo criptográfico do código-fonte, sem publicar o código.

Isto é orientação geral, não parecer jurídico: antes de protocolar, vale
conferir classes e anterioridade com um agente de marcas ou advogado.
