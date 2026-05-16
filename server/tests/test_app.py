import json

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.rtt_client import RttUnavailable


class StubRttClient:
    def __init__(self, *, search_resp=None, service_resp=None, raise_exc=None):
        self.search_resp = search_resp
        self.service_resp = service_resp
        self.raise_exc = raise_exc

    async def search(self, origin, destination):
        if self.raise_exc:
            raise self.raise_exc
        return self.search_resp

    async def service(self, service_uid, run_date):
        return self.service_resp


@pytest.fixture
def settings(monkeypatch):
    monkeypatch.setenv("RTT_USERNAME", "u")
    monkeypatch.setenv("RTT_PASSWORD", "p")
    monkeypatch.setenv("ORIGIN_CRS", "LET")
    monkeypatch.setenv("DESTINATION_CRS", "CBG")
    return Settings(_env_file=None)


def make_client(settings, rtt):
    app = create_app(settings=settings, rtt_client=rtt)
    return TestClient(app)


def test_health(settings):
    client = make_client(settings, StubRttClient())

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_config_returns_origin_and_destinations(settings):
    client = make_client(settings, StubRttClient())

    response = client.get("/api/config")

    assert response.status_code == 200
    body = response.json()
    assert body["origin"]["crs"] == "LET"
    assert [d["crs"] for d in body["destinations"]] == ["CBG"]


def test_departures_returns_service_list(settings, fixture_text):
    rtt = StubRttClient(
        search_resp=json.loads(fixture_text("rtt_search_let_cbg.json")),
        service_resp=json.loads(fixture_text("rtt_service_detail_let_cbg.json")),
    )
    client = make_client(settings, rtt)

    response = client.get("/api/departures/CBG")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 2
    assert body[0]["scheduled"] == "09:14"
    assert body[0]["delay_minutes"] == 3
    assert body[0]["journey_minutes"] == 38


def test_departures_returns_502_on_rtt_failure(settings):
    rtt = StubRttClient(raise_exc=RttUnavailable("upstream down"))
    client = make_client(settings, rtt)

    response = client.get("/api/departures/CBG")

    assert response.status_code == 502
    body = response.json()
    assert body["detail"]["error"] == "rtt_unavailable"


def test_departures_unknown_crs_returns_404(settings):
    client = make_client(settings, StubRttClient())

    response = client.get("/api/departures/ZZZ")

    assert response.status_code == 404
