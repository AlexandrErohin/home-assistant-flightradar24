"""Segment lifecycle of tracked flights: gate / landed events (#276, #315, #317, #371)."""

from unittest.mock import MagicMock, patch

from FlightRadarAPI import Entity
import pytest

from custom_components.flightradar24.api.event import EventManager
from custom_components.flightradar24.api.flight import (
    ARRIVAL_SOURCE_FR24,
    ARRIVAL_SOURCE_INFERRED,
    FlightProcessor,
    SEGMENT_AIRBORNE,
    SEGMENT_ARRIVED,
    SEGMENT_CANCELLED,
    SEGMENT_DEPARTED,
    SEGMENT_LANDED,
    SEGMENT_LOST,
    SEGMENT_SCHEDULED,
)
from custom_components.flightradar24.const import (
    ARRIVAL_FEED_MISS_THRESHOLD,
    EVENT_TRACKED_ARRIVED_GATE,
    EVENT_TRACKED_CANCELLED,
    EVENT_TRACKED_LANDED,
    EVENT_TRACKED_LEFT_GATE,
    EVENT_TRACKED_TOOK_OFF,
    TRACKED_MISSING_PROBE_DELAY,
    TRACKED_MISSING_PROBE_INTERVAL,
    TRACKED_STALE_AFTER_ARRIVAL,
    TRACKED_STALE_MAX_SECONDS,
    TRACKED_STALE_MIN_SECONDS,
)

NOW = 1_800_000_000.0


def make_processor(auto_cleanup: bool = False) -> FlightProcessor:
    client = MagicMock()
    client.get_flights.return_value = []
    client.get_flight_details.return_value = {}
    client.search.return_value = {}
    return FlightProcessor(
        client=client,
        event_manager=EventManager(),
        min_altitude=-1,
        max_altitude=100000,
        point=Entity(0, 0),
        bounds='1,-1,-1,1',
        auto_cleanup=auto_cleanup,
    )


def event_names(processor: FlightProcessor) -> list[str]:
    return [event.event for event in processor._event_manager._events]


def arrival_sources(processor: FlightProcessor) -> list[tuple[str, str]]:
    return [(event.event, event.data.get('arrival_source')) for event in processor._event_manager._events
            if event.event in (EVENT_TRACKED_LANDED, EVENT_TRACKED_ARRIVED_GATE)]


def take_events(processor: FlightProcessor) -> list[str]:
    names = event_names(processor)
    processor._event_manager._events.clear()
    return names


class Clock:
    def __init__(self, now: float = NOW) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock():
    clock = Clock()
    with patch('custom_components.flightradar24.api.flight.time', clock):
        yield clock


def live_flight(**overrides) -> dict:
    base = {
        'id': '4257d6bf',
        'flight_number': 'SQ327',
        'callsign': 'SIA327',
        'aircraft_registration': '9V-SWB',
        'tracked_by': 'flight_number',
        'tracked_query': 'SQ327',
        'tracked_type': 'live',
        'segment_state': SEGMENT_LANDED,
        'on_ground': 1,
        'time_real_arrival': 1_700_000_000,
        'latitude': 1.0,
        'longitude': 1.0,
        'altitude': 0,
        'ground_speed': 0,
    }
    base.update(overrides)
    return base


def feed_obj(flight_id: str, registration: str, **overrides) -> MagicMock:
    values = {
        'number': None,
        'callsign': None,
        'flight_number': None,
        'on_ground': 1,
        'latitude': 1.0,
        'longitude': 1.0,
        'altitude': 0,
        'heading': 0,
        'ground_speed': 0,
        'squawk': '',
        'vertical_speed': 0,
    }
    values.update(overrides)
    obj = MagicMock(id=flight_id, registration=registration, **values)
    obj.get_distance_from.return_value = 1
    return obj


def run_cycles(processor, clock, count: int, step: float = 60) -> list[str]:
    processor._client.get_flights.return_value = []
    events = []
    for _ in range(count):
        processor.update_flights_tracked()
        events += take_events(processor)
        clock.now += step
    return events


def _miss_until_arrived(processor: FlightProcessor, flight_id: str) -> None:
    processor._client.get_flights.return_value = []
    for _ in range(ARRIVAL_FEED_MISS_THRESHOLD + 5):
        processor.update_flights_tracked()
        if processor._tracked.get(flight_id, {}).get('segment_state') == SEGMENT_ARRIVED:
            return
    raise AssertionError('arrived_gate did not fire within miss budget')


def test_track_after_landing_starts_landed_without_landed_event():
    """Restart / track-after-landing: an airline arrival time means landed."""
    flight = live_flight(segment_state=None)
    assert FlightProcessor._initial_state(flight) == SEGMENT_LANDED
    assert FlightProcessor._initial_state(live_flight(time_real_arrival=None)) == SEGMENT_DEPARTED
    assert FlightProcessor._initial_state(live_flight(on_ground=0)) == SEGMENT_AIRBORNE


