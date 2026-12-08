import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def copiar_fotos(apps, schema_editor):
    """Leva para o banco as fotos que estavam na pasta media/ (só existe em máquina local)."""
    Denuncia = apps.get_model('core', 'Denuncia')
    Foto = apps.get_model('core', 'Foto')
    for denuncia in Denuncia.objects.all():
        arquivo = settings.BASE_DIR / 'media' / denuncia.foto_antiga.name
        dados = arquivo.read_bytes() if arquivo.exists() else b''
        denuncia.foto = Foto.objects.create(dados=dados)
        denuncia.save(update_fields=['foto'])


class Migration(migrations.Migration):
    atomic = False  # o Postgres não altera a tabela na mesma transação dos dados

    dependencies = [('core', '0001_initial')]

    operations = [
        migrations.CreateModel(
            name='Foto',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                ('dados', models.BinaryField()),
            ],
        ),
        migrations.RenameField('denuncia', 'foto', 'foto_antiga'),
        migrations.AddField(
            'denuncia', 'foto',
            models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, to='core.foto'),
        ),
        migrations.RunPython(copiar_fotos),
        migrations.RemoveField('denuncia', 'foto_antiga'),
        migrations.AlterField(
            'denuncia', 'foto',
            models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='core.foto'),
        ),
    ]
