from pydantic import BaseModel


class ServiceSummary(BaseModel):
    service_id: str
    run_date: str             # "YYYY-MM-DD"
    scheduled: str            # "HH:MM"
    expected: str             # "HH:MM"
    delay_minutes: int
    destination_name: str
    destination_crs: str
    platform: str | None
    is_cancelled: bool
    cancel_reason: str | None


def _format_hhmm(value: str) -> str:
    # RTT returns "HHMM" with no separator.
    return f"{value[:2]}:{value[2:]}"


def _delay_minutes(scheduled_hhmm: str, expected_hhmm: str) -> int:
    s_h, s_m = int(scheduled_hhmm[:2]), int(scheduled_hhmm[2:])
    e_h, e_m = int(expected_hhmm[:2]), int(expected_hhmm[2:])
    delta = (e_h * 60 + e_m) - (s_h * 60 + s_m)
    # Wrap-around past midnight: if difference exceeds 12h either way,
    # assume it crossed midnight and correct.
    if delta > 12 * 60:
        delta -= 24 * 60
    elif delta < -12 * 60:
        delta += 24 * 60
    return delta


def _minutes_between(start_hhmm: str, end_hhmm: str) -> int:
    s = int(start_hhmm[:2]) * 60 + int(start_hhmm[2:])
    e = int(end_hhmm[:2]) * 60 + int(end_hhmm[2:])
    delta = e - s
    if delta < 0:
        delta += 24 * 60
    return delta


def parse_service_detail(
    raw: dict, origin_crs: str, dest_crs: str
) -> tuple[int | None, int | None]:
    locations = raw.get("locations") or []
    origin_idx = next(
        (i for i, loc in enumerate(locations) if loc.get("crs") == origin_crs),
        None,
    )
    dest_idx = next(
        (i for i, loc in enumerate(locations) if loc.get("crs") == dest_crs),
        None,
    )
    if origin_idx is None or dest_idx is None or dest_idx <= origin_idx:
        return None, None

    origin_loc = locations[origin_idx]
    dest_loc = locations[dest_idx]

    origin_time = origin_loc.get("gbttBookedDeparture")
    dest_time = dest_loc.get("gbttBookedArrival") or dest_loc.get(
        "gbttBookedDeparture"
    )
    if not origin_time or not dest_time:
        return None, None

    journey = _minutes_between(origin_time, dest_time)
    stops = dest_idx - origin_idx - 1
    return journey, stops


def parse_search(raw: dict, dest_crs: str) -> list[ServiceSummary]:
    services = raw.get("services") or []
    out: list[ServiceSummary] = []
    for svc in services:
        detail = svc.get("locationDetail") or {}
        scheduled_raw = detail.get("gbttBookedDeparture")
        if not scheduled_raw:
            continue
        expected_raw = detail.get("realtimeDeparture") or scheduled_raw

        destinations = detail.get("destination") or []
        dest_name = destinations[0].get("description") if destinations else dest_crs

        display_as = detail.get("displayAs") or "CALL"
        is_cancelled = display_as.startswith("CANCELLED")

        out.append(
            ServiceSummary(
                service_id=svc["serviceUid"],
                run_date=svc["runDate"],
                scheduled=_format_hhmm(scheduled_raw),
                expected=_format_hhmm(expected_raw),
                delay_minutes=_delay_minutes(scheduled_raw, expected_raw),
                destination_name=dest_name,
                destination_crs=dest_crs,
                platform=detail.get("platform"),
                is_cancelled=is_cancelled,
                cancel_reason=detail.get("cancelReasonShortText"),
            )
        )
    return out
