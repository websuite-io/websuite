"""
Die Sperre vor Adressen ausserhalb von `/api` (`register_urls`): ist das Modul oder die
Erweiterung aus, antworten sie mit 404 - „Aus heisst aus“, wie `module_gate.py` fuer `/api`.
"""

from functools import wraps

from django.http import Http404
from django.urls import URLPattern

from core.backend.registry.state import is_enabled


def gated(pattern: URLPattern, module: str) -> URLPattern:
    view = pattern.callback

    @wraps(view)  # behaelt `csrf_exempt` und Co.
    def guarded(request, *args, **kwargs):
        if module != "core" and not is_enabled(module):
            raise Http404()
        return view(request, *args, **kwargs)

    return URLPattern(pattern.pattern, guarded, pattern.default_args, pattern.name)
