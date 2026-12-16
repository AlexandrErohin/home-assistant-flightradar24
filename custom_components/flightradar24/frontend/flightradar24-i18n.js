/**
 * Shared Lovelace card translations for Flightradar24.
 *
 * Strings live in translations/*.json under config_panel.card.* and are loaded
 * with hass.loadBackendTranslation("config_panel", "flightradar24"). English is
 * the sync fallback for the first paint and for setConfig before hass exists.
 */

const DOMAIN = "flightradar24";
const CATEGORY = "config_panel";
const KEY_PREFIX = `component.${DOMAIN}.${CATEGORY}.card.`;

/** English fallback — kept in sync with translations/en.json config_panel.card. */
export const CARD_STRINGS_EN = {
  please_define_entity: "Please define an entity",
  entity_not_found: "Entity not found: {entity}",
  map_failed: "Map failed to load: {error}",
  no_bounds: "No valid bounds attribute on this entity yet.",
  no_flights: "No flights in area",
  no_tracked: "No tracked flights",
  open_fr24: "Open on Flightradar24",
  close_details: "Close details",
  reset_view: "Reset view",
  live: "Live",
  scheduled: "Scheduled",
  aircraft: "Aircraft",
  arrived: "Arrived",
  progress_arriving: "{dist}, Arriving",
  progress_ago: "{dist}, {clock} ago",
  progress_in: "{dist}, in {clock}",
  progress_arrived: "{dist}, Arrived",
  meta_dist: "Dist {distance}",
  meta_closest: "Closest {distance}",
  meta_min: "Min {distance}",
  count_in_area: "{count} in area",
  count_tracked: "{count} tracked",
  count_live: "{count} live",
  count_scheduled: "{count} scheduled",
  map_style_osm: "OpenStreetMap",
  map_style_satellite: "Satellite (Esri)",
  map_style_topo: "Topographic",
  theme_auto: "Auto (follow Home Assistant)",
  theme_light: "Light",
  theme_dark: "Dark",
  detail_full: "Full (cities + aircraft)",
  detail_compact: "Compact (IATA + registration)",
  zoom_follow: "Follow aircraft (fixed zoom)",
  zoom_fit_route: "Fit origin and destination",
  altitude_units: "Altitude units",
  distance_units: "Distance units",
  speed_units: "Speed units",
  unit_both_alt: "Meters and feet",
  unit_m: "Meters",
  unit_ft: "Feet",
  unit_km: "Kilometers",
  unit_mi: "Miles",
  unit_nmi: "Nautical miles",
  unit_both_speed: "km/h and knots",
  unit_kmh: "km/h",
  unit_mph: "mph",
  unit_kts: "Knots",
  editor_entity: "Entity",
  editor_sensor: "Sensor",
  editor_tracked_sensor: "Additional tracked sensor",
  editor_title: "Title (optional)",
  editor_show_header: "Show header",
  editor_show_flights: "Show flights list",
  editor_scroll_flights: "Scroll flights list",
  editor_show_map: "Show map",
  editor_show_tracks: "Show flight tracks",
  editor_show_route: "Show flight route (airports + track)",
  editor_show_area: "Show monitored area outline",
  editor_show_area_center: "Show area centre marker",
  editor_interactive_map: "Enable map dragging and pinch zoom",
  editor_clear_selection: "Clear selection when details close",
  editor_map_style: "Map style",
  editor_map_theme: "Map theme",
  editor_list_detail: "List detail",
  editor_zoom_mode: "Zoom mode",
  editor_zoom: "Zoom (optional, 1-19)",
  editor_zoom_required: "Zoom (1-19)",
  editor_zoom_fallback: "Zoom (1-19) - fallback when airports are unknown",
  editor_zoom_auto: "Auto",
  editor_icon_size: "Aircraft icon size (optional, 12-64 px)",
  picker_name: "Flightradar24 Card",
  picker_name_tracking: "Flightradar24 Tracking Card",
  picker_name_most: "Flightradar24 Most Tracked Card",
  picker_description: "Map of the monitored area with aircraft markers, optional flight tracks, and an optional area centre marker",
  picker_description_tracking: "Follow additional tracked flights: map centres on a live aircraft with optional airport+track route and a live/scheduled list",
  picker_description_most: "Top flights people are watching on Flightradar24, with route, aircraft and click count",
  no_most_off: "Turn on Most tracked to load this list",
  no_most: "No most tracked flights",
  count_most: "{count} most tracked",
  clicks_count: "{count} clicks",
  squawk_code: "Squawk {code}",
  squawk_emergency: "Squawk {code} - {reason}",
  squawk_7400: "Unmanned aircraft lost its control link in accordance with applicable procedures",
  squawk_7500: "Unlawful interference or hijacking",
  squawk_7500_detail: "The flight may be in danger",
  squawk_7600: "Radio communication failure",
  squawk_7600_detail: "Normal two-way radio communication is impaired",
  squawk_7601: "Special European radio-failure procedure",
  squawk_7601_detail: "The IFR flight continues in visual conditions and lands at the nearest suitable aerodrome",
  squawk_7700: "General emergency",
  squawk_7700_detail: "The aircraft requires emergency assistance",
  on_ground: "On ground",
  editor_most_switch: "Most tracked switch",
};

