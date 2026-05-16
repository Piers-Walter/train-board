import pytest

from app.config import Settings


def test_settings_load_required_fields(monkeypatch):
    monkeypatch.setenv("RTT_USERNAME", "user")
    monkeypatch.setenv("RTT_PASSWORD", "pass")
    monkeypatch.delenv("ORIGIN_CRS", raising=False)
    monkeypatch.delenv("DESTINATION_CRS", raising=False)

    settings = Settings(_env_file=None)

    assert settings.rtt_username == "user"
    assert settings.rtt_password == "pass"
    assert settings.origin_crs == "LET"
    assert settings.destination_crs == ["CBG", "KGX", "STP"]
    assert settings.cache_ttl_seconds == 60
    assert settings.service_detail_ttl_seconds == 900
    assert settings.departures_limit == 5


def test_destination_crs_parsed_from_csv(monkeypatch):
    monkeypatch.setenv("RTT_USERNAME", "u")
    monkeypatch.setenv("RTT_PASSWORD", "p")
    monkeypatch.setenv("DESTINATION_CRS", "CBG, KGX ,STP")

    settings = Settings(_env_file=None)

    assert settings.destination_crs == ["CBG", "KGX", "STP"]


def test_missing_credentials_raises(monkeypatch):
    monkeypatch.delenv("RTT_USERNAME", raising=False)
    monkeypatch.delenv("RTT_PASSWORD", raising=False)

    with pytest.raises(Exception):
        Settings(_env_file=None)
