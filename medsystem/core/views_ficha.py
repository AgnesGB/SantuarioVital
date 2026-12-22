"""Ficha de personagem do Sistema RPG Midiri. Cada usuário edita a sua; o administrador lê a de qualquer um.
Os números são escritos à mão (a ficha que vale é a do Minecraft); as habilidades do livro entram sozinhas.

/ficha/          a sua ficha em modo de exibição (ficha nova abre direto na edição)
/ficha/editar/   o formulário
/ficha/<id>/     a ficha de outra pessoa, só para administradores
/ficha/catalogo/ as magias e técnicas de combate do livro, para escolher na edição
/ficha/habilidades/ os cards de habilidade do livro para uma combinação de raça, classe, nível… (prévia da edição)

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
from .sistema import habilidades as H
from .models import FichaPersonagem, HabilidadeSistema, MagiaCatalogo, Usuario

CAMPOS_MAGIA = ['nome', 'afinidade', 'circulo', 'custo', 'tipo', 'execucao', 'alcance', 'duracao', 'resistencia',
                'descricao', 'aprimoramentos', 'trilha']
CAMPOS_LONGOS = ('descricao', 'aprimoramentos')
LIMITE_MAGIAS = 300
ARQUIVOS_FICHA = {'.pdf', '.png', '.jpg', '.jpeg', '.webp'}
LIMITE_HABILIDADES = 100
# antimagia que só o combatente aprende; Counterspell e Silence servem às duas trilhas
ANTIMAGIA_MARCIAL = {'martial counterspell', 'silence zone', 'reversal', 'kinetic rejection'}
ANTIMAGIA_DAS_DUAS = {'counterspell', 'silence'}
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
        item['trilha'] = 'combate' if item['trilha'] == 'combate' else ''
        limpas.append(item)
    return limpas


def limpar_habilidades(bruto):
    """As habilidades que a pessoa escreveu: nome, categoria (aba) e descrição."""
    try:
        lista = json.loads(bruto or '[]')
    except ValueError:
        raise forms.ValidationError('Não deu para ler as habilidades. Recarregue a página e tente de novo.')
    if not isinstance(lista, list):
        raise forms.ValidationError('Lista de habilidades inválida.')
    limpas = []
    for h in lista[:LIMITE_HABILIDADES]:
        if not isinstance(h, dict):
            continue
        nome = str(h.get('nome') or '').strip()[:120]
        descricao = str(h.get('descricao') or '').strip()[:6000]
        if not nome and not descricao:
            continue
        categoria = h.get('categoria') if h.get('categoria') in H.CATEGORIAS else 'outras'
        limpas.append({'nome': nome or 'Sem nome', 'categoria': categoria, 'descricao': descricao})
    return limpas


def e_tecnica(m):
    """Card de técnica de combate (e não de magia)? Os antigos, sem a marca, são reconhecidos pela afinidade."""
    return m.get('trilha') == 'combate' or H.norma(m.get('afinidade')) == 'fisico'


def trilha_do_catalogo(m):
    nome = H.norma(m.nome)
    if H.norma(m.afinidade) == 'fisico' or nome in ANTIMAGIA_MARCIAL:
        return 'combate'
    return 'ambas' if H.norma(m.afinidade) == 'antimagia' and nome in ANTIMAGIA_DAS_DUAS else ''


class FichaForm(forms.ModelForm):
    pericias = forms.MultipleChoiceField(
        label='Perícias proficientes', required=False, widget=forms.CheckboxSelectMultiple,
        choices=[(p, p) for p, _ in D.PERICIAS])
    salvaguardas = forms.MultipleChoiceField(
        label='Salvaguardas proficientes', required=False, widget=forms.CheckboxSelectMultiple,
        choices=[(nome, nome) for _, nome, _ in D.ATRIBUTOS])
    nivel = forms.TypedChoiceField(label='Nível', choices=D.NIVEIS, coerce=int)
    lista_magias = forms.CharField(required=False, widget=forms.HiddenInput)
    lista_habilidades = forms.CharField(required=False, widget=forms.HiddenInput)
    trilha = forms.ChoiceField(label='Trilha', choices=FichaPersonagem.TRILHAS, widget=forms.RadioSelect,
                               required=False)

    class Meta:
        model = FichaPersonagem
        exclude = ['usuario', 'alterada', *H.CAMPOS_ANTIGOS.values()]
        widgets = {
            'feitos': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Nível 1: H-H-D [Honrado]'}),
            'magias': forms.Textarea(attrs={'rows': 3}),
            'inventario': forms.Textarea(attrs={'rows': 5}),
            'historia': forms.Textarea(attrs={'rows': 5}),
            'notas': forms.Textarea(attrs={'rows': 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nome in ('raca', 'classe', 'subclasse', 'origem'):
            self.fields[nome].widget.attrs['list'] = f'lista-{nome}'
        for campo, _, _ in D.ATRIBUTOS:
            self.fields[campo].widget.attrs.update({'min': -1, 'max': 6})
        if not self.is_bound:
            self.initial['lista_magias'] = json.dumps(self.instance.lista_magias or [], ensure_ascii=False)
            self.initial['lista_habilidades'] = json.dumps(H.proprias(self.instance, blocos_do_livro()),
                                                           ensure_ascii=False)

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

    def clean_lista_habilidades(self):
        return limpar_habilidades(self.cleaned_data.get('lista_habilidades'))

    def clean_trilha(self):
        return self.cleaned_data.get('trilha') or 'magicista'

    def save(self, commit=True):
        for campo in H.CAMPOS_ANTIGOS.values():      # o que havia de próprio nas abas antigas já veio como card
            setattr(self.instance, campo, '')
        return super().save(commit)


def blocos_do_livro():
    return list(HabilidadeSistema.objects.all())


# recursos que viram barra na ficha (se estiverem escritos como "31/39") e aceitam ajuste rápido
BARRAS = [('vida', 'PV', '#e11d48'), ('ressonancia', 'PR', '#0ea5e9'), ('folego', 'PF', '#f97316'),
          ('essencia', 'Essência', '#a855f7')]
BARRA_DA_TRILHA = {'ressonancia': ('magicista', 'ambos'), 'folego': ('combatente', 'ambos')}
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


def _lista(itens, tecnicas):
    """Uma aba de cards (magias ou técnicas) com o que os filtros dela oferecem."""
    itens = sorted(itens, key=lambda m: (m.get('circulo') == '', m.get('circulo') or 0, m.get('nome', '').lower()))
    return {
        'tecnicas': tecnicas, 'itens': itens,
        'chave': 'tecnicas' if tecnicas else 'magias',
        'titulo': 'Técnicas' if tecnicas else 'Magias',
        'icone': 'fa-hand-fist' if tecnicas else 'fa-wand-sparkles',
        'custo': 'PF' if tecnicas else 'PR', 'nivel': 'Grau' if tecnicas else 'Círculo',
        'afinidades': sorted({m['afinidade'] for m in itens if m.get('afinidade')}, key=str.lower),
        'circulos': sorted({m['circulo'] for m in itens if m.get('circulo', '') != ''}),
        'tipos': sorted({m['tipo'] for m in itens if m.get('tipo')}, key=str.lower),
    }


def _exibir(request, ficha, dono, minha):
    sigla = {c: s for c, _, s in D.ATRIBUTOS}
    todas = ficha.lista_magias or []
    listas = []
    if ficha.trilha in ('magicista', 'ambos'):
        listas.append(_lista([m for m in todas if not e_tecnica(m)], False))
    if ficha.trilha in ('combatente', 'ambos'):
        listas.append(_lista([m for m in todas if e_tecnica(m)], True))
    ctx = _base(ficha, dono)
    ctx.update({
        'minha': minha,
        'nivel_nome': str(dict(D.NIVEIS).get(ficha.nivel, ficha.nivel)).split(' · ', 1)[-1],
        'atributos': [(nome, sigla[c], f'{getattr(ficha, c):+d}') for c, nome, _ in D.ATRIBUTOS],
        'barras': [_barra(ficha, c, rotulo, cor) for c, rotulo, cor in BARRAS
                   if ficha.trilha in BARRA_DA_TRILHA.get(c, (ficha.trilha,))],
        'recursos': [(rotulo, getattr(ficha, c)) for c, rotulo in
                     (('classe_armadura', 'CA'), ('pavor', 'Pavor'), ('proficiencia', 'Proficiência'),
                      ('dano_desarmado', 'Desarmado'))],
        'pericias': [(p, a, p in (ficha.pericias or [])) for p, a in D.PERICIAS],
        'salvaguardas': [(nome, nome in (ficha.salvaguardas or [])) for _, nome, _ in D.ATRIBUTOS],
        'grupos': H.da_ficha(ficha, blocos_do_livro()),
        'listas': listas,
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
        'recursos': [form[c] for c in ('vida', 'classe_armadura', 'ressonancia', 'folego', 'essencia', 'pavor',
                                       'dano_desarmado', 'proficiencia')],
        'categorias': [(c, r) for c, r, _ in H.GRUPOS],
        'textos': [form[c] for c in TEXTOS_FINAIS],
    })
    return render(request, 'core/ficha_form.html', ctx)


@login_required
def catalogo(request):
    """O livro em JSON, para a tela de edição: magias e técnicas de combate (trilha diz de quem é cada uma)."""
    magias = []
    for m in MagiaCatalogo.objects.all():
        d = m.como_dict()
        d['trilha'] = trilha_do_catalogo(m)
        magias.append(d)
    resposta = JsonResponse({'magias': magias})
    resposta['Cache-Control'] = 'private, max-age=300'
    return resposta


def _inteiro(texto, minimo, maximo):
    try:
        return max(minimo, min(maximo, int(texto)))
    except (TypeError, ValueError):
        return 0


@login_required
def previa_habilidades(request):
    """Os cards do livro para o que está escolhido na tela de edição, antes de salvar."""
    g = request.GET
    ficha = FichaPersonagem(raca=g.get('raca', '')[:100], classe=g.get('classe', '')[:100],
                            subclasse=g.get('subclasse', '')[:100], origem=g.get('origem', '')[:100],
                            nivel=_inteiro(g.get('nivel'), 0, 5))
    for campo, _, _ in D.ATRIBUTOS:
        setattr(ficha, campo, _inteiro(g.get(campo), -5, 10))
    blocos = blocos_do_livro()
    grupos = [gr for gr in H.da_ficha(ficha, blocos, minhas=[]) if gr['chave'] != 'outras']
    return render(request, 'core/_ficha_habilidades.html', {'grupos': grupos, 'previa': True, 'sem_livro': not blocos})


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
