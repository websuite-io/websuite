"""
`Footer` zieht aus dem Modul `desktop` in diese Erweiterung - nur im Zustand von Django. Die
Tabelle `desktop_footer` legte `desktop.0001` an; sie bleibt mit ihrer Zeile stehen.
"""

from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("desktop", "0002_footer_zur_erweiterung"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name="Footer",
                    fields=[
                        ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                        ("links", models.JSONField(blank=True, default=list)),
                        ("support_label", models.CharField(blank=True, default="", max_length=120)),
                        ("support_contact", models.CharField(blank=True, default="", max_length=120)),
                        ("support_email", models.CharField(blank=True, default="", max_length=254)),
                        ("support_phone", models.CharField(blank=True, default="", max_length=60)),
                        ("support_hours", models.CharField(blank=True, default="", max_length=200)),
                        ("support_url", models.CharField(blank=True, default="", max_length=500)),
                        ("updated_at", models.DateTimeField(auto_now=True)),
                    ],
                    options={"db_table": "desktop_footer"},
                ),
            ],
            database_operations=[],
        ),
    ]
