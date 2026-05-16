import asyncio
from datetime import date
from typing import Protocol

from app.cache import TTLCache
from app.models import Service
from app.parser import (
    ServiceSummary,
    parse_search,
    parse_service_detail,
)


class RttClientProtocol(Protocol):
    async def search(self, origin_crs: str, destination_crs: str) -> dict: ...
    async def service(self, service_uid: str, run_date: date) -> dict: ...


class DeparturesService:
    def __init__(
        self,
        rtt: RttClientProtocol,
        search_cache: TTLCache,
        service_cache: TTLCache,
        search_ttl: float,
        service_ttl: float,
    ) -> None:
        self._rtt = rtt
        self._search_cache = search_cache
        self._service_cache = service_cache
        self._search_ttl = search_ttl
        self._service_ttl = service_ttl

    async def departures(
        self, origin_crs: str, destination_crs: str, limit: int
    ) -> list[Service]:
        summaries = await self._fetch_summaries(origin_crs, destination_crs)
        summaries = summaries[:limit]

        details = await asyncio.gather(
            *(
                self._fetch_service_detail(s.service_id, s.run_date)
                for s in summaries
            )
        )

        return [
            self._build_service(summary, detail, origin_crs, destination_crs)
            for summary, detail in zip(summaries, details, strict=True)
        ]

    async def _fetch_summaries(
        self, origin_crs: str, destination_crs: str
    ) -> list[ServiceSummary]:
        key = f"search:{origin_crs}:{destination_crs}"

        async def loader():
            return await self._rtt.search(origin_crs, destination_crs)

        raw = await self._search_cache.get_or_fetch(
            key, loader, ttl=self._search_ttl
        )
        return parse_search(raw, dest_crs=destination_crs)

    async def _fetch_service_detail(
        self, service_uid: str, run_date_str: str
    ) -> dict:
        key = f"service:{service_uid}:{run_date_str}"

        async def loader():
            run_date = date.fromisoformat(run_date_str)
            return await self._rtt.service(service_uid, run_date)

        return await self._service_cache.get_or_fetch(
            key, loader, ttl=self._service_ttl
        )

    def _build_service(
        self,
        summary: ServiceSummary,
        detail: dict,
        origin_crs: str,
        destination_crs: str,
    ) -> Service:
        journey, stops = parse_service_detail(
            detail, origin_crs=origin_crs, dest_crs=destination_crs
        )
        return Service(
            service_id=summary.service_id,
            scheduled=summary.scheduled,
            expected=summary.expected,
            delay_minutes=summary.delay_minutes,
            destination_name=summary.destination_name,
            destination_crs=summary.destination_crs,
            platform=summary.platform,
            is_cancelled=summary.is_cancelled,
            cancel_reason=summary.cancel_reason,
            journey_minutes=journey,
            calling_points_count=stops,
        )
