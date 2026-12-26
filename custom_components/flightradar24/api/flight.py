import re
from typing import Any, Optional
from enum import Enum
from time import time
from random import randint
from .client import FlightRadarClient, endpoint_in_cooldown
from FlightRadarAPI import Flight, Entity
from .helper import to_int, to_float, get_value, normalize_url, within_search_position_rounding
from .event import EventManager
from ..const import (
    EVENT_ENTRY,
    EVENT_EXIT,
    EVENT_AREA_LANDED,
    EVENT_AREA_TOOK_OFF,
    EVENT_TRACKED_LANDED,
    EVENT_TRACKED_TOOK_OFF,
    EVENT_MOST_TRACKED_NEW,
    EVENT_TRACKED_ARRIVED_GATE,
    EVENT_TRACKED_LEFT_GATE,
    EVENT_TRACKED_CANCELLED,
    COORDINATES_MAX_POINTS,
    ARRIVAL_FEED_MISS_THRESHOLD,
    TAXI_ARRIVAL_MAX_SPEED,
    TRACKED_MISSING_PROBE_DELAY,
    TRACKED_MISSING_PROBE_INTERVAL,
    TRACKED_STALE_AFTER_ARRIVAL,
    TRACKED_STALE_MIN_SECONDS,
    TRACKED_STALE_MAX_SECONDS,
    TRACKED_COMPLETED_IDS_MAX,
)
import pycountry


def is_helicopter(flight) -> bool:
    def get_val(key):
        return str(
            flight.get(key, "")
            if isinstance(flight, dict)
            else getattr(flight, key, "") or ""
        )

    callsign = get_val("callsign")
    model = get_val("aircraft_model")
    code = get_val("aircraft_code")

    if re.match(
        (
            r"^(LIFELN|POLICE|MEDIC|LL|HELI|SAR|SGR|ZULU|SLAYR|CRNGE|"
            r"VORTX|SHARK|REAPER|APACHE|FIRE|RESCUE|PNTHR|VICTR|CHX|"
            r"NHC|UKP|NPAS|AAC|AMBUSH|BARON|ARCTIC|COAST|KUST|RAINBOW|"
            r"SAMU|DRAG|PEGASO|HEMS)"
        ),
        callsign,
        re.IGNORECASE,
    ):
        return True

    if re.search(
        (
            r"(HELICOPTER|EUROCOPTER|ROBINSON|AGUSTA|BELL\s|SIKORSKY|"
            r"AEROSPATIALE|MD\sHELICOPTERS|GUIMBAL|KAMOV|LEONARDO|"
            r"WESTLAND|APACHE|CHINOOK|GAZELLE|MERLIN|WILDCAT|LYNX|"
            r"PUMA|BOEING\sAH|AH\-64)"
        ),
        model,
        re.IGNORECASE,
    ):
        return True

    if re.match(
        (
            r"^(R22|R44|R66|EC|AS[35]|H1[23467]|H6[045]|H47|AW|"
            r"B[0245]|UH|CH|A1[0-9]|H500|MI[0-9]|NH90|SK[0-9]|"
            r"EH10|LYNX|G2CA|S76|S92|EC45)"
        ),
        code,
        re.IGNORECASE,
    ):
        return True

    return False


def get_country_code(code: Optional[str]) -> Optional[str]:
    if code is None or len(code) == 2:
        return code

    country = pycountry.countries.get(alpha_3=code)

    return country.alpha_2 if country is not None else code


class FlightType(Enum):
    TRACKED = 1
    IN_AREA = 2


# segment_state of a tracked entry: one FR24 flight id from gate to gate.
# Each tracked event fires on exactly one transition of it:
#   scheduled -left_gate-> departed -took_off-> airborne -landed-> landed
#   -arrived_gate-> arrived. `lost` ends a segment without events.
SEGMENT_SCHEDULED = 'scheduled'
SEGMENT_DEPARTED = 'departed'
SEGMENT_AIRBORNE = 'airborne'
SEGMENT_LANDED = 'landed'
SEGMENT_ARRIVED = 'arrived'
SEGMENT_CANCELLED = 'cancelled'
SEGMENT_LOST = 'lost'
SEGMENT_IN_PROGRESS = (SEGMENT_DEPARTED, SEGMENT_AIRBORNE, SEGMENT_LANDED)
SEGMENT_FINISHED = (SEGMENT_ARRIVED, SEGMENT_CANCELLED, SEGMENT_LOST)

# arrival_source of landed / arrived_gate events: FR24 reported the landing
# (live feed or details by id), or it follows from the airframe flying on.
ARRIVAL_SOURCE_FR24 = 'fr24'
ARRIVAL_SOURCE_INFERRED = 'inferred'


