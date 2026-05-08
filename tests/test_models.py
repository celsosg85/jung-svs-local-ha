"""Tests for SV Server payload normalization."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
import unittest

_MODELS_PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "jung_svs_local"
    / "models.py"
)
_SPEC = spec_from_file_location("jung_svs_local_models", _MODELS_PATH)
assert _SPEC is not None
assert _SPEC.loader is not None
models = module_from_spec(_SPEC)
sys.modules["jung_svs_local_models"] = models
_SPEC.loader.exec_module(models)

merge_state_payload = models.merge_state_payload
normalize_functions = models.normalize_functions


class ModelTests(unittest.TestCase):
    """Tests for model helpers."""

    def test_normalize_light_function(self) -> None:
        payload = {
            "functions": [
                {
                    "name": "LIGHT_MAIN",
                    "label": "Main light",
                    "type": "dimmer",
                    "states": {"switch": "on", "brightness": 50},
                }
            ]
        }

        functions = normalize_functions(payload)

        fn = functions["LIGHT_MAIN"]
        self.assertEqual(fn.name, "Main light")
        self.assertTrue(fn.is_light_like)
        self.assertIs(fn.is_on, True)
        self.assertEqual(fn.brightness, 128)

    def test_merge_state_payload(self) -> None:
        functions = normalize_functions(
            [{"name": "LIGHT_MAIN", "type": "dimmer", "states": {"switch": "off"}}]
        )

        merged = merge_state_payload(
            functions,
            {"states": {"LIGHT_MAIN.switch": "on", "LIGHT_MAIN.brightness": 100}},
        )

        self.assertIs(merged["LIGHT_MAIN"].is_on, True)
        self.assertEqual(merged["LIGHT_MAIN"].brightness, 255)

    def test_detect_venetian_slat_cover(self) -> None:
        functions = normalize_functions(
            [
                {
                    "name": "ESTOR_IZQUIERDA",
                    "label": "Estor izquierda",
                    "type": "ft_junghome_rollershutter",
                    "states": {
                        "position": {"value": 100, "typeId": "ApiRollershutterState"},
                        "bladeangle": {"value": 100, "typeId": "ApiDimmerState"},
                    },
                    "config": {
                        "header": {
                            "elements": [
                                {
                                    "mapping": {
                                        "mappings": [
                                            {"key": 0, "icon": "blinds_slats_001_0"}
                                        ]
                                    }
                                }
                            ]
                        }
                    },
                }
            ]
        )

        fn = functions["ESTOR_IZQUIERDA"]
        self.assertTrue(fn.is_cover_like)
        self.assertTrue(fn.is_venetian_like)

    def test_venetian_state_values_are_normalized(self) -> None:
        functions = normalize_functions(
            [
                {
                    "name": "VENETIAN_LEFT_LIVING_ROOM",
                    "label": "Venetian left living room",
                    "states": {
                        "position": {"value": 96, "typeId": "ApiRollershutterState"},
                        "bladeangle": {"value": 58, "typeId": "ApiDimmerState"},
                    },
                    "config": "blinds_slats",
                }
            ]
        )

        fn = functions["VENETIAN_LEFT_LIVING_ROOM"]
        self.assertTrue(fn.is_venetian_like)
        self.assertEqual(fn.state_value("position"), 96)
        self.assertEqual(fn.cover_position, 4)
        self.assertEqual(fn.cover_tilt_position, 58)

    def test_rocker_switch_named_persiana_is_not_cover(self) -> None:
        functions = normalize_functions(
            [
                {
                    "name": "PULS_PERSIANA_RAKUTEN_B",
                    "label": "Puls persiana Rakuten B",
                    "type": "ft_junghome_rockerswitch",
                    "states": {},
                }
            ]
        )

        self.assertFalse(functions["PULS_PERSIANA_RAKUTEN_B"].is_cover_like)
