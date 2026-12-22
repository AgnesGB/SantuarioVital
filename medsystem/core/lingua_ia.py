"""
IA do tradutor da Língua Antiga de Ellonius (portado do app de mesa LinguaAntigaApp).

A página da língua chama window.claude.use("sample"); o ponte.js troca isso por um POST
em /lingua-antiga/api/ia, que cai aqui e fala com uma IA compatível com a API da OpenAI
(Gemini, Groq, OpenRouter...). A chave vem da Configuração salva no banco ou, se vazia,
da variável de ambiente LINGUA_IA_CHAVE (settings.LINGUA_IA_CHAVE).
"""
import ipaddress
import json
import re
import socket
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from django.conf import settings

PASTA = Path(__file__).resolve().parent / "lingua_antiga"

# ---------------------------------------------------------------- provedores
PROVEDORES = {
    "gemini": {
        "nome": "Google Gemini (grátis)",
        "url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "modelo": "gemini-3.5-flash",  # o 2.5 não aceita mais usuários novos
        "chave": True,
    },
    "groq": {
        "nome": "Groq (grátis, rápido)",
        "url": "https://api.groq.com/openai/v1",
        "modelo": "llama-3.3-70b-versatile",
        "chave": True,
    },
    "openrouter": {
        "nome": "OpenRouter (modelos :free)",
        "url": "https://openrouter.ai/api/v1",
        "modelo": "",
        "chave": True,
    },
    "ollama": {
        "nome": "Ollama (no seu PC, sem internet)",
        "url": "http://localhost:11434/v1",
        "modelo": "qwen2.5:7b",
        "chave": False,
    },
    "outro": {
        "nome": "Outro (compatível com OpenAI)",
        "url": "",
        "modelo": "",
        "chave": True,
    },
}

CONFIG_PADRAO = {
    "provedor": "gemini",
    "url": PROVEDORES["gemini"]["url"],
    "modelo": PROVEDORES["gemini"]["modelo"],
    "chave": "",
    "usar_documento": True,
}


def endereco(cfg: dict) -> str:
    """Para onde o pedido vai. Provedor conhecido usa sempre o endereço oficial (a chave do servidor
    nunca sai para um endereço digitado); em "outro" o endereço tem de ser https e público."""
    oficial = (PROVEDORES.get(cfg.get("provedor")) or {}).get("url")
    if oficial:
        return oficial.rstrip("/")
    url = (cfg.get("url") or "").strip().rstrip("/")
    if getattr(settings, "DEBUG", False):
        return url          # na sua máquina pode apontar para um modelo local
    partes = urllib.parse.urlsplit(url)
    if partes.scheme != "https" or not partes.hostname:
        raise ErroIA("endereco", "O endereço do provedor precisa começar com https://.")
    try:
        ips = {info[4][0] for info in socket.getaddrinfo(partes.hostname, partes.port or 443)}
    except OSError:
        raise ErroIA("conexao", "Não achei esse endereço de provedor.")
    for ip in ips:
        alvo = ipaddress.ip_address(ip.split("%")[0])
        if alvo.is_private or alvo.is_loopback or alvo.is_link_local or alvo.is_reserved or alvo.is_multicast:
            raise ErroIA("endereco", "Esse endereço de provedor não é aceito.")
    return url


def chave_servidor() -> str:
    return getattr(settings, "LINGUA_IA_CHAVE", "") or ""


def chave_de(cfg: dict) -> str:
    """A chave que vale: a salva nas Configurações ou, no Gemini, a do servidor."""
    if cfg.get("chave"):
        return cfg["chave"]
    if cfg.get("provedor") == "gemini":
        return chave_servidor()
    return ""


def _registro():
    from .models import ConfigLingua
    obj = ConfigLingua.objects.order_by("pk").first()
    if obj is None:
        obj = ConfigLingua.objects.create(provedor=CONFIG_PADRAO["provedor"], url=CONFIG_PADRAO["url"],
                                          modelo=CONFIG_PADRAO["modelo"])
    return obj


def ler_config() -> dict:
    obj = _registro()
    cfg = dict(CONFIG_PADRAO)
    cfg.update(provedor=obj.provedor or CONFIG_PADRAO["provedor"], url=obj.url, modelo=obj.modelo,
               chave=obj.chave, usar_documento=obj.usar_documento)
    return cfg


