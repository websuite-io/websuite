"""
`/docs/…` - die gebaute Doku (`mkdocs build` nach `build/docs`) in der App.

Nur für Angemeldete: die Doku nennt Pfade und Interna. Unangemeldet geht es zur
Anmeldung und danach zurück. Eingebettet werden darf sie nur in die eigene App
(`X-Frame-Options: SAMEORIGIN`) - die App „Doku“ zeigt sie im iFrame.

Im Betrieb kann Caddy dieselben Dateien ausliefern; hier reicht Django, weil die
Doku selten und von wenigen gelesen wird. Wo sie liegt: `MODULSTACK_DOCS_DIR`,
sonst `build/docs` im Repository.
"""

import mimetypes
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponseRedirect
from django.utils.http import urlencode
from django.views.decorators.clickjacking import xframe_options_sameorigin


def docs_dir() -> Path:
    return Path(getattr(settings, "DOCS_DIR", Path(settings.REPO_ROOT) / "build" / "docs"))


@xframe_options_sameorigin
def serve_docs(request, path: str = ""):
    if not request.user.is_authenticated:
        return HttpResponseRedirect("/login?" + urlencode({"next": request.get_full_path()}))
    root = docs_dir().resolve()
    target = (root / path).resolve()
    # Nichts ausserhalb der Doku - auch nicht über `..` oder einen Link.
    if root not in target.parents and target != root:
        raise Http404
    if target.is_dir():
        if path and not path.endswith("/"):
            return HttpResponseRedirect(f"/docs/{path}/")
        target = target / "index.html"
    if not target.is_file():
        raise Http404("Diese Seite der Doku gibt es nicht - ist sie gebaut (npm run docs:build)?")
    mime, encoding = mimetypes.guess_type(str(target))
    response = FileResponse(target.open("rb"), content_type=mime or "application/octet-stream")
    if encoding:
        response["Content-Encoding"] = encoding
    response["Cache-Control"] = "no-cache"
    return response
