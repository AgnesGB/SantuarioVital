"""Transforma os blocos de texto do livro (HabilidadeSistema) em habilidades separadas, uma por card,
e monta o que cada ficha tem: atributos, classe e especialização até o nível, raça e origem.

O texto do livro vem assim:
    ➤ Nome: o que faz;            uma habilidade
       • detalhe                  continua a de cima
    ➤ [+] Nome: ...               habilidade que a especialização acrescenta   ([⇄] = troca uma da classe)
    Nome. O que faz.              traço de raça
    Salvaguarda: Força ou ...     número, vira etiqueta no topo do grupo
"""
import re
import unicodedata

from .. import ficha_dados as D

GRUPOS = [('atributo', 'Atributo', 'fa-dumbbell'), ('classe', 'Classe', 'fa-shield-halved'),
          ('subclasse', 'Especialização', 'fa-star'), ('raca', 'Raça', 'fa-dna'),
          ('origem', 'Origem', 'fa-map-location-dot'), ('outras', 'Outras', 'fa-ellipsis')]
CATEGORIAS = [g[0] for g in GRUPOS]
# os campos de texto antigos da ficha, de quando as habilidades eram um textão por aba
CAMPOS_ANTIGOS = {'atributo': 'hab_atributo', 'classe': 'hab_classe', 'subclasse': 'hab_subclasse',
                  'raca': 'hab_raca', 'origem': 'hab_origem', 'outras': 'habilidades'}
MARCAS = {'+': 'Nova', '⇄': 'Troca', '-': 'Limita'}

_MARCA = re.compile(r'^\[([+⇄-])\]\s*')
_NOME = re.compile(r'^(.{2,70}?)(?::\s+| [-–] )(.+)$', re.S)
_TRACO = re.compile(r'^([^.:]{2,50})\.\s+(.+)$', re.S)
_NUMERO = re.compile(r'^(Deslocamento|Ponto de Vida Base|Salvaguarda):\s*(.+)$')
_PV_NIVEL = re.compile(r'^Valor de Pontos de Vida\s+((?:\+?\d+\s*){6})$')
_TABELA_PV = ('Pontos de Vida Adicionais', 'Nível', '0 1 2 3 4 5', 'Lembrando que esses valores')
_PROSA = re.compile(r'[.;:!?]$')


def norma(texto):
    texto = unicodedata.normalize('NFD', str(texto or ''))
    return ''.join(c for c in texto if unicodedata.category(c) != 'Mn').strip().lower()


def _so_letras(texto):
    return re.sub(r'[^a-z0-9]', '', norma(texto))


def _juntar_tabela(linhas):
    """O PDF quebra tabela em uma célula por linha; pedacinhos seguidos voltam para uma linha só."""
    saida, curtas = [], []

    def fechar():
        if curtas:
            saida.append(' · '.join(curtas) if len(curtas) > 1 else curtas[0])
            curtas.clear()
    for linha in linhas:
        if len(linha) <= 24 and not _PROSA.search(linha) and not linha.startswith('•'):
            curtas.append(linha)
        else:
            fechar()
            saida.append(linha)
    fechar()
    return saida


def partir(categoria, nivel, texto):
    """Um bloco do livro -> {'intro': str, 'numeros': [(rótulo, valor)], 'itens': [{'nome', 'marca', 'texto'}]}."""
    intro, numeros, itens, atual = [], [], [], None
    em_obras = False
    for bruta in (texto or '').split('\n'):
        linha = bruta.strip()
        if not linha:
            continue
        if linha.lower() == 'em desenvolvimento':
            em_obras = True
            continue
        if linha.startswith('➤'):
            corpo = linha[1:].strip()
            marca = ''
            m = _MARCA.match(corpo)
            if m:
                marca, corpo = m.group(1), corpo[m.end():]
            m = _NOME.match(corpo)
            nome, resto = (m.group(1).strip(), m.group(2).strip()) if m and '.' not in m.group(1) else ('', corpo)
            atual = {'nome': nome, 'marca': marca, 'linhas': [resto]}
            itens.append(atual)
        elif linha.startswith('•'):
            (atual['linhas'] if atual else intro).append('• ' + linha[1:].strip())
        elif atual is not None:
            atual['linhas'].append(linha)
        else:
            m = _NUMERO.match(linha)
            pv = _PV_NIVEL.match(linha)
            if m:
                numeros.append((m.group(1).replace('Ponto de Vida Base', 'PV base'), m.group(2).rstrip('.')))
            elif pv:
                numeros.append(('PV por nível', pv.group(1).split()))
            elif linha.startswith(_TABELA_PV):
                continue
            elif categoria == 'raca' and _TRACO.match(linha):
                m = _TRACO.match(linha)
                itens.append({'nome': m.group(1).strip(), 'marca': '', 'linhas': [m.group(2).strip()]})
            else:
                intro.append(linha)
    if em_obras and nivel is not None:
        intro = []          # o texto solto depois de "Em Desenvolvimento" é a apresentação das especializações
    for item in itens:
        item['texto'] = '\n'.join(_juntar_tabela(item.pop('linhas'))).rstrip(';').strip()
    return {'intro': '\n'.join(intro), 'numeros': numeros, 'itens': itens}


