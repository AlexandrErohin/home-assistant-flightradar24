from __future__ import annotations
from logging import getLogger
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, CoreState, EVENT_HOMEASSISTANT_STARTED
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from .api.client import FlightRadarClient
from .api.helper import http_status, is_login_auth_error
from .const import (
    DOMAIN,
    SESSION_SETUP_MAX_TRIES,
    SESSION_RENEW_RETRY_DELAY,
    HTTP_TOO_MANY_REQUESTS,
)
from .coordinator import FlightRadar24Coordinator, is_session_healthy
from .frontend import JSModuleRegistration
from homeassistant.const import (
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_RADIUS,
    CONF_SCAN_INTERVAL,
    CONF_PASSWORD,
    CONF_USERNAME,
)
from .const import (
    CONF_MIN_ALTITUDE,
    CONF_MAX_ALTITUDE,
    CONF_ENABLE_TRACKER,
    CONF_ENABLE_TRACKER_DEFAULT,
    MIN_ALTITUDE,
    MAX_ALTITUDE,
    CONF_AUTO_CLEANUP,
    CONF_AUTO_CLEANUP_DEFAULT,
    CONF_AIRPORT_REFRESH_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    DEFAULT_AIRPORT_REFRESH_INTERVAL,
    MIN_AIRPORT_REFRESH_INTERVAL,
    MAX_AIRPORT_REFRESH_INTERVAL,
    airport_refresh_interval_form_default,
)
from FlightRadarAPI import FlightRadar24API, Entity
from asyncio import sleep as async_sleep
import homeassistant.helpers.config_validation as cv

