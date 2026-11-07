"""
Die Anordnung des Dashboards prueft der Server - fuer jeden Weg gleich (`state.py`).

Ein Import, das Bearbeiten als Text und die Seite speichern ueber `/api/settings`; daneben steht
`/api/db/module_settings`. Beide muessen dieselbe Regel treffen.
"""

import json

import pytest
from django.contrib.auth import get_user_model

from modules.dashboard.backend.state import MAX_PAGES, check_state
from core.backend.database.errors import DataRuleError


def state(**board):
    widgets = board.pop("widgets", [{"id": "w-1", "type": "dashboard.clock", "w": 3, "h": 2}])
    return {"version": 1, "active": "b-1", "boards": [{"id": "b-1", "name": "Start", "widgets": widgets, **board}]}


@pytest.fixture
def signed_in(client, db):
    user = get_user_model().objects.create_user("dustin", password="geheim123")
    assert client.login(username="dustin", password="geheim123")
    return user


def save(client, values):
    return client.post("/api/settings", data=json.dumps({"modules": {"dashboard": values}}), content_type="application/json")


def test_eine_gewoehnliche_anordnung_geht_durch(client, signed_in):
    from core.backend.platform.models import ModuleSettings

    values = state(widgets=[
        {"id": "w-1", "type": "dashboard.link", "w": 3, "h": 2, "config": {"url": "https://example.org", "title": "Beispiel"}},
        {"id": "w-2", "type": "dashboard.tasks", "w": 6, "h": 3,
         "config": {"tasks": [{"id": "t1", "text": "Abhaken", "done": False}]}},
    ])
    assert save(client, values).status_code == 200
    assert ModuleSettings.objects.get(user=signed_in, module="dashboard").values == values


@pytest.mark.parametrize("values", [
    state(widgets=[{"id": "w-1", "type": "dashboard.link", "w": 3, "h": 2, "config": {"url": "javascript:alert(1)"}}]),
    state(widgets=[{"id": "w-1", "type": "dashboard.link", "w": 3, "h": 2, "config": {"links": [{"url": " data:text/html,x"}]}}]),
    state(widgets=[{"id": "w-1", "type": "<script>", "w": 3, "h": 2}]),
    state(widgets=[{"id": "w-1", "type": "dashboard.clock", "w": 99, "h": 2}]),
    state(widgets=[{"id": "w-1", "type": "dashboard.clock", "w": 3, "h": 2, "config": {"text": "x" * 5000}}]),
    state(widgets=[{"id": f"w-{i}", "type": "dashboard.clock", "w": 3, "h": 2} for i in range(61)]),
    state(name="n" * 200),
    {"version": 2, "boards": []},
    {"boards": [], "skript": "<b>"},
])
def test_ungueltiges_wird_abgelehnt_ueber_settings(client, signed_in, values):
    from core.backend.platform.models import ModuleSettings

    response = save(client, values)
    assert response.status_code == 400, response.content
    assert "detail" in response.json()
    assert not ModuleSettings.objects.filter(user=signed_in, module="dashboard").exists()


def test_derselbe_weg_ueber_api_db(client, signed_in):
    """Der zweite Weg zur selben Zeile prueft gleich - „jeder Weg prueft gleich“."""
    from core.backend.platform.models import ModuleSettings

    bad = state(widgets=[{"id": "w-1", "type": "dashboard.link", "w": 3, "h": 2, "config": {"url": "javascript:x"}}])
    response = client.post(
        "/api/db/module_settings",
        data=json.dumps({"module": "dashboard", "values": bad}),
        content_type="application/json",
    )
    assert response.status_code == 400, response.content
    assert not ModuleSettings.objects.filter(user=signed_in, module="dashboard").exists()


def test_zu_gross_und_zu_viele_seiten():
    big = state(widgets=[
        {"id": f"w-{i}", "type": "dashboard.clock", "w": 3, "h": 2, "config": {"t": ["x" * 1999] * 3}} for i in range(50)
    ])
    with pytest.raises(DataRuleError):
        check_state(big)
    many = {"version": 1, "boards": [{"id": f"b-{i}", "name": "S", "widgets": []} for i in range(MAX_PAGES + 1)]}
    with pytest.raises(DataRuleError):
        check_state(many)


def test_andere_module_bleiben_unberuehrt(client, signed_in):
    """Die Pruefung gilt nur der Zeile des Dashboards."""
    response = client.post(
        "/api/settings",
        data=json.dumps({"modules": {"scripts": {"link": "javascript:egal"}}}),
        content_type="application/json",
    )
    assert response.status_code == 200


def test_kennung_und_typ_ohne_zeilenende():
    """`$` liesse ein Zeilenende am Schluss durch - die ganze Kennung muss passen."""
    with pytest.raises(DataRuleError):
        check_state(state(widgets=[{"id": "w-1\n", "type": "dashboard.clock", "w": 3, "h": 2}]))
    with pytest.raises(DataRuleError):
        check_state(state(widgets=[{"id": "w-1", "type": "dashboard.clock\n", "w": 3, "h": 2}]))
    with pytest.raises(DataRuleError):
        check_state({"version": 1, "boards": [{"id": "b-1\n", "name": "S", "widgets": []}]})
