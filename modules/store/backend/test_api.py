"""Der Store: Katalog pruefen, Zustaende rechnen, Pakete laden und an den Installer geben."""

import hashlib
import json

import httpx
import pytest
from django.contrib.auth import get_user_model

from core.backend.outbound import client as client_module
from core.backend.platform import modules_api
from modules.store.backend import catalog

PAKET = b"PK-zip-daten"
SHA = hashlib.sha256(PAKET).hexdigest()


def katalog(*pakete):
    return {"catalog": 1, "channel": "test", "packages": list(pakete)}


def modul(name, *versionen, **extra):
    return {"kind": "module", "name": name, "label": name.title(), "summary": f"{name} kurz",
            "versions": list(versionen) or [version("0.1.0")], **extra}


def erweiterung(module, name, *versionen, **extra):
    return {"kind": "extension", "module": module, "name": name, "label": name.title(),
            "versions": list(versionen) or [version("0.1.0")], **extra}


def version(v, **extra):
    return {"version": v, "requires_core": ">=1.0,<2.0", "url": f"paket-{v}.zip", "sha256": SHA, **extra}


@pytest.fixture
def lokal(tmp_path, monkeypatch, settings):
    """Ein Katalog als Datei, die Pakete daneben."""
    from django.core.cache import cache

    cache.clear()

    def schreibe(data, pakete=None):
        datei = tmp_path / "katalog.json"
        datei.write_text(json.dumps(data))
        for name, inhalt in (pakete or {}).items():
            (tmp_path / name).write_bytes(inhalt)
        monkeypatch.setenv("MODULSTACK_STORE_CATALOG", str(datei))
        cache.clear()
        return datei

    return schreibe


@pytest.fixture
def anmelden(client, db):
    def als(staff: bool):
        get_user_model().objects.create_user("x", password="geheim123", is_staff=staff)
        client.login(username="x", password="geheim123")
        return client

    return als


@pytest.fixture
def auftraege(monkeypatch):
    gestartet = []
    monkeypatch.setattr(modules_api, "start_job", gestartet.append)
    return gestartet


def eintraege(client):
    return {i["key"]: i for i in client.get("/api/store/catalog").json()["items"]}


@pytest.fixture
def kunde(settings, tmp_path):
    """
    Ein installiertes Community-Modul `kunde` 0.1.1 neben den Modulen der WebSuite - gekommen aus dem
    Katalog des Betreibers (so steht es im Index der gemerkten Pakete).
    """
    import dataclasses

    from core.backend.installer import kept
    from core.backend.registry.activation import ModuleSpec

    settings.DATA_DIR = tmp_path
    spec = ModuleSpec(name="kunde", version="0.1.1", requires_core=">=1.0,<2.0", label="Kunde")
    settings.PRODUCT = dataclasses.replace(settings.PRODUCT, modules=(*settings.PRODUCT.modules, spec))
    zip_path = tmp_path / "kunde.zip"
    zip_path.write_bytes(PAKET)
    kept.remember(tmp_path, zip_path, "kunde", "0.1.1", {"kind": "env", "source": "env"})
    return spec


def test_ohne_katalog_zeigt_er_das_installierte(anmelden, monkeypatch):
    monkeypatch.delenv("MODULSTACK_STORE_CATALOG", raising=False)
    body = anmelden(False).get("/api/store/catalog").json()
    assert body["configured"] is False and body["error"] == ""
    keys = {i["key"]: i for i in body["items"]}
    assert keys["crm"]["state"] == "installed" and keys["crm"]["inCatalog"] is False
    # In WebSuite enthalten (Core 1.3.9): Herkunft „eingebaut“, kein Download.
    assert keys["crm"]["builtin"] is True and keys["crm"]["origin"] == {"kind": "builtin"}
    # Erweiterungen stehen nicht im Store - ihr Modul nennt sie (Grundsatz vom 21.10.2026).
    # Die Beispiel-Widgets gibt es nur auf einer Demo (`demo_only`, Core 1.3.8).
    assert "dashboard.zitat" not in keys and keys["dashboard"]["extensions"] == [
        "Kalender", "Lesezeichen", "Deck-Aufgaben", "Serverüberwachung",
        "Dienste, Wetter und Neuigkeiten", "Kennzahlen und Aktivität", "Zitat des Tages"]
    assert {i["kind"] for i in body["items"]} == {"module"}


