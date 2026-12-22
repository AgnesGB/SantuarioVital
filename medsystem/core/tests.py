import json
import os
import tempfile
from datetime import timedelta

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import (Besta, Cidade, ComentarioLivro, Imagem, Livro, MapaTeorizacao, Paciente, RelatorioExpedicao, Tema,
                     Usuario)


class AcervoTests(TestCase):
    def setUp(self):
        self.ana = Usuario.objects.create_user(username='ana', password='x', nickname='Ana')
        self.bia = Usuario.objects.create_user(username='bia', password='x', nickname='Bia')
        self.tema = Tema.objects.create(nome='Alquimia', criado_por=self.ana)
        self.sub = Tema.objects.create(nome='Ervas', pai=self.tema, criado_por=self.ana)
        self.livro = Livro.objects.create(titulo='Herbário', tema=self.sub, adicionado_por=self.ana,
                                          conteudo='A raiz de mandrágora cura febres.\nUse com cuidado.')
        self.client.force_login(self.ana)

    def test_paginas_renderizam(self):
        for url in [reverse('acervo'), reverse('acervo') + '?busca=mandrágora',
                    reverse('tema-detail', args=[self.tema.pk]), reverse('tema-detail', args=[self.sub.pk]),
                    reverse('livro-detail', args=[self.livro.pk]), reverse('tema-create') + f'?pai={self.tema.pk}',
                    reverse('livro-create') + f'?tema={self.sub.pk}', reverse('livro-update', args=[self.livro.pk]),
                    reverse('tema-delete', args=[self.sub.pk]), reverse('livro-delete', args=[self.livro.pk]),
                    reverse('mapa-create')]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_caminho_do_subtema(self):
        self.assertEqual(self.sub.caminho(), [self.tema, self.sub])
        self.assertEqual(str(self.sub), 'Alquimia / Ervas')

    def test_tema_nao_pode_ser_pai_de_si_mesmo(self):
        resp = self.client.post(reverse('tema-update', args=[self.tema.pk]), {'nome': 'Alquimia', 'pai': self.sub.pk})
        self.assertEqual(resp.status_code, 200)
        self.tema.refresh_from_db()
        self.assertIsNone(self.tema.pai)

    def test_criar_comentario_em_trecho(self):
        inicio = self.livro.conteudo.index('mandrágora')
        resp = self.client.post(reverse('comentario-livro-create', args=[self.livro.pk]),
                                json.dumps({'inicio': inicio, 'fim': inicio + 10, 'texto': 'Venenosa!'}),
                                content_type='application/json')
        self.assertEqual(resp.status_code, 201)
        comentario = ComentarioLivro.objects.get()
        self.assertEqual(comentario.trecho, 'mandrágora')

    def test_comentario_com_selecao_invalida(self):
        resp = self.client.post(reverse('comentario-livro-create', args=[self.livro.pk]),
                                json.dumps({'inicio': 5, 'fim': 9999, 'texto': 'x'}), content_type='application/json')
        self.assertEqual(resp.status_code, 400)

    def test_so_autor_exclui_comentario(self):
        c = ComentarioLivro.objects.create(livro=self.livro, autor=self.ana, trecho='raiz', inicio=2, fim=6, texto='ok')
        self.client.force_login(self.bia)
        self.assertEqual(self.client.post(reverse('comentario-livro-delete', args=[c.pk])).status_code, 403)
        self.client.force_login(self.ana)
        self.assertEqual(self.client.post(reverse('comentario-livro-delete', args=[c.pk])).status_code, 200)

    def test_outro_usuario_nao_edita_livro(self):
        self.client.force_login(self.bia)
        self.assertEqual(self.client.get(reverse('livro-update', args=[self.livro.pk])).status_code, 403)

    def test_editar_conteudo_realoca_comentarios(self):
        c1 = ComentarioLivro.objects.create(livro=self.livro, autor=self.ana, trecho='febres', inicio=27, fim=33, texto='a')
        c2 = ComentarioLivro.objects.create(livro=self.livro, autor=self.ana, trecho='cuidado', inicio=42, fim=49, texto='b')
        self.client.post(reverse('livro-update', args=[self.livro.pk]), {
            'titulo': 'Herbário', 'tema': self.sub.pk, 'conteudo': 'Prefácio.\r\nA raiz de mandrágora cura febres.',
        })
        c1.refresh_from_db(); c2.refresh_from_db()
        self.livro.refresh_from_db()
        self.assertNotIn('\r', self.livro.conteudo)
        self.assertEqual(self.livro.conteudo[c1.inicio:c1.fim], 'febres')
        self.assertIsNone(c2.inicio)


