"""Copia a página e o documento mais novos da Língua Antiga para dentro do Santuário.

    python manage.py atualizar_lingua "C:/.../MidiriTheGame/Midiri Documentos"

A pasta é a "Midiri Documentos" (com paginas/lingua_antiga_de_ellonius.html e docs/lingua_antiga.md).
Também dá para definir a variável de ambiente LINGUA_ANTIGA_ORIGEM e rodar sem argumento.
"""
import os
import shutil
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from core.lingua_ia import PASTA

ARQUIVOS = [('paginas/lingua_antiga_de_ellonius.html', 'pagina.html'), ('docs/lingua_antiga.md', 'lingua_antiga.md')]


class Command(BaseCommand):
    help = 'Atualiza a página e o documento da Língua Antiga a partir da pasta "Midiri Documentos".'

    def add_arguments(self, parser):
        parser.add_argument('origem', nargs='?', default=os.environ.get('LINGUA_ANTIGA_ORIGEM', ''))

    def handle(self, *args, origem='', **opts):
        if not origem:
            raise CommandError('Informe a pasta "Midiri Documentos" (ou defina LINGUA_ANTIGA_ORIGEM).')
        base = Path(origem)
        copiados = 0
        for de, para in ARQUIVOS:
            arq = base / de
            if arq.exists():
                shutil.copyfile(arq, PASTA / para)
                copiados += 1
                self.stdout.write(f'{de} -> core/lingua_antiga/{para}')
            else:
                self.stderr.write(f'não achei {arq}')
        if not copiados:
            raise CommandError('Nada copiado: confira a pasta.')
        self.stdout.write(self.style.SUCCESS(f'{copiados} arquivo(s) atualizado(s).'))
