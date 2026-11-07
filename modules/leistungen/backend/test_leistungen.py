"""Leistungen 0.1: Produktnummern, Kontakt der Organisation, gemeinsame Tabelle, Sicherung, Portal-Sicht."""

import json
import uuid
from decimal import Decimal

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.database.errors import DataRuleError
from core.backend.platform.backup import export_tables, restore_atomically, row_to_dict
from modules.leistungen.public import customer_services

from .models import INSTALLMENTS, MONTHLY, Product, Service


@pytest.fixture
def konten(db):
    User = get_user_model()
    return User.objects.create_user("anna", password="geheim123"), User.objects.create_user("ben", password="geheim123")


@pytest.fixture
def firma(konten):
    # Aus dem CRM nur über die App-Registry - importiert wird aus einem anderen Modul nichts.
    return apps.get_model("crm", "Organization").objects.create(user=konten[0], name="Acme")


def kontakt(org, name="Eva"):
    return apps.get_model("crm", "Contact").objects.create(user=org.user, organization=org, first_name=name)


def post(client, url, row):
    return client.post(url, data=json.dumps(row), content_type="application/json")


def test_produktnummer_fortlaufend_und_fest(konten):
    anna, _ = konten
    eins = Product.objects.create(user=anna, name="Server")
    zwei = Product.objects.create(user=anna, name="Wartung")
    assert (eins.display_id, zwei.display_id) == ("P1", "P2")
    eins.name = "Server XL"
    eins.save()
    assert Product.objects.get(pk=eins.pk).display_id == "P1"  # bleibt
    zwei.delete()
    assert Product.objects.create(user=anna, name="Rack").display_id == "P2"
    assert Product.objects.create(user=anna, name="Webseite").display_id == "P3"


def test_vorlagen_nur_als_web_adresse(konten):
    with pytest.raises(DataRuleError):
        Product.objects.create(user=konten[0], name="Server", template_url="javascript:alert(1)")
    assert Product.objects.create(user=konten[0], name="Server", template_url=" https://cloud.example/vorlagen ").template_url == "https://cloud.example/vorlagen"


def test_kontakt_einer_fremden_organisation_geht_nicht(konten, firma):
    anna, _ = konten
    andere = apps.get_model("crm", "Organization").objects.create(user=anna, name="Beta")
    with pytest.raises(DataRuleError):
        Service.objects.create(user=anna, organization=firma, contact=kontakt(andere), title="Wartung")
    eigene = Service.objects.create(user=anna, organization=firma, contact=kontakt(firma), title="Wartung")
    assert eigene.contact.organization_id == firma.id


def test_anlegen_ueber_die_datenbank_api(client, konten, firma):
    assert client.login(username="anna", password="geheim123")
    produkt = post(client, "/api/db/leistungen_products", {"name": "Wartung", "default_price": "49.90", "default_billing": MONTHLY}).json()[0]
    assert produkt["display_id"] == "P1"
    eva = kontakt(firma)
    leistung = post(client, "/api/db/leistungen_services", {
        "organization_id": str(firma.id), "contact_id": str(eva.id), "product_id": produkt["id"],
        "title": "Wartung monatlich", "price_net": "49.9", "billing": INSTALLMENTS, "installments": 6,
    }).json()[0]
    assert (leistung["organization_name"], leistung["product_name"], leistung["contact_first_name"]) == ("Acme", "Wartung", "Eva")
    assert leistung["status"] == "active" and leistung["portal_visible"] is True
    client.logout()
    # Gemeinsam: ein anderes Konto sieht und findet sie.
    assert client.login(username="ben", password="geheim123")
    gefunden = client.get("/api/db/leistungen_services?q=acme").json()
    assert [row["title"] for row in gefunden] == ["Wartung monatlich"]
    assert Decimal(gefunden[0]["price_net"]) == Decimal("49.90") and gefunden[0]["installments"] == 6
    # Ein fremder Kontakt endet mit einem Satz für Menschen, nicht mit einem Fehler der Datenbank.
    andere = apps.get_model("crm", "Organization").objects.create(user=konten[0], name="Beta")
    abgelehnt = post(client, "/api/db/leistungen_services", {
        "organization_id": str(firma.id), "contact_id": str(kontakt(andere).id), "title": "x",
    })
    assert abgelehnt.status_code == 400 and "anderen Organisation" in abgelehnt.json()["detail"]
    falsch = post(client, "/api/db/leistungen_services", {"organization_id": str(firma.id), "title": "x", "billing": "weekly"})
    assert falsch.status_code == 400


def test_raten_nur_bei_ratenzahlung(konten, firma):
    leistung = Service.objects.create(user=konten[0], organization=firma, title="Webseite", billing=MONTHLY, installments=6)
    assert leistung.installments is None


