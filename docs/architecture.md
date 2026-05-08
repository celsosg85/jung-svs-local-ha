# Architecture

The integration is intentionally small:

```text
Home Assistant config flow
        |
        v
JungSvsClient
        |
        v
SV Server local REST/SSE API
        |
        v
JUNG HOME / KNX / SV Server functions
```

## Main Endpoints

Observed endpoints:

- `GET /rest/svs/v3/functions`
- `GET /rest/svs/v3/history`
- `GET /rest/svs/v3/events/`
- `PUT /rest/svs/v3/functions/{function}/{state}`

These endpoints are inferred from SV Server behavior and are not public API
contracts.

## Entity Mapping

- Functions that look like lights become `light` entities.
- Functions with `position` become `cover` entities unless they are rocker
  switches.
- Functions with `bladeangle` expose cover tilt control.

## Calibrated Venetian Mode

The calibrated venetian mode is intentionally opt-in and selected by a function
name filter. This avoids applying home-specific blind behavior to unrelated
installations.

