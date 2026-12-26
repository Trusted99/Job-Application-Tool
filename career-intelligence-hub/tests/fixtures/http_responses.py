from collections.abc import Iterable

import httpx


def response_sequence(payloads: Iterable[dict], *, status_code: int = 200) -> httpx.MockTransport:
    """Return a deterministic transport that never reaches the network."""
    responses = iter(payloads)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=next(responses), request=request)

    return httpx.MockTransport(handler)
