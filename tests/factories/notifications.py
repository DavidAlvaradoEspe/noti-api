def make_notification_payload(
    *, destinations: list[str] | None = None
) -> dict[str, str | list[str]]:
    return {
        "title": "Aviso de prueba",
        "content": "Este es un mensaje de prueba.",
        "channel": "EMAIL",
        "destinations": (
            ["destino@example.com"] if destinations is None else list(destinations)
        ),
    }
