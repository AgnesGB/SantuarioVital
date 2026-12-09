"""Língua Antiga de Ellonius: dicionário, tradutor, curso e caderno. Só para administradores.

A página é a mesma do app de mesa (core/lingua_antiga/pagina.html); aqui ela recebe os scripts
do app (ponte.js, app.js, app.css) e uma API em /lingua-antiga/api/ com o caderno e a IA.
"""
import json
import re
from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from . import lingua_ia
from .lingua_ia import ErroIA
from .models import NotaLingua

PASTA = lingua_ia.PASTA
ARQUIVOS = {'ponte.js': 'text/javascript; charset=utf-8', 'app.js': 'text/javascript; charset=utf-8',
            'app.css': 'text/css; charset=utf-8'}
TROCAS_TEXTO = [
    ("O Claude lê as regras e o léxico e traduz com mais contexto. Usa o seu plano do Claude; na primeira vez ele pede permissão.",
     "A IA lê as regras, o léxico e o documento da língua e traduz com mais contexto. Escolha qual IA usar na aba Configurações."),
    ("O Claude não traduziu esse texto.", "A IA não traduziu esse texto."),
]


def _eh_admin(user):
    return user.is_authenticated and getattr(user, 'tipo', None) == 'ADM'


def admin_pagina(view):
    """Sem login vai pro login; logado sem cargo de administrador leva 403."""
    @wraps(view)
    def interna(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not _eh_admin(request.user):
            raise PermissionDenied("Apenas administradores podem acessar esta página.")
        return view(request, *args, **kwargs)
    return interna


def admin_api(view):
    """Igual, mas responde em JSON (a página espera {codigo, mensagem})."""
    @wraps(view)
    def interna(request, *args, **kwargs):
        if not _eh_admin(request.user):
            return _erro(403, 'proibido', 'Apenas administradores podem usar a Língua Antiga.')
        return view(request, *args, **kwargs)
    return never_cache(interna)


def _erro(status, codigo, mensagem):
    return JsonResponse({'codigo': codigo, 'mensagem': mensagem}, status=status)


def _corpo(request):
    try:
        dados = json.loads(request.body.decode('utf-8') or '{}')
    except ValueError:
        return {}
    return dados if isinstance(dados, dict) else {}


# ---------------------------------------------------------------- página
@never_cache
@admin_pagina
def pagina(request):
    html = (PASTA / 'pagina.html').read_text(encoding='utf-8')
    for velho, novo in TROCAS_TEXTO:
        html = html.replace(velho, novo)
    base = reverse('lingua-pagina').rstrip('/')
    voltar = reverse('home')
    cabeca = (
        f'<script>window.LA_BASE={json.dumps(base)};window.LA_CSRF={json.dumps(get_token(request))};</script>'
        f'<script src="{base}/app/ponte.js"></script><link rel="stylesheet" href="{base}/app/app.css">'
    )
    rodape = (
        f'<a href="{voltar}" title="Voltar ao Santuário Vital" style="position:fixed;left:12px;bottom:12px;z-index:9999;'
        'padding:6px 12px;border-radius:999px;background:rgba(20,20,30,.75);color:#fff;font:13px system-ui,sans-serif;'
        'text-decoration:none;box-shadow:0 2px 8px rgba(0,0,0,.3)">&larr; Santuário</a>'
        f'<script src="{base}/app/app.js"></script>'
    )
    if re.search(r'<head[^>]*>', html, re.I):
        html = re.sub(r'(<head[^>]*>)', lambda m: m.group(1) + cabeca, html, count=1, flags=re.I)
    else:
        html = cabeca + html
    if re.search(r'</body>', html, re.I):
        html = re.sub(r'(</body>)', lambda m: rodape + m.group(1), html, count=1, flags=re.I)
    else:
        html += rodape
    return HttpResponse(html, content_type='text/html; charset=utf-8')


@admin_pagina
def arquivo(request, nome):
    if nome not in ARQUIVOS:
        raise Http404
    resp = FileResponse(open(PASTA / nome, 'rb'), content_type=ARQUIVOS[nome])
    resp['Cache-Control'] = 'no-cache'
    return resp


# ---------------------------------------------------------------- IA
@require_http_methods(['POST'])
@admin_api
def api_ia(request):
    try:
        return JsonResponse({'resultado': lingua_ia.chamar_ia(str(_corpo(request).get('prompt', '')))})
    except ErroIA as e:
        return _erro(502, e.codigo, e.mensagem)


@require_http_methods(['POST'])
@admin_api
def api_testar(request):
    try:
        r = lingua_ia.chamar_ia('Responda exatamente com este JSON: {"ok": true, "palavra": "Sael yn"}', timeout=60)
        return JsonResponse({'ok': True, 'resposta': r})
    except ErroIA as e:
        return _erro(502, e.codigo, e.mensagem)


@require_http_methods(['GET'])
@admin_api
def api_modelos(request):
    try:
        return JsonResponse({'modelos': lingua_ia.listar_modelos(lingua_ia.ler_config())})
    except ErroIA as e:
        return _erro(502, e.codigo, e.mensagem)


@require_http_methods(['GET', 'POST'])
@admin_api
def api_config(request):
    if request.method == 'POST':
        cfg = lingua_ia.salvar_config(_corpo(request))
    else:
        cfg = lingua_ia.ler_config()
    return JsonResponse(lingua_ia.config_publica(cfg))


# ---------------------------------------------------------------- caderno (cada administrador tem o seu)
def _aplicar(nota, dados):
    for campo, limite in (('titulo', 300), ('texto', None), ('html', None)):
        if campo in dados:
            valor = str(dados[campo] or '')
            setattr(nota, campo, valor[:limite] if limite else valor)
    if 'etiquetas' in dados and isinstance(dados['etiquetas'], list):
        nota.etiquetas = [str(t).strip() for t in dados['etiquetas'] if str(t).strip()][:20]
    nota.save()
    return JsonResponse(nota.como_dict())


@require_http_methods(['GET', 'POST'])
@admin_api
def api_notas(request):
    if request.method == 'POST':
        return _aplicar(NotaLingua(usuario=request.user), _corpo(request))
    notas = NotaLingua.objects.filter(usuario=request.user).order_by('-criada')
    return JsonResponse([n.como_dict() for n in notas], safe=False)


@require_http_methods(['POST', 'DELETE'])
@admin_api
def api_nota(request, id_nota):
    nota = NotaLingua.objects.filter(usuario=request.user, pk=id_nota).first()
    if request.method == 'DELETE':
        if not nota:
            return JsonResponse({'ok': False}, status=404)
        nota.delete()
        return JsonResponse({'ok': True})
    if not nota:
        # mesmo comportamento do app de mesa: salvar uma nota que sumiu cria uma nova
        nota = NotaLingua(usuario=request.user)
    return _aplicar(nota, _corpo(request))
