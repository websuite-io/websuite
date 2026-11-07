"""
Die Sprache je Anfrage, aus `Accept-Language`.

Die Seite schickt dort die Sprache, die sie gerade zeigt (`core/frontend/api/http.ts`
`apiFetch`) - die des Kontos, sonst die des Browsers. Darum fragt diese Tuer die
Datenbank nicht. Wer ohne Seite kommt, mit API-Schluessel oder MCP, bekommt die
Sprache seines Kontos, sobald es bekannt ist (`platform/access.py` `ApiKeyAuth`).
"""

from django.utils import translation

from . import from_header


class LanguageMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        lang = from_header(request.headers.get("Accept-Language", ""))
        translation.activate(lang)
        request.LANGUAGE_CODE = lang
        try:
            response = self.get_response(request)
        finally:
            translation.deactivate()
        response.headers.setdefault("Content-Language", lang)
        return response