def test_left_gate_fires_on_real_departure():
    processor = make_processor()
    flight = live_flight(time_real_arrival=None, segment_state=None)
    processor._start_segment(flight, 'schedule', SEGMENT_SCHEDULED)
    assert event_names(processor) == [EVENT_TRACKED_LEFT_GATE]
    assert flight['segment_state'] == SEGMENT_DEPARTED


def test_sticky_time_real_arrival_after_left_gate_is_ignored(clock):
    """After left_gate, FR24 may keep the old arrival time until airborne again."""
    processor = make_processor()
    flight = live_flight(segment_state=None)
    processor._start_segment(flight, 'schedule', SEGMENT_SCHEDULED)
    assert flight['segment_state'] == SEGMENT_DEPARTED
    take_events(processor)

    processor._tracked[flight['id']] = flight
    # Pre-departure taxi flicker: never airborne, so no arrival.
    assert run_cycles(processor, clock, 30) == []
    assert processor._tracked[flight['id']]['tracked_type'] == 'live'


def test_took_off_and_landed_follow_on_ground_edges():
    processor = make_processor()
    flight = live_flight(segment_state=SEGMENT_DEPARTED, on_ground=0)
    processor._observe_segment(flight, last_on_ground=1)
    assert flight['segment_state'] == SEGMENT_AIRBORNE
    flight['on_ground'] = 1
    processor._observe_segment(flight, last_on_ground=0)
    assert flight['segment_state'] == SEGMENT_LANDED
    # Parked on ground: no repeat.
    processor._observe_segment(flight, last_on_ground=1)
    assert event_names(processor) == [EVENT_TRACKED_TOOK_OFF, EVENT_TRACKED_LANDED]


def test_airborne_with_arrival_time_lands_then_arrives(clock):
    """Feed dropped before on_ground 0→1: arrival time still yields landed (#276)."""
    processor = make_processor()
    processor._tracked['f1'] = live_flight(id='f1', segment_state=SEGMENT_AIRBORNE)
    events = run_cycles(processor, clock, ARRIVAL_FEED_MISS_THRESHOLD + 2)
    assert events == [EVENT_TRACKED_LANDED, EVENT_TRACKED_ARRIVED_GATE]


def test_finished_segment_does_not_repeat_events(clock):
    processor = make_processor()
    processor._tracked['f1'] = live_flight(id='f1')
    _miss_until_arrived(processor, 'f1')
    assert take_events(processor) == [EVENT_TRACKED_ARRIVED_GATE]
    assert run_cycles(processor, clock, 20) == []


def test_event_data_is_a_snapshot(clock):
    processor = make_processor()
    processor._tracked['f1'] = live_flight(id='f1')
    _miss_until_arrived(processor, 'f1')
    [event] = processor._event_manager._events
    assert event.data['tracked_type'] == 'live'
    assert processor._tracked['f1']['tracked_type'] == 'schedule'


def ga_flight(**overrides) -> dict:
    """#371: N711KW lost on short final at 375 ft, no destination."""
    return live_flight(**{
        'id': '42c6e8e0', 'flight_number': None, 'callsign': 'N711KW',
        'aircraft_registration': 'N711KW', 'tracked_by': 'aircraft_registration',
        'tracked_query': 'N711KW', 'segment_state': SEGMENT_AIRBORNE, 'on_ground': 0,
        'altitude': 375, 'vertical_speed': -576, 'ground_speed': 79, 'time_real_arrival': None,
        **overrides,
    })


def test_ga_below_coverage_lands_when_airframe_is_next_on_ground(clock):
    """#371 without an FR24 answer: nothing is guessed until N711KW shows up again."""
    processor = make_processor()
    processor._tracked['42c6e8e0'] = ga_flight()
    assert run_cycles(processor, clock, 60) == []
    assert processor._tracked['42c6e8e0']['tracked_type'] == 'live'

    processor._client.get_flights.return_value = [feed_obj('42d00001', 'N711KW', callsign='N711KW')]
    with patch.object(FlightProcessor, '_fetch_details', return_value={
            'id': '42d00001', 'callsign': 'N711KW', 'aircraft_registration': 'N711KW'}):
        processor.update_flights_tracked()
    assert arrival_sources(processor) == [
        (EVENT_TRACKED_LANDED, ARRIVAL_SOURCE_INFERRED),
        (EVENT_TRACKED_ARRIVED_GATE, ARRIVAL_SOURCE_INFERRED),
    ]
    assert event_names(processor)[-1] == EVENT_TRACKED_LEFT_GATE
    assert '42c6e8e0' not in processor._tracked
    entry = processor._tracked['42d00001']
    assert entry['segment_state'] == SEGMENT_DEPARTED
    assert entry['completed_ids'] == ['42c6e8e0']
    assert entry['tracked_query'] == 'N711KW'


