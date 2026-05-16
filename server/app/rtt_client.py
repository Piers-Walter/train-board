from typing import Any

import httpx

BASE_URL = "https://data.rtt.io"


class RttUnavailable(Exception):
    """Raised when the RTT API cannot be reached or returns an error."""


class RttClient:
    def __init__(
        self,
        access_token: str,
        timeout_seconds: float = 10.0,
    ) -> None:
        self._headers = {"Authorization": f"Bearer {access_token}"}
        self._timeout = timeout_seconds

    async def search(self, origin_crs: str, destination_crs: str) -> dict[str, Any]:
        url = f"{BASE_URL}/rtt/location"
        params = {
            "code": f"gb-nr:{origin_crs}",
            "filterTo": f"gb-nr:{destination_crs}",
        }
        return await self._get(url, params=params)

    async def service(self, unique_identity: str) -> dict[str, Any]:
        url = f"{BASE_URL}/rtt/service"
        params = {"uniqueIdentity": unique_identity}
        return await self._get(url, params=params)

    async def _get(self, url: str, params: dict | None = None) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(
                headers=self._headers, timeout=self._timeout
            ) as client:
                response = await client.get(url, params=params)
                if response.status_code >= 500 or response.status_code in (401, 403):
                    raise RttUnavailable(
                        f"RTT returned HTTP {response.status_code}"
                    )
                response.raise_for_status()
        except RttUnavailable:
            raise
        except httpx.HTTPError as exc:
            raise RttUnavailable(str(exc)) from exc

        return response.json()
