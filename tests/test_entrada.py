import entrada


def _fila(monkeypatch, itens):
    memoria = [dict(i) for i in itens]
    monkeypatch.setattr(entrada, "todas", lambda: memoria)

    def gravar(novos):
        memoria[:] = [dict(i) for i in novos]

    monkeypatch.setattr(entrada, "_gravar", gravar)
    return memoria


def test_dono_com_agora_sai_primeiro(monkeypatch):
    _fila(
        monkeypatch,
        [
            {"id": "a", "situacao": "na fila", "quando": "fila", "criado_em": "2026-12-16T10:00"},
            {"id": "b", "situacao": "na fila", "quando": "agora", "criado_em": "2026-12-16T11:00"},
            {"id": "c", "situacao": "na fila", "quando": "fila", "criado_em": "2026-12-16T09:00"},
        ],
    )
    assert entrada.proxima()["id"] == "b"
    assert [i["id"] for i in entrada.na_fila()] == ["b", "c", "a"]


def test_cortar_pede_ao_motor_e_nao_corta_aqui(monkeypatch):
    memoria = _fila(monkeypatch, [{"id": "x", "situacao": "na fila", "arquivo": "caixa-do-dono/cinema/x.mp4", "serie": "cinema"}])
    pedidos = []
    monkeypatch.setattr(entrada.cortes, "enfileirar_dono", lambda item: pedidos.append(item) or {"id": "p1"})

    item = entrada.cortar("x")
    assert item["situacao"] == "aguardando motor"
    assert pedidos[0]["serie"] == "cinema"
    assert memoria[0]["pedido_corte"] == "p1"


def test_sincronizar_recolhe_blocos_do_motor(monkeypatch):
    memoria = _fila(monkeypatch, [{"id": "x", "situacao": "aguardando motor", "serie": "cinema"}])
    monkeypatch.setattr(
        entrada.cortes, "prontos",
        lambda serie="": [{"tipo": "dono", "entrada_id": "x", "blocos": [{"arquivo": "a.mp4", "link": "https://x.test/a.mp4"}]}],
    )
    monkeypatch.setattr(entrada, "limpar", lambda item_id: True)
    monkeypatch.setattr(entrada, "_avisar", lambda *a, **k: None)

    assert entrada.sincronizar() == 1
    assert memoria[0]["situacao"] == "cortado"
    assert memoria[0]["cortes"][0]["link"].endswith("a.mp4")


def test_erro_marca_a_entrada(monkeypatch):
    memoria = _fila(monkeypatch, [{"id": "y", "situacao": "na fila", "arquivo": "videos/y.mp4"}])

    def explodir(item):
        raise RuntimeError("motor fora do ar")

    monkeypatch.setattr(entrada.cortes, "enfileirar_dono", explodir)
    monkeypatch.setattr(entrada, "sincronizar", lambda: 0)
    resultado = entrada.trabalhar()
    assert resultado["ok"] is False
    assert "motor fora do ar" in resultado["erro"]


def test_fila_vazia_nao_faz_nada(monkeypatch):
    _fila(monkeypatch, [])
    assert entrada.trabalhar()["recado"] == "fila vazia"


def test_conta_da_serie_avisa_quanto_falta(monkeypatch):
    _fila(
        monkeypatch,
        [
            {"id": "a", "serie": "cinema", "cortes": [{"arquivo": "x"}] * 3},
            {"id": "b", "serie": "cinema", "cortes": [{"arquivo": "y"}] * 2},
            {"id": "c", "serie": "guerra", "cortes": [{"arquivo": "z"}] * 9},
        ],
    )
    assert entrada.prontos("cinema") == 5
    assert entrada.falta("cinema") == 5
    assert entrada.falta("guerra") == 1
    aviso = entrada.aviso_da_serie({"serie": "cinema", "cortes": [{"arquivo": "x"}] * 3})
    assert "Faltam 5" in aviso
    assert "1 mandar mais um vídeo" in aviso
    assert "2 encerrar a série com 5" in aviso