def test_beta_aus_katalog_und_installiertem(anmelden, lokal, settings):
    lokal(katalog(modul("ticket", version("0.2.0", stage="beta")), modul("crm")))
    items = eintraege(anmelden(False))
    assert items["ticket"]["stage"] == "beta" and items["ticket"]["community"] is True
    # Ein eingebautes Modul zeigt die Stufe seiner module.json - der Katalog nennt es vergebens.
    crm = json.loads((settings.BASE_DIR / "modules" / "crm" / "module.json").read_text())
    assert items["crm"]["stage"] == crm.get("stage", "release") and items["crm"]["builtin"] is True
    installiert = json.loads((settings.BASE_DIR / "modules" / "store" / "module.json").read_text())
    assert items["store"]["stage"] == installiert.get("stage", "release") == "beta"


def test_zustaende(anmelden, lokal, settings, kunde):
    lokal(katalog(
        modul("ticket", featured=True, category="Zusammenarbeit"),
        modul("crm", version("9.0.0")),
        modul("kunde", version("0.1.1"), version("9.0.0", changes="Neu", news=[
            {"kind": "new", "text": "Pipeline als Tafel"},
            {"kind": "boese", "text": "falsche Art"},
            {"kind": "fixed", "text": "  "},
            {"kind": "fixed", "text": "<b>nur Text</b>" + "x" * 500},
            "kein Objekt",
        ])),
        modul("alt", version("0.1.0", requires_core=">=9.0")),
        modul("braucht", version("0.1.0", depends_on=["ticket"])),
        erweiterung("dashboard", "zitat", version("0.1.0")),
        erweiterung("crm", "talk", version("0.1.0", requires_module=">=5.0")),
        erweiterung("fehlt", "xyz"),
    ))
    items = eintraege(anmelden(False))
    assert items["ticket"]["state"] == "available" and items["ticket"]["featured"] is True
    # Der Baum gewinnt: ein Modul der WebSuite bietet keine Quelle an, auch nicht in neuerer Fassung.
    installiert = json.loads((settings.BASE_DIR / "modules" / "crm" / "module.json").read_text())["version"]
    assert (items["crm"]["state"], items["crm"]["version"], items["crm"]["builtin"]) == ("installed", installiert, True)
    assert (items["kunde"]["state"], items["kunde"]["version"], items["kunde"]["installedVersion"]) == ("update", "9.0.0", "0.1.1")
    assert items["kunde"]["changes"] == "Neu" and items["kunde"]["origin"]["source"] == "env"
    # Sicherheit: die Adresse des Betreibers (hier ein Pfad auf dem Server) sieht kein Konto.
    assert "url" not in items["kunde"]["origin"] and "url" not in items["ticket"]["origin"]
    # Was neu ist: nur bekannte Arten, kurzer Text - kein HTML-Sonderfall, die Oberflaeche zeigt Text.
    news = items["kunde"]["news"]
    assert [n["kind"] for n in news] == ["new", "fixed"] and news[0]["text"] == "Pipeline als Tafel"
    assert len(news[1]["text"]) == 400 and items["ticket"]["news"] == []
    assert items["alt"]["state"] == "blocked" and "Core" in items["alt"]["blocker"]
    assert items["braucht"]["state"] == "blocked" and "ticket" in items["braucht"]["blocker"]
    # Pakete von Erweiterungen im Katalog zeigt der Store nicht - sie kommen mit dem Modul.
    assert not {"dashboard.zitat", "crm.talk", "fehlt.xyz"} & set(items)


