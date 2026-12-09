// Uso: node scripts/gera_tema.cjs <pasta com node_modules/tailwindcss> core/templates/core/_tema.html
// (ex.: a pasta rpgarchive_app do RPGArchive, que já tem o tailwindcss instalado)
// Gera core/templates/core/_tema.html: tema claro/escuro do Santuário (estilo rpgarchive).
const path = require("path");
const colors = require(path.join(process.argv[2], "node_modules/tailwindcss/colors"));
const SH = ["50","100","200","300","400","500","600","700","800","900","950"];
const hex = (h) => { h = h.replace("#",""); return [0,2,4].map(i => parseInt(h.slice(i,i+2),16)); };
const ch = (rgb) => rgb.map(Math.round).join(" ");
const mix = (a, b, t) => a.map((v,i) => v*t + b[i]*(1-t));
const SURF = hex("#1c1917");
const NEUTRO_ESCURO = {"50":"#171412","100":"#24201d","200":"#2e2926","300":"#44403c","400":"#78716c","500":"#a8a29e",
  "600":"#b8b2ad","700":"#d6d3d1","800":"#e7e5e4","900":"#f5f5f4","950":"#fafaf9"};
const NEUTROS = ["gray","slate","zinc","neutral"];
const ALIAS = {blue: "amber", indigo: "amber"};  // a cor "principal" antiga (azul/índigo) vira o dourado
const FAMILIAS = ["red","orange","amber","yellow","lime","green","emerald","teal","cyan","sky","blue","indigo","violet","purple","fuchsia","pink","rose"];
const claro = [], escuro = [], cfg = {}, regras = [];
for (const f of [...NEUTROS, ...FAMILIAS]) {
  const base = NEUTROS.includes(f) ? colors.stone : colors[ALIAS[f] || f];
  cfg[f] = {};
  for (const s of SH) {
    const v = `--c-${f}-${s}`;
    cfg[f][s] = `rgb(var(${v}) / <alpha-value>)`;
    claro.push(`${v}:${ch(hex(base[s]))}`);
    if (NEUTROS.includes(f)) escuro.push(`${v}:${ch(hex(NEUTRO_ESCURO[s]))}`);
  }
}
// No escuro, cores com papel: tons claros (50-300) como FUNDO/BORDA viram tinta sobre o fundo escuro;
// tons escuros (700-950) como TEXTO viram claros. Botões (500-700 de fundo) ficam como estão.
const D = 'html[data-theme="dark"] ';
const BS = String.fromCharCode(92);
const esc = (c) => c.split(":").join(BS + ":");
for (const f of FAMILIAS) {
  const base = colors[ALIAS[f] || f], c500 = hex(base["500"]);
  for (const [s, t] of Object.entries({"50":.14,"100":.2,"200":.3,"300":.42})) {
    const cor = ch(mix(c500, SURF, t)), borda = ch(mix(c500, SURF, t + .18));
    regras.push(`${D}.bg-${f}-${s},${D}.${esc("hover:bg-" + f + "-" + s)}:hover{background-color:rgb(${cor} / var(--tw-bg-opacity,1))}`);
    regras.push(`${D}.border-${f}-${s}{border-color:rgb(${borda} / var(--tw-border-opacity,1))}`);
    regras.push(`${D}.from-${f}-${s}{--tw-gradient-from:rgb(${cor}) var(--tw-gradient-from-position);--tw-gradient-to:rgb(${cor} / 0) var(--tw-gradient-to-position);--tw-gradient-stops:var(--tw-gradient-from),var(--tw-gradient-to)}`);
    regras.push(`${D}.to-${f}-${s}{--tw-gradient-to:rgb(${cor}) var(--tw-gradient-to-position)}`);
  }
  for (const [s, alvo] of Object.entries({"700":"300","800":"200","900":"100","950":"50"})) {
    const cor = ch(hex(base[alvo]));
    regras.push(`${D}.text-${f}-${s},${D}.${esc("hover:text-" + f + "-" + s)}:hover{color:rgb(${cor} / var(--tw-text-opacity,1))}`);
  }
}
const out = `{# Gerado por gera_tema.cjs: tema claro/escuro. Cores do Tailwind em variáveis; os neutros invertem no escuro. #}
<script>
(function(){try{var t=localStorage.getItem('tema');if(t!=='claro'&&t!=='escuro'){t=matchMedia('(prefers-color-scheme: light)').matches?'claro':'escuro';}document.documentElement.dataset.theme=t==='claro'?'light':'dark';}catch(e){document.documentElement.dataset.theme='dark';}})();
</script>
<style>
html{color-scheme:light;${claro.join(";")};--n-bg:250 249 247;--n-surface:255 255 255;--n-line:231 229 228;--n-ink:28 25 23;--a-ink:180 83 9}
html[data-theme="dark"]{color-scheme:dark;${escuro.join(";")};--n-bg:12 10 9;--n-surface:28 25 23;--n-line:41 37 36;--n-ink:245 245 244;--a-ink:251 191 36}
${regras.join("\n")}
</style>
<script>
tailwind.config = {theme:{extend:{
  colors:Object.assign(${JSON.stringify(cfg)},{
    primary:'rgb(var(--c-amber-600) / <alpha-value>)', secondary:'rgb(var(--c-purple-500) / <alpha-value>)', accent:'rgb(var(--c-amber-500) / <alpha-value>)'}),
  fontFamily:{display:['Cinzel','ui-serif','Georgia','serif'],serif:['Lora','ui-serif','Georgia','serif'],sans:['Inter','ui-sans-serif','system-ui','sans-serif']}
}}};
</script>
`;
require("fs").writeFileSync(process.argv[3], out, "utf8");
console.log("ok", out.length, regras.length);