PLATFORMS: list[Platform] = [
    Platform.DEVICE_TRACKER,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TEXT,
    Platform.BUTTON,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_LOGGER = getLogger(__name__)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    async def _register_frontend(_event=None) -> None:
        await JSModuleRegistration(hass).async_register()

    if hass.state == CoreState.running:
        await _register_frontend()
    else:
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _register_frontend)

    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    import logging
    logging.getLogger("FlightRadarAPI").setLevel(logging.ERROR)
    username = entry.data.get(CONF_USERNAME)
    password = entry.data.get(CONF_PASSWORD)

    async def create_api() -> FlightRadar24API:
        new_client = FlightRadar24API()
        if username and password:
            await hass.async_add_executor_job(new_client.login, username, password)
        return new_client

    try:
        api = await create_api()
    except Exception as e:
        # Bad credentials must not become an endless NotReady loop (#328).
        if is_login_auth_error(e):
            raise ConfigEntryAuthFailed(
                'FlightRadar24 login rejected: {}'.format(e)
            ) from e
        # FR24 rate limits the login endpoint itself (HTTP 429). Without this
        # the entry is parked in setup_error until reloaded by hand; let HA
        # retry (#301).
        raise ConfigEntryNotReady('FlightRadar24 login failed: {}'.format(e)) from e

    # Wrap before the canary so setup respects the same cooldown / spacing as
    # runtime polling (#254).
    client = FlightRadarClient(api, _LOGGER)

    # FR24's bot mitigation randomly hands out sessions that only ever receive
    # valid but empty feed responses, and a session keeps that fate for its
    # entire lifetime (#278, #271). Verify the session before using it.
    session_verified = False
    for attempt in range(1, SESSION_SETUP_MAX_TRIES + 1):
        try:
            session_verified = await hass.async_add_executor_job(is_session_healthy, client)
        except Exception as e:
            # A rate limited IP is reachable. Failing setup would leave every
            # entity unavailable - and the tracked flight services unusable -
            # until FR24 lets a request through; the coordinator backs off instead.
            if http_status(e) == HTTP_TOO_MANY_REQUESTS:
                _LOGGER.warning(
                    'FlightRadar24: rate limited during setup, '
                    'continuing with an unverified session'
                )
                break
            raise ConfigEntryNotReady('FlightRadar24 is not reachable: {}'.format(e)) from e
        if session_verified:
            break
        if attempt < SESSION_SETUP_MAX_TRIES:
            _LOGGER.warning(
                'FlightRadar24: got an empty session (bot mitigation), '
                'recreating in %d seconds (%d/%d)',
                SESSION_RENEW_RETRY_DELAY, attempt, SESSION_SETUP_MAX_TRIES,
            )
            await async_sleep(SESSION_RENEW_RETRY_DELAY)
            try:
                api = await create_api()
                client = FlightRadarClient(api, _LOGGER)
            except Exception as e:
                if is_login_auth_error(e):
                    raise ConfigEntryAuthFailed(
                        'FlightRadar24 login rejected: {}'.format(e)
                    ) from e
                # Login 429 during setup should not abort forever; continue with
                # the last session and let the runtime guard recover (#254).
                _LOGGER.warning(
                    'FlightRadar24: could not recreate session during setup - %s; '
                    'continuing with current session',
                    e,
                )
                break
        else:
            _LOGGER.warning(
                'FlightRadar24: got an empty session (bot mitigation), giving up (%d/%d)',
                attempt, SESSION_SETUP_MAX_TRIES,
            )
    if not session_verified:
        # Deliberately not ConfigEntryNotReady: FR24 is reachable, only this
        # session is suspect. Failing setup would send HA into its 5/10/20/40s
        # retry backoff and leave every entity unavailable for minutes after a
        # restart. Carry on - the coordinator's guard renews the session on the
        # first empty cycle instead.
        _LOGGER.warning(
            'FlightRadar24: could not verify the session during setup (bot mitigation), '
            'continuing - the runtime session guard will renew it if it stays empty'
        )

    latitude = entry.data[CONF_LATITUDE]
    longitude = entry.data[CONF_LONGITUDE]

    bounds = api.get_bounds_by_point(latitude, longitude, entry.data[CONF_RADIUS])

    # A cleared optional field is stored as None, and `None <= altitude` raises -
    # which used to abort the whole area update and pin the counts to 0.
    min_altitude = entry.data.get(CONF_MIN_ALTITUDE)
    max_altitude = entry.data.get(CONF_MAX_ALTITUDE)

    # Old entries may still hold a scan_interval below the current minimum.
    # Rewrite once so coordinator recovery does not warn on every reload.
    scan_interval = entry.data[CONF_SCAN_INTERVAL]
    if (
        not isinstance(scan_interval, int)
        or isinstance(scan_interval, bool)
        or scan_interval < MIN_SCAN_INTERVAL
    ):
        _LOGGER.warning(
            "FlightRadar24: scan interval %s must be at least %s; storing %s seconds",
            scan_interval, MIN_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL,
        )
        scan_interval = DEFAULT_SCAN_INTERVAL
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, CONF_SCAN_INTERVAL: scan_interval}
        )

    # Entries created before the option existed have no key; they keep the
    # previous 90 s interval. A stored value outside the options Range is
    # rewritten once so coordinator recovery does not warn on every reload.
    stored_airport_interval = entry.data.get(CONF_AIRPORT_REFRESH_INTERVAL)
    airport_refresh_interval = airport_refresh_interval_form_default(stored_airport_interval)
    if (
        CONF_AIRPORT_REFRESH_INTERVAL in entry.data
        and stored_airport_interval != airport_refresh_interval
    ):
        _LOGGER.warning(
            "FlightRadar24: airport refresh interval %s must be between %s and %s; storing %s seconds",
            stored_airport_interval,
            MIN_AIRPORT_REFRESH_INTERVAL,
            MAX_AIRPORT_REFRESH_INTERVAL,
            DEFAULT_AIRPORT_REFRESH_INTERVAL,
        )
        hass.config_entries.async_update_entry(
            entry,
            data={**entry.data, CONF_AIRPORT_REFRESH_INTERVAL: airport_refresh_interval},
        )

    coordinator = FlightRadar24Coordinator(
        hass,
        bounds,
        client,
        scan_interval,
        _LOGGER,
        entry.entry_id,
        MIN_ALTITUDE if min_altitude is None else int(min_altitude),
        MAX_ALTITUDE if max_altitude is None else int(max_altitude),
        Entity(latitude, longitude),
        session_verified,
        entry.data.get(CONF_AUTO_CLEANUP, CONF_AUTO_CLEANUP_DEFAULT),
        entry,
        airport_refresh_interval,
    )

    coordinator.enable_tracker = entry.data.get(CONF_ENABLE_TRACKER, CONF_ENABLE_TRACKER_DEFAULT)

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(update_listener))

    # Prefetch most-tracked and airport before the first area/tracked poll so
    # those sensors have data when the first refresh notifies once (#320).
    # Errors (including 429) are absorbed and must not fail setup.
    await coordinator.async_prefetch_most_tracked_and_airport()

    # Kick off the first refresh without blocking setup further - entities
    # register immediately and fill as soon as the first cycle completes.
    entry.async_create_background_task(hass, coordinator.async_refresh(), 'flightradar24_initial_refresh')

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
        if DOMAIN in hass.data and not hass.data[DOMAIN]:
            del hass.data[DOMAIN]
    return unload_ok


async def update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
