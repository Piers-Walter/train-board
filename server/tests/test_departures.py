import json
from datetime import date

import pytest

from app.cache import TTLCache
from app.departures import DeparturesService
from app.models import Service


class StubRttClient:
    def __init__(self, search_resp, service_resp):
        self.search_resp = search_resp
        self.service_resp = service_resp
        self.search_calls = 0
        self.service_calls = 0

    async def search(self, origin, destination):
        self.search_calls += 1
        return self.search_resp

    async def service(self, service_uid, run_date):
        self.service_calls += 1
        assert isinstance(run_date, date)
        return self.service_resp


@pytest.fixture
def stub(fixture_text):
    return StubRttClient(
        search_resp=json.loads(fixture_text("rtt_search_let_cbg.json")),
        service_resp=json.loads(fixture_text("rtt_service_detail_let_cbg.json")),
    )


@pytest.fixture
def service(stub):
    return DeparturesService(
        rtt=stub,
        search_cache=TTLCache(),
        service_cache=TTLCache(),
        search_ttl=60,
        service_ttl=900,
    )


async def test_departures_returns_merged_services(service, stub):
    result = await service.departures("LET", "CBG", limit=5)

    assert len(result) == 2
    first = result[0]
    assert isinstance(first, Service)
    assert first.scheduled == "09:14"
    assert first.expected == "09:17"
    assert first.delay_minutes == 3
    assert first.platform == "3"
    assert first.destination_name == "Cambridge"
    assert first.journey_minutes == 38
    assert first.calling_points_count == 6


async def test_departures_respects_limit(service):
    result = await service.departures("LET", "CBG", limit=1)

    assert len(result) == 1


async def test_departures_caches_search(service, stub):
    await service.departures("LET", "CBG", limit=5)
    await service.departures("LET", "CBG", limit=5)

    assert stub.search_calls == 1


async def test_departures_caches_service_detail(service, stub):
    await service.departures("LET", "CBG", limit=5)
    await service.departures("LET", "CBG", limit=5)

    # 2 unique services in fixture; each fetched once even across two calls.
    assert stub.service_calls == 2
