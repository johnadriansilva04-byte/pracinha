# Registro do software no INPI

O que o INPI registra é o **programa**, não a ideia: o código que roda o Pracinha.
O código não vai para o INPI. Vai o **resumo hash** (a impressão digital do arquivo),
e o arquivo fica com você.

Base legal: Lei 9.609/98 (software) e Lei 9.610/98 (direito autoral).
Vale 50 anos e vale nos 176 países da Convenção de Berna.

## Antes de começar

- [ ] e-CPF ou e-CNPJ (certificado digital ICP-Brasil, o token ou a nuvem).
      Assinatura Gov.br **não** é aceita pelo sistema do INPI.
- [ ] Conta no gov.br com o certificado cadastrado.
- [ ] Decidir o titular: pessoa física (John Adrian da Silva do Rosário) ou
      pessoa jurídica, se o CNPJ já existe. Titular errado dá trabalho para corrigir.

## Passo a passo

1. **Gerar o arquivo do código e o hash**

   ```bash
   python3 registro/preparar_registro.py
   ```

   Ele cria `registro/fonte_<versao>.txt` (o código inteiro, com o nome de cada
   módulo) e anota data, commit e SHA-512 em `registro/hashes.tsv`.

2. **Pagar a GRU.** No site do INPI, serviço "Programa de Computador", gerar a
   guia (GRU) e pagar. Guarde o comprovante: o número da GRU é pedido no sistema.

3. **Baixar a Declaração de Veracidade (DV)** no próprio sistema da GRU,
   preencher, assinar digitalmente (e-CPF) e guardar em PDF.

4. **Preencher o e-Software** com:
   - título do programa: `Pracinha`;
   - linguagem: `Python`;
   - campo de criação: a data do primeiro commit do repositório;
   - **resumo hash**: o `sha512` que o script imprimiu (ou o sha256, o sistema
     aceita os dois algoritmos);
   - a DV assinada;
   - procuração assinada, só se alguém fizer por você.

5. **Acompanhar a RPI.** A Revista da Propriedade Industrial sai toda terça.
   A publicação do registro costuma sair em até 10 dias depois do pagamento
   confirmado. Dá para cadastrar o número em "Meus Pedidos" e receber e-mail.

6. **Baixar o certificado** de registro e guardar junto com o `hashes.tsv`.

## O que isso prova e o que não prova

Prova: quem é o autor, quem é o titular e a partir de quando o programa existia
naquela forma exata. Serve em disputa de autoria, em contrato e em cobrança de
cópia do código.

Não prova: que a **ideia** do método é sua com exclusividade. Método de pesquisa
não é patenteável no Brasil. Para exclusividade sobre o método o caminho seria
patente de invenção implementada por computador — caro, demorado e exige novidade
e atividade inventiva. O que já está garantido:

- **marca** "Método Pracinha" no INPI: impede outro de usar o nome;
- **registro de software**: impede outro de copiar o código;
- **conteúdo datado todo dia**: mostra a pesquisa em andamento, com data.

## Prova que já existe no repositório

- histórico do git com data e hora de cada commit (`git log --format='%h %ad %s'`);
- `registro/hashes.tsv` com o hash de cada versão;
- os posts publicados, com data, no arquivo de publicados.
