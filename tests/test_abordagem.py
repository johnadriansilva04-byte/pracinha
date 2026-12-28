"""Fluxo de abordagem do Código (ordens 28/12/2026): alvo com
muito seguidor e pouca postagem, lote 5-7 pronto sem aprovação,
DM fria só manual assistida, link só no direct, quem pediu pra parar nunca mais, e
pós-pagamento com grupo no WhatsApp + acompanhamento."""
from datetime import datetime, timedelta, timezone

from novo import abordagem


def _cofre(monkeypatch):
    falso = {}
    monkeypatch.setattr(
        abordagem.cofre, "ler",
        lambda b, o, t=dict, padrao=None: falso.get(o, padrao))
    monkeypatch.setattr(
        abordagem.cofre, "gravar",
        lambda b, o, dados: falso.__setitem__(o, dados))
    return falso


def _alvos(n=9):
    return [{"usuario": f"@loja{i}", "nome": f"Loja {i}",
             "ramo": "loja", "seguidores": 5000 * (i + 1),
             "posts_30d": 1, "dias_sem_postar": 20}
            for i in range(n)]


def test_pontuacao_premia_seguidor_sem_postagem():
    parado = abordagem.pontuar(20000, posts_30d=1, dias_sem_postar=30)
    ativo = abordagem.pontuar(20000, posts_30d=30, dias_sem_postar=0)
    pequeno = abordagem.pontuar(300, posts_30d=1, dias_sem_postar=30)
    assert parado > ativo
    assert parado > pequeno


def test_lote_pronto_sem_aprovacao_e_frio_automatico_recusado(monkeypatch):
    _cofre(monkeypatch)
    monkeypatch.delenv("WHATSAPP_GRUPO_LINK", raising=False)
    abordagem.adicionar_alvos(_alvos())
    lote = abordagem.lote_do_dia(limite=99)
    assert lote["status"] == "pronto"
    assert lote["disparo_frio_automatico"] is False
    assert 5 <= len(lote["itens"]) <= 7
    for item in lote["itens"]:
        assert "R$" not in item["texto"]  # preço só depois do interesse
        # gancho do dono: novo grupo gratuito, muito seguidor e
        # pouco conteúdo é justamente pra isso que a gente serve
        assert "novas vagas de um novo grupo" in item["texto"]
        assert "gratuito pra participar" in item["texto"]
        assert "justamente pra isso que a gente serve" in item["texto"]
        # sem grupo configurado, não inventa link
        assert "http" not in item["texto"]
    chave = lote["itens"][0]["chave"]
    # disparo frio automático é recusado no código
    assert not abordagem.registrar_envio(
        chave, origem="automatico_frio")["ok"]
    # manual assistido registra sem aprovação do dono, e
    # repetir não duplica (Lei 1)
    assert abordagem.registrar_envio(chave, "instagram", "123")["ok"]
    repetido = abordagem.registrar_envio(chave, "instagram", "123")
    assert repetido["ja_existe"] is True


def test_resposta_vende_e_parar_bloqueia_pra_sempre(monkeypatch):
    _cofre(monkeypatch)
    abordagem.adicionar_alvos(_alvos(6))
    lote = abordagem.lote_do_dia()
    abordagem.aprovar_lote(lote["id"])
    a, b = lote["itens"][0], lote["itens"][1]
    abordagem.registrar_envio(a["chave"], "instagram", "111")
    abordagem.registrar_envio(b["chave"], "instagram", "222")
    retorno = abordagem.registrar_resposta(
        "instagram", sender_id="111", texto="quero saber mais")
    assert retorno["acao"] == "detalhes"
    assert retorno["alvo"]["status"] == "respondeu"
    retorno = abordagem.registrar_resposta(
        "instagram", sender_id="222", texto="não quero, para")
    assert retorno["acao"] == "parar"
    assert retorno["alvo"]["status"] == "bloqueado"
    # bloqueado não volta nem se for readicionado
    resultado = abordagem.adicionar_alvos(
        [{"usuario": b["usuario"], "seguidores": 99999}])
    assert b["chave"] in resultado["ignorados"]
    assert not abordagem.registrar_envio(b["chave"])["ok"]


