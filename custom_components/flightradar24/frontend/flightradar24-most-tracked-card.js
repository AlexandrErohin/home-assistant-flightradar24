/**
 * Flightradar24 Most Tracked Lovelace card.
 * Flight list for switch.flightradar24_most_tracked (`flights` attribute).
 * Same row layout as the Map and Tracking cards: number, route, aircraft.
 * This feed has no positions, so there is no map.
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

const DEFAULT_DETAIL_LEVEL = "full";

function resolveDetailLevel(value) {
  return value === "compact" ? "compact" : DEFAULT_DETAIL_LEVEL;
}

class Flightradar24MostTrackedCard extends HTMLElement {
  static getStubConfig(hass, entities, entitiesFallback) {
    const candidates = [...(entities || []), ...(entitiesFallback || [])];
    const entity =
      candidates.find((entityId) =>
        entityId.includes("flightradar24_most_tracked")
      ) ||
      candidates.find((entityId) => {
        const state = hass?.states?.[entityId];
        return (
          state &&
          Array.isArray(state.attributes?.flights) &&
          state.attributes.flights.some((flight) => flight?.clicks != null)
        );
      }) ||
      "";
    return {
      entity,
      show_header: true,
      scroll_flights: true,
      detail_level: DEFAULT_DETAIL_LEVEL,
    };
  }

  static getConfigElement() {
    return document.createElement("flightradar24-most-tracked-card-editor");
  }

  constructor() {
    super();
    this._lastRenderKey = null;
  }

  setConfig(config) {
    if (!config || !config.entity) {
      throw new Error(t(this._hass, "please_define_entity"));
    }
    this._config = {
      show_header: true,
      scroll_flights: true,
      detail_level: DEFAULT_DETAIL_LEVEL,
      ...config,
    };
    this._config.detail_level = resolveDetailLevel(this._config.detail_level);
    this._lastRenderKey = null;
    this._renderShell();
    this._update();
  }

  set hass(hass) {
    const language = hass?.locale?.language || hass?.language;
    const languageChanged =
      language &&
      language !== (this._hass?.locale?.language || this._hass?.language);
    this._hass = hass;
    localizeCustomCard(
      "flightradar24-most-tracked-card",
      "picker_name_most",
      "picker_description_most",
      hass
    );
    this._update();
    ensureCardTranslations(hass).then((loaded) => {
      if (loaded || languageChanged) {
        localizeCustomCard(
          "flightradar24-most-tracked-card",
          "picker_name_most",
          "picker_description_most",
          this._hass
        );
        this._lastRenderKey = null;
        this._update();
      }
    });
  }

  getCardSize() {
    const header = this._config?.show_header !== false ? 1 : 0;
    return 4 + header;
  }

  getGridOptions() {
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

  _renderShell() {
    if (!this.shadowRoot || !this._config) {
      return;
    }
    if (this.shadowRoot.getElementById("flights")) {
      return;
    }
    this.shadowRoot.innerHTML = `
      <style>${this._styles()}</style>
      <ha-card>
        <div class="header">
          <h2 id="title"></h2>
          <div class="count" id="count"></div>
        </div>
        <div class="warning" id="warning" style="display:none;"></div>
        <div class="flights" id="flights"></div>
      </ha-card>
    `;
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
        white-space: nowrap;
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
      .route-sep { opacity: 0.7; }
      .squawk-emergency {
        color: #e53935;
        font-weight: 600;
      }
    `;
  }

  _update() {
    this._renderShell();
    if (!this.shadowRoot || !this._config || !this._hass) {
      return;
    }

    const headerEl = this.shadowRoot.querySelector(".header");
    const titleEl = this.shadowRoot.getElementById("title");
    const countEl = this.shadowRoot.getElementById("count");
    const warningEl = this.shadowRoot.getElementById("warning");
    const flightsEl = this.shadowRoot.getElementById("flights");
    if (headerEl) {
      headerEl.style.display =
        this._config.show_header === false ? "none" : "flex";
    }
    if (flightsEl) {
      flightsEl.classList.toggle(
        "no-scroll",
        this._config.scroll_flights === false
      );
    }

    const state = this._hass.states[this._config.entity];
    if (!state) {
      if (flightsEl) {
        flightsEl.style.display = "none";
        flightsEl.replaceChildren();
      }
      if (warningEl) {
        warningEl.style.display = "block";
        warningEl.textContent = t(this._hass, "entity_not_found", {
          entity: this._config.entity,
        });
      }
      if (titleEl) titleEl.textContent = "Flightradar24";
      if (countEl) countEl.textContent = "";
      this._lastRenderKey = null;
      return;
    }

    const name =
      this._config.title ||
      state.attributes.friendly_name ||
      this._config.entity;
    if (titleEl) titleEl.textContent = name;

    const enabled = state.state === "on";
    const flights = enabled && Array.isArray(state.attributes.flights)
      ? state.attributes.flights
      : [];
    const ranked = this._rank(flights);
    const snaps = ranked.map((flight) => this._snapshot(flight));

    if (countEl) {
      countEl.textContent = enabled
        ? t(this._hass, "count_most", {
            count: formatLocaleNumber(this._hass, snaps.length),
          })
        : "";
    }

    if (!enabled || !snaps.length) {
      if (flightsEl) {
        flightsEl.style.display = "none";
        flightsEl.replaceChildren();
      }
      if (warningEl) {
        warningEl.style.display = "block";
        warningEl.textContent = t(
          this._hass,
          enabled ? "no_most" : "no_most_off"
        );
      }
      this._lastRenderKey = null;
      return;
    }

    if (warningEl) warningEl.style.display = "none";
    if (!flightsEl) return;
    flightsEl.style.display = "";

    const renderKey = JSON.stringify(snaps);
    if (renderKey === this._lastRenderKey) {
      return;
    }
    this._lastRenderKey = renderKey;
    flightsEl.replaceChildren(...snaps.map((snap) => this._createRow(snap)));
  }

  _rank(flights) {
    return flights
      .map((flight, index) => ({ flight, index }))
      .sort((a, b) => {
        const clicks = (flight) => {
          const value = Number(flight?.clicks);
          return Number.isFinite(value) ? value : -1;
        };
        const diff = clicks(b.flight) - clicks(a.flight);
        return diff || a.index - b.index;
      })
      .map((item) => item.flight);
  }

  _snapshot(flight) {
    const compact = this._config.detail_level === "compact";
    const origin = this._place(
      flight.airport_origin_city,
      flight.airport_origin_code_iata,
      compact
    );
    const dest = this._place(
      flight.airport_destination_city,
      flight.airport_destination_code_iata,
      compact
    );
    const clicks = Number(flight.clicks);
    const meta = [];
    if (Number.isFinite(clicks)) {
      meta.push({
        text: t(this._hass, "clicks_count", {
          count: formatLocaleNumber(this._hass, clicks),
        }),
      });
    }
    const squawk = formatSquawk(this._hass, flight.squawk);
    if (squawk) {
      meta.push(squawk);
    }
    if (Number(flight.on_ground) === 1 || flight.on_ground === true) {
      meta.push({ text: t(this._hass, "on_ground") });
    }
    return {
      label:
        flight.flight_number || flight.callsign || flight.id || "—",
      url: this._fr24Url(flight),
      icon:
        Number(flight.on_ground) === 1 || flight.on_ground === true
          ? "mdi:airplane-check"
          : "mdi:airplane",
      aircraft: this._aircraft(flight),
      origin,
      dest,
      meta,
    };
  }

  _place(city, code, compact) {
    const cityText = String(city || "").trim();
    const codeText = String(code || "").trim();
    if (compact) {
      return codeText || cityText;
    }
    return cityText || codeText;
  }

  _aircraft(flight) {
    const model = String(flight.aircraft_model || "").trim();
    const code = String(flight.aircraft_code || "").trim();
    if (model && code && model !== code) {
      return `${model} (${code})`;
    }
    return model || code;
  }

  _fr24Url(flight) {
    const id =
      flight.id != null && flight.id !== "" ? String(flight.id).trim() : "";
    const slug = String(flight.callsign || flight.flight_number || "").trim();
    if (id && slug) {
      return `https://fr24.com/${encodeURIComponent(slug)}/${encodeURIComponent(id)}`;
    }
    if (slug) {
      return `https://www.flightradar24.com/${encodeURIComponent(slug)}`;
    }
    if (id) {
      return `https://www.flightradar24.com/${encodeURIComponent(id)}`;
    }
    return "";
  }

  _createRow(snap) {
    const row = document.createElement("div");
    row.className = "flight";

    const main = document.createElement("div");
    main.className = "flight-main";

    const icon = document.createElement("ha-icon");
    icon.setAttribute("icon", snap.icon);
    main.appendChild(icon);

    if (snap.url) {
      const link = document.createElement("a");
      link.className = "flight-link";
      link.href = snap.url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.title = t(this._hass, "open_fr24");
      link.textContent = snap.label;
      main.appendChild(link);
    } else {
      const strong = document.createElement("strong");
      strong.textContent = snap.label;
      main.appendChild(strong);
    }

    if (snap.aircraft) {
      const type = document.createElement("span");
      type.className = "flight-type";
      type.textContent = snap.aircraft;
      main.appendChild(type);
    }
    row.appendChild(main);

    if (snap.origin || snap.dest) {
      const route = document.createElement("div");
      route.className = "flight-route";
      if (snap.origin) {
        const origin = document.createElement("span");
        origin.textContent = snap.origin;
        route.appendChild(origin);
      }
      if (snap.origin && snap.dest) {
        const sep = document.createElement("span");
        sep.className = "route-sep";
        sep.textContent = "→";
        route.appendChild(sep);
      }
      if (snap.dest) {
        const dest = document.createElement("span");
        dest.textContent = snap.dest;
        route.appendChild(dest);
      }
      row.appendChild(route);
    }

    if (snap.meta.length) {
      const meta = document.createElement("div");
      meta.className = "flight-meta";
      for (const item of snap.meta) {
        const span = document.createElement("span");
        span.textContent = item.text;
        if (item.emergency) {
          span.className = "squawk-emergency";
        }
        if (item.title) {
          span.title = item.title;
        }
        meta.appendChild(span);
      }
      row.appendChild(meta);
    }
    return row;
  }
}

class Flightradar24MostTrackedCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = {
      show_header: true,
      scroll_flights: true,
      detail_level: DEFAULT_DETAIL_LEVEL,
      ...config,
    };
    this._config.detail_level = resolveDetailLevel(this._config.detail_level);
    this._render();
  }

  set hass(hass) {
    const language = hass?.locale?.language || hass?.language;
    const languageChanged =
      language &&
      language !== (this._hass?.locale?.language || this._hass?.language);
    this._hass = hass;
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

  _escape(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/"/g, "&quot;")
      .replace(/</g, "&lt;");
  }

  _render() {
    if (!this._config) {
      return;
    }
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
    }
    const detail = resolveDetailLevel(this._config.detail_level);
    this.shadowRoot.innerHTML = `
      <style>
        .row { display: block; padding: 8px 0; }
        label { display: block; font-size: 0.85rem; color: var(--secondary-text-color); margin-bottom: 4px; }
        select {
          width: 100%;
          box-sizing: border-box;
          padding: 8px;
          border-radius: 4px;
          border: 1px solid var(--divider-color);
          background: var(--card-background-color);
          color: var(--primary-text-color);
        }
        input[type="text"] {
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
        <input type="checkbox" id="scroll_flights" ${this._config.scroll_flights !== false ? "checked" : ""} />
        <span>${this._escape(t(this._hass, "editor_scroll_flights"))}</span>
      </div>
      <div class="row">
        <label>${this._escape(t(this._hass, "editor_list_detail"))}</label>
        <select id="detail_level">
          <option value="full" ${detail === "full" ? "selected" : ""}>${this._escape(t(this._hass, "detail_full"))}</option>
          <option value="compact" ${detail === "compact" ? "selected" : ""}>${this._escape(t(this._hass, "detail_compact"))}</option>
        </select>
      </div>
    `;

    const mount = this.shadowRoot.getElementById("entity-picker");
    const picker = document.createElement("ha-entity-picker");
    picker.hass = this._hass;
    picker.value = this._config.entity || "";
    picker.label = t(this._hass, "editor_most_switch");
    picker.allowCustomEntity = true;
    picker.includeDomains = ["switch"];
    picker.addEventListener("value-changed", (event) => {
      this._fireConfigChanged({
        ...this._config,
        entity: event.detail?.value || "",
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
    this.shadowRoot.getElementById("scroll_flights").addEventListener("change", (event) => {
      this._fireConfigChanged({
        ...this._config,
        scroll_flights: event.target.checked,
      });
    });
    this.shadowRoot.getElementById("detail_level").addEventListener("change", (event) => {
      this._fireConfigChanged({
        ...this._config,
        detail_level: resolveDetailLevel(event.target.value),
      });
    });
  }
}

customElements.define(
  "flightradar24-most-tracked-card",
  Flightradar24MostTrackedCard
);
customElements.define(
  "flightradar24-most-tracked-card-editor",
  Flightradar24MostTrackedCardEditor
);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "flightradar24-most-tracked-card",
  name: t(null, "picker_name_most"),
  description: t(null, "picker_description_most"),
  preview: true,
  documentationURL:
    "https://github.com/AlexandrErohin/home-assistant-flightradar24",
});
