def make_notification_payload(
    *, destinations: list[str] | None = None
) -> dict[str, str | list[str]]:
    return {
        "title": "Test alert",
        "content": "This is a test message.",
        "channel": "EMAIL",
        "destinations": (
            ["recipient@example.com"] if destinations is None else list(destinations)
        ),
    }
