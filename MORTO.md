# Código morto: o mapa e a ordem de remoção

Levantado por análise de alcance a partir do entry point real
(`python -m novo servidor`, o `CMD` do Dockerfile). Módulo que não é
alcançado e que nenhum teste importa está listado como morto.

## Já removido

| Arquivo | Linhas | Por quê |
|---|---|---|
| `app.py` e a geração FastAPI inteira (`publicacao`, `mascote`, `guarda`, `comentarios`, `capas`, `relatorio`, `top`) | ~4.100 | servidor antigo; o ar é `novo/servidor.py` |
| `_fix3/4/5.py`, `_gerar_docx.py` | ~200 | scripts de remendo de sessões antigas |
| `roteirista.py` | 212 | substituído por `novo/roteiros.py`; só o teste dele usava |
| `pauta.py` | 25 | só `painel.operacao()` lia, via `__import__`; função sem chamador em produção |
| `plano_do_ano.py` | 249 | script anual de rodar à mão; vive no histórico do git se precisar |
| `novo/demo_tiktok.py` | 46 | "postar TikTok na hora" perdeu o comando que o chamava; só o teste cobria |

## O que NÃO é morto (não apagar)

- `telegram.py`, `alerta.py`, `zap.py`, `entrada.py`, `painel.py` (raiz),
  `caixas.py`, `estoque.py`: parecem geração antiga, mas são a espinha
  do aviso ao dono — `novo/loja.py -> alerta -> telegram -> zap`. O que
  morreu foi o menu de comando, não a notificação.
- `configurar.py`: ferramenta de linha de comando documentada no
  AGENTS.md (`python configurar.py <url>`).
- `painel.operacao()` (raiz): hoje só testes chamam; candidata a sair
  inteira numa próxima faxina, junto com o maquinário `partes` dela.

## Regra

Antes de apagar qualquer módulo: grep de `import <nome>` em todo o
repo **e** `__import__("<nome>")` — import dinâmico não aparece no
grafo estático (foi o que manteve `pauta.py` escondida até a faxina).
