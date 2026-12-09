/* Abas do app: Caderno (editor estilo Docs) e Configurações, a gaveta do caderno ao lado
   das lições, o botão "Salvar no caderno" do Tradutor, avisos e o sinal de vida do app. */
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const h = (s) => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const guardar = (k, v) => { try { localStorage.setItem(k, typeof v === "string" ? v : JSON.stringify(v)); } catch (e) {} };
  const ler = (k, padrao) => { try { const v = localStorage.getItem(k); return v === null ? padrao : v; } catch (e) { return padrao; } };

  // No Santuário a página mora em /lingua-antiga/: a base e o token CSRF vêm do Django.
  const BASE = window.LA_BASE || "";
  async function api(caminho, opcoes = {}) {
    const r = await fetch(BASE + caminho, { credentials: "same-origin", headers: { "Content-Type": "application/json", "X-CSRFToken": window.LA_CSRF || "" }, ...opcoes });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw Object.assign(new Error(j.mensagem || "Algo deu errado."), { codigo: j.codigo });
    return j;
  }
  const enviar = (caminho, dados, metodo = "POST", extra = {}) => api(caminho, { method: metodo, body: JSON.stringify(dados || {}), ...extra });

  // ------------------------------------------------------------ avisos
  const caixa = document.createElement("div");
  caixa.className = "la-avisos";
  caixa.setAttribute("role", "status");
  document.body.appendChild(caixa);
  function aviso(msg, comBotaoConfig, tipo) {
    const el = document.createElement("div");
    el.className = "la-aviso" + (tipo === "ok" ? " la-aviso-ok" : "");
    el.innerHTML = `<span>${h(msg)}</span>${comBotaoConfig ? '<button class="tab">Abrir Configurações</button>' : ""}<button class="la-x" aria-label="Fechar">×</button>`;
    const fechar = () => el.remove();
    el.querySelector(".la-x").onclick = fechar;
    const b = el.querySelector(".tab");
    if (b) b.onclick = () => { fechar(); abrir("config"); };
    caixa.appendChild(el);
    setTimeout(fechar, comBotaoConfig ? 12000 : 4500);
  }
  window.__laAviso = aviso;

  const nav = $("nav[role=tablist]") || $("nav");
  const saida = $("#out");
  const busca = $("#q");
  if (!nav || !saida) return;
  const altNav = () => document.documentElement.style.setProperty("--la-nav-h", nav.offsetHeight + "px");
  altNav();
  window.addEventListener("resize", altNav);

  // ============================================================ dados do caderno
  const Cad = {
    notas: [],
    pronto: null,
    carregar(forcar) {
      if (!this.pronto || forcar) this.pronto = api("/api/notas").then((n) => (this.notas = n)).catch((e) => { aviso(e.message); this.notas = []; });
      return this.pronto;
    },
    achar(id) { return this.notas.find((n) => n.id === id); },
    async criar(dados) {
      const n = await enviar("/api/notas", { titulo: "", texto: "", html: "", etiquetas: [], ...dados });
      this.notas.unshift(n);
      return n;
    },
    async salvar(id, dados, sair) {
      const n = await enviar("/api/notas/" + encodeURIComponent(id), dados, "POST", sair ? { keepalive: true } : {});
      const i = this.notas.findIndex((x) => x.id === n.id);
      if (i >= 0) this.notas.splice(i, 1);
      this.notas.unshift(n);
      return n;
    },
    async apagar(id) {
      await api("/api/notas/" + encodeURIComponent(id), { method: "DELETE" });
      this.notas = this.notas.filter((x) => x.id !== id);
    },
  };

  // ============================================================ limpeza e conversão do HTML
  const TAGS = new Set(["P", "BR", "B", "STRONG", "I", "EM", "U", "S", "STRIKE", "H1", "H2", "H3", "UL", "OL", "LI", "BLOCKQUOTE", "SPAN", "TABLE", "THEAD", "TBODY", "TR", "TD", "TH", "HR", "DIV", "SUB", "SUP"]);
  const FORA = new Set(["SCRIPT", "STYLE", "IFRAME", "OBJECT", "EMBED", "SVG", "MATH", "TEMPLATE", "IMG", "VIDEO", "AUDIO", "INPUT", "BUTTON", "TEXTAREA", "SELECT", "FORM", "LINK", "META", "TITLE", "HEAD", "NOSCRIPT"]);
  const BLOCO = /^(P|DIV|H1|H2|H3|UL|OL|LI|BLOCKQUOTE|TABLE|HR)$/;

  function limparHTML(html, colado) {
    const t = document.createElement("template");
    t.innerHTML = html || "";
    (function anda(no) {
      for (const f of [...no.childNodes]) {
        if (f.nodeType === 3) continue;
        if (f.nodeType !== 1) { f.remove(); continue; }
        if (FORA.has(f.tagName)) { f.remove(); continue; }
        anda(f);
        if (!TAGS.has(f.tagName)) { f.replaceWith(...f.childNodes); continue; }
        const classes = (f.getAttribute("class") || "").split(/\s+/);
        for (const a of [...f.attributes]) {
          const n = a.name.toLowerCase();
          if (n === "style" && !colado) {
            const st = [];
            for (const p of ["color", "background-color", "text-align"]) {
              const v = f.style.getPropertyValue(p);
              if (v && !/url|expression|var\(/i.test(v)) st.push(`${p}:${v}`);
            }
            st.length ? f.setAttribute("style", st.join(";")) : f.removeAttribute("style");
          } else if (n !== "colspan" && n !== "rowspan") f.removeAttribute(a.name);
        }
        const manter = [];
        if (classes.some((c) => c === "la-runa" || c === "ex" || c === "w")) manter.push("la-runa");
        if (f.tagName === "UL" && classes.includes("la-check")) manter.push("la-check");
        if (f.tagName === "LI" && classes.includes("feito")) manter.push("feito");
        if (manter.length) f.setAttribute("class", manter.join(" "));
        if (f.tagName === "SPAN" && !f.attributes.length) { f.replaceWith(...f.childNodes); continue; }
        if (f.tagName === "DIV") {
          if ([...f.children].some((c) => BLOCO.test(c.tagName))) f.replaceWith(...f.childNodes);
          else { const p = document.createElement("p"); p.append(...f.childNodes); for (const a of f.attributes) p.setAttribute(a.name, a.value); f.replaceWith(p); }
        }
      }
    })(t.content);
    return t.innerHTML;
  }

  const textoParaHTML = (t) => String(t || "").split(/\n/).map((l) => `<p>${l.trim() ? h(l) : "<br>"}</p>`).join("");
  const htmlDaNota = (n) => limparHTML(n.html ? n.html : textoParaHTML(n.texto));

  function paraMarkdown(html) {
    const t = document.createElement("template");
    t.innerHTML = html;
    const inline = (no) => {
      let s = "";
      for (const f of no.childNodes) {
        if (f.nodeType === 3) { s += f.textContent.replace(/ /g, " ").replace(/​/g, ""); continue; }
        if (f.nodeType !== 1) continue;
        const d = inline(f), tg = f.tagName;
        if (tg === "BR") s += "  \n";
        else if (!d.trim()) s += d;
        else if (tg === "B" || tg === "STRONG") s += `**${d}**`;
        else if (tg === "I" || tg === "EM") s += `*${d}*`;
        else if (tg === "S" || tg === "STRIKE") s += `~~${d}~~`;
        else if (f.classList.contains("la-runa")) s += "`" + d + "`";
        else s += d;
      }
      return s;
    };
    const lista = (ul, nivel) => {
      let out = "", i = 1;
      const check = ul.classList.contains("la-check");
      for (const li of ul.children) {
        if (li.tagName === "UL" || li.tagName === "OL") { out += lista(li, nivel + 1); continue; }
        if (li.tagName !== "LI") continue;
        const sub = [...li.children].filter((c) => c.tagName === "UL" || c.tagName === "OL");
        const c = li.cloneNode(true);
        c.querySelectorAll(":scope > ul, :scope > ol").forEach((x) => x.remove());
        const marca = ul.tagName === "OL" ? `${i++}.` : check ? (li.classList.contains("feito") ? "- [x]" : "- [ ]") : "-";
        out += "  ".repeat(nivel) + marca + " " + inline(c).trim() + "\n";
        sub.forEach((s) => (out += lista(s, nivel + 1)));
      }
      return out;
    };
    const tabela = (tb) => {
      const linhas = [...tb.querySelectorAll("tr")].map((tr) => "| " + [...tr.children].map((td) => inline(td).trim().replace(/\|/g, "\\|")).join(" | ") + " |");
      if (!linhas.length) return "";
      const n = tb.querySelector("tr").children.length;
      linhas.splice(1, 0, "|" + " --- |".repeat(n));
      return linhas.join("\n");
    };
    const blocos = (no) => {
      let out = "";
      for (const f of no.childNodes) {
        if (f.nodeType === 3) { if (f.textContent.trim()) out += f.textContent.trim() + "\n\n"; continue; }
        if (f.nodeType !== 1) continue;
        const tg = f.tagName;
        if (/^H[1-3]$/.test(tg)) out += "#".repeat(+tg[1] + 2) + " " + inline(f).trim() + "\n\n";
        else if (tg === "BLOCKQUOTE") out += blocos(f).trim().split("\n").map((l) => "> " + l).join("\n") + "\n\n";
        else if (tg === "UL" || tg === "OL") out += lista(f, 0) + "\n";
        else if (tg === "HR") out += "---\n\n";
        else if (tg === "TABLE") out += tabela(f) + "\n\n";
        else out += inline(f).trim() + "\n\n";
      }
      return out;
    };
    return blocos(t.content).replace(/\n{3,}/g, "\n\n").trim();
  }

  // ============================================================ editor estilo Docs
  const ICO = {
    desfazer: '<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>',
    refazer: '<path d="m15 14 5-5-5-5"/><path d="M20 9H9.5a5.5 5.5 0 0 0 0 11H13"/>',
    lista: '<circle cx="4.5" cy="6.5" r="1.3"/><circle cx="4.5" cy="12" r="1.3"/><circle cx="4.5" cy="17.5" r="1.3"/><path d="M9 6.5h11M9 12h11M9 17.5h11"/>',
    numeros: '<path d="M9 6.5h11M9 12h11M9 17.5h11"/><path d="M3.5 5 5 4v5M3.2 14.2c.3-.8 2.6-.9 2.6.4 0 1-2.6 2-2.6 3.4h2.8"/>',
    check: '<rect x="3" y="4" width="6" height="6" rx="1"/><path d="m3.8 16.5 1.6 1.6 3-3.2M12 7h9M12 17h9"/>',
    esq: '<path d="M4 6h16M4 10h10M4 14h16M4 18h10"/>',
    centro: '<path d="M4 6h16M7 10h10M4 14h16M7 18h10"/>',
    dir: '<path d="M4 6h16M10 10h10M4 14h16M10 18h10"/>',
    recuo: '<path d="M11 6h9M11 12h9M11 18h9M4 9l3 3-3 3"/>',
    desrecuo: '<path d="M11 6h9M11 12h9M11 18h9M7 9l-3 3 3 3"/>',
    tabela: '<rect x="3.5" y="5" width="17" height="14" rx="1.5"/><path d="M3.5 10h17M3.5 14.5h17M10 5v14"/>',
    linha: '<path d="M3 12h18"/>',
    limpar: '<path d="M6 5h12M12 5l-3 14M15 13l5 5M20 13l-5 5"/>',
    marca: '<path d="m14 4 6 6-8 8H8v-4z"/><path d="M4 21h8"/>',
  };
  const ico = (n) => `<svg viewBox="0 0 24 24" aria-hidden="true">${ICO[n]}</svg>`;
  const CORES = [["", "Automática"], ["#C2410C", "Laranja"], ["#B91C1C", "Vermelho"], ["#A16207", "Ocre"], ["#15803D", "Verde"], ["#0E7490", "Azul-petróleo"], ["#1D4ED8", "Azul"], ["#7E22CE", "Roxo"], ["#6B7280", "Cinza"]];
  const MARCAS = [["", "Nenhum"], ["rgba(250,204,21,.45)", "Amarelo"], ["rgba(74,222,128,.38)", "Verde"], ["rgba(96,165,250,.40)", "Azul"], ["rgba(244,114,182,.40)", "Rosa"], ["rgba(192,132,252,.42)", "Roxo"], ["rgba(251,146,60,.42)", "Laranja"]];

  function criarEditor(host, { aoMudar, compacto } = {}) {
    const bt = (cmd, titulo, conteudo, extra = "") => `<button type="button" class="la-b" data-c="${cmd}" title="${h(titulo)}" aria-label="${h(titulo)}"${extra}>${conteudo}</button>`;
    const sep = '<span class="la-sep"></span>';
    host.innerHTML = `<div class="la-barra-ed${compacto ? " la-compacto" : ""}" role="toolbar" aria-label="Formatação">
        ${bt("undo", "Desfazer (Ctrl+Z)", ico("desfazer"))}${bt("redo", "Refazer (Ctrl+Y)", ico("refazer"))}${sep}
        <select class="la-estilo" aria-label="Estilo do parágrafo" title="Estilo do parágrafo (Ctrl+Alt+0 a 3)">
          <option value="p">Texto normal</option><option value="h1">Título 1</option><option value="h2">Título 2</option><option value="h3">Título 3</option><option value="blockquote">Citação</option>
        </select>${sep}
        ${bt("bold", "Negrito (Ctrl+B)", "<b>N</b>")}${bt("italic", "Itálico (Ctrl+I)", "<i>I</i>")}${bt("underline", "Sublinhado (Ctrl+U)", "<u>S</u>")}${bt("strikeThrough", "Tachado (Alt+Shift+5)", "<s>T</s>")}
        <span class="la-menu"><button type="button" class="la-b la-cor" data-m="cor" title="Cor do texto" aria-label="Cor do texto">A<i></i></button><span class="la-pop" data-pop="cor" hidden>${CORES.map(([c, n]) => `<button type="button" class="la-amostra" data-cor="${c}" title="${n}" style="${c ? `background:${c}` : ""}">${c ? "" : "×"}</button>`).join("")}</span></span>
        <span class="la-menu"><button type="button" class="la-b" data-m="marca" title="Marca-texto" aria-label="Marca-texto">${ico("marca")}</button><span class="la-pop" data-pop="marca" hidden>${MARCAS.map(([c, n]) => `<button type="button" class="la-amostra" data-marca="${c}" title="${n}" style="${c ? `background:${c}` : ""}">${c ? "" : "×"}</button>`).join("")}</span></span>
        ${bt("runa", "Estilo língua antiga (Ctrl+E)", '<span class="la-runa-ico">ᚱ</span>')}${sep}
        ${bt("insertUnorderedList", "Lista com marcadores (Ctrl+Shift+8)", ico("lista"))}${bt("insertOrderedList", "Lista numerada (Ctrl+Shift+7)", ico("numeros"))}${bt("checklist", "Lista de tarefas (Ctrl+Shift+9)", ico("check"))}
        ${bt("outdent", "Diminuir recuo (Shift+Tab)", ico("desrecuo"))}${bt("indent", "Aumentar recuo (Tab)", ico("recuo"))}${sep}
        ${bt("justifyLeft", "Alinhar à esquerda", ico("esq"))}${bt("justifyCenter", "Centralizar", ico("centro"))}${bt("justifyRight", "Alinhar à direita", ico("dir"))}${sep}
        ${bt("tabela", "Inserir tabela", ico("tabela"))}${bt("linhaTab", "Adicionar linha à tabela", "+ linha", " hidden")}${bt("insertHorizontalRule", "Linha divisória", ico("linha"))}${bt("removeFormat", "Limpar formatação (Ctrl+\\)", ico("limpar"))}
      </div>
      <div class="la-ed-area" contenteditable="true" spellcheck="true" lang="pt-BR" role="textbox" aria-multiline="true" aria-label="Texto da nota" data-vazio="Escreva aqui… Dica: comece uma linha com # para título, - para lista, [] para tarefa."></div>`;
    const barra = $(".la-barra-ed", host), ed = $(".la-ed-area", host), estilo = $(".la-estilo", host);
    let faixa = null;

    const dentro = (n) => !!n && (n === ed || ed.contains(n));
    const noSel = () => { const s = getSelection(); return s.rangeCount && dentro(s.anchorNode) ? (s.anchorNode.nodeType === 1 ? s.anchorNode : s.anchorNode.parentElement) : null; };
    const guardarSel = () => { const s = getSelection(); if (s.rangeCount && dentro(s.anchorNode)) faixa = s.getRangeAt(0).cloneRange(); };
    const restaurarSel = () => { ed.focus(); if (faixa && dentro(faixa.startContainer)) { const s = getSelection(); s.removeAllRanges(); s.addRange(faixa); } };
    const vazio = () => ed.classList.toggle("la-vazio-ed", !ed.textContent.replace(/​/g, "").trim() && !ed.querySelector("li,hr,table"));
    // O Chrome às vezes põe listas e tabelas dentro de <p>; tira o <p> de volta sem perder o cursor.
    function arrumar() {
      const ruins = [...ed.querySelectorAll("p")].filter((p) => [...p.children].some((c) => /^(UL|OL|TABLE|BLOCKQUOTE|H1|H2|H3|P|DIV|HR)$/.test(c.tagName)));
      if (!ruins.length) return;
      const s = getSelection(), ancora = s.rangeCount ? [s.anchorNode, s.anchorOffset] : null;
      ruins.forEach((p) => { [...p.childNodes].forEach((c) => { if (c.nodeName === "BR" || (c.nodeType === 3 && !c.textContent.trim())) c.remove(); }); p.replaceWith(...p.childNodes); });
      if (ancora && ancora[0] && ed.contains(ancora[0])) {
        const r = document.createRange();
        r.setStart(ancora[0], Math.min(ancora[1], ancora[0].nodeType === 3 ? ancora[0].length : ancora[0].childNodes.length));
        r.collapse(true); s.removeAllRanges(); s.addRange(r); guardarSel();
      }
    }
    const mudou = () => { arrumar(); vazio(); atualizar(); aoMudar && aoMudar(); };
    const exec = (c, v = null) => { restaurarSel(); document.execCommand("styleWithCSS", false, true); document.execCommand(c, false, v); guardarSel(); mudou(); };

    function atualizar() {
      const n = noSel();
      if (!n) return;
      ["bold", "italic", "underline", "strikeThrough", "insertUnorderedList", "insertOrderedList", "justifyCenter", "justifyRight"].forEach((c) => {
        const b = barra.querySelector(`[data-c="${c}"]`);
        let on = false;
        try { on = document.queryCommandState(c); } catch (e) {}
        if (c === "insertUnorderedList" && n.closest("ul.la-check")) on = false;
        if (b) b.setAttribute("aria-pressed", String(on));
      });
      barra.querySelector('[data-c="checklist"]').setAttribute("aria-pressed", String(!!n.closest("ul.la-check")));
      barra.querySelector('[data-c="runa"]').setAttribute("aria-pressed", String(!!n.closest(".la-runa")));
      const bl = n.closest("h1,h2,h3,blockquote");
      estilo.value = bl && dentro(bl) ? bl.tagName.toLowerCase() : "p";
      barra.querySelector('[data-c="linhaTab"]').hidden = !n.closest("table");
    }

    function blocoAtual() {
      let n = noSel();
      while (n && n !== ed && !BLOCO.test(n.tagName)) n = n.parentElement;
      return n && n !== ed ? n : null;
    }
    function checklist() {
      restaurarSel();
      let n = noSel(), ul = n && n.closest("ul,ol");
      if (ul && !dentro(ul)) ul = null;
      if (ul && ul.tagName === "UL" && ul.classList.contains("la-check")) { ul.classList.remove("la-check"); return mudou(); }
      if (!ul || ul.tagName === "OL") { document.execCommand("insertUnorderedList"); n = noSel(); ul = n && n.closest("ul"); }
      if (ul) ul.classList.add("la-check");
      guardarSel();
      mudou();
    }
    function runa() {
      restaurarSel();
      const n = noSel(), dentroRuna = n && n.closest(".la-runa");
      if (dentroRuna) { dentroRuna.replaceWith(...dentroRuna.childNodes); return mudou(); }
      const t = getSelection().toString();
      document.execCommand("insertHTML", false, t ? `<span class="la-runa">${h(t)}</span>​` : '<span class="la-runa">​</span>');
      guardarSel();
      mudou();
    }
    function tabela() {
      exec("insertHTML", "<table><tbody><tr><th>Palavra</th><th>Tradução</th></tr><tr><td><br></td><td><br></td></tr><tr><td><br></td><td><br></td></tr></tbody></table><p><br></p>");
    }
    function linhaTab() {
      restaurarSel();
      const n = noSel(), tr = n && n.closest("tr");
      if (!tr) return;
      const nova = document.createElement("tr");
      for (let i = 0; i < tr.children.length; i++) { const td = document.createElement("td"); td.innerHTML = "<br>"; nova.appendChild(td); }
      tr.after(nova);
      const r = document.createRange(); r.setStart(nova.firstChild, 0); r.collapse(true);
      const s = getSelection(); s.removeAllRanges(); s.addRange(r);
      guardarSel(); mudou();
    }
    const acoes = { checklist, runa, tabela, linhaTab };
    const fecharPops = () => barra.querySelectorAll(".la-pop").forEach((p) => (p.hidden = true));

    barra.addEventListener("mousedown", (e) => { if (e.target.closest("button")) e.preventDefault(); });
    barra.addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      if (b.dataset.m) {
        const pop = barra.querySelector(`[data-pop="${b.dataset.m}"]`), abrirPop = pop.hidden;
        fecharPops();
        pop.hidden = !abrirPop;
        return;
      }
      if ("cor" in b.dataset) { fecharPops(); return exec("foreColor", b.dataset.cor || getComputedStyle(ed).color); }
      if ("marca" in b.dataset) { fecharPops(); return exec("hiliteColor", b.dataset.marca || "transparent"); }
      const c = b.dataset.c;
      if (acoes[c]) return acoes[c]();
      exec(c);
    });
    document.addEventListener("mousedown", (e) => { if (!e.target.closest || !e.target.closest(".la-menu")) fecharPops(); });
    estilo.addEventListener("change", () => exec("formatBlock", estilo.value));

    document.addEventListener("selectionchange", () => { if (dentro(getSelection().anchorNode)) { guardarSel(); atualizar(); } });
    ed.addEventListener("input", (e) => {
      if (e.inputType === "insertText" && e.data === " ") autoformatar();
      mudou();
    });
    function autoformatar() {
      const b = blocoAtual();
      if (!b || !/^(P|DIV)$/.test(b.tagName)) return;
      const t = b.textContent.replace(/ /g, " ");
      const cursorEm = (no) => { const r = document.createRange(); r.setStart(no, 0); r.collapse(true); const s = getSelection(); s.removeAllRanges(); s.addRange(r); guardarSel(); };
      // Lista: troca o parágrafo inteiro, senão o navegador põe a lista dentro do <p>.
      const lista = (tag, cls) => () => {
        const l = document.createElement(tag); if (cls) l.className = cls;
        const li = document.createElement("li"); li.innerHTML = "<br>"; l.appendChild(li);
        b.replaceWith(l); cursorEm(li);
      };
      const bloco = (tag) => () => document.execCommand("formatBlock", false, tag);
      const regras = [[/^# $/, bloco("h1")], [/^## $/, bloco("h2")], [/^### $/, bloco("h3")], [/^> $/, bloco("blockquote")],
        [/^[-*] $/, lista("ul")], [/^1[.)] $/, lista("ol")], [/^\[\] $/, lista("ul", "la-check")]];
      for (const [re, fazer] of regras) {
        if (!re.test(t)) continue;
        b.innerHTML = "<br>";
        cursorEm(b);
        fazer();
        return;
      }
    }
    ed.addEventListener("keydown", (e) => {
      const ctrl = e.ctrlKey || e.metaKey;
      if (e.key === "Tab") {
        e.preventDefault();
        const n = noSel(), td = n && n.closest("td,th");
        if (td) {
          const cels = [...td.closest("table").querySelectorAll("td,th")], i = cels.indexOf(td) + (e.shiftKey ? -1 : 1);
          if (i >= 0 && i < cels.length) { const r = document.createRange(); r.selectNodeContents(cels[i]); r.collapse(false); const s = getSelection(); s.removeAllRanges(); s.addRange(r); guardarSel(); }
          else if (i >= cels.length) linhaTab();
          return;
        }
        if (n && n.closest("li")) return exec(e.shiftKey ? "outdent" : "indent");
        if (!e.shiftKey) document.execCommand("insertText", false, "\t");
        return;
      }
      if (ctrl && e.shiftKey && e.code === "Digit7") { e.preventDefault(); return exec("insertOrderedList"); }
      if (ctrl && e.shiftKey && e.code === "Digit8") { e.preventDefault(); return exec("insertUnorderedList"); }
      if (ctrl && e.shiftKey && e.code === "Digit9") { e.preventDefault(); return checklist(); }
      if (e.altKey && e.shiftKey && e.code === "Digit5") { e.preventDefault(); return exec("strikeThrough"); }
      if (ctrl && e.altKey && /^Digit[0-3]$/.test(e.code)) { e.preventDefault(); return exec("formatBlock", ["p", "h1", "h2", "h3"][+e.code.slice(-1)]); }
      if (ctrl && !e.shiftKey && !e.altKey && e.key.toLowerCase() === "e") { e.preventDefault(); return runa(); }
      if (ctrl && e.key === "\\") { e.preventDefault(); return exec("removeFormat"); }
      if (ctrl && !e.shiftKey && e.key.toLowerCase() === "y") { e.preventDefault(); return exec("redo"); }
    });
    ed.addEventListener("click", (e) => {
      const li = e.target.closest && e.target.closest("ul.la-check > li");
      if (li && e.clientX - li.getBoundingClientRect().left < 24) { li.classList.toggle("feito"); mudou(); }
    });
    ed.addEventListener("paste", (e) => {
      e.preventDefault();
      const cd = e.clipboardData, html = cd.getData("text/html");
      if (html) document.execCommand("insertHTML", false, limparHTML(html.replace(/^[\s\S]*<body[^>]*>|<\/body>[\s\S]*$/gi, ""), true));
      else document.execCommand("insertText", false, cd.getData("text/plain"));
      mudou();
    });
    ed.addEventListener("focus", () => document.execCommand("defaultParagraphSeparator", false, "p"));

    return {
      el: ed,
      definir(html) { ed.innerHTML = html || "<p><br></p>"; faixa = null; vazio(); },
      html() { return ed.innerHTML; },
      texto() { return ed.innerText.replace(/​/g, ""); },
      palavras() { return (ed.innerText.match(/\S+/g) || []).length; },
      focar(fim) {
        ed.focus();
        if (fim) { const r = document.createRange(); r.selectNodeContents(ed); r.collapse(false); const s = getSelection(); s.removeAllRanges(); s.addRange(r); }
      },
      citar(texto, origem) {
        const linhas = texto.trim().split(/\n+/).map((l) => h(l.trim())).filter(Boolean).join("<br>");
        const q = document.createElement("blockquote");
        q.innerHTML = linhas + (origem ? `<br><span style="color:#6B7280">— ${h(origem)}</span>` : "");
        const p = document.createElement("p"); p.innerHTML = "<br>";
        if (ed.children.length === 1 && !ed.textContent.trim()) ed.innerHTML = "";
        ed.append(q, p);
        this.focar(true);
        q.scrollIntoView({ block: "nearest" });
        mudou();
      },
    };
  }

  // Salvamento com espera, um por editor aberto.
  function criarSalvador(statusEl, palavras) {
    let timer = null, pend = null;
    const status = (t) => { const el = statusEl(); if (el) el.textContent = t; };
    const hora = (iso) => (iso ? iso.slice(11, 16) : "");
    const contar = () => { const n = palavras(); return n ? ` · ${n} ${n === 1 ? "palavra" : "palavras"}` : ""; };
    const s = {
      agendar(id, coletar) { pend = { id, coletar }; status("Salvando…" + contar()); clearTimeout(timer); timer = setTimeout(s.agora, 700); },
      async agora(sair) {
        clearTimeout(timer); timer = null;
        if (!pend) return;
        const { id, coletar } = pend; pend = null;
        try { const n = await Cad.salvar(id, coletar(), sair); status("Salvo às " + hora(n.alterada) + contar()); return n; }
        catch (e) { status("Não salvou: " + e.message); }
      },
      pronto(n) { status((n && n.alterada ? "Salvo às " + hora(n.alterada) : "") + contar()); },
    };
    return s;
  }

  const etiquetasDe = (v) => v.split(",").map((s) => s.trim()).filter(Boolean);

  // ============================================================ abas do app
  function criarAba(id, rotulo) {
    const b = document.createElement("button");
    b.className = "tab";
    b.setAttribute("role", "tab");
    b.setAttribute("aria-selected", "false");
    b.dataset.la = id;
    b.textContent = rotulo;
    b.addEventListener("click", () => abrir(id));
    nav.insertBefore(b, busca && busca.parentNode === nav ? busca : null);
  }
  criarAba("caderno", "Caderno");
  criarAba("config", "Configurações");

  let abaApp = null;
  let cad, gav;
  async function abrir(id) {
    if (abaApp === "caderno") await cad.sair();
    await gav.salvarAgora();
    abaApp = id;
    nav.querySelectorAll(".tab").forEach((x) => x.setAttribute("aria-selected", String(x.dataset.la === id)));
    if (busca) busca.hidden = true;
    gav.atualizarVisivel();
    if (id === "caderno") cad.ver();
    else configVer();
  }
  // Clicou numa aba da página: o app sai de cena.
  nav.addEventListener("click", (e) => {
    const b = e.target.closest(".tab");
    if (!b || b.dataset.la) return;
    if (abaApp === "caderno") cad.sair();
    abaApp = null;
    gav.atualizarVisivel();
  }, true);

  // ============================================================ aba Caderno
  cad = (() => {
    let atual = null, filtro = "", ed = null, sv = null;

    async function ver() {
      saida.innerHTML = `<section class="la-cad">
        <aside class="la-lista">
          <button class="tab la-nova" id="laNova">+ Nova nota</button>
          <input id="laBusca" type="search" placeholder="Buscar no caderno" aria-label="Buscar no caderno">
          <div id="laItens" class="la-itens"><p class="m">Carregando…</p></div>
          <div class="la-rodape"><button class="chipx" id="laExport">Exportar .md</button></div>
        </aside>
        <article class="la-doc" id="laDoc"></article>
      </section>`;
      $("#laNova").onclick = nova;
      $("#laBusca").oninput = (e) => { filtro = e.target.value.trim(); lista(); };
      $("#laExport").onclick = exportar;
      await Cad.carregar(true);
      if (!atual || !Cad.achar(atual)) atual = Cad.notas[0] ? Cad.notas[0].id : null;
      lista();
      doc();
    }

    function lista() {
      const el = $("#laItens");
      if (!el) return;
      const sem = (s) => s.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
      const f = sem(filtro);
      const vis = Cad.notas.filter((n) => !f || sem(`${n.titulo} ${n.texto} ${(n.etiquetas || []).join(" ")}`).includes(f));
      if (!Cad.notas.length) { el.innerHTML = `<p class="m">Nenhuma nota ainda. Crie uma, salve uma tradução pelo Tradutor ou anote ao lado de uma lição.</p>`; return; }
      if (!vis.length) { el.innerHTML = `<p class="m">Nada encontrado.</p>`; return; }
      el.innerHTML = vis.map((n) => `<button class="la-item" data-id="${h(n.id)}"${n.id === atual ? ' aria-current="true"' : ""}>
          <b>${h(n.titulo || "(sem título)")}</b>
          <span class="m">${h((n.texto || "").replace(/\s+/g, " ").slice(0, 70))}</span>
          <span class="la-data">${h((n.alterada || "").slice(0, 16).replace("T", " "))}${(n.etiquetas || []).length ? " · " + h(n.etiquetas.join(", ")) : ""}</span>
        </button>`).join("");
      el.querySelectorAll(".la-item").forEach((b) => (b.onclick = async () => { if (sv) await sv.agora(); atual = b.dataset.id; lista(); doc(); }));
    }

    function doc() {
      const box = $("#laDoc");
      if (!box) return;
      const n = Cad.achar(atual);
      if (!n) {
        ed = sv = null;
        box.innerHTML = `<div class="la-vazio"><h2>Caderno</h2><p>Anote palavras novas, frases, ideias de lore, dúvidas de gramática. Tudo fica salvo no seu computador, na pasta de dados do app.</p><p class="m">Nas lições, o botão <b>Caderno</b> na borda direita abre suas notas do lado, sem sair da aula.</p><button class="tab" id="laNova2">+ Nova nota</button></div>`;
        $("#laNova2").onclick = nova;
        return;
      }
      box.innerHTML = `<div class="la-doc-topo">
          <input id="laTitulo" class="la-titulo" placeholder="Documento sem título" value="${h(n.titulo)}" aria-label="Título">
          <input id="laTags" class="la-tags" placeholder="etiquetas, separadas por vírgula" value="${h((n.etiquetas || []).join(", "))}" aria-label="Etiquetas">
        </div>
        <div id="laEdHost" class="la-ed-host"></div>
        <div class="la-rodape-doc"><span class="m" id="laStatus"></span><span class="la-acoes"><button class="chipx" id="laCopiar" title="Copiar a nota como Markdown">Copiar .md</button><button class="chipx" id="laApagar">Apagar nota</button></span></div>`;
      ed = criarEditor($("#laEdHost"), { aoMudar: agendar });
      ed.definir(htmlDaNota(n));
      sv = criarSalvador(() => $("#laStatus"), () => ed.palavras());
      sv.pronto(n);
      $("#laTitulo").oninput = agendar;
      $("#laTags").oninput = agendar;
      $("#laTitulo").onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); ed.focar(); } };
      $("#laCopiar").onclick = async () => { try { await navigator.clipboard.writeText(paraMarkdown(ed.html())); aviso("Nota copiada como Markdown.", false, "ok"); } catch (e) { aviso("Não deu para copiar."); } };
      $("#laApagar").onclick = async () => {
        if (!confirm(`Apagar a nota "${n.titulo || "(sem título)"}"? Não dá para desfazer.`)) return;
        sv = null;
        try { await Cad.apagar(n.id); } catch (e) { return aviso(e.message); }
        atual = Cad.notas[0] ? Cad.notas[0].id : null;
        lista(); doc();
      };
    }

    function agendar() {
      if (!sv || !ed) return;
      const id = atual;
      sv.agendar(id, () => ({ titulo: $("#laTitulo").value, etiquetas: etiquetasDe($("#laTags").value), html: ed.html(), texto: ed.texto() }));
      clearTimeout(agendar.t);
      agendar.t = setTimeout(lista, 900);
    }

    async function nova() {
      if (sv) await sv.agora();
      try {
        const n = await Cad.criar({});
        atual = n.id; filtro = "";
        const b = $("#laBusca"); if (b) b.value = "";
        lista(); doc();
        const t = $("#laTitulo"); if (t) t.focus();
      } catch (e) { aviso(e.message); }
    }

    async function exportar() {
      if (sv) await sv.agora();
      const md = "# Caderno da Língua Antiga\n\n" + Cad.notas.map((n) => `## ${n.titulo || "(sem título)"}\n\n${(n.etiquetas || []).length ? `_Etiquetas: ${n.etiquetas.join(", ")} · ${(n.alterada || "").slice(0, 10)}_\n\n` : ""}${paraMarkdown(htmlDaNota(n))}\n`).join("\n");
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([md], { type: "text/markdown;charset=utf-8" }));
      a.download = "caderno_" + new Date().toISOString().slice(0, 16).replace(/[T:]/g, "-") + ".md";
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
      aviso("Caderno exportado.", false, "ok");
    }

    return {
      ver,
      abrirNota(id) { atual = id; },
      async sair(fechando) { if (sv) await sv.agora(fechando); },
    };
  })();

  // ============================================================ gaveta ao lado das lições
  gav = (() => {
    const botao = document.createElement("button");
    botao.className = "la-gav-botao";
    botao.innerHTML = "<span>Caderno</span>";
    botao.title = "Abrir o caderno ao lado (Ctrl+Shift+K)";
    const el = document.createElement("aside");
    el.className = "la-gav";
    el.setAttribute("aria-label", "Caderno");
    el.hidden = true;
    el.innerHTML = `<div class="la-gav-alca" title="Arraste para mudar a largura"></div>
      <div class="la-gav-topo">
        <select id="laGavSel" aria-label="Escolher nota"></select>
        <button class="la-gav-b" id="laGavNova" title="Nova nota">+</button>
        <button class="la-gav-b" id="laGavCheia" title="Abrir na aba Caderno">⤢</button>
        <button class="la-gav-b" id="laGavFechar" title="Fechar (Ctrl+Shift+K)">×</button>
      </div>
      <div class="la-gav-licao" id="laGavLicao" hidden></div>
      <div class="la-gav-corpo" id="laGavCorpo"></div>`;
    document.body.append(botao, el);
    const anotar = document.createElement("button");
    anotar.className = "la-anotar";
    anotar.textContent = "+ Anotar no caderno";
    anotar.hidden = true;
    document.body.appendChild(anotar);

    let aberta = ler("la-gav-aberta", "0") === "1";
    let atual = ler("la-gav-nota", "") || null;
    let seguir = ler("la-gav-seguir", "1") === "1";
    const mapa = (() => { try { return JSON.parse(ler("la-gav-licoes", "{}")) || {}; } catch (e) { return {}; } })();
    let ed = null, sv = null, mostrando, ocupado = false, deNovo = false;

    const largura = (w) => {
      const max = Math.max(340, Math.min(760, innerWidth * 0.6));
      w = Math.max(320, Math.min(max, w || +ler("la-gav-w", "420")));
      document.documentElement.style.setProperty("--la-gav-w", w + "px");
      return w;
    };
    largura();

    function licaoAtual() {
      const m = abaApp ? null : saida.querySelector(".cu-main[data-licao]");
      if (!m) return null;
      const id = m.dataset.licao;
      const L = typeof CURSO !== "undefined" ? CURSO.find((l) => l.id === id) : null;
      const titulo = L ? (L.n ? `Lição ${L.n} · ${L.titulo}` : L.titulo) : (($("h2", m) || {}).textContent || "Lição");
      return { id, titulo, rotulo: L && L.n ? `lição ${L.n}` : "página", etiqueta: L && L.n ? `Lição ${L.n}` : "" };
    }
    function notaDaLicao(lic) {
      const id = mapa[lic.id];
      if (id && Cad.achar(id)) return Cad.achar(id);
      return Cad.notas.find((n) => n.titulo === lic.titulo) || null;
    }

    function atualizarVisivel() {
      const pode = abaApp !== "caderno" && abaApp !== "config";
      botao.hidden = !pode || aberta;
      el.hidden = !pode || !aberta;
      document.body.classList.toggle("la-gav-on", pode && aberta);
      if (pode && aberta) mostrar();
      else anotar.hidden = true;
    }

    // Redesenha a gaveta; se pedirem de novo no meio, roda mais uma vez no fim.
    async function mostrar() {
      if (ocupado) { deNovo = true; return; }
      ocupado = true;
      try {
        do { deNovo = false; await desenhar(); } while (deNovo);
      } finally { ocupado = false; }
    }
    async function desenhar() {
      await Cad.carregar();
      const lic = licaoAtual();
      const faixa = $("#laGavLicao");
      if (lic) {
        if (seguir) {
          const n = notaDaLicao(lic), alvo = n ? n.id : null;
          if (alvo !== atual) { await salvarAgora(); atual = alvo; if (alvo) guardar("la-gav-nota", alvo); }
        }
        const n = notaDaLicao(lic);
        faixa.hidden = false;
        faixa.innerHTML = `<label class="la-gav-seguir" title="A nota da gaveta troca junto quando você muda de lição"><input type="checkbox" id="laGavSeguir"${seguir ? " checked" : ""}> Seguir a lição</label>
          ${n ? (n.id === atual ? `<span class="m">nota da ${h(lic.rotulo)}</span>` : `<button class="chipx" id="laGavIrLicao">Abrir nota da ${h(lic.rotulo)}</button>`) : `<button class="chipx" id="laGavCriarLicao">Criar nota da ${h(lic.rotulo)}</button>`}`;
        $("#laGavSeguir").onchange = (e) => { seguir = e.target.checked; guardar("la-gav-seguir", seguir ? "1" : "0"); mostrar(); };
        const ir = $("#laGavIrLicao"); if (ir) ir.onclick = () => { seguir = true; guardar("la-gav-seguir", "1"); trocar(n.id, true); };
        const cr = $("#laGavCriarLicao"); if (cr) cr.onclick = () => criarDaLicao(lic);
      } else faixa.hidden = true;
      if (atual && !Cad.achar(atual)) atual = null;
      seletor();
      if (mostrando !== atual || !ed || !document.body.contains(ed.el)) corpo();
    }

    function seletor() {
      const sel = $("#laGavSel");
      const opc = Cad.notas.map((n) => `<option value="${h(n.id)}"${n.id === atual ? " selected" : ""}>${h(n.titulo || "(sem título)")}</option>`).join("");
      sel.innerHTML = (atual ? "" : '<option value="" selected>Escolha uma nota…</option>') + opc;
    }

    function corpo() {
      const box = $("#laGavCorpo");
      mostrando = atual;
      const n = atual && Cad.achar(atual);
      if (!n) {
        ed = sv = null;
        const lic = licaoAtual();
        box.innerHTML = `<div class="la-gav-vazio">${lic && seguir
          ? `<p>Esta ${h(lic.rotulo)} ainda não tem nota.</p><button class="tab" id="laGavCriar2">Criar nota da ${h(lic.rotulo)}</button>`
          : `<p>Escolha uma nota acima ou crie uma nova.</p><button class="tab" id="laGavCriar2">+ Nova nota</button>`}
          <p class="m">Dica: selecione um trecho da página e clique em "Anotar no caderno" para trazer para cá.</p></div>`;
        $("#laGavCriar2").onclick = () => (lic && seguir ? criarDaLicao(lic) : novaLivre());
        return;
      }
      box.innerHTML = `<input class="la-gav-titulo" id="laGavTitulo" value="${h(n.titulo)}" placeholder="Documento sem título" aria-label="Título">
        <div class="la-ed-host" id="laGavEd"></div>
        <div class="la-gav-status m" id="laGavStatus"></div>`;
      ed = criarEditor($("#laGavEd"), { compacto: true, aoMudar: agendar });
      ed.definir(htmlDaNota(n));
      sv = criarSalvador(() => $("#laGavStatus"), () => ed.palavras());
      sv.pronto(n);
      $("#laGavTitulo").oninput = agendar;
      $("#laGavTitulo").onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); ed.focar(); } };
    }

    function agendar() {
      if (!sv) return;
      const id = atual;
      sv.agendar(id, () => ({ titulo: $("#laGavTitulo").value, html: ed.html(), texto: ed.texto() }));
      clearTimeout(agendar.t);
      agendar.t = setTimeout(seletor, 900);
    }
    async function salvarAgora(sair) { if (sv) await sv.agora(sair); }

    async function trocar(id, manterSeguir) {
      await salvarAgora();
      atual = id || null;
      guardar("la-gav-nota", atual || "");
      const lic = licaoAtual();
      if (!manterSeguir && lic && seguir) { const nl = notaDaLicao(lic); if (!nl || nl.id !== atual) { seguir = false; guardar("la-gav-seguir", "0"); } }
      mostrar();
    }
    async function criarDaLicao(lic) {
      await salvarAgora();
      try {
        const n = await Cad.criar({ titulo: lic.titulo, etiquetas: lic.etiqueta ? [lic.etiqueta, "curso"] : ["curso"], html: `<h2>${h(lic.titulo)}</h2><p><br></p>`, texto: lic.titulo });
        mapa[lic.id] = n.id; guardar("la-gav-licoes", mapa);
        atual = n.id; guardar("la-gav-nota", atual);
        seguir = true; guardar("la-gav-seguir", "1");
        await mostrar();
        if (ed) ed.focar(true);
        return n;
      } catch (e) { aviso(e.message); }
    }
    async function novaLivre() {
      await salvarAgora();
      try {
        const n = await Cad.criar({});
        atual = n.id; guardar("la-gav-nota", atual);
        if (licaoAtual() && seguir) { seguir = false; guardar("la-gav-seguir", "0"); }
        await mostrar();
        const t = $("#laGavTitulo"); if (t) t.focus();
      } catch (e) { aviso(e.message); }
    }

    function abrirGav() { aberta = true; guardar("la-gav-aberta", "1"); mostrando = undefined; atualizarVisivel(); }
    async function fecharGav() { await salvarAgora(); aberta = false; guardar("la-gav-aberta", "0"); atualizarVisivel(); }

    botao.onclick = abrirGav;
    $("#laGavFechar", el).onclick = fecharGav;
    $("#laGavNova", el).onclick = novaLivre;
    $("#laGavSel", el).onchange = (e) => trocar(e.target.value);
    $("#laGavCheia", el).onclick = async () => { await salvarAgora(); if (atual) cad.abrirNota(atual); abrir("caderno"); };
    document.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === "k" && abaApp !== "caderno" && abaApp !== "config") { e.preventDefault(); aberta ? fecharGav() : abrirGav(); }
    });

    // arrastar a borda para mudar a largura
    $(".la-gav-alca", el).addEventListener("pointerdown", (e) => {
      e.preventDefault();
      const alca = e.currentTarget;
      alca.setPointerCapture(e.pointerId);
      document.body.classList.add("la-arrastando");
      const mover = (ev) => largura(innerWidth - ev.clientX);
      const soltar = () => {
        alca.removeEventListener("pointermove", mover);
        document.body.classList.remove("la-arrastando");
        guardar("la-gav-w", String(parseInt(getComputedStyle(document.documentElement).getPropertyValue("--la-gav-w"), 10)));
      };
      alca.addEventListener("pointermove", mover);
      alca.addEventListener("pointerup", soltar, { once: true });
    });
    window.addEventListener("resize", () => largura());

    // selecionar um trecho da página e mandar para o caderno
    let trecho = "";
    document.addEventListener("mouseup", (e) => {
      if (e.target === anotar) return;
      setTimeout(() => {
        const s = getSelection();
        const t = s.toString().trim();
        if (!aberta || el.hidden || !t || !s.rangeCount || !saida.contains(s.anchorNode) || saida.querySelector(".la-cad,.la-cfg")) { anotar.hidden = true; return; }
        trecho = t;
        const r = s.getRangeAt(0).getBoundingClientRect();
        anotar.style.left = Math.min(innerWidth - 210, Math.max(8, r.left + r.width / 2 - 90)) + "px";
        anotar.style.top = (r.top > 50 ? r.top - 42 : r.bottom + 8) + "px";
        anotar.hidden = false;
      });
    });
    window.addEventListener("scroll", () => (anotar.hidden = true), { passive: true });
    anotar.addEventListener("mousedown", (e) => e.preventDefault());
    anotar.onclick = async () => {
      anotar.hidden = true;
      if (!ed) {
        const lic = licaoAtual();
        if (lic && seguir) await criarDaLicao(lic); else await novaLivre();
      }
      if (!ed) return;
      const lic = licaoAtual();
      ed.citar(trecho, lic ? lic.titulo : "");
      getSelection().removeAllRanges();
    };

    // a página redesenhou (troca de aba ou de lição)
    new MutationObserver(() => { if (aberta && !el.hidden) mostrar(); }).observe(saida, { childList: true });
    window.addEventListener("beforeunload", () => salvarAgora(true));

    return { atualizarVisivel, salvarAgora };
  })();
  window.addEventListener("beforeunload", () => cad.sair(true));
  gav.atualizarVisivel();

  // ============================================================ salvar tradução no caderno
  function botaoTradutor() {
    if (abaApp) return;
    const caixaTr = $(".trout", saida);
    if (!caixaTr || $("#laSalvarTr", saida)) return;
    const b = document.createElement("button");
    b.id = "laSalvarTr";
    b.className = "chipx la-salvar-tr";
    b.textContent = "Salvar no caderno";
    b.onclick = async () => {
      const original = ($("#trIn") || {}).value || "";
      const regras = ($(".trout .w.big") || {}).textContent || "";
      const ia = ($(".aibox .w.big") || {}).textContent || "";
      const literal = ia ? (($(".aibox .w.big + .m") || {}).textContent || "") : "";
      const texto = [original.trim(), "", "Tradutor por regras: " + regras.trim(), ia ? "IA: " + ia.trim() : "", literal.trim()].filter((l, i) => l || i === 1).join("\n");
      const html = `<p>${h(original.trim())}</p><ul><li>Tradutor por regras: <span class="la-runa">${h(regras.trim())}</span></li>${ia ? `<li>IA: <span class="la-runa">${h(ia.trim())}</span>${literal.trim() ? ` <i>(${h(literal.trim())})</i>` : ""}</li>` : ""}</ul>`;
      try {
        await Cad.carregar();
        await Cad.criar({ titulo: original.trim().slice(0, 60) || "Tradução", texto, html, etiquetas: ["tradução"] });
        aviso("Salvo no caderno.", false, "ok");
      } catch (e) { aviso(e.message); }
    };
    caixaTr.appendChild(b);
  }
  new MutationObserver(botaoTradutor).observe(saida, { childList: true });

  // ============================================================ configurações
  const AJUDA = {
    gemini: `Crie uma chave grátis em <b>aistudio.google.com</b> → "Get API key". É a opção com melhor qualidade de graça. No plano gratuito, o Google pode usar o que você envia para melhorar os produtos dele.`,
    groq: `Crie uma chave grátis em <b>console.groq.com/keys</b>. Muito rápido, mas o limite por minuto é baixo: textos longos podem falhar.`,
    openrouter: `Crie uma chave em <b>openrouter.ai/keys</b> e escolha um modelo terminado em <span class="ex">:free</span> (use "Buscar modelos").`,
    ollama: `Roda no seu PC, sem internet e sem chave. Instale o Ollama (<b>ollama.com</b>) e baixe um modelo, por exemplo <span class="ex">ollama pull qwen2.5:7b</span> (~5 GB).`,
    outro: `Qualquer serviço compatível com a API da OpenAI: informe o endereço (terminando em /v1), a chave e o modelo.`,
  };

  async function configVer() {
    let cfg;
    try { cfg = await api("/api/config"); } catch (e) { saida.innerHTML = `<p class="homo">${h(e.message)}</p>`; return; }
    const provs = cfg.provedores;
    saida.innerHTML = `<section class="la-cfg">
      <h2>Configurações</h2>
      <p>Escolha a IA que ajuda no Tradutor (botão "Traduzir com IA"). O resto do app funciona sem IA nenhuma.</p>
      <div class="la-form">
        <label>Provedor<select id="cfProv">${Object.entries(provs).map(([k, p]) => `<option value="${k}"${k === cfg.provedor ? " selected" : ""}>${h(p.nome)}</option>`).join("")}</select></label>
        <p class="m la-ajuda" id="cfAjuda"></p>
        <label>Endereço da API<input id="cfUrl" value="${h(cfg.url)}" spellcheck="false"></label>
        <label>Chave da API<input id="cfChave" type="password" autocomplete="off" spellcheck="false" placeholder="${cfg.chave_padrao ? "usando a chave do servidor · cole outra para trocar" : cfg.tem_chave ? "guardada" + (cfg.fim_chave ? " (termina em " + h(cfg.fim_chave) + ")" : "") + " · deixe vazio para manter" : "cole a chave aqui"}"></label>
        <div class="la-linha"><label class="la-cresce">Modelo<input id="cfModelo" list="cfLista" value="${h(cfg.modelo)}" spellcheck="false"></label><datalist id="cfLista"></datalist><button class="tab" id="cfBuscar">Buscar modelos</button></div>
        <label class="la-chk"><input type="checkbox" id="cfDoc"${cfg.usar_documento ? " checked" : ""}> Mandar junto o vocabulário do documento da língua que tem a ver com a frase (melhora a tradução; gasta um pouco mais do limite)</label>
        <div class="la-linha"><button class="tab la-prim" id="cfSalvar">Salvar</button><button class="tab" id="cfTestar">Testar</button>${cfg.tem_chave && !cfg.chave_padrao ? '<button class="chipx" id="cfApagar">Apagar chave</button>' : ""}</div>
        <p class="m" id="cfStatus"></p>
      </div>
      <h3>Seus dados</h3>
      <p>O caderno fica guardado na sua conta do Santuário (cada administrador tem o seu). As configurações da IA valem para todos os administradores. O progresso do curso fica neste navegador.</p>
    </section>`;

    const prov = $("#cfProv"), url = $("#cfUrl"), modelo = $("#cfModelo"), status = $("#cfStatus");
    const ajuda = () => { $("#cfAjuda").innerHTML = AJUDA[prov.value] || ""; $("#cfChave").disabled = !provs[prov.value].chave; };
    ajuda();
    prov.onchange = () => { const p = provs[prov.value]; url.value = p.url; modelo.value = p.modelo; ajuda(); };
    const dados = (extra) => ({ provedor: prov.value, url: url.value, modelo: modelo.value, chave: $("#cfChave").value, usar_documento: $("#cfDoc").checked, ...extra });
    const salvar = async (extra) => { const r = await enviar("/api/config", dados(extra)); $("#cfChave").value = ""; return r; };

    $("#cfSalvar").onclick = async () => {
      try { await salvar(); status.textContent = ""; aviso("Configurações salvas.", false, "ok"); configVer(); }
      catch (e) { status.textContent = e.message; }
    };
    $("#cfTestar").onclick = async () => {
      status.textContent = "Testando…";
      try { await salvar(); await enviar("/api/testar"); status.textContent = "Funcionando: a IA respondeu."; }
      catch (e) { status.textContent = e.message; }
    };
    $("#cfBuscar").onclick = async () => {
      status.textContent = "Buscando modelos…";
      try {
        await salvar();
        const r = await api("/api/modelos");
        $("#cfLista").innerHTML = r.modelos.map((m) => `<option value="${h(m)}">`).join("");
        status.textContent = r.modelos.length ? `${r.modelos.length} modelos encontrados: clique no campo Modelo para escolher.` : "Nenhum modelo encontrado.";
        modelo.focus();
      } catch (e) { status.textContent = e.message; }
    };
    const ap = $("#cfApagar");
    if (ap) ap.onclick = async () => { if (!confirm("Apagar a chave guardada?")) return; try { await salvar({ apagar_chave: true, chave: "" }); configVer(); } catch (e) { status.textContent = e.message; } };
  }

})();