class TeorizacaoTests(TestCase):
    def setUp(self):
        self.ana = Usuario.objects.create_user(username='ana', password='x', nickname='Ana')
        self.bia = Usuario.objects.create_user(username='bia', password='x', nickname='Bia')
        self.mapa = MapaTeorizacao.objects.create(usuario=self.ana, titulo='Teoria das ervas',
                                                  dados={'nos': [], 'conexoes': []})

    def test_salvar_mapa(self):
        self.client.force_login(self.ana)
        dados = {'nos': [{'id': 'n1', 'tipo': 'ideia', 'texto': 'Oi', 'x': 0, 'y': 0}], 'conexoes': []}
        resp = self.client.post(reverse('mapa-salvar', args=[self.mapa.pk]), json.dumps(dados), content_type='application/json')
        self.assertEqual(resp.status_code, 200)
        self.mapa.refresh_from_db()
        self.assertEqual(self.mapa.dados, dados)
        self.assertEqual(self.client.get(reverse('mapa-detail', args=[self.mapa.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse('mapa-list')).status_code, 200)

    def test_mapa_e_pessoal(self):
        self.client.force_login(self.bia)
        self.assertEqual(self.client.get(reverse('mapa-detail', args=[self.mapa.pk])).status_code, 404)
        resp = self.client.post(reverse('mapa-salvar', args=[self.mapa.pk]),
                                json.dumps({'nos': [], 'conexoes': []}), content_type='application/json')
        self.assertEqual(resp.status_code, 404)


def imagem_teste(nome='teste.png'):
    from io import BytesIO
    from django.core.files.uploadedfile import SimpleUploadedFile
    from PIL import Image as PILImage
    buf = BytesIO()
    PILImage.new('RGB', (8, 8), 'red').save(buf, 'PNG')
    return SimpleUploadedFile(nome, buf.getvalue(), content_type='image/png')


MEDIA_TESTE = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA_TESTE)
class ImagensTests(TestCase):
    def setUp(self):
        self.ana = Usuario.objects.create_user(username='ana', password='x', nickname='Ana', tipo='ADM')
        self.client.force_login(self.ana)

    def test_relatorio_com_imagens_e_legenda(self):
        resp = self.client.post(reverse('relatorio-create'), {
            'titulo': 'Vale', 'localizacao': 'Norte', 'descobertas': 'Ruínas',
            'imagens_novas': [imagem_teste('a.png'), imagem_teste('b.png')], 'legenda_nova': ['Entrada', ''],
        })
        self.assertEqual(resp.status_code, 302)
        relatorio = RelatorioExpedicao.objects.get()
        self.assertEqual([i.legenda for i in relatorio.imagens.all()], ['Entrada', ''])
        self.assertContains(self.client.get(reverse('relatorio-detail', args=[relatorio.pk])), 'Entrada')

    def test_arquivo_que_nao_e_imagem_e_ignorado(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.client.post(reverse('relatorio-create'), {
            'titulo': 'Vale', 'localizacao': 'Norte', 'descobertas': 'Ruínas',
            'imagens_novas': [SimpleUploadedFile('x.png', b'nada', content_type='image/png')],
        })
        self.assertEqual(Imagem.objects.count(), 0)

    def test_remover_imagem_ao_editar(self):
        besta = Besta.objects.create(nome='Lobo', aparencia='Cinza', habilidades='Uivar')
        img = Imagem.objects.create(item=besta, arquivo=imagem_teste())
        caminho = img.arquivo.path
        resp = self.client.post(reverse('besta-update', args=[besta.pk]), {
            'nome': 'Lobo', 'titulo': '', 'nivel_ameaca': '02', 'aparencia': 'Cinza', 'habilidades': 'Uivar',
            'remover_imagem': [img.pk],
        })
        self.assertEqual(resp.status_code, 302, getattr(resp, 'context', None) and resp.context['form'].errors)
        self.assertFalse(besta.imagens.exists())
        self.assertFalse(os.path.exists(caminho))

    def test_mapa_imagem_e_catalogo(self):
        mapa = MapaTeorizacao.objects.create(usuario=self.ana, titulo='M', dados={'nos': [], 'conexoes': []})
        Besta.objects.create(nome='Lobo', aparencia='Cinza', habilidades='Uivar')
        Paciente.objects.create(nome='Joana', idade=30, cidade=Cidade.objects.create(nome='Norte', funcao='Vila'))
        resp = self.client.post(reverse('mapa-imagem-enviar', args=[mapa.pk]), {'imagem': imagem_teste()})
        self.assertEqual(resp.status_code, 201)
        img_id = resp.json()['id']
        tela = self.client.get(reverse('mapa-detail', args=[mapa.pk]))
        tipos = {i['tipo'] for i in tela.context['itens_json']}
        self.assertTrue({'besta', 'paciente'} <= tipos)
        self.assertIn(img_id, tela.context['imagens_mapa_json'])

        # Imagem que saiu do mapa é apagada (depois do tempo de folga)
        Imagem.objects.filter(pk=img_id).update(data_envio=timezone.now() - timedelta(hours=1))
        self.client.post(reverse('mapa-salvar', args=[mapa.pk]), json.dumps({'nos': [], 'conexoes': []}),
                         content_type='application/json')
        self.assertFalse(Imagem.objects.filter(pk=img_id).exists())

    def test_paciente_fora_do_catalogo_para_nao_medicos(self):
        from .views_acervo import catalogo_teorizacao
        Paciente.objects.create(nome='Joana', idade=30, cidade=Cidade.objects.create(nome='Norte', funcao='Vila'))
        comum = Usuario.objects.create_user(username='c', password='x', nickname='C', tipo='OUT')
        self.assertNotIn('paciente', {i['tipo'] for i in catalogo_teorizacao(comum)})


class CompartilhamentoTests(TestCase):
    def setUp(self):
        self.ana = Usuario.objects.create_user(username='ana', password='x', nickname='Ana')
        self.bia = Usuario.objects.create_user(username='bia', password='x', nickname='Bia')
        self.caio = Usuario.objects.create_user(username='caio', password='x', nickname='Caio')
        self.livro = Livro.objects.create(titulo='Herbário', tema=Tema.objects.create(nome='Ervas'))
        Livro.objects.create(titulo='Fora do mapa', tema=self.livro.tema)
        self.mapa = MapaTeorizacao.objects.create(usuario=self.ana, titulo='Teoria', dados={
            'nos': [{'id': 'n1', 'tipo': 'livro', 'ref_id': self.livro.pk, 'x': 0, 'y': 0}], 'conexoes': []})
        self.link = reverse('mapa-compartilhado', args=[self.mapa.token_link])

    def salvar(self, usuario, versao, nos):
        self.client.force_login(usuario)
        return self.client.post(reverse('mapa-salvar', args=[self.mapa.pk]),
                                json.dumps({'versao': versao, 'nos': nos, 'conexoes': []}), content_type='application/json')

    def compartilhar(self, quem, **dados):
        self.client.force_login(quem)
        return self.client.post(reverse('mapa-compartilhamento', args=[self.mapa.pk]), json.dumps(dados),
                                content_type='application/json')

    def test_link_desativado_nao_abre(self):
        self.client.force_login(self.bia)
        self.assertEqual(self.client.get(self.link).status_code, 404)

    def test_link_ativo_abre_somente_leitura(self):
        self.compartilhar(self.ana, acao='link', ativo=True)
        self.client.force_login(self.bia)
        resp = self.client.get(self.link)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context['somente_leitura'])
        self.assertEqual([i['titulo'] for i in resp.context['itens_json']], ['Herbário'])
        self.assertEqual(self.client.get(reverse('mapa-compartilhado-estado', args=[self.mapa.token_link])).status_code, 200)
        # Quem só tem o link não edita nem abre o editor
        self.assertEqual(self.salvar(self.bia, 0, []).status_code, 404)
        self.assertEqual(self.client.get(reverse('mapa-detail', args=[self.mapa.pk])).status_code, 404)

    def test_link_exige_login(self):
        self.compartilhar(self.ana, acao='link', ativo=True)
        self.client.logout()
        self.assertEqual(self.client.get(self.link).status_code, 302)

    def test_novo_link_invalida_o_antigo(self):
        self.compartilhar(self.ana, acao='link', ativo=True)
        self.compartilhar(self.ana, acao='novo_link')
        self.client.force_login(self.bia)
        self.assertEqual(self.client.get(self.link).status_code, 404)

    def test_colaborador_edita(self):
        resp = self.compartilhar(self.ana, acao='adicionar', usuario='Bia')
        self.assertEqual([c['username'] for c in resp.json()['colaboradores']], ['bia'])
        self.client.force_login(self.bia)
        tela = self.client.get(reverse('mapa-detail', args=[self.mapa.pk]))
        self.assertFalse(tela.context['somente_leitura'])
        self.assertFalse(tela.context['eh_dono'])
        self.assertEqual(self.salvar(self.bia, 0, []).status_code, 200)
        self.assertIn(self.mapa, [m for m in self.client.get(reverse('mapa-list')).context['compartilhados']])
        # Pelo link, o colaborador vai direto para o editor
        self.assertRedirects(self.client.get(self.link), reverse('mapa-detail', args=[self.mapa.pk]))

    def test_conflito_de_versao(self):
        self.compartilhar(self.ana, acao='adicionar', usuario='bia')
        self.assertEqual(self.salvar(self.ana, 0, []).status_code, 200)
        resp = self.salvar(self.bia, 0, [{'id': 'n2', 'tipo': 'ideia', 'x': 0, 'y': 0}])
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json()['versao'], 1)
        self.assertEqual(self.salvar(self.bia, 1, [{'id': 'n2', 'tipo': 'ideia', 'x': 0, 'y': 0}]).status_code, 200)

    def test_so_dono_gerencia_e_exclui(self):
        self.compartilhar(self.ana, acao='adicionar', usuario='bia')
        self.assertEqual(self.compartilhar(self.bia, acao='adicionar', usuario='caio').status_code, 404)
        self.assertEqual(self.client.post(reverse('mapa-delete', args=[self.mapa.pk])).status_code, 404)
        self.client.post(reverse('mapa-sair', args=[self.mapa.pk]))
        self.assertFalse(self.mapa.colaboradores.exists())

    def test_usuario_inexistente(self):
        self.assertEqual(self.compartilhar(self.ana, acao='adicionar', usuario='ninguem').status_code, 400)


