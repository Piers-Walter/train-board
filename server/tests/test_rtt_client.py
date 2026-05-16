import httpx
import pytest
import respx

from app.rtt_client import RttClient, RttUnavailable

FAR_FUTURE = "2099-01-01T00:00:00Z"
MOCK_ACCESS_TOKEN = "short-life-token"

TOKEN_EXCHANGE_URL = "https://data.rtt.io/api/get_access_token"


def _mock_token_exchange(mock_token: str = MOCK_ACCESS_TOKEN) -> respx.Route:
    return respx.get(TOKEN_EXCHANGE_URL).mock(
        return_value=httpx.Response(
            200,
            json={"token": mock_token, "validUntil": FAR_FUTURE},
        )
    )


@pytest.fixture
def client():
    return RttClient(api_key="k")


@respx.mock
async def test_search_calls_expected_url_with_bearer_auth(client):
    _mock_token_exchange()
    route = respx.get(
        "https://data.rtt.io/rtt/location",
        params={"code": "gb-nr:LET", "filterTo": "gb-nr:CBG"},
    ).mock(return_value=httpx.Response(200, json={"services": []}))

    result = await client.search("LET", "CBG")

    assert result == {"services": []}
    assert route.called
    sent = route.calls.last.request
    assert sent.headers["authorization"] == f"Bearer {MOCK_ACCESS_TOKEN}"


@respx.mock
async def test_service_calls_expected_url(client):
    _mock_token_exchange()
    respx.get(
        "https://data.rtt.io/rtt/service",
        params={"uniqueIdentity": "gb-nr:W12345:2026-05-16"},
    ).mock(return_value=httpx.Response(200, json={"service": {}}))

    result = await client.service("gb-nr:W12345:2026-05-16")

    assert result == {"service": {}}


@respx.mock
async def test_search_raises_rtt_unavailable_on_5xx(client):
    _mock_token_exchange()
    respx.get(
        "https://data.rtt.io/rtt/location",
        params={"code": "gb-nr:LET", "filterTo": "gb-nr:CBG"},
    ).mock(return_value=httpx.Response(503))

    with pytest.raises(RttUnavailable):
        await client.search("LET", "CBG")


@respx.mock
async def test_search_raises_rtt_unavailable_on_network_error(client):
    _mock_token_exchange()
    respx.get(
        "https://data.rtt.io/rtt/location",
        params={"code": "gb-nr:LET", "filterTo": "gb-nr:CBG"},
    ).mock(side_effect=httpx.ConnectError("boom"))

    with pytest.raises(RttUnavailable):
        await client.search("LET", "CBG")


@respx.mock
async def test_get_access_token_called_with_api_key():
    """Token exchange must use the API key as bearer; data calls use the returned token."""
    token_route = respx.get(TOKEN_EXCHANGE_URL).mock(
        return_value=httpx.Response(
            200,
            json={"token": "my-access-token", "validUntil": FAR_FUTURE},
        )
    )
    data_route = respx.get(
        "https://data.rtt.io/rtt/location",
        params={"code": "gb-nr:LET", "filterTo": "gb-nr:CBG"},
    ).mock(return_value=httpx.Response(200, json={"services": []}))

    rtt = RttClient(api_key="my-api-key")
    await rtt.search("LET", "CBG")

    # Token exchange used the API key as bearer
    assert token_route.called
    token_request = token_route.calls.last.request
    assert token_request.headers["authorization"] == "Bearer my-api-key"

    # Data call used the returned access token, not the API key
    assert data_route.called
    data_request = data_route.calls.last.request
    assert data_request.headers["authorization"] == "Bearer my-access-token"
