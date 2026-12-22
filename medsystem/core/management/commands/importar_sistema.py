"""Carrega no banco o catálogo do Sistema RPG Midiri: as magias do livro e as habilidades de raça,
classe, especialização, origem e atributo que a ficha puxa sozinha.

    python manage.py importar_sistema

Usa os arquivos que já vêm no repositório (core/sistema/magias.json e habilidades.json). Pode rodar
quantas vezes quiser: o catálogo é trocado inteiro pelo do arquivo. As fichas não são tocadas, nem as
magias que cada um já copiou ou inventou.

Quando o PDF do sistema mudar, gere os arquivos de novo (na sua máquina, que tem o pdftotext):

    pdftotext -enc UTF-8 "Sistema RPG Midiri.pdf" sistema.txt
    python manage.py importar_sistema --texto sistema.txt

Isso regrava os dois .json (para commitar) e já carrega no banco.
"""
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.models import HabilidadeSistema, MagiaCatalogo
from core.sistema.extrair import extrair, ler_texto

PASTA = Path(__file__).resolve().parents[2] / 'sistema'


def carregar(magias, habilidades):
    """Troca o catálogo inteiro. Devolve (quantas magias, quantas habilidades)."""
    with transaction.atomic():
        MagiaCatalogo.objects.all().delete()
        HabilidadeSistema.objects.all().delete()
        MagiaCatalogo.objects.bulk_create(
            MagiaCatalogo(**{**m, 'circulo': m['circulo'] if m.get('circulo') not in ('', None) else None})
            for m in magias)
        HabilidadeSistema.objects.bulk_create(HabilidadeSistema(**h) for h in habilidades)
    return len(magias), len(habilidades)


def ler_arquivos():
    return (json.loads((PASTA / 'magias.json').read_text(encoding='utf8')),
            json.loads((PASTA / 'habilidades.json').read_text(encoding='utf8')))


class Command(BaseCommand):
    help = 'Carrega as magias e habilidades do Sistema RPG Midiri no catálogo da ficha.'

    def add_arguments(self, parser):
        parser.add_argument('--texto', help='Texto do PDF (pdftotext -enc UTF-8) para gerar o catálogo de novo.')
        parser.add_argument('--se-vazio', action='store_true',
                            help='Só carrega se o catálogo estiver vazio (é o que o servidor roda ao subir).')

    def handle(self, *args, texto=None, se_vazio=False, **opts):
        if se_vazio and MagiaCatalogo.objects.exists():
            return
        if texto:
            arq = Path(texto)
            if not arq.exists():
                raise CommandError(f'Não achei {arq}')
            try:
                magias, habilidades, avisos = extrair(ler_texto(arq))
            except ValueError as e:
                raise CommandError(str(e))
            for a in avisos:
                self.stdout.write(self.style.WARNING(f'aviso: {a}'))
            for nome, dados in (('magias.json', magias), ('habilidades.json', habilidades)):
                (PASTA / nome).write_text(json.dumps(dados, ensure_ascii=False, indent=1) + '\n', encoding='utf8')
        else:
            magias, habilidades = ler_arquivos()
        m, h = carregar(magias, habilidades)
        self.stdout.write(self.style.SUCCESS(f'Catálogo carregado: {m} magias e {h} habilidades do livro.'))
