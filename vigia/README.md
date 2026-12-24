# Vigia do Pracinha (Cloudflare Worker)

O painel roda no seu PC. Se o PC dorme, o túnel cai e **ninguém avisa**.
Este Worker mora fora de casa: bate em `https://app.pracinha.online/healthz`
a cada 5 minutos e manda **Telegram** quando o serviço cai e quando volta.

Por que Worker e não alarme da Oracle: o alarme da Oracle só entrega em
e-mail, Slack, PagerDuty ou webhook HTTPS. O Worker é o webhook grátis que
está sempre de pé — e continua valendo depois que a VM existir.

- Uma falha isolada não vira mensagem: só avisa na **2ª falha seguida**
  (ajuste em `FALHAS`).
- Não repete o alerta enquanto continua fora.
- Quando volta, manda "🟢 Voltou" com a hora em que caiu.

## Deploy pelo painel da Cloudflare (sem instalar nada)

1. **Workers & Pages → Create → Worker** → nome `pracinha-vigia` → Deploy.
2. **Edit code** → apague o exemplo → cole o `worker.js` inteiro → Deploy.
3. **Settings → Variables and Secrets**, adicione:
   - `ALVOS` = `["https://app.pracinha.online/healthz"]` (texto)
   - `FALHAS` = `2` (texto)
   - `TELEGRAM_TOKEN` = o mesmo do `.env` (secret)
   - `TELEGRAM_CHAT` = o mesmo valor de `TELEGRAM_DONO` (secret)
   - `SEGREDO` = uma senha qualquer, só para o teste (secret)
4. **Storage & Databases → KV → Create namespace** `pracinha-vigia-estado`.
   Volte no Worker → **Settings → Bindings → Add → KV namespace**,
   nome da variável: `ESTADO`.
5. **Settings → Triggers → Cron Triggers** → `*/5 * * * *`.
6. Teste: abra `https://pracinha-vigia.SEU-SUBDOMINIO.workers.dev/teste?k=SEGREDO`.
   Se chegar mensagem no celular, está ligado.

## Deploy por linha de comando

```bash
npm i -g wrangler
wrangler login
wrangler kv namespace create ESTADO     # cole o id em wrangler.toml
wrangler secret put TELEGRAM_TOKEN
wrangler secret put TELEGRAM_CHAT
wrangler secret put SEGREDO
wrangler deploy
```

## Teste de verdade (o que importa)

1. Deixe o bot rodando e espere 10 minutos: não deve chegar nada.
2. Pare o bot: `docker compose stop bot`
3. Em até 10 minutos chega **🔴 Caiu**.
4. Suba de novo: `docker compose start bot`
5. Em até 5 minutos chega **🟢 Voltou**.

## Detalhes que mordem

- **Cloudflare Access**: se o painel estiver protegido por Access, o
  `/healthz` responde 302 e o vigia vai gritar à toa. Crie uma regra de
  bypass para `/healthz` ou use `ALVOS` apontando para uma URL pública.
- **Túnel**: o Worker checa o endereço público, então ele também pega
  túnel caído, DNS errado e container parado — que é o que interessa.
- **Limite grátis**: 288 checagens/dia. O free tier dá 100 mil leituras
  e 1.000 escritas por dia no KV. Folgado.
- **Alarme da Oracle (opcional)**: o endpoint `POST /oci` recebe o
  webhook de Notifications e repassa para o Telegram. Serve para quando
  você criar monitores na Oracle; não é necessário agora.

## Testes

```bash
cd vigia && node --test
```
