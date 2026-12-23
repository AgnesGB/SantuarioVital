// Visual do Santuário (inspirado no rpgarchive): neutros de pedra, dourado de destaque, tema claro/escuro.
// As cores do Tailwind viram variáveis CSS; no escuro os neutros invertem e as cores ganham "papel"
// (tons claros viram tinta sobre fundo escuro, tons escuros de texto viram claros).
// A escala de letras, sombras e pesos é mais contida que a do Tailwind padrão: o site antigo gritava.
const plugin = require("tailwindcss/plugin");
const colors = require("tailwindcss/colors");

const SH = ["50", "100", "200", "300", "400", "500", "600", "700", "800", "900", "950"];
const hex = (h) => { h = h.replace("#", ""); return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16)); };
const ch = (rgb) => rgb.map(Math.round).join(" ");
const mix = (a, b, t) => a.map((v, i) => v * t + b[i] * (1 - t));
const SURF = hex("#1c1917");
const NEUTRO_ESCURO = { 50: "#171412", 100: "#24201d", 200: "#2e2926", 300: "#44403c", 400: "#78716c", 500: "#a8a29e",
  600: "#b8b2ad", 700: "#d6d3d1", 800: "#e7e5e4", 900: "#f5f5f4", 950: "#fafaf9" };
const NEUTROS = ["gray", "slate", "zinc", "neutral", "stone"];
const ALIAS = { blue: "amber", indigo: "amber" }; // a cor "principal" antiga (azul/índigo) vira o dourado
// As famílias de destaque (amber e os apelidos) leem tudo de variáveis: quem troca a cor do site no navegador
// (core/_tema.html) só reescreve --c-amber-*, --pa-* e --on-accent.
const DESTAQUE = ["amber", "blue", "indigo"];
const papelDestaque = {};
const FAMILIAS = ["red", "orange", "amber", "yellow", "lime", "green", "emerald", "teal", "cyan", "sky", "blue", "indigo",
  "violet", "purple", "fuchsia", "pink", "rose"];

const cfg = {}, claro = {}, escuro = {}, papeis = {};
for (const f of [...NEUTROS, ...FAMILIAS]) {
  const base = NEUTROS.includes(f) ? colors.stone : colors[ALIAS[f] || f];
  cfg[f] = {};
  for (const s of SH) {
    const v = `--c-${f}-${s}`;
    cfg[f][s] = `rgb(var(${v}) / <alpha-value>)`;
    claro[v] = ch(hex(base[s]));
    if (NEUTROS.includes(f)) escuro[v] = ch(hex(NEUTRO_ESCURO[s]));
  }
}
const D = 'html[data-theme="dark"] ';
for (const f of FAMILIAS) {
  const base = colors[ALIAS[f] || f], c500 = hex(base["500"]);
  for (const [s, t] of Object.entries({ 50: 0.1, 100: 0.15, 200: 0.24, 300: 0.36 })) {
    let cor = ch(mix(c500, SURF, t)), borda = ch(mix(c500, SURF, t + 0.16));
    if (DESTAQUE.includes(f)) {
      papelDestaque[`--pa-bg-${s}`] = cor; papelDestaque[`--pa-bd-${s}`] = borda;
      cor = `var(--pa-bg-${s})`; borda = `var(--pa-bd-${s})`;
    }
    papeis[`${D}.bg-${f}-${s}, ${D}.hover\\:bg-${f}-${s}:hover`] = { "background-color": `rgb(${cor} / var(--tw-bg-opacity, 1))` };
    papeis[`${D}.border-${f}-${s}`] = { "border-color": `rgb(${borda} / var(--tw-border-opacity, 1))` };
    papeis[`${D}.from-${f}-${s}`] = { "--tw-gradient-from": `rgb(${cor}) var(--tw-gradient-from-position)`,
      "--tw-gradient-to": `rgb(${cor} / 0) var(--tw-gradient-to-position)`,
      "--tw-gradient-stops": "var(--tw-gradient-from), var(--tw-gradient-to)" };
    papeis[`${D}.to-${f}-${s}`] = { "--tw-gradient-to": `rgb(${cor}) var(--tw-gradient-to-position)` };
  }
  for (const [s, alvo] of Object.entries({ 700: "300", 800: "200", 900: "100", 950: "50" })) {
    papeis[`${D}.text-${f}-${s}, ${D}.hover\\:text-${f}-${s}:hover`] = { color: `rgb(${DESTAQUE.includes(f) ? `var(--c-${f}-${alvo})` : ch(hex(base[alvo]))} / var(--tw-text-opacity, 1))` };
  }
}

