# Código morto: o mapa e a ordem de remoção

Levantado por análise de alcance a partir do entry point real
(`python -m novo servidor`, o `CMD` do Dockerfile). Módulo que não é
alcançado e que nenhum teste importa está listado como morto.

## Já removido

| Arquivo | Linhas | Por quê |
|---|---|---|
| `_fix3.py`, `_fix4.py`, `_fix5.py` | 51 | scripts de remendo de uma sessão antiga |
| `_gerar_docx.py` | 144 | gerador avulso, zero referências |

## A geração antiga (a cirurgia que falta)

`app.py` é o FastAPI da primeira geração. O sistema no ar é
`novo/servidor.py` (`python -m novo servidor`), e nada importa `app.py`
fora dos testes. Estes módulos só vivem por causa dele:

| Arquivo | Linhas |
|---|---|
| `app.py` | 3.241 |
| `publicacao.py` | 172 |
| `mascote.py` | 169 |
| `guarda.py` | 107 |
| `comentarios.py` | 92 |
| `capas.py` | 75 |
| `relatorio.py` | 37 |
| `top.py` | 151 |

A cadeia, medida:

    novo/loja.py -> alerta -> telegram.enviar          (VIVO: aviso ao dono)
    telegram -> zap                                    (import vivo)
    telegram.tratar_mensagem -> zap.tratar              (MORTO: menu do WhatsApp)
    app.py -> telegram.tratar_mensagem                  (MORTO)

Ou seja: `telegram.py` precisa ficar, porque é por ele que o aviso
chega no dono. O que morreu foi o **menu de comando** — `tratar_mensagem`,
`_conversa_de_usuario`, `zap.tratar`, `zap.receber_video`, `zap.receber_foto`.
Esse menu é o canal do WhatsApp, que o dono aposentou quando passou a
produzir pelo painel e pela extensão do Muse.

Para remover, nesta ordem:

1. `tests/conftest.py` tem **quatro** fixtures `autouse` que importam
   `app` (`cliente_http_limpo`, `arquivo_de_estado_temporario`,
   `webhook_assinado`, `estado_do_app_limpo`). Saem junto.
2. `tests/test_app.py` e os testes que só cobrem a geração antiga saem.
3. `AGENTS.md` cita `uvicorn app:app --reload` como forma de rodar —
   precisa ser corrigido **antes** de apagar, senão o dono perde o
   comando que ele conhece.
4. `publicacao.py` só é usado por `app.py` e por dois testes; sai no
   mesmo lote.
5. Em `telegram.py`, ficam só `enviar`, `token`, `eh_admin` e
   `configurar`. Em `zap.py`, sobra pouco ou nada: o menu inteiro sai.

Não feito ainda porque mexe no `conftest` de toda a suíte e porque o
`AGENTS.md` ainda ensina a subir pelo `app.py`. É cirurgia, e quem
decide o momento é o dono.

## Zona cinzenta (testado, mas não usado em produção)

| Arquivo | Linhas | Situação |
|---|---|---|
| `roteirista.py` | 212 | trocado por `novo/roteiros.py`; só `test_roteirista.py` usa |
| `pauta.py` | 25 | só `test_pauta.py` usa |
| `plano_do_ano.py` | 249 | script com `__main__`, roda à mão uma vez por ano |
| `configurar.py` | 59 | **não é morto**: é o `python configurar.py <url>` do AGENTS.md |

`plano_do_ano.py` e `configurar.py` são ferramentas de linha de comando:
não aparecem em import nenhum porque são chamadas pelo terminal. Só
saem com decisão do dono.