def test_rechnungsnummern_geprueft(konten, firma):
    anna, _ = konten
    leistung = Service.objects.create(
        user=anna, organization=firma, title="Wartung",
        invoice_numbers=[" DEMO-RE-2026-002 ", "ACC-SINV-2026-00012", "DEMO-RE-2026-002"],
    )
    # Doppelte fallen weg, die Reihenfolge bleibt.
    assert Service.objects.get(pk=leistung.pk).invoice_numbers == ["DEMO-RE-2026-002", "ACC-SINV-2026-00012"]
    assert Service.objects.create(user=anna, organization=firma, title="Leer").invoice_numbers == []
    for falsch in (["RE 1"], ["<script>"], [""], [7], ["x" * 141], "DEMO-RE-2026-002", [f"RE-{n}" for n in range(201)]):
        with pytest.raises(DataRuleError):
            Service.objects.create(user=anna, organization=firma, title="x", invoice_numbers=falsch)


def test_rechnungsnummern_ueber_die_datenbank_api(client, konten, firma):
    assert client.login(username="anna", password="geheim123")
    leistung = post(client, "/api/db/leistungen_services", {
        "organization_id": str(firma.id), "title": "Webseite", "invoice_numbers": ["DEMO-RE-2026-001"],
    }).json()[0]
    assert leistung["invoice_numbers"] == ["DEMO-RE-2026-001"]
    abgelehnt = post(client, "/api/db/leistungen_services", {
        "organization_id": str(firma.id), "title": "x", "invoice_numbers": ["RE;1"],
    })
    assert abgelehnt.status_code == 400 and "Rechnungsnummer" in abgelehnt.json()["detail"]


def test_projekt_kennung_geprueft_und_ueber_die_datenbank_api(client, konten, firma):
    """Nur das Format zählt - ob es das Projekt gibt, weiss das Modul nicht."""
    anna, _ = konten
    projekt = uuid.uuid4()
    assert Service.objects.create(user=anna, organization=firma, title="Webseite", project_id=str(projekt)).project_id == projekt
    assert Service.objects.create(user=anna, organization=firma, title="Ohne", project_id="").project_id is None
    with pytest.raises(DataRuleError):
        Service.objects.create(user=anna, organization=firma, title="x", project_id="kein-projekt")
    assert client.login(username="anna", password="geheim123")
    leistung = post(client, "/api/db/leistungen_services", {
        "organization_id": str(firma.id), "title": "Wartung", "project_id": str(projekt),
    }).json()[0]
    assert leistung["project_id"] == str(projekt)
    geleert = client.patch(f"/api/db/leistungen_services?id=eq.{leistung['id']}", data=json.dumps({"project_id": None}),
                           content_type="application/json")
    assert geleert.status_code == 200 and geleert.json()[0]["project_id"] is None
    abgelehnt = post(client, "/api/db/leistungen_services", {"organization_id": str(firma.id), "title": "x", "project_id": "1; drop"})
    assert abgelehnt.status_code == 400 and "Projekt-Kennung" in abgelehnt.json()["detail"]


def test_sicherung_nur_gueltige_projekt_kennung(konten, firma):
    anna, _ = konten
    projekt = uuid.uuid4()
    Service.objects.create(user=anna, organization=firma, title="Webseite", project_id=projekt)
    Service.objects.create(user=anna, organization=firma, title="Wartung")
    data = {name: [row_to_dict(r, table) for r in qs] for name, table, qs in export_tables(anna)}
    data = json.loads(json.dumps({"format": "modulstack-backup", **data}))
    wartung = next(row for row in data["leistungen_services"] if row["title"] == "Wartung")
    wartung["project_id"] = "kein-projekt"
    Service.objects.all().delete()
    restore_atomically(anna, data, lambda path: None)
    assert Service.objects.get(title="Webseite").project_id == projekt  # Rundlauf
    assert Service.objects.get(title="Wartung").project_id is None  # Unsinn wird leer, keine neue Kennung


def test_sicherung_ohne_brauchbare_rechnungsnummern(konten, firma):
    anna, _ = konten
    Service.objects.create(user=anna, organization=firma, title="Wartung")
    data = {name: [row_to_dict(r, table) for r in qs] for name, table, qs in export_tables(anna)}
    data = json.loads(json.dumps({"format": "modulstack-backup", **data}))
    data["leistungen_services"][0]["invoice_numbers"] = ["RE 1", "<b>"]
    Service.objects.all().delete()
    restore_atomically(anna, data, lambda path: None)
    assert Service.objects.get().invoice_numbers == []


