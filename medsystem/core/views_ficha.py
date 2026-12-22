"""Ficha de personagem do Sistema RPG Midiri. Cada usuário edita a sua; o administrador lê a de qualquer um.
Nada é calculado: a ficha que vale é a do Minecraft, esta é só registro.

/ficha/          a sua ficha em modo de exibição (ficha nova abre direto na edição)
/ficha/editar/   o formulário
/ficha/<id>/     a ficha de outra pessoa, só para administradores
/ficha/catalogo/ o que vem do livro: magias para escolher e habilidades que a edição puxa sozinha

As magias do catálogo são de todos; a que alguém escreve à mão fica só na ficha dela.
"""
import json
import re
from pathlib import Path

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import ficha_dados as D
from .models import FichaPersonagem, HabilidadeSistema, MagiaCatalogo, Usuario

CAMPOS_MAGIA = ['nome', 'afinidade', 'circulo', 'custo', 'tipo', 'execucao', 'alcance', 'duracao', 'resistencia',
                'descricao', 'aprimoramentos']
CAMPOS_LONGOS = ('descricao', 'aprimoramentos')
LIMITE_MAGIAS = 300
ARQUIVOS_FICHA = {'.pdf', '.png', '.jpg', '.jpeg', '.webp'}
ABAS_HABILIDADES = [('hab_atributo', 'Atributo', 'fa-dumbbell'), ('hab_classe', 'Classe', 'fa-shield-halved'),
                    ('hab_subclasse', 'Especialização', 'fa-star'), ('hab_raca', 'Raça', 'fa-dna'),
                    ('hab_origem', 'Origem', 'fa-map-location-dot'), ('habilidades', 'Outras', 'fa-ellipsis')]
TEXTOS_FINAIS = ['inventario', 'historia', 'notas']


def limpar_magias(bruto):
    """Recebe o JSON do editor de cards e devolve só o que interessa, sem nada estranho."""
    try:
        lista = json.loads(bruto or '[]')
    except ValueError:
        raise forms.ValidationError('Não deu para ler a lista de magias. Recarregue a página e tente de novo.')
    if not isinstance(lista, list):
        raise forms.ValidationError('Lista de magias inválida.')
    limpas = []
    for m in lista[:LIMITE_MAGIAS]:
        if not isinstance(m, dict):
            continue
        item = {}
        for campo in CAMPOS_MAGIA:
            valor = str(m.get(campo) or '').strip()
            item[campo] = valor[:6000] if campo in CAMPOS_LONGOS else valor[:120]
        if not item['nome']:
            continue
        try:
            item['circulo'] = max(0, min(10, int(item['circulo']))) if item['circulo'] else ''
        except ValueError:
            item['circulo'] = ''
        limpas.append(item)
    return limpas


