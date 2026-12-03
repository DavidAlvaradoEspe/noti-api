import asyncio

import pytest
from httpx import AsyncClient

from config import Settings
from tests.factories.notifications import make_notification_payload
from tests.factories.users import make_registration_payload
from tests.fakes.channels import FakeEmailChannel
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


@pytest.mark.asyncio
async def test_email_destinations_are_normalized_and_deduplicated(
    api_client: AsyncClient,
    register_and_login: RegisterAndLogin,
    fake_email_channel: FakeEmailChannel,
) -> None:
    owner = await register_and_login(make_registration_payload())
    payload = make_notification_payload(
        destinations=[
            "  User@Example.com ",
            "user@example.com",
            "OTHER@example.com",
            "other@example.com",
        ]
    )

    created = await api_client.post(
        "/v1/notifications", headers=owner.headers, json=payload
    )

    assert created.status_code == 201
    assert [d["destination"] for d in created.json()["deliveries"]] == [
        "user@example.com",
        "other@example.com",
    ]
    assert fake_email_channel.attempted_destinations == [
        "user@example.com",
        "other@example.com",
    ]


@pytest.mark.asyncio
async def test_email_daily_quota_per_user_counts_recipients_and_ignores_soft_deletes(
    api_client: AsyncClient,
    register_and_login: RegisterAndLogin,
    test_settings: Settings,
    fake_email_channel: FakeEmailChannel,
) -> None:
    test_settings.email_daily_limit_per_user = 3
    test_settings.email_daily_global_limit = 10
    owner = await register_and_login(make_registration_payload())

    # 2 unique recipients -> 2/3 used
    first = await api_client.post(
        "/v1/notifications",
        headers=owner.headers,
        json=make_notification_payload(
            destinations=["a@example.com", "b@example.com", "A@example.com"]
        ),
    )
    assert first.status_code == 201
    assert len(fake_email_channel.sent_messages) == 2

    # 2 more requested -> 2 + 2 = 4 > 3 -> rejected before touching SES
    exceeded = await api_client.post(
        "/v1/notifications",
        headers=owner.headers,
        json=make_notification_payload(destinations=["c@example.com", "d@example.com"]),
    )
    assert exceeded.status_code == 429
    assert int(exceeded.headers["Retry-After"]) >= 1
    assert "per user" in exceeded.json()["detail"].lower()
    assert len(fake_email_channel.sent_messages) == 2

    # 1 more requested -> 2 + 1 = 3 <= 3 -> allowed
    third = await api_client.post(
        "/v1/notifications",
        headers=owner.headers,
        json=make_notification_payload(destinations=["c@example.com"]),
    )
    assert third.status_code == 201
    assert len(fake_email_channel.sent_messages) == 3

    # Soft-deleting previous notifications does NOT restore daily quota
    deleted = await api_client.delete(
        f"/v1/notifications/{first.json()['id']}", headers=owner.headers
    )
    assert deleted.status_code == 204

    after_delete = await api_client.post(
        "/v1/notifications",
        headers=owner.headers,
        json=make_notification_payload(destinations=["d@example.com"]),
    )
    assert after_delete.status_code == 429
    assert len(fake_email_channel.sent_messages) == 3

    # Non-email channels remain unaffected
    sms = await api_client.post(
        "/v1/notifications",
        headers=owner.headers,
        json={
            **make_notification_payload(destinations=["+593999000111"]),
            "channel": "SMS",
        },
    )
    assert sms.status_code == 201


@pytest.mark.asyncio
async def test_email_daily_global_quota_applies_across_multiple_users(
    api_client: AsyncClient,
    register_and_login: RegisterAndLogin,
    test_settings: Settings,
    fake_email_channel: FakeEmailChannel,
) -> None:
    test_settings.email_daily_limit_per_user = 2
    test_settings.email_daily_global_limit = 3

    user_a = await register_and_login(make_registration_payload())
    user_b = await register_and_login(
        make_registration_payload(
            username="usuario_b",
            email="usuario_b@example.com",
            phone_number="+593999000333",
        )
    )

    resp_a = await api_client.post(
        "/v1/notifications",
        headers=user_a.headers,
        json=make_notification_payload(
            destinations=["a1@example.com", "a2@example.com"]
        ),
    )
    assert resp_a.status_code == 201

    resp_b_ok = await api_client.post(
        "/v1/notifications",
        headers=user_b.headers,
        json=make_notification_payload(destinations=["b1@example.com"]),
    )
    assert resp_b_ok.status_code == 201

    # User B has 1/2 personal quota left, but global quota is 3/3
    resp_b_blocked = await api_client.post(
        "/v1/notifications",
        headers=user_b.headers,
        json=make_notification_payload(destinations=["b2@example.com"]),
    )
    assert resp_b_blocked.status_code == 429
    assert int(resp_b_blocked.headers["Retry-After"]) >= 1
    assert "global" in resp_b_blocked.json()["detail"].lower()
    assert len(fake_email_channel.sent_messages) == 3


@pytest.mark.asyncio
async def test_concurrent_email_requests_never_exceed_user_or_global_quotas(
    api_client: AsyncClient,
    register_and_login: RegisterAndLogin,
    test_settings: Settings,
    fake_email_channel: FakeEmailChannel,
) -> None:
    test_settings.email_daily_limit_per_user = 3
    test_settings.email_daily_global_limit = 5

    user_a = await register_and_login(make_registration_payload())
    user_b = await register_and_login(
        make_registration_payload(
            username="concurrent_b",
            email="concurrent_b@example.com",
            phone_number="+593999000444",
        )
    )

    async def send_one(headers: dict[str, str], idx: int):
        return await api_client.post(
            "/v1/notifications",
            headers=headers,
            json=make_notification_payload(destinations=[f"rcpt{idx}@example.com"]),
        )

    # 10 concurrent requests (5 from user_a + 5 from user_b) competing for global=5, per_user=3
    tasks = [send_one(user_a.headers, i) for i in range(5)] + [
        send_one(user_b.headers, i + 5) for i in range(5)
    ]
    responses = await asyncio.gather(*tasks)

    user_a_ok = sum(1 for r in responses[:5] if r.status_code == 201)
    user_b_ok = sum(1 for r in responses[5:] if r.status_code == 201)
    rejected = sum(1 for r in responses if r.status_code == 429)

    assert user_a_ok <= 3
    assert user_b_ok <= 3
    assert user_a_ok + user_b_ok == 5
    assert rejected == 5
    assert len(fake_email_channel.sent_messages) == 5
