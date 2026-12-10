"""Deixa o admin em português sem mudar o idioma do resto do site."""
from django.utils import translation


class AdminEmPortugues:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.path.startswith('/admin/'):
            return self.get_response(request)
        translation.activate('pt-br')
        request.LANGUAGE_CODE = 'pt-br'
        try:
            return self.get_response(request)
        finally:
            translation.deactivate()  # o resto do site continua no idioma padrão
