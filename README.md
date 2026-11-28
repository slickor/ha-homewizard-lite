# HomeWizard Lite for Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)

A native Home Assistant custom integration for older **HomeWizard Lite** smart plugs (WPLG series) and paired 433 MHz Flamingo switches.

This project is based on the HomeWizard Lite Cloud API reverse-engineered in [basvanrooten/hwl-api](https://github.com/basvanrooten/hwl-api).

## Features

- **Native async integration**: Runs directly inside Home Assistant without an external Node.js/Docker bridge.
- **Cloud-friendly session handling**:
  - Caches the `X-Session-Token` in memory to minimize logins and avoid HomeWizard Cloud rate limits.
  - Sends `Connection: close` headers as expected by the HomeWizard Lite Cloud.
  - Re-authenticates automatically on `401`/`403` responses.
  - Uses `assumed_state` without aggressive polling.
- **UI Configuration**: Easy setup via Config Flow (no `configuration.yaml` required).
- **Translations**: English (`en`) and German (`de`).

## Supported Devices

- HomeWizard Lite Smartplugs (`WPLG` series)
- Paired 433 MHz Flamingo switches connected through a HomeWizard Lite plug

## Installation

### Option 1: HACS (Recommended)

1. Open **HACS** in Home Assistant.
2. Go to **Integrations** → click the three dots in the top right → **Custom repositories**.
3. Add `https://github.com/slickor/ha-homewizard-lite` and select **Integration** as the category.
4. Search for **HomeWizard Lite** and click **Download**.
5. Restart Home Assistant.

### Option 2: Manual Installation

1. Copy the `custom_components/homewizard_lite` directory into your Home Assistant `<config>/custom_components/` directory.
2. Restart Home Assistant.

## Configuration

1. In Home Assistant, go to **Settings** → **Devices & Services**.
2. Click **Add Integration** and search for **HomeWizard Lite**.
3. Enter the email address and password of your HomeWizard Lite app account.

## Known Limitations

- Requires an active internet connection to communicate with the HomeWizard Lite Cloud (`cloud.homewizard.com` / `plug.homewizard.com`).
- Switches use `assumed_state = True` and `should_poll = False` to avoid hitting cloud rate limits.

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
