"""
Eigene Antworten fuer 404 und 403 ausserhalb der API-Routen (`handler404`/`handler403` in
`config/urls.py`) - sonst kaeme Djangos englisches „Not Found“ ohne jedes Design.

Die Seiten liefert der Proxy (SvelteKit); bei Django landen nur `/api`, `/mcp`, `/oauth`,
`/.well-known`, `/docs` und (in der Entwicklung) `/admin`. Maschinen bekommen JSON wie von
django-ninja (`{"detail": "…"}`), Menschen eine kleine Seite in ihrer Sprache mit dem Weg zurueck.
Nichts davon nennt Pfade, Ausnahmen oder Datenbankdetails.
"""

from django.http import HttpResponse, JsonResponse
from django.utils.html import format_html
from django.utils.translation import get_language

from core.backend.i18n import tr

#: Wer hier fragt, ist ein Programm - die Antwort ist JSON.
MACHINE_PREFIXES = ("/api/", "/mcp", "/oauth/", "/.well-known/")

PAGE = """<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>{title}</title>
<style>
:root {{ color-scheme: light dark; --bg: #f7f7f7; --card: #fff; --fg: #1c1c1c; --muted: #6b6b6b; --border: #e2e2e2; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg: #141414; --card: #1d1d1d; --fg: #ededed; --muted: #a3a3a3; --border: #333; }} }}
body {{ margin: 0; min-height: 100vh; display: grid; place-items: center; background: var(--bg); color: var(--fg);
  font: 15px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; padding: 16px; box-sizing: border-box; }}
main {{ max-width: 420px; width: 100%; background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 20px; }}
h1 {{ margin: 0 0 4px; font-size: 18px; font-weight: 600; letter-spacing: -0.01em; }}
p {{ margin: 0 0 16px; color: var(--muted); font-size: 14px; }}
a {{ color: inherit; font-weight: 500; }}
</style>
</head>
<body><main><h1>{title}</h1><p>{text}</p><a href="/">{back}</a></main></body>
</html>
"""


def _answer(request, status: int, title: str, text: str):
    if request.path.startswith(MACHINE_PREFIXES):
        return JsonResponse({"detail": title}, status=status)
    lang = "en" if (get_language() or "").startswith("en") else "de"
    body = format_html(PAGE, lang=lang, title=title, text=text, back=tr("Zur Startseite"))
    return HttpResponse(body, status=status, content_type="text/html; charset=utf-8")


def not_found(request, exception=None):
    return _answer(request, 404, tr("Nicht gefunden"), tr("Diese Adresse gibt es hier nicht (mehr)."))


def forbidden(request, exception=None):
    return _answer(request, 403, tr("Kein Zugriff"), tr("Für diese Seite fehlen die Rechte."))
