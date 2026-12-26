# Flightradar24 Home Assistant integration

Custom Home Assistant integration (`custom_components/flightradar24`). Domain `flightradar24`. Upstream: https://github.com/AlexandrErohin/home-assistant-flightradar24

User-facing install and feature docs live in `README.md`. Do not copy that file here.

## Commands

```bash
.venv/bin/pytest
node --input-type=module --check < custom_components/flightradar24/frontend/flightradar24-i18n.js
node --test tests/test_card_navigation.cjs tests/test_tracking_card.cjs
```

- Local pytest uses `.venv/bin/pytest`. System `python3` may not have pytest.
- Card JS is browser ESM with top-level `await`. Syntax-check via stdin and `--input-type=module`. Do not add `frontend/package.json` or `"type": "module"`.
- Card tests load scripts through `tests/card_vm.cjs` (`runCardScript`). Keep that helper git-tracked.
- CI: `.github/workflows/codechecker.yml` (flake8, Node 22 card tests, pytest on 3.14), `hassfest.yaml`, `hacs.yaml`.
- flake8: max line length 120 (`.flake8`).

## Layout

| Path | Role |
|------|------|
| `custom_components/flightradar24/__init__.py` | Setup, platforms, frontend registration |
| `coordinator.py` | Poll loop, session guard, area/tracked/airport/most-tracked |
| `api/client.py` | FR24 HTTP, process-wide rate-limit cooldowns |
| `api/flight.py` | Area feed, additional tracked flights, most tracked, events |
| `api/airport.py` | Airport boards, stats, weather |
| `sensor.py` `switch.py` `text.py` `button.py` `device_tracker.py` | Entities |
| `config_flow.py` | Config and options |
| `const.py` | Domain constants, events, `STABLE_ENTITY_OBJECT_IDS`, `JSMODULES` |
| `entity_ids.py` | Stable English `entity_id` suggestion |
| `frontend/` | Lovelace cards and shared i18n |
| `translations/*.json` | All locale strings (no `strings.json`) |
| `tests/` | pytest and Node card tests |
| `CHANGELOG.md` | Keep a Changelog |
| `manifest.json` | Integration version (also card cache-bust) |

Platforms: `device_tracker`, `sensor`, `switch`, `text`, `button`.

Cards: `custom:flightradar24-card`, `custom:flightradar24-tracking-card`, `custom:flightradar24-most-tracked-card`. Registered from `JSMODULES`; static path `/flightradar24`.

## Architecture notes

- `FlightRadar24Coordinator` owns `FlightProcessor` and `AirportProcessor`. Blocking FR24 calls run in the executor.
- Session guard (#278): empty feeds for ~30 minutes trigger a canary in known-busy bounds. When area tracking is off, use `_raw_tracked_feed_count` from `get_flights(registration=…)`. `None` means registrations were not queried; skip the canary.
- Area tracking switch `fetch_area` (object id `flightradar24_area_tracking`): off skips the bounds feed, clears area sensors without exit events, and leaves tracked flights, airport, most tracked, and device tracker running. Do not use radius 0 or the global scanning switch for this.
- Additional tracked flights follow one `segment_state` per FR24 flight id. Identity uses `tracked_query`. Tracked events fire on one transition of that segment.
- FR24 rate limits the IP. Cooldowns in `api/client.py` are process-wide. `FEED_EMPTY_RETRIES` is forced to 0 because an empty local area is not a dead session.
- Altitude filters in `api/flight.py` compare feet.
- Events: `flightradar24_entry`, `_exit`, `_area_landed`, `_area_took_off`, `_tracked_landed`, `_tracked_took_off`, `_tracked_arrived_gate`, `_tracked_left_gate`, `_most_tracked_new`.

## Entities and translations

- Display names come from `translation_key`. Pin object ids in `STABLE_ENTITY_OBJECT_IDS` and suggest ids through `suggest_entity_id`.
- Live button key is `entity.button.tracked_clear`. Do not reintroduce unused `clear_tracked`.
- `en.json` is the key source of truth. Keep every locale in sync: ar, be, bg, cs, da, de, el, en, es, fi, fr, id, it, ko, nl, no, pl, pt, pt-BR, ru, sk, sv, tr, uk, zh-cn.
- Translation keys must match `[a-z0-9-_]+` (`km/h` → `kmh`).
- New entity, config, or card strings go into all locale files in the same change.
- After a translation PR, apply review fixes across locales, not only the new file.
- Config-flow dropdown option labels in `config_flow.py` are currently hardcoded English.

## Lovelace cards

- Shared helper: `frontend/flightradar24-i18n.js`. Cards import it with the same query string as `import.meta.url` for cache busting.
- UI strings load from `translations/*.json` under `config_panel.card` via `hass.loadBackendTranslation("config_panel", "flightradar24")`. English `CARD_STRINGS_EN` is the sync fallback and must match `en.json`.
- `t()` must pass ICU vars into `hass.localize`. Reject `"Translation error"` / `"Translation "` results and fall back to English.
- Format numbers with the profile number format (`formatLocaleNumber`), not `toLocaleString("en-US")`.
- Tile attributions stay in JS (hassfest rejects URLs).
- `"Please define an entity"` is thrown in `setConfig` before `hass` exists.
- Squawk display: `formatSquawk()`. Non-emergency codes stay Latin `Squawk {code}` in every locale. Emergency codes 7400, 7500, 7600, 7601, 7700 render in red with a translated reason.
- Tracking card Live / Scheduled / Aircraft badges use opaque status fills so the labels stay readable on light, dark, and custom card backgrounds. Scheduled-row dimming skips the badge.
- Most Tracked card reads `switch.flightradar24_most_tracked` `flights`. Meta row shows clicks plus labeled squawk.

## Changelog and version

- `CHANGELOG.md` uses Keep a Changelog: `### Breaking changes` / `Added` / `Changed` / `Fixed`. Link issues and PRs with full GitHub URLs.
- While `manifest.json` version is unchanged, append under `## [UNRELEASED]`. Do not bump the version until a release.

## Style

- A comment must explain only the reasons for decisions and the constraints that affect the implementation.

