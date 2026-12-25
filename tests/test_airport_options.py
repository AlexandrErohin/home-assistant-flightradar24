"""Regression coverage for the airport refresh interval options field (#383)."""

from homeassistant.const import (
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_RADIUS,
    CONF_SCAN_INTERVAL,
)
import pytest
from pytest_homeassistant.common import MockConfigEntry
import voluptuous as vol

from custom_components.flightradar24.config_flow import FlightRadarConfigFlow
from custom_components.flightradar24.const import (
    CONF_AIRPORT_REFRESH_INTERVAL,
    DEFAULT_AIRPORT_REFRESH_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_AIRPORT_REFRESH_INTERVAL,
    MIN_AIRPORT_REFRESH_INTERVAL,
)


def _base_data(**overrides):
    data = {
        CONF_LATITUDE: 52.0,
        CONF_LONGITUDE: 13.0,
        CONF_RADIUS: 1000.0,
        CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
    }
    data.update(overrides)
    return data


async def _options_form(hass, data):
    entry = MockConfigEntry(domain=DOMAIN, data=data)
    entry.add_to_hass(hass)
    flow = FlightRadarConfigFlow.async_get_options_flow(entry)
    flow.handler = entry.entry_id
    flow.hass = hass
    return await flow.async_step_init()


@pytest.mark.asyncio
@pytest.mark.parametrize("interval", [0, 89, 901, -1])
async def test_options_form_rejects_airport_refresh_interval_outside_range(hass, interval):
    data = _base_data(**{CONF_AIRPORT_REFRESH_INTERVAL: interval})
    form = await _options_form(hass, data)
    with pytest.raises(vol.Invalid):
        form["data_schema"](data)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "interval",
    [
        MIN_AIRPORT_REFRESH_INTERVAL,
        DEFAULT_AIRPORT_REFRESH_INTERVAL,
        300,
        MAX_AIRPORT_REFRESH_INTERVAL,
    ],
)
async def test_options_form_keeps_valid_airport_refresh_interval(hass, interval):
    data = _base_data(**{CONF_AIRPORT_REFRESH_INTERVAL: interval})
    form = await _options_form(hass, data)
    assert form["data_schema"](data)[CONF_AIRPORT_REFRESH_INTERVAL] == interval


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("stored_interval", "expected_default"),
    [
        (None, DEFAULT_AIRPORT_REFRESH_INTERVAL),
        (0, DEFAULT_AIRPORT_REFRESH_INTERVAL),
        (89, DEFAULT_AIRPORT_REFRESH_INTERVAL),
        (901, DEFAULT_AIRPORT_REFRESH_INTERVAL),
        (90, 90),
        (300, 300),
        (900, 900),
    ],
)
async def test_options_form_uses_safe_airport_refresh_interval_default(
    hass, stored_interval, expected_default
):
    data = _base_data()
    if stored_interval is not None:
        data[CONF_AIRPORT_REFRESH_INTERVAL] = stored_interval
    form = await _options_form(hass, data)
    validated = form["data_schema"]({
        CONF_LATITUDE: 52.0,
        CONF_LONGITUDE: 13.0,
        CONF_RADIUS: 1000.0,
        CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
    })
    assert validated[CONF_AIRPORT_REFRESH_INTERVAL] == expected_default
