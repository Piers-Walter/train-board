import json

from app.parser import parse_search


def test_parse_search_on_time_service(fixture_text):
    raw = json.loads(fixture_text("rtt_search_let_cbg.json"))

    summaries = parse_search(raw, dest_crs="CBG")

    assert len(summaries) == 2
    first = summaries[0]
    assert first.service_id == "W12345"
    assert first.run_date == "2026-05-16"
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