@pytest.mark.parametrize("kaputt, meldung", [
    ({"catalog": 2, "packages": []}, "Form 1"),
    (katalog({"kind": "theme", "name": "x", "versions": []}), "'kind'"),
    (katalog(modul("Ticket")), "Modulname"),
    (katalog(modul("ticket", {"version": "1", "url": "a", "sha256": SHA})), "1.2.3"),
    (katalog(modul("ticket", {"version": "0.1.0", "url": "a", "sha256": "kurz"})), "sha256"),
    (katalog(modul("ticket"), modul("ticket")), "doppelt"),
])
def test_kaputter_katalog_wird_gemeldet(anmelden, lokal, kaputt, meldung):
    lokal(kaputt)
    body = anmelden(True).get("/api/store/catalog").json()
    assert meldung in body["error"]


def test_installieren_aus_dem_katalog(anmelden, lokal, auftraege, settings):
    lokal(katalog(modul("ticket")), {"paket-0.1.0.zip": PAKET})
    antwort = anmelden(True).post("/api/store/install", {"key": "ticket"}, content_type="application/json")
    assert antwort.status_code == 200, antwort.content
    job = antwort.json()
    assert job["kind"] == "install" and auftraege == [job["id"]]
    assert (settings.DATA_DIR / "jobs" / f"{job['id']}.zip").read_bytes() == PAKET


def test_aktualisieren_aus_dem_katalog(anmelden, lokal, auftraege, kunde):
    lokal(katalog(modul("kunde", version("9.0.0", url="kunde.zip"))), {"kunde.zip": PAKET})
    job = anmelden(True).post("/api/store/install", {"key": "kunde"}, content_type="application/json").json()
    assert (job["kind"], job["module"]) == ("update", "kunde")


def test_eingebautes_modul_kommt_nie_aus_einem_katalog(anmelden, lokal, auftraege):
    """Ein Repository (Core 1.3.9): `crm` gehoert zur WebSuite - kein Download, auch nicht in 9.0.0."""
    lokal(katalog(modul("crm", version("9.0.0", url="crm.zip"))), {"crm.zip": PAKET})
    antwort = anmelden(True).post("/api/store/install", {"key": "crm"}, content_type="application/json")
    assert antwort.status_code == 409 and "WebSuite" in antwort.json()["detail"]
    assert auftraege == []


def test_falsche_pruefsumme_wird_nicht_installiert(anmelden, lokal, auftraege):
    lokal(katalog(modul("ticket")), {"paket-0.1.0.zip": b"etwas anderes"})
    antwort = anmelden(True).post("/api/store/install", {"key": "ticket"}, content_type="application/json")
    assert antwort.status_code == 502 and "Prüfsumme" in antwort.json()["detail"]
    assert auftraege == []


def test_nur_administratoren_installieren(anmelden, lokal, auftraege):
    lokal(katalog(modul("ticket")), {"paket-0.1.0.zip": PAKET})
    assert anmelden(False).post("/api/store/install", {"key": "ticket"}, content_type="application/json").status_code == 403


def test_nicht_im_katalog(anmelden, lokal, auftraege):
    lokal(katalog())
    assert anmelden(True).post("/api/store/install", {"key": "boese"}, content_type="application/json").status_code == 404


def test_nichts_passt(anmelden, lokal, auftraege):
    lokal(katalog(modul("alt", version("0.1.0", requires_core=">=9.0"))))
    assert anmelden(True).post("/api/store/install", {"key": "alt"}, content_type="application/json").status_code == 409


def test_schon_aktuell(anmelden, lokal, auftraege, kunde):
    lokal(katalog(modul("kunde", version("0.1.1"))), {"paket-0.1.1.zip": PAKET})
    antwort = anmelden(True).post("/api/store/install", {"key": "kunde"}, content_type="application/json")
    assert antwort.status_code == 409 and "schon installiert" in antwort.json()["detail"]


def test_erweiterung_nicht_einzeln(anmelden, lokal, auftraege):
    lokal(katalog(erweiterung("dashboard", "zitat", version("0.2.0"))), {"paket-0.2.0.zip": PAKET})
    antwort = anmelden(True).post("/api/store/install", {"key": "dashboard.zitat"}, content_type="application/json")
    assert antwort.status_code == 409 and "kommt mit ihrem Modul" in antwort.json()["detail"]
    assert auftraege == []


