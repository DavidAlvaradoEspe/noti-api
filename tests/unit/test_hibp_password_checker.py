import hashlib

import httpx
import pytest

from noti_api.infrastructure.security.hibp_password_checker import (
    HibpPasswordChecker,
    NoOpPasswordChecker,
)

TEST_HIBP_BASE_URL = "https://hibp.example.test/range"


@pytest.mark.asyncio
async def test_hibp_checker_uses_k_anonymity_and_detects_compromised_password() -> None:
    password = "correct-horse-battery-staple"
    digest = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
    prefix, suffix = digest[:5], digest[5:]
    captured_requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        body = (
            "00000000000000000000000000000000000:0\r\n"
            f"{suffix}:42\r\n"
            "FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF:3\r\n"
        )
        return httpx.Response(200, text=body)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        checker = HibpPasswordChecker(client=client, base_url=TEST_HIBP_BASE_URL)
        assert await checker.is_compromised(password) is True

    assert len(captured_requests) == 1
    request = captured_requests[0]
    assert str(request.url) == f"{TEST_HIBP_BASE_URL}/{prefix}"
    assert request.headers.get("Add-Padding") == "true"


@pytest.mark.asyncio
async def test_hibp_checker_ignores_zero_count_padding_entries() -> None:
    password = "unique-strong-passphrase-for-test"
    digest = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
    suffix = digest[5:]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=f"{suffix}:0\r\n")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        checker = HibpPasswordChecker(client=client, base_url=TEST_HIBP_BASE_URL)
        assert await checker.is_compromised(password) is False


@pytest.mark.asyncio
async def test_hibp_checker_returns_false_when_suffix_absent() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            text="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA:99\r\n",
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        checker = HibpPasswordChecker(client=client, base_url=TEST_HIBP_BASE_URL)
        assert await checker.is_compromised("another-strong-passphrase") is False


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "exception_or_status",
    [503, httpx.TimeoutException("timed out"), httpx.ConnectError("offline")],
)
async def test_hibp_checker_fails_open_on_http_errors(
    exception_or_status: int | Exception,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if isinstance(exception_or_status, Exception):
            raise exception_or_status
        return httpx.Response(exception_or_status)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        checker = HibpPasswordChecker(client=client, base_url=TEST_HIBP_BASE_URL)
        assert await checker.is_compromised("any-valid-passphrase") is False


@pytest.mark.asyncio
async def test_noop_password_checker_always_returns_false() -> None:
    checker = NoOpPasswordChecker()
    assert await checker.is_compromised("any-password") is False
