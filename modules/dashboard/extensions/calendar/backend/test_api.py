"""Kalender: Kalender aus CalDAV, Termine eines Monats, nur gelistete Pfade, sicheres XML, „aus heisst aus“."""

import httpx
import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache

from core.backend.outbound import client as outbound
from core.backend.platform.models import Connection

from . import caldav

PASSWORD = "ein-langes-Passwort-17"
HOME = "/nc/remote.php/dav/calendars/deck/"

PROPFIND = f"""<?xml version="1.0"?>
<d:multistatus xmlns:d="DAV:" xmlns:cal="urn:ietf:params:xml:ns:caldav" xmlns:x1="http://apple.com/ns/ical/">
 <d:response><d:href>{HOME}</d:href><d:propstat><d:prop><d:resourcetype><d:collection/></d:resourcetype></d:prop></d:propstat></d:response>
 <d:response><d:href>{HOME}personal/</d:href><d:propstat><d:prop>
   <d:displayname>Persönlich</d:displayname><x1:calendar-color>#0082c9</x1:calendar-color>
   <d:resourcetype><d:collection/><cal:calendar/></d:resourcetype>
   <cal:supported-calendar-component-set><cal:comp name="VEVENT"/><cal:comp name="VTODO"/></cal:supported-calendar-component-set>
 </d:prop></d:propstat></d:response>
 <d:response><d:href>{HOME}aufgaben/</d:href><d:propstat><d:prop>
   <d:displayname>Aufgaben</d:displayname><d:resourcetype><d:collection/><cal:calendar/></d:resourcetype>
   <cal:supported-calendar-component-set><cal:comp name="VTODO"/></cal:supported-calendar-component-set>
 </d:prop></d:propstat></d:response>
</d:multistatus>"""

ICS = (
    "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:1\r\nSUMMARY:Team\\, Runde\r\n"
    "DTSTART:20261027T080000Z\r\nDTEND:20261027T090000Z\r\nBEGIN:VALARM\r\nSUMMARY:Erinnerung\r\nEND:VALARM\r\n"
    "END:VEVENT\r\nEND:VCALENDAR\r\n"
)
ICS_ALLDAY = (
    "BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nSUMMARY:Messe mit einem sehr langen\r\n  Namen\r\n"
    "DTSTART;VALUE=DATE:20261030\r\nDTEND;VALUE=DATE:20261101\r\nEND:VEVENT\r\n"
    "BEGIN:VEVENT\r\nSUMMARY:Abgesagt\r\nSTATUS:CANCELLED\r\nDTSTART:20261029T100000Z\r\nEND:VEVENT\r\n"
    "BEGIN:VEVENT\r\nSUMMARY:Berlin\r\nDTSTART;TZID=Europe/Berlin:20261026T090000\r\nEND:VEVENT\r\nEND:VCALENDAR"
)


def report_body(*calendars):
    responses = "".join(
        f"<d:response><d:href>{HOME}personal/{i}.ics</d:href><d:propstat><d:prop>"
        f"<cal:calendar-data>{ics}</cal:calendar-data></d:prop></d:propstat></d:response>"
        for i, ics in enumerate(calendars)
    )
    return f'<?xml version="1.0"?><d:multistatus xmlns:d="DAV:" xmlns:cal="urn:ietf:params:xml:ns:caldav">{responses}</d:multistatus>'


@pytest.fixture(autouse=True)
def leer():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def anmelden(client, db):
    """Ein Administrator - der sieht alle Kalender; Konten ohne Adminrecht nur freigegebene."""
    get_user_model().objects.create_user("clara", password=PASSWORD, is_staff=True)
    client.login(username="clara", password=PASSWORD)
    return client


@pytest.fixture
def ohne_admin(db):
    from django.test import Client

    get_user_model().objects.create_user("otto", password=PASSWORD)
    c = Client()
    c.login(username="otto", password=PASSWORD)
    return c