def test_katalog_aus_dem_netz_mit_token_nur_fuer_seinen_rechner(anmelden, monkeypatch, auftraege):
    from django.core.cache import cache

    cache.clear()
    monkeypatch.setenv("MODULSTACK_STORE_CATALOG", "https://forgejo.example/katalog.json")
    monkeypatch.setenv("MODULSTACK_FORGEJO_TOKEN", "geheim")
    gesehen = []

    def netz(request: httpx.Request):
        gesehen.append((request.url.host, request.headers.get("Authorization")))
        if request.url.path == "/katalog.json":
            return httpx.Response(200, json=katalog(
                modul("ticket", version("0.1.0", url="https://cdn.example/ticket.zip")),
                modul("wiki", version("0.1.0", url="pakete/wiki.zip")),
            ))
        return httpx.Response(200, content=PAKET)

    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(netz))
    client = anmelden(True)
    client.post("/api/store/install", {"key": "ticket"}, content_type="application/json")
    assert ("cdn.example", None) in gesehen  # kein Token fuer fremde Rechner
    assert ("forgejo.example", "token geheim") in gesehen
    gesehen.clear()
    from core.backend.installer import jobs
    from django.conf import settings
    jobs.release(settings.DATA_DIR)
    client.post("/api/store/install", {"key": "wiki"}, content_type="application/json")
    assert ("forgejo.example", "token geheim") in gesehen  # relative Adresse: Rechner des Katalogs


def test_katalog_aus_dem_netz_darf_keine_lokale_datei_nennen(anmelden, monkeypatch, auftraege):
    from django.core.cache import cache

    cache.clear()
    monkeypatch.setenv("MODULSTACK_STORE_CATALOG", "https://forgejo.example/katalog.json")
    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(
        lambda r: httpx.Response(200, json=katalog(modul("ticket", version("0.1.0", url="/etc/passwd"))))
    ))
    antwort = anmelden(True).post("/api/store/install", {"key": "ticket"}, content_type="application/json")
    assert antwort.status_code == 502 and "aus dem Netz" in antwort.json()["detail"]


def test_beste_version():
    pkg = modul("x", version("0.1.0"), version("0.3.0", requires_core=">=9"), version("0.2.0"))
    assert catalog.best_version(pkg, "1.0.2", {})["version"] == "0.2.0"


def test_katalog_nur_ueber_https(monkeypatch):
    """http nur von diesem Rechner - sonst tauschte jemand im Netz Katalog und Pruefsumme (Review 21.10.2026)."""
    monkeypatch.setenv("MODULSTACK_STORE_CATALOG", "http://katalog.example/catalog.json")
    with pytest.raises(catalog.CatalogError, match="https"):
        catalog._read("http://katalog.example/catalog.json")
    with pytest.raises(catalog.CatalogError, match="https"):
        catalog.download({"url": "http://pakete.example/x.zip", "sha256": "0" * 64})


def test_versionen_mit_stufe_im_katalog(anmelden, lokal, settings, tmp_path):
    """Eine Beta (`0.3.0-beta.2`) gibt es nur im Kanal Beta; sie ist neuer als 0.2.0, aelter als 0.3.0."""
    from core.backend.platform.update_state import set_module_channel

    settings.DATA_DIR = tmp_path
    lokal(katalog(modul("ticket", version("0.2.0"), version("0.3.0-beta.2", stage="beta", tested_core="1.3.0"))))
    client = anmelden(False)
    item = eintraege(client)["ticket"]
    assert item["version"] == "0.2.0" and item["channel"] == "release" and not item["ownChannel"]
    set_module_channel("ticket", "beta")
    item = eintraege(client)["ticket"]
    assert item["version"] == "0.3.0-beta.2" and item["stage"] == "beta" and item["testedCore"] == "1.3.0"
    assert item["channel"] == "beta" and item["ownChannel"]
    assert catalog._vkey("0.3.0-beta.2") < catalog._vkey("0.3.0") and catalog._vkey("0.3.0-beta.2") > catalog._vkey("0.2.0")


