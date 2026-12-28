from datetime import UTC, datetime

from tests.factories import make_customer

URL = "/api/v1/customers"


def test_create_and_get(client):
    r = client.post(
        URL,
        json={
            "name": "Asha Patil",
            "phone": "+49 151 1234567",
            "address": "Hauptstr. 5, 60311 Frankfurt",
        },
    )
    assert r.status_code == 201
    body = r.json()
    assert body["is_active"] is True
    assert body["created_by"] == "admin@example.com"
    assert body["anonymised_at"] is None
    assert client.get(f"{URL}/{body['id']}").json()["name"] == "Asha Patil"


def test_name_is_trimmed(client):
    assert client.post(URL, json={"name": "  Asha  "}).json()["name"] == "Asha"


def test_name_required(client):
    r = client.post(URL, json={"name": "  "})
    assert r.status_code == 422
    assert r.json()["error"]["field"] == "name"


def test_search_and_inactive_filter(client, session):
    make_customer(session, name="Asha Patil")
    make_customer(session, name="Ravi Kumar", is_active=False)

    found = client.get(URL, params={"q": "ash"}).json()
    assert [c["name"] for c in found["items"]] == ["Asha Patil"]

    default = client.get(URL).json()
    assert [c["name"] for c in default["items"]] == ["Asha Patil"]
    assert default["total"] == 1

    everyone = client.get(URL, params={"include_inactive": "true"}).json()
    assert [c["name"] for c in everyone["items"]] == ["Asha Patil", "Ravi Kumar"]


def test_search_matches_phone(client, session):
    make_customer(session, name="Asha")
    client.post(URL, json={"name": "Meera", "phone": "+49 170 5550000"})
    names = [c["name"] for c in client.get(URL, params={"q": "5550"}).json()["items"]]
    assert names == ["Meera"]


def test_percent_in_search_is_a_plain_character(client, session):
    make_customer(session, name="Asha")
    make_customer(session, name="Cafe 50% off")
    names = [c["name"] for c in client.get(URL, params={"q": "%"}).json()["items"]]
    assert names == ["Cafe 50% off"]


def test_paging(client, session):
    for name in ["C", "A", "B"]:
        make_customer(session, name=name)
    page = client.get(URL, params={"limit": 2, "offset": 1}).json()
    assert [c["name"] for c in page["items"]] == ["B", "C"]
    assert page["total"] == 3


def test_limit_has_a_maximum(client):
    r = client.get(URL, params={"limit": 201})
    assert r.status_code == 422
    assert r.json()["error"]["field"] == "limit"


def test_unknown_customer_404(client):
    r = client.get(f"{URL}/999999")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_FOUND"


def test_patch_changes_only_sent_fields(client):
    c = client.post(URL, json={"name": "Asha", "phone": "123", "notes": "Ring twice"}).json()

    r = client.patch(f"{URL}/{c['id']}", json={"phone": None, "address": "Neue Str. 1"})

    body = r.json()
    assert r.status_code == 200
    assert body["phone"] is None  # sent as null: cleared
    assert body["address"] == "Neue Str. 1"
    assert body["notes"] == "Ring twice"  # not sent: unchanged
    assert body["name"] == "Asha"


def test_patch_refuses_null_name(client, session):
    c = make_customer(session)
    r = client.patch(f"{URL}/{c.id}", json={"name": None})
    assert r.status_code == 422
    assert r.json()["error"]["field"] == "name"


def test_deactivate_and_activate(client, session):
    c = make_customer(session)

    r = client.post(f"{URL}/{c.id}/deactivate")
    assert r.status_code == 200 and r.json()["is_active"] is False

    r = client.post(f"{URL}/{c.id}/activate")
    assert r.status_code == 200 and r.json()["is_active"] is True


def test_deactivate_unknown_customer_returns_404(client):
    assert client.post(f"{URL}/999999/deactivate").status_code == 404


def test_deactivate_requires_login(db_client):
    assert db_client.post(f"{URL}/1/deactivate").status_code == 401


def test_anonymise(client, session):
    c = make_customer(session, name="Ravi")
    before = datetime.now(UTC)
    body = client.post(f"{URL}/{c.id}/anonymise").json()

    assert body["name"] == f"Anonymised customer #{c.id}"
    assert body["phone"] is None and body["address"] is None and body["notes"] is None
    assert body["is_active"] is False
    assert datetime.fromisoformat(body["anonymised_at"]) >= before.replace(microsecond=0)

    r = client.patch(f"{URL}/{c.id}", json={"name": "x"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "CUSTOMER_INACTIVE"


def test_anonymised_customer_cannot_be_activated(client, session):
    c = make_customer(session)
    client.post(f"{URL}/{c.id}/anonymise")
    r = client.post(f"{URL}/{c.id}/activate")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "CUSTOMER_INACTIVE"


def test_anonymise_twice_keeps_first_date(client, session):
    c = make_customer(session)
    first = client.post(f"{URL}/{c.id}/anonymise").json()
    second = client.post(f"{URL}/{c.id}/anonymise").json()
    assert second["anonymised_at"] == first["anonymised_at"]
