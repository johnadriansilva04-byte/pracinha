import assert from "node:assert/strict";
import test from "node:test";

import { alvos, avisar, texto_oci, verificar } from "./worker.js";

const ENV = {
  TELEGRAM_TOKEN: "t",
  TELEGRAM_CHAT: "c",
  FALHAS: "2",
  ALVOS: '["https://exemplo.test/healthz"]',
};

function kvFalso(inicial = {}) {
  const dados = { ...inicial };
  return {
    dados,
    async get(chave) {
      return dados[chave] ? JSON.parse(dados[chave]) : null;
    },
    async put(chave, valor) {
      dados[chave] = valor;
    },
  };
}

function buscarCom(sequencia) {
  const enviados = [];
  const buscar = async (url, opcoes) => {
    if (url.includes("api.telegram.org")) {
      enviados.push(JSON.parse(opcoes.body));
      return { ok: true, status: 200, json: async () => ({ ok: true }) };
    }
    const proximo = sequencia.length > 1 ? sequencia.shift() : sequencia[0];
    if (proximo === "erro") throw new Error("connect timeout");
    return { ok: proximo === 200, status: proximo, json: async () => ({ ok: proximo === 200 }) };
  };
  buscar.enviados = enviados;
  return buscar;
}

test("um blip não vira mensagem: só avisa na segunda falha", async () => {
  const buscar = buscarCom([500]);
  const kv = kvFalso();

  await verificar(ENV, buscar, kv);
  assert.equal(buscar.enviados.length, 0);

  await verificar(ENV, buscar, kv);
  assert.equal(buscar.enviados.length, 1);
  assert.match(buscar.enviados[0].text, /Caiu/);
});

test("não repete o alerta enquanto continua fora", async () => {
  const buscar = buscarCom([500]);
  const kv = kvFalso();

  await verificar(ENV, buscar, kv);
  await verificar(ENV, buscar, kv);
  await verificar(ENV, buscar, kv);

  assert.equal(buscar.enviados.length, 1);
});

test("avisa quando volta e zera a contagem", async () => {
  const buscar = buscarCom([200]);
  const kv = kvFalso({
    "estado:https://exemplo.test/healthz": JSON.stringify({
      falhas: 4,
      alertado: true,
      desde: "2026-12-24T00:00:00Z",
    }),
  });

  const saida = await verificar(ENV, buscar, kv);

  assert.equal(buscar.enviados.length, 1);
  assert.match(buscar.enviados[0].text, /Voltou/);
  assert.equal(saida[0].falhas, 0);
  assert.equal(JSON.parse(kv.dados["estado:https://exemplo.test/healthz"]).alertado, false);
});

test("timeout conta como queda", async () => {
  const buscar = buscarCom(["erro"]);
  const kv = kvFalso();

  const saida = await verificar({ ...ENV, FALHAS: "1" }, buscar, kv);

  assert.equal(saida[0].ok, false);
  assert.match(saida[0].erro, /timeout/);
  assert.equal(buscar.enviados.length, 1);
});

test("resposta 200 com ok:false conta como queda", async () => {
  const buscar = async (url) => {
    if (url.includes("api.telegram.org")) return { ok: true, status: 200, json: async () => ({}) };
    return { ok: true, status: 200, json: async () => ({ ok: false }) };
  };

  const saida = await verificar({ ...ENV, FALHAS: "1" }, buscar, kvFalso());

  assert.equal(saida[0].ok, false);
});

test("ALVOS torto cai no padrão em vez de derrubar", () => {
  assert.deepEqual(alvos({ ALVOS: "não é json" }), ["https://app.pracinha.online/healthz"]);
  assert.deepEqual(alvos({ ALVOS: '["https://a.test"]' }), ["https://a.test"]);
});

test("sem telegram configurado não tenta rede", async () => {
  const buscar = buscarCom([200]);

  const foi = await avisar({}, "oi", buscar);

  assert.equal(foi, false);
  assert.equal(buscar.enviados.length, 0);
});

test("alarme da Oracle vira mensagem com o título", () => {
  const texto = texto_oci({ title: "Falha no monitor", body: "pracinha <painel> caiu" });

  assert.match(texto, /Falha no monitor/);
  assert.match(texto, /&lt;painel&gt;/);
});
