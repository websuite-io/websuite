"""404 ausserhalb der API-Routen: JSON fuer Programme, sonst eine kleine Seite - nie Djangos „Not Found“."""


def test_api_bekommt_json(client, db):
    response = client.get("/api/gibt-es-nicht")
    assert response.status_code == 404
    assert response["Content-Type"].startswith("application/json")
    assert response.json() == {"detail": "Nicht gefunden"}


def test_seite_in_der_sprache_des_fragenden(client, db):
    response = client.get("/docs-gibt-es-nicht/", HTTP_ACCEPT_LANGUAGE="de")
    body = response.content.decode()
    assert response.status_code == 404 and response["Content-Type"].startswith("text/html")
    assert "Nicht gefunden" in body and 'href="/"' in body and "Not Found" not in body

    english = client.get("/docs-gibt-es-nicht/", HTTP_ACCEPT_LANGUAGE="en").content.decode()
    assert '<html lang="en">' in english and "Not found" in english


def test_der_pfad_wird_nicht_zurueckgegeben(client, db):
    body = client.get("/<script>alert(1)</script>").content.decode()
    assert "<script>" not in body
