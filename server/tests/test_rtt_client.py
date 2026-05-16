import httpx
import pytest
import respx

from app.rtt_client import RttClient, RttUnavailable


@pytest.fixture
def client():
    return RttClient(access_token="u")


@respx.mock
async def test_search_calls_expected_url_with_bearer_auth(client):
    route = respx.get(
        "https://data.rtt.io/rtt/location",
        params={"code": "gb-nr:LET", "filterTo": "gb-nr:CBG"},
    ).mock(return_value=httpx.Response(200, json={"services": []}))

    result = await client.search("LET", "CBG")

    assert result == {"services": []}
    assert route.called
    sent = route.calls.last.request
    assert sent.headers["authorization"] == "Bearer u"


@respx.mock
async def test_service_calls_expected_url(client):
    respx.get(
        "https://data.rtt.io/rtt/service",
        params={"uniqueIdentity": "gb-nr:W12345:2026-05-16"},
    ).mock(return_value=httpx.Response(200, json={"service": {}}))

    result = await client.service("gb-nr:W12345:2026-05-16")

    assert result == {"service": {}}


@respx.mock
async def test_search_raises_rtt_unavailable_on_5xx(client):
    respx.get(
        "https://data.rtt.io/rtt/location",
        params={"code": "gb-nr:LET", "filterTo": "gb-nr:CBG"},
    ).mock(return_value=httpx.Response(503))

    with pytest.raises(RttUnavailable):
        await client.search("LET", "CBG")


@respx.mock
async def test_search_raises_rtt_unavailable_on_network_error(client):
    respx.get(
        "https://data.rtt.io/rtt/location",
        params={"code": "gb-nr:LET", "filterTo": "gb-nr:CBG"},
    ).mock(side_effect=httpx.ConnectError("boom"))

    with pytest.raises(RttUnavailable):
        await client.search("LET", "CBG")