const _loadedLanguages = new Set();
const _loading = new Map();

function _language(hass) {
  return hass?.locale?.language || hass?.language || "en";
}

function _substitute(template, vars) {
  if (!vars) {
    return template;
  }
  return template.replace(/\{(\w+)\}/g, (match, name) =>
    Object.prototype.hasOwnProperty.call(vars, name) ? String(vars[name]) : match
  );
}

/**
 * Translate a card string. Falls back to English when hass/localize is missing.
 * Pass vars into hass.localize so ICU placeholders (e.g. {code}) are filled;
 * calling localize without them fails formatting (HA returns a Translation error string).
 */
export function t(hass, key, vars) {
  const fallback = CARD_STRINGS_EN[key] || key;
  if (hass?.localize) {
    const fullKey = `${KEY_PREFIX}${key}`;
    const fromHa = vars
      ? hass.localize(fullKey, vars)
      : hass.localize(fullKey);
    // Missing key → ""; format failure → "Translation error: …" / "Translation Error: …"
    if (
      fromHa &&
      fromHa !== fullKey &&
      !fromHa.startsWith("Translation error:") &&
      !fromHa.startsWith("Translation Error:") &&
      !fromHa.startsWith("Translation ")
    ) {
      return fromHa;
    }
  }
  return _substitute(fallback, vars);
}

/**
 * Mode A codes with a fixed emergency meaning.
 * Other squawks are temporary ATC assignments and stay unlabeled.
 */
export const EMERGENCY_SQUAWK = {
  "7400": { reason: "squawk_7400" },
  "7500": { reason: "squawk_7500", detail: "squawk_7500_detail" },
  "7600": { reason: "squawk_7600", detail: "squawk_7600_detail" },
  "7601": { reason: "squawk_7601", detail: "squawk_7601_detail" },
  "7700": { reason: "squawk_7700", detail: "squawk_7700_detail" },
};

function _normalizeSquawk(code) {
  if (code == null || code === false) {
    return "";
  }
  const text = String(code).trim();
  if (!text || text === "None" || text === "null") {
    return "";
  }
  if (!/^\d{1,4}$/.test(text)) {
    return text;
  }
  const padded = text.padStart(4, "0");
  return padded === "0000" ? "" : padded;
}

/**
 * Label for a flight squawk. Emergency codes include the translated reason
 * and a longer explanation for the title tooltip.
 * Returns null when the flight has no squawk.
 */
export function formatSquawk(hass, code) {
  const squawk = _normalizeSquawk(code);
  if (!squawk) {
    return null;
  }
  const entry = EMERGENCY_SQUAWK[squawk];
  if (!entry) {
    return {
      text: t(hass, "squawk_code", { code: squawk }),
      emergency: false,
      title: "",
    };
  }
  const reason = t(hass, entry.reason);
  const detail = entry.detail ? t(hass, entry.detail) : "";
  return {
    text: t(hass, "squawk_emergency", { code: squawk, reason }),
    emergency: true,
    title: detail,
  };
}

/**
 * Load config_panel translations for the current language once.
 * Resolves true when a (re)load finished so callers can re-render.
 */
export function ensureCardTranslations(hass) {
  if (!hass?.loadBackendTranslation) {
    return Promise.resolve(false);
  }
  const language = _language(hass);
  if (_loadedLanguages.has(language)) {
    return Promise.resolve(false);
  }
  let pending = _loading.get(language);
  if (!pending) {
    pending = hass
      .loadBackendTranslation(CATEGORY, DOMAIN)
      .then(() => {
        _loadedLanguages.add(language);
        _loading.delete(language);
        return true;
      })
      .catch(() => {
        _loading.delete(language);
        return false;
      });
    _loading.set(language, pending);
  }
  return pending;
}

/**
 * Format an integer with the user's Home Assistant number format.
 */
export function formatLocaleNumber(hass, value) {
  const number = Math.round(Number(value));
  if (!Number.isFinite(number)) {
    return String(value ?? "");
  }
  const format = hass?.locale?.number_format;
  if (format === "none") {
    return String(number);
  }
  let locale = "en-US";
  if (format === "language") {
    locale = _language(hass);
  } else if (format === "system") {
    locale = undefined;
  } else if (format === "comma_decimal") {
    locale = "en-US";
  } else if (format === "decimal_comma") {
    locale = "de-DE";
  } else if (format === "space_comma") {
    locale = "fr-FR";
  } else if (hass?.locale?.language) {
    locale = hass.locale.language;
  }
  try {
    return number.toLocaleString(locale);
  } catch (_error) {
    return number.toLocaleString("en-US");
  }
}

/**
 * Keep customCards picker labels in the active language.
 */
export function localizeCustomCard(type, nameKey, descriptionKey, hass) {
  if (!window.customCards || !hass) {
    return;
  }
  const entry = window.customCards.find((card) => card.type === type);
  if (!entry) {
    return;
  }
  entry.name = t(hass, nameKey);
  entry.description = t(hass, descriptionKey);
}
