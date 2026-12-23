def _create(db_client, auth_headers, name="Asha"):
    r = db_client.post("/api/v1/customers", json={"name": name}, headers=auth_headers)
    assert r.status_code == 201
    return r.json()


def test_deactivate_marks_customer_inactive(db_client, auth_headers):
    customer = _create(db_client, auth_headers)

    r = db_client.post(f"/api/v1/customers/{customer['id']}/deactivate", headers=auth_headers)

    assert r.status_code == 200
    assert r.json()["is_active"] is False
    listed = db_client.get("/api/v1/customers", headers=auth_headers).json()
    assert listed[0]["is_active"] is False  # saved, not just returned


def test_deactivate_unknown_customer_returns_404(db_client, auth_headers):
    r = db_client.post("/api/v1/customers/999999/deactivate", headers=auth_headers)
    assert r.status_code == 404


def test_deactivate_requires_login(db_client):
    r = db_client.post("/api/v1/customers/1/deactivate")
    assert r.status_code == 401
