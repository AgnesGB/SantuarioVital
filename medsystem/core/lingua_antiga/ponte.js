/* Ponte da IA. A página da língua pede a IA com window.claude.use("sample")
   (é assim que ela funciona dentro do claude.ai). Aqui essa função passa a
   chamar o servidor local, que fala com a IA gratuita escolhida nas
   Configurações. Carrega antes do script da página. */
(function () {
  async function pedir(prompt, opts) {
    let r;
    try {
      r = await fetch((window.LA_BASE || "") + "/api/ia", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": window.LA_CSRF || "" },
        body: JSON.stringify({ prompt: String(prompt) }),
        signal: opts && opts.signal,
      });
    } catch (err) {
      const e = new Error("sem conexão");
      e.code = err && err.name === "AbortError" ? "cancelled" : "network";
      throw e;
    }
    const j = await r.json().catch(() => ({}));
    if (r.ok) return j.resultado;
    const c = j.codigo;
    const e = new Error(j.mensagem || "Erro");
    // Códigos que a página já sabe mostrar; o resto vira aviso do app.
    if (c === "rate_limited" || c === "invalid_json") { e.code = c; throw e; }
    e.code = "cancelled";
    if (window.__laAviso) {
      window.__laAviso(j.mensagem || "Não deu para traduzir agora.", ["nao_configurado", "chave", "modelo"].includes(c));
    }
    throw e;
  }
  window.claude = {
    use: async function (nome) {
      if (nome !== "sample") { const e = new Error("indisponível"); e.code = "not_declared"; throw e; }
      return { json: pedir, complete: pedir };
    },
  };
})();