def test_serie_cheia_nao_pergunta(monkeypatch):
    _fila(monkeypatch, [{"id": "a", "serie": "cinema", "cortes": [{"arquivo": "x"}] * 10}])
    aviso = entrada.aviso_da_serie({"serie": "cinema", "cortes": [{"arquivo": "x"}] * 10})
    assert "fechou os 10 episódios" in aviso
    assert "mandar mais um vídeo" not in aviso


def test_fechar_marca_a_serie(monkeypatch):
    memoria = _fila(monkeypatch, [{"id": "a", "serie": "cinema", "cortes": []}])
    entrada.fechar("a")
    assert memoria[0]["fechada"] is True


def test_publicar_agenda_cada_bloco(monkeypatch):
    memoria = _fila(
        monkeypatch,
        [
            {
                "id": "p1",
                "serie": "cinema",
                "situacao": "cortado",
                "publica_em": "2026-12-17T12:00:00",
                "cortes": [{"link": "https://x/1.mp4"}, {"link": "https://x/2.mp4"}],
            }
        ],
    )
    agendados = []
    monkeypatch.setattr(
        entrada.posts,
        "agendar",
        lambda imagem, legenda, quando=None, serie="": agendados.append((imagem, serie, quando)) or {"id": "post"},
    )
    monkeypatch.setattr(entrada.posts, "proximo_horario_livre", lambda: "2026-12-17T18:00:00")
    item = entrada.publicar("p1")
    assert item["situacao"] == "publicado"
    assert len(item["posts"]) == 2
    assert agendados[0] == ("https://x/1.mp4", "cinema", "2026-12-17T12:00:00")
    assert agendados[1][2] == "2026-12-17T18:00:00"
    assert memoria[0]["situacao"] == "publicado"


def test_publicar_sem_corte_reclama(monkeypatch):
    _fila(monkeypatch, [{"id": "p2", "serie": "cinema", "cortes": []}])
    try:
        entrada.publicar("p2")
    except RuntimeError as exc:
        assert "cortado" in str(exc)
    else:
        raise AssertionError("devia reclamar")


def test_atendimento_novo_abre_serie_nova_no_mesmo_tema(monkeypatch):
    memoria: list[dict] = [
        {"id": "e1", "serie": "comercial", "temporada": 1, "cortes": [{"link": "a.mp4"}, {"link": "b.mp4"}]}
    ]
    monkeypatch.setattr(entrada, "todas", lambda: [dict(i) for i in memoria])
    monkeypatch.setattr(entrada, "_gravar", lambda itens: memoria.__setitem__(slice(None), itens))

    assert entrada.temporada_aberta("comercial") == 1
    assert entrada.prontos("comercial") == 2

    entrada.fechar("e1")

    assert entrada.prontos("comercial") == 0, "série fechada não conta para a próxima"
    assert entrada.temporada_aberta("comercial") == 2

    memoria.append({"id": "e2", "serie": "comercial", "temporada": 2, "cortes": [{"link": "c.mp4"}]})
    assert entrada.prontos("comercial") == 1
    assert entrada.prontos("comercial", 1) == 2
    assert "comercial #2" in entrada.aviso_da_serie(memoria[1])


def test_erro_passageiro_volta_para_a_fila(monkeypatch, tmp_path):
    """Um 429 do YouTube não pode matar o vídeo do doutor para sempre."""
    from datetime import datetime, timedelta

    import entrada

    velho = (datetime.now() - timedelta(hours=2)).isoformat(timespec="seconds")
    itens = [
        {"id": "a", "situacao": "erro", "erro": "429", "erro_em": velho, "tentativas": 0},
        {"id": "b", "situacao": "erro", "erro": "429", "erro_em": velho, "tentativas": 3},
        {"id": "c", "situacao": "erro", "erro": "429",
         "erro_em": datetime.now().isoformat(timespec="seconds"), "tentativas": 0},
    ]
    monkeypatch.setattr(entrada, "todas", lambda: [dict(i) for i in itens])
    gravado: list[dict] = []
    monkeypatch.setattr(entrada, "_gravar", lambda novos: gravado.extend(novos))

    assert entrada._reabrir_erros() == 1
    estados = {i["id"]: i for i in gravado}
    assert estados["a"]["situacao"] == "na fila"
    assert estados["a"]["tentativas"] == 1
    assert estados["b"]["situacao"] == "erro"
    assert estados["c"]["situacao"] == "erro"


