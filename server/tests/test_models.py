from app.models import AppConfig, DestinationConfig, Service


def test_service_serialises_to_expected_shape():
    service = Service(
        service_id="W12345",
        scheduled="09:14",
        expected="09:17",
        delay_minutes=3,
        destination_name="Cambridge",
        destination_crs="CBG",
        platform="3",
        is_cancelled=False,
        cancel_reason=None,
        journey_minutes=38,
        calling_points_count=5,
    )

    dumped = service.model_dump()
    assert dumped["scheduled"] == "09:14"
    assert dumped["expected"] == "09:17"
    assert dumped["delay_minutes"] == 3
    assert dumped["destination_crs"] == "CBG"


def test_app_config_serialises():
    config = AppConfig(
        origin=DestinationConfig(crs="LET", name="Letchworth Garden City"),
        destinations=[DestinationConfig(crs="CBG", name="Cambridge")],
    )

    assert config.origin.crs == "LET"
    assert config.destinations[0].name == "Cambridge"
