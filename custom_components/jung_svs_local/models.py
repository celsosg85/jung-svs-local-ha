"""Models and payload normalization for JUNG SV Server."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


LIGHT_HINTS = (
    "light",
    "licht",
    "luce",
    "luz",
    "dimmer",
    "dim",
    "brightness",
    "helligkeit",
)

ON_VALUES = {"1", "true", "on", "open", "active", "ein", "encendido"}
OFF_VALUES = {"0", "false", "off", "closed", "inactive", "aus", "apagado"}
@dataclass
class SvsFunction:
    """A normalized SV Server function."""

    key: str
    name: str
    raw: dict[str, Any]
    states: dict[str, Any] = field(default_factory=dict)
    area: str | None = None
    type_hint: str | None = None

    @property
    def is_light_like(self) -> bool:
        """Return whether this function looks like a light."""
        haystack = " ".join(
            str(value).lower()
            for value in (
                self.key,
                self.name,
                self.type_hint,
                self.raw.get("type"),
                self.raw.get("template"),
                self.raw.get("icon"),
                self.raw.get("category"),
            )
            if value
        )
        return any(hint in haystack for hint in LIGHT_HINTS) or any(
            _looks_like_brightness_key(key) for key in self.states
        )

    @property
    def is_on(self) -> bool | None:
        """Infer on/off state from the function states."""
        value = _first_state_value(
            self.states,
            ("on", "switch", "state", "power", "active", "value"),
        )
        if value is None:
            return None
        normalized = str(value).strip().lower()
        if normalized in ON_VALUES:
            return True
        if normalized in OFF_VALUES:
            return False
        if isinstance(value, (int, float)):
            return value > 0
        return None

    @property
    def brightness(self) -> int | None:
        """Infer Home Assistant brightness from the function states."""
        value = _first_state_value(
            self.states,
            ("brightness", "dim", "dimmer", "level", "value", "percent"),
        )
        if value is None:
            return None
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        if number <= 1:
            return round(number * 255)
        if number <= 100:
            return round(number * 255 / 100)
        return max(0, min(255, round(number)))

    @property
    def is_cover_like(self) -> bool:
        """Return whether this function looks like a cover."""
        haystack = " ".join(
            str(value).lower()
            for value in (
                self.key,
                self.name,
                self.type_hint,
                self.raw.get("type"),
                self.raw.get("typeString"),
                self.raw.get("icon"),
            )
            if value
        )
        if "rockerswitch" in haystack:
            return False
        return (
            "rollershutter" in haystack
            or "blind" in haystack
            or "persiana" in haystack
            or "estor" in haystack
            or "position" in self.states
        )

    @property
    def is_venetian_like(self) -> bool:
        """Return whether this cover exposes venetian slat angle controls."""
        if "bladeangle" not in self.states:
            return False
        return _contains_text(self.raw.get("config"), "blinds_slats") or (
            "estor" in self.name.lower()
        )

    @property
    def cover_position(self) -> int | None:
        """Return Home Assistant cover position: 0 closed, 100 open."""
        value = _first_state_value(self.states, ("position",))
        if value is None:
            return None
        try:
            sv_position = float(value)
        except (TypeError, ValueError):
            return None
        return max(0, min(100, round(100 - sv_position)))

    @property
    def cover_tilt_position(self) -> int | None:
        """Return Home Assistant cover tilt position from SV blade angle."""
        value = _first_state_value(self.states, ("bladeangle", "tilt"))
        if value is None:
            return None
        try:
            sv_tilt = float(value)
        except (TypeError, ValueError):
            return None
        return max(0, min(100, round(sv_tilt)))

    def state_value(self, state_key: str) -> Any:
        """Return a raw SV state value."""
        value = self.states.get(state_key)
        if isinstance(value, dict):
            return value.get("value")
        return value


def normalize_functions(payload: Any) -> dict[str, SvsFunction]:
    """Normalize SV Server function payloads into a dictionary by key."""
    items = _payload_items(payload)
    functions: dict[str, SvsFunction] = {}

    for item in items:
        if not isinstance(item, dict):
            continue
        key = _string_from(item, "name", "id", "uuid", "key")
        if not key:
            continue
        name = _string_from(item, "label", "displayName", "display_name", "title", "name") or key
        states = _extract_states(item)
        fn = SvsFunction(
            key=key,
            name=name,
            raw=item,
            states=states,
            area=_extract_area(item),
            type_hint=_string_from(item, "type", "template", "functionType", "category"),
        )
        functions[key] = fn
    return functions


def merge_state_payload(
    functions: dict[str, SvsFunction], payload: dict[str, Any]
) -> dict[str, SvsFunction]:
    """Merge SSE/history state payloads into known functions."""
    updated = dict(functions)
    states = payload.get("states") if isinstance(payload, dict) else None
    if isinstance(states, dict):
        iterable = states.items()
    elif isinstance(payload, dict) and "key" in payload and "payload" in payload:
        iterable = [(payload["key"], payload["payload"])]
    else:
        iterable = []

    for full_key, value in iterable:
        function_key, state_key = split_state_key(str(full_key))
        fn = updated.get(function_key)
        if fn is None:
            continue
        fn.states[state_key] = value
    return updated


def split_state_key(full_key: str) -> tuple[str, str]:
    """Split an SV Server state key into function and state parts."""
    parts = full_key.split(".")
    if len(parts) >= 3 and parts[0].lower() in {"function", "functions"}:
        return parts[1], parts[2]
    if len(parts) >= 2:
        return parts[0], parts[1]
    return full_key, "state"


def _payload_items(payload: Any) -> list[Any]:
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        return []
    for key in ("functions", "components", "members", "items", "data", "result"):
        value = payload.get(key)
        if isinstance(value, list):
            return value
        if isinstance(value, dict):
            return list(value.values())
    if all(isinstance(value, dict) for value in payload.values()):
        return list(payload.values())
    return [payload]


def _extract_states(item: dict[str, Any]) -> dict[str, Any]:
    states = item.get("states")
    if isinstance(states, dict):
        return dict(states)
    state = item.get("state")
    if isinstance(state, dict):
        return dict(state)
    if state is not None:
        return {"state": state}
    return {}


def _extract_area(item: dict[str, Any]) -> str | None:
    area = item.get("area")
    if isinstance(area, dict):
        return _string_from(area, "name", "id", "label")
    if isinstance(area, str):
        return area
    return _string_from(item, "areaName", "area_name")


def _string_from(item: dict[str, Any], *keys: str) -> str | None:
    for key in keys:
        value = item.get(key)
        if value is not None:
            text = str(value).strip()
            if text:
                return text
    return None


def _first_state_value(states: dict[str, Any], needles: tuple[str, ...]) -> Any:
    for key, value in states.items():
        lowered = key.lower()
        if any(needle in lowered for needle in needles):
            return _state_value(value)
    return None


def _state_value(value: Any) -> Any:
    if isinstance(value, dict) and "value" in value:
        return value["value"]
    return value


def _contains_text(value: Any, needle: str) -> bool:
    if isinstance(value, str):
        return needle in value.lower()
    if isinstance(value, dict):
        return any(_contains_text(item, needle) for item in value.values())
    if isinstance(value, list):
        return any(_contains_text(item, needle) for item in value)
    return False


def _looks_like_brightness_key(key: str) -> bool:
    lowered = key.lower()
    return any(needle in lowered for needle in ("brightness", "dim", "level"))