def test_sicherung_rundlauf(konten, firma):
    anna, _ = konten
    produkt = Product.objects.create(user=anna, name="Server", default_price=Decimal("1200"), category="Hardware")
    eva = kontakt(firma)
    Service.objects.create(
        user=anna, organization=firma, contact=eva, product=produkt, title="Server Acme",
        price_net=Decimal("1199.99"), billing=INSTALLMENTS, installments=12, notice_months=3, sold_by=anna,
        payment_status=Service.PAID, external_ref="RE-2026-17",
        invoice_numbers=["ACC-SINV-2026-00012", "DEMO-RE-2026-002"],
    )
    data = {name: [row_to_dict(r, table) for r in qs] for name, table, qs in export_tables(anna)}
    assert (len(data["leistungen_products"]), len(data["leistungen_services"])) == (1, 1)
    # Wie die Sicherung sie schreibt - Beträge als Text.
    data = json.loads(json.dumps({"format": "modulstack-backup", **data}))
    Service.objects.all().delete()
    Product.objects.all().delete()
    restore_atomically(anna, data, lambda path: None)
    wieder = Service.objects.get()
    assert (wieder.product.display_id, wieder.contact_id, wieder.price_net, wieder.installments) == ("P1", eva.id, Decimal("1199.99"), 12)
    assert (wieder.payment_status, wieder.external_ref, wieder.sold_by_id) == ("paid", "RE-2026-17", anna.pk)
    assert wieder.invoice_numbers == ["ACC-SINV-2026-00012", "DEMO-RE-2026-002"]
    assert Product.objects.get().default_price == Decimal("1200.00")
    restore_atomically(anna, data, lambda path: None)
    assert (Product.objects.count(), Service.objects.count()) == (1, 1)
    # Danach zählt die Nummer weiter.
    assert Product.objects.create(user=anna, name="Rack").display_id == "P2"


def test_kunden_portal_sieht_nur_freigegebenes(konten, firma):
    anna, _ = konten
    andere = apps.get_model("crm", "Organization").objects.create(user=anna, name="Beta")
    Service.objects.create(user=anna, organization=firma, title="Wartung", price_net=Decimal("49.90"), notes="intern", invoice_numbers=["DEMO-RE-2026-002"])
    Service.objects.create(user=anna, organization=firma, title="Alt", status=Service.ENDED)
    Service.objects.create(user=anna, organization=firma, title="Intern", portal_visible=False)
    Service.objects.create(user=anna, organization=firma, title="Kommt noch", status=Service.PLANNED)
    Service.objects.create(user=anna, organization=andere, title="Fremd")
    sicht = customer_services(firma.id)
    assert [s["title"] for s in sicht] == ["Wartung", "Alt"]
    assert sicht[0]["price_net"] == "49.90" and "notes" not in sicht[0] and "external_ref" not in sicht[0]
    assert sicht[0]["invoice_numbers"] == ["DEMO-RE-2026-002"] and sicht[1]["invoice_numbers"] == []
    assert sicht[0]["project_id"] is None
    assert customer_services(None) == [] and customer_services("kein-uuid") == []


def test_sicherung_external_id_nur_vom_admin(konten, firma):
    """`external_id` ist in `/api/db` nur lesbar - ein Konto ohne Adminrecht setzt es auch nicht über eine Datei."""
    anna, _ = konten
    chefin = get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)

    def datei():
        return {
            "leistungen_products": [{"id": str(uuid.uuid4()), "name": "Server", "external_id": "7"}],
            "leistungen_services": [{"id": str(uuid.uuid4()), "organization_id": str(firma.pk), "title": "Wartung",
                                     "external_id": "Sales/9"}],
        }

    restore_atomically(anna, datei(), lambda path: None)
    assert list(Product.objects.values_list("external_id", flat=True)) == [""]
    assert list(Service.objects.values_list("external_id", flat=True)) == [""]

    restore_atomically(chefin, datei(), lambda path: None)
    assert Product.objects.filter(external_id="7").count() == 1
    assert Service.objects.filter(external_id="Sales/9").count() == 1
    # Ein zweites Mal dieselbe Kennung: die Zeile kommt, die Kennung nicht (eindeutig, wo nicht leer).
    restore_atomically(chefin, datei(), lambda path: None)
    assert Product.objects.filter(external_id="7").count() == 1 and Product.objects.count() == 3
    assert Service.objects.filter(external_id="Sales/9").count() == 1 and Service.objects.count() == 3


def test_external_id_eindeutig_wo_nicht_leer(konten, firma):
    from django.db import IntegrityError, transaction

    anna, _ = konten
    Service.objects.create(user=anna, organization=firma, title="a")
    Service.objects.create(user=anna, organization=firma, title="b")
    Service.objects.create(user=anna, organization=firma, title="c", external_id="Sales/1")
    with pytest.raises(IntegrityError), transaction.atomic():
        Service.objects.create(user=anna, organization=firma, title="d", external_id="Sales/1")
    Product.objects.create(user=anna, name="x", external_id="1")
    with pytest.raises(IntegrityError), transaction.atomic():
        Product.objects.create(user=anna, name="y", external_id="1")
