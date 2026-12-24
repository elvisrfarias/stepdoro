"use strict";
const $ = id => document.getElementById(id);
const destino = new URLSearchParams(location.search).get("u") || "";
const site = /^https?:/.test(destino) ? limparSite(destino) : null;

async function atualizar() {
  const e = await browser.runtime.sendMessage({ tipo: "estado" });
  const livre = !e.foco || !deveBloquear(destino, e.config);
  const minutos = Math.ceil(e.segundos / 60);
  $("titulo").textContent = livre ? "Bloco encerrado" : "Agora é hora de foco";
  $("texto").textContent = livre ? "Ainda quer abrir este site?"
    : `${site || "Este site"} espera por você. ${minutos === 1 ? "Falta 1 minuto" : `Faltam ${minutos} minutos`}.`;
  $("abrir").hidden = !livre || !site;
}
$("voltar").onclick = async () => {
  if (history.length > 1) return history.back();
  const guia = await browser.tabs.getCurrent();
  browser.tabs.update(guia.id, { url: "about:blank" });
};
$("abrir").onclick = () => location.replace(destino);
atualizar();
setInterval(atualizar, 5000);