def salvar_config(dados: dict) -> dict:
    obj = _registro()
    for campo in ("provedor", "url", "modelo"):
        if campo in dados:
            setattr(obj, campo, str(dados[campo]).strip())
    if "usar_documento" in dados:
        obj.usar_documento = bool(dados["usar_documento"])
    if dados.get("apagar_chave"):
        obj.chave = ""
    elif str(dados.get("chave", "")).strip():
        obj.chave = str(dados["chave"]).strip()
    if obj.provedor not in PROVEDORES:
        obj.provedor = "outro"
    obj.save()
    return ler_config()


def config_publica(cfg: dict) -> dict:
    """O que a página pode ver: nunca a chave inteira."""
    chave = cfg.get("chave", "")
    padrao = not chave and bool(chave_de(cfg))
    return {
        "provedor": cfg["provedor"],
        "url": cfg["url"],
        "modelo": cfg["modelo"],
        "usar_documento": bool(cfg.get("usar_documento", True)),
        "tem_chave": bool(chave) or padrao,
        "chave_padrao": padrao,
        "fim_chave": chave[-4:] if len(chave) >= 8 else "",
        "provedores": PROVEDORES,
    }


# ---------------------------------------------------------------- documento da língua (contexto extra da IA)
def normalizar(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


PALAVRAS_VAZIAS = set(
    "que de do da dos das um uma uns umas os as em no na nos nas com por para pra pro nao sim e o a "
    "eu tu ele ela nos voce voces eles elas me te se lhe meu minha seu sua isso isto aquilo mais muito "
    "foi era sao esta estou ser estar ter tem".split()
)


def caminho_documento() -> Path | None:
    p = PASTA / "lingua_antiga.md"
    return p if p.exists() else None


_doc_cache = {"mtime": None, "linhas": [], "regras": ""}


def carregar_documento():
    p = caminho_documento()
    if not p:
        return [], ""
    mtime = p.stat().st_mtime
    if _doc_cache["mtime"] == (str(p), mtime):
        return _doc_cache["linhas"], _doc_cache["regras"]
    texto = p.read_text(encoding="utf-8")
    regras = ""
    linhas = []
    for ln in texto.splitlines():
        if ln.startswith("Regras:"):
            regras = ln
        if ln.startswith("|") and not re.match(r"^\|[\s:|-]+\|?$", ln):
            celulas = [c.strip() for c in ln.strip().strip("|").split("|")]
            if celulas and celulas[0] not in ("Runa", "Raiz", "Português", "Palavra", "Conceito", "Língua antiga"):
                fichas = set(re.findall(r"[a-z]+", normalizar(" ".join(celulas))))
                linhas.append((" | ".join(celulas), fichas))
    _doc_cache.update(mtime=(str(p), mtime), linhas=linhas, regras=regras)
    return linhas, regras


def palavras_relevantes(texto: str, limite: int = 120) -> list[str]:
    linhas, _ = carregar_documento()
    palavras = {w for w in re.findall(r"[a-z]+", normalizar(texto)) if len(w) >= 2 and w not in PALAVRAS_VAZIAS}
    if not palavras:
        return []

    def bate(w: str, t: str) -> bool:
        return w == t or (len(t) >= 4 and w.startswith(t)) or (len(w) >= 4 and t.startswith(w))

    achadas = []
    for linha, fichas in linhas:
        if any(bate(w, t) for w in palavras for t in fichas):
            achadas.append(linha)
            if len(achadas) >= limite:
                break
    return achadas


def enriquecer_prompt(prompt: str) -> str:
    """Acrescenta ao pedido da página o vocabulário do documento mais novo que tem a ver com o texto."""
    m = re.search(r"\nTEXTO:\s*(.*?)\n\nResponda", prompt, re.S)
    if not m:
        return prompt
    linhas = palavras_relevantes(m.group(1))
    _, regras = carregar_documento()
    if not linhas and not regras:
        return prompt
    bloco = (
        "\n\nDOCUMENTO ATUALIZADO DA LÍNGUA (mais novo que o léxico acima; quando os dois discordarem, vale este):\n"
        + (regras + "\n" if regras else "")
        + "\n".join(linhas)
    )
    if "\n\nTAREFA:" in prompt:
        return prompt.replace("\n\nTAREFA:", bloco + "\n\nTAREFA:", 1)
    return bloco.strip() + "\n\n" + prompt


# ---------------------------------------------------------------- chamada da IA
class ErroIA(Exception):
    def __init__(self, codigo: str, mensagem: str):
        super().__init__(mensagem)
        self.codigo = codigo
        self.mensagem = mensagem


def _post(url: str, corpo: dict, chave: str, timeout: int = 120) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(corpo).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {chave or 'sem-chave'}",
            "HTTP-Referer": "https://santuariovital",
            "X-Title": "Lingua Antiga",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _erro_http(e: urllib.error.HTTPError) -> ErroIA:
    if e.code in (401, 403):
        return ErroIA("chave", "A chave da API foi recusada. Confira a chave nas Configurações.")
    if e.code == 404:
        return ErroIA("modelo", "Modelo ou endereço não encontrado. Use \"Buscar modelos\" nas Configurações.")
    if e.code == 413:
        return ErroIA("grande", "O pedido ficou grande demais para o limite gratuito desse provedor. Tente um texto menor ou outro provedor.")
    if e.code == 429:
        return ErroIA("rate_limited", "Limite gratuito atingido por agora. Espere um pouco e tente de novo.")
    return ErroIA("http", f"O provedor respondeu com erro {e.code}.")


def extrair_json(texto: str):
    texto = texto.strip()
    texto = re.sub(r"^```(?:json)?\s*|\s*```$", "", texto)
    try:
        return json.loads(texto)
    except ValueError:
        a, b = texto.find("{"), texto.rfind("}")
        if a != -1 and b > a:
            return json.loads(texto[a : b + 1])
        raise


def chamar_ia(prompt: str, cfg: dict | None = None, timeout: int = 120):
    cfg = cfg or ler_config()
    prov = PROVEDORES.get(cfg["provedor"], PROVEDORES["outro"])
    if not cfg.get("url") or not cfg.get("modelo"):
        raise ErroIA("nao_configurado", "A IA ainda não foi configurada. Abra a aba Configurações.")
    if prov["chave"] and not chave_de(cfg):
        raise ErroIA("nao_configurado", "Falta a chave da API. Abra a aba Configurações.")
    if cfg.get("usar_documento", True):
        prompt = enriquecer_prompt(prompt)

    url = endereco(cfg) + "/chat/completions"
    corpo = {
        "model": cfg["modelo"],
        "messages": [
            {"role": "system", "content": "Você é um tradutor cuidadoso de uma língua inventada. Siga as regras e o léxico fornecidos. Responda somente com JSON válido, sem texto antes ou depois."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.3,
        "response_format": {"type": "json_object"},
    }
    try:
        try:
            resp = _post(url, corpo, chave_de(cfg), timeout)
        except urllib.error.HTTPError as e:
            if e.code == 400:
                # Alguns provedores não aceitam response_format: tenta sem.
                corpo.pop("response_format")
                resp = _post(url, corpo, chave_de(cfg), timeout)
            else:
                raise
    except urllib.error.HTTPError as e:
        raise _erro_http(e)
    except urllib.error.URLError as e:
        if cfg["provedor"] == "ollama":
            raise ErroIA("conexao", "Não achei o Ollama. Ele está instalado e aberto?")
        raise ErroIA("conexao", f"Sem conexão com o provedor ({e.reason}).")
    except TimeoutError:
        raise ErroIA("conexao", "O provedor demorou demais para responder.")

    try:
        conteudo = resp["choices"][0]["message"]["content"]
        if isinstance(conteudo, list):
            conteudo = "".join(p.get("text", "") for p in conteudo if isinstance(p, dict))
    except (KeyError, IndexError, TypeError):
        raise ErroIA("formato", "A resposta do provedor veio num formato inesperado.")
    try:
        return extrair_json(conteudo)
    except ValueError:
        raise ErroIA("invalid_json", "A IA não respondeu no formato certo. Tente de novo.")


def listar_modelos(cfg: dict) -> list[str]:
    url = endereco(cfg) + "/models"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {chave_de(cfg) or 'sem-chave'}"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            dados = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise _erro_http(e)
    except urllib.error.URLError as e:
        raise ErroIA("conexao", f"Sem conexão com o provedor ({e.reason}).")
    ids = [m.get("id", "") for m in dados.get("data", []) if isinstance(m, dict)]
    ids = [i.removeprefix("models/") for i in ids if i]
    if cfg["provedor"] == "openrouter":
        ids = [i for i in ids if i.endswith(":free")] or ids
    return sorted(set(ids))