class FichaForm(forms.ModelForm):
    pericias = forms.MultipleChoiceField(
        label='Perícias proficientes', required=False, widget=forms.CheckboxSelectMultiple,
        choices=[(p, p) for p, _ in D.PERICIAS])
    salvaguardas = forms.MultipleChoiceField(
        label='Salvaguardas proficientes', required=False, widget=forms.CheckboxSelectMultiple,
        choices=[(nome, nome) for _, nome, _ in D.ATRIBUTOS])
    nivel = forms.TypedChoiceField(label='Nível', choices=D.NIVEIS, coerce=int)
    lista_magias = forms.CharField(required=False, widget=forms.HiddenInput)

    class Meta:
        model = FichaPersonagem
        exclude = ['usuario', 'alterada']
        widgets = {
            'feitos': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Nível 1: H-H-D [Honrado]'}),
            'magias': forms.Textarea(attrs={'rows': 3}),
            'inventario': forms.Textarea(attrs={'rows': 5}),
            'historia': forms.Textarea(attrs={'rows': 5}),
            'notas': forms.Textarea(attrs={'rows': 4}),
            **{c: forms.Textarea(attrs={'rows': 9}) for c, _, _ in ABAS_HABILIDADES},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nome in ('raca', 'classe', 'subclasse', 'origem'):
            self.fields[nome].widget.attrs['list'] = f'lista-{nome}'
        for campo, _, _ in D.ATRIBUTOS:
            self.fields[campo].widget.attrs.update({'min': -1, 'max': 6})
        if not self.is_bound:
            self.initial['lista_magias'] = json.dumps(self.instance.lista_magias or [], ensure_ascii=False)

    def clean_arquivo(self):
        arquivo = self.cleaned_data.get('arquivo')
        if arquivo and hasattr(arquivo, 'size'):           # só confere arquivo novo
            if Path(arquivo.name).suffix.lower() not in ARQUIVOS_FICHA:
                raise forms.ValidationError('O arquivo da ficha precisa ser PDF ou imagem (png, jpg, webp).')
            if arquivo.size > 10 * 1024 * 1024:
                raise forms.ValidationError('O arquivo da ficha pode ter até 10 MB.')
        return arquivo

    def clean_lista_magias(self):
        return limpar_magias(self.cleaned_data.get('lista_magias'))


# recursos que viram barra na ficha (se estiverem escritos como "31/39") e aceitam ajuste rápido
BARRAS = [('vida', 'PV', '#e11d48'), ('ressonancia', 'PR', '#0ea5e9'), ('essencia', 'Essência', '#a855f7')]
_FRACAO = re.compile(r'^\s*(-?\d+)\s*/\s*(\d+)\s*$')


def _barra(ficha, campo, rotulo, cor):
    texto = getattr(ficha, campo) or ''
    m = _FRACAO.match(texto)
    atual, maximo = (int(m.group(1)), int(m.group(2))) if m else (None, None)
    pct = max(0, min(100, round(100 * atual / maximo))) if maximo else 0
    return {'campo': campo, 'rotulo': rotulo, 'cor': cor, 'texto': texto, 'atual': atual, 'maximo': maximo, 'pct': pct}


def _base(ficha, dono):
    return {'ficha': ficha, 'dono': dono, 'racas': D.RACAS, 'classes': list(D.CLASSES), 'origens': D.ORIGENS,
            'subclasses': [s for lista in D.CLASSES.values() for s in lista]}


def _exibir(request, ficha, dono, minha):
    sigla = {c: s for c, _, s in D.ATRIBUTOS}
    alvo = {'hab_classe': ficha.classe, 'hab_subclasse': ficha.subclasse, 'hab_raca': ficha.raca,
            'hab_origem': ficha.origem}
    magias = sorted(ficha.lista_magias or [], key=lambda m: (m.get('circulo') == '', m.get('circulo') or 0,
                                                              m.get('nome', '').lower()))
    ctx = _base(ficha, dono)
    ctx.update({
        'minha': minha,
        'nivel_nome': str(dict(D.NIVEIS).get(ficha.nivel, ficha.nivel)).split(' · ', 1)[-1],
        'atributos': [(nome, sigla[c], f'{getattr(ficha, c):+d}') for c, nome, _ in D.ATRIBUTOS],
        'barras': [_barra(ficha, c, rotulo, cor) for c, rotulo, cor in BARRAS],
        'recursos': [(rotulo, getattr(ficha, c)) for c, rotulo in
                     (('classe_armadura', 'CA'), ('pavor', 'Pavor'), ('proficiencia', 'Proficiência'),
                      ('dano_desarmado', 'Desarmado'))],
        'tem_habilidades': any(getattr(ficha, c) for c, _, _ in ABAS_HABILIDADES),
        'pericias': [(p, a, p in (ficha.pericias or [])) for p, a in D.PERICIAS],
        'salvaguardas': [(nome, nome in (ficha.salvaguardas or [])) for _, nome, _ in D.ATRIBUTOS],
        'abas': [(c, rotulo, icone, alvo.get(c, ''), getattr(ficha, c)) for c, rotulo, icone in ABAS_HABILIDADES],
        'magias': magias,
        'afinidades': sorted({m['afinidade'] for m in magias if m.get('afinidade')}, key=str.lower),
        'circulos': sorted({m['circulo'] for m in magias if m.get('circulo', '') != ''}),
        'tipos': sorted({m['tipo'] for m in magias if m.get('tipo')}, key=str.lower),
        'textos': [(FichaPersonagem._meta.get_field(c).verbose_name, getattr(ficha, c)) for c in TEXTOS_FINAIS],
    })
    return render(request, 'core/ficha.html', ctx)


@login_required
def minha_ficha(request):
    ficha, nova = FichaPersonagem.objects.get_or_create(usuario=request.user)
    if nova:
        return redirect('editar-ficha')
    return _exibir(request, ficha, request.user, True)


@login_required
def editar_ficha(request):
    ficha, _ = FichaPersonagem.objects.get_or_create(usuario=request.user)
    if request.method == 'POST':
        form = FichaForm(request.POST, request.FILES, instance=ficha)
        if form.is_valid():
            form.save()
            messages.success(request, 'Ficha salva.')
            return redirect('minha-ficha')
    else:
        form = FichaForm(instance=ficha)
    ctx = _base(ficha, request.user)
    ctx.update({
        'form': form,
        'atributos': [(form[c], sigla) for c, _, sigla in D.ATRIBUTOS],
        'pericias_por_atr': {s: [p for p, a in D.PERICIAS if a == s] for _, _, s in D.ATRIBUTOS},
        'recursos': [form[c] for c in ('vida', 'classe_armadura', 'ressonancia', 'essencia', 'pavor',
                                       'dano_desarmado', 'proficiencia')],
        'abas': [(form[c], rotulo, icone) for c, rotulo, icone in ABAS_HABILIDADES],
        'textos': [form[c] for c in TEXTOS_FINAIS],
    })
    return render(request, 'core/ficha_form.html', ctx)


@login_required
def catalogo(request):
    """O livro em JSON, para a tela de edição: magias do catálogo e habilidades por raça, classe etc."""
    resposta = JsonResponse({
        'magias': [m.como_dict() for m in MagiaCatalogo.objects.all()],
        'habilidades': list(HabilidadeSistema.objects.values('categoria', 'alvo', 'nivel', 'texto')),
    })
    resposta['Cache-Control'] = 'private, max-age=300'
    return resposta


@login_required
def ver_ficha(request, usuario_id):
    if usuario_id == request.user.pk:
        return redirect('minha-ficha')
    if request.user.tipo != 'ADM':
        raise PermissionDenied('Só administradores veem a ficha dos outros.')
    dono = get_object_or_404(Usuario, pk=usuario_id)
    ficha = FichaPersonagem.objects.filter(usuario=dono).first() or FichaPersonagem(usuario=dono)
    return _exibir(request, ficha, dono, False)


@login_required
@require_POST
def ajustar_recurso(request):
    """As setinhas de PV/PR/Essência na ficha: guarda o valor novo, sem conta nenhuma no servidor."""
    campo = request.POST.get('campo')
    valor = (request.POST.get('valor') or '').strip()[:50]
    if campo not in [c for c, _, _ in BARRAS]:
        return JsonResponse({'ok': False}, status=400)
    ficha, _ = FichaPersonagem.objects.get_or_create(usuario=request.user)
    setattr(ficha, campo, valor)
    ficha.save(update_fields=[campo, 'alterada'])
    return JsonResponse({'ok': True, 'valor': valor})