@pytest.fixture
def nextcloud(db, monkeypatch):
    state = {"calls": [], "report": report_body(ICS, ICS_ALLDAY)}

    def handler(request: httpx.Request):
        state["calls"].append((request.method, request.url.path, request.content.decode()))
        if request.headers.get("authorization") != httpx.BasicAuth("deck", "app-pass")._auth_header:
            return httpx.Response(401)
        if request.method == "PROPFIND" and request.url.path == HOME:
            return httpx.Response(207, text=PROPFIND)
        if request.method == "REPORT" and request.url.path == f"{HOME}personal/":
            return httpx.Response(207, text=state["report"])
        return httpx.Response(404)

    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(handler))
    connection = Connection.objects.create(kind="nextcloud", label="Cloud", url="https://cloud.example/nc/",
                                           secret="app-pass", options={"username": "deck"})
    state["value"] = f"{connection.pk}:{HOME}personal/"
    state["connection"] = connection
    return state


def test_ohne_anmeldung_nichts(client, db):
    assert client.get("/api/dashboard/calendar/calendars").status_code == 401
    assert client.get("/api/dashboard/calendar/events").status_code == 401


def test_nur_kalender_mit_terminen(anmelden, nextcloud):
    body = anmelden.get("/api/dashboard/calendar/calendars").json()
    assert body["calendars"] == [{"value": nextcloud["value"], "label": "Persönlich", "color": "#0082c9",
                                  "connection": "Cloud"}]
    assert nextcloud["calls"][0][0] == "PROPFIND"


def test_termine_des_monats(anmelden, nextcloud):
    body = anmelden.get("/api/dashboard/calendar/events", {"calendar": nextcloud["value"], "month": "2026-10"}).json()
    assert body["calendar"]["title"] == "Persönlich"
    assert body["events"] == [
        {"title": "Berlin", "start": "2026-10-26T08:00:00+00:00", "end": "2026-10-26T08:00:00+00:00", "allDay": False},
        {"title": "Team, Runde", "start": "2026-10-27T08:00:00+00:00", "end": "2026-10-27T09:00:00+00:00", "allDay": False},
        {"title": "Messe mit einem sehr langen Namen", "start": "2026-10-30", "end": "2026-11-01", "allDay": True},
    ]
    method, path, query = nextcloud["calls"][-1]
    assert method == "REPORT" and 'start="20260924T000000Z"' in query and 'end="20261115T000000Z"' in query
    assert "<c:expand" in query


def test_nur_pfade_die_der_server_selbst_gelistet_hat(anmelden, nextcloud):
    pk = nextcloud["connection"].pk
    for value in (f"{pk}:{HOME}aufgaben/", f"{pk}:/nc/remote.php/dav/files/deck/", f"{pk}:{HOME}personal/../../files/"):
        assert anmelden.get("/api/dashboard/calendar/events", {"calendar": value, "month": "2026-10"}).status_code == 404
    assert not any(method == "REPORT" for method, *_ in nextcloud["calls"])
    assert anmelden.get("/api/dashboard/calendar/events", {"calendar": "x:y", "month": "2026-10"}).status_code == 400
    assert anmelden.get("/api/dashboard/calendar/events", {"calendar": nextcloud["value"], "month": "10/2026"}).status_code == 400


def test_termine_fuenf_minuten_im_speicher(anmelden, nextcloud):
    for _ in range(2):
        anmelden.get("/api/dashboard/calendar/events", {"calendar": nextcloud["value"], "month": "2026-10"})
    assert [m for m, *_ in nextcloud["calls"]] == ["PROPFIND", "REPORT"]


def test_xml_mit_entities_wird_nicht_gelesen(anmelden, nextcloud):
    nextcloud["report"] = '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><d:multistatus xmlns:d="DAV:">&a;</d:multistatus>'
    antwort = anmelden.get("/api/dashboard/calendar/events", {"calendar": nextcloud["value"], "month": "2026-10"})
    assert antwort.status_code == 502 and antwort.json()["detail"] == "Nextcloud antwortet nicht mit lesbarem XML."