def test_quem_nao_e_alvo_nao_entra_no_fluxo(monkeypatch):
    _cofre(monkeypatch)
    assert abordagem.registrar_resposta(
        "instagram", sender_id="999", texto="oi") is None


def test_lembrete_unico_so_sem_resposta(monkeypatch):
    _cofre(monkeypatch)
    abordagem.adicionar_alvos(_alvos(6))
    lote = abordagem.lote_do_dia()
    abordagem.aprovar_lote(lote["id"])
    chave = lote["itens"][0]["chave"]
    abordagem.registrar_envio(chave, "instagram", "111",
                               origem="interacao")
    daqui_a_5 = datetime.now(timezone.utc) + timedelta(days=5)
    vencidos = abordagem.lembretes_vencidos(agora=daqui_a_5)
    assert [v["chave"] for v in vencidos] == [chave]
    assert "http" not in vencidos[0]["texto"]


def test_pos_pagamento_grupo_e_instalacao(monkeypatch):
    _cofre(monkeypatch)
    monkeypatch.setenv("WHATSAPP_GRUPO_LINK",
                       "https://chat.whatsapp.com/exemplo")
    texto = abordagem.texto_pos_pagamento("Maria Silva", "https://guia")
    assert "chat.whatsapp.com" in texto
    assert "responsável entra em contato" in texto
    assert "instalação" in texto
    assert "código tá liberado" in texto


def test_pos_pagamento_sem_grupo_nao_inventa_link(monkeypatch):
    _cofre(monkeypatch)
    monkeypatch.delenv("WHATSAPP_GRUPO_LINK", raising=False)
    texto = abordagem.texto_pos_pagamento("Maria")
    assert "whatsapp.com" not in texto
    assert "WhatsApp com DDD" in texto


def test_registrar_pos_pagamento_marca_venda(monkeypatch):
    _cofre(monkeypatch)
    abordagem.adicionar_alvos(_alvos(6))
    lote = abordagem.lote_do_dia()
    abordagem.aprovar_lote(lote["id"])
    chave = lote["itens"][0]["chave"]
    abordagem.registrar_envio(chave, "instagram", "111")
    alvo = abordagem.registrar_pos_pagamento("instagram", "111")
    assert alvo["status"] == "vendeu"
    assert alvo["etapa"] == "instalacao"


def test_caminho_pre_escrito_sem_llm():
    assert abordagem.classificar_resposta("sim, manda detalhes") == "detalhes"
    assert abordagem.classificar_resposta("quanto custa?") == "preco"
    assert abordagem.classificar_resposta("quero entrar, manda o link") == "checkout"
    assert abordagem.classificar_resposta("achei caro") == "objecao"
    # fora do esperado: só aí entra LLM de reserva
    assert abordagem.classificar_resposta(
        "vocês atendem em outra cidade no feriado?") == "llm_reserva"
    assert "R$ 97,99" in abordagem.texto_etapa("preco")
    assert "https://checkout" in abordagem.texto_etapa(
        "checkout", "Loja", "https://checkout")
    assert "mensalidade" in abordagem.texto_etapa("detalhes")

def test_argumento_duas_ias_e_adm():
    detalhes = abordagem.texto_etapa("detalhes")
    assert "duas" in detalhes and "Muse" in detalhes
    assert "Devin" in detalhes and "ADM" in detalhes
    assert "não precisa saber programar" in detalhes
    objecao = abordagem.texto_etapa("objecao")
    assert "Devin" in objecao and "ADM" in objecao


def test_grupo_guardado_no_cofre_vai_no_pos_pagamento(monkeypatch):
    _cofre(monkeypatch)
    monkeypatch.delenv("WHATSAPP_GRUPO_LINK", raising=False)
    assert abordagem.resumo()["grupo_configurado"] is False
    resultado = abordagem.definir_link_grupo(
        "https://chat.whatsapp.com/exemplo-teste")
    assert resultado == {"ok": True, "grupo_configurado": True}
    assert abordagem.resumo()["grupo_configurado"] is True
    texto = abordagem.texto_pos_pagamento("Maria")
    assert "https://chat.whatsapp.com/exemplo-teste" in texto


