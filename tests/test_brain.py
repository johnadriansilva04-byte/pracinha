import brain


def test_ajustar_tamanho_corta_no_fim_da_frase():
    texto = "Primeira frase curta. Segunda frase que vai deixar a resposta bem maior do que o limite permitido."
    assert brain._ajustar_tamanho(texto, 60) == "Primeira frase curta."


def test_ajustar_tamanho_mantem_texto_curto():
    assert brain._ajustar_tamanho("Resposta curta.", 200) == "Resposta curta."


def test_sem_enrolacao_tira_abertura():
    assert brain._sem_enrolacao("Vou te explicar: o método é A + B.") == "O método é A + B."


def test_sem_enrolacao_mantem_resposta_direta():
    assert brain._sem_enrolacao("O método é A + B.") == "O método é A + B."


def test_sem_pergunta_repetida_corta_terceira_pergunta():
    recent = ["Tudo certo?", "Quer o link?"]
    assert brain._sem_pergunta_repetida("Resposta. Quer saber mais?", recent) == "Resposta."


def test_prompt_vem_do_arquivo_quando_nao_ha_variavel(monkeypatch):
    monkeypatch.delenv("BUSINESS_PROMPT", raising=False)
    prompt = brain._prompt_do_arquivo()
    assert "John Adrian" in prompt
    assert "Pracinha" in prompt