def test_falsches_passwort_ohne_interna(anmelden, nextcloud):
    nextcloud["connection"].secret = "falsch"
    nextcloud["connection"].save()
    body = anmelden.get("/api/dashboard/calendar/calendars").json()
    assert body["calendars"] == [] and "App-Passwort" in body["failed"][0]["error"]


def test_ics_leser():
    assert caldav.unescape(r"a\nb\;c\\d") == "a\nb;c\\d"
    assert caldav.moment("20261026T090000", {}) == ("2026-10-26T09:00:00", False)  # schwebend: Ortszeit
    assert caldav.moment("kaputt", {}) is None
    assert caldav.month_range("2026-02") is not None and caldav.month_range("2026-13") is None


def test_abgeschaltet_antwortet_nichts(anmelden, nextcloud, settings):
    from core.backend.registry.state import ModuleState, write_state

    write_state(settings.DATA_DIR, ModuleState(("dashboard",), frozenset({"dashboard.calendar"}), frozenset()))
    for path in ("/api/dashboard/calendar/calendars", "/api/dashboard/calendar/events"):
        antwort = anmelden.get(path)
        assert antwort.status_code == 404 and antwort["X-Modulstack-Module-Disabled"] == "dashboard.calendar"
    assert nextcloud["calls"] == []


# --- Freigabe: ohne Adminrecht nur, was ein Administrator freigibt -------------------------------


def freigeben(client, values):
    import json

    return client.put("/api/dashboard/calendar/settings", data=json.dumps({"shared": values}),
                      content_type="application/json")


def test_ohne_freigabe_sieht_ein_konto_ohne_adminrecht_nichts(ohne_admin, nextcloud):
    assert ohne_admin.get("/api/dashboard/calendar/calendars").json()["calendars"] == []
    antwort = ohne_admin.get("/api/dashboard/calendar/events", {"calendar": nextcloud["value"], "month": "2026-10"})
    assert antwort.status_code == 403 and "frei" in antwort.json()["detail"]
    assert not any(method == "REPORT" for method, *_ in nextcloud["calls"])


def test_freigegebene_kalender_fuer_alle(anmelden, ohne_admin, nextcloud):
    assert freigeben(ohne_admin, [nextcloud["value"]]).status_code == 403
    assert freigeben(anmelden, ["ohne-doppelpunkt"]).status_code == 400
    assert freigeben(anmelden, [nextcloud["value"]]).json() == {"shared": [nextcloud["value"]]}
    assert [c["value"] for c in ohne_admin.get("/api/dashboard/calendar/calendars").json()["calendars"]] == [nextcloud["value"]]
    assert ohne_admin.get("/api/dashboard/calendar/events", {"calendar": nextcloud["value"], "month": "2026-10"}).status_code == 200


def test_fehler_der_verbindung_nennt_einem_konto_ohne_adminrecht_keine_einzelheiten(anmelden, ohne_admin, nextcloud,
                                                                                     monkeypatch):
    """Wie die Liste der Kalender: Einzelheiten zur Verbindung (Host, Grund) nur für Administratoren."""
    from . import api

    assert freigeben(anmelden, [nextcloud["value"]]).status_code == 200

    def kaputt(connection):
        raise api.caldav.CalDavError("nc.intern.lan nicht erreichbar (Connection refused 10.0.0.5)")

    monkeypatch.setattr(api.caldav, "calendars", kaputt)
    query = {"calendar": nextcloud["value"], "month": "2026-10"}
    antwort = ohne_admin.get("/api/dashboard/calendar/events", query)
    assert antwort.status_code == 502 and "10.0.0.5" not in antwort.json()["detail"]
    assert "10.0.0.5" in anmelden.get("/api/dashboard/calendar/events", query).json()["detail"]