def test_episodio_segue_a_serie_e_nao_recomeca_em_um(monkeypatch):
    """Dois lotes da mesma série não podem virar "Episódio 1" duas vezes:
    a legenda repetida fazia o segundo bloco ser recusado e o vídeo sumia."""
    _fila(
        monkeypatch,
        [
            {
                "id": "p1",
                "serie": "replica",
                "situacao": "cortado",
                "cortes": [{"link": "https://x/1.mp4"}],
            }
        ],
    )
    legenda = []
    monkeypatch.setattr(
        entrada.posts, "_ler",
        lambda: [{"id": "velho", "serie": "replica", "legenda": "Episódio 1 da série replica."}],
    )
    monkeypatch.setattr(entrada.posts, "_ler_publicados", lambda: [])
    monkeypatch.setattr(entrada.posts, "proximo_horario_livre", lambda: "2026-12-18T19:00:00")
    monkeypatch.setattr(
        entrada.posts,
        "agendar",
        lambda imagem, texto, quando=None, serie="": legenda.append(texto) or {"id": "post"},
    )

    entrada.publicar("p1")
    assert "Episódio 2" in legenda[0]


def test_publicar_sem_entrar_na_grade_nao_diz_publicado(monkeypatch):
    """Se a grade recusou, a entrada não pode ficar marcada como publicada."""
    memoria = _fila(
        monkeypatch,
        [
            {
                "id": "p3",
                "serie": "replica",
                "situacao": "cortado",
                "cortes": [{"link": "https://x/1.mp4"}],
            }
        ],
    )
    monkeypatch.setattr(entrada.posts, "fila", lambda: [])
    monkeypatch.setattr(entrada.posts, "publicados", lambda: [])

    def recusa(imagem, texto, quando=None, serie=""):
        raise ValueError("legenda repetida")

    monkeypatch.setattr(entrada.posts, "agendar", recusa)
    item = entrada.publicar("p3")
    assert item["posts"] == []
    assert item["situacao"] == "cortado"
    assert memoria[0]["situacao"] == "cortado"


def test_publicar_pendentes_tenta_de_novo_o_que_falhou(monkeypatch):
    memoria = _fila(
        monkeypatch,
        [
            {
                "id": "p4",
                "serie": "cinema",
                "situacao": "erro",
                "erro": "nenhum bloco entrou na grade",
                "cortes": [{"link": "https://x/1.mp4"}],
            }
        ],
    )
    monkeypatch.setattr(entrada.posts, "fila", lambda: [])
    monkeypatch.setattr(entrada.posts, "publicados", lambda: [])
    monkeypatch.setattr(entrada.posts, "proximo_horario_livre", lambda: "2026-12-18T15:00:00")
    monkeypatch.setattr(
        entrada.posts, "agendar", lambda imagem, texto, quando=None, serie="": {"id": "post"}
    )

    assert entrada.publicar_pendentes()["publicados"] == ["p4"]
    assert memoria[0]["situacao"] == "publicado"


def test_episodio_conta_o_post_arquivado(monkeypatch):
    """Post arquivado sai da fila mas continua bloqueando a legenda: conta como episódio."""
    monkeypatch.setattr(
        entrada.posts, "_ler",
        lambda: [{"id": "velho", "status": "arquivado", "serie": "replica",
                  "legenda": "Episódio 1 da série replica.\nA história está na pesquisa."}],
    )
    monkeypatch.setattr(entrada.posts, "_ler_publicados", lambda: [])
    assert entrada._ultimo_episodio("replica") == 1
    assert entrada._ultimo_episodio("cinema") == 0


def test_caixa_do_dono_cheia_recusa_o_decimo_primeiro(monkeypatch):
    import entrada, zap
    itens = [{"id": str(i), "caixa": "caixa-do-dono", "situacao": "cortado"} for i in range(10)]
    monkeypatch.setattr(entrada, "todas", lambda: itens)
    assert entrada.caixa_cheia() is True
    assert zap.registrar("5548999999999", {"link": "https://x.test/v.mp4"}, "cinema") == {"cheio": True}
