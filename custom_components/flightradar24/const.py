from pathlib import Path
import json

DEFAULT_NAME = "FlightRadar24"
DEFAULT_SCAN_INTERVAL = 20
MIN_SCAN_INTERVAL = 10
# Airport stats and schedule change slowly, and airport.json is the slowest
# endpoint, so details are not refetched on every area poll.
# 90 s is the previous fixed interval (#347). Going below it would only add
# load; 900 s is enough for a board glanced at a few times a day (#383).
DEFAULT_AIRPORT_REFRESH_INTERVAL = 90
MIN_AIRPORT_REFRESH_INTERVAL = 90
MAX_AIRPORT_REFRESH_INTERVAL = 900
AIRPORT_REFRESH_INTERVAL = DEFAULT_AIRPORT_REFRESH_INTERVAL
DOMAIN = "flightradar24"


def scan_interval_form_default(value) -> int:
    """Old entries can still hold a scan_interval the options Range would reject."""
    if isinstance(value, int) and not isinstance(value, bool) and value >= MIN_SCAN_INTERVAL:
        return value
    return DEFAULT_SCAN_INTERVAL


def airport_refresh_interval_form_default(value) -> int:
    """Missing or out-of-range values must not be offered back as the form default."""
    if (
        isinstance(value, int)
        and not isinstance(value, bool)
        and MIN_AIRPORT_REFRESH_INTERVAL <= value <= MAX_AIRPORT_REFRESH_INTERVAL
    ):
        return value
    return DEFAULT_AIRPORT_REFRESH_INTERVAL


URL = 'https://www.flightradar24.com/'

with open(Path(__file__).parent / "manifest.json", encoding="utf-8") as _manifest:
    INTEGRATION_VERSION = json.load(_manifest).get("version", "0.0.0")

URL_BASE = f"/{DOMAIN}"
JSMODULES = [
    {
        "name": "Flightradar24 Card",
        "filename": "flightradar24-card.js",
        "version": INTEGRATION_VERSION,
    },
    {
        "name": "Flightradar24 Tracking Card",
        "filename": "flightradar24-tracking-card.js",
        "version": INTEGRATION_VERSION,
    },
    {
        "name": "Flightradar24 Most Tracked Card",
        "filename": "flightradar24-most-tracked-card.js",
        "version": INTEGRATION_VERSION,
    },
]

CONF_AIRPORT_REFRESH_INTERVAL = "airport_refresh_interval"
CONF_MIN_ALTITUDE = "min_altitude"
CONF_MAX_ALTITUDE = "max_altitude"
CONF_ENABLE_TRACKER = "enable_tracker"
CONF_AUTO_CLEANUP = "auto_cleanup"
CONF_ENABLE_TRACKER_DEFAULT = False
CONF_AUTO_CLEANUP_DEFAULT = False

CONF_TRACKER_NAME_STYLE = "tracker_name_style"
TRACKER_NAME_CALLSIGN = "callsign"
TRACKER_NAME_CALLSIGN_ROUTE = "callsign_route"
TRACKER_NAME_REG_ROUTE = "reg_route"
CONF_TRACKER_NAME_DEFAULT = TRACKER_NAME_CALLSIGN

TRACKER_NAME_OPTIONS = [
    TRACKER_NAME_CALLSIGN,
    TRACKER_NAME_CALLSIGN_ROUTE,
    TRACKER_NAME_REG_ROUTE,
]

CONF_TEMPERATURE_UNIT = "temperature_unit"
CONF_DISTANCE_UNIT = "distance_unit"
CONF_SPEED_UNIT = "speed_unit"

TEMP_UNIT_C = "c"
TEMP_UNIT_F = "f"
CONF_TEMPERATURE_UNIT_DEFAULT = TEMP_UNIT_C

DISTANCE_UNIT_KM = "km"
DISTANCE_UNIT_MI = "mi"
DISTANCE_UNIT_NMI = "nmi"
DISTANCE_UNIT_M = "m"
CONF_DISTANCE_UNIT_DEFAULT = DISTANCE_UNIT_KM

