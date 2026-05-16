import asyncio
from datetime import datetime, timezone
from typing import Any

import httpx

BASE_URL = "https://data.rtt.io"
TOKEN_REFRESH_MARGIN_SECONDS = 60.0


class RttUnavailable(Exception):
    """Raised when the RTT API cannot be reached or returns an error."""


class RttClient:
    def __init__(self, api_key: str, timeout_seconds: float = 10.0) -> None:
        self._api_key = api_key
        self._timeout = timeout_seconds
        self._access_token: str | None = None
        self._access_token_valid_until: datetime | None = None
        self._token_lock = asyncio.Lock()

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

    async def _ensure_access_token(self) -> str:
        async with self._token_lock:
            now = datetime.now(timezone.utc)
            if (
                self._access_token is not None
                and self._access_token_valid_until is not None
                and (self._access_token_valid_until - now).total_seconds()
                > TOKEN_REFRESH_MARGIN_SECONDS
            ):
                return self._access_token

            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    response = await client.get(
                        f"{BASE_URL}/api/get_access_token",
                        headers={"Authorization": f"Bearer {self._api_key}"},
                    )
                    if response.status_code in (401, 403):
                        raise RttUnavailable(
                            f"Access token exchange failed: HTTP {response.status_code}"
                        )
                    if response.status_code >= 500:
                        raise RttUnavailable(
                            f"Access token exchange failed: HTTP {response.status_code}"
                        )
                    response.raise_for_status()
                    payload = response.json()
            except RttUnavailable:
                raise
            except httpx.HTTPError as exc:
                raise RttUnavailable(
                    f"Access token exchange failed: {exc}"
                ) from exc

            token = payload.get("token")
            valid_until_raw = payload.get("validUntil")
            if not token or not valid_until_raw:
                raise RttUnavailable(
                    "Access token response missing token or validUntil"
                )

            self._access_token = token
            self._access_token_valid_until = datetime.fromisoformat(
                valid_until_raw.replace("Z", "+00:00")
            )
            return token

    async def _get(self, url: str, params: dict | None = None) -> dict[str, Any]:
        token = await self._ensure_access_token()
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.get(
                    url,
                    params=params,
                    headers={"Authorization": f"Bearer {token}"},
                )
                if response.status_code == 401:
                    # Cached token rejected — invalidate, refresh, retry once.
                    self._access_token = None
                    self._access_token_valid_until = None
                    token = await self._ensure_access_token()
                    response = await client.get(
                        url,
                        params=params,
                        headers={"Authorization": f"Bearer {token}"},
                    )
                if response.status_code >= 500 or response.status_code in (401, 403):
                    raise RttUnavailable(
                        f"RTT returned HTTP {response.status_code}: {response.text[:200]}"
                    )
                response.raise_for_status()
                return response.json()
        except RttUnavailable:
            raise
        except httpx.HTTPError as exc:
            raise RttUnavailable(str(exc)) from exc
