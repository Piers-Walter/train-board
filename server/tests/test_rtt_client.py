from datetime import date

import httpx
import pytest
import respx

from app.rtt_client import RttClient, RttUnavailable


@pytest.fixture
def client():
    return RttClient(username="u", password="p")


@respx.mock
async def test_search_calls_expected_url_with_basic_auth(client):
    route = respx.get("https://api.rtt.io/api/v1/json/search/LET/to/CBG").mock(
        return_value=httpx.Response(200, json={"services": []})
    )

    result = await client.search("LET", "CBG")

    assert result == {"services": []}
    assert route.called
    sent = route.calls.last.request
    assert sent.headers["authorization"].startswith("Basic ")


@respx.mock
async def test_service_calls_expected_url(client):
    respx.get(
        "https://api.rtt.io/api/v1/json/service/W12345/2026/05/16"
    ).mock(return_value=httpx.Response(200, json={"locations": []}))

    result = await client.service("W12345", date(2026, 5, 16))

    assert result == {"locations": []}


@respx.mock
async def test_search_raises_rtt_unavailable_on_5xx(client):
    respx.get("https://api.rtt.io/api/v1/json/search/LET/to/CBG").mock(
        return_value=httpx.Response(503)
    )

    with pytest.raises(RttUnavailable):
        await client.search("LET", "CBG")


@respx.mock
async def test_search_raises_rtt_unavailable_on_network_error(client):
    respx.get("https://api.rtt.io/api/v1/json/search/LET/to/CBG").mock(
        side_effect=httpx.ConnectError("boom")
    )

    with pytest.raises(RttUnavailable):
        await client.search("LET", "CBG")
