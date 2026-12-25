from __future__ import annotations
import asyncio
from datetime import timedelta
from time import monotonic, sleep
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from .const import (
    DOMAIN,
    URL,
    DEFAULT_NAME,
    DEFAULT_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    DEFAULT_AIRPORT_REFRESH_INTERVAL,
    MIN_AIRPORT_REFRESH_INTERVAL,
    MAX_AIRPORT_REFRESH_INTERVAL,
    airport_refresh_interval_form_default,
    CANARY_BOUNDS,
    SESSION_GUARD_EMPTY_SECONDS,
    SESSION_GUARD_CHECK_THROTTLE,
    SESSION_SETUP_MAX_TRIES,
    SESSION_RENEW_RETRY_DELAY,
    HTTP_TOO_MANY_REQUESTS,
)
from .api.client import FlightRadarClient, EndpointCooldown, endpoint_in_cooldown
from .api.helper import http_status
from .api.event import EventManager, Event
from .api.flight import FlightProcessor
from .api.airport import AirportProcessor
from logging import Logger
from FlightRadarAPI import FlightRadar24API, Entity


def is_session_healthy(client: FlightRadarClient) -> bool:
    """Blocking canary check for the sticky empty-session issue (#278, #271).

    FR24's bot mitigation randomly hands out sessions that only ever receive
    valid but empty feed responses. A healthy session sees traffic in at least
    one of the known-busy canary regions.
    """
    for bounds in CANARY_BOUNDS:
        if client.get_flights(bounds=bounds):
            return True
    return False


