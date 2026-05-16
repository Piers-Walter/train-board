from datetime import datetime

from pydantic import BaseModel


class ServiceSummary(BaseModel):
    service_id: str            # "gb-nr:W12345:2026-05-16"
    scheduled: str             # "HH:MM"
    expected: str              # "HH:MM"
    delay_minutes: int
    destination_name: str
    destination_crs: str
    platform: str | None
    is_cancelled: bool
    cancel_reason: str | None


def _iso_to_hhmm(value: str) -> str:
    """Convert ISO 8601 datetime string to "HH:MM" in the local timezone embedded in the string."""
    dt = datetime.fromisoformat(value)
    return dt.strftime("%H:%M")


def _delay_from_iso(scheduled_iso: str, expected_iso: str) -> int:
    scheduled_dt = datetime.fromisoformat(scheduled_iso)
    expected_dt = datetime.fromisoformat(expected_iso)
    delta = expected_dt - scheduled_dt
    return round(delta.total_seconds() / 60)


def parse_service_detail(
    raw: dict, origin_crs: str, dest_crs: str
) -> tuple[int | None, int | None]:
    service = raw.get("service") or {}
    locations = service.get("locations") or []

    origin_idx = next(
        (
            i
            for i, loc in enumerate(locations)
            if (loc.get("location") or {}).get("shortCodes", [None])[0] == origin_crs
        ),
        None,
    )
    dest_idx = next(
        (
            i
            for i, loc in enumerate(locations)
            if (loc.get("location") or {}).get("shortCodes", [None])[0] == dest_crs
        ),
        None,
    )
    if origin_idx is None or dest_idx is None or dest_idx <= origin_idx:
        return None, None

    origin_loc = locations[origin_idx]
    dest_loc = locations[dest_idx]

    origin_temporal = origin_loc.get("temporalData") or {}
    dest_temporal = dest_loc.get("temporalData") or {}

    origin_dep = (origin_temporal.get("departure") or {}).get("scheduleAdvertised")
    dest_arr = (dest_temporal.get("arrival") or {}).get("scheduleAdvertised") or (
        dest_temporal.get("departure") or {}
    ).get("scheduleAdvertised")

    if not origin_dep or not dest_arr:
        return None, None

    origin_dt = datetime.fromisoformat(origin_dep)
    dest_dt = datetime.fromisoformat(dest_arr)
    journey = round((dest_dt - origin_dt).total_seconds() / 60)
    stops = dest_idx - origin_idx - 1
    return journey, stops


def parse_search(raw: dict, dest_crs: str) -> list[ServiceSummary]:
    services = raw.get("services") or []
    out: list[ServiceSummary] = []
    for svc in services:
        schedule_meta = svc.get("scheduleMetadata") or {}
        temporal = svc.get("temporalData") or {}
        departure = temporal.get("departure") or {}

        scheduled_iso = departure.get("scheduleAdvertised")
        if not scheduled_iso:
            continue

        # expected: realtimeActual > realtimeForecast > scheduleAdvertised
        expected_iso = (
            departure.get("realtimeActual")
            or departure.get("realtimeForecast")
            or scheduled_iso
        )

        # delay: use realtimeAdvertisedLateness if present, else compute
        lateness = departure.get("realtimeAdvertisedLateness")
        if lateness is not None:
            delay = lateness
        else:
            delay = _delay_from_iso(scheduled_iso, expected_iso)

        destinations = svc.get("destination") or []
        dest_name = (
            (destinations[0].get("location") or {}).get("description")
            if destinations
            else dest_crs
        )

        display_as = temporal.get("displayAs") or "CALL"
        is_cancelled = display_as == "CANCELLED"

        reasons = svc.get("reasons") or []
        cancel_reason = None
        for r in reasons:
            if r.get("type") == "CANCEL":
                cancel_reason = r.get("shortText")
                break
        if cancel_reason is None and reasons:
            cancel_reason = reasons[0].get("shortText")

        location_meta = svc.get("locationMetadata") or {}
        platform_data = location_meta.get("platform") or {}
        platform = platform_data.get("actual") or platform_data.get("planned") or None

        out.append(
            ServiceSummary(
                service_id=schedule_meta.get("uniqueIdentity", ""),
                scheduled=_iso_to_hhmm(scheduled_iso),
                expected=_iso_to_hhmm(expected_iso),
                delay_minutes=delay,
                destination_name=dest_name or dest_crs,
                destination_crs=dest_crs,
                platform=platform,
                is_cancelled=is_cancelled,
                cancel_reason=cancel_reason,
            )
        )
    return out
