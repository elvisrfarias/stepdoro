"use strict";
const STEPDORO = "http://127.0.0.1:47615/status";
let ultimo = { quando: 0, resposta: null };

const lerConfig = () => browser.storage.local.get(PADRAO);

// Pergunta ao aplicativo Stepdoro; null se ele estiver fechado ou desconectado.
async function lerStepdoro() {
  if (Date.now() - ultimo.quando < 1000) return ultimo.resposta;
  let resposta = null;
  try {
    const r = await fetch(STEPDORO, { cache: "no-store", signal: AbortSignal.timeout(500) });
    if (r.ok) resposta = await r.json();
  } catch { /* Stepdoro fechado */ }
  ultimo = { quando: Date.now(), resposta };
  return resposta;
}

async function estado() {
  const [config, stepdoro] = await Promise.all([lerConfig(), lerStepdoro()]);
  const proprio = Math.max(0, Math.ceil((config.ate - Date.now()) / 1000));
  const segundos = Math.max(proprio, stepdoro && stepdoro.focus ? stepdoro.seconds : 0);
  return { config, conectado: !!stepdoro, foco: segundos > 0, segundos, proprio: proprio > 0 };
}

const quieto = promessa => promessa.catch(() => {}); // a guia pode ter sido fechada
const pagina = url => browser.runtime.getURL("bloqueado.html") + "?u=" + encodeURIComponent(url);

browser.webRequest.onBeforeRequest.addListener(async pedido => {
  const e = await estado();
  if (!e.foco || !deveBloquear(pedido.url, e.config)) return {};
  // O Firefox não deixa um site redirecionar para cá: cancela e abre a página.
  quieto(browser.tabs.update(pedido.tabId, { url: pagina(pedido.url) }));
  return { cancel: true };
}, { urls: ["http://*/*", "https://*/*"], types: ["main_frame"] }, ["blocking"]);

// Guias que já estavam abertas, e sites que trocam de página sem recarregar.
async function conferir(guia) {
  if (!guia.url) return;
  const e = await estado();
  if (e.foco && deveBloquear(guia.url, e.config)) {
    await browser.tabs.update(guia.id, { url: pagina(guia.url), loadReplace: true });
  }
}
browser.tabs.onActivated.addListener(({ tabId }) =>
  quieto(browser.tabs.get(tabId).then(conferir)));
browser.tabs.onUpdated.addListener((_id, mudou, guia) => {
  if (mudou.url) quieto(conferir(guia));
});
browser.alarms.create("conferir", { periodInMinutes: 1 });
browser.alarms.onAlarm.addListener(async () => {
  for (const guia of await browser.tabs.query({ active: true })) quieto(conferir(guia));
});

browser.tabs.onCreated.addListener(async guia => {
  const e = await estado();
  if (!e.foco || !e.config.semGuias) return;
  const irmas = await browser.tabs.query({ windowId: guia.windowId });
  if (irmas.length > 1) quieto(browser.tabs.remove(guia.id)); // nunca fecha a janela
});

browser.runtime.onMessage.addListener(async m => {
  if (m.tipo === "comecar") {
    await browser.storage.local.set({ ate: Date.now() + m.minutos * 60000 });
  } else if (m.tipo === "parar") { // 30 segundos para o impulso passar
    const { ate } = await lerConfig();
    await browser.storage.local.set({ ate: Math.min(ate, Date.now() + 30000) });
  }
  return estado();
});
