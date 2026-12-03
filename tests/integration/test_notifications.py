import pytest
from httpx import AsyncClient

from tests.factories.notifications import make_notification_payload
from tests.factories.users import make_registration_payload
from tests.fixtures.users import RegisterAndLogin


@pytest.mark.asyncio
async def test_deleted_notification_disappears_from_list(
    api_client: AsyncClient,
    register_and_login: RegisterAndLogin,
) -> None:
    owner = await register_and_login(make_registration_payload())
    payload = make_notification_payload()

    created = await api_client.post(
        "/v1/notifications", headers=owner.headers, json=payload
    )
    assert created.status_code == 201
    notification_id = created.json()["id"]

    listed = await api_client.get("/v1/notifications", headers=owner.headers)
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()["items"]] == [notification_id]

    deleted = await api_client.delete(
        f"/v1/notifications/{notification_id}", headers=owner.headers
    )
    assert deleted.status_code == 204

    after_delete = await api_client.get("/v1/notifications", headers=owner.headers)
    assert after_delete.status_code == 200
    assert after_delete.json()["items"] == []
    assert after_delete.json()["total"] == 0


@pytest.mark.asyncio
async def test_other_user_cannot_update_notification(
    api_client: AsyncClient,
    register_and_login: RegisterAndLogin,
) -> None:
    owner = await register_and_login(make_registration_payload())
    other_user = await register_and_login(
        make_registration_payload(
            username="otra_cuenta",
            email="otra@example.com",
            phone_number="+593999000222",
        )
    )
    payload = make_notification_payload()
    created = await api_client.post(
        "/v1/notifications", headers=owner.headers, json=payload
    )
    assert created.status_code == 201
    notification_id = created.json()["id"]

    updated = await api_client.patch(
        f"/v1/notifications/{notification_id}",
        headers=other_user.headers,
        json={"title": "Cambio sin permiso"},
    )

    assert updated.status_code == 404
    listed = await api_client.get("/v1/notifications", headers=owner.headers)
    assert listed.status_code == 200
    items = listed.json()["items"]
    assert [(item["id"], item["title"]) for item in items] == [
        (notification_id, payload["title"])
    ]


@pytest.mark.asyncio
async def test_delivery_continues_after_failure_and_persists_both_statuses(
    api_client: AsyncClient,
    register_and_login: RegisterAndLogin,
    fail_first_email_delivery: list[str],
) -> None:
    owner = await register_and_login(make_registration_payload())
    destinations = ["uno@example.com", "dos@example.com"]
    payload = make_notification_payload(destinations=destinations)

    created = await api_client.post(
        "/v1/notifications", headers=owner.headers, json=payload
    )

    assert created.status_code == 201
    assert sorted(fail_first_email_delivery) == sorted(destinations)
    failed_destination, sent_destination = fail_first_email_delivery

    listed = await api_client.get("/v1/notifications", headers=owner.headers)
    assert listed.status_code == 200
    items = listed.json()["items"]
    assert [item["id"] for item in items] == [created.json()["id"]]
    assert {
        delivery["destination"]: delivery["delivery_status"]
        for delivery in items[0]["deliveries"]
    } == {failed_destination: "FAILED", sent_destination: "SENT"}


@pytest.mark.asyncio
async def test_notification_persists_max_content_and_long_destination(
    api_client: AsyncClient,
    register_and_login: RegisterAndLogin,
) -> None:
    owner = await register_and_login(make_registration_payload())
    long_content = "x" * 1000
    long_destination = f"fcm-token-{'a' * 250}"
    payload = {
        **make_notification_payload(destinations=[long_destination]),
        "content": long_content,
        "channel": "PUSH",
    }

    created = await api_client.post(
        "/v1/notifications", headers=owner.headers, json=payload
    )

    assert created.status_code == 201
    body = created.json()
    assert body["content"] == long_content
    assert [d["destination"] for d in body["deliveries"]] == [long_destination]