SPEED_UNIT_KMH = "km/h"
SPEED_UNIT_KTS = "kts"
SPEED_UNIT_MPH = "mph"
CONF_SPEED_UNIT_DEFAULT = SPEED_UNIT_KMH

EVENT_ENTRY = f"{DOMAIN}_entry"
EVENT_EXIT = f"{DOMAIN}_exit"
EVENT_AREA_LANDED = f"{DOMAIN}_area_landed"
EVENT_AREA_TOOK_OFF = f"{DOMAIN}_area_took_off"
EVENT_TRACKED_LANDED = f"{DOMAIN}_tracked_landed"
EVENT_TRACKED_TOOK_OFF = f"{DOMAIN}_tracked_took_off"
EVENT_MOST_TRACKED_NEW = f"{DOMAIN}_most_tracked_new"
EVENT_TRACKED_ARRIVED_GATE = f"{DOMAIN}_tracked_arrived_gate"
EVENT_TRACKED_LEFT_GATE = f"{DOMAIN}_tracked_left_gate"
EVENT_TRACKED_CANCELLED = f"{DOMAIN}_tracked_cancelled"

MIN_ALTITUDE = -1
MAX_ALTITUDE = 100000

# FR24's bot mitigation can hand out a session that only ever receives valid
# but empty feed responses, and a session keeps that fate for its entire
# lifetime (issues #278 / #271). A session is considered healthy when it sees
# traffic in at least one of these bounds (y1,y2,x1,x2) - regions busy enough
# that a healthy session never finds all of them empty, no matter the time of day.
CANARY_BOUNDS = [
    '54.0,44.0,-2.0,20.0',    # Central/Western Europe
    '42.0,30.0,-95.0,-75.0',  # US East
]
# Keep this low: every attempt costs blocking requests inside async_setup_entry,
# and an unverified session is no longer a reason to fail setup - the runtime
# guard below recovers it without leaving every entity unavailable meanwhile.
SESSION_SETUP_MAX_TRIES = 2
# Pause between back-to-back session create/login attempts so FR24 does not
# answer with HTTP 429 when an empty/bot-mitigated session is immediately
# replaced by another login (#254).
SESSION_RENEW_RETRY_DELAY = 2
# Runtime guard: only canary-check when the area feed has been empty this long,
# and at most once per throttle window, to keep extra API calls negligible.
SESSION_GUARD_EMPTY_SECONDS = 1800
SESSION_GUARD_CHECK_THROTTLE = 1800

# Flightradar24 rate limits clients that request flight details too quickly.
# Space the per-flight detail lookups out and retry them with a backoff instead
# of letting a single failure abort the whole update cycle.
REQUEST_INTERVAL = 0.2
REQUEST_ATTEMPTS = 3
RETRY_BASE_DELAY = 2
# A throttled feed answers 429 continuously, so it is routine rather than a
# fault. Logged at warning once when the pause opens; later skips are debug.
HTTP_TOO_MANY_REQUESTS = 429
# Once a request has exhausted its retries (or a 429 arrives), fail fast for
# this long instead of letting every remaining call of the cycle burn its own
# backoff. The cooldown is kept per endpoint - a rate limited details endpoint
# must not take the area feed (and with it every count sensor) down with it.
FAILURE_COOLDOWN = 30
# An HTTP 429 is not retried. It pauses its endpoint for FAILURE_COOLDOWN, and
# every further 429 in a row doubles the pause up to this cap (30 s, 1, 2, 4,
# 8 min, then 15 min); a success resets it. Polling on at the scan interval is
# what kept a rate limited IP from ever getting out of the limit (#330).
RATE_LIMIT_MAX_COOLDOWN = 900

# A request that timed out has already cost the whole HTTP timeout (about 30 s),
# so it is not retried inside the same call. It pauses its endpoint for
# FAILURE_COOLDOWN and the next poll after that tries again (#347).
CURL_TIMEOUT_CODE = 28

# Capped so sensor attributes stay bounded.
COORDINATES_MAX_POINTS = 50

