from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('scripts', '0003_usersettings_theme'),
    ]

    operations = [
        migrations.AddField(
            model_name='script',
            name='notes_enabled',
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name='scriptsection',
            name='key_points',
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            model_name='scriptsection',
            name='note',
            field=models.TextField(blank=True, default=''),
        ),
    ]
