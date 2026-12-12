# HomeWizard Lite for Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://github.com/hacs/integration)
[![GitHub Release](https://img.shields.io/github/v/release/slickor/ha-homewizard-lite)](https://github.com/slickor/ha-homewizard-lite/releases)
[![Validate](https://github.com/slickor/ha-homewizard-lite/actions/workflows/validate.yml/badge.svg)](https://github.com/slickor/ha-homewizard-lite/actions/workflows/validate.yml)
[![License](https://img.shields.io/github/license/slickor/ha-homewizard-lite)](LICENSE)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=slickor&repository=ha-homewizard-lite&category=integration)

A native Home Assistant custom integration for older **HomeWizard Lite** smart plugs (WPLG series) and paired 433 MHz Flamingo switches.

This project is based on the HomeWizard Lite Cloud API reverse-engineered in [basvanrooten/hwl-api](https://github.com/basvanrooten/hwl-api).

## Features

- **Native async integration**: Runs directly inside Home Assistant without an external Node.js/Docker bridge.
- **Cloud-friendly session handling**:
  - Caches the `X-Session-Token` in memory to minimize logins and avoid HomeWizard Cloud rate limits.
  - Sends `Connection: close` headers as expected by the HomeWizard Lite Cloud.
  - Re-authenticates automatically on `401`/`403` responses.
  - Uses `assumed_state` without aggressive polling.
- **UI Configuration**: Easy setup via Config Flow (no `configuration.yaml` required) with configurable SSL certificate verification.
- **SSL Workaround for Legacy Cloud**: Keep your plugs working even when the official HomeWizard Lite app fails due to expired backend certificates.
- **Translations**: English (`en`) and German (`de`).

## Supported Devices

- HomeWizard Lite Smartplugs (`WPLG` series)
- Paired 433 MHz Flamingo switches connected through a HomeWizard Lite plug

## Installation

### Option 1: HACS (Recommended)

1. Open **HACS** in Home Assistant.
2. Search for **HomeWizard Lite** and click **Download**.
3. Restart Home Assistant.

> **Fallback (Custom Repository):** If **HomeWizard Lite** does not appear in the HACS search yet, open **HACS → Integrations → ⋮ (top right) → Custom repositories**, add `https://github.com/slickor/ha-homewizard-lite` with category **Integration**, and then download it.

### Option 2: Manual Installation

1. Copy the `custom_components/homewizard_lite` directory into your Home Assistant `<config>/custom_components/` directory.
2. Restart Home Assistant.

## Configuration

1. In Home Assistant, go to **Settings** → **Devices & Services**.
2. Click **Add Integration** and search for **HomeWizard Lite**.
3. Enter the email address and password of your HomeWizard Lite app account.
4. *(Optional)* **Verify SSL certificate** (`verify_ssl`) is enabled by default. If `cloud.homewizard.com` has an expired SSL certificate, you can disable it during setup or later via **Configure** on the integration entry.

## Expired SSL Certificate Workaround (Official App Not Working)

> [!IMPORTANT]
> The legacy HomeWizard Lite backend domain (`cloud.homewizard.com`) has an **expired SSL certificate**. Because mobile operating systems enforce strict SSL validation, the **official HomeWizard Lite mobile app stops working** and cannot connect or log in.
>
> This integration provides a built-in workaround:
> - During setup (or anytime later via **Settings** → **Devices & Services** → **HomeWizard Lite** → **Configure**), uncheck **Verify SSL certificate** (`verify_ssl = false`).
> - This allows Home Assistant to continue controlling your smartplugs and 433 MHz switches even when the official app is completely dead due to certificate issues.

## Known Limitations

- Requires an active internet connection to communicate with the HomeWizard Lite Cloud (`cloud.homewizard.com` / `plug.homewizard.com`).
- Switches use `assumed_state = True` and `should_poll = False` to avoid hitting cloud rate limits.
- HomeWizard's legacy `cloud.homewizard.com` endpoint frequently has an expired SSL certificate. Disable **Verify SSL certificate** in the integration options to keep controlling your devices when the official app fails.

## Development & Testing

Create a virtual environment, install test dependencies, and run `pytest`:

```bash
python -m venv .venv
.venv\Scripts\activate  # or source .venv/bin/activate on Linux/macOS
pip install pytest pytest-asyncio aiohttp voluptuous
pytest
```

## License

MIT License — see [LICENSE](LICENSE).
