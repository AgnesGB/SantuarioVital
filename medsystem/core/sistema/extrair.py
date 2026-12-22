"""Lê o texto do PDF do Sistema RPG Midiri e devolve o catálogo: magias e habilidades do livro.

O texto vem de `pdftotext -enc UTF-8 "Sistema RPG Midiri.pdf" sistema.txt` (sem -layout).
Quem usa é o comando `python manage.py importar_sistema --texto sistema.txt`; o resultado fica guardado
em core/sistema/magias.json e habilidades.json, que é o que vai para o servidor.
"""
import re
import unicodedata
from pathlib import Path

from ..ficha_dados import CLASSES, ORIGENS, RACAS


def ler_texto(caminho):
    """Lê o arquivo do pdftotext. As fórmulas do PDF usam letras matemáticas (𝑃𝑜𝑛𝑡𝑜𝑠…), que saem
    como pares substitutos soltos: aqui elas voltam a ser letras comuns."""
    texto = Path(caminho).read_bytes().decode('utf8', 'surrogatepass')
    texto = texto.encode('utf-16', 'surrogatepass').decode('utf-16', 'replace')
    return re.sub(r'[\U0001D400-\U0001D7FF]+', lambda m: unicodedata.normalize('NFKC', m.group(0)), texto)


def extrair(bruto):
    """Devolve (magias, habilidades, avisos) a partir do texto inteiro do PDF."""
    bruto = bruto.replace('\f', '').replace('\u200b', '')
    for a, b in (('➥', '➤'), ('➢', '➤'), ('↪', '›'), ('○', '•')):
        bruto = bruto.replace(a, b)
    linhas = [re.sub(r'[ \t]+', ' ', l).strip() for l in bruto.split('\n')]

    def achar(texto, depois=0):
        for i in range(depois, len(linhas)):
            if linhas[i] == texto:
                return i
        raise ValueError(f'Não achei a linha {texto!r} no texto: é mesmo o PDF do Sistema RPG Midiri?')


    MARCAS = ('➤', '•', '›', '+', 'Nível ', 'Truque:')


    def fundir(pedaco):
        """O PDF quebra frases no meio: cola de volta a linha que continua a anterior."""
        saida = []
        for l in pedaco:
            if not l:
                continue
            if saida and not l.startswith(MARCAS) and not saida[-1].startswith('Execução:'):
                ant = saida[-1]
                if l[0].islower() or (len(ant) > 60 and ant[-1] not in '.;:!?)”"' and l[0].isalpha()):
                    saida[-1] = ant + ' ' + l
                    continue
            saida.append(l)
        return saida


    def juntar(pedaco):
        """Junta linhas num texto limpo: um parágrafo por linha não vazia, marcadores em linhas próprias."""
        txt = '\n'.join(fundir(pedaco))
        txt = re.sub(r'\s*➤\s*', '\n➤ ', txt)
        txt = re.sub(r'\s*•\s*', '\n   • ', txt)
        txt = re.sub(r'\n{2,}', '\n', txt)
        return txt.strip()


    habilidades, avisos = [], []


    def hab(categoria, alvo, texto, nivel=None):
        texto = texto.strip()
        if texto:
            habilidades.append({'categoria': categoria, 'alvo': alvo, 'nivel': nivel, 'texto': texto,
                                'ordem': len(habilidades)})


    # ------------------------------------------------------------------ raças
    ini = achar('Raças', achar('Capitulo 2 - Raças'))
    fim = achar('Crianças', ini)
    marcas = [(i, linhas[i]) for i in range(ini, fim) if linhas[i] in RACAS]
    for k, (i, nome) in enumerate(marcas):
        ate = marcas[k + 1][0] if k + 1 < len(marcas) else fim
        corpo = linhas[i + 1:ate]
        # pula a apresentação da raça: o que interessa na ficha começa em "Deslocamento"
        comeco = next((j for j, l in enumerate(corpo) if l.startswith('Deslocamento')), 0)
        txt = ' '.join(l for l in corpo[comeco:] if l)
        txt = re.sub(r'Deslocamento\s*➤\s*', 'Deslocamento: ', txt, count=1)
        txt = re.sub(r'\s*➤\s*(Vôo|Nado|Terra):', r' · \1:', txt)
        txt = re.sub(r'\s*➤\s*', '\n➤ ', txt)
        txt = re.sub(r'\s*Ponto de Vida Base:\s*(\d+(?: à \d+)?)\.?\s*', r'\nPonto de Vida Base: \1.\n', txt)
        txt = re.sub(r'Salvaguarda\.\s*([^.]+)\.\s*', r'Salvaguarda: \1.\n', txt, count=1)
        # cada "Nome da habilidade. Texto..." começa numa linha própria
        txt = re.sub(r'(?m)(^|(?<=[.a-zà-ú)]) )([A-ZÀ-Ú][^.:\n]{2,40}\. )(?=[A-ZÀ-Ú])', lambda m: ('\n' if m.group(1) else '') + m.group(2), txt)
        txt = re.sub(r'\n{2,}', '\n', txt)
        hab('raca', nome, txt)
    avisos.extend(f'raça sem texto no PDF: {r}' for r in RACAS if r not in [n for _, n in marcas])

    # ------------------------------------------------------------------ classes e especializações
    ini = achar('Cavaleiro', achar('Ocultista', achar('Capítulo 3 - As Classes')) + 2)
    fim = achar('Capítulo 4 - As Origens', ini)
    dono = {s: c for c, lista in CLASSES.items() for s in lista}
    secoes, vistos = [], set()
    for i in range(ini, fim):
        l = linhas[i]
        if (l in CLASSES or l in dono) and l not in vistos:
            vistos.add(l)
            secoes.append((i, l))
    for k, (i, nome) in enumerate(secoes):
        ate = secoes[k + 1][0] if k + 1 < len(secoes) else fim
        categoria = 'classe' if nome in CLASSES else 'subclasse'
        nivel, bloco = None, []
        for l in linhas[i + 1:ate]:
            m = re.fullmatch(r'Nível (\d)', l)
            if m:
                hab(categoria, nome, juntar(bloco), nivel)
                nivel, bloco = int(m.group(1)), []
            else:
                bloco.append(l)
        hab(categoria, nome, juntar(bloco), nivel)
    avisos.extend(f'classe ou especialização sem seção própria no PDF: {n}'
                  for n in list(CLASSES) + list(dono) if n not in vistos)

    # ------------------------------------------------------------------ origens
    ini = achar('Origens', achar('Capítulo 4 - As Origens'))
    fim = next(i for i in range(ini, len(linhas)) if re.match(r'Cap[ií]tulo 5', linhas[i]))
    marcas = [(i, linhas[i]) for i in range(ini, fim) if linhas[i] in ORIGENS]
    for k, (i, nome) in enumerate(marcas):
        ate = marcas[k + 1][0] if k + 1 < len(marcas) else fim
        txt = juntar(linhas[i + 1:ate])
        pos = txt.find('➤')
        hab('origem', nome, txt[pos:] if pos >= 0 else txt)

    # ------------------------------------------------------------------ atributos (efeitos entre colchetes, por pontuação)
    ATR = {
        'FOR': [(-1, 'Sua capacidade de carregar itens diminui pela metade. Armaduras Médias te dão as desvantagens de uma Armadura Pesada.'),
                (3, 'Você consegue usar uma Armadura Pesada se tiver o treinamento adequado.'),
                (5, 'Sua capacidade de carregar itens é dobrada.'),
                (6, 'Você pode escolher passar automaticamente em Testes de Força DT 15.')],
        'DES': [(-1, 'Você tem metade do deslocamento normal (Hydraliths não são afetados).'),
                (3, 'Você pode usar a Ação “Disparar” como uma Ação Livre. Caso seja um Hydralith, seu deslocamento se torna, respectivamente, 9m e 27m.'),
                (5, 'Você pode usar a Ação “Esquivar” como uma Ação Livre até 2 vezes por cena.'),
                (6, 'Você pode escolher passar automaticamente em Testes de Destreza DT 15.')],
        'CON': [(-1, 'Todo dano que você recebe é aumentado em +3 (Marphyjas não são afetados).'),
                (3, 'Utilizando uma Ação de Movimento você é capaz de recuperar 2d6+Constituição de Vida. Pode usar uma quantidade de vezes igual ao seu nível de personagem.'),
                (5, 'Você recebe 5 de RD a danos físicos.'),
                (6, 'Você pode escolher passar automaticamente em Testes de Constituição DT 15.')],
        'INT': [(-1, 'Você recebe desvantagem em Testes de Inteligência.'),
                (3, 'Você pode usar a habilidade “Bom senso” da classe Suporte, até 1 vez por jogo.'),
                (5, 'Você pode escolher uma característica da Classe de Suporte ou Ocultista para ter como extra.'),
                (6, 'Você recebe vantagem em Testes de Inteligência.')],
        'SAB': [(-1, 'Você recebe desvantagem em Testes de Sabedoria.'),
                (3, 'Você recebe metade do Bônus de Proficiência, arredondando para baixo, como bônus nas Perícias em que você não for proficiente.'),
                (5, 'Você é capaz de ignorar um nível de pavor, por sua mente já estar blindada contra situações de medo.'),
                (6, 'Você recebe vantagem em Testes de Sabedoria.')],
        'CAR': [(-1, 'Sempre que você entra em uma situação social, role 1d3 para definir como será “Inconveniente” naquela cena: 1) Ofensivo; 2) Fora do tom; 3) Falastrão.'),
                (3, 'Você pode usar a Ação “Inspirar” do Suporte (Bardo) como uma Ação Comum; se já tiver essa habilidade, pode usá-la como Ação de Movimento. Se não for bardo, só pode inspirar uma pessoa.'),
                (5, 'Você pode recrutar, convencer ou negociar previamente com UM NPC para ele te ajudar ativamente em uma missão. A ajuda depende do status social, nível de poder e disponibilidade do NPC.'),
                (6, 'Você pode escolher passar automaticamente em Testes de Carisma DT 15.')],
    }
    for sigla, lista in ATR.items():
        for pontos, texto in lista:
            hab('atributo', sigla, texto, pontos)

    # ------------------------------------------------------------------ magias
    TIPOS = {'Ofensiva': 'Ofensivo', 'Suporte/ofensivo': 'Suporte/Ofensivo'}
    CUSTO = {1: '1', 2: '3', 3: '6', 4: '10', 5: '15'}
    NOMES = r'(Execução|Alcance|Alvos?|Área(?:\s*[\[(][^\])]*[\])])?|Duração|Resistência)'
    CHAVE = re.compile(NOMES + r'\s*[:;]?\s*')
    PROXIMA = re.compile(r'\b' + NOMES + r'\s*:')
    TIPO = re.compile(r'^([A-ZÀ-Ú][A-ZÀ-Ú \-+]*?) (\d) \(([^)]+)\)$')
    ini = achar('MAGIAS “GENÉRICAS”')
    fim = next((i for i in range(ini, len(linhas)) if linhas[i] == 'Infusão Ignea' or re.match(r'Cap[ií]tulo \d', linhas[i])), len(linhas))
    tipos = [i for i in range(ini, fim) if TIPO.match(linhas[i])]
    magias, vistas = [], set()


    def titulo(s):
        pequenas = {'de', 'da', 'do', 'dos', 'das', 'of', 'the', 'e'}
        return ' '.join(p.lower() if k and p.lower() in pequenas else p.capitalize() for k, p in enumerate(s.split()))


    def separar_ultimo(valor):
        """O último campo da linha de execução pode vir colado na descrição."""
        m = re.match(r"^(.*?[a-zà-ú)])\.'?(?:\s+(.*))?$", valor)
        if m and len(m.group(1)) <= 60:
            return m.group(1).strip(), (m.group(2) or '').strip()
        m = re.match(r'^(\S+(?: \S+){0,2}?)\s+((?:Você|Invoca|Cria|O |A |Um |Uma |Ao |Todos|Todas)\b.*)$', valor)
        if m:
            return m.group(1).strip(), m.group(2).strip()
        return valor.strip().rstrip('.'), ''


    for k, i in enumerate(tipos):
        afin, circ, tipo = TIPO.match(linhas[i]).groups()
        categoria = ''
        if ' - ' in afin:
            categoria, afin = [x.strip() for x in afin.split(' - ', 1)]
        afin = ' + '.join(titulo(x) for x in afin.split('+'))
        j = i - 1
        while j > ini and not linhas[j]:
            j -= 1
        nome = linhas[j]
        incompleta = '❌' in nome
        nome = nome.replace('❌', '').strip()
        ate = fim
        if k + 1 < len(tipos):
            ate = tipos[k + 1] - 1
            while ate > i and not linhas[ate]:
                ate -= 1                      # linha do nome da próxima magia
        trecho = linhas[i + 1:ate]
        cabecalho = next((n for n, l in enumerate(trecho) if l.startswith('MAGIAS ')), len(trecho))
        corpo = fundir(trecho[:cabecalho])        # depois do cabeçalho vem a apresentação da afinidade seguinte
        if not corpo or not corpo[0].startswith('Execução:'):
            avisos.append(f'{nome}: sem linha de Execução')
            continue
        stats = corpo.pop(0)
        while stats.rstrip().endswith((':', ';')) and corpo:
            stats += ' ' + corpo.pop(0)
        campos, resto, pos = {}, '', 0
        while True:
            m = CHAVE.match(stats, pos)
            if not m:
                resto = stats[pos:].strip()
                break
            chave = re.sub(r'\W.*', '', m.group(1).lower()).rstrip('s') or m.group(1).lower()
            extra = re.search(r'[\[(]([^\])]*)[\])]', m.group(1))
            prox = PROXIMA.search(stats, m.end())
            fim_valor = stats.find(';', m.end())
            if prox and (fim_valor < 0 or prox.start() < fim_valor):
                valor, pos = stats[m.end():prox.start()], prox.start()          # campo seguinte sem ";" antes
            elif fim_valor >= 0 and fim_valor - m.end() <= 60:
                valor, pos = stats[m.end():fim_valor], fim_valor + 1
                while pos < len(stats) and stats[pos] == ' ':
                    pos += 1
            else:
                valor, resto = separar_ultimo(stats[m.end():].strip())
                pos = len(stats)
            valor = valor.strip().rstrip('.').strip()
            if extra:
                valor = f'{valor} ({extra.group(1)})'
            campos[chave] = valor
            if pos >= len(stats):
                break
        if resto:
            corpo.insert(0, resto)
        corte = next((n for n, l in enumerate(corpo) if re.match(r'^(\+\d+ PR|Truque:)', l)), len(corpo))
        alcance = ' · '.join(p for p in (campos.get('alcance', ''),
                                         campos.get('alvo') and f'alvo: {campos["alvo"]}',
                                         campos.get('área') and f'área: {campos["área"]}') if p)
        descricao = '\n'.join(corpo[:corte])
        # frações do PDF, que o pdftotext espalha
        descricao = descricao.replace('Pontos de Vida Máximos (da criatura) 3 de dano', 'Pontos de Vida Máximos (da criatura) ÷ 3 de dano')
        descricao = re.sub(r'Pontos de Vida 10 Máximos\s*,', 'Pontos de Vida Máximos ÷ 10,', descricao)
        if categoria:
            descricao = f'Categoria: {titulo(categoria)}.\n{descricao}'
        if incompleta:
            descricao = ('Marcada com ❌ no livro.\n' + descricao).strip()
        if (nome, afin, circ) in vistas:
            continue          # o PDF repete algumas magias
        vistas.add((nome, afin, circ))
        apr = '\n'.join(corpo[corte:])
        apr = re.sub(r'(?<=[.\w)])\s+(?=\+\d+ PR\b)', '\n', apr)
        magias.append({
            'nome': titulo(nome), 'afinidade': afin, 'circulo': int(circ), 'tipo': TIPOS.get(titulo(tipo), titulo(tipo)),
            'custo': CUSTO.get(int(circ), ''), 'execucao': campos.get('execução', '').capitalize(),
            'alcance': alcance[:1].upper() + alcance[1:], 'duracao': campos.get('duração', '').capitalize(),
            'resistencia': campos.get('resistência', ''), 'descricao': descricao,
            'aprimoramentos': apr, 'ordem': len(magias),
        })
        if len(campos.get('resistência', '')) > 60 or len(campos.get('duração', '')) > 60:
            avisos.append(f'{nome}: campo longo {campos}')
    return magias, habilidades, avisos
