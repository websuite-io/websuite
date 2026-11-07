"""Einstellungen am Konto und je Modul - die Zeilen, die der Plattform gehoeren."""

import json

import pytest
from django.contrib.auth import get_user_model


@pytest.fixture
def users(db):
    User = get_user_model()
    mine = User.objects.create_user("dustin", password="geheim123")
    theirs = User.objects.create_user("fremd", password="geheim123")
    return mine, theirs


@pytest.fixture
def signed_in(client, users):
    mine, _ = users
    assert client.login(username="dustin", password="geheim123")
    return mine


# --- Die Konto-Spalten der Einstellungen -----------------------------------
#
# Helligkeit und Akzentfarbe haengen am Konto und gehoeren der Plattform. Was ein
# Modul einstellt, liegt in `core.ModuleSettings` unter seiner Kennung - hier
# steht `scripts` nur als Name, kein Modell des Moduls wird gebraucht.
#
# Die Trennung ist der Punkt: ein Modul kann die Einstellungen eines anderen gar
# nicht erreichen, weil es eine eigene Zeile hat statt eines Schluessels in einem
# gemeinsamen JSON.


def test_the_platform_settings_round_trip(client, signed_in):
    from core.backend.platform.models import UserSettings

    UserSettings.objects.create(user=signed_in)

    patch = {
        "brightness": "dark",
        "accent": "violett",
        "theme": {"base": {"radius": "1rem"}},
        # Ein Zeitstempel als Zeichenkette - so schickt ihn der Browser.
        "theme_saved_at": "2026-10-03T09:00:00+00:00",
    }

    response = client.patch(
        "/api/db/user_settings",
        data=json.dumps(patch),
        content_type="application/json",
    )

    assert response.status_code == 200, response.content

    row = UserSettings.objects.get(user=signed_in)
    assert row.brightness == "dark"
    assert row.accent == "violett"
    assert row.theme == {"base": {"radius": "1rem"}}
    # `null` heisst nie gesichert; ab hier steht ein Zeitpunkt da.
    assert row.theme_saved_at is not None

    # Und was zurückkommt, ist dasselbe - die Seite liest es beim nächsten Mal.
    body = client.get("/api/db/user_settings").json()[0]
    assert body["brightness"] == "dark"
    assert body["accent"] == "violett"
    assert body["theme_saved_at"].startswith("2026-10-03")


def test_user_settings_carries_no_module_columns_any_more(client, signed_in):
    from core.backend.platform.models import UserSettings

    UserSettings.objects.create(user=signed_in)

    body = client.get("/api/db/user_settings").json()[0]

    # Die sechs fachlichen Spalten sind weg - und `spelling_penalty`, das nie
    # einen Leser hatte, erst recht.
    for weg in ("spelling_penalty", "wrong_word_penalty", "success_reward",
                "speech_engine", "whisper_model"):
        assert weg not in body


def test_a_module_writes_its_own_settings(client, signed_in):
    from core.backend.platform.models import ModuleSettings

    row = {
        "user_id": str(signed_in.pk),
        "module": "scripts",
        "values": {"success_reward": 2.0, "whisper_model": "onnx-community/whisper-small"},
    }

    response = client.post(
        "/api/db/module_settings", data=json.dumps(row), content_type="application/json"
    )

    assert response.status_code == 200, response.content
    gespeichert = ModuleSettings.objects.get(user=signed_in, module="scripts")
    assert gespeichert.values["success_reward"] == 2.0

    # Und der Browser findet sie ueber den gewoehnlichen Filter wieder - ohne
    # einen Sonderweg im Dialekt.
    body = client.get("/api/db/module_settings?module=eq.scripts").json()
    assert len(body) == 1
    assert body[0]["values"]["whisper_model"] == "onnx-community/whisper-small"


def test_one_module_cannot_overwrite_another(client, signed_in):
    """
    Der Grund fuer eine Zeile je Modul statt eines gemeinsamen JSON-Feldes.

    Mit einem Blob muesste jeder Schreiber den ganzen Blob mitsenden - und wer
    das vergisst, loescht die Eintraege der anderen, ohne dass irgendetwas
    danach aussieht.
    """
    from core.backend.platform.models import ModuleSettings

    ModuleSettings.objects.create(
        user=signed_in, module="crm", values={"seitengroesse": 50}
    )

    client.post(
        "/api/db/module_settings",
        data=json.dumps({"module": "scripts", "values": {"success_reward": 2.0}}),
        content_type="application/json",
    )

    # Das fremde Modul steht unberuehrt da.
    assert ModuleSettings.objects.get(user=signed_in, module="crm").values == {
        "seitengroesse": 50
    }


def test_module_settings_stay_inside_the_account(client, signed_in, users):
    """Dieselbe Eigentumsregel wie ueberall - sie gilt auch fuer Einstellungen."""
    from core.backend.platform.models import ModuleSettings

    _, fremd = users
    ModuleSettings.objects.create(user=fremd, module="scripts", values={"geheim": 1})

    body = client.get("/api/db/module_settings").json()

    assert body == []


def test_a_default_row_can_be_created(client, signed_in):
    """Die Einstellungsseite legt die Zeile beim ersten Besuch gleich an."""
    row = {
        "user_id": str(signed_in.pk),
        "brightness": "system",
        "accent": "orange",
        "theme": {},
    }

    response = client.post(
        "/api/db/user_settings", data=json.dumps(row), content_type="application/json"
    )

    assert response.status_code == 200, response.content


def test_die_sprache_haengt_am_konto(client, signed_in):
    """Leer heisst Browser; nur bekannte Sprachen, sonst bliebe die Oberflaeche ohne Texte."""
    assert client.get("/api/settings").json()["platform"]["language"] == ""

    def save(language):
        return client.post(
            "/api/settings",
            data=json.dumps({"platform": {"language": language}}),
            content_type="application/json",
        )

    assert save("en").status_code == 200
    assert client.get("/api/settings").json()["platform"]["language"] == "en"
    assert save("fr").status_code == 400
    assert client.get("/api/settings").json()["platform"]["language"] == "en"
