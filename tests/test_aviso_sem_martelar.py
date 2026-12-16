"""O aviso do zap não pode martelar o canal quando ele está fora do ar."""

import asyncio

import presenca


def _estado(**ciclo):
    return {"estado": presenca.PENDENTE, "ciclo": ciclo, "config": {}, "historico": []}


def test_lembrete_nao_repete_dentro_da_espera(monkeypatch):
    gravado = _estado(tentativas=0, ultimo_envio=None)
    monkeypatch.setattr(presenca, "_ler", lambda: gravado)
    monkeypatch.setattr(presenca, "_gravar", lambda dados: gravado.update(dados))
    enviados = []

    async def enviar(texto, chave):
        enviados.append(chave)
        return False

    asyncio.run(presenca.lembrar(enviar))
    asyncio.run(presenca.lembrar(enviar))

    assert enviados == ["presenca:lembrete"]


def test_apos_cinco_falhas_o_lembrete_para_de_tentar(monkeypatch):
    gravado = _estado(tentativas=0, falhas=presenca.LIMITE_DE_FALHAS)
    monkeypatch.setattr(presenca, "_ler", lambda: gravado)
    monkeypatch.setattr(presenca, "_gravar", lambda dados: gravado.update(dados))
    enviados = []

    async def enviar(texto, chave):
        enviados.append(chave)
        return False

    asyncio.run(presenca.lembrar(enviar))

    assert enviados == []


def test_falha_conta_e_guarda_a_hora(monkeypatch):
    gravado = _estado(tentativas=0, falhas=0)
    monkeypatch.setattr(presenca, "_ler", lambda: gravado)
    monkeypatch.setattr(presenca, "_gravar", lambda dados: gravado.update(dados))

    async def enviar(texto, chave):
        return False

    asyncio.run(presenca.lembrar(enviar))

    assert gravado["ciclo"]["falhas"] == 1
    assert gravado["ciclo"]["ultima_falha"]
