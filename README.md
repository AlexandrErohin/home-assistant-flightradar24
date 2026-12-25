# Flightradar24 integration for Home Assistant
[![version](https://img.shields.io/github/manifest-json/v/AlexandrErohin/home-assistant-flightradar24?filename=custom_components%2Fflightradar24%2Fmanifest.json&color=slateblue)](https://github.com/AlexandrErohin/home-assistant-flightradar24/releases/latest)
[![Marketplace](https://img.shields.io/badge/Marketplace-Default-orange.svg?logo=HomeAssistantCommunityStore&logoColor=white)](https://www.home-assistant.io/integrations/marketplace/)
[![Community Forum](https://img.shields.io/static/v1.svg?label=Community&message=Forum&color=41bdf5&logo=HomeAssistant&logoColor=white)](https://community.home-assistant.io/t/custom-component-flightradar24)
![Stars](https://img.shields.io/github/stars/AlexandrErohin/home-assistant-flightradar24?style=social)
![Downloads](https://img.shields.io/github/downloads/AlexandrErohin/home-assistant-flightradar24/total)

[![Latest Release](https://img.shields.io/github/v/release/AlexandrErohin/home-assistant-flightradar24?style=for-the-badge&color=007ec6)](https://github.com/AlexandrErohin/home-assistant-flightradar24/releases)
[![Code Checks](https://img.shields.io/github/actions/workflow/status/AlexandrErohin/home-assistant-flightradar24/codechecker.yml?style=for-the-badge&label=CODE%20CHECKS&color=5dbb0f)](https://github.com/AlexandrErohin/home-assistant-flightradar24/actions)
[![HACS Validation](https://img.shields.io/github/actions/workflow/status/AlexandrErohin/home-assistant-flightradar24/hacs.yaml?style=for-the-badge&label=HACS%20VALIDATION&color=5dbb0f)](https://github.com/AlexandrErohin/home-assistant-flightradar24/actions)
[![Home Assistant Version](https://img.shields.io/badge/Home%20Assistant-2025.1%2B-007ec6?style=for-the-badge)](https://www.home-assistant.io/)
[![Maintainer](https://img.shields.io/badge/maintainer-%40AlexandrErohin-007ec6?style=for-the-badge)](https://github.com/AlexandrErohin)

## 📡 Overview

The **Flightradar24** integration brings real-time aviation tracking into Home Assistant.

Track flights above your location, monitor airports, follow specific aircraft worldwide, and trigger powerful automations based on live flight events.

> ✅ **No Flightradar24 subscription required**

---

# ✨ Features

- 🌍 Track flights currently in your area
- ✈️ Follow aircraft anywhere in the world
- 🛬 Monitor airport arrivals and departures
- 🔔 Create flight-based notifications and automations
- 📊 View airport delay and cancellation statistics
- 🗺️ Add live flight maps to Home Assistant dashboards
- 📱 Track flights as Home Assistant `device_tracker`
- 🔥 Monitor the top 10 most tracked flights on Flightradar24

---

It allows you:
1. Know how many flights in your area right now, or just have entered or exited it. And get list of flights with [full information](#flight) by every relevant flight for the sensor 
2. Track a particular plane or planes no matter where it currently is, even if it is a scheduled flight
3. Monitor daily statistics (like on time/delayed/canceled flights) of the [selected airport](#edit-configuration)
4. Get [top 10 most tracked flights on FlightRadar24](#most-tracked) 
5. Create notifications (example - [Get a notification when a flight enters or exits your area](#notification-enters), [Get a notification when a tracked scheduled flight takes off](#notification-scheduled))
6. Create automations (example - [Automatically track a flight by your needs](#automation))
7. Add a live [map card](#flightradar24-card) with aircraft markers and flight tracks to your [Home Assistant dashboard](https://www.home-assistant.io/dashboards/)
8. Add a [tracking map card](#flightradar24-tracking-card) that follows additional tracked flights (live centred on the map, scheduled listed below)
9. Add a [most tracked card](#flightradar24-most-tracked-card) with the top flights people are watching on Flightradar24
10. Add flights table for your area to your [Home Assistant dashboard](https://www.home-assistant.io/dashboards/) by [Lovelace Card](#lovelace)
11. Add departures/arrivals boards of the selected airport to your [Home Assistant dashboard](https://www.home-assistant.io/dashboards/) by [Lovelace Airport Card](#lovelace-airport)
12. Track your flight as [Device Tracker](#device-tracker) 
13. Get info for last flights which were in your area or get info about latest exited flight by creating [Last Flights History Sensor](#last-flights) 

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="https://raw.githubusercontent.com/AlexandrErohin/home-assistant-flightradar24/master/docs/media/map.jpg" alt="Flightradar24 map card" width="100%">
    </td>
    <td width="50%" valign="top">
      <img src="https://raw.githubusercontent.com/AlexandrErohin/home-assistant-flightradar24/master/docs/media/tracking_card.jpg" alt="Flightradar24 tracking card" width="100%">
      <img src="https://raw.githubusercontent.com/AlexandrErohin/home-assistant-flightradar24/master/docs/media/most_tracked.jpg" alt="Flightradar24 most tracked card" width="100%">
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="https://raw.githubusercontent.com/AlexandrErohin/home-assistant-flightradar24/master/docs/media/sensors1.jpg" alt="Flightradar24 sensors" width="100%">
    </td>
    <td width="50%" valign="top">
      <img src="https://raw.githubusercontent.com/AlexandrErohin/home-assistant-flightradar24/master/docs/media/sensors2.jpg" alt="Flightradar24 sensors" width="100%">
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="https://raw.githubusercontent.com/AlexandrErohin/home-assistant-flightradar24/master/docs/media/lovelace.png" alt="Flightradar24 lovelace card" width="100%">
    </td>
    <td width="50%" valign="top">
      <img src="https://raw.githubusercontent.com/AlexandrErohin/home-assistant-flightradar24/master/docs/media/airport_departures.jpg" alt="Airport departures board" width="100%">
      <br>
      <img src="https://raw.githubusercontent.com/AlexandrErohin/home-assistant-flightradar24/master/docs/media/airport_arrivals.jpg" alt="Airport arrivals board" width="100%">
    </td>
  </tr>
</table>

# 🚀 Installation

## Marketplace (recommended)

Starting with Home Assistant 2026.11, the Home Assistant Community Store (HACS) is built into Home Assistant as the [Marketplace](https://www.home-assistant.io/integrations/marketplace/). Nothing needs to be downloaded or installed first. On earlier Home Assistant versions, the same store is still provided by [HACS](https://hacs.xyz/), which must be installed first, or the integration can be installed [manually](#manual-installation).

Installing via the Marketplace (or HACS) is recommended because it tracks new releases and shows them in the Home Assistant Updates dashboard.

<a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=AlexandrErohin&repository=home-assistant-flightradar24&category=integration" target="_blank"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open your Home Assistant instance and open a repository inside the Marketplace." /></a>

Or install from the UI:

1. Go to <b>Settings</b> → <b>Marketplace</b> (on Home Assistant 2026.10 or older: open <b>HACS</b>).
2. Search for `Flightradar24` and open it.
3. Click <b>Install</b> (or <b>Download</b> in HACS), then restart Home Assistant if prompted.

---

## Manual Installation

1. Locate the `custom_components` directory in your Home Assistant configuration directory. It may need to be created.
2. Copy the `custom_components/flightradar24` directory into the `custom_components` directory.
3. Restart Home Assistant.

## Configuration
Flightradar24 is configured via the GUI. See [the HA docs](https://www.home-assistant.io/getting-started/integration/) for more details.

The default data is preset already

<p align="center"><img src="https://raw.githubusercontent.com/AlexandrErohin/home-assistant-flightradar24/master/docs/media/config_flow.png" width="48%"></p>

1. Go to the <b>Settings</b>-><b>Devices & services</b>.
2. Click on `+ ADD INTEGRATION`, search for `Flightradar24`.
3. You may change the default values for Radius, Latitude and Longitude
4. Click `SUBMIT`

<br>

> **⚠️ <a id="notes">IMPORTANT NOTE</a> ⚠️**  
> 1. After integration installation or reload and after every HA restart Current in area sensor may stay at 0 for some minutes or show less than real amount of flights in your area for a while. It is because of downloading information from FR24. Downloading information for a flight takes time. The more flights in your area the more time it takes to load all of them
> 2. Log messages such as `FlightRadar24: got an empty session (bot mitigation)...` or `rate limited (HTTP 429)... pausing` are **expected** and do **not** indicate a broken integration. FlightRadar24 actively rate-limits automated requests; on HTTP 429 the integration **pauses** that endpoint with exponential back-off (up to 15 minutes) and resumes when FR24 lifts the limit. Occasional appearances of these messages in the Home Assistant log are normal
> 3. Prefer a scan interval of **20–60 seconds**. Values near the 10-second minimum, and multiple config entries all polling quickly on the same IP, make rate limits more likely
> 4. Increasing the radius means more flights will be in your area, which may also trigger more rate-limiting or bot-mitigation responses from FR24
> 5. If your airport sensors stay Unavailable - check if you [track the airport](#lovelace-airport)

<br>

### <a id="edit-configuration">Edit Configuration</a>
You may edit configuration data like:
1. Latitude and longitude of your point
2. Radius of your zone
3. Scan interval for updates in seconds
4. Airport refresh interval in seconds (90-900, default 90). This is how often airport arrivals, departures, delay statistics and weather are refreshed
5. The minimum and maximum altitudes in feet between which the aircraft will be tracked
6. Enable/Disable [device_tracker for flights](#device-tracker)
7. Optional: Username and password if you have FlightRadar24 subscription
8. Enable/Disable auto-cleanup of landed tracked flights. That automatically removes flights from the "Additional tracked" list once they arrive at the gate
9. Map Tracker Naming Style.
 - Callsign Only (e.g., KLM1412) - Default
 - Callsign + Route (e.g., KLM1412 (CDG - AMS))
 - Registration + Route (e.g., PH-BXE (CDG - AMS))

To do that:

1. Go to the <b>Settings</b>-><b>Devices & services</b>.
2. Search for `Flightradar24`, and click on it.
3. Click on `CONFIGURE`
4. Edit the options you need and click `SUBMIT`
5. Reload the integration (a full Home Assistant restart is usually not required)

---

## Configuration Options

You can configure:

| Option | Description |
|---|---|
| Radius | Flight detection radius |
| Coordinates | Monitoring location |
| Scan interval | Update frequency |
| Airport refresh interval | How often airport boards, delay statistics and weather are refreshed (90-900 seconds, default 90) |
| Altitude filters | Minimum & maximum altitude |
| Device tracker | Enable aircraft tracking entity |
| FR24 credentials | Optional premium login |
| Auto cleanup | Remove landed tracked flights |
| Naming style | Customize map tracker names |
| Temperature unit | Airport temperature / dewpoint sensors (`°C` or `°F`) |
| Distance unit | Airport visibility sensor (`km`, `mi`, `nmi`, or `m`) |
| Speed unit | Airport wind speed sensor (`km/h`, `kts`, or `mph`) |

---

# 🧩 Components

## Events
| Event | Description |
|---|---|
| `flightradar24_entry` | Flight entered your area |
| `flightradar24_exit` | Flight exited your area |
| `flightradar24_area_landed` | Aircraft landed nearby |
| `flightradar24_area_took_off` | Aircraft took off nearby |
| `flightradar24_tracked_took_off` | Tracked aircraft departed |
| `flightradar24_tracked_landed` | Tracked aircraft landed |
| `flightradar24_tracked_arrived_gate` | Flight arrived at gate |
| `flightradar24_tracked_left_gate` | Flight left gate |
| `flightradar24_most_tracked_new` | A new flight appeared in the Most tracked list |

`flightradar24_tracked_landed` and `flightradar24_tracked_arrived_gate` data also has `arrival_source`: `fr24` when FR24 reported the landing, `inferred` when it follows only from the aircraft starting its next flight (e.g. a light aircraft that landed below receiver coverage).

## Sensors
| Area tracking | Description |
|---|---|
| `Current in area` | Flights currently in your area |
| `Entered area` | Flights that just have entered your area |
| `Exited area` | Flights that just have exited your area |
| `Additional tracked` | Your additional tracked flights outside your area |

| Airport tracking | Description |
|---|---|
| `Airport arrivals` | List of current arrival flights for the selected airport |
| `Airport departures` | List of current departure flights for the selected airport |
| `Airport arrivals on time` | Amount of arrivals on time for the selected airport today |
| `Airport arrivals delayed` | Amount of delayed arrivals for the selected airport today |
| `Airport arrivals delay average` | Average arrivals delay for the selected airport today |
| `Airport arrivals delay index` | Disruption arrivals index for the selected airport today |
| `Airport arrivals canceled` | Amount of canceled arrivals for the selected airport today |
| `Airport departures on time` | Amount of departures on time for the selected airport today |
| `Airport departures delayed` | Amount of delayed departures for the selected airport today |
| `Airport departures delay average` | Average departures delay for the selected airport today |
| `Airport departures delay index` | Disruption departures index for the selected airport today |
| `Airport departures canceled` | Amount of canceled departures for the selected airport today |
| `Airport wind direction` | Wind direction in degrees (`-1` when FR24 reports Variable) |
| `Airport wind direction text` | Wind direction as text (e.g. `Variable`, `North`) |
| `Airport wind speed` | Wind speed (unit from configuration) |
| `Airport temperature` | Air temperature (unit from configuration) |
| `Airport humidity` | Relative humidity (%) |
| `Airport pressure` | Atmospheric pressure (hPa); `pressure_inHg` attribute when available |
| `Airport dewpoint` | Dewpoint (unit from configuration) |
| `Airport sky condition` | Sky condition text (e.g. `Overcast`) |
| `Airport visibility` | Visibility (unit from configuration) |

Sensors (Current in area, Entered area, Exited area, Additional tracked) shows how many flights in the given area, additional tracked, just have entered or exited it. All these sensors have attribute `flights` with list of [flight object](#flight) contained a full information by every relevant flight for the sensor

Sensors Airport arrivals and Airport departures have attribute `flights` with list of the next 50 [airport flights](#airport-flight)

Airport weather sensors come from the same FR24 airport details response (no extra API calls). They include `metar` and `observation_time` attributes when FR24 publishes them. Units for temperature, visibility, and wind speed, and the airport refresh interval, are set under **Configure** on the integration.

### Switches
| Other tracking | Description |
|---|---|
| `Most tracked` | Most tracked flights on FlightRadar24 |

Switch Most tracked has attribute `flights` with list of [most tracked object](#most-tracked)

### Configuration entities
| Name           | Type        | Description                                                                                                          |
|----------------|-------------|----------------------------------------------------------------------------------------------------------------------|
| `Add to track` | input field | Pass flight number or call sign or aircraft registration number to track flight outside your area. It adds flight to Additional tracked sensor |
| `Remove from track` | input field | Pass flight number or call sign or aircraft registration number to remove a flight from Additional tracked sensor |
| `Airport track` | input field | Pass IATA or ICAO airport code to start receiving data in Airport sensors. To stop receiving airport data just pass an empty string |
| `API data fetching` | switch      | you may disable FlightRadar API calls when not needed to prevent unnecessary API calls and save bandwidth and server load. |
| `Area tracking` | switch      | When off, flights in the configured area are not polled. Additional tracked flights, the airport and Most tracked keep their own requests. Current in area, Entered area and Exited area stay at 0. |
| `Clear Additional tracked` | button      | Clear all flights in Additional tracked sensor |

### <a id="device-tracker">Device Tracker</a>
You may be interested to add a live flight as device_tracker with the flight information to a person in HA.
To use it - you need to activate this feature in [Edit Configuration](#edit-configuration).
When it is enabled - this integration creates device_tracker with static name `device_tracker.flightradar24` and
this device_tracker updates when there is a live flight in the additional tracked list.
It works ONLY with one live flight from the additional tracked list at a time!

---

## Uses
### <a id="notification-enters">Notification - When a flight enters or exits your area</a>
To receive notifications of the entering flights add following lines to your `configuration.yaml` file:
```yaml
automation:
  - alias: "Flight entry notification"
    trigger:
      platform: event
      event_type: flightradar24_entry
    action:
      service: notify.mobile_app_<device_name>
      data:
        message: >-
          Flight entry of {{ trigger.event.data.callsign }} to {{ trigger.event.data.airport_destination_city }}
          [Open FlightRadar](https://www.flightradar24.com/{{ trigger.event.data.callsign }})
        data:
          url: >-
            https://fr24.com/{{ trigger.event.data.callsign }}/{{
            trigger.event.data.id }}
          clickAction: >-
            https://fr24.com/{{ trigger.event.data.callsign }}/{{
            trigger.event.data.id }}
          image: "{{ trigger.event.data.aircraft_photo_medium }}"
```

All available fields in `trigger.event.data` you can check [here](#flight)

If you have defined more than one device of FlightRadar24 for more places to observe - you may be interested to know what device has fired the event
It is stored in 
#### <a id="tracked_by_device">`trigger.event.data.tracked_by_device`</a>

To change name in tracked_by_device
1. Go to the <b>Settings</b>-><b>Devices & services</b>.
2. Search for `Flightradar24`, and click on it.
3. Click on three-dot near of device you wanted
4. Click on `Rename` in the opened sub-menu
5. Enter new name and click `OK`

### <a id="notification-scheduled">Notification - When a tracked scheduled flight takes off</a>
To receive notification of taking off tracked scheduled flight add following lines to your `configuration.yaml` file:
```yaml
automation:
  - alias: "Scheduled flight takes off"
    trigger:
      platform: event
      event_type: flightradar24_tracked_took_off
    action:
      service: notify.mobile_app_<device_name>
      data:
        message: >-
          Flight takes off {{ trigger.event.data.callsign }} to {{ trigger.event.data.airport_destination_city }}
          [Open FlightRadar](https://www.flightradar24.com/{{ trigger.event.data.callsign }})
        data:
          url: >-
            https://fr24.com/{{ trigger.event.data.callsign }}/{{
            trigger.event.data.id }}
          clickAction: >-
            https://fr24.com/{{ trigger.event.data.callsign }}/{{
            trigger.event.data.id }}
          image: "{{ trigger.event.data.aircraft_photo_medium }}"
```

### <a id="automation">Automation</a>
To automatically add a flight to additional tracking add following lines to your `configuration.yaml` file:

```yaml
automation:
  - alias: "Track flights"
    trigger:
      platform: event
      event_type: flightradar24_exit
    condition:
      - condition: template
        value_template: "{{ 'Frankfurt' == trigger.event.data.airport_origin_city }}"
    action:
      - service: text.set_value
        data:
          value: "{{ trigger.event.data.aircraft_registration }}"
        target:
          entity_id: text.flightradar24_add_to_track
```

This is an example to filter flights to track, change the conditions for your needs

### <a id="last-flights">Last Flights History Sensor</a>
You may get info for last flights which were in your area. Or get info about latest exited flight.
Here is an example for recording history for the last 5 flights.
The sensor has the same structure as `sensor.flightradar24_current_in_area` and so you can use the same markdown code.
Only the sensor state is different - it shows the latest exited flight.
You may change it for your needs.
Add following lines to your `configuration.yaml` file:
```yaml
template:
  - trigger:
      - platform: event
        event_type: flightradar24_exit

    sensor:
      - unique_id: flightradar24_last_5_flights
        name: "FlightRadar24 Last 5 Flights"
        state: >-
          {% set flight = trigger.event.data %}
          {{ flight.flight_number }} - {{ flight.airline_short }} - {{ flight.aircraft_model }} ({{ flight.aircraft_registration }})
          {{ flight.airport_origin_city }} > {{ flight.airport_destination_city }}
        attributes:
          flights: >-
            {% set n = 5 %}
            {% set m = this.attributes.flights | count | default(0) %}
            {{ [ trigger.event.data ] + 
               ( [] if m == 0 else 
                 this.attributes.flights[0:n-1] )
            }}
          icon: mdi:airplane
```

### <a id="flightradar24-card">Flightradar24 Map Card</a>
Built-in Lovelace card with a map of your monitored area, aircraft markers (airplane or helicopter from `aircraft_category`), optional flight tracks, an optional monitored-area outline, an optional marker at the centre of the area, and a list of flights currently in the area. Basemap styles (OpenStreetMap, satellite, topographic) are selectable without an API key.

> **Note:** This map card supports the **Current in area** sensor (`sensor.flightradar24_current_in_area`). It needs the `bounds`, `flights`, `latitude` and `longitude` attributes. For additional tracked flights use the [Flightradar24 Tracking Card](#flightradar24-tracking-card).

The card is registered automatically when the integration is loaded — no manual Lovelace resource setup is required.

<p align="center"><img src="https://raw.githubusercontent.com/AlexandrErohin/home-assistant-flightradar24/master/docs/media/map.jpg" width="55%"></p>

#### Add via UI

1. Go to your [Home Assistant dashboard](https://www.home-assistant.io/dashboards/)
2. In the top right corner, select the three-dot menu, then select **Edit dashboard**
3. Click **+ ADD CARD**, search for `Flightradar24 Card`, and select it
4. Choose the sensor entity (usually `sensor.flightradar24_current_in_area`), set options if needed, and click **SAVE**

#### Add via YAML

1. Go to your [Home Assistant dashboard](https://www.home-assistant.io/dashboards/)
2. In the top right corner, select the three-dot menu, then select **Edit dashboard**
3. Click **+ ADD CARD**, search for `Manual`, click on **Manual**
4. Add the following code and click **SAVE**

```yaml
type: custom:flightradar24-card
entity: sensor.flightradar24_current_in_area
title: Flights Nearby
map_style: osm
show_header: true
show_flights: true
scroll_flights: true
show_map: true
show_tracks: true
detail_level: full
```

#### Configuration options

| Option | Type | Default | Description |
| ------ | ---- | ------- | ----------- |
| `entity` | string | — | **Required.** Use the **Current in area** sensor only (typically `sensor.flightradar24_current_in_area`) |
| `title` | string | — | Optional card title |
| `map_style` | string | `osm` | Basemap style: `osm` (OpenStreetMap), `satellite` (Esri World Imagery), `topo` (OpenTopoMap). No API key required |
| `theme_mode` | string | `auto` | Map theme for `osm` / `topo`: `auto` (follow Home Assistant dark mode), `light`, or `dark`. Satellite is unchanged |
| `show_header` | boolean | `true` | Show the title/count header above the map. Set to `false` together with `show_flights: false` for a map-only card |
| `show_flights` | boolean | `true` | Show the flights list under the map |
| `scroll_flights` | boolean | `true` | Cap the flights list at 280px with an inner scrollbar. Set to `false` to let the list grow with all flights |
| `show_map` | boolean | `true` | Show the map. Set to `false` for a list-only card |
| `show_tracks` | boolean | `true` | Draw flight tracks on the map from each flight's `coordinates` history |
| `detail_level` | string | `full` | List/popup detail: `full` shows city names; `compact` uses IATA codes. Aircraft registration is always shown when known |
| `show_area` | boolean | `true` | Show the monitored area outline and tint. Hiding it preserves map bounds, zoom and the area centre marker |
| `show_area_center` | boolean | `true` | Mark the centre of the observed area — the latitude/longitude this device is configured with (not `zone.home`) |
| `interactive_map` | boolean | `false` | Enable mouse/touch dragging and two-finger pinch zoom. Show fixed Close details and Reset view controls; preserve manual navigation when details close or flights update |
| `clear_selection_on_popup_close` | boolean | `true` | Clear the selected aircraft (list highlight and selected track) when its details popup is closed. Set to `false` to keep the previous persistent selection after the popup closes |
| `zoom` | number | — | Fixed map zoom level (1–19). When omitted, the map auto-fits the monitored area. Useful for static dashboards and e-ink displays where manual zoom is not available |
| `icon_size` | number | `28` | Aircraft marker size in pixels (12–64). Increase for wall displays or e-ink dashboards where planes are hard to see at the default size |
| `altitude_unit` | string | `both` | Altitude display: `both` (meters and feet), `m`, or `ft` |
| `distance_unit` | string | `m` | Current and closest distance display: `m`, `km`, `mi` (miles), or `nmi` (nautical miles) |
| `speed_unit` | string | `both` | Ground speed display: `both` (km/h and knots), `km/h`, `mph`, or `kts` |

Choose altitude, distance, and speed units independently in the card editor.
For example, use feet for altitude, kilometers for distance, and knots for speed:

```yaml
type: custom:flightradar24-card
entity: sensor.flightradar24_current_in_area
altitude_unit: ft
distance_unit: km
speed_unit: kts
```

These options apply to the flight list and map popups. They only change the
card's display; flight attributes, altitude filters, and automation inputs keep
their existing units. Existing cards retain the same display when the options
are omitted. Distances in kilometers, miles, and nautical miles use two decimal
places; meters, altitude, and speed use whole numbers. Common aliases such as
`feet`, `kilometers`, `kmh`, and `knots` are accepted and normalized to the
canonical values above.

For a touchscreen, enable **Enable map dragging and pinch zoom** in the editor,
or add `interactive_map: true` to the card configuration. Drag with one finger
to pan; pinch with two fingers to zoom. Mouse dragging and the existing +/−
and wheel zoom controls also work. Tap a plane for details without the map
auto-panning away from your chosen view. **Close details** stays at the map's
upper right even if the aircraft popup's own X is offscreen after you pan;
**Reset view** closes details and returns to the configured monitored area and
initial zoom. Plane selection does not scroll the page down to its flight row.

Interactive mode permits navigation outside the outlined monitored area, but
does not increase flight coverage or make additional API requests. Opening or
closing details and normal flight updates preserve the current view. Changing
the monitored bounds or card zoom refits the map. Without this option, the
existing static map and popup-close recentering behavior are unchanged.

### <a id="flightradar24-tracking-card">Flightradar24 Tracking Card</a>
Built-in Lovelace card for `sensor.flightradar24_additional_tracked`. The map follows one **live** aircraft (always centred, north up, icon rotated by heading). Between sensor updates the map coasts slower than the last reported ground speed; when a new fix arrives it accelerates and eases to that point, then coasts slowly again — so the camera does not jump backwards. A list under the map shows all tracked flights: live rows are selectable, scheduled rows are labelled and not clickable. Optionally draws the flight route: origin airport → `coordinates` track → current position → destination airport.

The card is registered automatically when the integration is loaded — no manual Lovelace resource setup is required.

<p align="center"><img src="https://raw.githubusercontent.com/AlexandrErohin/home-assistant-flightradar24/master/docs/media/tracking_card.jpg" width="55%"></p>

#### Add via UI

1. Go to your [Home Assistant dashboard](https://www.home-assistant.io/dashboards/)
2. In the top right corner, select the three-dot menu, then select **Edit dashboard**
3. Click **+ ADD CARD**, search for `Flightradar24 Tracking Card`, and select it
4. Choose `sensor.flightradar24_additional_tracked`, set options if needed, and click **SAVE**

#### Add via YAML

```yaml
type: custom:flightradar24-tracking-card
entity: sensor.flightradar24_additional_tracked
title: Tracked Flights
map_style: osm
show_header: true
show_flights: true
scroll_flights: true
show_map: true
show_route: true
zoom_mode: follow
detail_level: full
zoom: 6
```

#### Configuration options

| Option | Type | Default | Description |
| ------ | ---- | ------- | ----------- |
| `entity` | string | — | **Required.** Use the **Additional tracked** sensor (`sensor.flightradar24_additional_tracked`) |
| `title` | string | — | Optional card title |
| `map_style` | string | `osm` | Basemap style: `osm`, `satellite`, or `topo` |
| `theme_mode` | string | `auto` | Map theme for `osm` / `topo`: `auto` (follow Home Assistant dark mode), `light`, or `dark`. Satellite is unchanged |
| `show_header` | boolean | `true` | Show the title/count header above the map |
| `show_flights` | boolean | `true` | Show the tracked flights list under the map |
| `scroll_flights` | boolean | `true` | Cap the flights list at 280px with an inner scrollbar. Set to `false` to let the list grow with all flights |
| `show_map` | boolean | `true` | Show the map. When `true`, the map still hides automatically if there is no live flight |
| `show_route` | boolean | `true` | Draw the followed flight route using origin/destination airports when available plus the flight `coordinates` track (not a straight airport-to-airport line) |
| `zoom_mode` | string | `follow` | `follow` keeps a fixed zoom with the aircraft centred; `fit_route` fits origin and destination (and the aircraft) when airport coordinates are available — better for long / ocean crossings |
| `detail_level` | string | `full` | List detail: `full` shows city names; `compact` uses IATA codes. Aircraft registration is always shown when known |
| `zoom` | number | `6` | Map zoom level (1–19). Used continuously in `follow` mode; in `fit_route` used as fallback when origin/destination coordinates are missing |
| `icon_size` | number | `32` | Aircraft marker size in pixels (12–64) |
| `altitude_unit` | string | `both` | Altitude display: `both`, `m`, or `ft` |
| `speed_unit` | string | `both` | Ground speed display: `both`, `km/h`, `mph`, or `kts` |

On load the card selects the first **live** flight in the list (live rows are sorted above scheduled). If none are live, the map is hidden; it appears again when a flight becomes live. Only live rows can be selected; scheduled flights remain listed with a Scheduled badge. Flight links open the matching Flightradar24 page (`/data/flights/…` for scheduled, live session URL when airborne).

### <a id="flightradar24-most-tracked-card">Flightradar24 Most Tracked Card</a>
Built-in Lovelace card for the **Most tracked** switch (`switch.flightradar24_most_tracked`). It lists the top flights in the same layout as the flight list on the Map and Tracking cards: flight number, route, aircraft, and how many people are tracking it. There is no map — this feed has no positions. The flight number opens the flight on Flightradar24.

Turn the **Most tracked** switch on, otherwise the card stays empty. The switch can sit on the dashboard or under **Settings → Devices & Services → Entities**.

The card is registered automatically when the integration is loaded — no manual Lovelace resource setup is required.

<p align="center"><img src="https://raw.githubusercontent.com/AlexandrErohin/home-assistant-flightradar24/master/docs/media/most_tracked.jpg" width="55%"></p>

#### Add via UI

1. Go to your [Home Assistant dashboard](https://www.home-assistant.io/dashboards/)
2. In the top right corner, select the three-dot menu, then select **Edit dashboard**
3. Click **+ ADD CARD**, search for `Flightradar24 Most Tracked Card`, and select it
4. Choose `switch.flightradar24_most_tracked`, set options if needed, and click **SAVE**

#### Add via YAML

```yaml
type: custom:flightradar24-most-tracked-card
entity: switch.flightradar24_most_tracked
title: Most tracked
show_header: true
scroll_flights: true
detail_level: full
```

#### Configuration options

| Option | Type | Default | Description |
| ------ | ---- | ------- | ----------- |
| `entity` | string | — | **Required.** The **Most tracked** switch (`switch.flightradar24_most_tracked`). The list reads its `flights` attribute |
| `title` | string | — | Optional card title. When omitted, the switch name is used |
| `show_header` | boolean | `true` | Show the title and count |
| `scroll_flights` | boolean | `true` | Cap the list at 280px with an inner scrollbar. Set to `false` to let the list grow |
| `detail_level` | string | `full` | `full` shows city names; `compact` uses IATA codes |

### <a id="lovelace">Lovelace Card</a>
You can add flight table to your [Home Assistant dashboard](https://www.home-assistant.io/dashboards/)

<p align="center"><img src="https://raw.githubusercontent.com/AlexandrErohin/home-assistant-flightradar24/master/docs/media/lovelace.png" width="48%"></p>

1. Go to your [Home Assistant dashboard](https://www.home-assistant.io/dashboards/)
2. In the top right corner, select the three-dot menu, then select Edit dashboard
3. Click on `+ ADD CARD`, search for `Manual`, click on `Manual`. 
4. Add following code to the input window and click `SAVE`

```yaml
type: vertical-stack
title: Flightradar24
cards:
  - type: entities
    entities:
      - entity: sensor.flightradar24_current_in_area
        name: In area
  - type: conditional
    conditions:
      - condition: numeric_state
        entity: sensor.flightradar24_current_in_area
        above: 0
    card:
      type: markdown
      content: >-
        {% set data = state_attr('sensor.flightradar24_current_in_area',
        'flights') | default([], true) %} {% for flight in data %}{% if (flight.tracked_type | default('live')) == 'live' %}
          <ha-icon icon="mdi:airplane"></ha-icon>{{ flight.flight_number }} - {{ flight.airline_short }} - {{ flight.aircraft_model }}
          {{ flight.airport_origin_city }}{%if flight.airport_origin_city %}<img src="https://flagsapi.com/{{ flight.airport_origin_country_code }}/shiny/16.png" title='{{ flight.airport_origin_country_name }}'/>{% endif %} -> {{ flight.airport_destination_city }}{%
          if flight.airport_destination_country_code %}<img src="https://flagsapi.com/{{ flight.airport_destination_country_code }}/shiny/16.png" title='{{ flight.airport_destination_country_name }}'/>{% endif %}
          {%if flight.time_scheduled_departure %}Departure - {{ flight.time_scheduled_departure | timestamp_custom('%H:%M') }}; {% endif %}{%if flight.time_scheduled_arrival%}Arrival - {{ flight.time_scheduled_arrival | timestamp_custom('%H:%M') }}{% endif %}
          Altitude - {{ flight.altitude }} ft{%if flight.altitude > 0 %} ({{(flight.altitude * 0.3048)| round(0)}} m){% endif%}; Gr. speed - {{ flight.ground_speed }} kts{%if flight.ground_speed > 0 %} ({{(flight.ground_speed * 1.852)| round(0)}} km/h){% endif%}
          {% else%}
          <ha-icon icon="mdi:airplane"></ha-icon>{{ flight.flight_number }} - {{ flight.callsign }} - {{ flight.tracked_type }}
          {% endif%}{% endfor %}
```

This example for `sensor.flightradar24_current_in_area` which shows flights in your area, to show additional tracked flights replace sensor name to `sensor.flightradar24_additional_tracked`

All available fields for flight you can check [here](#flight)

## <a id="flight">Flight fields</a>
| Field                               | Description                                                                                                                                                                                                 |
|-------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| id                                  | FlightRadar24 flight id                                                                                                                                                                                     |
| tracked_by_device                   | If you have defined more than one device of FlightRadar24 for more places to observe - you may be interested to know what device has fired the event. To rename the device check [this](#tracked_by_device) |
| tracked_type                        | Only for tracked flights. It shows is flight live or scheduled                                                                                                                                              |
| tracked_by                          | Only for tracked flights. The flight is tracked by registration number, flight number or callsign                                                                                                           |
| flight_number                       | Flight Number                                                                                                                                                                                               |
| latitude                            | Current latitude of the aircraft                                                                                                                                                                            |
| longitude                           | Current longitude of the aircraft                                                                                                                                                                           |
| coordinates                         | Track history as a list of `[latitude, longitude]` points. Seeded from FR24 `trail` on first details fetch (newest `COORDINATES_MAX_POINTS` points, stored oldest→newest), then appended on each update |
| altitude                            | Altitude (measurement: foot)                                                                                                                                                                                |
| on_ground                           | Is the aircraft on ground (measurement: 0 - in the air; 1 - on ground)                                                                                                                                      |
| distance                            | Distance between the aircraft and your point (measurement: kilometers)                                                                                                                                      |
| closest_distance                    | Closest distance the aircraft reached to your point while tracking (measurement: kilometers)                                                                                                                |
| ground_speed                        | Ground speed (measurement: knots)                                                                                                                                                                           |
| squawk                              | Squawk code are what air traffic control (ATC) use to identify aircraft when they are flying **(for subscription only)**                                                                                    |
| vertical_speed                      | Vertical speed                                                                                                                                                                                              |
| heading                             | The compass direction in which the craft's bow or nose is pointed (measurement: degrees)                                                                                                                    |
| callsign                            | Callsign of the flight                                                                                                                                                                                      |
| aircraft_registration               | Aircraft registration number                                                                                                                                                                                |
| aircraft_photo_small                | Aircraft small size photo url                                                                                                                                                                               |
| aircraft_photo_medium               | Aircraft medium size photo url                                                                                                                                                                              |
| aircraft_photo_large                | Aircraft large size photo url                                                                                                                                                                               |
| aircraft_model                      | Aircraft model                                                                                                                                                                                              |
| aircraft_code                       | Aircraft code                                                                                                                                                                                               |
| aircraft_icao_24bit                 | Unique aircraft ID                                                                                                                                                                                          |
| aircraft_category                   | Aircraft category (example: Helicopter or Airplane)                                                                                                                                                         |
| airline                             | Airline full name                                                                                                                                                                                           |
| airline_short                       | Airline short name                                                                                                                                                                                          |
| airline_iata                        | Airline IATA code                                                                                                                                                                                           |
| airline_icao                        | Airline ICAO code                                                                                                                                                                                           |
| airport_origin_name                 | Origin airport name                                                                                                                                                                                         |
| airport_origin_code_iata            | Origin airport IATA code                                                                                                                                                                                    |
| airport_origin_code_icao            | Origin airport ICAO code                                                                                                                                                                                    |
| airport_origin_country_name         | Origin airport country name                                                                                                                                                                                 |
| airport_origin_country_code         | Origin airport country code                                                                                                                                                                                 |
| airport_origin_city                 | Origin airport city name                                                                                                                                                                                    |
| airport_origin_timezone_offset      | Origin airport timezone offset (in seconds)                                                                                                                                                                 |
| airport_origin_timezone_abbr        | Origin airport timezone abbreviation                                                                                                                                                                        |
| airport_origin_terminal             | Origin airport terminal                                                                                                                                                                                     |
| airport_origin_gate                 | Origin airport gate                                                                                                                                                                                         |
| airport_origin_baggage              | Origin airport baggage claim / belt                                                                                                                                                                         |
| airport_origin_latitude             | Origin airport latitude                                                                                                                                                                                     |
| airport_origin_longitude            | Origin airport longitude                                                                                                                                                                                    |
| airport_destination_name            | Destination airport name                                                                                                                                                                                    |
| airport_destination_code_iata       | Destination airport IATA code                                                                                                                                                                               |
| airport_destination_code_icao       | Destination airport ICAO code                                                                                                                                                                               |
| airport_destination_country_name    | Destination airport country name                                                                                                                                                                            |
| airport_destination_country_code    | Destination airport country code                                                                                                                                                                            |
| airport_destination_city            | Destination airport city name                                                                                                                                                                               |
| airport_destination_timezone_offset | Destination airport timezone offset (in seconds)                                                                                                                                                            |
| airport_destination_timezone_abbr   | Destination airport timezone abbreviation                                                                                                                                                                   |
| airport_destination_terminal        | Destination airport terminal                                                                                                                                                                                |
| airport_destination_gate            | Destination airport gate                                                                                                                                                                                    |
| airport_destination_baggage         | Destination airport baggage claim / belt                                                                                                                                                                    |
| airport_destination_latitude        | Destination airport latitude                                                                                                                                                                                |
| airport_destination_longitude       | Destination airport longitude                                                                                                                                                                               |
| time_scheduled_departure            | Scheduled departure time                                                                                                                                                                                    |
| time_scheduled_arrival              | Scheduled arrival time                                                                                                                                                                                      |
| time_real_departure                 | Real departure time                                                                                                                                                                                         |
| time_real_arrival                   | Real arrival time                                                                                                                                                                                           |
| time_estimated_departure            | Estimated departure time                                                                                                                                                                                    |
| time_estimated_arrival              | Estimated arrival time                                                                                                                                                                                      |

## <a id="most-tracked">Most tracked</a>
Switch `Most tracked` when is enabled - shows top 10 most tracked flights on FlightRadar24. It has attribute `flights` with next flight fields

| Field | Description |
|---|---|
| id | FlightRadar24 flight id |
| flight_number | Flight Number |
| callsign | Callsign of the flight |
| squawk | Squawk code are what air traffic control (ATC) use to identify aircraft when they are flying |
| aircraft_model | Aircraft model |
| aircraft_code | Aircraft code |
| clicks | How many people track this flight |
| airport_origin_code_iata | Origin airport IATA code |
| airport_origin_city | Origin airport city name |
| airport_destination_code_iata | Destination airport IATA code |
| airport_destination_city | Destination airport city name |

#### Display on dashboard

The [Most Tracked card](#flightradar24-most-tracked-card) lists these flights directly. A markdown card can show the same attribute:

1. Go to your [Home Assistant dashboard](https://www.home-assistant.io/dashboards/)
2. In the top right corner, select the three-dot menu, then select **Edit dashboard**
3. Click **+ ADD CARD**, search for `Manual`, click on **Manual**
4. Add the following code and click **SAVE**
5. Turn on the **Most tracked** switch on the card (or under **Settings → Devices & Services → Entities**) to start fetching data

```yaml
type: vertical-stack
title: Flightradar24 Most Tracked
cards:
  - type: entities
    entities:
      - entity: switch.flightradar24_most_tracked
        name: Most tracked
  - type: conditional
    conditions:
      - condition: state
        entity: switch.flightradar24_most_tracked
        state: "on"
    card:
      type: markdown
      title: Top 10 most tracked flights
      content: >
        {% set flights = state_attr('switch.flightradar24_most_tracked', 'flights') | default([], true) %}
        | # | FLIGHT | ROUTE | CLICKS |
        | - | ------ | ----- | ------ |
        {% for f in flights %}
        | {{ loop.index }} | {{ f.flight_number | default(f.callsign, true) | default('---', true) }} | {{ f.airport_origin_city | default(f.airport_origin_code_iata, true) | default('---', true) }} → {{ f.airport_destination_city | default(f.airport_destination_code_iata, true) | default('---', true) }} | {{ f.clicks | default('---', true) }} |
        {% endfor %}
```

### <a id="lovelace-airport">Lovelace Airport Card</a>
You can add departures/arrivals boards of the selected airport to your [Home Assistant dashboard](https://www.home-assistant.io/dashboards/)

To start receiving data for an airport - Pass IATA or ICAO airport code to `text.flightradar24_airport_track`. To stop receiving airport data just pass an empty string

<p align="center"><img src="https://raw.githubusercontent.com/AlexandrErohin/home-assistant-flightradar24/master/docs/media/airport.jpg" width="48%"></p>

1. Go to your [Home Assistant dashboard](https://www.home-assistant.io/dashboards/)
2. In the top right corner, select the three-dot menu, then select Edit dashboard
3. Click on `+ ADD CARD`, search for `Manual`, click on `Manual`. 
4. Add following code to the input window and click `SAVE`

```yaml
type: vertical-stack
title: Flightradar24
cards:
  - type: entities
    entities:
      - entity: sensor.flightradar24_airport_arrivals_canceled
        name: Arrivals canceled
      - entity: sensor.flightradar24_airport_arrivals_delayed
        name: Arrivals delayed
      - entity: sensor.flightradar24_airport_arrivals_on_time
        name: Arrivals on time
  - type: markdown
    title: Arrivals
    content: >
      {% set flights =
      state_attr('sensor.flightradar24_airport_arrivals','flights') |
      default([], true) %}
        | TIME | FROM | FLIGHT | GATE | BAG | REMARK |
        | ---- | ---- | ------ | ---- | --- | ------ | {% for f in flights %}
        | {{ f.time_scheduled_arrival | timestamp_custom('%H:%M') if f.time_scheduled_arrival else '--:--' }} | {{ f.airport_city |  default('---', true) }} | {{ f.flight_number |  default('---', true) }} | {{ f.gate | default('---', true) }} | {{ f.baggage | default('---', true) }} | {{ f.status_text |  default('---', true) }} | {% endfor %}
  - type: entities
    entities:
      - entity: sensor.flightradar24_airport_departures_canceled
        name: Departures canceled
      - entity: sensor.flightradar24_airport_departures_delayed
        name: Departures delayed
      - entity: sensor.flightradar24_airport_departures_on_time
        name: Departures on time
  - type: markdown
    title: Departures
    content: >
      {% set flights = state_attr('sensor.flightradar24_airport_departures',
      'flights') |  default([], true) %}
        | TIME | TO | FLIGHT | GATE | REMARK |
        | ---- | ---- | ------ | ---- | ------ | {% for f in flights %}
        | {{ f.time_scheduled_departure | timestamp_custom('%H:%M') if f.time_scheduled_departure else '--:--' }} | {{ f.airport_city |  default('---', true) }} | {{ f.flight_number |  default('---', true) }} | {{ f.gate | default('---', true) }} | {{ f.status_text |  default('---', true) }} |{% endfor %}
```

All available fields for flight you can check [here](#airport-flight)

### <a id="airport-flight">Airport Flight fields</a>
Sensor `sensor.flightradar24_airport_arrivals` and `sensor.flightradar24_airport_departures` shows flights with next flight fields

| Field | Description |
|---|---|
| status_text | Flight status text (example: Delayed 17:02) |
| status | Flight status (example: delayed) |
| flight_id | Flight id on FlightRadar24 |
| flight_number | Flight Number |
| callsign | Callsign of the flight |
| aircraft_model | Aircraft model |
| aircraft_code | Aircraft code |
| aircraft_registration | Aircraft registration number |
| airline | Airline full name |
| airline_short | Airline short name |
| airline_iata | Airline IATA code |
| airline_icao | Airline ICAO code |
| airport_name | Other airport name (origin for arrivals, destination for departures) |
| airport_code_iata | Other airport IATA code |
| airport_code_icao | Other airport ICAO code |
| airport_country_name | Other airport country name |
| airport_country_code | Other airport country code |
| airport_city | Other airport city |
| airport_terminal | Other airport terminal |
| airport_gate | Other airport gate |
| airport_baggage | Other airport baggage claim / belt |
| terminal | Terminal at the tracked airport |
| gate | Gate at the tracked airport |
| baggage | Baggage claim / belt at the tracked airport |
| time_scheduled_departure | Scheduled departure time |
| time_scheduled_arrival | Scheduled arrival time |
| time_real_departure | Real departure time |
| time_real_arrival | Real arrival time |
| time_estimated_departure | Estimated departure time |
| time_estimated_arrival | Estimated arrival time |

## Thanks To
 - [FlightRadarAPI](https://github.com/JeanExtreme002/FlightRadarAPI) by [@JeanExtreme002](https://github.com/JeanExtreme002)
 - [The OpenSky integration](https://github.com/home-assistant/core/tree/dev/homeassistant/components/opensky)

This integration should only be used for your own educational purposes. If you are interested in accessing Flightradar24 data commercially, please contact business@fr24.com. See more information at [Flightradar24's terms and conditions](https://www.flightradar24.com/terms-and-conditions).
