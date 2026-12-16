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


def test_cortar_guarda_blocos_e_marca_cortado(monkeypatch, tmp_path):
    memoria = _fila(monkeypatch, [{"id": "x", "situacao": "na fila", "arquivo": "videos/x.mp4", "serie": "cinema"}])
    monkeypatch.setattr(entrada, "_baixar_bruto", lambda item, destino: destino)
    monkeypatch.setattr(entrada, "_duracao", lambda caminho: 95.0)

    def cortar_arquivo(bruto, pasta, cortes, duracao):
        pasta.mkdir(parents=True, exist_ok=True)
        saida = []
        for indice in range(3):
            alvo = pasta / f"{indice + 1:02d}.mp4"
            alvo.write_bytes(b"v" * 100)
            saida.append(alvo)
        return saida

    monkeypatch.setattr(entrada, "cortar_arquivo", cortar_arquivo)
    monkeypatch.setattr(entrada.posts, "subir_bytes", lambda objeto, dados, tipo: objeto)

    item = entrada.cortar("x")
    assert item["situacao"] == "cortado"
    assert len(item["cortes"]) == 3
    assert item["cortes"][0]["arquivo"].startswith("cortes/x_01_")
    assert memoria[0]["situacao"] == "cortado"


def test_erro_marca_a_entrada(monkeypatch):
    memoria = _fila(monkeypatch, [{"id": "y", "situacao": "na fila", "arquivo": "videos/y.mp4"}])

    def explodir(item, destino):
        raise RuntimeError("cofre fora do ar")

    monkeypatch.setattr(entrada, "_baixar_bruto", explodir)
    resultado = entrada.trabalhar()
    assert resultado["ok"] is False
    assert memoria[0]["situacao"] == "erro"
    assert "cofre fora do ar" in memoria[0]["erro"]


def test_fila_vazia_nao_faz_nada(monkeypatch):
    _fila(monkeypatch, [])
    assert entrada.trabalhar()["recado"] == "fila vazia"
