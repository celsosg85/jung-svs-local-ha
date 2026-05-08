# JUNG SV Server Local for Home Assistant

Unofficial Home Assistant custom integration for local control of JUNG Smart
Visu Server functions, including JUNG HOME devices exposed through the SV
Server.

This project was built to avoid cloud bridge chains such as:

```text
JUNG HOME -> SV Server -> SmartThings -> Home Assistant
```

and replace them with a local path:

```text
JUNG HOME -> SV Server -> Home Assistant
```

## Status

This is an experimental, community-maintained integration. It is not affiliated
with, endorsed by, or supported by JUNG.

The SV Server API used here is inferred from the local SV Server web
application. Treat it as private and subject to change after firmware updates.

## Features

- Local config flow integration.
- Optional username/password or empty credentials when SV Server autologin is enabled.
- Discovery of SV Server functions from `/rest/svs/v3/functions`.
- Home Assistant `light` entities for SV functions that expose switch or dimmer states.
- Home Assistant `cover` entities for roller shutter and venetian blind functions.
- Cover position and tilt commands through the SV Server local API.
- Optional calibrated venetian mode for blinds whose slat movement is represented as a small range near closed position.

## Installation

### HACS custom repository

1. In Home Assistant, open HACS.
2. Add this repository as a custom repository.
3. Category: `Integration`.
4. Install `JUNG SV Server Local`.
5. Restart Home Assistant.
6. Add the integration from **Settings -> Devices & services -> Add integration**.

### Manual installation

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

- `Host`: the local IP or DNS name of your JUNG Smart Visu Server.
- `Port`: usually `80`.
- `Use HTTPS`: enable only if your SV Server exposes the API over HTTPS.

Optional:

- `Username` and `Password`: use a dedicated SV Server user when access
  protection is enabled. Leave empty only if your SV Server uses autologin.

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

1. In JUNG HOME, calibrate the actuator first. Start with the slat reversal time
   configured by the installer.
2. Move the blind to the smallest near-closed position where SV Server accepts
   slat commands.
3. Test `0 -> 50` and `100 -> 50`. If both are visually close to horizontal,
   the reversal time is likely usable.
4. Test `0 -> 25` and `100 -> 75`. These should be visually useful quarter
   positions.
5. Use those observations to set the ready position, closed threshold, and
   delays in this integration.

See [docs/venetian-calibration.md](docs/venetian-calibration.md) for the full
guide.

## Privacy

Do not publish:

- real SV Server IPs,
- public DNS names,
- usernames or passwords,
- exported SV Server frontend bundles,
- entity names that reveal private floor plans or occupants.

This repository intentionally keeps all home-specific values as configuration
inputs.

## Development

Run the lightweight model tests:

```bash
python3 -m unittest discover -s tests -v
```

Compile-check the integration:

```bash
python3 -m py_compile custom_components/jung_svs_local/*.py
```

## License

MIT. See [LICENSE](LICENSE).

