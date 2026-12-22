from django.conf import settings
from django.contrib import admin
from django.contrib.staticfiles.views import serve as servir_estatico
from django.urls import include, path, re_path
from django.views.decorators.cache import cache_control

urlpatterns = [
    path('', include('core.urls')),
    path('admin/', admin.site.urls),
]

# Reserva para o CSS e o JS do projeto: com o WhiteNoise funcionando o pedido nem chega aqui; se ele não
# estiver instalado no Python do servidor, o próprio Django entrega e o site não fica sem estilo.
if not settings.NO_RENDER:
    urlpatterns.append(re_path(r'^static/(?P<path>.*)$', cache_control(public=True, max_age=600)(servir_estatico),
                               {'insecure': True}))
