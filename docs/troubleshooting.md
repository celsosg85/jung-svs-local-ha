# Troubleshooting

## The integration cannot connect

- Verify that the SV Server is reachable from Home Assistant.
- Check host, port, and HTTPS setting.
- If SV Server access protection is enabled, verify username and password.
- If access protection is disabled, leave username and password empty.

## Lights or covers are missing

The integration infers entity types from SV Server function payloads. If a
function is missing, open a sanitized issue with:

- the function label,
- the function type,
- the available state keys,
- whether it appears as light, roller shutter, or venetian blind in SV Server.

Do not include private identifiers or credentials.

## Slat angle does not move when fully closed

Check whether the same happens in SV Server. If SV Server also ignores the
command, enable calibrated venetian mode and tune the near-closed ready
position.

## Slat percentages are inconsistent

Calibrate the slat reversal time in JUNG HOME first. Then use calibrated
fixed-stop logic if quarter positions depend on movement direction.

