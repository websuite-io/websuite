"""
Die Kachel „WebSuite“ im Dashboard von Libre Workspace - fuer eine Installation ohne Domain.

Libre Workspace legt Kacheln nur fuer Eintraege im Caddyfile an, die mit `<subdomain>.` beginnen. Ohne
Domain (Lite) steht die WebSuite unter `https://<ip>:23817` und bekaeme keine. Laeuft im Python von Libre
Workspace (`manage.py shell`), aufgerufen von setup_websuite.sh und remove_websuite.sh:

    WEBSUITE_CARD=anlegen  WEBSUITE_URL=https://192.168.1.5:23817  manage.py shell < dashboard_card.py
    WEBSUITE_CARD=entfernen                                        manage.py shell < dashboard_card.py

Eine eigene Kachel (`is_system=False`, `overwrite_automatic_generation=True`): die Automatik von Libre
Workspace laesst sie in Ruhe.
"""

import os

from app_dashboard.models import DashboardEntry

TITLE = "WebSuite"
ICON = "/static/lac/icons/websuite.png"
MARKER = "websuite-addon"  # in `groups` nicht genutzt - die Kachel wird an Titel und Symbol erkannt

action = os.environ.get("WEBSUITE_CARD", "")
url = os.environ.get("WEBSUITE_URL", "")
mine = DashboardEntry.objects.filter(title=TITLE, icon_url=ICON, is_system=False)

if action == "anlegen" and url.startswith("https://"):
    card = mine.first() or DashboardEntry(title=TITLE, icon_url=ICON, is_system=False)
    card.description = "CRM, Tickets, Projekte und mehr"
    card.link = url
    card.order = 10
    card.is_active = True
    card.overwrite_automatic_generation = True
    card.disable_iframe = True
    card.save()
    mine.exclude(pk=card.pk).delete()
    print(f"Kachel im Dashboard: {url}")
elif action == "entfernen":
    count, _ = mine.delete()
    print(f"Kachel im Dashboard entfernt ({count}).")