def _vale(bloco, ficha, valores):
    """Esse bloco do livro entra na ficha?"""
    if bloco.categoria == 'atributo':
        v = valores.get(bloco.alvo)
        if v is None or bloco.nivel is None:
            return False
        return v <= bloco.nivel if bloco.nivel < 0 else v >= bloco.nivel
    alvo = norma({'raca': ficha.raca, 'classe': ficha.classe, 'subclasse': ficha.subclasse,
                  'origem': ficha.origem}.get(bloco.categoria))
    if not alvo or norma(bloco.alvo) != alvo:
        return False
    return bloco.nivel is None or bloco.nivel <= (ficha.nivel or 0)


def _linhas_do_livro(blocos):
    """Tudo o que o livro diz, linha a linha, por categoria: serve para reconhecer texto antigo copiado dele."""
    conhecidas = {c: set() for c in CATEGORIAS}
    for b in blocos:
        for linha in b.texto.split('\n'):
            conhecidas[b.categoria].add(_so_letras(linha))
    return conhecidas


_CABECALHO = re.compile(r'^—\s*Nível\s*-?\d+\s*—$')
_PREFIXO_ATR = re.compile(r'^[A-Za-zÀ-ÿ]+ -?\d+:\s*')


def antigas(ficha, blocos):
    """O que a pessoa escreveu à mão nas abas antigas (o que era cópia do livro some: agora vem sozinho)."""
    conhecidas = _linhas_do_livro(blocos)
    saida = []
    for categoria, campo in CAMPOS_ANTIGOS.items():
        texto = (getattr(ficha, campo, '') or '').strip()
        if not texto:
            continue
        minhas = []
        for linha in texto.split('\n'):
            limpa = linha.strip()
            if _CABECALHO.match(limpa):
                continue
            chave = _so_letras(_PREFIXO_ATR.sub('', limpa) if categoria == 'atributo' else limpa)
            if chave and chave in conhecidas[categoria]:
                continue
            minhas.append(linha.rstrip())
        minhas = '\n'.join(minhas).strip()
        if minhas:
            saida.append({'nome': 'Anotações', 'categoria': categoria, 'descricao': minhas})
    return saida


def proprias(ficha, blocos):
    """As habilidades que a pessoa escreveu: a lista nova mais o que sobrou das abas antigas."""
    return list(ficha.lista_habilidades or []) + antigas(ficha, blocos)


def da_ficha(ficha, blocos, minhas=None):
    """Os grupos da aba Habilidades, na ordem das abas. Cada item: nome, texto, nivel, marca, minha."""
    valores = {sigla: getattr(ficha, campo) for campo, _, sigla in D.ATRIBUTOS}
    nome_atr = {sigla: nome for _, nome, sigla in D.ATRIBUTOS}
    alvos = {'classe': ficha.classe, 'subclasse': ficha.subclasse, 'raca': ficha.raca, 'origem': ficha.origem}
    grupos = {c: {'chave': c, 'rotulo': r, 'icone': i, 'alvo': alvos.get(c, ''), 'intro': '', 'numeros': [], 'itens': []}
              for c, r, i in GRUPOS}
    for b in blocos:
        if not _vale(b, ficha, valores):
            continue
        g = grupos[b.categoria]
        if b.categoria == 'atributo':
            g['itens'].append({'nome': f'{nome_atr.get(b.alvo, b.alvo)} {b.nivel}', 'texto': b.texto.strip(),
                               'nivel': None, 'marca': '', 'minha': False})
            continue
        partes = partir(b.categoria, b.nivel, b.texto)
        if partes['intro'] and b.nivel is None:
            g['intro'] = (g['intro'] + '\n' + partes['intro']).strip()
        for rotulo, valor in partes['numeros']:
            if rotulo == 'PV por nível':
                n = min(max(ficha.nivel or 0, 0), len(valor) - 1)
                rotulo, valor = f'PV adicional (nível {n})', valor[n]
            g['numeros'].append((rotulo, valor))
        soltos = [item['texto'] for item in partes['itens'] if not item['nome']]
        if soltos:      # linhas sem nome ("Você é proficiente em…") viram um card só, antes das habilidades do nível
            g['itens'].append({'nome': 'Proficiências e ajustes', 'texto': '\n'.join('• ' + s for s in soltos),
                               'nivel': b.nivel, 'marca': '', 'minha': False})
        for item in partes['itens']:
            if item['nome']:
                g['itens'].append({'nome': item['nome'], 'texto': item['texto'], 'nivel': b.nivel,
                                   'marca': MARCAS.get(item['marca'], ''), 'minha': False})
    for h in (proprias(ficha, blocos) if minhas is None else minhas):
        categoria = h.get('categoria') if h.get('categoria') in grupos else 'outras'
        grupos[categoria]['itens'].append({'nome': h.get('nome') or 'Sem nome', 'texto': h.get('descricao', ''),
                                           'nivel': None, 'marca': '', 'minha': True})
    return [grupos[c] for c in CATEGORIAS]
