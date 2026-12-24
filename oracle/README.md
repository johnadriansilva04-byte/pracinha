# Vigia do Oracle: cria a VM sozinho até a capacidade aparecer

O A1.Flex do free tier vive sem capacidade. Este container fica tentando
da sua máquina, sem chat aberto, e te avisa no Telegram quando consegue —
com o IP e o comando de SSH.

Ele tenta **cada domínio de disponibilidade em rodízio** (a capacidade é
por AD, não por conta), espera 45s + até 30s de sorteio entre as voltas e
manda um "ainda tentando" a cada 40 tentativas.

Para na hora e avisa se a **chave** estiver errada ou se o **limite do
free tier** já foi usado — insistir nesses dois casos só queima chamada.

## 1. Pegar as chaves no console da Oracle

1. Entre em `cloud.oracle.com` → canto direito → **My profile**.
2. **API keys** → **Add API key** → **Generate API key pair** → **Download private key**.
3. Antes de fechar, copie o bloco de texto que aparece (**Configuration file preview**).
4. Salve assim nesta pasta:

```
oracle/chaves/config             <- o texto copiado (com [DEFAULT] no topo)
oracle/chaves/oci_api_key.pem    <- o arquivo .pem baixado
oracle/chaves/ssh.pub            <- sua chave pública SSH (ssh-keygen -t ed25519)
```

O `config` precisa de uma linha `key_file=/root/.oci/oci_api_key.pem`
(é o caminho **de dentro do container**, não o do Windows).

> A pasta `oracle/chaves/` está no `.gitignore`. Chave privada nunca entra no git.

## 2. Preencher o `.env` do bot

No `../.env` (o mesmo do bot):

```
OCI_COMPARTMENT_ID=ocid1.compartment.oc1..xxxx
OCI_SUBREDE_ID=ocid1.subnet.oc1..xxxx
```

Os dois saem do console: **Compute → Instances → Create instance**, escolha
a imagem e a VCN; o OCID do compartment aparece em **Identity → Compartments**
e o da sub-rede em **Networking → VCN → Subnets** (use a **public subnet**).

O resto é opcional (`OCI_OCPUS`, `OCI_MEMORIA_GB`, `OCI_INTERVALO`...),
veja `.env.example`.

## 3. Testar antes de deixar rodando

```bash
cd ~/pracinha
docker compose -f oracle/docker-compose.yml run --rm oracle python vm.py --teste
```

Isso manda uma mensagem de teste no seu Telegram e mostra os ADs, a imagem
que ele vai usar e se já existe uma VM com esse nome. **Não cria nada.**

## 4. Deixar tentando

```bash
docker compose -f oracle/docker-compose.yml up -d --build
docker compose -f oracle/docker-compose.yml logs -f
```

Quando criar, o container **sai sozinho** (`restart: "no"`) e você recebe
no celular:

```
✅ VM criada no Oracle
🖥 pracinha-vm
🏢 AD-2
🌐 IP: 129.x.x.x
ssh ubuntu@129.x.x.x
```

## Dicas que aumentam a chance

- **O teto hoje é 2 OCPU / 12 GB** (1.500 OCPU-hora e 9.000 GB-hora por mês).
  O 4 OCPU / 24 GB que circula na internet é o limite antigo: pedir isso só
  devolve `LimitExceeded`. Se a fila estiver dura, peça 1 OCPU / 6 GB e
  cresça depois — a capacidade entra mais fácil no tamanho pequeno.
- **Deixe o PC ligado**: o container mora no Docker Desktop/WSL2. Se o
  Windows dormir, ele dorme junto.
- **Uma VM só**: se já existir uma com o mesmo `OCI_NOME`, ele não cria
  outra — avisa e sai.

## O que ele não faz

- Não instala nada na VM criada (Docker, bot, túnel). Isso é o próximo passo,
  com `ssh ubuntu@<ip>`.
- Não apaga nem altera instância existente.
