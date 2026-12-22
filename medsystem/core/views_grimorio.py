"""Grimório do Ritualista: o livro de rituais e a seção "Meus rituais". Para administradores e ocultistas.

A página é a mesma de "Midiri Documentos/paginas" (copiada para core/grimorio/pagina.html pelo comando
atualizar_grimorio); aqui ela recebe app.js e app.css, que acrescentam o editor e falam com a API
em /grimorio/api/.
"""
import json
import re
from functools import wraps
from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from .models import RitualProprio, Usuario

PASTA = Path(__file__).resolve().parent / 'grimorio'
ARQUIVOS = {'app.js': 'text/javascript; charset=utf-8', 'app.css': 'text/css; charset=utf-8'}
LIMITE_CAMADAS = 12
LIMITE_LEITURA = 20


def _pode(user):
    return user.is_authenticated and user.pode_grimorio


def grimorio_pagina(view):
    """Sem login vai pro login; logado sem acesso leva 403."""
    @wraps(view)
    def interna(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not _pode(request.user):
            raise PermissionDenied("Só administradores e ocultistas podem abrir o Grimório.")
        return view(request, *args, **kwargs)
    return interna


def grimorio_api(view):
    @wraps(view)
    def interna(request, *args, **kwargs):
        if not _pode(request.user):
            return _erro(403, 'proibido', 'Só administradores e ocultistas podem usar o Grimório.')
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
@grimorio_pagina
def pagina(request):
    html = (PASTA / 'pagina.html').read_text(encoding='utf-8')
    base = reverse('grimorio-pagina').rstrip('/')
    voltar = reverse('home')
    eu = {'nickname': request.user.nickname, 'admin': request.user.tipo == 'ADM'}
    cabeca = (
        f'<script>window.GR_BASE={json.dumps(base)};window.GR_CSRF={json.dumps(get_token(request))};'
        f'window.GR_EU={json.dumps(eu)};</script>'
        f'<link rel="stylesheet" href="{base}/app/app.css">'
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


@grimorio_pagina
def arquivo(request, nome):
    if nome not in ARQUIVOS:
        raise Http404
    resp = FileResponse(open(PASTA / nome, 'rb'), content_type=ARQUIVOS[nome])
    resp['Cache-Control'] = 'no-cache'
    return resp


# ---------------------------------------------------------------- rituais
def _texto(valor, limite=None):
    valor = str(valor or '').strip()
    return valor[:limite] if limite else valor


def _aplicar(ritual, dados):
    if 'nome' in dados:
        ritual.nome = _texto(dados['nome'], 120)
    if not ritual.nome:
        return _erro(400, 'sem_nome', 'Dê um nome ao ritual.')
    if 'circulo' in dados:
        try:
            ritual.circulo = min(5, max(1, int(dados['circulo'])))
        except (TypeError, ValueError):
            ritual.circulo = 1
    if 'marca' in dados:
        ritual.marca = _texto(dados['marca'], 300)
    if 'camadas' in dados and isinstance(dados['camadas'], list):
        camadas = []
        for c in dados['camadas'][:LIMITE_CAMADAS]:
            if isinstance(c, dict) and _texto(c.get('frase')):
                camadas.append({'nome': _texto(c.get('nome'), 120), 'frase': _texto(c.get('frase'), 2000)})
        ritual.camadas = camadas
    if not ritual.camadas:
        return _erro(400, 'sem_frase', 'Escreva a frase de pelo menos uma camada.')
    if 'leitura' in dados and isinstance(dados['leitura'], list):
        ritual.leitura = [_texto(x, 500) for x in dados['leitura'] if _texto(x)][:LIMITE_LEITURA]
    for campo in ('nota', 'erro'):
        if campo in dados:
            setattr(ritual, campo, _texto(dados[campo], 4000))
    if 'compartilhado' in dados:
        ritual.compartilhado = bool(dados['compartilhado'])
    ritual.save()
    return JsonResponse(ritual.como_dict(ritual.usuario))


@require_http_methods(['GET', 'POST'])
@grimorio_api
def api_rituais(request):
    """GET: os meus e os que os outros compartilharam. POST: cria um ritual meu."""
    if request.method == 'POST':
        return _aplicar(RitualProprio(usuario=request.user), _corpo(request))
    qs = (RitualProprio.objects.filter(Q(usuario=request.user) | Q(compartilhado=True))
          .select_related('usuario').order_by('-alterado'))
    return JsonResponse([r.como_dict(request.user) for r in qs], safe=False)


@require_http_methods(['POST', 'DELETE'])
@grimorio_api
def api_ritual(request, id_ritual):
    """Só o dono altera ou apaga."""
    ritual = RitualProprio.objects.filter(usuario=request.user, pk=id_ritual).first()
    if not ritual:
        return _erro(404, 'nao_achei', 'Esse ritual não existe ou não é seu.')
    if request.method == 'DELETE':
        ritual.delete()
        return JsonResponse({'ok': True})
    return _aplicar(ritual, _corpo(request))


# ---------------------------------------------------------------- marca de ocultista (só administradores)
@login_required
@require_POST
def alternar_ocultista(request, usuario_id):
    if request.user.tipo != 'ADM':
        messages.error(request, 'Apenas administradores podem dar acesso ao Grimório.')
        return redirect('home')
    usuario = get_object_or_404(Usuario, id=usuario_id)
    usuario.ocultista = not usuario.ocultista
    usuario.save(update_fields=['ocultista'])
    if usuario.ocultista:
        messages.success(request, f'{usuario.nickname} agora é ocultista e pode abrir o Grimório.')
    else:
        messages.success(request, f'{usuario.nickname} não tem mais acesso ao Grimório.')
    return redirect('home')