module.exports = {
  content: ["../medsystem/core/templates/**/*.html", "../medsystem/templates/**/*.html", "../medsystem/core/**/*.py",
    "../medsystem/core/grimorio/app.js"],
  theme: {
    // letras: um degrau abaixo do Tailwind padrão do "lg" para cima
    fontSize: {
      xs: ["0.75rem", { lineHeight: "1.1rem" }],
      sm: ["0.8438rem", { lineHeight: "1.3rem" }],
      base: ["0.9375rem", { lineHeight: "1.55rem" }],
      lg: ["1.0313rem", { lineHeight: "1.6rem" }],
      xl: ["1.125rem", { lineHeight: "1.65rem" }],
      "2xl": ["1.3125rem", { lineHeight: "1.8rem" }],
      "3xl": ["1.5625rem", { lineHeight: "2rem" }],
      "4xl": ["1.875rem", { lineHeight: "2.3rem" }],
      "5xl": ["2.25rem", { lineHeight: "2.6rem" }],
      "6xl": ["2.75rem", { lineHeight: "1.1" }],
    },
    extend: {
      colors: Object.assign(cfg, {
        primary: "rgb(var(--c-amber-600) / <alpha-value>)",
        secondary: "rgb(var(--c-purple-500) / <alpha-value>)",
        bg: "rgb(var(--n-bg) / <alpha-value>)",
        canvas: "rgb(var(--n-canvas) / <alpha-value>)",
        surface: "rgb(var(--n-surface) / <alpha-value>)",
        "surface-2": "rgb(var(--n-surface-2) / <alpha-value>)",
        line: "rgb(var(--n-line) / <alpha-value>)",
        "line-strong": "rgb(var(--n-line-strong) / <alpha-value>)",
        ink: "rgb(var(--n-ink) / <alpha-value>)",
        "ink-2": "rgb(var(--n-ink-2) / <alpha-value>)",
        muted: "rgb(var(--n-muted) / <alpha-value>)",
        faint: "rgb(var(--n-faint) / <alpha-value>)",
        accent: "rgb(var(--c-amber-500) / <alpha-value>)",
        "accent-ink": "rgb(var(--a-ink) / <alpha-value>)",
        "on-accent": "rgb(var(--on-accent) / <alpha-value>)",
      }),
      fontFamily: {
        display: ["Cinzel", "ui-serif", "Georgia", "serif"],
        serif: ["Lora", "ui-serif", "Georgia", "serif"],
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
      },
      fontWeight: { bold: "600", extrabold: "700", black: "700" },
      boxShadow: {
        sm: "0 1px 2px rgb(0 0 0 / .04)",
        DEFAULT: "0 1px 2px rgb(0 0 0 / .05)",
        md: "0 1px 2px rgb(0 0 0 / .04), 0 2px 6px -2px rgb(0 0 0 / .06)",
        lg: "0 1px 2px rgb(0 0 0 / .04), 0 4px 12px -4px rgb(0 0 0 / .08)",
        xl: "0 1px 2px rgb(0 0 0 / .04), 0 8px 20px -6px rgb(0 0 0 / .10)",
        "2xl": "0 2px 4px rgb(0 0 0 / .05), 0 16px 36px -10px rgb(0 0 0 / .18)",
      },
    },
  },
  plugins: [
    plugin(({ addBase }) => {
      addBase({
        html: Object.assign({ "color-scheme": "light" }, claro, {
          "--n-bg": "250 249 247", "--n-canvas": "241 239 236", "--n-surface": "255 255 255", "--n-surface-2": "243 242 240",
          "--n-line": "231 229 228", "--n-line-strong": "214 211 209",
          "--n-ink": "28 25 23", "--n-ink-2": "68 64 60", "--n-muted": "120 113 108", "--n-faint": "168 162 158",
          "--a-ink": "var(--c-amber-700)", "--on-accent": "28 25 23" }, papelDestaque),
        'html[data-theme="dark"]': Object.assign({ "color-scheme": "dark" }, escuro, {
          "--n-bg": "12 10 9", "--n-canvas": "20 18 16", "--n-surface": "28 25 23", "--n-surface-2": "41 37 36",
          "--n-line": "41 37 36", "--n-line-strong": "68 64 60",
          "--n-ink": "245 245 244", "--n-ink-2": "214 211 209", "--n-muted": "168 162 158", "--n-faint": "120 113 108",
          "--a-ink": "var(--c-amber-400)" }),
      });
      addBase(papeis);
    }),
  ],
};
