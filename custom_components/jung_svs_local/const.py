"""Constants for the JUNG SV Server Local integration."""

from __future__ import annotations

DOMAIN = "jung_svs_local"
SV_SERVER_DEVICE_ID = "sv_server"

CONF_HOST = "host"
CONF_PORT = "port"
CONF_USE_SSL = "use_ssl"
CONF_VENETIAN_CALIBRATION_MATCH = "venetian_calibration_match"
CONF_VENETIAN_CLOSED_SVS_POSITION = "venetian_closed_svs_position"
CONF_VENETIAN_READY_SVS_POSITION = "venetian_ready_svs_position"
CONF_VENETIAN_READY_DELAY = "venetian_ready_delay"
CONF_VENETIAN_NORMALIZE_DELAY = "venetian_normalize_delay"

DEFAULT_HOST = ""
DEFAULT_PORT = 80
DEFAULT_SCAN_INTERVAL = 30
DEFAULT_VENETIAN_CALIBRATION_MATCH = ""
DEFAULT_VENETIAN_CLOSED_SVS_POSITION = 96
DEFAULT_VENETIAN_READY_SVS_POSITION = 99
DEFAULT_VENETIAN_READY_DELAY = 2.0
DEFAULT_VENETIAN_NORMALIZE_DELAY = 3.0

PLATFORMS = ["light", "cover"]