def test_ga_new_id_in_the_air_continues_the_same_flight(clock):
    """FR24 may give a flight a new id after a long gap: no events for that."""
    processor = make_processor()
    processor._tracked['42c6e8e0'] = ga_flight(altitude=4500, vertical_speed=0)
    run_cycles(processor, clock, 30)
    processor._client.get_flights.return_value = [
        feed_obj('42d00001', 'N711KW', callsign='N711KW', on_ground=0, altitude=4500)]
    with patch.object(FlightProcessor, '_fetch_details', return_value={
            'id': '42d00001', 'callsign': 'N711KW', 'aircraft_registration': 'N711KW'}):
        processor.update_flights_tracked()
    assert event_names(processor) == []
    assert processor._tracked['42d00001']['segment_state'] == SEGMENT_AIRBORNE


def test_registration_landed_then_new_id_arrives_and_leaves_gate():
    processor = make_processor()
    processor._tracked['old'] = live_flight(
        id='old', tracked_by='aircraft_registration', tracked_query='9V-SWB')
    processor._client.get_flights.return_value = [
        feed_obj('new', '9V-SWB', number='SQ328', callsign='SIA328', on_ground=0, altitude=2000)]
    with patch.object(FlightProcessor, '_fetch_details', return_value={
            'id': 'new', 'flight_number': 'SQ328', 'callsign': 'SIA328',
            'aircraft_registration': '9V-SWB'}):
        processor.update_flights_tracked()
    assert event_names(processor) == [EVENT_TRACKED_ARRIVED_GATE, EVENT_TRACKED_LEFT_GATE]
    assert arrival_sources(processor) == [(EVENT_TRACKED_ARRIVED_GATE, ARRIVAL_SOURCE_FR24)]
    assert processor._tracked['new']['segment_state'] == SEGMENT_AIRBORNE


