/* Grimório do Ritualista no Santuário: a seção "Meus rituais".
   Roda depois do script da página e usa as funções dela (parse, renderSeq, renderRite, RUNES, MODULES...),
   então um ritual escrito aqui é desenhado exatamente como os do livro. Salva em /grimorio/api/rituais. */
(function () {
  "use strict";
  if (typeof RUNES === "undefined" || typeof renderRite !== "function") return;   // página antiga ou quebrada

  const BASE = window.GR_BASE || "";
  const EU = window.GR_EU || {};
  const CATS = [["cmd", "Comando"], ["sen", "Sentido e Ser"], ["ele", "Elemento"], ["con", "Conceito"],
                ["ess", "Essência"], ["mun", "Mundo"]];
  const VIES = ["Akra", "Zeik", "Syrae", "Nyl", "Ytr", "Iria", "Aesh", "Zhae", "Orun"];
  const ESTRUTURA = [
    ["@", "abertura", "Aven Kor Fayel. Todo ritual começa com ela."],
    ["Ke", "Ke · quando", "Abre um gatilho. Depois vem o que ele espera, e então o parêntese."],
    ["(", "( então", "Começa o que acontece quando o gatilho dispara."],
    ["/", "/ senão", "Dentro do parêntese: o que acontece se o gatilho não disparar. Dentro do Dhe: o outro lado."],
    [")", ") fim", "Fecha o gatilho."],
    ["<", "< Dhe", "Dois efeitos ao mesmo tempo, poder dividido. Separe os dois com /."],
    [">", "> fim", "Fecha o Dhe."],
    ["‹palavra›", "‹palavra dita›", "Uma palavra falada em voz alta, como numa senha."],
    ["Tha", "Tha · marcação", "Aponta e encerra. Sem ela, o alvo é você."],
  ];
  const ROMANOS = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"];

  let rituais = [];
  let editando = null;      // id do ritual aberto no editor (null = novo)
  let sujo = false;
  let alvo = null;          // última caixa de frase que teve foco

  // ------------------------------------------------------------ API
  async function api(caminho, metodo, corpo) {
    const r = await fetch(BASE + "/api/" + caminho, {
      method: metodo || "GET", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": window.GR_CSRF || "" },
      body: corpo ? JSON.stringify(corpo) : undefined,
    });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.mensagem || "Não deu certo agora. Tente de novo.");
    return j;
  }

  // ------------------------------------------------------------ conversões
  function paraRito(d) {
    const nomes = d.camadas.map((c) => c.nome || "");
    return {
      c: "meus", n: d.nome, circ: d.circulo, mark: d.marca,
      layers: d.camadas.map((c) => [c.frase]),
      layerNames: nomes.some(Boolean) ? nomes.map((n, k) => n || "Camada " + ROMANOS[k + 1]) : undefined,
      read: d.leitura && d.leitura.length ? d.leitura : ["(sem leitura escrita)"],
      note: d.nota, err: d.erro,
    };
  }
  function doLivro(r) {
    return {
      nome: r.n + " (cópia)", circulo: r.circ, marca: r.mark || "",
      camadas: r.layers.map((L, k) => ({ nome: (r.layerNames || [])[k] || "", frase: L[0] })),
      leitura: r.read || [], nota: r.note || "", erro: r.err || "", compartilhado: false,
    };
  }

  // ------------------------------------------------------------ checagem da frase
  function avisos(frase) {
    const t = tokenize(frase), out = [];
    const desconhecidos = t.filter((k) => {
      if ("@()<>/".includes(k) && k.length === 1) return false;
      if (k[0] === "‹") return false;
      if (k[0] === "&") return !MODULES[k.slice(1)];
      if (k[0] === "%") return !VIES.includes(k.slice(1));
      if (k[0] === "$") return !PURPOSES[k.slice(1)];
      return !RUNES[k];
    });
    if (desconhecidos.length) out.push(["erro", "Não conheço: " + [...new Set(desconhecidos)].join(", ") + ". Confira a grafia (maiúscula na primeira letra)."]);
    const n = (x) => t.filter((k) => k === x).length;
    if (n("(") !== n(")")) out.push(["erro", "Parênteses desequilibrados: " + n("(") + " abrindo, " + n(")") + " fechando."]);
    if (n("<") !== n(">")) out.push(["erro", "Dhe desequilibrado: " + n("<") + " abrindo, " + n(">") + " fechando."]);
    if (n("Ke") !== n("(")) out.push(["erro", "Cada Ke precisa do seu parêntese: há " + n("Ke") + " Ke e " + n("(") + " parênteses."]);
    if (t.includes("Ro")) out.push(["aviso", "Neste livro o senão se escreve com / dentro do parêntese do Ke. Ro sozinho vira uma runa solta."]);
    if (t.includes("Dhe")) out.push(["aviso", "Para dois efeitos ao mesmo tempo use < A / B >. Dhe solto vira uma runa sem lados."]);
    if (t.length && !t.includes("Tha") && !t.some((k) => k[0] === "&")) out.push(["info", "Sem Tha: o alvo é você (lei III)."]);
    const runas = t.filter((k) => RUNES[k]).length;
    if (runas > 14) out.push(["aviso", runas + " runas numa camada. Curto é seguro (lei V): pense em dividir em camadas."]);
    if (t.filter((k) => k[0] === "&").length > 3) out.push(["aviso", "Mais de três módulos: o Mundo para de entender antes de chegar ao ritual."]);
    const ia = t.lastIndexOf("Aeon");
    if (ia >= 0 && t.slice(ia + 1).some((k) => RUNES[k] || k[0] === "&")) out.push(["aviso", "Aeon vem sempre por último na frase."]);
    return out;
  }

  // leitura literal, para servir de rascunho
  function literal(nodes) {
    const nome = (k) => (k[0] === "‹" ? "“" + k.slice(1, -1) + "”" : RUNES[k] ? RUNES[k][0].toLowerCase() : k);
    return nodes.map((n) => {
      if (n === "@") return "abertura";
      if (typeof n === "string" && n[0] === "&") return "módulo " + (MODULES[n.slice(1)] || {}).name;
      if (typeof n === "string" && n[0] === "%") return "viés de " + nome(n.slice(1));
      if (typeof n === "string" && n[0] === "$") return "propósito " + ((PURPOSES[n.slice(1)] || {}).name || n);
      if (typeof n === "string") return nome(n);
      if (n.ke) return "quando " + n.ke.map(nome).join(" ") + ": " + literal(n.lanes[0]) + (n.lanes[1] ? "; senão: " + literal(n.lanes[1]) : "");
      return "ao mesmo tempo: " + n.dhe.map(literal).join(" | ");
    }).join(" › ");
  }

  // ------------------------------------------------------------ montagem da seção
  const sec = document.createElement("section");
  sec.className = "chapter gr";
  sec.id = "meus";
  sec.innerHTML = `
    <header>
      <div class="num">GRIMÓRIO PESSOAL</div>
      <h2>Meus rituais</h2>
      <p class="intro">Escreva os seus rituais com as mesmas runas e a mesma notação deste livro. Eles ficam guardados no Santuário; só você vê, a menos que marque para compartilhar com os outros ocultistas. Qualquer ritual do livro pode ser copiado para cá e alterado.</p>
    </header>
    <div class="gr-bar">
      <button type="button" class="pill gr-forte" id="grNovo">+ Novo ritual</button>
      <span class="gr-status" id="grStatus" role="status"></span>
    </div>
    <div class="gr-editor" id="grEditor" hidden></div>
    <h3 class="sub-h">Escritos por mim</h3>
    <div class="gr-lista" id="grMeus"><p class="empty">Carregando…</p></div>
    <h3 class="sub-h">Compartilhados por outros ocultistas</h3>
    <div class="gr-lista" id="grOutros"></div>`;
  document.getElementById("leis").after(sec);
  const leisPill = document.querySelector('#chapNav a[href="#leis"]');
  if (leisPill) leisPill.insertAdjacentHTML("afterend", `<a class="pill gr-pill" href="#meus">✦ Meus rituais</a>`);

  const $ = (id) => document.getElementById(id);
  function status(txt, erro) {
    const s = $("grStatus");
    s.textContent = txt || "";
    s.classList.toggle("gr-erro", !!erro);
    if (txt && !erro) setTimeout(() => { if (s.textContent === txt) s.textContent = ""; }, 4000);
  }

  // ------------------------------------------------------------ lista
  function cartao(d) {
    const div = document.createElement("div");
    div.className = "gr-card";
    div.innerHTML = renderRite(paraRito(d));
    const art = div.querySelector(".rite");
    art.dataset.gr = d.id;
    const acoes = document.createElement("div");
    acoes.className = "gr-acoes";
    if (d.meu) {
      acoes.innerHTML = `${d.compartilhado ? '<span class="gr-tag">compartilhado</span>' : ""}
        <button type="button" class="pill" data-a="editar">Editar</button>
        <button type="button" class="pill" data-a="duplicar">Duplicar</button>
        <button type="button" class="pill gr-perigo" data-a="apagar">Apagar</button>`;
    } else {
      acoes.innerHTML = `<span class="gr-tag">por ${esc(d.autor)}</span>
        <button type="button" class="pill" data-a="duplicar">Copiar para os meus</button>`;
    }
    acoes.addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      if (b.dataset.a === "editar") abrirEditor(d, d.id);
      if (b.dataset.a === "duplicar") abrirEditor(Object.assign({}, d, { nome: d.nome + (d.meu ? " (cópia)" : ""), compartilhado: false }), null);
      if (b.dataset.a === "apagar") apagar(d);
    });
    art.appendChild(acoes);
    return div;
  }
  function desenharLista() {
    const meus = rituais.filter((d) => d.meu), outros = rituais.filter((d) => !d.meu);
    const m = $("grMeus"), o = $("grOutros");
    m.replaceChildren(...meus.map(cartao));
    o.replaceChildren(...outros.map(cartao));
    if (!meus.length) m.innerHTML = '<p class="empty">Nenhum ritual seu ainda. Comece por “Novo ritual” ou copie um do livro.</p>';
    if (!outros.length) o.innerHTML = '<p class="empty">Ninguém compartilhou um ritual ainda.</p>';
    annotateDom(m); annotateDom(o);
    reaplicarFiltro();
  }
  async function carregar() {
    try { rituais = await api("rituais"); desenharLista(); }
    catch (e) { $("grMeus").innerHTML = `<p class="empty">${esc(e.message)}</p>`; }
  }
  async function apagar(d) {
    if (!confirm(`Apagar “${d.nome}”? Não dá para desfazer.`)) return;
    try {
      await api("rituais/" + encodeURIComponent(d.id), "DELETE");
      rituais = rituais.filter((x) => x.id !== d.id);
      if (editando === d.id) fecharEditor(true);
      desenharLista(); status("Ritual apagado.");
    } catch (e) { status(e.message, true); }
  }
  function reaplicarFiltro() {
    const ativo = document.querySelector('#circNav button[aria-pressed="true"]');
    if (ativo && ativo.dataset.c !== "todos") filter(ativo.dataset.c);
    const prev = document.querySelector("#grPrevia .rite");
    if (prev) prev.hidden = false;
  }
  document.getElementById("circNav").addEventListener("click", () => setTimeout(reaplicarFiltro, 0));

  // ------------------------------------------------------------ editor
  function paleta() {
    const grupos = CATS.map(([cat, nome]) => {
      const runas = Object.keys(RUNES).filter((k) => RUNES[k][1] === cat);
      return `<div class="gr-grupo"><span class="gr-gnome">${nome}</span><div class="gr-runas">${runas.map((k) =>
        `<button type="button" class="chip ${cat}" data-t="${esc(k)}" title="${esc(k)}: ${esc(RUNES[k][0])}"><span class="r">${esc(k)}</span><span class="m">${esc(RUNES[k][0].toLowerCase())}</span></button>`).join("")}</div></div>`;
    }).join("");
    const est = ESTRUTURA.map(([t, rot, dica]) => `<button type="button" class="pill gr-est" data-t="${esc(t)}" title="${esc(dica)}">${esc(rot)}</button>`).join("");
    const opt = (lista) => lista.map(([v, n]) => `<option value="${esc(v)}">${esc(n)}</option>`).join("");
    return `<div class="gr-paleta">
      <div class="gr-grupo"><span class="gr-gnome">Estrutura</span><div class="gr-runas">${est}</div></div>
      <div class="gr-selects">
        <label>Módulo <select data-pre="&"><option value="">escolher…</option>${opt(Object.entries(MODULES).map(([k, v]) => [k, v.name]))}</select></label>
        <label>Viés de elemento <select data-pre="%"><option value="">escolher…</option>${opt(VIES.map((k) => [k, RUNES[k][0]]))}</select></label>
        <label>Propósito <select data-pre="$"><option value="">escolher…</option>${opt(Object.entries(PURPOSES).map(([k, v]) => [k, v.name]))}</select></label>
      </div>
      ${grupos}
    </div>`;
  }

  function linhaCamada(c, k) {
    const div = document.createElement("div");
    div.className = "gr-camada";
    div.innerHTML = `
      <div class="gr-camada-topo">
        <span class="gr-gnome">Camada ${ROMANOS[k + 1] || k + 1}</span>
        <input class="gr-in gr-cnome" placeholder="nome da camada (opcional), ex.: tirar-se da frase" maxlength="120">
        <button type="button" class="pill gr-perigo gr-tirar" title="Tirar esta camada">tirar</button>
      </div>
      <textarea class="gr-in gr-frase" rows="2" spellcheck="false" placeholder="@ Kyn Fay Aven Akra Tha"></textarea>
      <div class="seq gr-mini"></div>
      <ul class="gr-avisos"></ul>`;
    div.querySelector(".gr-cnome").value = c.nome || "";
    div.querySelector(".gr-frase").value = c.frase || "";
    return div;
  }
  function renumerar() {
    $("grCamadas").querySelectorAll(".gr-camada").forEach((el, k) => {
      el.querySelector(".gr-camada-topo .gr-gnome").textContent = "Camada " + (ROMANOS[k + 1] || k + 1);
    });
  }
  function atualizarCamada(el) {
    const frase = el.querySelector(".gr-frase").value;
    el.querySelector(".gr-mini").innerHTML = frase.trim() ? renderSeq(parse(frase)) : "";
    el.querySelector(".gr-avisos").innerHTML = avisos(frase).map(([t, m]) => `<li class="gr-${t}">${esc(m)}</li>`).join("");
  }

  function lerEditor() {
    const camadas = [...$("grCamadas").querySelectorAll(".gr-camada")].map((el) => ({
      nome: el.querySelector(".gr-cnome").value.trim(), frase: el.querySelector(".gr-frase").value.trim(),
    })).filter((c) => c.frase);
    return {
      nome: $("grNome").value.trim(), circulo: +$("grCirc").value, marca: $("grMarca").value.trim(),
      camadas, leitura: $("grLeitura").value.split("\n").map((s) => s.trim()).filter(Boolean),
      nota: $("grNota").value.trim(), erro: $("grErro").value.trim(), compartilhado: $("grComp").checked,
    };
  }
  let tPrevia = 0;
  function previa() {
    clearTimeout(tPrevia);
    tPrevia = setTimeout(() => {
      const d = lerEditor();
      const p = $("grPrevia");
      if (!d.camadas.length) { p.innerHTML = '<p class="empty">Escreva uma frase para ver o ritual como ele fica no livro.</p>'; return; }
      p.innerHTML = renderRite(paraRito(Object.assign({}, d, { nome: d.nome || "(sem nome)" })));
      annotateDom(p);
      const a = p.querySelector(".rite"); if (a) a.hidden = false;
    }, 120);
  }

  function abrirEditor(d, id) {
    if (sujo && !confirm("Há alterações não salvas no editor. Descartar?")) return;
    editando = id;
    d = d || { nome: "", circulo: 1, marca: "", camadas: [{ nome: "", frase: "@ " }], leitura: [], nota: "", erro: "", compartilhado: false };
    const ed = $("grEditor");
    ed.innerHTML = `
      <div class="gr-ed-topo"><h3>${id ? "Editando ritual" : "Novo ritual"}</h3></div>
      <div class="gr-linha">
        <label class="gr-campo gr-largo">Nome <input class="gr-in" id="grNome" maxlength="120" placeholder="Chama que não queima a mão"></label>
        <label class="gr-campo">Círculo <select class="gr-in" id="grCirc">${[1, 2, 3, 4, 5].map((c) => `<option value="${c}">${ROMANOS[c]}</option>`).join("")}</select></label>
      </div>
      <label class="gr-campo">Marque <input class="gr-in" id="grMarca" maxlength="300" placeholder="onde a mão traça as marcas: a lenha, a soleira, o alvo…"></label>
      <div class="gr-frases">
        <div>
          <div class="gr-gnome gr-titulo">Frases</div>
          <p class="gr-ajuda">Clique nas runas para escrever na camada onde o cursor está, ou digite direto. Notação: <b>@</b> abertura · <b>Ke</b> gatilho <b>( então / senão )</b> · <b>&lt; A / B &gt;</b> os dois ao mesmo tempo · <b>‹palavra›</b> dita · <b>&amp;</b>módulo · <b>%</b>viés · <b>$</b>propósito.</p>
          <div id="grCamadas"></div>
          <button type="button" class="pill" id="grMaisCamada">+ Camada</button>
        </div>
        ${paleta()}
      </div>
      <label class="gr-campo">Como o Mundo lê <span class="gr-dica">uma linha por passo</span>
        <textarea class="gr-in" id="grLeitura" rows="3"></textarea></label>
      <button type="button" class="pill" id="grLiteral" title="Escreve uma leitura runa por runa, para você reescrever com as suas palavras">Sugerir leitura literal</button>
      <label class="gr-campo">Nota do mestre <textarea class="gr-in" id="grNota" rows="2"></textarea></label>
      <label class="gr-campo">Erro de aprendiz <textarea class="gr-in" id="grErro" rows="2"></textarea></label>
      <label class="gr-check"><input type="checkbox" id="grComp"> Compartilhar com os outros ocultistas (eles podem ler e copiar, não alterar)</label>
      <div class="gr-gnome gr-titulo">Como fica no livro</div>
      <div id="grPrevia"></div>
      <div class="gr-botoes">
        <button type="button" class="pill gr-forte" id="grSalvar">Salvar</button>
        <button type="button" class="pill" id="grCancelar">Cancelar</button>
      </div>`;
    $("grNome").value = d.nome || "";
    $("grCirc").value = String(d.circulo || 1);
    $("grMarca").value = d.marca || "";
    $("grLeitura").value = (d.leitura || []).join("\n");
    $("grNota").value = d.nota || "";
    $("grErro").value = d.erro || "";
    $("grComp").checked = !!d.compartilhado;
    const cam = $("grCamadas");
    (d.camadas && d.camadas.length ? d.camadas : [{ nome: "", frase: "@ " }]).forEach((c, k) => cam.appendChild(linhaCamada(c, k)));
    cam.querySelectorAll(".gr-camada").forEach(atualizarCamada);
    alvo = cam.querySelector(".gr-frase");

    ed.hidden = false;
    sujo = false;
    previa();
    ed.scrollIntoView({ behavior: "smooth", block: "start" });
    setTimeout(() => $("grNome").focus({ preventScroll: true }), 300);
  }
  function fecharEditor(forcar) {
    if (!forcar && sujo && !confirm("Descartar as alterações?")) return;
    $("grEditor").hidden = true;
    $("grEditor").innerHTML = "";
    editando = null; sujo = false; alvo = null;
  }

  function inserir(t) {
    const ta = alvo && document.contains(alvo) ? alvo : $("grCamadas").querySelector(".gr-frase");
    if (!ta) return;
    const a = ta.selectionStart ?? ta.value.length, b = ta.selectionEnd ?? a, v = ta.value;
    const antes = v.slice(0, a), depois = v.slice(b);
    const pre = antes && !/\s$/.test(antes) ? " " : "", pos = " ";
    ta.value = antes + pre + t + pos + depois.replace(/^\s+/, "");
    let cursor = (antes + pre + t + pos).length;
    ta.focus();
    if (t === "‹palavra›") ta.setSelectionRange(cursor - 9, cursor - 2);   // seleciona "palavra" para digitar por cima
    else ta.setSelectionRange(cursor, cursor);
    ta.dispatchEvent(new Event("input", { bubbles: true }));
  }

  async function salvar() {
    const d = lerEditor();
    if (!d.nome) { status("Dê um nome ao ritual.", true); $("grNome").focus(); return; }
    if (!d.camadas.length) { status("Escreva a frase de pelo menos uma camada.", true); return; }
    const b = $("grSalvar"); b.disabled = true;
    try {
      const salvo = editando ? await api("rituais/" + encodeURIComponent(editando), "POST", d) : await api("rituais", "POST", d);
      rituais = [salvo, ...rituais.filter((x) => x.id !== salvo.id)];
      fecharEditor(true);
      desenharLista();
      status("Ritual salvo.");
      const art = document.querySelector(`#grMeus [data-gr="${CSS.escape(salvo.id)}"]`);
      if (art) art.scrollIntoView({ behavior: "smooth", block: "center" });
    } catch (e) { status(e.message, true); b.disabled = false; }
  }

  // eventos do editor (delegados, porque ele é refeito a cada abertura)
  const ed = $("grEditor");
  ed.addEventListener("input", (e) => {
    sujo = true;
    const cam = e.target.closest(".gr-camada");
    if (cam && e.target.classList.contains("gr-frase")) atualizarCamada(cam);
    previa();
  });
  ed.addEventListener("focusin", (e) => { if (e.target.classList.contains("gr-frase")) alvo = e.target; });
  ed.addEventListener("mousedown", (e) => { if (e.target.closest(".gr-paleta button")) e.preventDefault(); }); // não rouba o cursor
  ed.addEventListener("change", (e) => {
    const s = e.target.closest("select[data-pre]");
    if (s && s.value) { inserir(s.dataset.pre + s.value); s.value = ""; }
    else { sujo = true; previa(); }
  });
  ed.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    if (b.closest(".gr-paleta") && b.dataset.t) return inserir(b.dataset.t);
    if (b.id === "grMaisCamada") {
      const cam = $("grCamadas"), nova = linhaCamada({ nome: "", frase: "" }, cam.children.length);
      cam.appendChild(nova); alvo = nova.querySelector(".gr-frase"); alvo.focus(); sujo = true; return;
    }
    if (b.classList.contains("gr-tirar")) {
      const cam = $("grCamadas");
      if (cam.children.length > 1) { b.closest(".gr-camada").remove(); renumerar(); sujo = true; previa(); }
      return;
    }
    if (b.id === "grLiteral") {
      const camadas = lerEditor().camadas;
      const texto = camadas.map((c, k) => (camadas.length > 1 ? "Camada " + ROMANOS[k + 1] + ": " : "") + literal(parse(c.frase))).join("\n");
      const ta = $("grLeitura");
      if (!ta.value.trim() || confirm("Trocar a leitura que já está escrita pela literal?")) { ta.value = texto; sujo = true; previa(); }
      return;
    }
    if (b.id === "grSalvar") return salvar();
    if (b.id === "grCancelar") return fecharEditor(false);
  });
  $("grNovo").addEventListener("click", () => abrirEditor(null, null));
  window.addEventListener("beforeunload", (e) => { if (sujo) { e.preventDefault(); e.returnValue = ""; } });

  // ------------------------------------------------------------ "copiar" em cada ritual do livro
  RITES.forEach((r) => {
    if (r.c === "selados") return;
    const id = "r-" + r.n.toLowerCase().normalize("NFD").replace(/[^a-z0-9]+/g, "-");
    const art = document.getElementById(id);
    if (!art || art.querySelector(".gr-copiar")) return;
    const b = document.createElement("button");
    b.type = "button"; b.className = "pill gr-copiar"; b.textContent = "Copiar para meus rituais";
    b.addEventListener("click", () => abrirEditor(doLivro(r), null));
    const acoes = document.createElement("div");
    acoes.className = "gr-acoes"; acoes.appendChild(b);
    art.appendChild(acoes);
  });

  carregar();
})();
