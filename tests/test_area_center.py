"""Current in area publishes the configured point for the map house marker (#382)."""

from unittest.mock import MagicMock

from FlightRadarAPI import Entity

from custom_components.flightradar24.api.event import EventManager
from custom_components.flightradar24.api.flight import FlightProcessor
from custom_components.flightradar24.sensor import SENSOR_TYPES


HOME = Entity(52.1039, -1.501)


def test_in_area_sensor_exposes_configured_latitude_and_longitude():
    processor = FlightProcessor(
        client=MagicMock(),
        event_manager=EventManager(),
        min_altitude=-1,
        max_altitude=100000,
        point=HOME,
        bounds='52.2,51.9,-1.6,-1.4',
    )
    coordinator = MagicMock()
    coordinator.flight = processor
    in_area = next(description for description in SENSOR_TYPES if description.key == 'in_area')

    attributes = in_area.attributes(coordinator)

    assert processor.latitude == HOME.latitude
    assert processor.longitude == HOME.longitude
    assert attributes['latitude'] == HOME.latitude
    assert attributes['longitude'] == HOME.longitude
    assert attributes['bounds'] == '52.2,51.9,-1.6,-1.4'
