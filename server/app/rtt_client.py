from datetime import date
from typing import Any

import httpx

BASE_URL = "https://api.rtt.io/api/v1/json"


class RttUnavailable(Exception):
    """Raised when the RTT API cannot be reached or returns an error."""


class RttClient:
    def __init__(
        self,
        username: str,
        password: str,
        timeout_seconds: float = 10.0,
    ) -> None:
        self._auth = (username, password)
        self._timeout = timeout_seconds

    async def search(self, origin_crs: str, destination_crs: str) -> dict[str, Any]:
        url = f"{BASE_URL}/search/{origin_crs}/to/{destination_crs}"
        return await self._get(url)

    async def service(self, service_uid: str, run_date: date) -> dict[str, Any]:
        url = (
            f"{BASE_URL}/service/{service_uid}/"
            f"{run_date.year:04d}/{run_date.month:02d}/{run_date.day:02d}"
        )
        return await self._get(url)

    async def _get(self, url: str) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(
                auth=self._auth, timeout=self._timeout
            ) as client:
                response = await client.get(url)
        except httpx.HTTPError as exc:
            raise RttUnavailable(str(exc)) from exc

        if response.status_code >= 500 or response.status_code in (401, 403):
            raise RttUnavailable(
                f"RTT returned HTTP {response.status_code}"
            )
        response.raise_for_status()
        return response.json()
