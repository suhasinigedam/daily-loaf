"""The same tests run against both backends: search must behave the same on AWS (Postgres)
and locally (Elasticsearch)."""

from tests.factories import make_customer, product_id

URL = "/api/v1/search"


def order(client, session, customer, day, items, notes=None):
    r = client.post(
        "/api/v1/orders",
        json={
            "customer_id": customer.id,
            "delivery_date": day,
            "notes": notes,
            "items": [
                {"product_id": product_id(session, code), "quantity": qty}
                for code, qty in items.items()
            ],
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


def seed(client, session):
    asha = make_customer(session, name="Asha Patil")
    ravi = make_customer(session, name="Ravi Kumar")
    for c in (asha, ravi):
        # Through the API, so the change is sent to the index like in real use.
        client.patch(f"/api/v1/customers/{c.id}", json={"notes": "Weekend regular"})
    o1 = order(client, session, asha, "2026-11-05", {"MINI_PAV": 20})
    order(client, session, asha, "2026-10-20", {"MINI_PAV": 10, "ROTI": 5})
    order(client, session, ravi, "2026-11-06", {"BROWNIE": 4})
    return asha, ravi, o1


def test_finds_customer_and_their_orders(search_client, session):
    seed(search_client, session)
    r = search_client.get(f"{URL}?q=asha").json()
    assert r["facets"]["kind"] == {"customer": 1, "order": 2}
    assert {h["title"] for h in r["hits"] if h["kind"] == "customer"} == {"Asha Patil"}


def test_finds_orders_by_product(search_client, session):
    seed(search_client, session)
    r = search_client.get(f"{URL}?q=brownie&kind=order").json()
    assert [h["subtitle"] for h in r["hits"]] == ["4× Brownie"]
    hit = r["hits"][0]
    assert hit["title"].startswith("Order #") and hit["title"].endswith(" · Ravi Kumar")
    assert (hit["delivery_date"], hit["status"], hit["total_cents"]) == (
        "2026-11-06",
        "pending",
        400,
    )


def test_filters_and_product_totals(search_client, session):
    seed(search_client, session)
    r = search_client.get(f"{URL}?q=asha&kind=order&month=2026-11").json()
    assert r["total"] == 1
    r = search_client.get(f"{URL}?kind=order").json()
    assert [(p["product_code"], p["quantity"]) for p in r["product_totals"]] == [
        ("MINI_PAV", 30),
        ("BROWNIE", 4),
        ("ROTI", 5),
    ]
    assert r["facets"]["month"] == {"2026-11": 2, "2026-10": 1}


def test_anonymised_customer_not_findable(search_client, session):
    asha, *_ = seed(search_client, session)
    search_client.post(f"/api/v1/customers/{asha.id}/anonymise")
    assert search_client.get(f"{URL}?q=asha").json()["total"] == 0


def test_status_change_is_searchable(search_client, session):
    _, _, o1 = seed(search_client, session)
    search_client.post(f"/api/v1/orders/{o1['id']}/status", json={"status": "confirmed"})
    r = search_client.get(f"{URL}?status=confirmed").json()
    assert r["total"] == 1
    assert r["facets"]["status"] == {"confirmed": 1}


def test_bad_params(search_client):
    assert search_client.get(f"{URL}?month=2026-13").json()["error"]["field"] == "month"
    assert search_client.get(f"{URL}?limit=500").status_code == 422
    assert search_client.get(f"{URL}?kind=payment").status_code == 422


# --- more cases, same contract ---


def test_rename_updates_the_orders_too(search_client, session):
    asha, *_ = seed(search_client, session)
    search_client.patch(f"/api/v1/customers/{asha.id}", json={"name": "Asha Deshmukh"})
    r = search_client.get(f"{URL}?q=deshmukh&kind=order").json()
    assert r["total"] == 2
    assert all(h["title"].endswith(" · Asha Deshmukh") for h in r["hits"])


def test_edited_order_is_found_by_its_new_product(search_client, session):
    _, _, o1 = seed(search_client, session)
    body = {
        "customer_id": o1["customer_id"],
        "delivery_date": o1["delivery_date"],
        "items": [{"product_id": product_id(session, "NORMAL_PAV"), "quantity": 3}],
    }
    assert search_client.put(f"/api/v1/orders/{o1['id']}", json=body).status_code == 200
    r = search_client.get(f"{URL}?q=normal&kind=order").json()
    assert [h["id"] for h in r["hits"]] == [o1["id"]]
    assert r["hits"][0]["subtitle"] == "3× Normal pav"


def test_order_notes_are_searchable(search_client, session):
    c = make_customer(session, name="Meera")
    order(search_client, session, c, "2026-11-07", {"ROTI": 2}, notes="Leave at the gate")
    r = search_client.get(f"{URL}?q=gate").json()
    assert [h["kind"] for h in r["hits"]] == ["order"]


def test_customers_only_and_limit(search_client, session):
    seed(search_client, session)
    r = search_client.get(f"{URL}?q=weekend&kind=customer&limit=1").json()
    assert r["total"] == 2  # both customers match...
    assert len(r["hits"]) == 1  # ...but only one is returned
    assert r["product_totals"] == []
    assert r["facets"]["kind"] == {"customer": 2}


def test_wildcards_are_plain_text(search_client, session):
    seed(search_client, session)
    assert search_client.get(f"{URL}?q=%25").json()["total"] == 0  # "%"
    assert search_client.get(f"{URL}?q=_").json()["total"] == 0


def test_nothing_found(search_client, session):
    seed(search_client, session)
    r = search_client.get(f"{URL}?q=zzzz").json()
    assert r == {
        "total": 0,
        "hits": [],
        "facets": {"kind": {}, "status": {}, "month": {}},
        "product_totals": [],
    }


def test_login_required(db_client):
    assert db_client.get(URL).status_code == 401
    assert db_client.post(f"{URL}/reindex").status_code == 401
