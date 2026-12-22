"""Conta: entrar, criar conta, senha e os arquivos enviados (/media/).

Segurança que mora aqui:
- tentativas de login e de cadastro são contadas por IP (e por usuário) e travam por um tempo;
- ninguém troca a senha de outra pessoa: quem esqueceu pede a um administrador, que gera um link
  de uso único (vale 1 dia) e manda para a pessoa;
- os arquivos enviados só saem para quem está logado, e o que não é imagem sai como download.
"""
import mimetypes
from pathlib import Path

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from django.views.decorators.http import require_POST

from .forms import UsuarioCreationForm
from .models import Usuario

TENTATIVAS_LOGIN = 8          # erros seguidos antes de travar
TRAVA_LOGIN = 15 * 60         # segundos
CADASTROS_POR_HORA = 5        # contas novas por IP


def ip_de(request):
    """O IP de quem pede. Atrás do proxy do Render vale o primeiro de X-Forwarded-For."""
    if getattr(settings, 'ATRAS_DE_PROXY', False):
        encaminhado = request.META.get('HTTP_X_FORWARDED_FOR', '')
        if encaminhado:
            return encaminhado.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '') or 'sem-ip'


def _conta(chave, validade):
    """Soma 1 no contador (criando se preciso) e devolve o total."""
    if cache.add(chave, 1, validade):
        return 1
    try:
        return cache.incr(chave)
    except ValueError:
        cache.set(chave, 1, validade)
        return 1


class EntrarView(auth_views.LoginView):
    template_name = 'core/login.html'
    redirect_authenticated_user = True

    def _chaves(self):
        usuario = (self.request.POST.get('username') or '').strip().lower()[:150]
        return [f'login:ip:{ip_de(self.request)}', f'login:usuario:{usuario}'] if usuario else [f'login:ip:{ip_de(self.request)}']

    def post(self, request, *args, **kwargs):
        if any((cache.get(c) or 0) >= TENTATIVAS_LOGIN for c in self._chaves()):
            messages.error(request, 'Muitas tentativas seguidas. Espere uns 15 minutos e tente de novo.')
            return redirect('login')
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        for chave in self._chaves():
            _conta(chave, TRAVA_LOGIN)
        return super().form_invalid(form)

    def form_valid(self, form):
        cache.delete(f'login:usuario:{form.get_user().get_username().lower()}')
        return super().form_valid(form)


class CadastroForm(UsuarioCreationForm):
    """Cadastro. Se o servidor tiver CODIGO_CONVITE definido, só entra quem souber o código."""
    convite = forms.CharField(label='Código de convite', required=False,
                              widget=forms.TextInput(attrs={'class': 'input', 'autocomplete': 'off'}))

    def clean_convite(self):
        esperado = getattr(settings, 'CODIGO_CONVITE', '')
        dado = (self.cleaned_data.get('convite') or '').strip()
        if esperado and dado != esperado:
            raise forms.ValidationError('Código de convite errado. Peça o código a um administrador.')
        return dado


def registrar(request):
    if request.user.is_authenticated:
        return redirect('home')
    if request.method == 'POST':
        chave = f'cadastro:ip:{ip_de(request)}'
        if (cache.get(chave) or 0) >= CADASTROS_POR_HORA:
            messages.error(request, 'Muitas contas criadas daqui em pouco tempo. Tente de novo mais tarde.')
            return redirect('registrar')
        form = CadastroForm(request.POST)
        if form.is_valid():
            _conta(chave, 60 * 60)
            user = form.save()
            login(request, user)
            return redirect('home')
    else:
        form = CadastroForm()
    return render(request, 'core/registrar.html', {'form': form, 'pede_convite': bool(getattr(settings, 'CODIGO_CONVITE', ''))})


def esqueci_senha(request):
    """Não existe troca de senha sem prova: a página só explica a quem pedir."""
    return render(request, 'core/recuperar_senha.html')


@login_required
@require_POST
def gerar_link_senha(request, usuario_id):
    """O administrador gera um link de uso único para a pessoa escolher uma senha nova."""
    if request.user.tipo != 'ADM':
        raise PermissionDenied('Só administradores geram link de senha.')
    usuario = get_object_or_404(Usuario, pk=usuario_id)
    caminho = reverse('redefinir-senha', kwargs={'uidb64': urlsafe_base64_encode(force_bytes(usuario.pk)),
                                                 'token': default_token_generator.make_token(usuario)})
    return render(request, 'core/link_senha.html', {'alvo': usuario, 'link': request.build_absolute_uri(caminho)})


class CamposComEstilo:
    """Põe a classe .input nos campos dos formulários de senha do Django."""
    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        for campo in form.fields.values():
            campo.widget.attrs.setdefault('class', 'input')
        return form


class RedefinirSenhaView(CamposComEstilo, auth_views.PasswordResetConfirmView):
    template_name = 'core/redefinir_senha.html'
    success_url = reverse_lazy('login')

    def form_valid(self, form):
        messages.success(self.request, 'Senha nova salva. Já pode entrar.')
        return super().form_valid(form)


class TrocarSenhaView(CamposComEstilo, auth_views.PasswordChangeView):
    template_name = 'core/trocar_senha.html'
    success_url = reverse_lazy('home')

    def form_valid(self, form):
        messages.success(self.request, 'Senha trocada.')
        return super().form_valid(form)


IMAGENS = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.avif'}


@login_required
def arquivo_enviado(request, caminho):
    """Entrega um arquivo de /media/ só para quem está logado. Imagem abre na página; o resto baixa."""
    if '..' in Path(caminho).parts or caminho.startswith(('/', '\\')):
        raise Http404
    try:
        arquivo = default_storage.open(caminho, 'rb')
    except (FileNotFoundError, OSError, ValueError):
        raise Http404
    extensao = Path(caminho).suffix.lower()
    eh_imagem = extensao in IMAGENS
    tipo = (mimetypes.guess_type(caminho)[0] if eh_imagem else None) or 'application/octet-stream'
    resposta = FileResponse(arquivo, content_type=tipo, as_attachment=not eh_imagem, filename=Path(caminho).name)
    resposta['X-Content-Type-Options'] = 'nosniff'
    resposta['Cache-Control'] = 'private, max-age=86400'
    return resposta
