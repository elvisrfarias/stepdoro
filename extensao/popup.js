"use strict";
const $ = id => document.getElementById(id);
const pedir = m => browser.runtime.sendMessage(m).then(mostrar);

function mostrar(e) {
  const m = Math.floor(e.segundos / 60), s = String(e.segundos % 60).padStart(2, "0");
  $("titulo").textContent = e.foco ? `Em foco: ${m}:${s}` : "Stepdoro";
  $("conexao").textContent = e.conectado ? "Conectado ao aplicativo Stepdoro."
    : "Aplicativo Stepdoro não conectado. Você pode usar o tempo daqui.";
  $("iniciar").hidden = e.foco;
  $("encerrar").hidden = !e.proprio;
  $("ajustes").disabled = e.foco; // sem atalho para burlar no meio do bloco
  $("aviso").textContent = e.foco ? "Os ajustes voltam quando o bloco acabar." : "";
}
async function salvar() {
  const sites = [...new Set($("sites").value.split(/\s+/).map(limparSite).filter(Boolean))];
  await browser.storage.local.set({ sites, semGuias: $("semGuias").checked,
    modo: document.querySelector("[name=modo]:checked").value });
}
$("ajustes").addEventListener("input", salvar);
$("comecar").onclick = async () => {
  await salvar();
  const minutos = Math.min(180, Math.max(1, Math.round(Number($("minutos").value)) || 25));
  pedir({ tipo: "comecar", minutos });
};
$("parar").onclick = () => pedir({ tipo: "parar" });

browser.storage.local.get(PADRAO).then(c => {
  $("sites").value = c.sites.join("\n");
  $("semGuias").checked = c.semGuias;
  document.querySelector(`[name=modo][value=${c.modo}]`).checked = true;
  pedir({ tipo: "estado" });
  setInterval(() => pedir({ tipo: "estado" }), 1000);
});
