"""Ficha de personagem do Sistema RPG Midiri. Cada usuário edita a sua; o administrador lê a de qualquer um.
Nada é calculado: a ficha que vale é a do Minecraft, esta é só registro."""
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render

from . import ficha_dados as D
from .models import FichaPersonagem, Usuario


class FichaForm(forms.ModelForm):
    pericias = forms.MultipleChoiceField(
        label='Perícias proficientes', required=False, widget=forms.CheckboxSelectMultiple,
        choices=[(p, p) for p, _ in D.PERICIAS])
    salvaguardas = forms.MultipleChoiceField(
        label='Salvaguardas proficientes', required=False, widget=forms.CheckboxSelectMultiple,
        choices=[(nome, nome) for _, nome, _ in D.ATRIBUTOS])
    nivel = forms.TypedChoiceField(label='Nível', choices=D.NIVEIS, coerce=int)

    class Meta:
        model = FichaPersonagem
        exclude = ['usuario', 'alterada']
        widgets = {
            'feitos': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Nível 1: H-H-D [Honrado]'}),
            'magias': forms.Textarea(attrs={'rows': 8}),
            'habilidades': forms.Textarea(attrs={'rows': 8}),
            'inventario': forms.Textarea(attrs={'rows': 5}),
            'historia': forms.Textarea(attrs={'rows': 5}),
            'notas': forms.Textarea(attrs={'rows': 4}),
        }

    def __init__(self, *args, so_leitura=False, **kwargs):
        super().__init__(*args, **kwargs)
        for nome in ('raca', 'classe', 'subclasse', 'origem'):
            self.fields[nome].widget.attrs['list'] = f'lista-{nome}'
        for campo, _, _ in D.ATRIBUTOS:
            self.fields[campo].widget.attrs.update({'min': -1, 'max': 6})
        if so_leitura:
            for f in self.fields.values():
                f.disabled = True


def _contexto(form, ficha, dono, pode_editar):
    campos_atr = [(form[c], sigla) for c, _, sigla in D.ATRIBUTOS]
    sigla = {nome: s for _, nome, s in D.ATRIBUTOS}
    return {
        'form': form, 'ficha': ficha, 'dono': dono, 'pode_editar': pode_editar,
        'atributos': campos_atr,
        'pericias_por_atr': {s: [p for p, a in D.PERICIAS if a == s] for _, _, s in D.ATRIBUTOS},
        'sigla_salvaguarda': sigla,
        'racas': D.RACAS, 'classes': list(D.CLASSES), 'origens': D.ORIGENS,
        'subclasses': [s for lista in D.CLASSES.values() for s in lista],
        'recursos': [form[c] for c in ('vida', 'classe_armadura', 'ressonancia', 'essencia', 'pavor',
                                       'dano_desarmado', 'proficiencia')],
        'textos': [form[c] for c in ('magias', 'habilidades', 'inventario', 'historia', 'notas')],
    }


@login_required
def minha_ficha(request):
    ficha, _ = FichaPersonagem.objects.get_or_create(usuario=request.user)
    if request.method == 'POST':
        form = FichaForm(request.POST, request.FILES, instance=ficha)
        if form.is_valid():
            form.save()
            messages.success(request, 'Ficha salva.')
            return redirect('minha-ficha')
    else:
        form = FichaForm(instance=ficha)
    return render(request, 'core/ficha.html', _contexto(form, ficha, request.user, True))


@login_required
def ver_ficha(request, usuario_id):
    if usuario_id == request.user.pk:
        return redirect('minha-ficha')
    if request.user.tipo != 'ADM':
        raise PermissionDenied('Só administradores veem a ficha dos outros.')
    dono = get_object_or_404(Usuario, pk=usuario_id)
    ficha = FichaPersonagem.objects.filter(usuario=dono).first() or FichaPersonagem(usuario=dono)
    form = FichaForm(instance=ficha, so_leitura=True)
    return render(request, 'core/ficha.html', _contexto(form, ficha, dono, False))
