/**
 * Flightradar24 Lovelace card.
 * Map viewport from sensor `bounds`, with aircraft markers from
 * the `flights` attribute (latitude / longitude).
 */
const __fr24I18n = await import(
  `./flightradar24-i18n.js${new URL(import.meta.url).search}`
);
const {
  t,
  ensureCardTranslations,
  formatLocaleNumber,
  formatSquawk,
  localizeCustomCard,
} = __fr24I18n;

const LEAFLET_CSS = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
const LEAFLET_JS = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";

/** Basemap presets — all free, no API key required. */
const MAP_STYLES = {
  osm: {
    labelKey: "map_style_osm",
    url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    attribution:
      '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    maxZoom: 19,
  },
  satellite: {
    labelKey: "map_style_satellite",
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attribution:
      "Tiles © Esri — Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community",
    maxZoom: 19,
  },
  topo: {
    labelKey: "map_style_topo",
    url: "https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png",
    attribution:
      'Map data: © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors, <a href="http://viewfinderpanoramas.org">SRTM</a> | Map style: © <a href="https://opentopomap.org">OpenTopoMap</a> (<a href="https://creativecommons.org/licenses/by-sa/3.0/">CC-BY-SA</a>)',
    maxZoom: 17,
    subdomains: "abc",
  },
};
const DEFAULT_MAP_STYLE = "osm";

/** Follow HA theme (auto), or force light/dark basemap treatment. */
const THEME_MODE_KEYS = {
  auto: "theme_auto",
  light: "theme_light",
  dark: "theme_dark",
};
const THEME_MODES = THEME_MODE_KEYS;
const DEFAULT_THEME_MODE = "auto";
/** Raster styles that look wrong on dark dashboards; satellite is left as-is. */
const DARK_FILTER_STYLES = new Set(["osm", "topo"]);

/** full = city names; compact = IATA codes (less wrapping on narrow dashboards). */
const DETAIL_LEVEL_KEYS = {
  full: "detail_full",
  compact: "detail_compact",
};
const DETAIL_LEVELS = DETAIL_LEVEL_KEYS;
const DEFAULT_DETAIL_LEVEL = "full";

const DISPLAY_UNITS = {
  altitude_unit: {
    labelKey: "altitude_units",
    default: "both",
    options: { both: "unit_both_alt", m: "unit_m", ft: "unit_ft" },
  },
  distance_unit: {
    labelKey: "distance_units",
    default: "m",
    options: { m: "unit_m", km: "unit_km", mi: "unit_mi", nmi: "unit_nmi" },
  },
  speed_unit: {
    labelKey: "speed_units",
    default: "both",
    options: { both: "unit_both_speed", "km/h": "unit_kmh", mph: "unit_mph", kts: "unit_kts" },
  },
};
const DEFAULT_DISPLAY_UNITS = Object.fromEntries(
  Object.entries(DISPLAY_UNITS).map(([key, units]) => [key, units.default])
);

const DISPLAY_UNIT_ALIASES = {
  altitude_unit: { meters: "m", metre: "m", metres: "m", feet: "ft", foot: "ft" },
  distance_unit: {
    meters: "m",
    metre: "m",
    metres: "m",
    kilometers: "km",
    kilometres: "km",
    kilometer: "km",
    kilometre: "km",
    miles: "mi",
    mile: "mi",
    nm: "nmi",
    nautical: "nmi",
  },
  speed_unit: {
    kmh: "km/h",
    kmph: "km/h",
    kph: "km/h",
    knots: "kts",
    knot: "kts",
    kt: "kts",
  },
};

function resolveDisplayUnit(key, value) {
  const raw = typeof value === "string" ? value.trim().toLowerCase() : "";
  const unit = DISPLAY_UNIT_ALIASES[key]?.[raw] || raw;
  return Object.keys(DISPLAY_UNITS[key].options).includes(unit)
    ? unit
    : DISPLAY_UNITS[key].default;
}

function resolveMapStyle(value) {
  const key = typeof value === "string" ? value.trim().toLowerCase() : "";
  return MAP_STYLES[key] ? key : DEFAULT_MAP_STYLE;
}

function resolveThemeMode(value) {
  const key = typeof value === "string" ? value.trim().toLowerCase() : "";
  return Object.prototype.hasOwnProperty.call(THEME_MODES, key)
    ? key
    : DEFAULT_THEME_MODE;
}

function resolveDetailLevel(value) {
  const key = typeof value === "string" ? value.trim().toLowerCase() : "";
  return Object.prototype.hasOwnProperty.call(DETAIL_LEVELS, key)
    ? key
    : DEFAULT_DETAIL_LEVEL;
}

let leafletLoader = null;

function loadLeaflet() {
  if (window.L) {
    return Promise.resolve(window.L);
  }
  if (leafletLoader) {
    return leafletLoader;
  }
  leafletLoader = new Promise((resolve, reject) => {
    if (!document.querySelector(`link[href="${LEAFLET_CSS}"]`)) {
      const link = document.createElement("link");
      link.rel = "stylesheet";
      link.href = LEAFLET_CSS;
      document.head.appendChild(link);
    }
    const existing = document.querySelector(`script[src="${LEAFLET_JS}"]`);
    if (existing) {
      existing.addEventListener("load", () => resolve(window.L));
      existing.addEventListener("error", reject);
      if (window.L) {
        resolve(window.L);
      }
      return;
    }
    const script = document.createElement("script");
    script.src = LEAFLET_JS;
    script.onload = () => resolve(window.L);
    script.onerror = reject;
    document.head.appendChild(script);
  });
  return leafletLoader;
}

class Flightradar24Card extends HTMLElement {
  static getStubConfig(hass, entities, entitiesFallback) {
    const candidates = [
      ...(entities || []),
      ...(entitiesFallback || []),
    ];
    const entity =
      candidates.find((entityId) => {
        const state = hass?.states?.[entityId];
        return (
          state &&
          Array.isArray(state.attributes?.flights) &&
          typeof state.attributes?.bounds === "string"
        );
      }) ||
      candidates.find((entityId) => entityId.includes("flightradar24")) ||
      "";
    return {
      entity,
      show_header: true,
      show_flights: true,
      scroll_flights: true,
      show_map: true,
      show_tracks: true,
      show_area_center: true,
      show_area: true,
      interactive_map: false,
      clear_selection_on_popup_close: true,
      map_style: DEFAULT_MAP_STYLE,
      theme_mode: DEFAULT_THEME_MODE,
      detail_level: DEFAULT_DETAIL_LEVEL,
      ...DEFAULT_DISPLAY_UNITS,
    };
  }

  static getConfigElement() {
    return document.createElement("flightradar24-card-editor");
  }

  constructor() {
    super();
    this._map = null;
    this._mapInitPromise = null;
    this._resizeObserver = null;
    this._tileLayer = null;
    this._markers = null;
    this._tracks = null;
    this._areaRect = null;
    this._areaCenterMarker = null;
    this._areaCenterMarkerPos = null;
    this._markerById = new Map();
    this._selectedFlightId = null;
    this._openPopupFlightId = null;
    this._rebuildingMarkers = false;
    this._areaBounds = null;
    this._areaMaxBounds = null;
    this._maxBoundsSuspended = false;
    this._lastBoundsKey = null;
    this._lastViewportKey = null;
    this._lastFlightsKey = null;
    this._flightRowById = new Map();
    this._flightSnapshotById = new Map();
    this._lastEntity = null;
    this._lastDarkTiles = null;
  }

  setConfig(config) {
    if (!config || !config.entity) {
      throw new Error(t(this._hass, "please_define_entity"));
    }
    const prev = this._config;
    const next = {
      show_header: true,
      show_flights: true,
      scroll_flights: true,
      show_map: true,
      show_tracks: true,
      show_area_center: true,
      show_area: true,
      interactive_map: false,
      clear_selection_on_popup_close: true,
      map_style: DEFAULT_MAP_STYLE,
      theme_mode: DEFAULT_THEME_MODE,
      detail_level: DEFAULT_DETAIL_LEVEL,
      ...DEFAULT_DISPLAY_UNITS,
      ...config,
    };
    next.map_style = resolveMapStyle(next.map_style);
    next.theme_mode = resolveThemeMode(next.theme_mode);
    next.detail_level = resolveDetailLevel(next.detail_level);
    for (const key of Object.keys(DISPLAY_UNITS)) {
      next[key] = resolveDisplayUnit(key, next[key]);
    }
    const unitsChanged = prev && Object.keys(DISPLAY_UNITS).some(
      (key) => prev[key] !== next[key]
    );
    if (next.zoom != null && next.zoom !== "") {
      const zoom = Number(next.zoom);
      if (Number.isNaN(zoom)) {
        delete next.zoom;
      } else {
        next.zoom = Math.min(19, Math.max(1, Math.round(zoom)));
      }
    } else {
      delete next.zoom;
    }
    if (next.icon_size != null && next.icon_size !== "") {
      const iconSize = Number(next.icon_size);
      if (Number.isNaN(iconSize)) {
        delete next.icon_size;
      } else {
        next.icon_size = Math.min(64, Math.max(12, Math.round(iconSize)));
      }
    } else {
      delete next.icon_size;
    }
    this._config = next;
    if (prev && prev.entity !== this._config.entity) {
      this._lastBoundsKey = null;
      this._lastViewportKey = null;
      this._lastFlightsKey = null;
      this._clearFlightRows();
      this._lastEntity = null;
      this._openPopupFlightId = null;
      this._selectedFlightId = null;
      this._markerById = new Map();
      this._removeAreaCenterMarker();
    } else if (prev && prev.show_tracks !== this._config.show_tracks) {
      // Force marker/track redraw when the option changes.
      this._lastFlightsKey = null;
    } else if (prev && prev.zoom !== this._config.zoom) {
      this._lastViewportKey = null;
    } else if (prev && prev.icon_size !== this._config.icon_size) {
      this._lastFlightsKey = null;
    }
    this._renderShell();
    if (prev && prev.interactive_map !== next.interactive_map) {
      this._configureMapInteraction();
    }
    if (
      prev &&
      (prev.interactive_map !== this._config.interactive_map ||
        prev.show_header !== this._config.show_header ||
        prev.show_flights !== this._config.show_flights ||
        prev.scroll_flights !== this._config.scroll_flights ||
        prev.show_map !== this._config.show_map ||
        prev.show_area_center !== this._config.show_area_center ||
        prev.show_area !== this._config.show_area ||
        prev.show_tracks !== this._config.show_tracks ||
        prev.zoom !== this._config.zoom ||
        prev.icon_size !== this._config.icon_size ||
        prev.map_style !== this._config.map_style ||
        prev.theme_mode !== this._config.theme_mode ||
        prev.detail_level !== this._config.detail_level ||
        unitsChanged)
    ) {
      if (
        prev.map_style !== this._config.map_style ||
        prev.theme_mode !== this._config.theme_mode
      ) {
        this._syncTileLayer();
      }
      this._update();
    }
  }

  set hass(hass) {
    const language = hass?.locale?.language || hass?.language;
    const languageChanged =
      language && language !== (this._hass?.locale?.language || this._hass?.language);
    this._hass = hass;
    localizeCustomCard(
      "flightradar24-card",
      "picker_name",
      "picker_description",
      hass
    );
    const darkTiles = this._wantsDarkTiles();
    if (this._map && this._lastDarkTiles !== darkTiles) {
      this._syncTileLayer();
    } else {
      // Satellite keeps light tiles; still refresh popup/attribution chrome.
      this._applyMapThemeChrome();
    }
    this._update();
    ensureCardTranslations(hass).then((loaded) => {
      if (loaded || languageChanged) {
        localizeCustomCard(
          "flightradar24-card",
          "picker_name",
          "picker_description",
          this._hass
        );
        this._update();
      }
    });
  }

  _isDarkTheme() {
    const mode = resolveThemeMode(this._config?.theme_mode);
    if (mode === "dark") {
      return true;
    }
    if (mode === "light") {
      return false;
    }
    return Boolean(this._hass?.themes?.darkMode);
  }

