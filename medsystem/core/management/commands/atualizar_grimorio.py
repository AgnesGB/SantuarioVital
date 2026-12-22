"""Copia a página mais nova do Grimório do Ritualista para dentro do Santuário.

    python manage.py atualizar_grimorio "C:/.../MidiriTheGame/Midiri Documentos"

A pasta é a "Midiri Documentos" (com paginas/grimorio_do_ritualista.html).
Também dá para definir a variável de ambiente GRIMORIO_ORIGEM e rodar sem argumento.
Os rituais escritos no site ficam no banco e não são tocados.
"""
import os
import shutil
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from core.views_grimorio import PASTA

ORIGEM = 'paginas/grimorio_do_ritualista.html'


class Command(BaseCommand):
    help = 'Atualiza a página do Grimório do Ritualista a partir da pasta "Midiri Documentos".'

    def add_arguments(self, parser):
        parser.add_argument('origem', nargs='?', default=os.environ.get('GRIMORIO_ORIGEM', ''))

    def handle(self, *args, origem='', **opts):
        if not origem:
            raise CommandError('Informe a pasta "Midiri Documentos" (ou defina GRIMORIO_ORIGEM).')
        arq = Path(origem) / ORIGEM
        if not arq.exists():
            raise CommandError(f'Não achei {arq}')
        shutil.copyfile(arq, PASTA / 'pagina.html')
        self.stdout.write(self.style.SUCCESS(f'{ORIGEM} -> core/grimorio/pagina.html'))
