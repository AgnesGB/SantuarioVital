import core.models
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0025_lingua_antiga'),
    ]

    operations = [
        migrations.AddField(
            model_name='usuario',
            name='ocultista',
            field=models.BooleanField(default=False),
        ),
        migrations.CreateModel(
            name='RitualProprio',
            fields=[
                ('id', models.CharField(default=core.models._id_nota, editable=False, max_length=32, primary_key=True, serialize=False)),
                ('nome', models.CharField(max_length=120)),
                ('circulo', models.PositiveSmallIntegerField(default=1)),
                ('marca', models.CharField(blank=True, max_length=300)),
                ('camadas', models.JSONField(blank=True, default=list)),
                ('leitura', models.JSONField(blank=True, default=list)),
                ('nota', models.TextField(blank=True)),
                ('erro', models.TextField(blank=True)),
                ('compartilhado', models.BooleanField(default=False)),
                ('criado', models.DateTimeField(auto_now_add=True)),
                ('alterado', models.DateTimeField(auto_now=True)),
                ('usuario', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='rituais', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'Ritual do Grimório',
                'verbose_name_plural': 'Rituais do Grimório',
                'ordering': ['-alterado'],
            },
        ),
    ]