class UsuariosAdminTests(TestCase):
    def setUp(self):
        self.adm = Usuario.objects.create_user(username='adm', password='x', nickname='Adm', tipo='ADM')
        self.joao = Usuario.objects.create_user(username='joao', password='x', nickname='João', tipo='OUT')
        self.client.force_login(self.adm)

    def dados(self, u, **extra):
        return {'username': u.username, 'nickname': u.nickname, 'tipo': u.tipo, 'cidade': '', 'is_active': 'on', **extra}

    def test_home_mostra_profissoes(self):
        self.joao.tipo = 'BRU'
        self.joao.save()
        resp = self.client.get(reverse('home'))
        self.assertContains(resp, 'Bruxo')
        self.assertContains(resp, 'Alquimista')   # opção no menu do admin

    def test_alterar_tipo_para_nova_profissao(self):
        self.client.post(reverse('alterar-tipo-usuario', args=[self.joao.pk]), {'tipo': 'FER'})
        self.joao.refresh_from_db()
        self.assertEqual(self.joao.get_tipo_display(), 'Ferreiro')

    def test_admin_edita_usuario_e_senha(self):
        resp = self.client.post(reverse('usuario-update', args=[self.joao.pk]),
                                self.dados(self.joao, nickname='Joãozinho', tipo='ALQ', nova_senha='SenhaNova!2026'))
        self.assertRedirects(resp, reverse('home'))
        self.joao.refresh_from_db()
        self.assertEqual((self.joao.nickname, self.joao.tipo), ('Joãozinho', 'ALQ'))
        self.assertTrue(self.joao.check_password('SenhaNova!2026'))

    def test_admin_nao_se_rebaixa_nem_se_desativa(self):
        resp = self.client.post(reverse('usuario-update', args=[self.adm.pk]), self.dados(self.adm, tipo='OUT'))
        self.assertEqual(resp.status_code, 200)
        dados = self.dados(self.adm)
        del dados['is_active']
        self.assertEqual(self.client.post(reverse('usuario-update', args=[self.adm.pk]), dados).status_code, 200)
        self.client.post(reverse('alterar-tipo-usuario', args=[self.adm.pk]), {'tipo': 'MED'})
        self.adm.refresh_from_db()
        self.assertEqual((self.adm.tipo, self.adm.is_active), ('ADM', True))

    def test_excluir_usuario_transfere_conteudo(self):
        from .models import AnotacaoPessoal
        relatorio = RelatorioExpedicao.objects.create(titulo='T', localizacao='L', descobertas='D', autor=self.joao)
        anotacao = AnotacaoPessoal.objects.create(usuario=self.joao, titulo='Nota', conteudo='x', tags='ervas')
        mapa = MapaTeorizacao.objects.create(usuario=self.joao, titulo='Mapa', dados={'nos': [], 'conexoes': []})
        mapa.colaboradores.add(self.adm)
        tela = self.client.get(reverse('usuario-delete', args=[self.joao.pk]))
        self.assertContains(tela, '1 relatório(s) de expedição')
        self.client.post(reverse('usuario-delete', args=[self.joao.pk]))
        self.assertFalse(Usuario.objects.filter(pk=self.joao.pk).exists())
        relatorio.refresh_from_db(); anotacao.refresh_from_db(); mapa.refresh_from_db()
        self.assertEqual((relatorio.autor, anotacao.usuario, mapa.usuario), (self.adm, self.adm, self.adm))
        self.assertIn('João', relatorio.observacoes)
        self.assertEqual(anotacao.tags, 'ervas, de João')
        self.assertEqual(mapa.titulo, 'Mapa (de João)')
        self.assertFalse(mapa.colaboradores.exists())
        self.assertEqual(self.client.get(reverse('usuario-delete', args=[self.adm.pk])).status_code, 404)

    def test_nao_admin_nao_gerencia(self):
        self.client.force_login(self.joao)
        self.assertEqual(self.client.get(reverse('usuario-update', args=[self.adm.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('usuario-delete', args=[self.adm.pk])).status_code, 403)


class HomeTests(TestCase):
    def test_cards_por_tipo_de_usuario(self):
        comum = Usuario.objects.create_user(username='f', password='x', nickname='Ferreira', tipo='FER')
        self.client.force_login(comum)
        resp = self.client.get(reverse('home'))
        for url in ['acervo', 'mapa-list', 'besta-list', 'relatorio-list', 'doenca-list', 'anotacao-list']:
            self.assertContains(resp, f'href="{reverse(url)}" class="cartao-area"', msg_prefix=url)
        self.assertNotContains(resp, '<h2>Pacientes</h2>')

        medico = Usuario.objects.create_user(username='m', password='x', nickname='Med', tipo='MED')
        self.client.force_login(medico)
        self.assertContains(self.client.get(reverse('home')), '<h2>Pacientes</h2>')


class OrdemAlfabeticaTests(TestCase):
    def test_livros_em_ordem_ignorando_acentos_e_maiusculas(self):
        tema = Tema.objects.create(nome='Geral')
        for titulo in ['Zumbis do Norte', 'Árvores Sagradas', 'bestas menores', 'Éter e Essência', 'Alquimia', 'ervas']:
            Livro.objects.create(titulo=titulo, tema=tema)
        esperado = ['Alquimia', 'Árvores Sagradas', 'bestas menores', 'ervas', 'Éter e Essência', 'Zumbis do Norte']
        self.assertEqual([l.titulo for l in Livro.objects.all()], esperado)
        self.assertEqual([l.titulo for l in tema.livros.all()], esperado)

    def test_renomear_reordena(self):
        tema = Tema.objects.create(nome='Geral')
        livro = Livro.objects.create(titulo='Zeta', tema=tema)
        Livro.objects.create(titulo='Beta', tema=tema)
        livro.titulo = 'Água'
        livro.save(update_fields=['titulo'])
        self.assertEqual(Livro.objects.first().titulo, 'Água')

    def test_pacientes_em_ordem_ignorando_acentos(self):
        medico = Usuario.objects.create_user(username='m', password='x', nickname='Med', tipo='MED')
        cidade = Cidade.objects.create(nome='Norte', funcao='Vila')
        for nome in ['Zélia', 'Ícaro', 'bruno', 'Ana', 'Íris', 'Igor']:
            Paciente.objects.create(nome=nome, idade=30, cidade=cidade)
        esperado = ['Ana', 'bruno', 'Ícaro', 'Igor', 'Íris', 'Zélia']
        self.assertEqual([p.nome for p in Paciente.objects.all()], esperado)
        self.client.force_login(medico)
        lista = self.client.get(reverse('paciente-list')).context['pacientes']
        self.assertEqual([p.nome for p in lista], esperado)


class LinguaAntigaTests(TestCase):
    def setUp(self):
        self.adm = Usuario.objects.create_user(username='adm', password='x', nickname='Adm', tipo='ADM')
        self.adm2 = Usuario.objects.create_user(username='adm2', password='x', nickname='Adm2', tipo='ADM')
        self.med = Usuario.objects.create_user(username='med', password='x', nickname='Med', tipo='MED')

    def test_so_administrador_entra(self):
        url = reverse('lingua-pagina')
        self.assertEqual(self.client.get(url).status_code, 302)  # sem login -> login
        self.client.force_login(self.med)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.get(reverse('lingua-arquivo', args=['app.js'])).status_code, 403)
        self.assertEqual(self.client.get(reverse('lingua-api-notas')).status_code, 403)
        self.assertEqual(self.client.get(reverse('lingua-api-config')).status_code, 403)
        self.client.force_login(self.adm)
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode()
        self.assertIn('window.LA_BASE="/lingua-antiga"', html)
        self.assertIn('/lingua-antiga/app/app.js', html)
        for nome in ['ponte.js', 'app.js', 'app.css']:
            self.assertEqual(self.client.get(reverse('lingua-arquivo', args=[nome])).status_code, 200, nome)
        self.assertEqual(self.client.get(reverse('lingua-arquivo', args=['pagina.html'])).status_code, 404)

    def test_link_no_menu_so_pra_admin(self):
        self.client.force_login(self.med)
        self.assertNotIn(reverse('lingua-pagina'), self.client.get(reverse('home')).content.decode())
        self.client.force_login(self.adm)
        self.assertIn(reverse('lingua-pagina'), self.client.get(reverse('home')).content.decode())

    def test_caderno_por_administrador(self):
        self.client.force_login(self.adm)
        notas = reverse('lingua-api-notas')
        n = self.client.post(notas, json.dumps({'titulo': 'Sael yn', 'etiquetas': ['tradução', ' ']}),
                             content_type='application/json').json()
        self.assertEqual(n['titulo'], 'Sael yn')
        self.assertEqual(n['etiquetas'], ['tradução'])
        url = reverse('lingua-api-nota', args=[n['id']])
        n2 = self.client.post(url, json.dumps({'texto': 'olá'}), content_type='application/json').json()
        self.assertEqual((n2['id'], n2['titulo'], n2['texto']), (n['id'], 'Sael yn', 'olá'))
        self.assertEqual(len(self.client.get(notas).json()), 1)
        # o outro administrador não vê nem apaga a nota
        self.client.force_login(self.adm2)
        self.assertEqual(self.client.get(notas).json(), [])
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.client.force_login(self.adm)
        self.assertEqual(self.client.delete(url).status_code, 200)
        self.assertEqual(self.client.get(notas).json(), [])

    @override_settings(LINGUA_IA_CHAVE='chave-do-servidor-1234')
    def test_config_nao_mostra_chave(self):
        self.client.force_login(self.adm)
        url = reverse('lingua-api-config')
        cfg = self.client.get(url).json()
        self.assertEqual(cfg['provedor'], 'gemini')
        self.assertTrue(cfg['chave_padrao'])
        cfg = self.client.post(url, json.dumps({'provedor': 'groq', 'url': 'https://api.groq.com/openai/v1',
                                                'modelo': 'x', 'chave': 'minha-chave-secreta-abcd'}),
                               content_type='application/json').json()
        self.assertEqual((cfg['provedor'], cfg['fim_chave'], cfg['chave_padrao']), ('groq', 'abcd', False))
        self.assertNotIn('minha-chave-secreta', json.dumps(cfg))

    def test_ia_sem_chave_avisa(self):
        self.client.force_login(self.adm)
        with self.settings(LINGUA_IA_CHAVE=''):
            r = self.client.post(reverse('lingua-api-ia'), json.dumps({'prompt': 'oi'}), content_type='application/json')
        self.assertEqual(r.status_code, 502)
        self.assertEqual(r.json()['codigo'], 'nao_configurado')

    def test_api_exige_csrf(self):
        from django.test import Client
        c = Client(enforce_csrf_checks=True)
        c.force_login(self.adm)
        r = c.post(reverse('lingua-api-notas'), '{}', content_type='application/json')
        self.assertEqual(r.status_code, 403)


class GrimorioTests(TestCase):
    def setUp(self):
        self.adm = Usuario.objects.create_user(username='adm', password='x', nickname='Adm', tipo='ADM')
        self.med = Usuario.objects.create_user(username='med', password='x', nickname='Med', tipo='MED')
        self.oc = Usuario.objects.create_user(username='oc', password='x', nickname='Oc', tipo='BRU', ocultista=True)

    def _novo(self, **extra):
        dados = {'nome': 'Chama mansa', 'circulo': 2, 'camadas': [{'nome': '', 'frase': '@ Kyn Fay Aven Akra Tha'}],
                 'leitura': ['acende', ' ']}
        dados.update(extra)
        return self.client.post(reverse('grimorio-api-rituais'), json.dumps(dados), content_type='application/json')

    def test_acesso_admin_e_ocultista(self):
        url = reverse('grimorio-pagina')
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.med)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.get(reverse('grimorio-api-rituais')).status_code, 403)
        self.assertNotIn(url, self.client.get(reverse('home')).content.decode())
        for u in (self.adm, self.oc):
            self.client.force_login(u)
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            self.assertIn('window.GR_BASE="/grimorio"', resp.content.decode())
            self.assertIn(url, self.client.get(reverse('home')).content.decode())
            for nome in ['app.js', 'app.css']:
                self.assertEqual(self.client.get(reverse('grimorio-arquivo', args=[nome])).status_code, 200)
            self.assertEqual(self.client.get(reverse('grimorio-arquivo', args=['pagina.html'])).status_code, 404)

    def test_admin_da_e_tira_a_marca(self):
        url = reverse('alternar-ocultista', args=[self.med.pk])
        self.client.force_login(self.oc)
        self.client.post(url)
        self.med.refresh_from_db()
        self.assertFalse(self.med.ocultista)          # ocultista não dá a marca
        self.client.force_login(self.adm)
        self.client.post(url)
        self.med.refresh_from_db()
        self.assertTrue(self.med.ocultista)
        self.client.force_login(self.med)
        self.assertEqual(self.client.get(reverse('grimorio-pagina')).status_code, 200)
        self.client.force_login(self.adm)
        self.client.post(url)
        self.med.refresh_from_db()
        self.assertFalse(self.med.ocultista)

    def test_rituais_por_dono_e_compartilhados(self):
        self.client.force_login(self.oc)
        r = self._novo().json()
        self.assertEqual((r['nome'], r['circulo'], r['leitura'], r['meu']), ('Chama mansa', 2, ['acende'], True))
        self.assertEqual(self._novo(nome='').status_code, 400)
        self.assertEqual(self._novo(camadas=[{'frase': '  '}]).status_code, 400)
        url = reverse('grimorio-api-ritual', args=[r['id']])
        r2 = self.client.post(url, json.dumps({'circulo': 9}), content_type='application/json').json()
        self.assertEqual((r2['id'], r2['circulo'], r2['nome']), (r['id'], 5, 'Chama mansa'))
        # privado: o admin não vê, não altera, não apaga
        self.client.force_login(self.adm)
        self.assertEqual(self.client.get(reverse('grimorio-api-rituais')).json(), [])
        self.assertEqual(self.client.delete(url).status_code, 404)
        # compartilhado: vê, mas continua sem poder mexer
        self.client.force_login(self.oc)
        self.client.post(url, json.dumps({'compartilhado': True}), content_type='application/json')
        self.client.force_login(self.adm)
        lista = self.client.get(reverse('grimorio-api-rituais')).json()
        self.assertEqual([(x['id'], x['meu'], x['autor']) for x in lista], [(r['id'], False, 'Oc')])
        self.assertEqual(self.client.post(url, '{"nome":"meu"}', content_type='application/json').status_code, 404)
        self.client.force_login(self.oc)
        self.assertEqual(self.client.delete(url).status_code, 200)

    def test_excluir_usuario_passa_rituais_pro_admin(self):
        self.client.force_login(self.oc)
        self._novo()
        self.client.force_login(self.adm)
        self.client.post(reverse('usuario-delete', args=[self.oc.pk]))
        self.assertEqual(list(self.adm.rituais.values_list('nome', flat=True)), ['Chama mansa (de Oc)'])


