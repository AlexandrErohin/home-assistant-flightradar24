"""Area tracking switch skips the bounds feed and keeps additional tracked (#376)."""

from time import monotonic
from unittest.mock import MagicMock, patch

from FlightRadarAPI import Entity
import pytest

from custom_components.flightradar24.api.event import EventManager
from custom_components.flightradar24.api.flight import FlightProcessor
from custom_components.flightradar24.const import (
    EVENT_EXIT,
    SESSION_GUARD_CHECK_THROTTLE,
    SESSION_GUARD_EMPTY_SECONDS,
)
from custom_components.flightradar24.coordinator import FlightRadar24Coordinator


def _expire_session_guard(coordinator) -> None:
    """Make the empty-feed and throttle windows look elapsed.

    Absolute 0 fails on a fresh CI runner where monotonic() is still under
    SESSION_GUARD_EMPTY_SECONDS since boot.
    """
    now = monotonic()
    coordinator._guard_last_seen = now - SESSION_GUARD_EMPTY_SECONDS - 1
    coordinator._guard_last_check = now - SESSION_GUARD_CHECK_THROTTLE - 1


def make_processor() -> FlightProcessor:
    client = MagicMock()
    client.get_flights.return_value = []
    client.search.return_value = {}
    return FlightProcessor(
        client=client,
        event_manager=EventManager(),
        min_altitude=-1,
        max_altitude=100000,
        point=Entity(0, 0),
        bounds='1,-1,-1,1',
    )


@pytest.fixture
def coordinator(hass):
    coordinator = FlightRadar24Coordinator(
        hass=hass,
        bounds='1,-1,-1,1',
        client=MagicMock(),
        update_interval=10,
        logger=MagicMock(),
        unique_id='test_area_tracking',
        min_altitude=-1,
        max_altitude=100000,
        point=Entity(0, 0),
    )
    coordinator.config_entry = MagicMock(title='FlightRadar24')
    coordinator._first_poll = False
    return coordinator


def test_clear_area_drops_lists_without_exit_events():
    processor = make_processor()
    processor._in_area = {'a': {'id': 'a'}}
    processor._entered = [{'id': 'a'}]
    processor._exited = [{'id': 'b'}]
    processor._event_manager.add_event(EVENT_EXIT, {'id': 'b'})

    processor.clear_area()

    assert processor._in_area is None
    assert processor.in_area_list == []
    assert processor.entered_list == []
    assert processor.exited_list == []
    assert processor.raw_in_area_count == 0
    # The event queued before the clear stays; clear itself adds nothing.
    assert [event.event for event in processor._event_manager._events] == [EVENT_EXIT]


def test_empty_tracked_list_does_not_ask_the_live_feed():
    processor = make_processor()
    processor.update_flights_tracked()
    assert processor.raw_tracked_feed_count is None
    processor._client.get_flights.assert_not_called()


def test_registration_feed_count_is_recorded():
    processor = make_processor()
    processor.set_tracked({
        'id1': {
            'id': 'id1',
            'aircraft_registration': 'N1',
            'tracked_query': 'N1',
            'tracked_by': 'aircraft_registration',
            'tracked_type': 'aircraft',
        },
    })
    processor._client.get_flights.return_value = [MagicMock(), MagicMock()]
    processor.update_flights_tracked()
    assert processor.raw_tracked_feed_count == 2


@pytest.mark.asyncio
async def test_area_off_skips_bounds_fetch_and_keeps_tracked(coordinator):
    calls = []
    coordinator.fetch_area = False
    coordinator.flight = MagicMock()
    coordinator.flight.update_flights_tracked.side_effect = lambda: calls.append('tracked')
    coordinator.flight.update_flights_in_area.side_effect = lambda: calls.append('area')
    coordinator.flight.update_most_tracked.side_effect = lambda: calls.append('most')
    with patch.object(coordinator, '_check_session') as check_session:
        await coordinator._async_update_data()

    assert calls == ['tracked', 'most']
    check_session.assert_called_once()


@pytest.mark.asyncio
async def test_area_off_without_a_tracked_feed_does_not_canary(coordinator):
    coordinator.fetch_area = False
    coordinator.flight._raw_tracked_feed_count = None
    _expire_session_guard(coordinator)
    with patch(
        'custom_components.flightradar24.coordinator.is_session_healthy',
        return_value=False,
    ) as healthy:
        await coordinator._check_session()
    healthy.assert_not_called()


@pytest.mark.asyncio
async def test_area_off_empty_tracked_feed_still_canaries(coordinator):
    coordinator.fetch_area = False
    coordinator.flight._raw_tracked_feed_count = 0
    _expire_session_guard(coordinator)
    with patch(
        'custom_components.flightradar24.coordinator.is_session_healthy',
        return_value=True,
    ) as healthy:
        await coordinator._check_session()
    healthy.assert_called_once()


@pytest.mark.asyncio
async def test_area_on_still_fetches_bounds(coordinator):
    calls = []
    coordinator.flight = MagicMock()
    coordinator.flight.update_flights_tracked.side_effect = lambda: calls.append('tracked')
    coordinator.flight.update_flights_in_area.side_effect = lambda: calls.append('area')
    coordinator.flight.update_most_tracked.side_effect = lambda: calls.append('most')
    with patch.object(coordinator, '_check_session'):
        await coordinator._async_update_data()
    assert calls == ['tracked', 'area', 'most']
