"""Configuração do Santuário (Edda).

Nada sensível fica neste arquivo. Sem nenhuma variável definida o projeto sobe em modo de desenvolvimento
na sua máquina, e no PythonAnywhere sobe em produção sozinho (veja DEPLOY_PYTHONANYWHERE.md): o domínio é
descoberto pelo arquivo WSGI de lá e a chave secreta é criada uma vez num arquivo fora do git.
No Render tudo vem de variáveis de ambiente (DEPLOY_RENDER.md).

    SECRET_KEY        chave secreta do Django (obrigatória no Render; fora dele é criada em .chave_secreta)
    DEBUG             "1" liga o modo de desenvolvimento (nunca em produção)
    ALLOWED_HOSTS     domínios, separados por vírgula (o do Render entra sozinho)
    DATABASE_URL      banco Postgres; sem ela usa o SQLite em DADOS_DIR
    DADOS_DIR         pasta que não se apaga entre deploys (disco do Render): guarda o SQLite e os uploads
    CLOUDINARY_URL    opcional: guarda os uploads no Cloudinary em vez do disco
    CODIGO_CONVITE    opcional: se definido, só cria conta quem souber o código
    LINGUA_IA_CHAVE   opcional: chave da IA do tradutor da Língua Antiga
"""
import os
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def _lista(nome):
    return [v.strip() for v in os.environ.get(nome, '').split(',') if v.strip()]


NO_RENDER = bool(os.environ.get('RENDER'))


def _sites_do_pythonanywhere():
    """No PythonAnywhere cada site tem /var/www/<usuario>_pythonanywhere_com_wsgi.py: o nome dá o domínio."""
    try:
        return [a.name[:-len('_wsgi.py')].replace('_', '.') for a in Path('/var/www').glob('*_pythonanywhere_com_wsgi.py')]
    except OSError:
        return []


_SITES_PA = _sites_do_pythonanywhere()
NO_PYTHONANYWHERE = bool(_SITES_PA or os.environ.get('PYTHONANYWHERE_DOMAIN'))
EM_SERVIDOR = NO_RENDER or NO_PYTHONANYWHERE

# Modo de desenvolvimento só liga sozinho quando é você rodando "python manage.py ..." na sua máquina.
_PELO_MANAGE = Path(sys.argv[0]).name == 'manage.py'
DEBUG = os.environ.get('DEBUG', '1' if _PELO_MANAGE and not EM_SERVIDOR and not os.environ.get('SECRET_KEY') else '') == '1'

DADOS_DIR = Path(os.environ.get('DADOS_DIR') or BASE_DIR)      # banco, uploads e a chave: o que não vai para o git


def _chave_do_arquivo():
    """Fora do Render a chave secreta mora num arquivo ao lado do banco, criado na primeira vez."""
    from django.core.management.utils import get_random_secret_key
    arquivo = DADOS_DIR / '.chave_secreta'
    try:
        chave = arquivo.read_text(encoding='utf-8').strip()
    except OSError:
        chave = ''
    if len(chave) < 40:
        chave = get_random_secret_key()
        arquivo.write_text(chave, encoding='utf-8')
        try:
            arquivo.chmod(0o600)
        except OSError:
            pass
    return chave


SECRET_KEY = os.environ.get('SECRET_KEY', '')
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = 'so-para-desenvolvimento-na-sua-maquina-nao-use-em-producao'
    elif NO_RENDER:
        raise ImproperlyConfigured('Defina a variável de ambiente SECRET_KEY (veja DEPLOY_RENDER.md).')
    else:
        SECRET_KEY = _chave_do_arquivo()

ALLOWED_HOSTS = _lista('ALLOWED_HOSTS') + _SITES_PA
if os.environ.get('RENDER_EXTERNAL_HOSTNAME'):
    ALLOWED_HOSTS.append(os.environ['RENDER_EXTERNAL_HOSTNAME'])
if NO_PYTHONANYWHERE and not ALLOWED_HOSTS:      # sem o arquivo WSGI à vista (console): o domínio é o do usuário
    ALLOWED_HOSTS.append(f"{(os.environ.get('USER') or Path.home().name).lower()}.pythonanywhere.com")
if DEBUG:
    ALLOWED_HOSTS += ['localhost', '127.0.0.1', '[::1]']
CSRF_TRUSTED_ORIGINS = [f'https://{h}' for h in ALLOWED_HOSTS if h not in ('localhost', '127.0.0.1', '[::1]')]

try:
    import whitenoise  # noqa: F401
    TEM_WHITENOISE = True
except ImportError:      # sem ele o site sobe, mas o CSS só aparece se /static/ estiver mapeado no servidor
    TEM_WHITENOISE = False

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    'core',
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    *(["whitenoise.middleware.WhiteNoiseMiddleware"] if TEM_WHITENOISE else []),      # serve o CSS/JS do próprio projeto
    "django.middleware.gzip.GZipMiddleware",           # páginas e JSON (catálogo da ficha) comprimidos
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "core.middleware_admin.AdminEmPortugues",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "medsystem.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],  # templates/admin: tema do painel
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                'core.context_processors.medico_context',
            ],
        },
    },
]

WSGI_APPLICATION = "medsystem.wsgi.application"

# ---------------------------------------------------------------- dados: banco e arquivos enviados
if os.environ.get('DATABASE_URL'):
    import dj_database_url
    DATABASES = {"default": dj_database_url.parse(os.environ['DATABASE_URL'], conn_max_age=600, conn_health_checks=True)}
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": DADOS_DIR / "db.sqlite3"}}

MEDIA_URL = '/media/'
MEDIA_ROOT = DADOS_DIR / 'media'

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    # no Render o build roda o collectstatic e os arquivos ganham nome com hash (cache longo);
    # nos outros lugares o WhiteNoise serve direto das pastas static/, sem precisar de collectstatic
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage" if NO_RENDER and TEM_WHITENOISE
                    else "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
WHITENOISE_USE_FINDERS = not NO_RENDER
WHITENOISE_MAX_AGE = 600
if os.environ.get('CLOUDINARY_URL'):
    INSTALLED_APPS += ['cloudinary_storage', 'cloudinary']
    STORAGES["default"] = {"BACKEND": "cloudinary_storage.storage.MediaCloudinaryStorage"}

DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024      # corpo de formulário/JSON
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

# ---------------------------------------------------------------- contas e senhas
AUTH_USER_MODEL = 'core.Usuario'
LOGIN_URL = '/login/'
LOGIN_REDIRECT_URL = 'home'
LOGOUT_REDIRECT_URL = 'home'
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24          # o link de senha gerado pelo administrador vale 1 dia
CODIGO_CONVITE = os.environ.get('CODIGO_CONVITE', '')

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ---------------------------------------------------------------- segurança
ATRAS_DE_PROXY = EM_SERVIDOR                   # no servidor o IP real e o https vêm nos cabeçalhos do proxy
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'
X_FRAME_OPTIONS = 'DENY'
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False
    LOGGING = {
        'version': 1, 'disable_existing_loggers': False,
        'handlers': {'console': {'class': 'logging.StreamHandler'}},
        'root': {'handlers': ['console'], 'level': 'WARNING'},
    }

# ---------------------------------------------------------------- idioma e hora
LANGUAGE_CODE = "en-us"      # o admin vai para português pelo middleware AdminEmPortugues
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Chave da IA do tradutor da Língua Antiga (Gemini). Fica fora do código: defina a variável de
# ambiente LINGUA_IA_CHAVE no servidor, ou cole a chave na aba Configurações da página.
LINGUA_IA_CHAVE = os.environ.get('LINGUA_IA_CHAVE', '')
