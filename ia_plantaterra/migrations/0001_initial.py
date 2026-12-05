import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('accounts', '0002_tokendispositivo'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Importacao',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('blob_hash', models.CharField(max_length=100)),
                ('caminho', models.CharField(max_length=300)),
                ('tamanho', models.PositiveBigIntegerField()),
                ('exportado_em', models.BigIntegerField()),
                ('projetos', models.JSONField(default=list)),
                ('recebido_em', models.DateTimeField(auto_now_add=True)),
                ('tenant', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='+', to='accounts.organization')),
                ('usuario', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'db_table': 'plantaterra_importacao',
                'ordering': ['-exportado_em', '-recebido_em'],
            },
        ),
        migrations.AddConstraint(
            model_name='importacao',
            constraint=models.UniqueConstraint(fields=('tenant', 'blob_hash'), name='uniq_pt_importacao'),
        ),
    ]