# FR24 search rounds a live position to 0.1°. The exact point therefore lies
# within half that step (0.05°) of the rounded answer (#151).
SEARCH_POSITION_ROUNDING_DEG = 0.05

# After landing, a brief ADS-B gap mid-taxi must not mean arrived_gate (BA304 /
# #317). Require this many consecutive feed misses (after live_attempt grace)
# before treating absence as gate arrival. Default scan is 20s → ~1 min.
ARRIVAL_FEED_MISS_THRESHOLD = 3
# Knots: above this, still taxiing in — need sustained absence before arrival.
TAXI_ARRIVAL_MAX_SPEED = 5

# A tracked flight that vanished from the live feed while airborne is asked
# about by its FR24 id: details keep answering after the flight has ended and
# say whether it landed (#371, #276). First ask after the delay, then at most
# once per interval, so a coverage gap costs a handful of requests.
TRACKED_MISSING_PROBE_DELAY = 120
TRACKED_MISSING_PROBE_INTERVAL = 300
# A flight FR24 never confirms as landed leaves `live` without events once
# missing past its arrival time (estimated, else scheduled) plus the grace, but
# never sooner than the minimum and never later than the maximum (no ETA known).
TRACKED_STALE_AFTER_ARRIVAL = 3600
TRACKED_STALE_MIN_SECONDS = 3600
TRACKED_STALE_MAX_SECONDS = 6 * 3600
# FR24 ids of finished segments kept per tracked entry, so a parked aircraft
# still transmitting on its old id cannot look like a new departure (#276).
TRACKED_COMPLETED_IDS_MAX = 3

# Stable English object_ids for entity_id suggestion (#265).
# Matches historical EN installs: slugify("FlightRadar24" + " " + en.json name).
# Display names stay localized via translation_key; only the backend ID is pinned.
# A second config entry gets the same suggestion with an _2 / _3 suffix from HA.
STABLE_ENTITY_OBJECT_IDS: dict[str, str] = {
    "in_area": "flightradar24_current_in_area",
    "entered": "flightradar24_entered_area",
    "exited": "flightradar24_exited_area",
    "additional_tracked": "flightradar24_additional_tracked",
    "airport_arrivals": "flightradar24_airport_arrivals",
    "airport_departures": "flightradar24_airport_departures",
    "airport_arrivals_on_time": "flightradar24_airport_arrivals_on_time",
    "airport_arrivals_delayed": "flightradar24_airport_arrivals_delayed",
    "airport_arrivals_delay_average": "flightradar24_arrivals_delay_average",
    "airport_arrivals_delay_index": "flightradar24_arrivals_delay_index",
    "airport_arrivals_canceled": "flightradar24_arrivals_canceled",
    "airport_departures_on_time": "flightradar24_departures_on_time",
    "airport_departures_delayed": "flightradar24_departures_delayed",
    "airport_departures_delay_average": "flightradar24_departures_delay_average",
    "airport_departures_delay_index": "flightradar24_departures_delay_index",
    "airport_departures_canceled": "flightradar24_departures_canceled",
    "airport_wind_direction": "flightradar24_airport_wind_direction",
    "airport_wind_direction_text": "flightradar24_airport_wind_direction_text",
    "airport_wind_speed": "flightradar24_airport_wind_speed",
    "airport_temperature": "flightradar24_airport_temperature",
    "airport_humidity": "flightradar24_airport_humidity",
    "airport_pressure": "flightradar24_airport_pressure",
    "airport_dewpoint": "flightradar24_airport_dewpoint",
    "airport_sky_condition": "flightradar24_airport_sky_condition",
    "airport_visibility": "flightradar24_airport_visibility",
    "scanning": "flightradar24_api_data_fetching",
    "fetch_area": "flightradar24_area_tracking",
    "most_tracked": "flightradar24_most_tracked",
    "add_track": "flightradar24_add_to_track",
    "remove_track": "flightradar24_remove_from_track",
    "airport_track": "flightradar24_airport_track",
    "tracked_clear": "flightradar24_clear_additional_tracked",
}
