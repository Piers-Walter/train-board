import json

from app.parser import parse_search, parse_service_detail


def test_parse_search_on_time_service(fixture_text):
    raw = json.loads(fixture_text("rtt_search_let_cbg.json"))

    summaries = parse_search(raw, dest_crs="CBG")

    assert len(summaries) == 2
    first = summaries[0]
    assert first.service_id == "gb-nr:W12345:2026-05-16"
    assert first.scheduled == "09:14"
    assert first.expected == "09:17"
    assert first.delay_minutes == 3
    assert first.destination_name == "Cambridge"
    assert first.destination_crs == "CBG"
    assert first.platform == "3"
    assert first.is_cancelled is False
    assert first.cancel_reason is None


def test_parse_search_on_time_no_realtime_data(fixture_text):
    raw = json.loads(fixture_text("rtt_search_let_cbg.json"))

    summaries = parse_search(raw, dest_crs="CBG")

    second = summaries[1]
    assert second.scheduled == "09:44"
    assert second.expected == "09:44"
    assert second.delay_minutes == 0


def test_parse_search_cancelled(fixture_text):
    raw = json.loads(fixture_text("rtt_search_cancelled.json"))

    summaries = parse_search(raw, dest_crs="CBG")

    assert len(summaries) == 1
    cancelled = summaries[0]
    assert cancelled.is_cancelled is True
    assert cancelled.cancel_reason == "Signalling failure"
    assert cancelled.platform is None


def test_parse_search_empty_when_no_services():
    summaries = parse_search({"services": None}, dest_crs="CBG")

    assert summaries == []


def test_parse_service_detail_journey_time_and_stops(fixture_text):
    raw = json.loads(fixture_text("rtt_service_detail_let_cbg.json"))

    journey, stops = parse_service_detail(raw, origin_crs="LET", dest_crs="CBG")

    # 09:14 LET -> 09:52 CBG = 38 minutes
    assert journey == 38
    # LET -> BAL, ASF, ROY, MEL, SED, FOX -> CBG : 6 intermediate stops
    assert stops == 6


def test_parse_service_detail_missing_origin_returns_none(fixture_text):
    raw = json.loads(fixture_text("rtt_service_detail_let_cbg.json"))

    journey, stops = parse_service_detail(raw, origin_crs="ZZZ", dest_crs="CBG")

    assert journey is None
    assert stops is None


def test_parse_service_detail_handles_overnight():
    raw = {
        "service": {
            "locations": [
                {
                    "location": {"shortCodes": ["LET"]},
                    "temporalData": {
                        "departure": {"scheduleAdvertised": "2026-05-16T23:50:00+01:00"}
                    }
                },
                {
                    "location": {"shortCodes": ["STV"]},
                    "temporalData": {
                        "arrival": {"scheduleAdvertised": "2026-05-16T23:55:00+01:00"},
                        "departure": {"scheduleAdvertised": "2026-05-16T23:56:00+01:00"}
                    }
                },
                {
                    "location": {"shortCodes": ["FPK"]},
                    "temporalData": {
                        "arrival": {"scheduleAdvertised": "2026-05-17T00:10:00+01:00"}
                    }
                }
            ]
        }
    }

    journey, stops = parse_service_detail(raw, origin_crs="LET", dest_crs="FPK")

    assert journey == 20
    assert stops == 1