def test_kaputte_stufe_im_katalog(anmelden, lokal):
    lokal(katalog(modul("ticket", version("0.3.0-gamma.1"))))
    with pytest.raises(catalog.CatalogError):
        catalog.load(refresh=True)



def test_kanal_eines_moduls_nur_admins(anmelden, settings, tmp_path, kunde):
    import json as _json

    client = anmelden(False)
    put = lambda key, body: client.put(f"/api/store/channel/{key}", data=_json.dumps(body), content_type="application/json")
    assert put("kunde", {"channel": "beta"}).status_code == 403


def test_kanal_eines_moduls_setzen_und_zuruecknehmen(anmelden, settings, tmp_path, kunde):
    import json as _json

    from core.backend.platform.update_state import module_channels

    client = anmelden(True)
    put = lambda key, body: client.put(f"/api/store/channel/{key}", data=_json.dumps(body), content_type="application/json")
    assert put("kunde", {"channel": "beta"}).json() == {"key": "kunde", "channel": "beta", "ownChannel": True}
    assert module_channels() == {"kunde": "beta"}
    assert put("kunde", {"channel": "gamma"}).status_code == 400
    assert put("gibtsnicht", {"channel": "beta"}).status_code == 404
    # Module der WebSuite haben keinen eigenen Kanal - sie kommen mit ihrem Update.
    assert put("crm", {"channel": "beta"}).status_code == 409
    assert put("kunde", {"channel": None}).json()["ownChannel"] is False and module_channels() == {}


def test_updates_finden_und_nacheinander_einspielen(anmelden, lokal, auftraege, settings, tmp_path, kunde):
    """„Alle aktualisieren“: das erste startet sofort, das zweite wartet, bis der Installer frei ist."""
    import dataclasses

    from core.backend.installer import jobs, kept
    from core.backend.registry.activation import ModuleSpec

    from modules.store.backend import updates

    zweit = ModuleSpec(name="zweit", version="0.1.0", requires_core=">=1.0,<2.0")
    settings.PRODUCT = dataclasses.replace(settings.PRODUCT, modules=(*settings.PRODUCT.modules, zweit))
    kept.remember(tmp_path, tmp_path / "kunde.zip", "zweit", "0.1.0", {"kind": "env", "source": "env"})
    lokal(katalog(modul("kunde", version("9.0.0", url="k.zip")), modul("zweit", version("9.0.0", url="z.zip")),
                  modul("crm", version("9.0.0", url="k.zip")), modul("neu")), {"k.zip": PAKET, "z.zip": PAKET})
    client = anmelden(True)
    gefunden = client.get("/api/store/updates").json()
    # crm steht im Katalog, ist aber eingebaut - es kommt mit dem Update der WebSuite.
    assert {u["key"] for u in gefunden["updates"]} == {"kunde", "zweit"} and gefunden["queue"] == []
    antwort = client.post("/api/store/updates", {"all": True}, content_type="application/json").json()
    assert len(auftraege) == 1 and len(antwort["queue"]) == 1 and antwort["busy"]
    assert updates.run_queue() == "wartet auf den laufenden Auftrag" and len(auftraege) == 1
    jobs.release(tmp_path)
    assert ": 9.0.0 gestartet" in updates.run_queue() and len(auftraege) == 2
    assert updates.state()["queue"] == [] and updates.interval() == 0


def test_updates_nur_fuer_admins(anmelden, lokal, auftraege, settings, tmp_path, kunde):
    lokal(katalog(modul("kunde", version("9.0.0", url="crm.zip"))), {"crm.zip": PAKET})
    client = anmelden(False)
    assert client.get("/api/store/updates").status_code == 403
    assert client.post("/api/store/updates", {"all": True}, content_type="application/json").status_code == 403
    assert auftraege == []