def test_cruise_coverage_gap_without_eta_goes_stale_silently(clock):
    """Bay of Bengal gap at FL350: no events; after the ceiling, leave live quietly."""
    processor = make_processor()
    processor._tracked['f1'] = live_flight(
        id='f1', segment_state=SEGMENT_AIRBORNE, on_ground=0, altitude=35000,
        vertical_speed=0, time_real_arrival=None,
    )
    step = 600
    assert run_cycles(processor, clock, TRACKED_STALE_MAX_SECONDS // step, step=step) == []
    assert processor._tracked['f1']['tracked_type'] == 'live'
    assert run_cycles(processor, clock, 2, step=step) == []
    entry = processor._tracked['f1']
    assert entry['segment_state'] == SEGMENT_LOST
    assert entry['tracked_type'] == 'schedule'
    assert entry['completed_ids'] == ['f1']


@pytest.mark.parametrize(('eta_offset', 'stale_after'), [
    (1800, 1800 + TRACKED_STALE_AFTER_ARRIVAL),
    (-5 * 3600, TRACKED_STALE_MIN_SECONDS),
    (24 * 3600, TRACKED_STALE_MAX_SECONDS),
])
def test_stale_ceiling_follows_arrival_time(eta_offset, stale_after):
    flight = live_flight(missing_since=NOW, time_estimated_arrival=NOW + eta_offset)
    assert FlightProcessor._stale_at(flight) == NOW + stale_after
    flight = live_flight(missing_since=NOW, time_scheduled_arrival=NOW + eta_offset)
    assert FlightProcessor._stale_at(flight) == NOW + stale_after
    assert FlightProcessor._stale_at(live_flight(missing_since=NOW)) == NOW + TRACKED_STALE_MAX_SECONDS


def _fr24_details(live: bool, arrival=1_799_999_000, text='landed'):
    return {
        'status': {'live': live, 'generic': {'status': {'text': text, 'type': 'arrival'}}},
        'time': {'real': {'arrival': arrival}},
        'trail': [{'lat': 51.47, 'lng': -0.45, 'alt': 0, 'spd': 0}],
    }


def test_details_by_id_close_a_vanished_flight(clock):
    """#276 SQ306 at LHR: FR24 answers 'landed, not live' for the lost id."""
    processor = make_processor()
    processor._tracked['42bdbc1e'] = live_flight(
        id='42bdbc1e', flight_number='SQ306', callsign='SIA306', tracked_query='SQ306',
        segment_state=SEGMENT_AIRBORNE, on_ground=0, altitude=900, time_real_arrival=None,
    )
    processor._client.get_flight_details.return_value = _fr24_details(live=False)

    processor._client.get_flights.return_value = []
    for _ in range(TRACKED_MISSING_PROBE_DELAY // 60 + 2):
        processor.update_flights_tracked()
        clock.now += 60
    assert arrival_sources(processor) == [
        (EVENT_TRACKED_LANDED, ARRIVAL_SOURCE_FR24),
        (EVENT_TRACKED_ARRIVED_GATE, ARRIVAL_SOURCE_FR24),
    ]
    entry = processor._tracked['42bdbc1e']
    assert entry['time_real_arrival'] == 1_799_999_000
    assert entry['segment_state'] == SEGMENT_ARRIVED
    requested = processor._client.get_flight_details.call_args[0][0]
    assert requested.id == '42bdbc1e'


def test_details_landed_but_live_waits_for_gate(clock):
    processor = make_processor()
    processor._tracked['f1'] = live_flight(
        id='f1', segment_state=SEGMENT_AIRBORNE, on_ground=0, altitude=900, time_real_arrival=None,
    )
    processor._client.get_flight_details.return_value = _fr24_details(live=True)
    events = run_cycles(processor, clock, TRACKED_MISSING_PROBE_DELAY // 60 + 1)
    assert events == [EVENT_TRACKED_LANDED]
    assert run_cycles(processor, clock, ARRIVAL_FEED_MISS_THRESHOLD + 1) == [EVENT_TRACKED_ARRIVED_GATE]


def test_details_probe_is_throttled(clock):
    processor = make_processor()
    processor._tracked['f1'] = live_flight(
        id='f1', segment_state=SEGMENT_AIRBORNE, on_ground=0, altitude=35000, time_real_arrival=None,
    )
    processor._client.get_flight_details.return_value = _fr24_details(
        live=True, arrival=None, text='estimated')
    minutes = 60
    run_cycles(processor, clock, minutes)
    expected = (minutes * 60 - TRACKED_MISSING_PROBE_DELAY) // TRACKED_MISSING_PROBE_INTERVAL + 1
    assert processor._client.get_flight_details.call_count <= expected + 1
    assert processor._client.get_flight_details.call_count >= 2


def test_details_probe_skipped_while_endpoint_paused(clock):
    processor = make_processor()
    processor._tracked['f1'] = live_flight(
        id='f1', segment_state=SEGMENT_AIRBORNE, on_ground=0, altitude=35000, time_real_arrival=None,
    )
    with patch('custom_components.flightradar24.api.flight.endpoint_in_cooldown', return_value=True):
        run_cycles(processor, clock, 30)
    processor._client.get_flight_details.assert_not_called()


def test_finished_id_flying_again_resumes_quietly():
    """A finished segment whose id is airborne again was not over: no left_gate."""
    processor = make_processor()
    processor._tracked['ga1'] = {
        'id': 'ga1', 'aircraft_registration': 'N1', 'tracked_by': 'aircraft_registration',
        'tracked_query': 'N1', 'tracked_type': 'aircraft', 'segment_state': SEGMENT_ARRIVED,
        'completed_ids': ['ga1'],
    }
    processor._client.get_flights.return_value = [feed_obj('ga1', 'N1', on_ground=0, altitude=1500)]
    with patch.object(FlightProcessor, '_fetch_details', return_value={
            'id': 'ga1', 'callsign': 'N1', 'aircraft_registration': 'N1'}):
        processor.update_flights_tracked()
    entry = processor._tracked['ga1']
    assert entry['tracked_type'] == 'live'
    assert entry['segment_state'] == SEGMENT_AIRBORNE
    assert entry['completed_ids'] == []
    assert event_names(processor) == []


def test_post_arrival_live_flicker_does_not_repeat_gate_events():
    """SQ327-style: arrived, then same id briefly live again, then gone (#276)."""
    processor = make_processor()
    flight_id = '4257d6bf'
    registration = '9V-SWB'
    processor._tracked[flight_id] = live_flight(
        tracked_by='aircraft_registration', tracked_query=registration,
    )
    _miss_until_arrived(processor, flight_id)
    assert take_events(processor) == [EVENT_TRACKED_ARRIVED_GATE]
    stub = processor._tracked[flight_id]
    assert stub['tracked_type'] == 'aircraft'
    assert stub['completed_ids'] == [flight_id]

    # Same FR24 id reappears briefly on the ground (parked ADS-B).
    processor._client.get_flights.return_value = [feed_obj(flight_id, registration)]
    processor.update_flights_tracked()
    processor._client.get_flights.return_value = []
    processor.update_flights_tracked()
    processor.update_flights_tracked()
    assert event_names(processor) == []
    assert processor._tracked[flight_id]['segment_state'] == SEGMENT_ARRIVED


def test_new_flight_id_for_same_registration_can_leave_gate():
    """A later segment (new FR24 id) must still get left_gate."""
    processor = make_processor()
    registration = '9V-SWB'
    processor._tracked['oldseg'] = {
        'id': 'oldseg',
        'aircraft_registration': registration,
        'tracked_by': 'aircraft_registration',
        'tracked_query': registration,
        'tracked_type': 'aircraft',
        'segment_state': SEGMENT_ARRIVED,
        'completed_ids': ['oldseg'],
        'on_ground': 1,
    }
    processor._client.get_flights.return_value = [
        feed_obj('newseg', registration, number='SQ999', callsign='SIA999'),
    ]
    details = {
        'id': 'newseg',
        'aircraft_registration': registration,
        'flight_number': 'SQ999',
        'callsign': 'SIA999',
        'time_real_arrival': None,
    }
    with patch.object(FlightProcessor, '_fetch_details', return_value=details):
        processor.update_flights_tracked()
    assert event_names(processor) == [EVENT_TRACKED_LEFT_GATE]
    assert 'oldseg' not in processor._tracked
    entry = processor._tracked['newseg']
    assert entry['segment_state'] == SEGMENT_DEPARTED
    assert entry['completed_ids'] == ['oldseg']
    assert entry['tracked_query'] == registration


def test_parked_old_id_after_next_schedule_does_not_leave_gate(clock):
    """QF2051 (#276, 2.6.0): arrived → tomorrow's schedule → parked old id."""
    processor = make_processor()
    old_id, registration = '42b38a3a', 'VH-QOU'
    processor._tracked[old_id] = live_flight(
        id=old_id, flight_number='QF2051', callsign='QLK51D', tracked_query='QF2051',
        aircraft_registration=registration,
    )
    tomorrow = {
        'id': 'qf2051tmrw', 'flight_number': 'QF2051', 'callsign': 'QLK51D',
        'aircraft_registration': registration, 'tracked_type': 'schedule',
        'tracked_by': 'flight_number',
    }
    with patch.object(FlightProcessor, '_find_flight', return_value=dict(tomorrow)):
        events = run_cycles(processor, clock, ARRIVAL_FEED_MISS_THRESHOLD + 1)
    assert events == [EVENT_TRACKED_ARRIVED_GATE]
    entry = processor._tracked['qf2051tmrw']
    assert entry['segment_state'] == SEGMENT_SCHEDULED
    assert entry['completed_ids'] == [old_id]

    processor._client.get_flights.return_value = [
        feed_obj(old_id, registration, number='QF2051', callsign='QLK51D'),
    ]
    with patch.object(FlightProcessor, '_fetch_details', return_value={
            'id': old_id, 'flight_number': 'QF2051', 'callsign': 'QLK51D',
            'aircraft_registration': registration, 'time_real_arrival': 1_700_000_000}):
        processor.update_flights_tracked()
    assert EVENT_TRACKED_LEFT_GATE not in event_names(processor)
    assert list(processor._tracked) == ['qf2051tmrw']


def test_search_still_listing_finished_segment_is_ignored():
    """Phase 3: search returning the arrived id as live must not restart it."""
    processor = make_processor()
    processor._tracked['f1'] = live_flight(
        id='f1', tracked_type='schedule', segment_state=SEGMENT_ARRIVED, completed_ids=['f1'],
        aircraft_registration=None,
    )
    with patch.object(FlightProcessor, '_find_flight', return_value={
            'id': 'f1', 'flight_number': 'SQ327', 'tracked_type': 'live',
            'tracked_by': 'flight_number', 'on_ground': 1}):
        processor.update_flights_tracked()
    assert event_names(processor) == []
    assert processor._tracked['f1']['segment_state'] == SEGMENT_ARRIVED


def test_mid_taxi_feed_gap_does_not_fire_arrived_gate_immediately():
    """BA304: brief ADS-B gap while still taxiing must not mean arrived_gate."""
    processor = make_processor()
    flight_id = '428e13f9'
    processor._tracked[flight_id] = live_flight(
        id=flight_id,
        flight_number='BA304',
        callsign='BAW304',
        tracked_query='BA304',
        aircraft_registration='G-TTNA',
        ground_speed=25,
        time_real_arrival=None,
    )

    # One miss after landing: still taxiing.
    processor.update_flights_tracked()
    assert event_names(processor) == []
    assert processor._tracked[flight_id]['segment_state'] == SEGMENT_LANDED
    assert processor._tracked[flight_id]['arrival_feed_misses'] == 1

    # Reappear while taxiing clears the miss counter.
    processor._client.get_flights.return_value = [
        feed_obj(flight_id, 'G-TTNA', number='BA304', callsign='BAW304', ground_speed=18),
    ]
    details = {
        'id': flight_id,
        'flight_number': 'BA304',
        'callsign': 'BAW304',
        'aircraft_registration': 'G-TTNA',
        'time_real_arrival': None,
    }
    with patch.object(FlightProcessor, '_fetch_details', return_value=details):
        processor.update_flights_tracked()
    assert 'arrival_feed_misses' not in processor._tracked[flight_id]
    assert event_names(processor) == []

    # Parked (speed 0) then sustained absence → arrived_gate, never left_gate.
    processor._tracked[flight_id]['ground_speed'] = 0
    _miss_until_arrived(processor, flight_id)
    assert event_names(processor) == [EVENT_TRACKED_ARRIVED_GATE]
    assert ARRIVAL_FEED_MISS_THRESHOLD >= 2


def test_auto_cleanup_removes_arrived_flight():
    processor = make_processor(auto_cleanup=True)
    processor._tracked['f1'] = live_flight(id='f1')
    for _ in range(ARRIVAL_FEED_MISS_THRESHOLD + 2):
        processor.update_flights_tracked()
    assert event_names(processor) == [EVENT_TRACKED_ARRIVED_GATE]
    assert 'f1' not in processor._tracked


def test_flight_number_track_does_not_follow_airframe_to_next_sector():
    """SQ306 must not become SQ305 when the same REG turns around (#317)."""
    processor = make_processor()
    old_id = '41cceb13'
    new_id = '41cf5171'
    registration = '9V-SMK'
    processor._tracked[old_id] = live_flight(
        id=old_id,
        flight_number='SQ306',
        callsign='SIA306',
        tracked_query='SQ306',
        aircraft_registration=registration,
    )
    processor._client.get_flights.return_value = [
        feed_obj(new_id, registration, number='SQ305', callsign='SIA305', latitude=51.46,
                 longitude=-0.45, heading=270, ground_speed=18),
    ]
    processor.update_flights_tracked()

    assert new_id not in processor._tracked
    tracked = processor._tracked[old_id]
    assert tracked['flight_number'] == 'SQ306'
    assert 'aircraft_registration' not in tracked
    assert event_names(processor) == [EVENT_TRACKED_ARRIVED_GATE]


def test_airborne_flight_whose_airframe_flies_on_lands_late():
    """SQ306 lost on approach, then 9V-SMT flies SQ305: landing is not lost (#276)."""
    processor = make_processor()
    registration = '9V-SMT'
    processor._tracked['sq306'] = live_flight(
        id='sq306', flight_number='SQ306', callsign='SIA306', tracked_query='SQ306',
        aircraft_registration=registration, segment_state=SEGMENT_AIRBORNE, on_ground=0,
        altitude=900, time_real_arrival=None,
    )
    processor._client.get_flight_details.return_value = _fr24_details(live=False)
    processor._client.get_flights.return_value = [
        feed_obj('sq305', registration, number='SQ305', callsign='SIA305', on_ground=0),
    ]
    processor.update_flights_tracked()
    assert arrival_sources(processor) == [
        (EVENT_TRACKED_LANDED, ARRIVAL_SOURCE_FR24),
        (EVENT_TRACKED_ARRIVED_GATE, ARRIVAL_SOURCE_FR24),
    ]
    entry = processor._tracked['sq306']
    assert entry['flight_number'] == 'SQ306'
    assert entry['time_real_arrival'] == 1_799_999_000
    assert 'sq305' not in processor._tracked


def test_airframe_flies_on_without_fr24_answer_lands_inferred():
    processor = make_processor()
    registration = '9V-SMT'
    processor._tracked['sq306'] = live_flight(
        id='sq306', flight_number='SQ306', callsign='SIA306', tracked_query='SQ306',
        aircraft_registration=registration, segment_state=SEGMENT_AIRBORNE, on_ground=0,
        time_real_arrival=None, missing_probe_at=NOW,
    )
    processor._client.get_flights.return_value = [
        feed_obj('sq305', registration, number='SQ305', callsign='SIA305', on_ground=0),
    ]
    processor.update_flights_tracked()
    processor._client.get_flight_details.assert_called_once()
    assert arrival_sources(processor) == [
        (EVENT_TRACKED_LANDED, ARRIVAL_SOURCE_INFERRED),
        (EVENT_TRACKED_ARRIVED_GATE, ARRIVAL_SOURCE_INFERRED),
    ]


def test_departed_flight_whose_airframe_is_swapped_ends_silently():
    processor = make_processor()
    registration = '9V-SMT'
    processor._tracked['sq306'] = live_flight(
        id='sq306', flight_number='SQ306', callsign='SIA306', tracked_query='SQ306',
        aircraft_registration=registration, segment_state=SEGMENT_DEPARTED,
        time_real_arrival=None,
    )
    processor._client.get_flights.return_value = [
        feed_obj('other', registration, number='SQ999', callsign='SIA999'),
    ]
    processor.update_flights_tracked()
    assert event_names(processor) == []
    assert processor._tracked['sq306']['segment_state'] == SEGMENT_LOST


def test_two_entries_on_one_airframe_each_keep_their_service():
    """QF2051 + QF2052 on VH-QOU (#317): the hit goes to the matching entry."""
    processor = make_processor()
    registration = 'VH-QOU'
    processor._tracked['qf2051'] = live_flight(
        id='qf2051', flight_number='QF2051', callsign='QLK51D', tracked_query='QF2051',
        aircraft_registration=registration,
    )
    processor._tracked['QF2052'] = {
        'id': 'QF2052', 'flight_number': 'QF2052', 'callsign': 'QLK52D',
        'tracked_query': 'QF2052', 'tracked_by': 'flight_number', 'tracked_type': 'schedule',
        'segment_state': SEGMENT_SCHEDULED, 'aircraft_registration': registration,
    }
    processor._client.get_flights.return_value = [
        feed_obj('qf2052live', registration, number='QF2052', callsign='QLK52D'),
    ]
    with patch.object(FlightProcessor, '_fetch_details', return_value={
            'id': 'qf2052live', 'flight_number': 'QF2052', 'callsign': 'QLK52D',
            'aircraft_registration': registration, 'time_real_arrival': None}):
        processor.update_flights_tracked()
    assert event_names(processor) == [EVENT_TRACKED_ARRIVED_GATE, EVENT_TRACKED_LEFT_GATE]
    assert processor._tracked['qf2051']['flight_number'] == 'QF2051'
    assert processor._tracked['qf2051']['segment_state'] == SEGMENT_ARRIVED
    assert processor._tracked['qf2052live']['tracked_query'] == 'QF2052'
    assert 'QF2052' not in processor._tracked


def test_flight_number_track_allows_same_number_new_fr24_id():
    """Same service with a new FR24 id may still update by registration."""
    processor = make_processor()
    registration = '9V-SMK'
    processor._tracked['old306'] = live_flight(
        id='old306', flight_number='SQ306', callsign='SIA306', tracked_query='SQ306',
        aircraft_registration=registration, segment_state=SEGMENT_AIRBORNE, on_ground=0,
    )
    processor._client.get_flights.return_value = [
        feed_obj('new306', registration, number='SQ306', callsign='SIA306', on_ground=0,
                 altitude=35000),
    ]
    with patch.object(FlightProcessor, '_fetch_details', return_value={
            'id': 'new306', 'flight_number': 'SQ306', 'callsign': 'SIA306',
            'aircraft_registration': registration}):
        processor.update_flights_tracked()

    assert 'old306' not in processor._tracked
    assert processor._tracked['new306']['flight_number'] == 'SQ306'
    assert processor._tracked['new306']['tracked_by'] == 'flight_number'
    assert event_names(processor) == []


def test_flight_number_track_keeps_entry_when_details_missing_on_new_id():
    """Empty feed identity + failed details must not replace SQ237 (#317)."""
    processor = make_processor()
    registration = '9V-SMN'
    processor._tracked['sq237-old'] = live_flight(
        id='sq237-old', flight_number='SQ237', callsign='SIA237', tracked_query='SQ237',
        aircraft_registration=registration, segment_state=SEGMENT_AIRBORNE, on_ground=0,
    )
    processor._client.get_flights.return_value = [feed_obj('sq106-new', registration, on_ground=0)]

    with patch.object(FlightProcessor, '_fetch_details', return_value=None):
        processor.update_flights_tracked()

    assert 'sq106-new' not in processor._tracked
    tracked = processor._tracked['sq237-old']
    assert tracked['flight_number'] == 'SQ237'
    assert tracked['aircraft_registration'] == registration


def test_flight_number_track_rejects_next_sector_after_empty_feed_details():
    """Details revealing SQ106 must not replace tracked SQ237 on same REG."""
    processor = make_processor()
    registration = '9V-SMN'
    processor._tracked['sq237-old'] = live_flight(
        id='sq237-old', flight_number='SQ237', callsign='SIA237', tracked_query='SQ237',
        aircraft_registration=registration,
    )
    processor._client.get_flights.return_value = [feed_obj('sq106-new', registration)]
    details = {
        'id': 'sq106-new',
        'flight_number': 'SQ106',
        'callsign': 'SIA106',
        'aircraft_registration': registration,
    }
    with patch.object(FlightProcessor, '_fetch_details', return_value=details):
        processor.update_flights_tracked()

    assert 'sq106-new' not in processor._tracked
    tracked = processor._tracked['sq237-old']
    assert tracked['flight_number'] == 'SQ237'
    assert 'aircraft_registration' not in tracked
    assert event_names(processor) == [EVENT_TRACKED_ARRIVED_GATE]


def test_search_uses_tracked_query_not_current_fields():
    processor = make_processor()
    processor._tracked['x'] = {
        'id': 'x', 'flight_number': 'SQ305', 'tracked_query': 'SQ306',
        'tracked_by': 'flight_number', 'tracked_type': 'schedule',
        'segment_state': SEGMENT_SCHEDULED,
    }
    with patch.object(FlightProcessor, '_find_flight', return_value=None) as find:
        processor.update_flights_tracked()
    find.assert_called_once_with('SQ306')


def test_remove_track_by_query():
    processor = make_processor()
    processor._tracked['x'] = {'id': 'x', 'flight_number': 'SQ305', 'tracked_query': 'SQ306'}
    assert processor.remove_track('sq306')['id'] == 'x'
    assert processor._tracked == {}


def test_add_track_stores_query_and_state():
    processor = make_processor()
    with patch.object(FlightProcessor, '_find_flight', return_value={
            'id': 'EI387', 'flight_number': 'EI387', 'tracked_type': 'schedule',
            'tracked_by': 'flight_number'}):
        processor.add_track('ei387')
    entry = processor._tracked['EI387']
    assert entry['tracked_query'] == 'EI387'
    assert entry['segment_state'] == SEGMENT_SCHEDULED


@pytest.mark.parametrize(('fields', 'state'), [
    ({'tracked_type': 'schedule'}, SEGMENT_SCHEDULED),
    ({'tracked_type': 'aircraft'}, None),
    ({'tracked_type': 'live', 'on_ground': 0}, SEGMENT_AIRBORNE),
    ({'tracked_type': 'live', 'on_ground': 1}, SEGMENT_DEPARTED),
    ({'tracked_type': 'live', 'on_ground': 1, 'time_real_arrival': 1_700_000_000}, SEGMENT_LANDED),
])
def test_restored_entry_gets_query_and_state(fields, state):
    """flights_recorded / pre-segment saves: state follows what the record shows."""
    processor = make_processor()
    processor.set_tracked({'f1': {
        'id': 'f1', 'flight_number': 'SQ327', 'callsign': 'SIA327', 'tracked_by': 'callsign',
        **fields,
    }})
    entry = processor._tracked['f1']
    assert entry['segment_state'] == state
    assert entry['tracked_query'] == 'SIA327'


def test_stuck_live_flight_from_2_7_0_leaves_live_after_restore(clock):
    """#371 entry restored from 2.7.0 (live forever) is no longer stuck."""
    processor = make_processor()
    processor.set_tracked({'42c6e8e0': {
        'id': '42c6e8e0', 'callsign': 'N711KW', 'aircraft_registration': 'N711KW',
        'tracked_by': 'aircraft_registration', 'tracked_type': 'live', 'on_ground': 0,
        'altitude': 375, 'vertical_speed': -576, 'was_airborne': True, 'has_landed': False,
        'gate_arrived_sent': False, 'landed_event_sent': False,
    }})
    step = 600
    assert run_cycles(processor, clock, TRACKED_STALE_MAX_SECONDS // step + 2, step=step) == []
    entry = processor._tracked['42c6e8e0']
    assert entry['tracked_type'] == 'aircraft'
    assert entry['segment_state'] == SEGMENT_LOST


def test_scheduled_flight_cancellation_fires_once():
    """#378: cancelled schedule from FR24 ends the segment with cancelled."""
    processor = make_processor()
    processor._tracked['f1'] = {
        'id': 'f1', 'flight_number': 'LH123', 'callsign': 'DLH123',
        'tracked_by': 'flight_number', 'tracked_query': 'LH123',
        'tracked_type': 'schedule', 'segment_state': SEGMENT_SCHEDULED,
    }
    cancelled = {
        'id': 'f1', 'flight_number': 'LH123', 'callsign': 'DLH123',
        'tracked_type': 'schedule', 'tracked_by': 'flight_number',
        'status': {
            'text': 'cancelled',
            'generic': {'status': {'text': 'cancelled', 'type': 'cancelled'}},
        },
    }
    with patch.object(FlightProcessor, '_find_flight', return_value=dict(cancelled)):
        processor.update_flights_tracked()
        processor.update_flights_tracked()

    assert take_events(processor) == [EVENT_TRACKED_CANCELLED]
    assert processor._tracked['f1']['segment_state'] == SEGMENT_CANCELLED
    assert processor._tracked['f1']['completed_ids'] == ['f1']


def test_live_details_probe_detects_cancellation(clock):
    """A vanished airborne flight whose FR24 details say cancelled is cancelled."""
    processor = make_processor()
    processor._tracked['f1'] = live_flight(
        id='f1', segment_state=SEGMENT_AIRBORNE, on_ground=0, altitude=900,
        time_real_arrival=None,
    )
    processor._client.get_flight_details.return_value = {
        'status': {
            'live': False,
            'generic': {'status': {'text': 'canceled', 'type': 'canceled'}},
        },
        'trail': [],
    }
    events = run_cycles(processor, clock, TRACKED_MISSING_PROBE_DELAY // 60 + 2)
    assert events == [EVENT_TRACKED_CANCELLED]
    assert processor._tracked['f1']['segment_state'] == SEGMENT_CANCELLED


def test_live_feed_details_cancellation_fires_once():
    processor = make_processor()
    processor._tracked['f1'] = live_flight(
        id='f1', segment_state=SEGMENT_DEPARTED, on_ground=1, time_real_arrival=None,
    )
    processor._client.get_flights.return_value = [
        feed_obj('f1', '9V-SWB', number='SQ327', callsign='SIA327'),
    ]
    details = {
        'id': 'f1', 'flight_number': 'SQ327', 'callsign': 'SIA327',
        'aircraft_registration': '9V-SWB',
        'status': {'text': 'cancelled'},
    }
    with patch.object(FlightProcessor, '_fetch_details', return_value=details):
        processor.update_flights_tracked()
        processor.update_flights_tracked()
    assert take_events(processor) == [EVENT_TRACKED_CANCELLED]
    assert processor._tracked['f1']['segment_state'] == SEGMENT_CANCELLED
