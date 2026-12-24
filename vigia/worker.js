/**
 * Vigia do Pracinha no Cloudflare Workers.
 *
 * O painel roda no PC do dono. Se o PC dormir, o túnel cai e ninguém
 * avisa. Este Worker mora fora de casa: bate no /healthz a cada 5
 * minutos e manda Telegram quando o serviço cai e quando volta.
 *
 * Sem estado no código: as falhas seguidas ficam no KV, então um blip
 * de um minuto não vira mensagem.
 */

const PADRAO_ALVOS = ["https://app.pracinha.online/healthz"];
const TETO_MS = 10000;

export function alvos(env) {
  if (env && env.ALVOS) {
    try {
      const lista = JSON.parse(env.ALVOS);
      if (Array.isArray(lista) && lista.length) return lista.map(String);
    } catch {
      // ALVOS torto não pode derrubar o vigia: volta pro padrão
    }
  }
  return PADRAO_ALVOS;
}

export async function avisar(env, texto, buscar = fetch) {
  if (!env.TELEGRAM_TOKEN || !env.TELEGRAM_CHAT) return false;
  try {
    const resposta = await buscar(
      `https://api.telegram.org/bot${env.TELEGRAM_TOKEN}/sendMessage`,
      {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          chat_id: env.TELEGRAM_CHAT,
          text: texto,
          parse_mode: "HTML",
          disable_web_page_preview: true,
        }),
      },
    );
    return resposta.ok;
  } catch {
    return false;
  }
}

async function conferir(url, buscar) {
  const inicio = Date.now();
  try {
    const resposta = await buscar(url, {
      signal: AbortSignal.timeout(TETO_MS),
      cf: { cacheTtl: 0 },
    });
    let corpo = null;
    try {
      corpo = await resposta.json();
    } catch {
      corpo = null;
    }
    const saudavel = resposta.ok && (corpo === null || corpo.ok !== false);
    return { ok: saudavel, status: resposta.status, ms: Date.now() - inicio };
  } catch (erro) {
    return {
      ok: false,
      status: 0,
      ms: Date.now() - inicio,
      erro: String((erro && erro.message) || erro),
    };
  }
}

export async function verificar(env, buscar = fetch, kv = null) {
  const limite = Number(env.FALHAS || 2);
  const saida = [];
  for (const url of alvos(env)) {
    const chave = `estado:${url}`;
    let estado = { falhas: 0, alertado: false, desde: "" };
    if (kv) {
      const salvo = await kv.get(chave, "json");
      if (salvo) estado = salvo;
    }
    const resultado = await conferir(url, buscar);
    if (resultado.ok) {
      if (estado.alertado) {
        await avisar(
          env,
          `🟢 <b>Voltou</b>\n${url}\nfora desde ${estado.desde || "?"}`,
          buscar,
        );
      }
      estado = { falhas: 0, alertado: false, desde: "" };
    } else {
      estado.falhas += 1;
      if (estado.falhas >= limite && !estado.alertado) {
        estado.alertado = true;
        estado.desde = new Date().toISOString();
        await avisar(
          env,
          `🔴 <b>Caiu</b>\n${url}\n` +
            `status ${resultado.status}` +
            (resultado.erro ? ` — ${resultado.erro}` : "") +
            `\n${estado.falhas} falhas seguidas`,
          buscar,
        );
      }
    }
    if (kv) await kv.put(chave, JSON.stringify(estado));
    saida.push({ url, ...resultado, falhas: estado.falhas, alertado: estado.alertado });
  }
  return saida;
}

function html(valor) {
  return String(valor ?? "").replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]);
}

export function texto_oci(corpo) {
  const evento = String(corpo?.title || corpo?.type || "alarme");
  const detalhe = String(corpo?.body || corpo?.message || "").slice(0, 600);
  return `🚨 <b>Oracle</b>\n${html(evento)}\n${html(detalhe)}`;
}

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(verificar(env, fetch, env.ESTADO));
  },

  async fetch(request, env) {
    const url = new URL(request.url);
    const kv = env.ESTADO;

    if (url.pathname === "/teste") {
      if (!env.SEGREDO || url.searchParams.get("k") !== env.SEGREDO) {
        return new Response("nada aqui", { status: 404 });
      }
      const foi = await avisar(
        env,
        "🔎 Teste do vigia: se você recebeu isto, o alerta no celular está ligado.",
        fetch,
      );
      return new Response(foi ? "enviado" : "telegram não configurado", { status: foi ? 200 : 500 });
    }

    if (url.pathname === "/oci" && request.method === "POST") {
      let corpo = {};
      try {
        corpo = await request.json();
      } catch {
        corpo = {};
      }
      await avisar(env, texto_oci(corpo), fetch);
      return new Response("ok", { status: 200 });
    }

    if (url.pathname === "/") {
      const estado = kv ? await kv.get(`estado:${alvos(env)[0]}`, "json") : null;
      return Response.json({
        alvos: alvos(env),
        limite_falhas: Number(env.FALHAS || 2),
        telegram: Boolean(env.TELEGRAM_TOKEN && env.TELEGRAM_CHAT),
        estado: estado || "sem leitura ainda",
      });
    }

    return new Response("nada aqui", { status: 404 });
  },
};
