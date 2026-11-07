"""
Links und Support in der Kopfzeile.

`GET` fuer jeden, der angemeldet ist; `PUT` nur fuer Administratoren. Die
Adressen werden geprueft, weil sie als Link in jeder Kopfzeile stehen: nur
`https://`, `http://`, `mailto:`, `tel:` und Pfade der eigenen App - nie
`javascript:`.
"""

from ninja import Router, Schema
from ninja.errors import HttpError
from ninja.security import django_auth

from .models import Footer
from core.backend.i18n import tr

router = Router(auth=django_auth)

MAX_LINKS = 20
SCHEMES = ("https://", "http://", "mailto:", "tel:")


class Link(Schema):
    label: str
    url: str


class Support(Schema):
    label: str = ""
    contact: str = ""
    email: str = ""
    phone: str = ""
    hours: str = ""
    url: str = ""


class FooterIn(Schema):
    links: list[Link] = []
    support: Support = Support()


def safe_url(url: str) -> bool:
    url = url.strip()
    if url.startswith("/") and not url.startswith("//"):
        return True
    return url.lower().startswith(SCHEMES)


def serialize(footer: Footer, request) -> dict:
    return {
        "links": footer.links,
        "support": {
            "label": footer.support_label,
            "contact": footer.support_contact,
            "email": footer.support_email,
            "phone": footer.support_phone,
            "hours": footer.support_hours,
            "url": footer.support_url,
        },
        "can_edit": request.user.is_staff,
    }


@router.get("")
def get_footer(request):
    return serialize(Footer.current(), request)


@router.put("")
def put_footer(request, body: FooterIn):
    if not request.user.is_staff:
        raise HttpError(403, tr("Links und Support aendert nur ein Administrator."))
    if len(body.links) > MAX_LINKS:
        raise HttpError(422, tr("Hoechstens {MAX_LINKS} Links.", MAX_LINKS=MAX_LINKS))
    links = []
    for link in body.links:
        label, url = link.label.strip(), link.url.strip()
        if not label or not url:
            raise HttpError(422, tr("Jeder Link braucht Text und Adresse."))
        if len(label) > 80 or len(url) > 500:
            raise HttpError(422, tr("Text oder Adresse eines Links ist zu lang."))
        if not safe_url(url):
            raise HttpError(422, tr("Die Adresse {url} ist nicht erlaubt.", url=repr(url)))
        links.append({"label": label, "url": url})
    support = body.support
    if support.url.strip() and not safe_url(support.url):
        raise HttpError(422, tr("Die Adresse {url} ist nicht erlaubt.", url=repr(support.url)))

    footer = Footer.current()
    footer.links = links
    for field, limit in (
        ("label", 120), ("contact", 120), ("email", 254), ("phone", 60), ("hours", 200), ("url", 500)
    ):
        value = getattr(support, field).strip()
        if len(value) > limit:
            raise HttpError(422, tr("Support: {field} ist zu lang.", field=field))
        setattr(footer, f"support_{field}", value)
    footer.save()
    return serialize(footer, request)
