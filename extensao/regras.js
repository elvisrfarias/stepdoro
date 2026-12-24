"use strict";
const PADRAO = {
  modo: "bloquear", // ou "permitir": só os sites da lista abrem
  sites: ["youtube.com", "instagram.com", "tiktok.com", "facebook.com", "x.com",
          "twitter.com", "reddit.com", "netflix.com", "twitch.tv"],
  semGuias: false,
  ate: 0, // fim do bloco iniciado pela própria extensão, em ms
};

// "https://www.YouTube.com/watch" -> "youtube.com"; null se não for um site
function limparSite(texto) {
  texto = texto.trim().toLowerCase();
  if (!texto) return null;
  try {
    const url = new URL(/^[a-z]+:\/\//.test(texto) ? texto : "http://" + texto);
    return url.hostname.replace(/^www\./, "") || null;
  } catch { return null; }
}

function deveBloquear(url, config) {
  let alvo;
  try { alvo = new URL(url); } catch { return false; }
  if (!/^https?:$/.test(alvo.protocol)) return false;
  const naLista = config.sites.some(s => alvo.hostname === s || alvo.hostname.endsWith("." + s));
  return config.modo === "permitir" ? !naLista : naLista;
}
