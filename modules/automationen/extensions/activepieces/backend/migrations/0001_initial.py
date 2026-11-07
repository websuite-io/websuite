from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
    ]

    operations = [
        migrations.CreateModel(
            name='ActivepiecesSettings',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('connection_id', models.CharField(blank=True, default='', max_length=36)),
                ('key_prefix', models.CharField(blank=True, default='', max_length=16)),
            ],
        ),
    ]
