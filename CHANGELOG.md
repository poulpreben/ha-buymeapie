# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [2.1.0] - 2026-12-23

Fixes typing in the card, moves to the Home Assistant Marketplace, and follows all applicable rules of the Home Assistant [Integration Quality Scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/). `quality_scale.yaml` lists the status of each rule.

### Fixed

- Card: typing is no longer interrupted when an earlier entry finishes saving. The input keeps its text, focus and caret position while the list refreshes.
- Card: entries that are still being saved stay in the list when an earlier entry completes, instead of disappearing until the next refresh.
- Card: an entry that fails to save is removed from the list.
- Card: suggestions no longer pop up after an entry was submitted.
- When the items of a list can't be fetched, the list becomes unavailable instead of looking empty.
- A PIN rejected while fetching items or the autocomplete dictionary now asks you to sign in again; it used to be ignored.
- Timeouts and invalid responses are handled like other connection errors. Requests time out after 30 seconds.

### Added

- Sign in again from the UI when Buy Me a Pie rejects your PIN.
- Reconfigure flow to change the PIN or API URL.
- Lists created or deleted in the app are added to and removed from Home Assistant without a reload.
- Diagnostics download without credentials, list names or items.
- Clear, translatable error messages when adding, updating or deleting an item fails.
- Descriptions for all fields in the setup form. The PIN is now masked.
- Tests for the whole integration and for typing in the card, and strict type checking, all run in CI.
- README sections on use cases, data updates, limitations and troubleshooting.

### Changed

- **Breaking (internal):** `coordinator.data` is now a `BuyMeAPieData` object instead of a dictionary.
- The manifest no longer names a quality scale tier, as Home Assistant has no tiers for custom integrations.
- Installation instructions and links point to the Home Assistant Marketplace, which replaces HACS from Home Assistant 2026.11. HACS keeps working on older versions.
- The manifest lists the category and connectivity shown in the Marketplace.

## [2.0.0] - 2026-04-16

First release targeting the Home Assistant [Integration Quality Scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/) Bronze tier.

### Added

- `quality_scale: bronze` declared in `manifest.json`.
- `DeviceInfo` on each todo entity so all shopping lists for an account are grouped under a single hub device in the device registry.
- Separate `unknown` config-flow error distinct from `cannot_connect`, with translations.
- GitHub Actions workflow running `hassfest` and `hacs/action` on push, PR and nightly schedule.
- README "Removal" section documenting how to cleanly uninstall the integration.

### Changed

- **Breaking (internal):** Coordinator is now stored on `ConfigEntry.runtime_data` instead of `hass.data[DOMAIN][entry_id]`. External code that reached into `hass.data["buymeapie"]` will break; use the typed `BuyMeAPieConfigEntry` alias from `coordinator.py` instead.
- Config entry title is now just the login (e.g. `user@example.com`) rather than `Buy Me a Pie (user@example.com)` — the brand name is already rendered by Home Assistant.
- Authentication failures surfaced by the coordinator now raise `ConfigEntryAuthFailed` instead of `UpdateFailed`, paving the way for a reauth flow in a future Silver-tier release.
- WebSocket commands resolve the coordinator via `hass.config_entries.async_entries(DOMAIN)` and check `ConfigEntryState.LOADED` rather than reading `hass.data`.

### Fixed

- Config-flow exception handling: the previous `except (aiohttp.ClientError, Exception)` tuple silently degraded every unexpected error into `cannot_connect`. Connection errors now map to `cannot_connect`; truly unexpected errors map to `unknown` and are logged via `_LOGGER.exception`.

[Unreleased]: https://github.com/poulpreben/ha-buymeapie/compare/v2.1.0...HEAD
[2.1.0]: https://github.com/poulpreben/ha-buymeapie/releases/tag/v2.1.0
[2.0.0]: https://github.com/poulpreben/ha-buymeapie/releases/tag/v2.0.0
