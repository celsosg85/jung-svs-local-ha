# JUNG SV Server Local

Unofficial Home Assistant custom integration for local control of JUNG Smart
Visu Server functions, including JUNG HOME devices exposed through the SV
Server.

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg?style=flat-square)](https://hacs.xyz/)
[![GitHub release](https://img.shields.io/github/v/release/celsosg85/jung-svs-local-ha?style=flat-square)](https://github.com/celsosg85/jung-svs-local-ha/releases)
[![License](https://img.shields.io/github/license/celsosg85/jung-svs-local-ha?style=flat-square)](LICENSE)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-Custom%20Integration-41BDF5?style=flat-square)](https://www.home-assistant.io/)
[![Unofficial](https://img.shields.io/badge/JUNG-Unofficial-lightgrey?style=flat-square)](#disclaimer)

> This integration is experimental and community-maintained. It is not
> affiliated with, endorsed by, or supported by JUNG.

## Quick Links

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=celsosg85&repository=jung-svs-local-ha&category=integration)

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=jung_svs_local)

## What It Does

This project was built to avoid cloud bridge chains such as:

```text
JUNG HOME -> SV Server -> SmartThings -> Home Assistant
```

and replace them with a local path:

```text
JUNG HOME -> SV Server -> Home Assistant
```

The integration talks to the local Smart Visu Server API and creates Home
Assistant entities for supported SV Server functions.

## Features

- Local config flow integration.
- Optional username/password or empty credentials when SV Server autologin is enabled.
- Discovery of SV Server functions from `/rest/svs/v3/functions`.
- Home Assistant `light` entities for switch and dimmer-like functions.
- Home Assistant `cover` entities for roller shutter and venetian blind functions.
- Cover position and slat angle commands through the local SV Server API.
- Optional calibrated venetian mode for blinds whose slat movement is represented as a small near-closed position range.

## Requirements

- Home Assistant with custom integrations enabled.
- HACS, or manual access to `<home-assistant-config>/custom_components`.
- A JUNG Smart Visu Server reachable from Home Assistant over the local network.
- JUNG HOME Gateway or other devices already exposed as SV Server functions.

## Installation

### HACS Custom Repository

Click the HACS button above, or add this repository manually:

```text
celsosg85/jung-svs-local-ha
```

Repository category:

```text
Integration
```

Then:

1. Install `JUNG SV Server Local` from HACS.
2. Restart Home Assistant.
3. Go to **Settings -> Devices & services -> Add integration**.
4. Search for **JUNG SV Server Local**.

### Manual Installation

Copy this directory:

```text
custom_components/jung_svs_local
```

to:

```text
<home-assistant-config>/custom_components/jung_svs_local
```

Restart Home Assistant and add the integration from the UI.

## Configuration

Required:

- `Host`: local IP address or DNS name of your JUNG Smart Visu Server.
- `Port`: usually `80`.
- `Use HTTPS`: enable only if your SV Server exposes the API over HTTPS.

Optional:

- `Username` and `Password`: use a dedicated SV Server user when access
  protection is enabled. Leave both empty only if SV Server autologin is enabled.

Optional venetian calibration:

- `Venetian calibration name filter`: text that must be present in the SV
  function name for calibrated venetian logic to apply. Leave empty to disable.
- `Calibrated venetian closed threshold`: raw SV position at or above which HA
  should still consider the blind closed. Default: `96`.
- `Calibrated venetian ready position`: raw SV position used before slat
  commands when the blind is fully closed. Default: `99`.
- `Calibrated venetian ready delay`: delay after moving to the ready position.
  Default: `2.0` seconds.
- `Calibrated venetian normalize delay`: delay after normalizing slats to an
  end stop before moving to a fixed stop. Default: `3.0` seconds.

## Venetian Blind Calibration

Some JUNG HOME venetian blind actuators ignore slat angle commands when the
blind is at the exact closed end stop. In that case, the native SV Server UI may
also fail to move slats from `100%` closed.

The calibrated mode handles this pattern:

- If the blind is fully closed, move to a configurable technical ready position.
- Keep that technical position displayed as closed in Home Assistant.
- For fixed slat stops:
  - `25%` is normalized from `0%`.
  - `50%` is sent directly.
  - `75%` is normalized from `100%`.

Recommended physical calibration process:

1. In JUNG HOME, calibrate the actuator first.
2. Move the blind to the smallest near-closed position where SV Server accepts
   slat commands.
3. Test `0 -> 50` and `100 -> 50`. If both are visually close to horizontal,
   the reversal time is likely usable.
4. Test `0 -> 25` and `100 -> 75`. These should be visually useful quarter
   positions.
5. Use those observations to set the ready position, closed threshold, and
   delays in this integration.

See [Venetian Blind Calibration](docs/venetian-calibration.md) for the full
guide.

## Troubleshooting

See [Troubleshooting](docs/troubleshooting.md).

Common issues:

- **Integration cannot connect:** check host, port, HTTPS, and SV Server access protection.
- **Entities are missing:** the function payload may not yet be recognized by the integration.
- **Slats do not move when fully closed:** verify whether the same happens in SV Server and enable calibrated venetian mode if needed.

## Security And Privacy

Do not publish:

- real SV Server IP addresses,
- public DNS names,
- usernames or passwords,
- exported SV Server frontend bundles,
- entity names that reveal private floor plans or occupants.

This repository intentionally keeps home-specific values as configuration
inputs.

See [Security and Privacy](docs/security-and-privacy.md).

## Development

Run the lightweight model tests:

```bash
python3 -m unittest discover -s tests -v
```

Compile-check the integration:

```bash
PYTHONPYCACHEPREFIX=/tmp/jung_svs_pycache python3 -m py_compile custom_components/jung_svs_local/*.py
```

## Architecture

See [Architecture](docs/architecture.md).

## Disclaimer

This project is not an official JUNG product. JUNG and JUNG HOME are trademarks
of their respective owners. The SV Server API used here is inferred from local
SV Server behavior and can change without notice in future firmware updates.

## License

MIT. See [LICENSE](LICENSE).
