"""
Das Portal je Unternehmen (Core 1.3.5, Stufe 4) - Adresse, Logo, Farbe und Absender.

Ein Portal-Konto gehoert einem Unternehmen (`PortalAccount.company`). Von dort kommt, wie das Portal
aussieht und woher seine Mails kommen:

- **Adresse** (`Company.portal_host`, etwa `portal.openmoto.de`): ruft jemand die WebSuite unter
  dieser Adresse auf, gilt das Aussehen dieses Unternehmens schon auf der Anmeldeseite
  (`company_for_host`), und es melden sich dort nur seine Zugaenge an (`host_allows`). Den Host liest
  nur Django (`request.get_host()`, geprueft gegen `ALLOWED_HOSTS`) - die Adresse muss also auch dort
  stehen (`MODULSTACK_ALLOWED_HOSTS`), sonst endet jede Anfrage mit 400. Verglichen wird nur mit den
  Adressen in der Datenbank; ein fremder Host ergibt kein Unternehmen.
- **Links in Mails** (`portal_base`) bauen sich nie aus dem Host der Anfrage: die Portal-Adresse des
  Unternehmens, Schema und Port aus `MODULSTACK_PUBLIC_URL`; ohne Portal-Adresse (oder mit einer,
  die nicht in `ALLOWED_HOSTS` steht) wie bisher `public_url`.
- **Absender** (`mail_sender`): `Company.mail_from`, sonst der des Servers (`DEFAULT_FROM_EMAIL`).
  Geprueft beim Speichern (`companies.clean_mail`, ohne Zeilenumbrueche).
- **Logo** (`save_logo`): PNG, JPEG oder WebP, am Inhalt erkannt (`brand_api.detect`), hoechstens
  2 MB, **kein SVG** (Skripte im Bild liefen unter der Adresse der App). Abgelegt in
  `DATA_DIR/brand/companies/`, ausgeliefert nur ueber `/api/brand/company/<id>` mit `nosniff` und
  `sandbox` - nie als Seite.
- **Farbe**: ein Token der Oberflaeche (`series-1` … `series-8`) oder `#rrggbb` - geprueft beim
  Speichern (`companies.clean_color`); die Oberflaeche setzt daraus `--primary`.

Solange es nur ein Unternehmen gibt, aendert sich nichts: kein eigenes Aussehen (`look` ist `None`),
Name in Mails der des Produkts, Links wie bisher.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings
from django.http.request import split_domain_port

from .access import public_url

MAX_LOGO_BYTES = 2 * 1024 * 1024
MIME = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}


def several() -> bool:
    """Gibt es mehr als ein Unternehmen? Erst dann hat das Portal je Unternehmen ein eigenes Aussehen."""
    from .models import Company

    return Company.objects.count() > 1


# --- Adresse ------------------------------------------------------------------------------------


def request_host(request) -> str:
    """Der Hostname der Anfrage - so, wie Django ihn gegen `ALLOWED_HOSTS` geprueft hat; leer, wenn nicht."""
    if request is None:
        return ""
    try:
        host = request.get_host()
    except Exception:  # DisallowedHost - dann gibt es auch kein Unternehmen dazu
        return ""
    domain, _port = split_domain_port(host)
    return (domain or "").lower().rstrip(".")


def company_for_host(request):
    """Das Unternehmen, dessen Portal-Adresse diese Anfrage nennt - `None` fuer jede andere Adresse."""
    from .models import Company

    host = request_host(request)
    if not host:
        return None
    return Company.objects.filter(portal_host=host).first()


def host_allows(request, user) -> bool:
    """
    Darf sich dieses Konto unter dieser Adresse anmelden? Ein Portal-Konto nicht auf der Portal-Adresse
    eines anderen Unternehmens - die Zugaenge von A gelten nicht im Portal von B. Konten des Teams und
    Adressen ohne Unternehmen: ja.
    """
    from .portal import portal_account

    account = portal_account(user)
    if account is None:
        return True
    host_company = company_for_host(request)
    return host_company is None or host_company.pk == account.company_id


def portal_base(company=None, request=None) -> str:
    """
    Die Adresse des Portals fuer Links in Mails: die Portal-Adresse des Unternehmens (Schema und Port
    der konfigurierten Adresse), sonst `public_url`. Nie der Host der Anfrage, wenn eine Portal-Adresse
    eingestellt ist. Eine Portal-Adresse, die Django nicht annimmt (`ALLOWED_HOSTS`, `host_allowed`),
    zaehlt nicht - dann `public_url`; so fuehrt kein Link auf eine Adresse, die der Server nicht bedient.
    """
    from core.backend.database.companies import host_allowed

    base = public_url(request)
    host = getattr(company, "portal_host", "") if company is not None else ""
    if not host or not host_allowed(host):
        return base
    parts = urlsplit(base)
    scheme = parts.scheme if parts.scheme in ("http", "https") else "https"
    port = f":{parts.port}" if parts.port else ""
    return f"{scheme}://{host}{port}"


def company_of(user):
    """Das Unternehmen eines Portal-Kontos - `None` fuer Konten des Teams."""
    from .portal import portal_account

    account = portal_account(user)
    return account.company if account is not None else None


# --- Mails --------------------------------------------------------------------------------------


def mail_sender(company) -> str | None:
    """Der Absender fuer Mails an Kunden dieses Unternehmens - `None`: der des Servers."""
    sender = getattr(company, "mail_from", "") if company is not None else ""
    return sender or None


def mail_label(company) -> str:
    """Wie sich Mails an Kunden nennen: der Name des Unternehmens, wenn es mehrere gibt, sonst das Produkt."""
    if company is not None and several():
        return company.name
    product = getattr(settings, "PRODUCT", None)
    return getattr(product, "label", "") or "modulstack.app"


# --- Logo ---------------------------------------------------------------------------------------


def logo_dir() -> Path:
    return Path(settings.DATA_DIR) / "brand" / "companies"


def logo_path(company) -> Path | None:
    name = getattr(company, "logo", "") or ""
    if not name or "/" in name or "\\" in name or name.startswith("."):
        return None
    path = logo_dir() / name
    return path if path.is_file() else None


def logo_url(company) -> str | None:
    """Die Adresse des Logos - der Dateiname traegt den Stand, also bleibt sie gleich, bis ein neues kommt."""
    if logo_path(company) is None:
        return None
    version = company.logo.rsplit(".", 1)[0].rsplit("-", 1)[-1]
    return f"/api/brand/company/{company.pk}?v={version}"


class LogoError(ValueError):
    """Das Bild passt nicht - die Meldung sagt was (400)."""


def save_logo(company, data: bytes) -> None:
    from core.backend.i18n import tr

    from .brand_api import detect

    if len(data) > MAX_LOGO_BYTES:
        raise LogoError(tr("Das Bild ist größer als {mb} MB.", mb=MAX_LOGO_BYTES // (1024 * 1024)))
    kind = detect(data[:16])
    if kind is None:
        raise LogoError(tr("Nur PNG, JPEG oder WebP."))
    ext, _mime = kind
    folder = logo_dir()
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{company.pk}-{hashlib.sha256(data).hexdigest()[:10]}.{ext}"
    (folder / name).write_bytes(data)
    old = logo_path(company)
    company.logo = name
    company.save(update_fields=["logo", "updated_at"])
    if old is not None and old.name != name:
        old.unlink(missing_ok=True)


def remove_logo(company) -> None:
    old = logo_path(company)
    company.logo = ""
    company.save(update_fields=["logo", "updated_at"])
    if old is not None:
        old.unlink(missing_ok=True)


# --- Aussehen -----------------------------------------------------------------------------------


def look(company) -> dict | None:
    """Name, Farbe und Logo fuer die Oberflaeche - nur Oeffentliches; `None` bei nur einem Unternehmen."""
    if company is None or not several():
        return None
    return {"name": company.name, "color": company.color, "logo": logo_url(company)}


def request_look(request) -> dict | None:
    """
    Das Aussehen fuer diese Anfrage: das Unternehmen des angemeldeten Portal-Kontos, ohne Anmeldung
    das der Portal-Adresse. Konten des Teams sehen die WebSuite, wie sie ist.
    """
    user = getattr(request, "user", None)
    if getattr(user, "is_authenticated", False):
        return look(company_of(user))
    return look(company_for_host(request))