def test_grupo_link_fora_do_whatsapp_e_recusado(monkeypatch):
    _cofre(monkeypatch)
    monkeypatch.delenv("WHATSAPP_GRUPO_LINK", raising=False)
    resultado = abordagem.definir_link_grupo("https://exemplo.com/x")
    assert resultado["ok"] is False
    assert "whatsapp.com" not in abordagem.texto_pos_pagamento("Maria")


def test_primeira_mensagem_sem_link_so_pergunta_com_botoes(monkeypatch):
    # Correção 28/12 01:01: nada de link de cara, mesmo com o
    # grupo configurado. Só a pergunta de interesse + botões.
    _cofre(monkeypatch)
    monkeypatch.setenv("WHATSAPP_GRUPO_LINK",
                       "https://chat.whatsapp.com/exemplo")
    texto = abordagem.texto_abordagem(
        {"nome": "Loja", "ramo": "loja"})
    assert "chat.whatsapp.com" not in texto
    assert "http" not in texto
    assert "novas vagas de um novo grupo" in texto
    assert "Quer que eu te envie o link do grupo" in texto
    assert abordagem.BOTOES_ABORDAGEM == [
        ("Enviar link", "enviar link"),
        ("Não interessa", "não interessa")]
    # lote carrega os botões pra quem dispara
    abordagem.adicionar_alvos(_alvos(6))
    lote = abordagem.lote_do_dia()
    for item in lote["itens"]:
        assert item["botoes"] == [["Enviar link", "enviar link"],
                                  ["Não interessa", "não interessa"]]
        assert "http" not in item["texto"]


def test_sim_manda_link_e_nao_interessa_bloqueia(monkeypatch):
    _cofre(monkeypatch)
    monkeypatch.setenv("WHATSAPP_GRUPO_LINK",
                       "https://chat.whatsapp.com/exemplo")
    # botão ou texto, mesma classificação
    assert abordagem.classificar_resposta(
        "enviar link", "abordado") == "grupo"
    assert abordagem.classificar_resposta("sim", "abordado") == "grupo"
    assert abordagem.classificar_resposta(
        "manda o link", "abordado") == "grupo"
    # pediu detalhes direto: pula o link, vai pros detalhes
    assert abordagem.classificar_resposta(
        "sim, manda detalhes", "abordado") == "detalhes"
    # depois do grupo, QUERO vai pros detalhes, não pro preço
    assert abordagem.classificar_resposta("quero", "grupo") == "detalhes"
    # na etapa do preço, pedir o link é checkout
    assert abordagem.classificar_resposta(
        "manda o link", "preco") == "checkout"
    # link só sai na etapa grupo
    assert "https://chat.whatsapp.com/exemplo" in \
        abordagem.texto_etapa("grupo", "Loja")
    # "Não interessa" bloqueia pra sempre, igual pedir pra parar
    abordagem.adicionar_alvos(_alvos(6))
    lote = abordagem.lote_do_dia()
    abordagem.aprovar_lote(lote["id"])
    a, b = lote["itens"][0], lote["itens"][1]
    abordagem.registrar_envio(a["chave"], "instagram", "111")
    abordagem.registrar_envio(b["chave"], "instagram", "222")
    retorno = abordagem.registrar_resposta(
        "instagram", sender_id="111", texto="enviar link")
    assert retorno["acao"] == "grupo"
    retorno = abordagem.registrar_resposta(
        "instagram", sender_id="222", texto="não interessa")
    assert retorno["acao"] == "parar"
    assert retorno["alvo"]["status"] == "bloqueado"
    assert not abordagem.registrar_envio(b["chave"])[ "ok"]


def test_interacao_da_pessoa_libera_caminho_automatico(monkeypatch):
    # Alvo ainda só no lote preparado, mas a pessoa chamou no
    # direct: isso é opt-in/janela, o fluxo pré-escrito responde.
    _cofre(monkeypatch)
    abordagem.adicionar_alvos(_alvos(6))
    lote = abordagem.lote_do_dia()
    item = lote["itens"][0]
    retorno = abordagem.registrar_resposta(
        "instagram", sender_id="777", usuario=item["usuario"],
        texto="enviar link")
    assert retorno["acao"] == "grupo"
    assert retorno["alvo"]["interagiu_em"]
    assert retorno["alvo"]["janela_ate"]