class FlightProcessor:
    __slots__ = ('_in_area', '_tracked', '_most_tracked', '_entered', '_exited', '_min_altitude', '_max_altitude',
                 '_point', '_client', '_bounds', '_event_manager', '_auto_cleanup', '_raw_in_area_count',
                 '_raw_tracked_feed_count')

    def __init__(
            self,
            client: FlightRadarClient,
            event_manager: EventManager,
            min_altitude: int,
            max_altitude: int,
            point: Entity,
            bounds: str,
            auto_cleanup: bool = False,
    ) -> None:
        self._min_altitude = min_altitude
        self._max_altitude = max_altitude
        self._point = point
        self._client = client
        self._bounds = bounds
        self._event_manager = event_manager
        self._auto_cleanup = auto_cleanup
        self._in_area: dict[str, dict[str, Any]] | None = None
        self._tracked: dict[str, dict[str, Any]] = {}
        self._most_tracked: dict[str, dict[str, Any]] | None = None
        self._entered: list[dict[str, Any]] = []
        self._exited: list[dict[str, Any]] = []
        self._raw_in_area_count: int = 0
        # None: this cycle did not ask the live registration feed.
        self._raw_tracked_feed_count: int | None = None

    @property
    def client(self) -> FlightRadarClient:
        return self._client

    @property
    def raw_in_area_count(self) -> int:
        return self._raw_in_area_count

    @property
    def raw_tracked_feed_count(self) -> int | None:
        return self._raw_tracked_feed_count

    @property
    def bounds(self) -> str:
        return self._bounds

    @property
    def latitude(self) -> float | None:
        return self._point.latitude

    @property
    def longitude(self) -> float | None:
        return self._point.longitude

    def update_client(self, client: FlightRadarClient) -> None:
        self._client = client

    @property
    def tracked(self) -> dict[str, dict[str, Any]]:
        return self._tracked

    @property
    def tracked_list(self) -> list[dict[str, Any]]:
        return list(self._tracked.values()) if self._tracked else []

    @property
    def in_area_list(self) -> list[dict[str, Any]]:
        return list(self._in_area.values()) if self._in_area else []

    @property
    def most_tracked_enabled(self) -> bool:
        return self._most_tracked is not None

    @property
    def most_tracked_list(self) -> list[dict[str, Any]]:
        return list(self._most_tracked.values()) if self._most_tracked else []

    @property
    def entered_list(self) -> list[dict[str, Any]]:
        return self._entered

    @property
    def exited_list(self) -> list[dict[str, Any]]:
        return self._exited

    def clear_area(self) -> None:
        """Drop area lists without exit events.

        ``_in_area is None`` is the first-run flag, so the next bounds fetch
        does not emit ENTRY for every aircraft already overhead.
        """
        self._in_area = None
        self._entered = []
        self._exited = []
        self._raw_in_area_count = 0

    def clear_live_data(self) -> None:
        self._in_area = {}
        # None means "most tracked was never switched on" - clearing live data
        # must not turn the sensor on by accident.
        self._most_tracked = {} if self._most_tracked is not None else None
        self._entered = []
        self._exited = []
        self._tracked = {key: {
            'aircraft_registration': value.get('aircraft_registration'),
            'flight_number': value.get('flight_number'),
            'callsign': value.get('callsign'),
            'tracked_by': value.get('tracked_by'),
            'tracked_query': value.get('tracked_query'),
        } for key, value in self._tracked.items()}

    def clear_tracked(self) -> None:
        self._tracked = {}

    def set_tracked(self, tracked: dict[str, dict[str, Any]]) -> None:
        self._tracked = {key: self._normalize_tracked(value) for key, value in tracked.items()}

    def enable_most_tracked(self) -> None:
        self._most_tracked = {}

    def disable_most_tracked(self) -> None:
        self._most_tracked = None

    def add_track(self, number: str) -> dict | None:
        query = number.upper()
        found = self._find_flight(query)
        if not found:
            return None
        found['tracked_query'] = query.strip()
        found['segment_state'] = self._default_state(found)
        found = {found.get('id'): found}
        self._tracked = (self._tracked | found) if self._tracked else found

        return found

    def remove_track(self, number: str) -> dict | None:
        number = number.upper().strip()
        for flight_id, flight in self._tracked.items():
            if number == flight.get('tracked_query'):
                return self._tracked.pop(flight_id)
        for flight_id, flight in self._tracked.items():
            if (number == flight.get('aircraft_registration') or
                    number == flight.get('flight_number') or
                    number == flight.get('callsign')):
                return self._tracked.pop(flight_id)
        return None

    def update_flights_in_area(self) -> None:
        self._entered = []
        self._exited = []
        flights = self._client.get_flights(bounds=self._bounds)
        # Unfiltered count for the session guard (see coordinator) - altitude
        # filtering below must not hide traffic from the empty-session detection.
        self._raw_in_area_count = len(flights)

        is_first_run = self._in_area is None
        self._in_area = self._in_area or {}

        if not is_first_run:
            for key in set(self._in_area) - {f.id for f in flights}:
                exited = self._in_area.pop(key)
                self._exited.append(exited)
                self._event_manager.add_event(EVENT_EXIT, exited)

        for obj in flights:
            altitude = to_int(obj.altitude)
            # An unknown altitude is not a reason to drop the flight from the area.
            if altitude is None or self._min_altitude <= altitude <= self._max_altitude:
                is_new_flight = not is_first_run and obj.id not in self._in_area
                flight = self._update_flights_data(obj, self._in_area.get(obj.id, {}), FlightType.IN_AREA)
                if flight:
                    self._in_area[flight['id']] = flight
                    if is_new_flight:
                        self._entered.append(flight)
                        self._event_manager.add_event(EVENT_ENTRY, flight)

    # Tracked keys that belong to the entry, not to one FR24 payload: they are
    # carried onto every new record of the same entry.
    _TRACKED_META_KEYS = ('tracked_by', 'tracked_query', 'completed_ids')
    _MISSING_KEYS = ('arrival_feed_misses', 'missing_since', 'missing_probe_at')

    def _fire_tracked(self, event: str, flight: dict[str, Any], **extra: Any) -> None:
        # Events are fired after the cycle; the entry keeps changing until then.
        self._event_manager.add_event(event, {**flight, **extra})

    @staticmethod
    def _status_fields(source: Any) -> dict[str, Any]:
        """Normalize the FR24 status block shared by details and search rows."""
        if not isinstance(source, dict):
            return {}
        status = source.get('status')
        fields: dict[str, Any] = {}
        if isinstance(status, dict):
            fields['status'] = (get_value(status, ['generic', 'status', 'text'])
                                or status.get('text'))
            fields['status_text'] = status.get('text')
            fields['status_type'] = (get_value(status, ['generic', 'status', 'type'])
                                     or status.get('type'))
            fields['status_icon'] = status.get('icon')
        elif isinstance(status, str):
            fields['status'] = status
        for key in ('status_text', 'status_type', 'status_icon'):
            if source.get(key) is not None:
                fields[key] = source[key]
        return {key: value for key, value in fields.items() if value is not None}

    @classmethod
    def _is_cancelled(cls, flight: dict[str, Any]) -> bool:
        normalized = cls._status_fields(flight)
        values = [
            normalized.get('status'),
            normalized.get('status_text'),
            normalized.get('status_type'),
            normalized.get('status_icon'),
            flight.get('status_text'),
            flight.get('status_type'),
            flight.get('status_icon'),
        ]
        return any(isinstance(value, str) and 'cancel' in value.lower() for value in values)

    def _mark_cancelled(self, flight: dict[str, Any]) -> None:
        for name in self._MISSING_KEYS + ('live_attempt',):
            flight.pop(name, None)
        flight['segment_state'] = SEGMENT_CANCELLED
        flight_id = flight.get('id')
        if flight_id:
            completed = [i for i in flight.get('completed_ids') or [] if i != flight_id]
            flight['completed_ids'] = (completed + [flight_id])[-TRACKED_COMPLETED_IDS_MAX:]
        self._fire_tracked(EVENT_TRACKED_CANCELLED, flight)

    @staticmethod
    def _flight_stub(flight_id: str, latitude=None, longitude=None) -> Flight:
        data = [None] * 20
        data[1] = latitude
        data[2] = longitude
        data[13] = []
        return Flight(flight_id, data)

    @staticmethod
    def _derive_query(flight: dict[str, Any]) -> str | None:
        """What the user asked to track; saved before tracked_query, it is the tracked_by field."""
        query = flight.get('tracked_query') or flight.get(flight.get('tracked_by') or '')
        return str(query).strip().upper() if query else None

    @staticmethod
    def _initial_state(flight: dict[str, Any]) -> str | None:
        """No prior segment, so on_ground and arrival time are the only evidence."""
        ground = to_int(flight.get('on_ground'))
        if ground == 0:
            return SEGMENT_AIRBORNE
        if ground == 1:
            if flight.get('time_real_arrival') is not None:
                return SEGMENT_LANDED
            return SEGMENT_DEPARTED
        return None

    @classmethod
    def _default_state(cls, flight: dict[str, Any]) -> str | None:
        if flight.get('tracked_type') == 'schedule':
            return SEGMENT_SCHEDULED
        if flight.get('tracked_type') == 'live':
            return cls._initial_state(flight)
        return None

    @classmethod
    def _normalize_tracked(cls, flight: dict[str, Any]) -> dict[str, Any]:
        """Fill tracked_query / segment_state of an entry restored without them."""
        flight = dict(flight)
        query = cls._derive_query(flight)
        if query:
            flight['tracked_query'] = query
        if 'segment_state' not in flight:
            flight['segment_state'] = cls._default_state(flight)
        return flight

    @staticmethod
    def _identity_keys(*values: Any) -> set[str]:
        return {str(value).strip().upper() for value in values if value}

    @classmethod
    def _number_track_identities(cls, flight: dict[str, Any]) -> set[str]:
        return cls._identity_keys(flight.get('flight_number'), flight.get('callsign'))

    @classmethod
    def _feed_identities(cls, obj: Flight) -> set[str]:
        return cls._identity_keys(
            getattr(obj, 'number', None),
            getattr(obj, 'callsign', None),
            getattr(obj, 'flight_number', None),
        )

    @staticmethod
    def _is_number_tracked(entry: dict[str, Any]) -> bool:
        return entry.get('tracked_by') in ('flight_number', 'callsign')

    @classmethod
    def _expected_identities(cls, entry: dict[str, Any]) -> set[str]:
        """Identities a number/callsign entry accepts: the query plus its pair.

        The registration only tells where to look for the live position; the
        service is what the user asked for, so SQ306 never becomes SQ305 (#317).
        """
        known = cls._number_track_identities(entry)
        query = entry.get('tracked_query')
        if not query:
            return known
        return known | {query} if query in known else {query}

    @staticmethod
    def _ready_for_gate_arrival(flight: dict[str, Any]) -> bool:
        """Whether absence from the live feed after landing means arrived_gate.

        *flight* must already include the current miss in arrival_feed_misses.
        Brief mid-taxi ADS-B gaps after landing must not fire arrived_gate
        (#317 BA304). High last ground speed needs a longer absence; airline
        time_real_arrival uses the base threshold (stale taxi speed is common).
        """
        misses = int(flight.get('arrival_feed_misses') or 0)
        needed = ARRIVAL_FEED_MISS_THRESHOLD
        if flight.get('time_real_arrival') is None:
            speed = to_int(flight.get('ground_speed'))
            if speed is not None and speed > TAXI_ARRIVAL_MAX_SPEED:
                needed = ARRIVAL_FEED_MISS_THRESHOLD + 2
        return misses >= needed

    def _start_segment(
            self,
            flight: dict[str, Any],
            previous_type: str | None,
            previous_state: str | None,
    ) -> None:
        """left_gate fires only when the previous segment was waiting, so a live id change is not a departure."""
        waiting = (previous_type in ('schedule', 'aircraft')
                   or previous_state in (SEGMENT_SCHEDULED,) + SEGMENT_FINISHED)
        if not waiting:
            flight['segment_state'] = self._initial_state(flight)
            return
        airborne = to_int(flight.get('on_ground')) == 0
        flight['segment_state'] = SEGMENT_AIRBORNE if airborne else SEGMENT_DEPARTED
        self._fire_tracked(EVENT_TRACKED_LEFT_GATE, flight)

    def _observe_segment(self, flight: dict[str, Any], last_on_ground) -> None:
        state = flight.get('segment_state')
        if state is None:
            flight['segment_state'] = self._initial_state(flight)
            return
        ground = to_int(flight.get('on_ground'))
        if ground == 0:
            flight['segment_state'] = SEGMENT_AIRBORNE
            if state in (SEGMENT_DEPARTED, SEGMENT_LANDED) and to_int(last_on_ground) == 1:
                self._fire_tracked(EVENT_TRACKED_TOOK_OFF, flight)
        elif ground == 1 and state == SEGMENT_AIRBORNE:
            flight['segment_state'] = SEGMENT_LANDED
            self._fire_tracked(EVENT_TRACKED_LANDED, flight, arrival_source=ARRIVAL_SOURCE_FR24)

    def _finish_segment(
            self,
            key: str,
            flight: dict[str, Any],
            flight_ids: set,
            *,
            arrived: bool,
            source: str = ARRIVAL_SOURCE_FR24,
    ) -> None:
        """*source* records how the landing is known; a `landed` segment was already reported by FR24."""
        flight = dict(flight)
        for name in self._MISSING_KEYS + ('live_attempt',):
            flight.pop(name, None)
        if arrived:
            if flight.get('segment_state') == SEGMENT_AIRBORNE:
                flight['segment_state'] = SEGMENT_LANDED
                self._fire_tracked(EVENT_TRACKED_LANDED, flight, arrival_source=source)
            else:
                source = ARRIVAL_SOURCE_FR24
            flight['segment_state'] = SEGMENT_ARRIVED
            self._fire_tracked(EVENT_TRACKED_ARRIVED_GATE, flight, arrival_source=source)
        else:
            flight['segment_state'] = SEGMENT_LOST
        flight_id = flight.get('id')
        if flight_id:
            completed = [i for i in flight.get('completed_ids') or [] if i != flight_id]
            flight['completed_ids'] = (completed + [flight_id])[-TRACKED_COMPLETED_IDS_MAX:]

        if self._auto_cleanup:
            self._tracked.pop(key, None)
            flight_ids.discard(key)
            return

        if flight.get('tracked_by') == 'aircraft_registration':
            # FR24 search has no schedule for a registration, so the next service is found only when it is live.
            stub = {
                'id': flight_id,
                'latitude': flight.get('latitude'),
                'longitude': flight.get('longitude'),
                'altitude': flight.get('altitude'),
                'aircraft_icao_24bit': flight.get('aircraft_icao_24bit'),
                'on_ground': flight.get('on_ground'),
                'aircraft_category': flight.get('aircraft_category'),
                'aircraft_registration': flight.get('aircraft_registration'),
                'aircraft_photo_small': flight.get('aircraft_photo_small'),
                'aircraft_photo_medium': flight.get('aircraft_photo_medium'),
                'aircraft_photo_large': flight.get('aircraft_photo_large'),
                'aircraft_model': flight.get('aircraft_model'),
                'aircraft_code': flight.get('aircraft_code'),
                'airline': flight.get('airline'),
                'airline_short': flight.get('airline_short'),
                'airline_iata': flight.get('airline_iata'),
                'airline_icao': flight.get('airline_icao'),
                'airport_origin_name': flight.get('airport_destination_name'),
                'airport_origin_code_iata': flight.get('airport_destination_code_iata'),
                'airport_origin_code_icao': flight.get('airport_destination_code_icao'),
                'airport_origin_country_name': flight.get('airport_destination_country_name'),
                'airport_origin_country_code': flight.get('airport_destination_country_code'),
                'airport_origin_city': flight.get('airport_destination_city'),
                'airport_origin_timezone_offset': flight.get('airport_destination_timezone_offset'),
                'airport_origin_timezone_abbr': flight.get('airport_destination_timezone_abbr'),
                'airport_origin_terminal': None,
                'airport_origin_gate': None,
                'airport_origin_baggage': None,
                'airport_origin_latitude': flight.get('airport_destination_latitude'),
                'airport_origin_longitude': flight.get('airport_destination_longitude'),
                'time_real_arrival': flight.get('time_real_arrival'),
                'tracked_by': 'aircraft_registration',
                'tracked_type': 'aircraft',
                'tracked_query': flight.get('tracked_query'),
                'segment_state': flight['segment_state'],
                'completed_ids': flight.get('completed_ids'),
            }
            self._tracked[key] = stub
            flight_ids.discard(key)
            return

        # Flight number / callsign: the next segment is found by search
        # (phase 3); the airframe may fly anything else meanwhile.
        flight.pop('aircraft_registration', None)
        flight['tracked_type'] = 'schedule'
        self._tracked[key] = flight

    @staticmethod
    def _arrival_status(details: Any) -> tuple[bool, bool | None, Any]:
        """Landed when FR24 reports an arrival time, a landed status, or a trail ending at altitude 0."""
        if not isinstance(details, dict):
            return False, None, None
        live = get_value(details, ['status', 'live'])
        text = str(get_value(details, ['status', 'generic', 'status', 'text']) or '').lower()
        kind = str(get_value(details, ['status', 'generic', 'status', 'type']) or '').lower()
        real_arrival = get_value(details, ['time', 'real', 'arrival'])
        landed = real_arrival is not None or (text == 'landed' and kind in ('', 'arrival'))
        if not landed and live is False:
            trail = details.get('trail') or []
            newest = trail[0] if trail and isinstance(trail[0], dict) else {}
            landed = to_int(newest.get('alt')) == 0
        return landed, live if isinstance(live, bool) else None, real_arrival

    def _probe_arrival(self, flight: dict[str, Any], missing_for: float, now: float) -> str | None:
        """'landed' while the details still say live, 'arrived' once they do not."""
        if missing_for < TRACKED_MISSING_PROBE_DELAY:
            return None
        probed_at = flight.get('missing_probe_at')
        if probed_at is not None and now - probed_at < TRACKED_MISSING_PROBE_INTERVAL:
            return None
        if not flight.get('id') or endpoint_in_cooldown('get_flight_details'):
            return None
        flight['missing_probe_at'] = now
        try:
            details = self._client.get_flight_details(self._flight_stub(flight['id']))
        except Exception:
            # Client already logged and opened the endpoint cooldown.
            return None
        landed, live, real_arrival = self._arrival_status(details)
        if real_arrival is not None:
            flight['time_real_arrival'] = real_arrival
        if self._is_cancelled(self._status_fields(details)):
            return 'cancelled'
        if not landed:
            return None
        return 'landed' if live else 'arrived'

    @staticmethod
    def _stale_at(flight: dict[str, Any]) -> float:
        since = flight['missing_since']
        latest = since + TRACKED_STALE_MAX_SECONDS
        arrival = to_int(flight.get('time_estimated_arrival') or flight.get('time_scheduled_arrival'))
        if arrival is None:
            return latest
        return min(latest, max(since + TRACKED_STALE_MIN_SECONDS, arrival + TRACKED_STALE_AFTER_ARRIVAL))

    def _on_tracked_live_missing(
            self,
            key: str,
            flight: dict[str, Any],
            flight_ids: set,
            now: float,
    ) -> None:
        if flight.get('live_attempt'):
            flight = dict(flight)
            del flight['live_attempt']
            flight.setdefault('missing_since', now)
            self._tracked[key] = flight
            flight_ids.discard(key)
            return

        if flight.get('tracked_type') != 'live':
            if flight.get('tracked_type') == 'aircraft':
                flight_ids.discard(key)
            return

        flight = dict(flight)
        flight.setdefault('missing_since', now)
        self._tracked[key] = flight
        missing_for = now - flight['missing_since']
        state = flight.get('segment_state')

        # Still airborne when last seen: a coverage gap (Bay of Bengal, #315)
        # or a landing below coverage (#371). Only evidence ends the segment.
        if state == SEGMENT_CANCELLED:
            flight_ids.discard(key)
            return

        if state == SEGMENT_AIRBORNE:
            probe = None
            if flight.get('time_real_arrival') is None:
                probe = self._probe_arrival(flight, missing_for, now)
            if probe == 'cancelled':
                self._mark_cancelled(flight)
                self._tracked[key] = flight
                flight_ids.discard(key)
                return
            if probe == 'arrived':
                self._finish_segment(key, flight, flight_ids, arrived=True)
                return
            if probe == 'landed' or flight.get('time_real_arrival') is not None:
                flight['segment_state'] = state = SEGMENT_LANDED
                self._fire_tracked(EVENT_TRACKED_LANDED, flight, arrival_source=ARRIVAL_SOURCE_FR24)

        # Post-landing ADS-B gaps mid-taxi look like "gone from feed" but the
        # aircraft is still moving to the gate (BA304 / #317). Wait for a
        # sustained absence; high last ground speed needs a longer absence.
        if state == SEGMENT_LANDED:
            flight['arrival_feed_misses'] = int(flight.get('arrival_feed_misses') or 0) + 1
            if self._ready_for_gate_arrival(flight):
                self._finish_segment(key, flight, flight_ids, arrived=True)
                return

        if now >= self._stale_at(flight):
            self._finish_segment(key, flight, flight_ids, arrived=False)
            return
        flight_ids.discard(key)

    def _on_airframe_reassigned(self, key: str, flight: dict[str, Any], flight_ids: set) -> None:
        """The airframe flies another service: this entry's segment is over."""
        state = flight.get('segment_state')
        source = ARRIVAL_SOURCE_FR24
        if state == SEGMENT_AIRBORNE and flight.get('time_real_arrival') is None:
            flight = dict(flight)
            flight.pop('missing_probe_at', None)
            # The segment ends either way; FR24 only confirms how it ended.
            if self._probe_arrival(flight, TRACKED_MISSING_PROBE_DELAY, time()) is None:
                source = ARRIVAL_SOURCE_INFERRED
        self._finish_segment(key, flight, flight_ids, arrived=state != SEGMENT_DEPARTED, source=source)

    @staticmethod
    def _consume(reg_to_keys: dict[str, list[str]], registration, key: str) -> None:
        keys = reg_to_keys.get(registration)
        if keys and key in keys:
            keys.remove(key)

    def _apply_tracked_live(
            self,
            key: str,
            entry: dict[str, Any],
            obj: Flight,
            reg_to_keys: dict[str, list[str]],
            flight_ids: set,
            seen_queries: set,
    ) -> bool:
        """Apply one live feed hit to *entry*; False lets another entry try it."""
        registration = getattr(obj, 'registration', None)
        state = entry.get('segment_state')
        completed = list(entry.get('completed_ids') or [])
        resumed = obj.id in completed
        if resumed and to_int(obj.on_ground) != 0:
            # Parked aircraft still transmitting on a finished segment (#276).
            self._consume(reg_to_keys, registration, key)
            return True

        new_segment = (entry.get('id') != obj.id
                       or state in (SEGMENT_SCHEDULED,) + SEGMENT_FINISHED)
        in_progress = entry.get('tracked_type') == 'live' and state in SEGMENT_IN_PROGRESS
        number_tracked = new_segment and self._is_number_tracked(entry)
        feed_identities = self._feed_identities(obj)
        expected = self._expected_identities(entry)
        if number_tracked and feed_identities and not feed_identities & expected:
            if in_progress:
                self._consume(reg_to_keys, registration, key)
                self._on_airframe_reassigned(key, entry, flight_ids)
            return False

        if (in_progress and entry.get('id') != obj.id and not self._is_number_tracked(entry)
                and (state == SEGMENT_LANDED or to_int(obj.on_ground) == 1)):
            # The airframe is on the ground under a new id: the previous flight
            # has ended. A new id in the air may be FR24 splitting the same one.
            self._on_airframe_reassigned(key, entry, flight_ids)
            stub = self._tracked.get(key)
            if stub is None:
                self._consume(reg_to_keys, registration, key)
                return True
            return self._apply_tracked_live(key, stub, obj, reg_to_keys, flight_ids, seen_queries)

        if new_segment:
            previous = {name: entry[name] for name in ('tracked_type',) + self._TRACKED_META_KEYS
                        if entry.get(name) is not None}
            last_on_ground = None
        else:
            previous = entry
            last_on_ground = entry.get('on_ground')
        flight = self._update_flights_data(obj, previous, FlightType.TRACKED)
        if not flight:
            return False

        if number_tracked:
            identities = feed_identities | self._number_track_identities(flight)
            if not identities:
                # Details are unavailable: keep the entry until they work.
                self._consume(reg_to_keys, registration, key)
                flight_ids.discard(key)
                return True
            if not identities & expected:
                if in_progress:
                    self._consume(reg_to_keys, registration, key)
                    self._on_airframe_reassigned(key, entry, flight_ids)
                return False

        self._consume(reg_to_keys, registration, key)
        if key != flight['id']:
            self._tracked.pop(key, None)
            flight_ids.discard(key)
        for name in self._TRACKED_META_KEYS:
            if entry.get(name) is not None:
                flight[name] = entry[name]
        flight['live_attempt'] = 1
        flight['tracked_type'] = 'live'
        for name in self._MISSING_KEYS:
            flight.pop(name, None)

        if self._is_cancelled(flight) and state != SEGMENT_CANCELLED:
            flight['tracked_type'] = 'schedule' if self._is_number_tracked(entry) else entry.get(
                'tracked_type', 'live')
            self._tracked[flight['id']] = flight
            self._mark_cancelled(flight)
            return True

        if resumed:
            # A segment finished by inference is flying again: carry on quietly.
            completed.remove(obj.id)
            flight['completed_ids'] = completed
            flight['segment_state'] = SEGMENT_AIRBORNE
        elif new_segment:
            self._start_segment(flight, entry.get('tracked_type'), state)
        else:
            self._observe_segment(flight, last_on_ground)

        self._tracked[flight['id']] = flight
        flight_ids.discard(flight['id'])
        if flight.get('tracked_query'):
            seen_queries.add(flight['tracked_query'])
        return True

    def _refresh_tracked_by_search(self, key: str, seen_queries: set) -> None:
        """Search uses the original query so a registration match cannot replace the requested flight (#317)."""
        entry = self._tracked.get(key)
        if not entry:
            return
        query = entry.get('tracked_query')
        if not query or query in seen_queries:
            del self._tracked[key]
            return
        found = self._find_flight(query)
        if not found:
            return
        completed = entry.get('completed_ids') or []
        if found.get('id') in completed:
            # FR24 still lists the finished segment (parked, transmitting).
            return

        previous_type = entry.get('tracked_type')
        state = entry.get('segment_state')
        same_segment = found.get('id') == entry.get('id')
        found['tracked_query'] = query
        found['tracked_by'] = found.get('tracked_by') or entry.get('tracked_by')
        if completed:
            found['completed_ids'] = completed

        cancelled = self._is_cancelled(found)
        if found.get('tracked_type') == 'schedule':
            keys_to_copy = [
                'airport_origin_name', 'airport_origin_code_iata', 'airport_origin_code_icao',
                'airport_origin_country_name', 'airport_origin_country_code',
                'airport_origin_city', 'airport_origin_timezone_offset',
                'airport_origin_timezone_abbr', 'airport_origin_terminal',
                'airport_origin_gate', 'airport_origin_baggage',
                'airport_origin_latitude', 'airport_origin_longitude',
                'airport_destination_name', 'airport_destination_code_iata',
                'airport_destination_code_icao', 'airport_destination_country_name',
                'airport_destination_country_code', 'airport_destination_city',
                'airport_destination_timezone_offset', 'airport_destination_timezone_abbr',
                'airport_destination_terminal', 'airport_destination_gate',
                'airport_destination_baggage', 'airport_destination_latitude',
                'airport_destination_longitude',
            ]
            for name in keys_to_copy:
                if name in entry:
                    found[name] = entry[name]
            found['segment_state'] = SEGMENT_CANCELLED if cancelled else SEGMENT_SCHEDULED
        elif found.get('tracked_type') == 'live':
            if cancelled:
                found['segment_state'] = SEGMENT_CANCELLED
            elif same_segment and state in SEGMENT_IN_PROGRESS:
                found['segment_state'] = state
            else:
                self._start_segment(found, previous_type, state)
        else:
            found['segment_state'] = None

        if key != found.get('id'):
            del self._tracked[key]
        self._tracked[found.get('id')] = found
        if cancelled and state != SEGMENT_CANCELLED:
            self._mark_cancelled(found)

    def update_flights_tracked(self) -> None:
        self._raw_tracked_feed_count = None
        if not self._tracked:
            return

        now = time()
        self._tracked = {
            key: flight if 'segment_state' in flight and flight.get('tracked_query')
            else self._normalize_tracked(flight)
            for key, flight in self._tracked.items()
        }
        seen_queries: set[str] = set()
        flight_ids = set(self._tracked.keys())
        reg_to_keys: dict[str, list[str]] = {}
        for key, flight in self._tracked.items():
            if flight.get('aircraft_registration'):
                reg_to_keys.setdefault(flight['aircraft_registration'], []).append(key)

        if reg_to_keys:
            flights = self._client.get_flights(registration=','.join(reg_to_keys.keys()))
            self._raw_tracked_feed_count = len(flights)
            for obj in flights:
                if obj.id in self._tracked:
                    keys = [obj.id]
                else:
                    keys = list(reg_to_keys.get(getattr(obj, 'registration', None)) or [])
                for key in keys:
                    entry = self._tracked.get(key)
                    if entry is not None and self._apply_tracked_live(
                            key, entry, obj, reg_to_keys, flight_ids, seen_queries):
                        break

        for keys in reg_to_keys.values():
            for key in list(keys):
                flight = self._tracked.get(key)
                if flight is not None:
                    self._on_tracked_live_missing(key, flight, flight_ids, now)

        for key in list(flight_ids):
            self._refresh_tracked_by_search(key, seen_queries)

    def _find_flight(self, number: str) -> dict[str, Any] | None:
        flights = self._client.search(number)
        found = self._process_search_flight(flights, number)
        if not found:
            return None
        result = {
            'id': found.get('id'),
            'callsign': found.get('callsign'),
            'flight_number': found.get('flight'),
            'aircraft_registration': found.get('aircraft_registration'),
        }
        if found.get('tracked_type') == 'live':
            flight = self._flight_stub(found.get('id'), found.get('lat'), found.get('lon'))
            flight.registration = found.get('reg')
            flight.callsign = found.get('callsign')
            try:
                details = self._update_flights_data(flight, {}, position_from_trail=True)
            except Exception:
                details = None
            if details:
                result = details
            else:
                # No details yet (429 / cooldown): keep the search hit as live
                # so the next update does not look like schedule→live (false
                # left_gate). Do not copy REG — stay on number search (#317).
                found['tracked_type'] = 'live'
        if result:
            result['tracked_type'] = found.get('tracked_type')
            result['tracked_by'] = found.get('tracked_by')
            result.update(self._status_fields(found))
        return result

    def _process_search_flight(self, objects: dict, search: str) -> dict | None:
        if not search:
            return None

        search_rules = [
            ('live', 'reg', 'aircraft_registration'),
            ('live', 'callsign', 'callsign'),
            ('live', 'flight', 'flight_number'),
            ('schedule', 'callsign', 'callsign'),
            ('schedule', 'flight', 'flight_number'),
        ]

        for type, field, tracked_by in search_rules:
            for item in objects.get(type, []):
                detail = item.get('detail')
                if detail and detail.get(field) == search:
                    detail['id'] = item.get('id')
                    detail['tracked_type'] = type
                    detail['tracked_by'] = tracked_by
                    return detail

        for element in objects.get('aircraft', []):
            if element.get('id') == search:
                element['aircraft_registration'] = element.get('id')
                element['tracked_type'] = 'aircraft'
                element['tracked_by'] = 'aircraft_registration'
                return element

        return None

    def update_most_tracked(self) -> None:
        if self._most_tracked is None:
            return
        flights = self._client.get_most_tracked()
        current: dict[str, dict[str, Any]] = {}
        for obj in flights.get('data'):
            current[obj['flight_id']] = {
                'id': obj.get('flight_id'),
                'flight_number': obj.get('flight'),
                'callsign': obj.get('callsign'),
                'squawk': obj.get('squawk'),
                'clicks': obj.get('clicks'),
                'airport_origin_code_iata': obj.get('from_iata'),
                'airport_origin_city': obj.get('from_city'),
                'airport_destination_code_iata': obj.get('to_iata'),
                'airport_destination_city': obj.get('to_city'),
                'aircraft_code': obj.get('model'),
                'aircraft_model': obj.get('type'),
                'on_ground': obj.get('on_ground'),
            }
        entries = [current[x] for x in (current.keys() - self._most_tracked.keys())]
        self._most_tracked = current
        self._event_manager.add_events(EVENT_MOST_TRACKED_NEW, entries)

    def _fetch_details(self, obj: Flight) -> dict[str, Any] | None:
        """Fetch details for one flight.

        Returns None on failure (429 / EndpointCooldown / other) so the caller
        can keep a previous full record; new flights without details are not
        published as stubs. Skips the call while get_flight_details is paused
        so a busy area does not raise EndpointCooldown once per remaining flight.
        """
        if endpoint_in_cooldown('get_flight_details'):
            return None
        try:
            return self._get_flight_data(self._client.get_flight_details(obj))
        except Exception:
            # Client already logged and opened the endpoint cooldown.
            return None

    def _update_flights_data(self,
                             obj: Flight,
                             previous: dict[str, Any],
                             sensor_type: FlightType | None = None,
                             position_from_trail: bool = False,
                             ) -> dict[str, Any] | None:
        is_same_flight = previous and previous.get('id') == obj.id
        if is_same_flight:
            last_position = previous.get('on_ground')
            previous_closest_distance = previous.get('closest_distance')
        else:
            last_position = None
            previous_closest_distance = None

        if (is_same_flight and self._is_valid(previous, sensor_type)
                and to_int(last_position) == obj.on_ground):
            flight = previous
        else:
            # Prefer fresh details; otherwise keep the last full record. Never
            # invent a feed-only stub for a new flight — ENTRY / attributes must
            # wait until get_flight_details succeeds (next cycle if cooldown).
            flight = self._fetch_details(obj)
            if flight is None and previous:
                flight = previous
            if flight is None:
                return None
        if flight is not None:
            if position_from_trail and flight.get('coordinates'):
                # FR24 search rounds the live position to 0.1°; use the newest
                # trail point only when it lies within that rounding (#151).
                lat, lon = flight['coordinates'][-1]
                search_lat, search_lon = to_float(obj.latitude), to_float(obj.longitude)
                if (search_lat is not None and search_lon is not None
                        and within_search_position_rounding(
                            lat, lon, search_lat, search_lon)):
                    obj.latitude, obj.longitude = lat, lon
            flight['latitude'] = obj.latitude
            flight['longitude'] = obj.longitude
            flight['altitude'] = obj.altitude
            flight['heading'] = obj.heading
            flight['ground_speed'] = obj.ground_speed
            flight['squawk'] = obj.squawk
            flight['vertical_speed'] = obj.vertical_speed
            flight['aircraft_icao_24bit'] = getattr(obj, 'icao_24bit', '')
            new_distance = obj.get_distance_from(self._point)
            flight['distance'] = new_distance
            flight['closest_distance'] = min(
                new_distance,
                previous_closest_distance if previous_closest_distance is not None else new_distance,
            )
            flight['on_ground'] = obj.on_ground
            flight['aircraft_category'] = "Helicopter" if is_helicopter(flight) else "Airplane"
            # Accumulated history is older than a fresh trail, so keep it across detail refreshes.
            seed = None
            if is_same_flight and previous.get('coordinates'):
                seed = previous.get('coordinates')
            elif flight.get('coordinates'):
                seed = flight.get('coordinates')
            flight['coordinates'] = self._append_coordinates(
                seed,
                obj.latitude,
                obj.longitude,
            )
            for key in self._TRACKED_META_KEYS:
                if previous.get(key) is not None:
                    flight[key] = previous[key]
            if previous.get('tracked_type'):
                flight['tracked_type'] = 'live'
            if is_same_flight and previous.get('segment_state') is not None:
                flight['segment_state'] = previous['segment_state']
            # Tracked took_off / landed follow the segment model instead.
            if sensor_type == FlightType.IN_AREA:
                self._takeoff_and_landing(flight, last_position, obj.on_ground, sensor_type)

        return flight

    def _coordinates_from_trail(self, trail: list | None) -> list[list[float]]:
        """FR24 returns `trail` newest-first, so the newest points are sliced before reversing."""
        if not trail:
            return []

        points: list[list[float]] = []
        for item in trail[:COORDINATES_MAX_POINTS]:
            if not isinstance(item, dict):
                continue
            lat = item.get('lat')
            lng = item.get('lng')
            if lat is None or lng is None:
                continue
            points.append([lat, lng])
        points.reverse()
        return points

    def _append_coordinates(
            self,
            previous_coordinates: list | None,
            latitude,
            longitude,
    ) -> list[list[float]]:
        coordinates = list(previous_coordinates) if previous_coordinates else []
        if latitude is None or longitude is None:
            return coordinates[-COORDINATES_MAX_POINTS:]

        point = [latitude, longitude]
        if not coordinates or coordinates[-1] != point:
            coordinates.append(point)
        return coordinates[-COORDINATES_MAX_POINTS:]

    def _takeoff_and_landing(self,
                             flight: dict[str, Any],
                             last_position, position,
                             sensor_type: FlightType | None) -> None:
        if sensor_type is None:
            return

        last = to_int(last_position)
        current = to_int(position)

        if last is None or current is None or last == current:
            return

        event_map = {
            (FlightType.IN_AREA, 0): EVENT_AREA_TOOK_OFF,
            (FlightType.IN_AREA, 1): EVENT_AREA_LANDED,
        }

        event_type = event_map.get((sensor_type, current))
        if event_type:
            self._event_manager.add_event(event_type, flight)

    def _get_flight_data(self, flight: dict) -> dict[str, Any] | None:
        flight_id = get_value(flight, ['identification', 'id'])
        if flight_id is None:
            return None

        return {
            'id': flight_id,
            'flight_number': get_value(flight, ['identification', 'number', 'default']),
            'callsign': get_value(flight, ['identification', 'callsign']),
            'aircraft_registration': get_value(flight, ['aircraft', 'registration']),
            'aircraft_photo_small': normalize_url(get_value(flight, ['aircraft', 'images', 'thumbnails', 0, 'src'])),
            'aircraft_photo_medium': normalize_url(get_value(flight, ['aircraft', 'images', 'medium', 0, 'src'])),
            'aircraft_photo_large': normalize_url(get_value(flight, ['aircraft', 'images', 'large', 0, 'src'])),
            'aircraft_model': get_value(flight, ['aircraft', 'model', 'text']),
            'aircraft_code': get_value(flight, ['aircraft', 'model', 'code']),
            'airline': get_value(flight, ['airline', 'name']),
            'airline_short': get_value(flight, ['airline', 'short']),
            'airline_iata': get_value(flight, ['airline', 'code', 'iata']),
            'airline_icao': get_value(flight, ['airline', 'code', 'icao']),
            'airport_origin_name': get_value(flight, ['airport', 'origin', 'name']),
            'airport_origin_code_iata': get_value(flight, ['airport', 'origin', 'code', 'iata']),
            'airport_origin_code_icao': get_value(flight, ['airport', 'origin', 'code', 'icao']),
            'airport_origin_country_name': get_value(flight, ['airport', 'origin', 'position', 'country', 'name']),
            'airport_origin_country_code': get_country_code(
                get_value(flight, ['airport', 'origin', 'position', 'country', 'code'])),
            'airport_origin_city': get_value(flight, ['airport', 'origin', 'position', 'region', 'city']),
            'airport_origin_timezone_offset': get_value(flight, ['airport', 'origin', 'timezone', 'offset']),
            'airport_origin_timezone_abbr': get_value(flight, ['airport', 'origin', 'timezone', 'abbr']),
            'airport_origin_terminal': get_value(flight, ['airport', 'origin', 'info', 'terminal']),
            'airport_origin_gate': get_value(flight, ['airport', 'origin', 'info', 'gate']),
            'airport_origin_baggage': get_value(flight, ['airport', 'origin', 'info', 'baggage']),
            'airport_origin_latitude': get_value(flight, ['airport', 'origin', 'position', 'latitude']),
            'airport_origin_longitude': get_value(flight, ['airport', 'origin', 'position', 'longitude']),
            'airport_destination_name': get_value(flight, ['airport', 'destination', 'name']),
            'airport_destination_code_iata': get_value(flight, ['airport', 'destination', 'code', 'iata']),
            'airport_destination_code_icao': get_value(flight, ['airport', 'destination', 'code', 'icao']),
            'airport_destination_country_name': get_value(flight, ['airport', 'destination', 'position',
                                                                   'country', 'name']),
            'airport_destination_country_code': get_country_code(
                get_value(flight, ['airport', 'destination', 'position', 'country', 'code'])),
            'airport_destination_city': get_value(flight, ['airport', 'destination', 'position',
                                                           'region', 'city']),
            'airport_destination_timezone_offset': get_value(flight,
                                                             ['airport', 'destination', 'timezone', 'offset']),
            'airport_destination_timezone_abbr': get_value(flight, ['airport', 'destination', 'timezone', 'abbr']),
            'airport_destination_terminal': get_value(flight, ['airport', 'destination', 'info', 'terminal']),
            'airport_destination_gate': get_value(flight, ['airport', 'destination', 'info', 'gate']),
            'airport_destination_baggage': get_value(flight, ['airport', 'destination', 'info', 'baggage']),
            'airport_destination_latitude': get_value(flight, ['airport', 'destination', 'position', 'latitude']),
            'airport_destination_longitude': get_value(flight, ['airport', 'destination', 'position', 'longitude']),
            'time_scheduled_departure': get_value(flight, ['time', 'scheduled', 'departure']),
            'time_scheduled_arrival': get_value(flight, ['time', 'scheduled', 'arrival']),
            'time_real_departure': get_value(flight, ['time', 'real', 'departure']),
            'time_real_arrival': get_value(flight, ['time', 'real', 'arrival']),
            'time_estimated_departure': get_value(flight, ['time', 'estimated', 'departure']),
            'time_estimated_arrival': get_value(flight, ['time', 'estimated', 'arrival']),
            **self._status_fields(flight),
            'details_updated_at': time(),
            'coordinates': self._coordinates_from_trail(flight.get('trail')),
        }

    def _is_valid(self, flight: dict, sensor_type: FlightType | None = None) -> bool:
        if is_helicopter(flight):
            return flight.get("id") is not None

        f_num = flight.get('flight_number')
        sched = flight.get('time_scheduled_departure')
        est = flight.get('time_estimated_arrival')
        updated = flight.get('details_updated_at')

        # flight times are updated rarely so no need to get them every scan
        is_fresh = updated is not None and updated > (time() - randint(2, 6) * 60)

        # Tracked flights are few and their estimated times are what users
        # follow, so complete details still expire - otherwise the ETA stays
        # frozen at whatever it was when the details were first fetched.
        if sensor_type == FlightType.TRACKED:
            return is_fresh

        # Do not require flight_number for the freshness branch: GA/private
        # aircraft often never get one, and gating on it re-fetches details
        # every scan until HTTP 429 (#254).
        return (f_num is not None and sched is not None and est is not None) or is_fresh
