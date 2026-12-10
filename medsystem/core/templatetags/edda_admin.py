"""Filtros da página inicial do admin (ícone e contagem de cada tabela)."""
from django import template

register = template.Library()

ICONES = {
    'usuario': 'fa-user-shield', 'user': 'fa-user', 'group': 'fa-users',
    'doenca': 'fa-virus', 'paciente': 'fa-user-injured', 'cidade': 'fa-city',
    'besta': 'fa-dragon', 'relatorioexpedicao': 'fa-compass', 'diagnostico': 'fa-stethoscope',
    'registromedico': 'fa-notes-medical', 'raca': 'fa-people-group', 'ingrediente': 'fa-leaf',
    'remedio': 'fa-prescription-bottle-medical', 'remedioingrediente': 'fa-mortar-pestle',
    'anotacaopessoal': 'fa-note-sticky', 'tema': 'fa-bookmark', 'livro': 'fa-book',
    'comentariolivro': 'fa-comment', 'mapateorizacao': 'fa-diagram-project', 'imagem': 'fa-image',
    'notalingua': 'fa-scroll', 'configlingua': 'fa-gear',
}


@register.filter
def icone_admin(object_name):
    return ICONES.get(str(object_name).lower(), 'fa-table')


@register.filter
def contagem_admin(entrada):
    """Recebe o item de app_list (dict); a classe vem em entrada['model']."""
    try:
        return entrada['model']._default_manager.count()
    except Exception:
        return None
