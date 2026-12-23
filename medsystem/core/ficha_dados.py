"""Listas do Sistema RPG Midiri usadas como sugestão na ficha. Nada aqui é calculado: a ficha é só registro."""

RACAS = ['Alvanis', 'Elfos', 'Humanos', 'Hydraliths', 'Marphyjas', 'Menulis', 'Sátiros', 'Yvaris',
         'Centauros', 'Drakhar', 'Faiye', 'Keraphym', 'Halfling']

CLASSES = {
    'Cavaleiro': ['Artista Marcial', 'Empunhadura Dupla', 'Escudeiro', 'Berserker', 'Espada Mágica', 'Samurai'],
    'Atirador': ['Franco Atirador', 'Arqueiro', 'Duas Pistolas', 'Arremessador', 'Soldado', 'Bombardeiro'],
    'Mago': ['Supernova', 'Mono-Elemental', 'Elementalista', 'Mago de Apoio', 'Necromante'],
    'Ladino': ['Assassino', 'Envenenador', 'Trapaceiro', 'Ninja', 'Sabotador'],
    'Suporte': ['Médico de Campo', 'Alquimista', 'Bardo', 'Diplomata', 'Estrategista', 'Muambeiro'],
    'Ocultista': ['Especialista', 'Mestre do Preparo', 'Especialista em Transmutação', 'Especialista em Runas Faladas'],
}

ORIGENS = ['Edda', 'Tharinor', 'Elbor', 'Vagalumes', 'Velliria', 'Nulis', 'Magnólia', 'Himna']

# (campo, nome, sigla)
ATRIBUTOS = [('forca', 'Força', 'FOR'), ('destreza', 'Destreza', 'DES'), ('constituicao', 'Constituição', 'CON'),
             ('inteligencia', 'Inteligência', 'INT'), ('sabedoria', 'Sabedoria', 'SAB'), ('carisma', 'Carisma', 'CAR')]

# perícias do livro, com o atributo-chave
PERICIAS = [('Atletismo', 'FOR'), ('Acrobacia', 'DES'), ('Furtividade', 'DES'), ('Fortitude', 'CON'),
            ('História/Memória', 'INT'),
            ('Investigação', 'INT'), ('Intuição', 'SAB'), ('Percepção', 'SAB'), ('Ocultismo', 'SAB'),
            ('Intimidação', 'CAR'), ('Provocação', 'CAR'), ('Persuasão', 'CAR'), ('Diplomacia', 'CAR')]

NIVEIS = [(0, '0 · Aventureiro Iniciante'), (1, '1 · Aventureiro Médio'), (2, '2 · Aventureiro'),
          (3, '3 · Veterano'), (4, '4 · Renomado'), (5, '5 · Herói dessa Era')]
