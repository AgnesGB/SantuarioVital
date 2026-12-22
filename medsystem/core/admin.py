from django.contrib import admin
from .models import (
    Usuario,
    Doenca,
    Paciente,
    Cidade,
    Besta,
    RelatorioExpedicao,
    Diagnostico,
    RegistroMedico,
    Raca,
    Ingrediente,
    Remedio,
    RemedioIngrediente,
    AnotacaoPessoal,
    Tema,
    Livro,
    ComentarioLivro,
    MapaTeorizacao,
    Imagem
)

admin.site.site_header = 'Edda'
admin.site.site_title = 'Edda · admin'
admin.site.index_title = 'Painel'


class RemedioIngredienteInline(admin.TabularInline):
    model = RemedioIngrediente
    extra = 1
    fields = ['ingrediente', 'quantidade']

class RemedioAdmin(admin.ModelAdmin):
    inlines = [RemedioIngredienteInline]
    list_display = ['nome', 'descricao']
    filter_horizontal = ['doencas']

admin.site.register(Usuario)
admin.site.register(Doenca)
admin.site.register(Paciente)
admin.site.register(Cidade)
admin.site.register(Besta)
admin.site.register(RelatorioExpedicao)
admin.site.register(Diagnostico)
admin.site.register(RegistroMedico)
admin.site.register(Raca)
admin.site.register(Ingrediente)
admin.site.register(Remedio, RemedioAdmin)
admin.site.register(AnotacaoPessoal)
admin.site.register(Tema)
admin.site.register(Livro)
admin.site.register(ComentarioLivro)
admin.site.register(MapaTeorizacao)

admin.site.register(Imagem)


# Língua Antiga: a chave da IA não aparece aqui (só é trocada pela página da língua).
from .models import ConfigLingua, NotaLingua  # noqa: E402


@admin.register(NotaLingua)
class NotaLinguaAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'usuario', 'alterada')
    search_fields = ('titulo', 'texto')


@admin.register(ConfigLingua)
class ConfigLinguaAdmin(admin.ModelAdmin):
    list_display = ('provedor', 'modelo', 'usar_documento')
    exclude = ('chave',)


from .models import RitualProprio  # noqa: E402


@admin.register(RitualProprio)
class RitualProprioAdmin(admin.ModelAdmin):
    list_display = ('nome', 'usuario', 'circulo', 'compartilhado', 'alterado')
    list_filter = ('circulo', 'compartilhado')
    search_fields = ('nome', 'nota')


from .models import FichaPersonagem  # noqa: E402


@admin.register(FichaPersonagem)
class FichaPersonagemAdmin(admin.ModelAdmin):
    list_display = ('personagem', 'usuario', 'raca', 'classe', 'nivel', 'alterada')
    search_fields = ('personagem', 'usuario__nickname')


from .models import HabilidadeSistema, MagiaCatalogo  # noqa: E402


@admin.register(MagiaCatalogo)
class MagiaCatalogoAdmin(admin.ModelAdmin):
    list_display = ('nome', 'afinidade', 'circulo', 'tipo', 'custo')
    list_filter = ('afinidade', 'circulo', 'tipo')
    search_fields = ('nome', 'descricao')


@admin.register(HabilidadeSistema)
class HabilidadeSistemaAdmin(admin.ModelAdmin):
    list_display = ('categoria', 'alvo', 'nivel')
    list_filter = ('categoria',)
    search_fields = ('alvo', 'texto')
