from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.cache import TTLCache
from app.config import Settings
from app.departures import DeparturesService
from app.models import AppConfig, DestinationConfig, Service
from app.rtt_client import RttClient, RttUnavailable


def create_app(
    settings: Settings | None = None,
    rtt_client=None,
) -> FastAPI:
    settings = settings or Settings()
    rtt = rtt_client or RttClient(
        username=settings.rtt_username,
        password=settings.rtt_password,
    )
    departures_service = DeparturesService(
        rtt=rtt,
        search_cache=TTLCache(),
        service_cache=TTLCache(),
        search_ttl=settings.cache_ttl_seconds,
        service_ttl=settings.service_detail_ttl_seconds,
    )

    # Cache of CRS -> human name, populated lazily from successful searches.
    station_names: dict[str, str] = {}

    app = FastAPI(title="Train Times Board")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET"],
        allow_headers=["*"],
    )

    def get_destinations() -> list[DestinationConfig]:
        return [
            DestinationConfig(crs=crs, name=station_names.get(crs, crs))
            for crs in settings.destination_crs
        ]

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/config", response_model=AppConfig)
    def config() -> AppConfig:
        origin_name = station_names.get(settings.origin_crs, settings.origin_crs)
        return AppConfig(
            origin=DestinationConfig(crs=settings.origin_crs, name=origin_name),
            destinations=get_destinations(),
        )

    @app.get("/api/departures/{crs}", response_model=list[Service])
    async def departures(crs: str, limit: int = settings.departures_limit):
        crs = crs.upper()
        if crs not in settings.destination_crs:
            raise HTTPException(status_code=404, detail="Unknown destination")

        try:
            services = await departures_service.departures(
                settings.origin_crs, crs, limit=limit
            )
        except RttUnavailable as exc:
            raise HTTPException(
                status_code=502,
                detail={"error": "rtt_unavailable", "detail": str(exc)},
            ) from exc

        # Update station name cache from the first response we see.
        if services and crs not in station_names:
            station_names[crs] = services[0].destination_name

        return services

    return app