class FichaTests(TestCase):
    def setUp(self):
        self.adm = Usuario.objects.create_user(username='adm', password='x', nickname='Adm', tipo='ADM')
        self.joao = Usuario.objects.create_user(username='joao', password='x', nickname='Joao', tipo='OUT')
        self.maria = Usuario.objects.create_user(username='maria', password='x', nickname='Maria', tipo='MED')

    def test_cada_um_edita_a_sua(self):
        url, editar = reverse('minha-ficha'), reverse('editar-ficha')
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.joao)
        self.assertIn(url, self.client.get(reverse('home')).content.decode())
        self.assertRedirects(self.client.get(url), editar)        # ficha nova abre direto na edição
        self.assertEqual(self.client.get(editar).status_code, 200)
        magias = [{'nome': 'Bola de fogo', 'afinidade': 'Fogo', 'circulo': '2', 'custo': '4 PR', 'lixo': 'x'},
                  {'nome': '  ', 'descricao': 'sem nome some'}]
        r = self.client.post(editar, {'lista_magias': json.dumps(magias), 'personagem': 'Tiberius', 'raca': 'Humanos', 'classe': 'Mago', 'nivel': '2',
                                   'forca': '-1', 'destreza': '0', 'constituicao': '3', 'inteligencia': '5',
                                   'sabedoria': '2', 'carisma': '1', 'pericias': ['Ocultismo', 'Investigação'],
                                   'salvaguardas': ['Inteligência'], 'vida': '45/45', 'magias': 'Bola de fogo',
                                   'lista_habilidades': json.dumps([{'nome': 'Asas de fada', 'categoria': 'raca', 'descricao': 'Voa.'},
                                                                    {'nome': '', 'descricao': ''}, {'nome': 'X', 'categoria': 'inventada'}])})
        self.assertRedirects(r, url)
        f = self.joao.ficha
        self.assertEqual((f.personagem, f.nivel, f.forca, f.pericias, f.vida), ('Tiberius', 2, -1, ['Ocultismo', 'Investigação'], '45/45'))
        self.assertEqual(f.lista_magias, [{'nome': 'Bola de fogo', 'afinidade': 'Fogo', 'circulo': 2, 'custo': '4 PR',
                                           'tipo': '', 'execucao': '', 'alcance': '', 'duracao': '', 'resistencia': '',
                                           'descricao': '', 'aprimoramentos': '', 'trilha': ''}])
        self.assertEqual(f.lista_habilidades, [{'nome': 'Asas de fada', 'categoria': 'raca', 'descricao': 'Voa.'},
                                               {'nome': 'X', 'categoria': 'outras', 'descricao': ''}])
        self.assertEqual(f.trilha, 'magicista')
        pagina = self.client.get(url).content.decode()                # agora a ficha abre em modo de exibição
        for texto in ('Tiberius', 'Bola de fogo', 'Asas de fada', 'Editar ficha'):
            self.assertIn(texto, pagina)
        self.assertEqual(self.client.post(editar, {'lista_magias': '{quebrado', 'nivel': '0'}).status_code, 200)
        # as setinhas de PV guardam o valor novo; campo que não é barra é recusado
        recurso = reverse('ficha-recurso')
        self.assertEqual(self.client.post(recurso, {'campo': 'vida', 'valor': '31/45'}).json()['valor'], '31/45')
        self.assertEqual(self.client.post(recurso, {'campo': 'personagem', 'valor': 'x'}).status_code, 400)
        f.refresh_from_db()
        self.assertEqual((f.vida, f.personagem), ('31/45', 'Tiberius'))

    def test_admin_le_mas_nao_edita(self):
        url = reverse('ver-ficha', args=[self.joao.pk])
        self.client.force_login(self.maria)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.adm)
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertIn('Ficha de Joao', resp.content.decode())
        self.assertNotIn('Editar ficha', resp.content.decode())
        self.assertFalse(Usuario.objects.get(pk=self.joao.pk).__class__.objects.filter(ficha__isnull=False).exists())

    def test_catalogo_do_livro(self):
        from django.core.management import call_command
        from .models import HabilidadeSistema, MagiaCatalogo
        from .sistema.extrair import extrair
        url = reverse('ficha-catalogo')
        self.assertEqual(self.client.get(url).status_code, 302)              # só para quem está logado
        self.client.force_login(self.joao)
        self.assertEqual(self.client.get(url).json(), {'magias': []})
        call_command('importar_sistema', verbosity=0)
        call_command('importar_sistema', verbosity=0)                         # rodar de novo não duplica
        dados = self.client.get(url).json()
        self.assertEqual(len(dados['magias']), MagiaCatalogo.objects.count())
        self.assertGreater(len(dados['magias']), 200)
        sense = next(m for m in dados['magias'] if m['nome'] == 'Astral Sense')
        self.assertEqual((sense['afinidade'], sense['circulo'], sense['tipo'], sense['custo']), ('Vazio', 1, 'Auto-aprimoramento', '1'))
        self.assertTrue(sense['descricao'] and sense['aprimoramentos'].startswith('+2 PR'))
        for categoria, alvo in (('raca', 'Faiye'), ('classe', 'Mago'), ('subclasse', 'Bardo'), ('origem', 'Edda'), ('atributo', 'FOR')):
            self.assertTrue(HabilidadeSistema.objects.filter(categoria=categoria, alvo=alvo).exists(), (categoria, alvo))
        self.assertIn('Escolher do catálogo', self.client.get(reverse('editar-ficha')).content.decode())
        # magia copiada do catálogo ou inventada fica só na ficha de quem salvou; o catálogo não muda
        total = MagiaCatalogo.objects.count()
        self.client.post(reverse('editar-ficha'), {'lista_magias': json.dumps([sense, {'nome': 'Minha magia secreta'}]), 'nivel': '0',
                                                   'forca': '0', 'destreza': '0', 'constituicao': '0', 'inteligencia': '0',
                                                   'sabedoria': '0', 'carisma': '0'})
        self.assertEqual([m['nome'] for m in self.joao.ficha.lista_magias], ['Astral Sense', 'Minha magia secreta'])
        self.assertEqual(MagiaCatalogo.objects.count(), total)
        self.assertNotIn('Minha magia secreta', json.dumps(self.client.get(url).json()))
        # técnica de combate vem marcada, e a Anti-Magia que serve às duas trilhas também
        trilhas = {m['nome']: m['trilha'] for m in dados['magias']}
        self.assertEqual([trilhas[n] for n in ('Taunt', 'Reversal', 'Counterspell', 'Astral Sense')], ['combate', 'combate', 'ambas', ''])
        # o leitor do PDF acha magia e habilidade num texto mínimo, e reclama de texto que não é o livro
        with self.assertRaises(ValueError):
            extrair('qualquer coisa')

    def test_habilidades_do_livro_em_cards(self):
        from django.core.management import call_command
        from .models import FichaPersonagem, HabilidadeSistema
        from .sistema import habilidades as H
        call_command('importar_sistema', verbosity=0)
        blocos = list(HabilidadeSistema.objects.all())
        livro_raca = HabilidadeSistema.objects.get(categoria='raca', alvo='Humanos').texto
        f = FichaPersonagem.objects.create(usuario=self.joao, raca='humanos', classe='Mago', subclasse='Mono-Elemental',
                                           origem='Tharinor', nivel=2, forca=-1, inteligencia=5,
                                           hab_raca=livro_raca + '\nVisão no escuro', habilidades='Magia assinatura')
        grupos = {g['chave']: g for g in H.da_ficha(f, blocos)}
        nomes = {c: [i['nome'] for i in g['itens']] for c, g in grupos.items()}
        self.assertEqual(nomes['atributo'], ['Força -1', 'Inteligência 3', 'Inteligência 5'])
        self.assertIn('Magia Assinatura', nomes['classe'])                    # nível 1 entra, nível 3 ainda não
        self.assertNotIn('Pré-Canalização', nomes['classe'])
        self.assertIn(('PV adicional (nível 2)', '+20'), grupos['classe']['numeros'])
        self.assertEqual(nomes['raca'], ['Adaptabilidade', 'Anotações'])      # o que era cópia do livro some
        self.assertEqual(nomes['outras'], ['Anotações'])
        marcas = {i['nome']: i['marca'] for i in grupos['subclasse']['itens']}
        self.assertEqual((marcas['Foco Elemental'], marcas['Mago Combo']), ('Nova', 'Limita'))
        # a tela mostra os cards; a prévia da edição responde ao que está escolhido, sem salvar nada
        self.client.force_login(self.joao)
        pagina = self.client.get(reverse('minha-ficha')).content.decode()
        for texto in ('Adaptabilidade', 'Visão no escuro', 'Capital do Conhecimento', 'hab-nome'):
            self.assertIn(texto, pagina)
        previa = self.client.get(reverse('ficha-habilidades'), {'raca': 'Faiye', 'classe': 'Cavaleiro', 'nivel': '1', 'forca': 'abc'})
        self.assertContains(previa, 'Brilhe, pequena estrela')
        self.assertContains(previa, 'Coreografia de Combate')
        self.assertNotContains(previa, 'Cavalaria')
        # ao salvar, as anotações antigas viram cards da pessoa e os campos velhos esvaziam
        inicial = json.loads(self.client.get(reverse('editar-ficha')).context['form'].initial['lista_habilidades'])
        self.assertEqual([(h['categoria'], h['descricao']) for h in inicial], [('raca', 'Visão no escuro'), ('outras', 'Magia assinatura')])
        base = {'nivel': '2', 'forca': '0', 'destreza': '0', 'constituicao': '0', 'inteligencia': '0', 'sabedoria': '0', 'carisma': '0'}
        self.client.post(reverse('editar-ficha'), {**base, 'lista_habilidades': json.dumps(inicial)})
        f.refresh_from_db()
        self.assertEqual((f.hab_raca, f.habilidades, len(f.lista_habilidades)), ('', '', 2))

    def test_trilha_troca_magias_por_tecnicas(self):
        self.client.force_login(self.joao)
        base = {'nivel': '0', 'forca': '0', 'destreza': '0', 'constituicao': '0', 'inteligencia': '0', 'sabedoria': '0', 'carisma': '0',
                'ressonancia': '5/9', 'folego': '4/6',
                'lista_magias': json.dumps([{'nome': 'Bola de fogo', 'afinidade': 'Fogo'}, {'nome': 'Taunt', 'trilha': 'combate'},
                                            {'nome': 'Footwork', 'afinidade': 'Físico'}])}
        def abas(trilha):
            self.client.post(reverse('editar-ficha'), {**base, 'trilha': trilha})
            r = self.client.get(reverse('minha-ficha'))
            return [(l['titulo'], [m['nome'] for m in l['itens']]) for l in r.context['listas']], [b['rotulo'] for b in r.context['barras']]
        self.assertEqual(abas('magicista'), ([('Magias', ['Bola de fogo'])], ['PV', 'PR', 'Essência']))
        self.assertEqual(abas('combatente'), ([('Técnicas', ['Footwork', 'Taunt'])], ['PV', 'PF', 'Essência']))
        self.assertEqual(abas('ambos')[1], ['PV', 'PR', 'PF', 'Essência'])
        self.assertEqual(len(self.joao.ficha.lista_magias), 3)               # trocar de trilha não apaga nada
        self.assertEqual(self.client.post(reverse('ficha-recurso'), {'campo': 'folego', 'valor': '3/6'}).json()['valor'], '3/6')


class SegurancaTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.adm = Usuario.objects.create_user(username='adm', password='Senha-Forte-1', nickname='Adm', tipo='ADM')
        self.joao = Usuario.objects.create_user(username='joao', password='Senha-Forte-1', nickname='Joao', tipo='OUT')

    def test_ninguem_troca_a_senha_dos_outros(self):
        # a página antiga trocava a senha só com o nome de usuário
        self.client.post(reverse('recuperar_senha'), {'username': 'adm', 'new_password': 'invadi'})
        self.adm.refresh_from_db()
        self.assertTrue(self.adm.check_password('Senha-Forte-1'))
        # só administrador gera o link; o link troca a senha uma vez
        gerar = reverse('link-senha', args=[self.joao.pk])
        self.assertEqual(self.client.post(gerar).status_code, 302)
        self.client.force_login(self.joao)
        self.assertEqual(self.client.post(reverse('link-senha', args=[self.adm.pk])).status_code, 403)
        self.client.force_login(self.adm)
        link = self.client.post(gerar).context['link']
        self.client.logout()
        caminho = '/' + link.split('/', 3)[3]
        r = self.client.get(caminho, follow=True)
        self.assertEqual(r.status_code, 200)
        r = self.client.post(r.redirect_chain[-1][0], {'new_password1': 'Outra-Senha-9', 'new_password2': 'Outra-Senha-9'})
        self.assertRedirects(r, reverse('login'))
        self.joao.refresh_from_db()
        self.assertTrue(self.joao.check_password('Outra-Senha-9'))
        self.assertNotContains(self.client.get(caminho, follow=True), 'Escolha a senha nova')     # link já usado

    def test_login_trava_depois_de_muitos_erros(self):
        from .views_conta import TENTATIVAS_LOGIN
        for _ in range(TENTATIVAS_LOGIN):
            self.client.post(reverse('login'), {'username': 'joao', 'password': 'errada'})
        r = self.client.post(reverse('login'), {'username': 'joao', 'password': 'Senha-Forte-1'}, follow=True)
        self.assertContains(r, 'Muitas tentativas')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_paginas_que_estavam_abertas(self):
        for url in (reverse('bunker-list') if self._tem('bunker-list') else None, f'/media/fichas/x.pdf'):
            if url:
                self.assertEqual(self.client.get(url).status_code, 302, url)
        self.assertNotIn('Joao', self.client.get(reverse('home')).content.decode())      # visitante não vê membros
        self.client.force_login(self.joao)
        self.assertEqual(self.client.get('/media/../manage.py').status_code, 404)
        self.assertEqual(self.client.get('/media/nao-existe.png').status_code, 404)

    def _tem(self, nome):
        from django.urls import NoReverseMatch
        try:
            reverse(nome)
            return True
        except NoReverseMatch:
            return False

    def test_convite_e_arquivo_da_ficha(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        dados = {'username': 'novo', 'nickname': 'Novo', 'password1': 'Senha-Forte-1', 'password2': 'Senha-Forte-1'}
        with self.settings(CODIGO_CONVITE='abre-te'):
            self.client.post(reverse('registrar'), dados)
            self.assertFalse(Usuario.objects.filter(username='novo').exists())
            self.client.post(reverse('registrar'), {**dados, 'convite': 'abre-te'})
            self.assertTrue(Usuario.objects.filter(username='novo').exists())
        self.client.force_login(self.joao)
        base = {'nivel': '0', 'forca': '0', 'destreza': '0', 'constituicao': '0', 'inteligencia': '0', 'sabedoria': '0', 'carisma': '0'}
        r = self.client.post(reverse('editar-ficha'), {**base, 'arquivo': SimpleUploadedFile('x.html', b'<script>1</script>')})
        self.assertContains(r, 'PDF ou imagem')
