from __future__ import annotations


def create_application(client, payload, user="user-a"):
    return client.post("/applications", json=payload, headers={"x-test-user": user})


def test_health_endpoint(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "trampofacil-api"}


def test_create_and_list_application_for_owner(client, application_payload):
    created = create_application(client, application_payload)

    assert created.status_code == 201
    assert created.json()["company"] == application_payload["company"]
    assert created.json()["status"] == "applied"

    listed = client.get("/applications", headers={"x-test-user": "user-a"})
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["id"] == created.json()["id"]


def test_user_only_sees_own_applications(client, application_payload):
    create_application(client, application_payload, user="user-a")
    create_application(client, {**application_payload, "company": "Outra Empresa"}, user="user-b")

    response = client.get("/applications", headers={"x-test-user": "user-a"})

    assert response.status_code == 200
    assert [item["company"] for item in response.json()] == ["Empresa de Teste"]


def test_list_can_filter_by_status(client, application_payload):
    create_application(client, application_payload)
    create_application(client, {**application_payload, "status": "interview"})

    response = client.get("/applications?status=interview", headers={"x-test-user": "user-a"})

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["status"] == "interview"


def test_create_rejects_invalid_fields(client, application_payload):
    blank_company = client.post(
        "/applications", json={**application_payload, "company": "   "}, headers={"x-test-user": "user-a"}
    )
    invalid_link = client.post(
        "/applications", json={**application_payload, "link": "javascript:alert(1)"}, headers={"x-test-user": "user-a"}
    )
    invalid_status = client.post(
        "/applications", json={**application_payload, "status": "maybe"}, headers={"x-test-user": "user-a"}
    )

    assert blank_company.status_code == 422
    assert invalid_link.status_code == 422
    assert invalid_status.status_code == 422


def test_update_status_for_owner(client, application_payload):
    created = create_application(client, application_payload)

    response = client.patch(
        f"/applications/{created.json()['id']}",
        json={"status": "interview"},
        headers={"x-test-user": "user-a"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "interview"


def test_user_cannot_update_another_users_application(client, application_payload):
    created = create_application(client, application_payload, user="user-a")

    response = client.patch(
        f"/applications/{created.json()['id']}",
        json={"status": "interview"},
        headers={"x-test-user": "user-b"},
    )

    assert response.status_code == 404


def test_delete_for_owner_and_hide_other_users_record(client, application_payload):
    created = create_application(client, application_payload)
    application_id = created.json()["id"]

    forbidden = client.delete(f"/applications/{application_id}", headers={"x-test-user": "user-b"})
    deleted = client.delete(f"/applications/{application_id}", headers={"x-test-user": "user-a"})
    missing = client.delete(f"/applications/{application_id}", headers={"x-test-user": "user-a"})

    assert forbidden.status_code == 404
    assert deleted.status_code == 204
    assert missing.status_code == 404


def test_unknown_application_returns_404(client):
    response = client.patch(
        "/applications/9999", json={"status": "offer"}, headers={"x-test-user": "user-a"}
    )

    assert response.status_code == 404
