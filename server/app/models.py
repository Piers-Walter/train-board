from pydantic import BaseModel


class Service(BaseModel):
    service_id: str
    scheduled: str            # "HH:MM"
    expected: str             # "HH:MM"; equal to scheduled if on-time
    delay_minutes: int        # 0 if on-time; negative if early
    destination_name: str
    destination_crs: str
    platform: str | None
    is_cancelled: bool
    cancel_reason: str | None
    journey_minutes: int | None
    calling_points_count: int | None


class DestinationConfig(BaseModel):
    crs: str
    name: str


class AppConfig(BaseModel):
    origin: DestinationConfig
    destinations: list[DestinationConfig]