  _wantsDarkTiles() {
    const styleKey = resolveMapStyle(this._config?.map_style);
    return this._isDarkTheme() && DARK_FILTER_STYLES.has(styleKey);
  }

  _applyMapThemeChrome() {
    const mapEl = this.shadowRoot?.getElementById("map");
    if (mapEl?.classList) {
      mapEl.classList.toggle("map-dark", this._isDarkTheme());
    }
  }

  getCardSize() {
    const header = this._config?.show_header !== false ? 1 : 0;
    const flights = this._config?.show_flights !== false ? 2 : 0;
    const map = this._config?.show_map !== false ? 3 : 0;
    return Math.max(1, map + header + flights);
  }

  getGridOptions() {
    // Sections recommended size must follow content: a fixed row count clips
    // the 16:10 map + flight list under the next card (#368).
    return {
      columns: 12,
      min_columns: 6,
      rows: "auto",
    };
  }

  connectedCallback() {
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
    }
    this._renderShell();
    this._update();
  }

  disconnectedCallback() {
    this._destroyMap();
  }

  _destroyMap() {
    this._resizeObserver?.disconnect();
    this._resizeObserver = null;
    if (this._map) {
      try {
        this._map.remove();
      } catch (_error) {
        // ignore — container may already be gone on refresh
      }
      this._map = null;
    }
    this._mapInitPromise = null;
    this._tileLayer = null;
    const mapEl = this.shadowRoot?.getElementById("map");
    if (mapEl) {
      // Leaflet leaves _leaflet_id on the node; clear so re-init works.
      if (mapEl._leaflet_id) {
        delete mapEl._leaflet_id;
      }
      mapEl.innerHTML = "";
    }
    this._markers = null;
    this._tracks = null;
    this._areaRect = null;
    this._areaCenterMarker = null;
    this._areaCenterMarkerPos = null;
    this._markerById = new Map();
    this._selectedFlightId = null;
    this._openPopupFlightId = null;
    this._rebuildingMarkers = false;
    this._areaBounds = null;
    this._areaMaxBounds = null;
    this._maxBoundsSuspended = false;
    this._lastBoundsKey = null;
    this._lastViewportKey = null;
    this._lastFlightsKey = null;
    this._clearFlightRows();
  }

  _clearFlightRows() {
    this._flightRowById = new Map();
    this._flightSnapshotById = new Map();
  }

  _parseBounds(bounds) {
    if (!bounds || typeof bounds !== "string") {
      return null;
    }
    const parts = bounds.split(",").map((value) => Number(value.trim()));
    if (parts.length !== 4 || parts.some((value) => Number.isNaN(value))) {
      return null;
    }
    const [north, south, west, east] = parts;
    return {
      north,
      south,
      west,
      east,
      lat: (north + south) / 2,
      lon: (west + east) / 2,
    };
  }

  _escape(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  _flightLabel(flight) {
    return (
      flight.flight_number ||
      flight.callsign ||
      flight.aircraft_registration ||
      "—"
    );
  }

  /**
   * Backend sets aircraft_category via is_helicopter() (callsign / model / ICAO).
   */
  _isHelicopter(flight) {
    return String(flight?.aircraft_category || "").toLowerCase() === "helicopter";
  }

  /**
   * List icon: helicopters use mdi:helicopter; airplanes use flight phase.
   * on_ground: 0 in air, 1 on ground. vertical_speed in ft/min.
   */
  _flightIcon(flight) {
    if (this._isHelicopter(flight)) {
      return "mdi:helicopter";
    }
    if (Number(flight.on_ground) === 1 || flight.on_ground === true) {
      return "mdi:airplane-check";
    }
    const vs = Number(flight.vertical_speed);
    if (!Number.isNaN(vs)) {
      if (vs > 0) {
        return "mdi:airplane-takeoff";
      }
      if (vs < 0) {
        return "mdi:airplane-landing";
      }
    }
    return "mdi:airplane";
  }

  _formatNumber(value, digits = 0) {
    if (value == null || value === "") {
      return null;
    }
    const number = Number(value);
    if (Number.isNaN(number)) {
      return String(value);
    }
    return number.toFixed(digits);
  }

  /** Ground speed. Source unit is knots. */
  _formatSpeed(knots) {
    if (knots == null || knots === "") {
      return null;
    }
    const kts = Number(knots);
    if (!Number.isFinite(kts)) {
      return null;
    }
    const kmh = Math.round(kts * 1.852);
    switch (this._config?.speed_unit) {
      case "km/h":
        return `${kmh} km/h`;
      case "mph":
        return `${Math.round(kts * 1.852 / 1.609344)} mph`;
      case "kts":
        return `${Math.round(kts)} kts`;
      default:
        return `${kmh} km/h (${Math.round(kts)} kts)`;
    }
  }

  /** Altitude. Source unit is feet. */
  _formatAltitude(feet) {
    if (feet == null || feet === "") {
      return null;
    }
    const ft = Number(feet);
    if (!Number.isFinite(ft)) {
      return null;
    }
    const meters = Math.round(ft * 0.3048);
    switch (this._config?.altitude_unit) {
      case "m":
        return `${meters} m`;
      case "ft":
        return `${Math.round(ft)} ft`;
      default:
        return `${meters} m (${Math.round(ft)} ft)`;
    }
  }

  /** Distance. Source unit is kilometers. */
  _formatDistance(kilometers) {
    if (kilometers == null || kilometers === "") {
      return null;
    }
    const km = Number(kilometers);
    if (!Number.isFinite(km)) {
      return null;
    }
    switch (this._config?.distance_unit) {
      case "km":
        return `${km.toFixed(2)} km`;
      case "mi":
        return `${(km / 1.609344).toFixed(2)} mi`;
      case "nmi":
        return `${(km / 1.852).toFixed(2)} nmi`;
      default:
        return `${Math.round(km * 1000)} m`;
    }
  }

  _aircraftLabel(flight) {
    const model = flight.aircraft_model || flight.aircraft_code || "";
    const reg = String(flight.aircraft_registration || "").trim();
    if (model && reg) {
      return `${model} (${reg})`;
    }
    return model || reg || "";
  }

  _routeEndpointCity(flight, side) {
    const compact =
      resolveDetailLevel(this._config?.detail_level) === "compact";
    if (side === "origin") {
      if (compact) {
        return (
          flight.airport_origin_code_iata || flight.airport_origin_city || ""
        );
      }
      return flight.airport_origin_city || flight.airport_origin_code_iata || "";
    }
    if (compact) {
      return (
        flight.airport_destination_code_iata ||
        flight.airport_destination_city ||
        ""
      );
    }
    return (
      flight.airport_destination_city ||
      flight.airport_destination_code_iata ||
      ""
    );
  }

  /** Display snapshot used to patch flight rows without rebuilding the list. */
  _flightRowSnapshot(flight) {
    const originCode = flight.airport_origin_country_code || "";
    const destCode = flight.airport_destination_country_code || "";
    return {
      id: this._flightId(flight),
      label: this._flightLabel(flight),
      fr24Url: this._flightFr24Url(flight) || "",
      icon: this._flightIcon(flight),
      aircraft: this._aircraftLabel(flight),
      airline: flight.airline_short || flight.airline || "",
      originCity: this._routeEndpointCity(flight, "origin"),
      originCode: String(originCode).length === 2 ? String(originCode).toUpperCase() : "",
      originName:
        flight.airport_origin_country_name || flight.airport_origin_country_code || "",
      destCity: this._routeEndpointCity(flight, "dest"),
      destCode: String(destCode).length === 2 ? String(destCode).toUpperCase() : "",
      destName:
        flight.airport_destination_country_name ||
        flight.airport_destination_country_code ||
        "",
      depTime: this._flightLegTime(flight, "departure") || "",
      arrTime: this._flightLegTime(flight, "arrival") || "",
      progress: this._flightProgressInfo(flight),
      distance: this._formatDistance(flight.distance),
      closest: this._formatDistance(flight.closest_distance),
      speed: this._formatSpeed(flight.ground_speed),
      altitude: this._formatAltitude(flight.altitude),
      squawk: formatSquawk(this._hass, flight.squawk),
      selected: this._selectedFlightId === this._flightId(flight),
    };
  }

  _formatTimestamp(value) {
    if (value == null || value === "") {
      return null;
    }
    const seconds = Number(value);
    if (Number.isNaN(seconds) || seconds <= 0) {
      return null;
    }
    const date = new Date(seconds * 1000);
    if (Number.isNaN(date.getTime())) {
      return null;
    }
    const hours = String(date.getHours()).padStart(2, "0");
    const minutes = String(date.getMinutes()).padStart(2, "0");
    return `${hours}:${minutes}`;
  }

  _flightLegFields(leg) {
    return leg === "departure"
      ? [
          "time_real_departure",
          "time_estimated_departure",
          "time_scheduled_departure",
        ]
      : [
          "time_real_arrival",
          "time_estimated_arrival",
          "time_scheduled_arrival",
        ];
  }

  _flightLegTimestamp(flight, leg) {
    for (const field of this._flightLegFields(leg)) {
      const value = Number(flight?.[field]);
      if (Number.isFinite(value) && value > 0) {
        return value;
      }
    }
    return null;
  }

  _flightLegTime(flight, leg) {
    return this._formatTimestamp(this._flightLegTimestamp(flight, leg));
  }

  _hasPosition(flight) {
    return (
      flight &&
      flight.latitude != null &&
      flight.longitude != null &&
      !Number.isNaN(Number(flight.latitude)) &&
      !Number.isNaN(Number(flight.longitude))
    );
  }

  _airportPoint(flight, side) {
    const latKey =
      side === "origin"
        ? "airport_origin_latitude"
        : "airport_destination_latitude";
    const lonKey =
      side === "origin"
        ? "airport_origin_longitude"
        : "airport_destination_longitude";
    if (flight?.[latKey] == null || flight?.[lonKey] == null) {
      return null;
    }
    const lat = Number(flight[latKey]);
    const lon = Number(flight[lonKey]);
    if (!Number.isFinite(lat) || !Number.isFinite(lon)) {
      return null;
    }
    return [lat, lon];
  }

  _formatDurationClock(seconds) {
    if (!Number.isFinite(seconds)) {
      return null;
    }
    const totalMinutes = Math.max(0, Math.round(Math.abs(seconds) / 60));
    const hours = Math.floor(totalMinutes / 60);
    const minutes = totalMinutes % 60;
    return `${String(hours).padStart(2, "0")}:${String(minutes).padStart(2, "0")}`;
  }

  _formatDistanceKm(kilometers) {
    if (!Number.isFinite(kilometers) || kilometers < 0) {
      return null;
    }
    // Approximate great-circle estimate — mark with ~ like FR24.
    return `~${formatLocaleNumber(this._hass, kilometers)} km`;
  }

  _haversineKm(lat1, lon1, lat2, lon2) {
    const toRad = (deg) => (deg * Math.PI) / 180;
    const earthKm = 6371;
    const dLat = toRad(lat2 - lat1);
    const dLon = toRad(lon2 - lon1);
    const a =
      Math.sin(dLat / 2) ** 2 +
      Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
    return 2 * earthKm * Math.asin(Math.min(1, Math.sqrt(a)));
  }

  /**
   * FR24-style progress: yellow flown segment + labels
   * "~3,237 km, 04:10 ago" / "~8,998 km, in 10:34".
   */
  _flightProgressInfo(flight) {
    if (!flight) {
      return null;
    }
    const origin = this._airportPoint(flight, "origin");
    const destination = this._airportPoint(flight, "destination");
    const current = this._hasPosition(flight)
      ? [Number(flight.latitude), Number(flight.longitude)]
      : null;
    const now = Date.now() / 1000;
    const departure = this._flightLegTimestamp(flight, "departure");
    const arrival = this._flightLegTimestamp(flight, "arrival");
    const realArrival = Number(flight.time_real_arrival);
    const onGround =
      Number(flight.on_ground) === 1 || flight.on_ground === true;
    const arrived =
      (Number.isFinite(realArrival) && realArrival > 0) ||
      (onGround &&
        arrival != null &&
        arrival <= now &&
        departure != null &&
        departure < now);
    const departed =
      (departure != null && departure <= now) ||
      (current != null && !(onGround && departure != null && departure > now));

    let flownKm = null;
    let remainKm = null;
    if (arrived && origin && destination) {
      flownKm = this._haversineKm(
        origin[0],
        origin[1],
        destination[0],
        destination[1]
      );
      remainKm = 0;
    } else if (current && origin && destination) {
      flownKm = this._haversineKm(origin[0], origin[1], current[0], current[1]);
      remainKm = this._haversineKm(
        current[0],
        current[1],
        destination[0],
        destination[1]
      );
    } else if (current && origin) {
      flownKm = this._haversineKm(origin[0], origin[1], current[0], current[1]);
    } else if (current && destination) {
      remainKm = this._haversineKm(
        current[0],
        current[1],
        destination[0],
        destination[1]
      );
    } else if (origin && destination) {
      flownKm = 0;
      remainKm = this._haversineKm(
        origin[0],
        origin[1],
        destination[0],
        destination[1]
      );
    } else {
      return null;
    }

    const flown = flownKm != null ? Math.max(0, flownKm) : 0;
    const remain = remainKm != null ? Math.max(0, remainKm) : 0;
    const total = flown + remain;
    let percent = 0;
    if (arrived) {
      percent = 100;
    } else if (total > 0) {
      percent = Math.min(100, Math.max(0, (flown / total) * 100));
    }

    let leftLabel = "";
    if (flownKm != null) {
      const dist = this._formatDistanceKm(flown);
      if (departed && departure != null && now >= departure) {
        const ago = this._formatDurationClock(now - departure);
        leftLabel = ago
          ? t(this._hass, "progress_ago", { dist, clock: ago })
          : dist;
      } else {
        leftLabel = dist;
      }
    }

    let rightLabel = "";
    if (arrived) {
      rightLabel =
        remainKm != null
          ? t(this._hass, "progress_arrived", {
              dist: this._formatDistanceKm(0),
            })
          : t(this._hass, "arrived");
    } else if (remainKm != null) {
      const dist = this._formatDistanceKm(remain);
      let until = null;
      if (!departed && departure != null && departure > now) {
        until = departure - now;
      } else if (arrival != null && arrival > now) {
        until = arrival - now;
      } else if (arrival != null && arrival <= now) {
        rightLabel = t(this._hass, "progress_arriving", { dist });
      }
      if (until != null) {
        const clock = this._formatDurationClock(until);
        rightLabel = clock
          ? t(this._hass, "progress_in", { dist, clock })
          : dist;
      } else if (!rightLabel) {
        rightLabel = dist;
      }
    }

    if (!leftLabel && !rightLabel) {
      return null;
    }
    return {
      percent: Math.round(percent * 10) / 10,
      leftLabel,
      rightLabel,
    };
  }

  _flightFr24Url(flight) {
    if (!flight) {
      return null;
    }
    const id =
      flight.id != null && flight.id !== "" ? String(flight.id).trim() : "";
    const flightNumber = String(flight.flight_number || "").trim();
    const callsign = String(flight.callsign || "").trim();
    const reg = String(flight.aircraft_registration || "").trim();
    const rawType = String(flight.tracked_type || "").toLowerCase();

    // Schedule entries use flight-number pages; callsign/id live URLs 404.
    if (rawType === "schedule" || rawType === "scheduled") {
      const slug = flightNumber || callsign;
      if (slug) {
        return `https://www.flightradar24.com/data/flights/${encodeURIComponent(
          slug.toLowerCase()
        )}`;
      }
      if (reg) {
        return `https://www.flightradar24.com/data/aircraft/${encodeURIComponent(reg)}`;
      }
      return null;
    }

    if (rawType === "aircraft" && reg) {
      return `https://www.flightradar24.com/data/aircraft/${encodeURIComponent(reg)}`;
    }

    const slug = callsign || flightNumber || reg;
    if (id && slug) {
      return `https://fr24.com/${encodeURIComponent(slug)}/${encodeURIComponent(id)}`;
    }
    if (slug) {
      return `https://www.flightradar24.com/${encodeURIComponent(slug)}`;
    }
    if (id) {
      return `https://www.flightradar24.com/${encodeURIComponent(id)}`;
    }
    return null;
  }

  _flightFr24IconLink(url) {
    if (!url) {
      return "";
    }
    return (
      `<a class="popup-fr24-link" href="${this._escape(url)}" target="_blank" ` +
      `rel="noopener noreferrer" title="${this._escape(t(this._hass, "open_fr24"))}" ` +
      `onclick="event.stopPropagation();" aria-label="${this._escape(t(this._hass, "open_fr24"))}">↗</a>`
    );
  }

  _routeEndpointText(city, time) {
    const parts = [];
    if (city) {
      parts.push(city);
    }
    if (time) {
      parts.push(time);
    }
    return parts.join(" ");
  }

  _ensureFlagImg(container, countryCode, title) {
    if (!countryCode || String(countryCode).length !== 2) {
      const existing = container.querySelector(":scope > img.flag");
      if (existing) {
        existing.remove();
      }
      return;
    }
    const code = String(countryCode).toUpperCase();
    const lower = code.toLowerCase();
    const label = title || code;
    const src = `/flightradar24/flags/${lower}.svg`;
    let img = container.querySelector(":scope > img.flag");
    if (!img) {
      img = document.createElement("img");
      img.className = "flag";
      img.width = 16;
      img.height = 12;
      img.decoding = "sync";
      img.onerror = () => {
        img.style.display = "none";
      };
      container.insertBefore(img, container.firstChild);
    }
    if (img.getAttribute("src") !== src) {
      img.style.display = "";
      img.src = src;
    }
    if (img.alt !== code) {
      img.alt = code;
    }
    if (img.title !== label) {
      img.title = label;
    }
  }

  _setOptionalText(parent, className, value) {
    let el = parent.querySelector(`:scope > .${className}`);
    if (!value) {
      if (el) {
        el.remove();
      }
      return;
    }
    if (!el) {
      el = document.createElement("span");
      el.className = className;
      if (className === "flight-type") {
        const airline = parent.querySelector(":scope > .muted");
        if (airline) {
          parent.insertBefore(el, airline);
        } else {
          parent.appendChild(el);
        }
      } else {
        parent.appendChild(el);
      }
    }
    if (el.textContent !== value) {
      el.textContent = value;
    }
  }

  _setFlightLabel(mainEl, label, fr24Url) {
    let link = mainEl.querySelector(":scope > a.flight-link");
    let strong = mainEl.querySelector(":scope > strong");
    if (fr24Url) {
      if (strong) {
        strong.remove();
        strong = null;
      }
      if (!link) {
        link = document.createElement("a");
        link.className = "flight-link";
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.title = t(this._hass, "open_fr24");
        link.addEventListener("click", (event) => event.stopPropagation());
        const icon = mainEl.querySelector("ha-icon");
        if (icon && icon.nextSibling) {
          mainEl.insertBefore(link, icon.nextSibling);
        } else if (icon) {
          mainEl.appendChild(link);
        } else {
          mainEl.insertBefore(link, mainEl.firstChild);
        }
      }
      if (link.href !== fr24Url) {
        link.href = fr24Url;
      }
      if (link.textContent !== label) {
        link.textContent = label;
      }
      return;
    }
    if (link) {
      link.remove();
      link = null;
    }
    if (!strong) {
      strong = document.createElement("strong");
      const icon = mainEl.querySelector("ha-icon");
      if (icon && icon.nextSibling) {
        mainEl.insertBefore(strong, icon.nextSibling);
      } else if (icon) {
        mainEl.appendChild(strong);
      } else {
        mainEl.insertBefore(strong, mainEl.firstChild);
      }
    }
    if (strong.textContent !== label) {
      strong.textContent = label;
    }
  }

  _setRouteEndpoint(routeEl, side, snap) {
    const isOrigin = side === "origin";
    const city = isOrigin ? snap.originCity : snap.destCity;
    const time = isOrigin ? snap.depTime : snap.arrTime;
    const code = isOrigin ? snap.originCode : snap.destCode;
    const name = isOrigin ? snap.originName : snap.destName;
    const text = this._routeEndpointText(city, time);
    const selector = `:scope > [data-endpoint="${side}"]`;
    let endpoint = routeEl.querySelector(selector);

    if (!text) {
      if (endpoint) {
        endpoint.remove();
      }
      return;
    }

    if (!endpoint) {
      endpoint = document.createElement("span");
      endpoint.dataset.endpoint = side;
      endpoint.className = "route-endpoint";
      const sep = routeEl.querySelector(":scope > .route-sep");
      if (isOrigin) {
        routeEl.insertBefore(endpoint, routeEl.firstChild);
      } else if (sep && sep.nextSibling) {
        routeEl.insertBefore(endpoint, sep.nextSibling);
      } else {
        routeEl.appendChild(endpoint);
      }
    }

    this._ensureFlagImg(endpoint, code, name);

    let textEl = endpoint.querySelector(":scope > span.endpoint-text");
    if (!textEl) {
      textEl = document.createElement("span");
      textEl.className = "endpoint-text";
      endpoint.appendChild(textEl);
    }
    if (textEl.textContent !== text) {
      textEl.textContent = text;
    }
  }

  _syncRouteSep(routeEl) {
    const origin = routeEl.querySelector(':scope > [data-endpoint="origin"]');
    const dest = routeEl.querySelector(':scope > [data-endpoint="dest"]');
    let sep = routeEl.querySelector(":scope > .route-sep");
    if (origin && dest) {
      if (!sep) {
        sep = document.createElement("span");
        sep.className = "route-sep";
        sep.textContent = "→";
      }
      if (origin.nextSibling !== sep) {
        routeEl.insertBefore(sep, origin.nextSibling);
      }
    } else if (sep) {
      sep.remove();
    }
  }

  _setProgress(row, snap) {
    const info = snap.progress;
    let progress = row.querySelector(":scope > .flight-progress");
    if (!info) {
      if (progress) {
        progress.remove();
      }
      return;
    }
    if (!progress) {
      progress = document.createElement("div");
      progress.className = "flight-progress";
      progress.innerHTML = `
        <div class="flight-progress-track">
          <div class="flight-progress-flown"></div>
          <div class="flight-progress-plane" aria-hidden="true"></div>
        </div>
        <div class="flight-progress-labels">
          <span class="flight-progress-left"></span>
          <span class="flight-progress-right"></span>
        </div>
      `;
      const meta = row.querySelector(":scope > .flight-meta");
      if (meta) {
        row.insertBefore(progress, meta);
      } else {
        row.appendChild(progress);
      }
    }
    const flown = progress.querySelector(".flight-progress-flown");
    const plane = progress.querySelector(".flight-progress-plane");
    const left = progress.querySelector(".flight-progress-left");
    const right = progress.querySelector(".flight-progress-right");
    const pct = `${info.percent}%`;
    if (flown && flown.style.width !== pct) {
      flown.style.width = pct;
    }
    if (plane && plane.style.left !== pct) {
      plane.style.left = pct;
    }
    if (left && left.textContent !== info.leftLabel) {
      left.textContent = info.leftLabel;
    }
    if (right && right.textContent !== info.rightLabel) {
      right.textContent = info.rightLabel;
    }
  }

  _metaItems(snap) {
    const items = [];
    if (snap.distance != null) {
      items.push({
        text: t(this._hass, "meta_dist", { distance: snap.distance }),
      });
    }
    if (snap.closest != null) {
      items.push({
        text: t(this._hass, "meta_closest", { distance: snap.closest }),
      });
    }
    if (snap.speed) {
      items.push({ text: snap.speed });
    }
    if (snap.altitude) {
      items.push({ text: snap.altitude });
    }
    if (snap.squawk) {
      items.push(snap.squawk);
    }
    return items;
  }

  _setMeta(row, snap) {
    const stats = this._metaItems(snap);
    let meta = row.querySelector(":scope > .flight-meta");
    if (!stats.length) {
      if (meta) {
        meta.remove();
      }
      return;
    }
    if (!meta) {
      meta = document.createElement("div");
      meta.className = "flight-meta";
      row.appendChild(meta);
    }

    const existing = [...meta.children];
    stats.forEach((item, index) => {
      let span = existing[index];
      if (!span) {
        span = document.createElement("span");
        meta.appendChild(span);
      }
      if (span.textContent !== item.text) {
        span.textContent = item.text;
      }
      span.classList.toggle("squawk-emergency", !!item.emergency);
      if (item.title) {
        span.title = item.title;
      } else {
        span.removeAttribute("title");
      }
    });
    for (let i = stats.length; i < existing.length; i++) {
      existing[i].remove();
    }
  }

  _createFlightRow(snap) {
    const row = document.createElement("div");
    row.className = `flight${snap.selected ? " selected" : ""}`;
    row.dataset.flightId = snap.id;

    const main = document.createElement("div");
    main.className = "flight-main";

    const icon = document.createElement("ha-icon");
    icon.setAttribute("icon", snap.icon);
    main.appendChild(icon);

    row.appendChild(main);

    const route = document.createElement("div");
    route.className = "flight-route";
    row.appendChild(route);

    this._patchFlightRow(row, snap, null);
    return row;
  }

  _patchFlightRow(row, snap, prev) {
    row.classList.toggle("selected", !!snap.selected);

    const main = row.querySelector(":scope > .flight-main");
    if (!main) {
      return;
    }

    const icon = main.querySelector("ha-icon");
    if (icon && (!prev || prev.icon !== snap.icon)) {
      icon.setAttribute("icon", snap.icon);
    }

    if (
      !prev ||
      prev.label !== snap.label ||
      prev.fr24Url !== snap.fr24Url
    ) {
      this._setFlightLabel(main, snap.label, snap.fr24Url);
    }

    if (!prev || prev.aircraft !== snap.aircraft) {
      this._setOptionalText(main, "flight-type", snap.aircraft);
    }
    if (!prev || prev.airline !== snap.airline) {
      this._setOptionalText(main, "muted", snap.airline);
    }

    const hasRoute =
      !!(snap.originCity || snap.depTime || snap.destCity || snap.arrTime);
    let route = row.querySelector(":scope > .flight-route");
    if (!hasRoute) {
      if (route) {
        route.remove();
      }
    } else {
      if (!route) {
        route = document.createElement("div");
        route.className = "flight-route";
        const progressEl = row.querySelector(":scope > .flight-progress");
        const meta = row.querySelector(":scope > .flight-meta");
        const before = progressEl || meta;
        if (before) {
          row.insertBefore(route, before);
        } else {
          row.appendChild(route);
        }
      }
      if (
        !prev ||
        prev.originCity !== snap.originCity ||
        prev.depTime !== snap.depTime ||
        prev.originCode !== snap.originCode ||
        prev.originName !== snap.originName
      ) {
        this._setRouteEndpoint(route, "origin", snap);
      }
      if (
        !prev ||
        prev.destCity !== snap.destCity ||
        prev.arrTime !== snap.arrTime ||
        prev.destCode !== snap.destCode ||
        prev.destName !== snap.destName
      ) {
        this._setRouteEndpoint(route, "dest", snap);
      }
      this._syncRouteSep(route);
    }

    const prevProgress = prev?.progress;
    const nextProgress = snap.progress;
    if (
      !prev ||
      prevProgress?.percent !== nextProgress?.percent ||
      prevProgress?.leftLabel !== nextProgress?.leftLabel ||
      prevProgress?.rightLabel !== nextProgress?.rightLabel ||
      !!prevProgress !== !!nextProgress
    ) {
      this._setProgress(row, snap);
    }

    if (
      !prev ||
      prev.distance !== snap.distance ||
      prev.closest !== snap.closest ||
      prev.speed !== snap.speed ||
      prev.altitude !== snap.altitude ||
      prev.squawk?.text !== snap.squawk?.text ||
      prev.squawk?.emergency !== snap.squawk?.emergency ||
      prev.squawk?.title !== snap.squawk?.title
    ) {
      this._setMeta(row, snap);
    }
  }

  _bindFlightsList(flightsEl) {
    if (!flightsEl || flightsEl._frClickBound) {
      return;
    }
    flightsEl._frClickBound = true;
    flightsEl.addEventListener("click", (event) => {
      if (event.target.closest("a")) {
        return;
      }
      const row = event.target.closest(".flight[data-flight-id]");
      if (!row) {
        return;
      }
      const flightId = row.dataset.flightId;
      if (!flightId) {
        return;
      }
      this._selectFlight(flightId, { openPopup: true });
    });
  }

  _syncFlightListSelection({ scrollToSelected = false } = {}) {
    for (const [id, row] of this._flightRowById) {
      row.classList.toggle("selected", id === this._selectedFlightId);
      const snap = this._flightSnapshotById.get(id);
      if (snap) {
        snap.selected = id === this._selectedFlightId;
      }
    }
    if (!scrollToSelected || !this._selectedFlightId) {
      return;
    }
    const selectedRow = this._flightRowById.get(this._selectedFlightId);
    if (selectedRow) {
      selectedRow.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
  }

  async _selectFlight(flightId, { scrollList = false, openPopup = false } = {}) {
    this._selectedFlightId = flightId;
    this._syncFlightListSelection({ scrollToSelected: scrollList });

    if (!this._map) {
      return;
    }
    const L = await loadLeaflet();
    this._drawTracks(L, this._positionedFlights || []);

    if (!openPopup) {
      return;
    }
    const marker = this._markerById?.get(flightId);
    if (!marker) {
      return;
    }
    this._unlockMapForPopup(this._map);
    marker.openPopup();
    const popup = marker.getPopup();
    if (popup) {
      this._keepPopupInView(this._map, marker, popup);
    }
  }

  /**
   * Reconcile the flights list in place: patch changed fields, append new
   * rows, remove rows that left the sensor. Never replaces the whole list
   * via innerHTML — that destroyed flag <img> nodes and caused #306 flicker.
   */
  _syncFlightsListScroll(flightsEl) {
    if (!flightsEl?.classList) {
      return;
    }
    // false = grow with content (no inner scrollbar); default keeps 280px cap.
    flightsEl.classList.toggle(
      "no-scroll",
      this._config?.scroll_flights === false
    );
  }

  _renderFlightsList(flights, { scrollToSelected = false } = {}) {
    const flightsEl = this.shadowRoot?.getElementById("flights");
    if (!flightsEl || this._config?.show_flights === false) {
      return;
    }
    this._bindFlightsList(flightsEl);
    flightsEl.style.display = "flex";
    this._syncFlightsListScroll(flightsEl);

    // Shell rebuild leaves detached nodes in the maps — drop them.
    if (this._flightRowById.size) {
      const sample = this._flightRowById.values().next().value;
      if (sample && sample.parentElement !== flightsEl) {
        this._clearFlightRows();
      }
    }

    const list = Array.isArray(flights) ? flights : [];

    if (!list.length) {
      for (const row of this._flightRowById.values()) {
        row.remove();
      }
      this._clearFlightRows();
      if (!flightsEl.querySelector(":scope > .empty")) {
        flightsEl.replaceChildren();
        const empty = document.createElement("div");
        empty.className = "empty";
        empty.textContent = t(this._hass, "no_flights");
        flightsEl.appendChild(empty);
      }
      return;
    }

    const emptyEl = flightsEl.querySelector(":scope > .empty");
    if (emptyEl) {
      emptyEl.remove();
    }

    const nextIds = new Set();
    const orderedRows = [];

    for (const flight of list) {
      const snap = this._flightRowSnapshot(flight);
      const id = snap.id;
      nextIds.add(id);

      let row = this._flightRowById.get(id);
      const prev = this._flightSnapshotById.get(id);
      if (!row) {
        row = this._createFlightRow(snap);
        this._flightRowById.set(id, row);
      } else {
        this._patchFlightRow(row, snap, prev);
      }
      this._flightSnapshotById.set(id, snap);
      orderedRows.push(row);
    }

    for (const [id, row] of [...this._flightRowById.entries()]) {
      if (!nextIds.has(id)) {
        row.remove();
        this._flightRowById.delete(id);
        this._flightSnapshotById.delete(id);
      }
    }

    // Keep DOM order aligned with the sensor without recreating nodes.
    let previous = null;
    for (const row of orderedRows) {
      if (previous === null) {
        if (flightsEl.firstChild !== row) {
          flightsEl.insertBefore(row, flightsEl.firstChild);
        }
      } else if (previous.nextSibling !== row) {
        flightsEl.insertBefore(row, previous.nextSibling);
      }
      previous = row;
    }

    if (scrollToSelected && this._selectedFlightId) {
      const selectedRow = this._flightRowById.get(this._selectedFlightId);
      if (selectedRow) {
        selectedRow.scrollIntoView({ block: "nearest", behavior: "smooth" });
      }
    }
  }

  _styles() {
    return `
      :host { display: block; }
      ha-card { overflow: hidden; }
      .header {
        display: flex;
        justify-content: space-between;
        align-items: baseline;
        padding: 12px 16px 8px;
        gap: 8px;
      }
      .header h2 {
        margin: 0;
        font-size: 1.1rem;
        font-weight: 500;
        color: var(--primary-text-color);
      }
      .count {
        color: var(--secondary-text-color);
        font-size: 0.9rem;
      }
      .map-wrap {
        position: relative;
        width: 100%;
        aspect-ratio: 16 / 10;
        background: var(--divider-color);
        z-index: 0;
      }
      .map-actions {
        position: absolute;
        top: 10px;
        right: 10px;
        z-index: 1000;
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        max-width: calc(100% - 64px);
      }
      .map-actions[hidden], .map-actions button[hidden] { display: none; }
      .map-actions button {
        min-height: 44px;
        padding: 8px 12px;
        border: 1px solid var(--divider-color);
        border-radius: 4px;
        background: var(--card-background-color, white);
        color: var(--primary-text-color, black);
        cursor: pointer;
        font: inherit;
      }
      #map {
        width: 100%;
        height: 100%;
      }
      #map.map-dark {
        background: #1f1f1f;
      }
      /* Dark OSM/topo tiles without a key-gated dark provider (#366). */
      .map-tiles-dark {
        filter: brightness(0.6) invert(1) contrast(3) hue-rotate(200deg)
          saturate(0.3) brightness(0.7);
      }
      /* Light default: HA dark themes inject light text, so keep opaque light
         surfaces with dark type (same approach as the aircraft popup, #310). */
      .leaflet-control-attribution {
        background: rgba(255, 255, 255, 0.9);
        color: #333;
        font-size: 11px;
        line-height: 1.3;
        max-width: calc(100% - 10px);
        margin: 0;
        padding: 2px 6px;
        box-sizing: border-box;
      }
      .leaflet-control-attribution a {
        color: #0078a8;
      }
      /* Match HA map card dark chrome when theme_mode wants dark (#366). */
      #map.map-dark .leaflet-control-attribution {
        background: rgba(28, 28, 28, 0.75);
        color: #fff;
      }
      #map.map-dark .leaflet-control-attribution a {
        color: rgba(255, 255, 255, 0.85);
      }
      #map.map-dark .leaflet-bar a {
        background-color: #1c1c1c;
        color: #fff;
        border-bottom-color: #313131;
      }
      #map.map-dark .leaflet-bar a:hover {
        background-color: #313131;
      }
      .warning, .empty {
        padding: 16px;
        color: var(--secondary-text-color);
      }
      .flights {
        padding: 8px 16px 16px;
        display: flex;
        flex-direction: column;
        gap: 10px;
        max-height: 280px;
        overflow: auto;
      }
      .flights.no-scroll {
        max-height: none;
        overflow: visible;
      }
      .flight {
        border-top: 1px solid var(--divider-color);
        padding: 8px 8px 0;
        margin: 0 -8px;
        cursor: pointer;
      }
      .flight.selected {
        background: color-mix(in srgb, var(--primary-color, #03a9f4) 14%, transparent);
        border-radius: 8px;
        box-shadow: inset 0 0 0 2px var(--primary-color, #03a9f4);
      }
      .flight.selected + .flight {
        border-top-color: transparent;
      }
      .flight-main {
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        gap: 8px;
        color: var(--primary-text-color);
      }
      .flight-main ha-icon {
        --mdc-icon-size: 18px;
        color: var(--state-icon-color, var(--primary-color));
        flex-shrink: 0;
      }
      .flight-main .flight-type {
        color: var(--secondary-text-color);
      }
      .flight-link {
        font-weight: 600;
        color: var(--primary-color, #03a9f4);
        text-decoration: none;
      }
      .flight-link:hover {
        text-decoration: underline;
      }
      .flight-route,
      .flight-progress,
      .flight-meta {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 6px 10px;
        margin-top: 4px;
        margin-left: 26px;
        color: var(--secondary-text-color);
        font-size: 0.85rem;
      }
      .squawk-emergency {
        color: #e53935;
        font-weight: 600;
      }
      .flight-progress {
        flex-direction: column;
        align-items: stretch;
        gap: 4px;
        max-width: calc(100% - 26px);
      }
      .flight-progress-track {
        position: relative;
        height: 4px;
        border-radius: 999px;
        background: color-mix(in srgb, var(--secondary-text-color) 28%, transparent);
        overflow: visible;
      }
      .flight-progress-flown {
        height: 100%;
        border-radius: 999px;
        background: #f5c518;
        width: 0%;
      }
      .flight-progress-plane {
        position: absolute;
        top: 50%;
        width: 10px;
        height: 10px;
        margin-left: -5px;
        border-radius: 50%;
        background: var(--primary-text-color, #212121);
        border: 2px solid #f5c518;
        box-sizing: border-box;
        transform: translateY(-50%);
        pointer-events: none;
      }
      .flight-progress-labels {
        display: flex;
        justify-content: space-between;
        gap: 12px;
        font-size: 0.78rem;
        line-height: 1.3;
      }
      .flight-progress-left,
      .flight-progress-right {
        color: var(--secondary-text-color);
      }
      .flight-progress-right {
        text-align: right;
      }
      .flight-route .route-endpoint {
        display: inline-flex;
        align-items: center;
        gap: 6px;
      }
      .flight-route .flag {
        width: 16px;
        height: 12px;
        vertical-align: middle;
        border-radius: 2px;
        object-fit: cover;
        flex-shrink: 0;
        background: transparent;
        filter: none !important;
        box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.15);
      }
      .route-sep {
        opacity: 0.7;
      }
      .muted { color: var(--secondary-text-color); font-weight: 400; }
      .ac-icon {
        background: transparent;
        border: none;
      }
      .ac-marker {
        width: 28px;
        height: 28px;
        display: flex;
        align-items: center;
        justify-content: center;
        color: var(--primary-color, #03a9f4);
        filter: drop-shadow(0 1px 2px rgba(0, 0, 0, 0.45));
        transform-origin: center center;
      }
      .ac-marker svg {
        width: 26px;
        height: 26px;
        fill: currentColor;
      }
      .area-center-icon {
        background: transparent;
        border: none;
      }
      .area-center-marker {
        width: 24px;
        height: 24px;
        display: flex;
        align-items: center;
        justify-content: center;
        color: var(--accent-color, #ff5722);
        filter: drop-shadow(0 1px 2px rgba(0, 0, 0, 0.45));
      }
      .area-center-marker svg {
        width: 22px;
        height: 22px;
        fill: currentColor;
      }
      .leaflet-popup-content-wrapper,
      .leaflet-popup-tip {
        /* Leaflet's bubble is white; HA dark/glass themes still inject light
           --*-text-color into the popup, so aircraft details vanished on
           themes like Frosted glass dark lite (#310). Keep an opaque light
           surface with dark type — same approach as the OSM attribution. */
        background: #fff;
        color: #212121;
        box-shadow: 0 3px 14px rgba(0, 0, 0, 0.35);
      }
      .leaflet-popup-content-wrapper {
        width: 200px;
        min-width: 200px;
        max-width: 200px;
        padding: 0;
        overflow: hidden;
        box-sizing: border-box;
      }
      .leaflet-container .leaflet-popup-content {
        margin: 0 !important;
        padding: 6px 8px !important;
        font-size: 0.8rem;
        line-height: 1.2;
        width: 200px !important;
        max-width: 200px !important;
        min-height: 0;
        box-sizing: border-box;
        overflow: hidden;
        text-align: left;
        color: #212121;
      }
      .leaflet-popup-content .popup-photo,
      .popup-photo {
        display: block;
        width: 100%;
        max-width: 100%;
        max-height: 110px;
        height: auto;
        border-radius: 6px;
        margin: 0 0 6px;
        object-fit: cover;
        box-sizing: border-box;
      }
      .fr-popup {
        color: #212121;
        width: 100%;
        max-width: 100%;
        overflow: hidden;
        box-sizing: border-box;
      }
      .popup-body {
        width: 100%;
        max-width: 100%;
        box-sizing: border-box;
      }
      .popup-title {
        display: flex;
        align-items: center;
        gap: 6px;
        font-weight: 600;
        font-size: 0.85rem;
        line-height: 1.2;
        color: #212121;
      }
      .popup-fr24-link {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 18px;
        height: 18px;
        flex-shrink: 0;
        color: var(--primary-color, #0277bd);
        text-decoration: none;
        font-size: 0.85rem;
        line-height: 1;
      }
      .popup-fr24-link:hover {
        text-decoration: none;
        opacity: 0.8;
      }
      .popup-line {
        margin-top: 2px;
        line-height: 1.2;
      }
      .popup-meta,
      .popup-route,
      .popup-stats {
        color: #5c5c5c;
        font-size: 0.75rem;
      }
      .popup-stats span + span::before {
        content: "·";
        margin: 0 5px;
        opacity: 0.55;
      }
      /* Dark map chrome: opaque dark bubble + light type (#366 follow-up).
         Hardcoded colours avoid HA theme vars painting light-on-light again. */
      #map.map-dark .leaflet-popup-content-wrapper,
      #map.map-dark .leaflet-popup-tip {
        background: #1c1c1c;
        color: #e8e8e8;
        box-shadow: 0 3px 14px rgba(0, 0, 0, 0.55);
      }
      #map.map-dark .leaflet-container .leaflet-popup-content,
      #map.map-dark .fr-popup,
      #map.map-dark .popup-title {
        color: #e8e8e8;
      }
      #map.map-dark .popup-meta,
      #map.map-dark .popup-route,
      #map.map-dark .popup-stats {
        color: #b0b0b0;
      }
      .popup-line.squawk-emergency {
        color: #c62828;
        font-weight: 600;
      }
      #map.map-dark .popup-line.squawk-emergency {
        color: #ff8a80;
      }
      #map.map-dark .popup-fr24-link {
        color: #64b5f6;
      }
    `;
  }

  _renderShell() {
    if (!this.shadowRoot || !this._config) {
      return;
    }
    // Healthy: DOM + Leaflet instance both present.
    if (this.shadowRoot.getElementById("map") && this._map) {
      return;
    }
    // Rebuild after refresh / partial teardown.
    this._destroyMap();
    this.shadowRoot.innerHTML = `
      <style>${this._styles()}</style>
      <link rel="stylesheet" href="${LEAFLET_CSS}">
      <ha-card>
        <div class="header">
          <h2 id="title"></h2>
          <div class="count" id="count"></div>
        </div>
        <div class="map-wrap">
          <div id="map"></div>
          <div class="map-actions" id="map-actions" hidden>
            <button id="close-details" type="button" hidden></button>
            <button id="reset-view" type="button"></button>
          </div>
        </div>
        <div class="warning" id="warning" style="display:none;"></div>
        <div class="flights" id="flights"></div>
      </ha-card>
    `;
    const closeDetails = this.shadowRoot.getElementById("close-details");
    const resetView = this.shadowRoot.getElementById("reset-view");
    closeDetails.textContent = t(this._hass, "close_details");
    resetView.textContent = t(this._hass, "reset_view");
    closeDetails.addEventListener("click", () => {
      this._map?.closePopup();
    });
    resetView.addEventListener("click", () => {
      this._resetMapView();
    });
    this._syncMapControls();
  }

  _syncMapControls() {
    const actions = this.shadowRoot?.getElementById("map-actions");
    const close = this.shadowRoot?.getElementById("close-details");
    if (actions) actions.hidden = this._config?.interactive_map !== true;
    if (close) close.hidden = !this._openPopupFlightId;
  }

  _configureMapInteraction() {
    const map = this._map;
    const interactive = this._config?.interactive_map === true;
    if (map) {
      for (const handler of [map.dragging, map.touchZoom]) {
        if (interactive) handler.enable();
        else handler.disable();
      }
      map.setMaxBounds(interactive ? null : this._areaMaxBounds);
      if (!interactive) this._lockMapToArea(map);
    }
    this._syncMapControls();
  }

  _resetMapView() {
    const map = this._map;
    if (!map || !this._areaBounds) return;
    map.closePopup();
    map.invalidateSize();
    const zoom = this._configuredZoom();
    if (zoom != null) map.setView(this._areaBounds.getCenter(), zoom);
    else map.fitBounds(this._areaBounds, { padding: [0, 0] });
  }

  async _ensureMap() {
    const mapEl = this.shadowRoot?.getElementById("map");
    if (!mapEl) {
      return null;
    }
    if (this._map) {
      return this._map;
    }
    // Serialize concurrent inits (hass + connectedCallback on refresh).
    if (this._mapInitPromise) {
      return this._mapInitPromise;
    }
    this._mapInitPromise = this._initMap(mapEl);
    try {
      return await this._mapInitPromise;
    } finally {
      this._mapInitPromise = null;
    }
  }

  async _initMap(mapEl) {
    const L = await loadLeaflet();
    if (this._map) {
      return this._map;
    }
    // DOM may have been rebuilt while we awaited Leaflet.
    const currentEl = this.shadowRoot?.getElementById("map");
    if (!this.isConnected || !currentEl) {
      return null;
    }
    mapEl = currentEl;
    // Element may still carry Leaflet state after a partial teardown.
    if (mapEl._leaflet_id) {
      delete mapEl._leaflet_id;
      mapEl.innerHTML = "";
    }
    this._map = L.map(mapEl, {
      zoomControl: true,
      attributionControl: false,
      dragging: this._config?.interactive_map === true,
      scrollWheelZoom: true,
      doubleClickZoom: false,
      boxZoom: false,
      keyboard: false,
      touchZoom: this._config?.interactive_map === true,
    });
    this._syncMapControls();
    L.control
      .attribution({
        prefix: false,
        position: "bottomright",
      })
      .addTo(this._map);
    this._syncTileLayer();
    this._markers = L.layerGroup().addTo(this._map);
    this._tracks = L.layerGroup().addTo(this._map);
    this._markerById = new Map();
    // Observe #map (fills .map-wrap): section layout and aspect-ratio changes
    // resize the map node itself, so wrap-level observation is unnecessary.
    this._resizeObserver?.disconnect();
    this._resizeObserver = new ResizeObserver(() => {
      this._map?.invalidateSize({ debounceMoveend: true });
    });
    this._resizeObserver.observe(mapEl);
    // Leaflet needs a tick after being inserted into shadow DOM.
    requestAnimationFrame(() => this._map?.invalidateSize());
    return this._map;
  }

  _syncTileLayer() {
    if (!this._map || !window.L) {
      return;
    }
    const L = window.L;
    const styleKey = resolveMapStyle(this._config?.map_style);
    const style = MAP_STYLES[styleKey];
    const darkTiles = this._wantsDarkTiles();
    if (this._tileLayer) {
      try {
        this._map.removeLayer(this._tileLayer);
      } catch (_error) {
        // ignore — layer may already be detached
      }
      this._tileLayer = null;
    }
    // OSM tile usage: https://wiki.openstreetmap.org/wiki/Referer
    // HA often sets Referrer-Policy: no-referrer/same-origin, which OSM rejects.
    // Leaflet < May 2026 needs an explicit tile referrerPolicy.
    const options = {
      maxZoom: style.maxZoom,
      attribution: style.attribution,
      referrerPolicy: "strict-origin-when-cross-origin",
    };
    if (style.subdomains) {
      options.subdomains = style.subdomains;
    }
    if (darkTiles) {
      // className is applied to tile <img>s only — markers/tracks stay unfiltered.
      options.className = "map-tiles-dark";
    }
    this._tileLayer = L.tileLayer(style.url, options).addTo(this._map);
    this._lastDarkTiles = darkTiles;
    this._applyMapThemeChrome();
  }

  /**
   * Map marker SVG. Airplanes rotate with heading (art points north at 0°).
   * Helicopters stay upright — mdi:helicopter is a side elevation, so rotating
   * it by heading looks upside-down.
   */
  _planeIcon(L, flight) {
    const heading = flight?.heading;
    const helicopter = this._isHelicopter(flight);
    const rotation = helicopter
      ? 0
      : heading == null || Number.isNaN(Number(heading))
        ? 0
        : Number(heading);
    const size = this._configuredIconSize();
    const svgSize = Math.max(8, size - 2);
    const anchor = size / 2;
    // Airplane: Material airplane. Helicopter: mdi-helicopter (always upright).
    const path = helicopter
      ? "M3,3H17V5H3V3M23,6V10.5L14.75,12.2C14.91,12.6 15,13.04 15,13.5C15,14.9 14.18,16.1 13,16.66V17L13,19H16V21H4A3,3 0 0,1 1,18V17H3V18A1,1 0 0,0 4,19H5V16.74C3.25,16.13 2,14.46 2,12.5C2,10 4,8 6.5,8H9V6H11V8H21V6H23M11,19V17H7V19H11M7.5,10C6.12,10 5,10.9 5,12C5,13.1 6.12,14 7.5,14C8.88,14 10,13.1 10,12C10,10.9 8.88,10 7.5,10Z"
      : "M21 16v-2l-8-5V3.5c0-.83-.67-1.5-1.5-1.5S10 2.67 10 3.5V9l-8 5v2l8-2.5V19l-2 1.5V22l3.5-1 3.5 1v-1.5L13 19v-5.5l8 2.5z";
    return L.divIcon({
      className: "ac-icon",
      iconSize: [size, size],
      iconAnchor: [anchor, anchor],
      html: `
        <div class="ac-marker" style="width:${size}px;height:${size}px;transform: rotate(${rotation}deg)">
          <svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" style="width:${svgSize}px;height:${svgSize}px">
            <path d="${path}"/>
          </svg>
        </div>
      `,
    });
  }

  _markerIconKey(flight) {
    if (this._isHelicopter(flight)) {
      // Upright icon — heading does not affect the glyph.
      return "1";
    }
    return `0:${String(flight?.heading ?? "")}`;
  }

  _removeAreaCenterMarker(map = this._map) {
    if (this._areaCenterMarker && map) {
      map.removeLayer(this._areaCenterMarker);
    }
    this._areaCenterMarker = null;
    this._areaCenterMarkerPos = null;
  }

  _removeAreaRect(map = this._map) {
    if (this._areaRect && map) {
      map.removeLayer(this._areaRect);
    }
    this._areaRect = null;
  }

  _areaCenterIcon(L) {
    return L.divIcon({
      className: "area-center-icon",
      iconSize: [24, 24],
      iconAnchor: [12, 12],
      html: `
        <div class="area-center-marker">
          <svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
            <path d="M10 20v-6h4v6h5v-8h3L12 3 2 12h3v8z"/>
          </svg>
        </div>
      `,
    });
  }

  /**
   * Marker at the centre of the observed area - the latitude/longitude this
   * device is configured with. Deliberately not zone.home: with several
   * Flightradar24 devices watching different points, only the bounds centre
   * is correct for the device this card is showing.
   */
  _syncAreaCenterMarker(L, map, parsed) {
    if (this._config.show_area_center === false) {
      this._removeAreaCenterMarker(map);
      return;
    }
    // parsed is non-null and numeric here: _parseBounds rejects both, and
    // _syncMap is not reached otherwise.
    const posKey = `${parsed.lat},${parsed.lon}`;
    if (this._areaCenterMarker) {
      if (posKey !== this._areaCenterMarkerPos) {
        this._areaCenterMarker.setLatLng([parsed.lat, parsed.lon]);
        this._areaCenterMarkerPos = posKey;
      }
      return;
    }
    this._areaCenterMarker = L.marker([parsed.lat, parsed.lon], {
      icon: this._areaCenterIcon(L),
      keyboard: false,
      // Above aircraft: a fixed reference point should stay findable inside
      // a dense cluster of markers.
      zIndexOffset: 1000,
    }).addTo(map);
    this._areaCenterMarkerPos = posKey;
  }

  /**
   * Optional blue outline/tint for the monitored area. Geographic bounds and
   * the viewport still update when this overlay is hidden.
   */
  _syncAreaOverlay(L, map, areaBounds, boundsKey) {
    if (this._config.show_area === false) {
      this._removeAreaRect(map);
      return;
    }
    if (this._areaRect && boundsKey === this._lastBoundsKey) {
      return;
    }
    this._removeAreaRect(map);
    this._areaRect = L.rectangle(areaBounds, {
      color: "#03a9f4",
      weight: 2,
      fillOpacity: 0.06,
    }).addTo(map);
  }

  _flightId(flight) {
    return flight?.id || this._flightLabel(flight);
  }

  _normalizeTrack(coordinates) {
    if (!Array.isArray(coordinates)) {
      return [];
    }
    return coordinates
      .filter((point) => Array.isArray(point) && point.length >= 2)
      .map((point) => [Number(point[0]), Number(point[1])])
      .filter(
        (point) => !Number.isNaN(point[0]) && !Number.isNaN(point[1])
      );
  }

  _clearTracks() {
    if (this._tracks) {
      this._tracks.clearLayers();
    }
  }

  _drawTracks(L, flights) {
    this._clearTracks();
    if (!this._tracks) {
      return;
    }

    const showAll = this._config.show_tracks !== false;
    const selectedId = this._selectedFlightId;
    let selectedPolyline = null;

    for (const flight of flights) {
      const track = this._normalizeTrack(flight?.coordinates);
      if (track.length < 2) {
        continue;
      }
      const flightId = this._flightId(flight);
      const selected = selectedId != null && flightId === selectedId;
      if (!showAll && !selected) {
        continue;
      }
      const polyline = L.polyline(track, {
        color: selected ? "#e53935" : "#ff9800",
        weight: selected ? 5 : 3,
        opacity: selected ? 1 : 0.85,
        lineJoin: "round",
        lineCap: "round",
      }).addTo(this._tracks);
      if (selected) {
        selectedPolyline = polyline;
      }
    }

    // Keep the highlighted route above the others.
    if (selectedPolyline) {
      selectedPolyline.bringToFront();
    }
  }

  _popupHtml(flight) {
    const number = this._flightLabel(flight);
    const fr24Url = this._flightFr24Url(flight);
    const aircraft = this._aircraftLabel(flight);
    const airline = flight.airline_short || flight.airline || "";
    const origin = this._routeEndpointCity(flight, "origin");
    const dest = this._routeEndpointCity(flight, "dest");
    const route = [origin, dest].filter(Boolean).join(" → ");
    const headMeta = [aircraft, airline]
      .filter(Boolean)
      .map((value) => this._escape(value))
      .join(" · ");
    const photo =
      flight.aircraft_photo_medium ||
      flight.aircraft_photo_large ||
      flight.aircraft_photo_small;
    const photoHtml = photo
      ? `<img class="popup-photo" src="${this._escape(photo)}" alt="${this._escape(number)}" loading="lazy" />`
      : "";
    const altitude = this._formatAltitude(flight.altitude);
    const speed = this._formatSpeed(flight.ground_speed);
    const distance = this._formatDistance(flight.distance);
    const closest = this._formatDistance(flight.closest_distance);
    const motionStats = [
      altitude ? this._escape(altitude) : "",
      speed ? this._escape(speed) : "",
    ].filter(Boolean);
    const distanceStats = [
      distance
        ? this._escape(t(this._hass, "meta_dist", { distance }))
        : "",
      closest
        ? this._escape(t(this._hass, "meta_min", { distance: closest }))
        : "",
    ].filter(Boolean);
    const squawk = formatSquawk(this._hass, flight.squawk);
    const squawkHtml = squawk
      ? `<div class="popup-line popup-stats${
          squawk.emergency ? " squawk-emergency" : ""
        }"${
          squawk.title ? ` title="${this._escape(squawk.title)}"` : ""
        }>${this._escape(squawk.text)}</div>`
      : "";
    const statsLine = (items) =>
      items.map((item) => `<span>${item}</span>`).join("");

    return `
      <div class="fr-popup">
        ${photoHtml}
        <div class="popup-body">
          <div class="popup-title">
            <span>${this._escape(number)}</span>
            ${this._flightFr24IconLink(fr24Url)}
          </div>
          ${headMeta ? `<div class="popup-line popup-meta">${headMeta}</div>` : ""}
          ${route ? `<div class="popup-line popup-route">${this._escape(route)}</div>` : ""}
          ${
            motionStats.length
              ? `<div class="popup-line popup-stats">${statsLine(motionStats)}</div>`
              : ""
          }
          ${
            distanceStats.length
              ? `<div class="popup-line popup-stats">${statsLine(distanceStats)}</div>`
              : ""
          }
          ${squawkHtml}
        </div>
      </div>
    `;
  }

  _unlockMapForPopup(map) {
    if (!map || this._maxBoundsSuspended) {
      return;
    }
    this._maxBoundsSuspended = true;
    map.setMaxBounds(null);
  }

  _configuredZoom() {
    const zoom = this._config?.zoom;
    if (zoom == null || zoom === "") {
      return null;
    }
    const value = Number(zoom);
    if (Number.isNaN(value)) {
      return null;
    }
    return Math.min(19, Math.max(1, Math.round(value)));
  }

  _configuredIconSize() {
    const iconSize = this._config?.icon_size;
    if (iconSize == null || iconSize === "") {
      return 28;
    }
    const value = Number(iconSize);
    if (Number.isNaN(value)) {
      return 28;
    }
    return Math.min(64, Math.max(12, Math.round(value)));
  }

  _applyAreaViewport(map, parsed, areaBounds, { animate = false } = {}) {
    if (!map || this._openPopupFlightId) {
      return;
    }
    map.invalidateSize();
    const zoom = this._configuredZoom();
    if (zoom != null) {
      map.setView([parsed.lat, parsed.lon], zoom, { animate });
      return;
    }
    map.fitBounds(areaBounds, { padding: [0, 0], animate });
  }

  _lockMapToArea(map, { animate = false } = {}) {
    this._syncMapControls();
    // Interactive navigation survives popup close and flight updates.
    if (!map || this._config?.interactive_map === true) {
      return;
    }
    this._maxBoundsSuspended = false;
    if (this._areaBounds) {
      const zoom = this._configuredZoom();
      if (zoom != null) {
        const center = this._areaBounds.getCenter();
        map.setView(center, zoom, { animate });
      } else {
        map.fitBounds(this._areaBounds, { padding: [0, 0], animate });
      }
    }
    if (this._areaMaxBounds) {
      map.setMaxBounds(this._areaMaxBounds);
      map.options.maxBoundsViscosity = 1.0;
    }
  }

  _keepPopupInView(map, marker, popup) {
    if (!map || !popup || !marker) {
      return;
    }
    // Interactive mode keeps the user's camera; Close details / Reset view recover.
    if (this._config?.interactive_map === true) {
      return;
    }
    const adjust = () => {
      if (!popup.isOpen()) {
        return;
      }
      // Must unlock before pan, otherwise maxBounds eats the adjustment.
      this._unlockMapForPopup(map);
      popup.update();

      // Prefer Leaflet's own auto-pan math (correct pixel signs).
      if (typeof popup._adjustPan === "function") {
        const prev = popup.options.autoPan;
        popup.options.autoPan = true;
        popup.options.autoPanPadding = [12, 12];
        popup._adjustPan();
        popup.options.autoPan = prev;
        return;
      }

      // Fallback: same sign convention as Leaflet Popup._adjustPan.
      const el = popup.getElement();
      if (!el) {
        return;
      }
      const size = map.getSize();
      const tip = map.latLngToContainerPoint(marker.getLatLng());
      const w = el.offsetWidth;
      const h = el.offsetHeight;
      const tipH = 12;
      const left = tip.x - w / 2;
      const right = tip.x + w / 2;
      const top = tip.y - h - tipH;
      const bottom = tip.y;
      const pad = 12;
      let dx = 0;
      let dy = 0;
      if (right > size.x - pad) {
        dx = right - (size.x - pad);
      }
      if (left + dx < pad) {
        dx = left - pad;
      }
      if (bottom > size.y - pad) {
        dy = bottom - (size.y - pad);
      }
      if (top + dy < pad) {
        dy = top - pad;
      }
      if (dx !== 0 || dy !== 0) {
        map.panBy([dx, dy], { animate: false });
      }
    };

    // One layout pass after open — avoid repeated pans on sensor ticks.
    requestAnimationFrame(() => requestAnimationFrame(adjust));
    const img = popup.getElement()?.querySelector("img");
    if (img && !img.complete) {
      img.addEventListener("load", adjust, { once: true });
    }
  }

  async _syncMap(parsed, flights) {
    const L = await loadLeaflet();
    const map = await this._ensureMap();
    if (!map || !this._markers) {
      return;
    }

    const mapWrap = this.shadowRoot?.querySelector(".map-wrap");
    const areaBounds = L.latLngBounds(
      [parsed.south, parsed.west],
      [parsed.north, parsed.east]
    );

    this._syncAreaCenterMarker(L, map, parsed);

    const boundsKey = `${parsed.south},${parsed.west},${parsed.north},${parsed.east}`;
    this._syncAreaOverlay(L, map, areaBounds, boundsKey);

    const configuredZoom = this._configuredZoom();
    const viewportKey = `${boundsKey}|zoom:${configuredZoom ?? "auto"}`;
    if (viewportKey !== this._lastViewportKey) {
      this._lastViewportKey = viewportKey;

      if (boundsKey !== this._lastBoundsKey) {
        this._lastBoundsKey = boundsKey;

        // Match map viewport aspect ratio to the geographic bounds so fitBounds
        // can pin the zone flush to all four edges (no letterboxing).
        if (mapWrap) {
          const latSpan = Math.max(Math.abs(parsed.north - parsed.south), 1e-6);
          const lonSpan = Math.max(Math.abs(parsed.east - parsed.west), 1e-6);
          const widthFactor = lonSpan * Math.cos((parsed.lat * Math.PI) / 180);
          mapWrap.style.aspectRatio = `${widthFactor} / ${latSpan}`;
        }

        this._areaBounds = areaBounds;
        this._areaMaxBounds = areaBounds.pad(0.02);
        if (!this._openPopupFlightId && this._config?.interactive_map !== true) {
          map.setMaxBounds(this._areaMaxBounds);
          map.options.maxBoundsViscosity = 1.0;
        }
      }

      // Size must be correct before fitting, otherwise zoom is wrong.
      // Never refit while a popup is open — that causes a visible jump.
      this._applyAreaViewport(map, parsed, areaBounds, { animate: false });
      requestAnimationFrame(() => {
        if (viewportKey !== this._lastViewportKey) {
          return;
        }
        this._applyAreaViewport(map, parsed, areaBounds, { animate: false });
      });
    }

    const positioned = flights.filter(
      (flight) =>
        flight &&
        flight.latitude != null &&
        flight.longitude != null &&
        !Number.isNaN(Number(flight.latitude)) &&
        !Number.isNaN(Number(flight.longitude))
    );
    this._positionedFlights = positioned;

    const flightsKey = [
      this._config.show_tracks !== false ? "tracks:1" : "tracks:0",
      `icon:${this._configuredIconSize()}`,
      `units:${this._config.altitude_unit}|${this._config.distance_unit}|${this._config.speed_unit}`,
      `selected:${this._selectedFlightId || ""}`,
      ...positioned.map((flight) => {
        const trackLen = Array.isArray(flight.coordinates)
          ? flight.coordinates.length
          : 0;
        const heli = this._isHelicopter(flight) ? "1" : "0";
        return `${this._flightId(flight)}:${flight.latitude}:${flight.longitude}:${flight.heading ?? ""}:${trackLen}:heli:${heli}`;
      }),
    ].join("|");
    if (flightsKey === this._lastFlightsKey) {
      return;
    }
    this._lastFlightsKey = flightsKey;

    if (this._selectedFlightId) {
      const stillThere = positioned.some(
        (flight) => this._flightId(flight) === this._selectedFlightId
      );
      if (!stillThere) {
        this._selectedFlightId = null;
      }
    }

    if (this._openPopupFlightId) {
      const stillOpen = positioned.some(
        (flight) => this._flightId(flight) === this._openPopupFlightId
      );
      if (!stillOpen) {
        this._openPopupFlightId = null;
        this._lockMapToArea(map, { animate: true });
      }
    }

    if (!this._markerById) {
      this._markerById = new Map();
    }

    const nextIds = new Set(positioned.map((flight) => this._flightId(flight)));
    for (const [flightId, marker] of [...this._markerById.entries()]) {
      if (!nextIds.has(flightId)) {
        this._rebuildingMarkers = true;
        this._markers.removeLayer(marker);
        this._rebuildingMarkers = false;
        this._markerById.delete(flightId);
      }
    }

    for (const flight of positioned) {
      const flightId = this._flightId(flight);
      const latLng = [Number(flight.latitude), Number(flight.longitude)];
      const popupHtml = this._popupHtml(flight);
      let marker = this._markerById.get(flightId);

      if (!marker) {
        marker = L.marker(latLng, {
          icon: this._planeIcon(L, flight),
          title: this._flightLabel(flight),
        });
        marker.bindPopup(popupHtml, {
          autoPan: false,
          maxWidth: 200,
          maxHeight: 220,
          closeButton: true,
          closeOnClick: true,
        });
        marker.on("popupopen", (event) => {
          this._openPopupFlightId = flightId;
          this._syncMapControls();
          this._selectedFlightId = flightId;
          this._syncFlightListSelection({
            scrollToSelected: this._config?.interactive_map !== true,
          });
          // Unlock immediately so Leaflet auto-pan is not clamped.
          this._unlockMapForPopup(map);
          this._keepPopupInView(map, marker, event.popup);
        });
        marker.on("popupclose", () => {
          if (this._rebuildingMarkers) {
            return;
          }
          if (this._openPopupFlightId === flightId) {
            this._openPopupFlightId = null;
          }
          if (
            this._config.clear_selection_on_popup_close !== false &&
            this._selectedFlightId === flightId
          ) {
            this._selectedFlightId = null;
            this._syncFlightListSelection();
            this._drawTracks(L, this._positionedFlights || []);
          }
          this._lockMapToArea(map, { animate: true });
        });
        marker.on("click", (event) => {
          L.DomEvent.stopPropagation(event);
          this._selectFlight(flightId, {
            scrollList: this._config?.interactive_map !== true,
          });
        });
        marker._frIconKey = this._markerIconKey(flight);
        marker._frPopupHtml = popupHtml;
        this._markers.addLayer(marker);
        this._markerById.set(flightId, marker);
      } else {
        marker.setLatLng(latLng);
        const iconKey = this._markerIconKey(flight);
        if (marker._frIconKey !== iconKey) {
          marker._frIconKey = iconKey;
          marker.setIcon(this._planeIcon(L, flight));
        }
        // Update content without tearing down an open popup.
        if (marker._frPopupHtml !== popupHtml) {
          marker._frPopupHtml = popupHtml;
          const popup = marker.getPopup();
          if (popup) {
            popup.setContent(popupHtml);
          }
        }
        // Do not re-pan on every sensor tick — that fights the open popup view.
      }
    }

    this._drawTracks(L, positioned);
  }

  async _update() {
    this._renderShell();
    if (!this.shadowRoot || !this._config || !this._hass) {
      return;
    }
    const closeDetailsBtn = this.shadowRoot.getElementById("close-details");
    const resetViewBtn = this.shadowRoot.getElementById("reset-view");
    if (closeDetailsBtn) {
      closeDetailsBtn.textContent = t(this._hass, "close_details");
    }
    if (resetViewBtn) {
      resetViewBtn.textContent = t(this._hass, "reset_view");
    }

    const headerEl = this.shadowRoot.querySelector(".header");
    const titleEl = this.shadowRoot.getElementById("title");
    const countEl = this.shadowRoot.getElementById("count");
    const warningEl = this.shadowRoot.getElementById("warning");
    const flightsEl = this.shadowRoot.getElementById("flights");
    const mapWrap = this.shadowRoot.querySelector(".map-wrap");

    if (headerEl) {
      headerEl.style.display =
        this._config.show_header === false ? "none" : "flex";
    }

    const state = this._hass.states[this._config.entity];
    if (this._lastEntity !== this._config.entity) {
      this._lastEntity = this._config.entity;
      this._lastBoundsKey = null;
      this._lastViewportKey = null;
      this._lastFlightsKey = null;
      this._clearFlightRows();
      this._openPopupFlightId = null;
      this._selectedFlightId = null;
      this._markerById = new Map();
      if (this._markers) {
        this._rebuildingMarkers = true;
        this._markers.clearLayers();
        this._rebuildingMarkers = false;
      }
    }
    if (!state) {
      if (mapWrap) mapWrap.style.display = "none";
      if (flightsEl) flightsEl.style.display = "none";
      if (warningEl) {
        warningEl.style.display = "block";
        warningEl.textContent = t(this._hass, "entity_not_found", {
          entity: this._config.entity,
        });
      }
      if (titleEl) titleEl.textContent = "Flightradar24";
      if (countEl) countEl.textContent = "";
      return;
    }

    const name =
      this._config.title ||
      state.attributes.friendly_name ||
      this._config.entity;
    if (titleEl) titleEl.textContent = name;
    if (countEl) {
      countEl.textContent = t(this._hass, "count_in_area", {
        count: state.state,
      });
    }

    const bounds = state.attributes.bounds;
    const parsed = this._parseBounds(bounds);
    const flights = Array.isArray(state.attributes.flights)
      ? state.attributes.flights
      : [];

    const mapEnabled = this._config.show_map !== false;
    if (!parsed) {
      if (mapWrap) mapWrap.style.display = "none";
      if (warningEl) {
        warningEl.style.display = "block";
        warningEl.textContent =
          t(this._hass, "no_bounds");
      }
    } else if (!mapEnabled) {
      if (mapWrap) mapWrap.style.display = "none";
      if (warningEl) warningEl.style.display = "none";
    } else {
      if (mapWrap) mapWrap.style.display = "block";
      if (warningEl) warningEl.style.display = "none";
      try {
        await this._syncMap(parsed, flights);
      } catch (error) {
        if (warningEl) {
          warningEl.style.display = "block";
          warningEl.textContent = t(this._hass, "map_failed", {
            error,
          });
        }
      }
    }

    if (flightsEl) {
      if (this._config.show_flights === false) {
        flightsEl.style.display = "none";
        flightsEl.replaceChildren();
        this._clearFlightRows();
      } else {
        this._renderFlightsList(flights);
      }
    }
  }
}

class Flightradar24CardEditor extends HTMLElement {
  setConfig(config) {
    this._config = { ...config };
    this._render();
  }

  set hass(hass) {
    const language = hass?.locale?.language || hass?.language;
    const languageChanged =
      language && language !== (this._hass?.locale?.language || this._hass?.language);
    this._hass = hass;
    // Keep picker in sync without rebuilding the whole form on every hass tick.
    const picker = this.shadowRoot?.querySelector("ha-entity-picker");
    if (picker) {
      picker.hass = hass;
    }
    if (!picker || languageChanged) {
      this._render();
    }
    ensureCardTranslations(hass).then((loaded) => {
      if (loaded || languageChanged) {
        this._render();
      }
    });
  }

  _fireConfigChanged(newConfig) {
    this._config = newConfig;
    this.dispatchEvent(
      new CustomEvent("config-changed", {
        detail: { config: newConfig },
        bubbles: true,
        composed: true,
      })
    );
  }

  _render() {
    if (!this._config) {
      return;
    }
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
    }

    this.shadowRoot.innerHTML = `
      <style>
        .row { display: block; padding: 8px 0; }
        label { display: block; font-size: 0.85rem; color: var(--secondary-text-color); margin-bottom: 4px; }
        input {
          width: 100%;
          box-sizing: border-box;
          padding: 8px;
          border-radius: 4px;
          border: 1px solid var(--divider-color);
          background: var(--card-background-color);
          color: var(--primary-text-color);
        }
        select {
          width: 100%;
          box-sizing: border-box;
          padding: 8px;
          border-radius: 4px;
          border: 1px solid var(--divider-color);
          background: var(--card-background-color);
          color: var(--primary-text-color);
        }
        .check { display: flex; align-items: center; gap: 8px; margin-top: 8px; }
        .check input { width: auto; }
        ha-entity-picker { display: block; width: 100%; }
      </style>
      <div class="row">
        <label>${this._escape(t(this._hass, "editor_entity"))}</label>
        <div id="entity-picker"></div>
      </div>
      <div class="row">
        <label>${this._escape(t(this._hass, "editor_title"))}</label>
        <input type="text" id="title" value="${this._escape(this._config.title || "")}" />
      </div>
      <div class="row check">
        <input type="checkbox" id="show_header" ${this._config.show_header !== false ? "checked" : ""} />
        <span>${this._escape(t(this._hass, "editor_show_header"))}</span>
      </div>
      <div class="row check">
        <input type="checkbox" id="show_flights" ${this._config.show_flights !== false ? "checked" : ""} />
        <span>${this._escape(t(this._hass, "editor_show_flights"))}</span>
      </div>
      <div class="row check">
        <input type="checkbox" id="scroll_flights" ${this._config.scroll_flights !== false ? "checked" : ""} />
        <span>${this._escape(t(this._hass, "editor_scroll_flights"))}</span>
      </div>
      <div class="row check">
        <input type="checkbox" id="show_map" ${this._config.show_map !== false ? "checked" : ""} />
        <span>${this._escape(t(this._hass, "editor_show_map"))}</span>
      </div>
      <div class="row check">
        <input type="checkbox" id="show_tracks" ${this._config.show_tracks !== false ? "checked" : ""} />
        <span>${this._escape(t(this._hass, "editor_show_tracks"))}</span>
      </div>
      <div class="row check">
        <input type="checkbox" id="show_area" ${this._config.show_area !== false ? "checked" : ""} />
        <span>${this._escape(t(this._hass, "editor_show_area"))}</span>
      </div>
      <div class="row check">
        <input type="checkbox" id="show_area_center" ${this._config.show_area_center !== false ? "checked" : ""} />
        <span>${this._escape(t(this._hass, "editor_show_area_center"))}</span>
      </div>
      <div class="row check">
        <input type="checkbox" id="interactive_map" ${this._config.interactive_map === true ? "checked" : ""} />
        <span>${this._escape(t(this._hass, "editor_interactive_map"))}</span>
      </div>
      <div class="row check">
        <input type="checkbox" id="clear_selection_on_popup_close" ${this._config.clear_selection_on_popup_close !== false ? "checked" : ""} />
        <span>${this._escape(t(this._hass, "editor_clear_selection"))}</span>
      </div>
      <div class="row">
        <label>${this._escape(t(this._hass, "editor_map_style"))}</label>
        <select id="map_style">
          ${Object.entries(MAP_STYLES)
            .map(([key, style]) => {
              const selected =
                resolveMapStyle(this._config.map_style) === key ? "selected" : "";
              return `<option value="${key}" ${selected}>${this._escape(t(this._hass, style.labelKey))}</option>`;
            })
            .join("")}
        </select>
      </div>
      <div class="row">
        <label>${this._escape(t(this._hass, "editor_map_theme"))}</label>
        <select id="theme_mode">
          ${Object.entries(THEME_MODE_KEYS)
            .map(([key, labelKey]) => {
              const selected =
                resolveThemeMode(this._config.theme_mode) === key ? "selected" : "";
              return `<option value="${key}" ${selected}>${this._escape(t(this._hass, labelKey))}</option>`;
            })
            .join("")}
        </select>
      </div>
      <div class="row">
        <label>${this._escape(t(this._hass, "editor_list_detail"))}</label>
        <select id="detail_level">
          ${Object.entries(DETAIL_LEVEL_KEYS)
            .map(([key, labelKey]) => {
              const selected =
                resolveDetailLevel(this._config.detail_level) === key
                  ? "selected"
                  : "";
              return `<option value="${key}" ${selected}>${this._escape(t(this._hass, labelKey))}</option>`;
            })
            .join("")}
        </select>
      </div>
      <div class="row">
        <label>${this._escape(t(this._hass, "editor_zoom"))}</label>
        <input
          type="number"
          id="zoom"
          min="1"
          max="19"
          step="1"
          placeholder="${this._escape(t(this._hass, "editor_zoom_auto"))}"
          value="${this._config.zoom != null ? this._escape(String(this._config.zoom)) : ""}"
        />
      </div>
      <div class="row">
        <label>${this._escape(t(this._hass, "editor_icon_size"))}</label>
        <input
          type="number"
          id="icon_size"
          min="12"
          max="64"
          step="1"
          placeholder="28"
          value="${this._config.icon_size != null ? this._escape(String(this._config.icon_size)) : ""}"
        />
      </div>
      ${Object.entries(DISPLAY_UNITS)
        .map(([key, units]) => `
          <div class="row">
            <label for="${key}">${this._escape(t(this._hass, units.labelKey))}</label>
            <select id="${key}">
              ${Object.entries(units.options)
                .map(([unit, labelKey]) => {
                  const selected = resolveDisplayUnit(key, this._config[key]) === unit ? "selected" : "";
                  return `<option value="${unit}" ${selected}>${this._escape(t(this._hass, labelKey))}</option>`;
                })
                .join("")}
            </select>
          </div>
        `)
        .join("")}
    `;

    const mount = this.shadowRoot.getElementById("entity-picker");
    const picker = document.createElement("ha-entity-picker");
    picker.hass = this._hass;
    picker.value = this._config.entity || "";
    picker.label = t(this._hass, "editor_sensor");
    picker.allowCustomEntity = true;
    // Prefer sensors; still allow typing any entity id.
    picker.includeDomains = ["sensor"];
    picker.addEventListener("value-changed", (event) => {
      const value = event.detail?.value || "";
      this._fireConfigChanged({
        ...this._config,
        entity: value,
      });
    });
    mount.appendChild(picker);

    this.shadowRoot.getElementById("title").addEventListener("input", (event) => {
      const newConfig = { ...this._config };
      if (event.target.value) {
        newConfig.title = event.target.value;
      } else {
        delete newConfig.title;
      }
      this._fireConfigChanged(newConfig);
    });

    this.shadowRoot.getElementById("show_header").addEventListener("change", (event) => {
      this._fireConfigChanged({
        ...this._config,
        show_header: event.target.checked,
      });
    });

    this.shadowRoot.getElementById("show_flights").addEventListener("change", (event) => {
      this._fireConfigChanged({
        ...this._config,
        show_flights: event.target.checked,
      });
    });

    this.shadowRoot.getElementById("scroll_flights").addEventListener("change", (event) => {
      this._fireConfigChanged({
        ...this._config,
        scroll_flights: event.target.checked,
      });
    });

    this.shadowRoot.getElementById("show_map").addEventListener("change", (event) => {
      this._fireConfigChanged({
        ...this._config,
        show_map: event.target.checked,
      });
    });

    this.shadowRoot.getElementById("show_tracks").addEventListener("change", (event) => {
      this._fireConfigChanged({
        ...this._config,
        show_tracks: event.target.checked,
      });
    });

    this.shadowRoot.getElementById("show_area").addEventListener("change", (event) => {
      this._fireConfigChanged({ ...this._config, show_area: event.target.checked });
    });

    this.shadowRoot.getElementById("show_area_center").addEventListener("change", (event) => {
      this._fireConfigChanged({
        ...this._config,
        show_area_center: event.target.checked,
      });
    });

    this.shadowRoot.getElementById("interactive_map").addEventListener("change", (event) => {
      this._fireConfigChanged({ ...this._config, interactive_map: event.target.checked });
    });

    this.shadowRoot.getElementById("clear_selection_on_popup_close").addEventListener("change", (event) => {
      this._fireConfigChanged({
        ...this._config,
        clear_selection_on_popup_close: event.target.checked,
      });
    });

    this.shadowRoot.getElementById("map_style").addEventListener("change", (event) => {
      this._fireConfigChanged({
        ...this._config,
        map_style: resolveMapStyle(event.target.value),
      });
    });

    this.shadowRoot.getElementById("theme_mode").addEventListener("change", (event) => {
      this._fireConfigChanged({
        ...this._config,
        theme_mode: resolveThemeMode(event.target.value),
      });
    });

    this.shadowRoot.getElementById("detail_level").addEventListener("change", (event) => {
      this._fireConfigChanged({
        ...this._config,
        detail_level: resolveDetailLevel(event.target.value),
      });
    });

    for (const key of Object.keys(DISPLAY_UNITS)) {
      this.shadowRoot.getElementById(key).addEventListener("change", (event) => {
        this._fireConfigChanged({
          ...this._config,
          [key]: resolveDisplayUnit(key, event.target.value),
        });
      });
    }

    this.shadowRoot.getElementById("zoom").addEventListener("change", (event) => {
      const newConfig = { ...this._config };
      const raw = event.target.value.trim();
      if (raw === "") {
        delete newConfig.zoom;
      } else {
        const zoom = Number(raw);
        if (!Number.isNaN(zoom)) {
          newConfig.zoom = Math.min(19, Math.max(1, Math.round(zoom)));
        }
      }
      this._fireConfigChanged(newConfig);
    });

    this.shadowRoot.getElementById("icon_size").addEventListener("change", (event) => {
      const newConfig = { ...this._config };
      const raw = event.target.value.trim();
      if (raw === "") {
        delete newConfig.icon_size;
      } else {
        const iconSize = Number(raw);
        if (!Number.isNaN(iconSize)) {
          newConfig.icon_size = Math.min(64, Math.max(12, Math.round(iconSize)));
        }
      }
      this._fireConfigChanged(newConfig);
    });
  }

  _escape(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/"/g, "&quot;");
  }
}

customElements.define("flightradar24-card", Flightradar24Card);
customElements.define("flightradar24-card-editor", Flightradar24CardEditor);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "flightradar24-card",
  name: t(null, "picker_name"),
  description: t(null, "picker_description"),
  preview: true,
  documentationURL:
    "https://github.com/AlexandrErohin/home-assistant-flightradar24",
});
