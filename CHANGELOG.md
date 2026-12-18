# Changelog

All notable changes to this project will be documented in this file.

## [0.3.0] - 2026-12-18

### Added
- Configurable `switch_delay` option (50–1000 ms slider) in the Options Flow to tune spacing between consecutive switch commands to the same plug.
- Enhanced diagnostics output with `options` and sanitized `plugs` payload (masked IDs, preserved `name` and `typeName`), plus `plugs_error` reporting on fetch failure.
- Entity availability handling: switches are marked unavailable on failed commands and recover automatically on the next successful command.
- GitHub issue templates for bug reports and feature requests.

### Changed
- Adopted `entry.runtime_data` for storing the API client (with fallback to `hass.data[DOMAIN]` for compatibility).
- Improved plug naming to prefer `plug.get("name")` from the API before falling back to `DEFAULT_NAME`.

## [0.2.9] - 2026-12-12

### Changed
- Atomic tag + release creation with changelog notes so Home Assistant / HACS always receives release notes immediately on release.

## [0.2.8] - 2026-12-12

### Changed
- Maintenance release to publish formatted release notes directly in Home Assistant / HACS update dialogs.

## [0.2.7] - 2026-12-12

### Added
- Optional `verify_ssl` setting (default `True`) in Config Flow and new Options Flow (`Configure` button) to allow connecting even when `cloud.homewizard.com` has an expired SSL certificate.
- Dedicated `ssl_error` message in Config Flow when SSL verification fails.

## [0.2.6] - 2026-12-12

### Added
- Single automatic retry on `aiohttp.ServerDisconnectedError` during login (`_perform_login`).
- Detailed warning logs and exception details in `ConfigEntryNotReady` during setup/plug fetch.

## [0.2.5] - 2026-11-29

### Fixed
- Mask password input in Config Flow (`user` and `reauth_confirm` steps) using `selector.TextSelector` (`TextSelectorType.PASSWORD`).

## [0.2.4] - 2026-11-29

### Added
- Per-plug command serialization (`0.2s` spacing) in `async_switch` to prevent 433 MHz RF collisions and cloud disconnects during batch switching.
- `SwitchDeviceClass.OUTLET` and `extra_state_attributes` (`plug_id`, `device_type`) on switch entities.

## [0.2.3] - 2026-11-28

### Fixed
- Use valid Home Assistant integration category `"plugs_switches"` in `manifest.json` for HACS validation.

## [0.2.2] - 2026-11-28

### Changed
- Added `"categories": ["switch"]` to `manifest.json` for HACS validation.
- Updated GitHub Actions (`checkout@v7`, `setup-python@v7`) to resolve Node.js 20 deprecation warnings.

## [0.2.1] - 2026-11-28

### Added
- Reauthentication flow (`reauth_confirm`) when HomeWizard Cloud credentials become invalid.
- Diagnostics support (`diagnostics.py`) with redacted credentials.
- `strings.json` base translation file.
- Automatic single retry on abrupt `aiohttp.ServerDisconnectedError` without triggering extra logins.

## [0.2.0] - 2026-11-28

### Added
- Native async Home Assistant integration for HomeWizard Lite Smartplugs (`WPLG`) and paired 433 MHz Flamingo switches.
- UI Config Flow with English and German translations and `brand/` icons.
- In-memory `X-Session-Token` caching, `asyncio.Lock` login guard, and `Connection: close` headers.
- `ConfigEntryAuthFailed` and `ConfigEntryNotReady` handling during setup.
- HACS support (`hacs.json`), unit tests (`pytest`), and GitHub Actions CI (`pytest`, `hassfest`, `hacs`).
