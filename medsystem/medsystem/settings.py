"""Configuração do Santuário (Edda).

Nada sensível fica neste arquivo: em produção tudo vem de variáveis de ambiente (veja DEPLOY_RENDER.md).
Sem nenhuma variável definida o projeto sobe em modo de desenvolvimento, na sua máquina.

    SECRET_KEY        chave secreta do Django (obrigatória em produção)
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
# Modo de desenvolvimento só liga sozinho quando é você rodando "python manage.py ..." na sua máquina
# (sem SECRET_KEY e fora do Render). Um servidor de verdade sem SECRET_KEY se recusa a subir.
_PELO_MANAGE = Path(sys.argv[0]).name == 'manage.py'
DEBUG = os.environ.get('DEBUG', '1' if _PELO_MANAGE and not NO_RENDER and not os.environ.get('SECRET_KEY') else '') == '1'

SECRET_KEY = os.environ.get('SECRET_KEY', '')
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured('Defina a variável de ambiente SECRET_KEY (veja DEPLOY_RENDER.md).')
    SECRET_KEY = 'so-para-desenvolvimento-na-sua-maquina-nao-use-em-producao'

ALLOWED_HOSTS = _lista('ALLOWED_HOSTS')
if os.environ.get('RENDER_EXTERNAL_HOSTNAME'):
    ALLOWED_HOSTS.append(os.environ['RENDER_EXTERNAL_HOSTNAME'])
if DEBUG:
    ALLOWED_HOSTS += ['localhost', '127.0.0.1', '[::1]']
CSRF_TRUSTED_ORIGINS = [f'https://{h}' for h in ALLOWED_HOSTS if h not in ('localhost', '127.0.0.1', '[::1]')]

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
    "whitenoise.middleware.WhiteNoiseMiddleware",      # CSS/JS comprimidos e com cache longo, sem servidor à parte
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
DADOS_DIR = Path(os.environ.get('DADOS_DIR') or BASE_DIR)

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
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage" if DEBUG
                    else "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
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
ATRAS_DE_PROXY = NO_RENDER                     # no Render o IP real e o https vêm nos cabeçalhos do proxy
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