class FlightRadar24Coordinator(DataUpdateCoordinator[int]):

    def __init__(
            self,
            hass: HomeAssistant,
            bounds: str,
            client: FlightRadarClient,
            update_interval: int,
            logger: Logger,
            unique_id: str,
            min_altitude: int,
            max_altitude: int,
            point: Entity,
            session_verified: bool = True,
            auto_cleanup: bool = False,
            config_entry: ConfigEntry | None = None,
            airport_refresh_interval: int = DEFAULT_AIRPORT_REFRESH_INTERVAL,
    ) -> None:
        self.unique_id = unique_id
        self.event_manager = EventManager()
        self.flight = FlightProcessor(client, self.event_manager, min_altitude, max_altitude, point, bounds,
                                      auto_cleanup)
        self.airport = AirportProcessor(client)
        self.enable_tracker: bool = False
        self.scanning: bool = True
        # On until the Area tracking switch is restored, so a fresh setup still polls bounds (#376).
        self.fetch_area: bool = True
        # Setup no longer fails on an unverified session (that would leave every
        # entity unavailable through HA's retry backoff). Instead, pretend the
        # feed has been empty for a full window so the very first empty cycle
        # runs the canary and swaps the session out straight away.
        self._guard_last_seen: float = (
            monotonic() if session_verified else monotonic() - SESSION_GUARD_EMPTY_SECONDS
        )
        self._guard_last_check: float = 0.0
        # First poll after setup only fetches area + tracked; most_tracked and
        # airport are prefetched during setup (and on every later poll).
        self._first_poll: bool = True
        # None until the first airport details request.
        self._airport_last_refresh: float | None = None
        # Background airport refresh must not stack while a previous hang runs.
        self._airport_task: asyncio.Task | None = None
        self.device_info = DeviceInfo(
            configuration_url=URL,
            identifiers={(DOMAIN, self.unique_id)},
            manufacturer=DEFAULT_NAME,
            name=DEFAULT_NAME,
        )

        if (
            not isinstance(update_interval, int)
            or isinstance(update_interval, bool)
            or update_interval < MIN_SCAN_INTERVAL
        ):
            logger.warning(
                "FlightRadar24: scan interval %s must be at least %s; using %s seconds",
                update_interval, MIN_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL,
            )
            update_interval = DEFAULT_SCAN_INTERVAL

        safe_airport_interval = airport_refresh_interval_form_default(airport_refresh_interval)
        if safe_airport_interval != airport_refresh_interval:
            logger.warning(
                "FlightRadar24: airport refresh interval %s must be between %s and %s; using %s seconds",
                airport_refresh_interval,
                MIN_AIRPORT_REFRESH_INTERVAL,
                MAX_AIRPORT_REFRESH_INTERVAL,
                DEFAULT_AIRPORT_REFRESH_INTERVAL,
            )
        self.airport_refresh_interval = safe_airport_interval

        super().__init__(
            hass,
            logger,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=update_interval),
        )

    async def add_flight_track(self, number: str) -> None:
        if not self.scanning:
            self.logger.error('FlightRadar24: API data fetching if OFF')
            return
        try:
            found = await self.hass.async_add_executor_job(self.flight.add_track, number)
            if not found:
                self.logger.error('FlightRadar24: Add Track - No flight found by - {}'.format(number))
            else:
                self.async_update_listeners()
        except Exception as e:
            self.logger.error("FlightRadar24: %s", e)

    async def remove_flight_track(self, number: str) -> None:
        if not self.scanning:
            self.logger.error('FlightRadar24: API data fetching if OFF')
            return

        remove = await self.hass.async_add_executor_job(self.flight.remove_track, number)
        if not remove:
            self.logger.error('FlightRadar24: Remove Track - No flight found by - {}'.format(number))
        else:
            self.async_update_listeners()

    async def update_airport_track(self, code: str) -> bool:
        """Apply the requested airport track (empty: none).

        Returns True when the request was applied (including clearing, or
        setting the same code again). Returns False when scanning is off or
        set_track fails, so the airport text entity can show what is actually
        tracked.
        """
        if not self.scanning:
            self.logger.error('FlightRadar24: API data fetching if OFF')
            return False

        try:
            if not code:
                await self.hass.async_add_executor_job(self.airport.remove_track)
            else:
                # Stamp only after success so a failed set still retries soon.
                await self.hass.async_add_executor_job(self.airport.set_track, code)
                self.mark_airport_details_fresh()
        except Exception as e:
            self.logger.error("FlightRadar24: %s", e)
            return False

        self.async_update_listeners()
        return True

    async def async_prefetch_most_tracked_and_airport(self) -> None:
        """Warm most-tracked and airport during setup without notifying listeners.

        Failures (including HTTP 429) are swallowed by `_run` so setup continues.
        Entities pick up the data on the first refresh notify. Each feed has its
        own `_run` so a slow airport does not skip most-tracked.
        """
        await self._run(self._update_most_tracked)
        await self._run(self._update_airport)
        self.event_manager.fire_events(self.config_entry.title, self._fire)

    async def _async_update_data(self):
        if not self.scanning:
            return self.data

        # Tracked flights first and on their own: a failing area feed used to
        # abort the cycle before the tracked flights were even requested, and
        # after a rate limit pause they now get the first request.
        tracked_ok = await self._run(self._update_tracked)
        # Area is its own switch (#376). Skipping the bounds feed must not look
        # like an empty session to the guard below.
        area_ok = True
        if self.fetch_area:
            area_ok = await self._run(self._update_area)

        # First poll after setup: area + tracked only (most/airport were
        # prefetched). Later polls refresh most-tracked in-band; airport runs
        # in the background so a ~30 s airport.json hang cannot delay notify.
        if not self._first_poll:
            await self._run(self._update_most_tracked)
        # The guard judges the area count, which is stale after a failed update.
        # With the area feed off, a failed tracked update is the same signal.
        if (self.fetch_area and area_ok) or (not self.fetch_area and tracked_ok):
            await self._run(self._check_session)

        self._first_poll = False
        # Events stay queued until every poll step finishes, then fire once.
        self.event_manager.fire_events(self.config_entry.title, self._fire)
        # Off the return path: interval + in-flight task prevent stacked hangs.
        self._schedule_airport_refresh()
        # Single listener notify for the whole cycle (see #320). Do not call
        # async_set_updated_data from the poll steps — it resets the interval
        # and forces TrackerEntity to write a recorder row every time.
        return self.data

    async def _run(self, step) -> bool:
        try:
            await step()
            return True
        except EndpointCooldown as e:
            # The 429 that opened the pause was logged once as a warning.
            self.logger.debug("FlightRadar24: %s", e)
        except Exception as e:
            # The client already warned when the 429 opened the pause.
            if http_status(e) == HTTP_TOO_MANY_REQUESTS:
                self.logger.debug("FlightRadar24: %s", e)
            else:
                self.logger.error("FlightRadar24: %s", e)
        return False

    def mark_airport_details_fresh(self) -> None:
        self._airport_last_refresh = monotonic()

    def _airport_due(self) -> bool:
        if self._airport_last_refresh is None:
            return True
        return monotonic() - self._airport_last_refresh >= self.airport_refresh_interval

    def _schedule_airport_refresh(self) -> None:
        """Start a background airport refresh when due (#347).

        Kept off the coordinator return path so listeners are notified for
        area/tracked/most-tracked without waiting on airport.json.
        """
        if not self._airport_due():
            return
        if self._airport_task is not None and not self._airport_task.done():
            return
        self._airport_task = self.hass.async_create_task(
            self._airport_refresh_task(),
        )

    async def _airport_refresh_task(self) -> None:
        if not self._airport_due():
            return
        if await self._run(self._fetch_airport):
            self.async_update_listeners()

    async def _update_most_tracked(self) -> None:
        await self.hass.async_add_executor_job(self.flight.update_most_tracked)

    async def _update_airport(self) -> None:
        if not self._airport_due():
            return
        await self._fetch_airport()

    async def _fetch_airport(self) -> None:
        """Perform one airport details request (#347).

        The attempt time is stored before the request, so a slow or failing
        airport endpoint is asked again after the configured refresh interval
        and not on every poll. The last good stats and schedule stay until then.
        """
        self._airport_last_refresh = monotonic()
        await self.hass.async_add_executor_job(self.airport.update_airport_info)

    async def _update_area(self) -> None:
        await self.hass.async_add_executor_job(self.flight.update_flights_in_area)

    async def _update_tracked(self) -> None:
        await self.hass.async_add_executor_job(self.flight.update_flights_tracked)

    def _fire(self, event: Event) -> None:
        self.hass.bus.fire(event.event, event.data)

    def _renew_client(self) -> FlightRadarClient:
        client = FlightRadar24API()
        username = self.config_entry.data.get(CONF_USERNAME)
        password = self.config_entry.data.get(CONF_PASSWORD)
        if username and password:
            client.login(username, password)
        return FlightRadarClient(client, self.logger)

    def _renew_verified_client(self) -> tuple[FlightRadarClient, bool]:
        """Create a replacement session and canary-verify it before handing it over.

        Without this, a bad session replaced by another bad session (the dice
        roll is ~1 in 5 per fresh session) would sit unnoticed until the guard's
        next throttle window - half an hour of zeros. Bounded like setup.

        Back-to-back authenticated logins (when credentials are configured) can
        trip FR24's HTTP 429, so failed/empty replacements pause before the next
        try and keep the current client if create/login itself fails (#254).
        """
        fallback_client = self.flight.client
        client = fallback_client

        for attempt in range(1, SESSION_SETUP_MAX_TRIES + 1):
            try:
                client = self._renew_client()
            except Exception as e:
                self.logger.warning(
                    'FlightRadar24: could not create replacement session - %s; '
                    'keeping current session',
                    e,
                )
                return fallback_client, False

            try:
                if is_session_healthy(client):
                    return client, True
            except Exception as e:
                self.logger.warning(
                    'FlightRadar24: could not verify the replacement session - %s; '
                    'keeping current session',
                    e,
                )
                return fallback_client, False

            if attempt < SESSION_SETUP_MAX_TRIES:
                self.logger.warning(
                    'FlightRadar24: replacement session is empty as well '
                    '(bot mitigation), retrying in %d seconds (%d/%d)',
                    SESSION_RENEW_RETRY_DELAY, attempt, SESSION_SETUP_MAX_TRIES,
                )
                sleep(SESSION_RENEW_RETRY_DELAY)
            else:
                self.logger.warning(
                    'FlightRadar24: replacement session is empty as well '
                    '(bot mitigation), giving up (%d/%d)',
                    attempt, SESSION_SETUP_MAX_TRIES,
                )

        return client, False

    async def _check_session(self) -> None:
        """Detect a session gone sticky-empty at runtime and replace it (#278).

        Cheap by design: no extra requests at all while the feed we are
        actually polling sees traffic; once it has been empty for
        SESSION_GUARD_EMPTY_SECONDS, run the canary at most once per
        SESSION_GUARD_CHECK_THROTTLE. Skip while the feed endpoint is
        rate-limited so the canary cannot re-hammer it.

        With Area tracking off there is no bounds request. A tracked
        registration feed stands in for it. No such request this cycle
        (nothing tracked, or no registration yet) means there is nothing
        to judge, so the canary stays idle.
        """
        if endpoint_in_cooldown('get_flights'):
            return
        now = monotonic()
        if self.fetch_area:
            if self.flight.raw_in_area_count > 0:
                self._guard_last_seen = now
                return
        else:
            seen = self.flight.raw_tracked_feed_count
            if seen is None:
                return
            if seen > 0:
                self._guard_last_seen = now
                return
        if (now - self._guard_last_seen < SESSION_GUARD_EMPTY_SECONDS
                or now - self._guard_last_check < SESSION_GUARD_CHECK_THROTTLE):
            return
        self._guard_last_check = now
        if await self.hass.async_add_executor_job(is_session_healthy, self.flight.client):
            return
        self.logger.warning(
            'FlightRadar24: session only receives empty feed data (bot mitigation), recreating session'
        )
        client, verified = await self.hass.async_add_executor_job(self._renew_verified_client)
        self.flight.update_client(client)
        self.airport.update_client(client)
        if verified:
            # A verified session earns a fresh observation window; an unverified
            # one keeps the timers as they are, so the guard re-checks it after
            # the next throttle window instead of trusting it for a full one.
            self._guard_last_seen = monotonic()