def test_nachts_einmal_einreihen(anmelden, lokal, auftraege, settings, tmp_path, monkeypatch, schluessel, kunde):
    import datetime as dt

    from django.utils import timezone

    from core.backend.platform import update_state as updates_api
    from modules.store.backend import updates

    schluessel(lokal(katalog(modul("kunde", version("9.0.0", url="crm.zip"))), {"crm.zip": PAKET}))
    monkeypatch.setattr(updates_api, "preferences", lambda: {"channel": "release", "auto": True})
    nacht = timezone.make_aware(dt.datetime(2026, 10, 23, 4, 30))
    monkeypatch.setattr(timezone, "localtime", lambda *a: nacht)
    assert updates.nightly() == "nachts eingereiht: kunde" and updates.state()["queue"] == ["kunde"]
    assert updates.nightly() == ""  # dieselbe Nacht: nicht noch einmal
    monkeypatch.setattr(timezone, "localtime", lambda *a: nacht.replace(hour=14))
    (tmp_path / "store-updates.json").write_text("{}")
    assert updates.nightly() == ""  # tagsueber nicht
    monkeypatch.setattr(updates_api, "preferences", lambda: {"channel": "release", "auto": False})
    monkeypatch.setattr(timezone, "localtime", lambda *a: nacht)
    assert updates.nightly() == ""  # ohne „automatisch“ nicht



@pytest.fixture
def schluessel(tmp_path, monkeypatch):
    """Ein Schluessel nur fuer den Test: vertraut (allowed_signers), signiert den Katalog daneben."""
    import shutil
    import subprocess

    from core.backend.platform import signatures

    if not shutil.which("ssh-keygen"):
        pytest.skip("ssh-keygen fehlt")
    key = tmp_path / "release"
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "test", "-f", str(key)], check=True)
    allowed = tmp_path / "allowed_signers"
    allowed.write_text(f'release@test namespaces="modulstack-katalog" {(tmp_path / "release.pub").read_text()}')
    monkeypatch.setattr(signatures, "TRUSTED", allowed)

    def signiere(datei, namespace="modulstack-katalog"):
        sig = datei.with_name(datei.name + ".sig")
        sig.unlink(missing_ok=True)
        subprocess.run(["ssh-keygen", "-q", "-Y", "sign", "-f", str(key), "-n", namespace, str(datei)], check=True,
                       capture_output=True)
        from django.core.cache import cache

        cache.clear()
        return datei

    return signiere


def test_signierter_katalog(anmelden, lokal, schluessel, monkeypatch):
    """Gueltig signiert gilt - veraendert, mit falschem Zweck oder ohne Signatur nicht."""
    from django.core.cache import cache

    datei = schluessel(lokal(katalog(modul("crm"))))
    client = anmelden(True)
    assert client.get("/api/store/catalog").json()["signed"] is True and catalog.signer() == "release@test"
    datei.write_text(datei.read_text().replace('"crm"', '"crm" ', 1))  # ein Zeichen anders
    cache.clear()
    assert catalog.signer() is None
    schluessel(datei, namespace="etwas-anderes")
    assert catalog.signer() is None
    datei.with_name(datei.name + ".sig").unlink()
    cache.clear()
    assert client.get("/api/store/catalog").json()["signed"] is False
    monkeypatch.setenv("MODULSTACK_STORE_REQUIRE_SIGNATURE", "1")
    cache.clear()
    with pytest.raises(catalog.CatalogError, match="signiert"):
        catalog.load(refresh=True)


def test_nachts_nichts_aus_unsigniertem_katalog(anmelden, lokal, auftraege, settings, tmp_path, monkeypatch, kunde):
    import datetime as dt

    from django.utils import timezone

    from core.backend.platform import update_state as updates_api
    from modules.store.backend import updates

    lokal(katalog(modul("kunde", version("9.0.0", url="crm.zip"))), {"crm.zip": PAKET})
    monkeypatch.setattr(updates_api, "preferences", lambda: {"channel": "release", "auto": True})
    monkeypatch.setattr(timezone, "localtime", lambda *a: timezone.make_aware(dt.datetime(2026, 10, 23, 4, 30)))
    assert updates.nightly().startswith("nachts nur aus einem signierten Katalog")
    assert updates.state()["queue"] == []
