# Pracinha

Atendimento automático das DMs do Instagram (`@el_john_john04`) e da página do Facebook,
com venda do "Método Pracinha — manual analítico" por Mercado Pago.

## O que faz

- Responde DM e comentário (texto, imagem, áudio não), com resposta humana e fallback.
- Qualifica a conversa: detecta intenção de compra, manda a capa, o botão de pagamento e o link.
- Entrega o PDF depois do pagamento (anexo no direct ou link assinado com validade de 24h).
- Fila de lembretes: follow-up de 60 min e Pix parado de 40 min (cancela quando a pessoa paga).
- Pede o WhatsApp para o Dr. John retornar e guarda o lead.
- Painel do dono em `/painel`: funil, conversas, raio-x, laboratório, pausar bot e responder na mão.

## Como rodar

```bash
pip install -r requirements.txt
uvicorn app:app --reload
```

Variáveis obrigatórias: `META_VERIFY_TOKEN`, `IG_ID`, `IG_ACCESS_TOKEN`, `APP_SECRET`,
`PUBLIC_URL`, `SUPABASE_URL`, `SUPABASE_KEY`, `MP_ACCESS_TOKEN`, `MP_WEBHOOK_SECRET`,
`KIT_PRECO_VALOR`. Opcionais: `PAINEL_SENHA`, `ALERTA_WEBHOOK`, `DATA_DIR`, `DRY_RUN`,
`OFFER_AUDITORIA_PRECO`.

## Aviso quando o bot falha

Quando um envio é recusado, a fila de lembretes trava ou uma rota estoura, o bot manda uma
mensagem no WhatsApp do dono com o tipo do erro. O número fica em `ALERTA_WHATSAPP`
(padrão `554899880030`, o número que o CallMeBot ativou) e precisa de um canal configurado:

- **CallMeBot** (grátis, 2 minutos): mande `I allow callmebot to send me messages` para
  `+34 644 66 32 62` no WhatsApp, receba a chave e coloque em `CALLMEBOT_KEY`.
- **WhatsApp Cloud API**: `WA_PHONE_ID` + `WA_TOKEN`.
- **Sem WhatsApp**: `ALERTA_WEBHOOK` (Discord, Slack, Telegram) recebe o mesmo texto.

O mesmo aviso não repete por 5 minutos, para não virar enxurrada quando a Meta cai.

## Limites conhecidos

- Roda em **uma instância só**: dedup de mensagem, histórico curto, limite de ritmo e mute
  ficam em memória. O estado do WhatsApp e a fila de lembretes vão para arquivo.
- Áudio não é transcrito: o modelo usado só entende texto.
- O arquivo de estado vive no disco do Render, que é recriado a cada deploy.

## Testes

```bash
python -m pytest tests -q
```

Nenhum teste fala com Supabase, Mercado Pago ou modelo de verdade (`tests/conftest.py`).

## Documentos

- `docs/APP_REVIEW.md` — SQL do banco, permissões da Meta, roteiro do vídeo de revisão.
- `AGENTS.md` — convenções para quem for mexer no código.
