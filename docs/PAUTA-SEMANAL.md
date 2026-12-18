# Pauta semanal automática (ordem do dono, 18/12/2026)

O assistente Pracinha (Muse) substitui o dono no comando dos posts:
toda segunda de manhã ele monta os roteiros da semana e grava direto
no sistema, sem entregar pauta ao dono e sem pedir aprovação.

## Como entra no Pracinha
- Roteiros gravados em `roteiros.json` no cofre (bucket docs do Supabase),
  um por série da grade: brasil, questao, cinema, guerra, maquinas,
  eugenia, replica. Comercial segue a regra código/vitrine.
- A esteira lê os roteiros e produz sozinha nos horários da grade.
- Padrão: gancho 2s, um CTA, 20-45s, capa foto/quadro, legenda pequena.
- Travas: nunca inventar notícia; nunca CPF, endereço, número de
  processo ou caderno privado; Voz das Máquinas defende humano/criador.

## Para o agente local
Nada a instalar além do compose local. Se `roteiros.json` aparecer
atualizado, é a pauta da semana já incorporada — não apagar.

## Correção do dono (18/12/2026)
A pauta NÃO vai direto no código: fica dentro do painel, num card simples.
O assistente usa o painel para comandar, igual uma pessoa normal.
Painel simplista, sem coisarada: operação, pauta da semana, alertas.
