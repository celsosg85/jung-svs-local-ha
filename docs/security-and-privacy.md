# Security and Privacy

This integration talks to a local SV Server. It should not require cloud
credentials.

## Recommended SV Server Setup

- Create a dedicated SV Server user for Home Assistant when access protection is
  enabled.
- Give that user only the permissions needed to control the target functions.
- Avoid exposing SV Server directly to the internet.
- Keep Home Assistant and SV Server on a trusted local network or VLAN.

## Do Not Publish Private Data

Before sharing logs, issues, screenshots, or test fixtures, remove:

- real IP addresses,
- public hostnames,
- usernames,
- passwords,
- device identifiers,
- entity names that disclose occupants, room usage, or floor plans.

## API Stability

The SV Server API used by this integration is inferred from the local web
application. Firmware updates can change endpoints, payloads, or behavior.

