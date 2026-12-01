"""Reproducible synthetic event fixtures; no cloud requests."""
import importlib.util
import json
from pathlib import Path
import unittest

from iot_fixturekit import build_fixture, FixtureError
from iot_fixturekit.audit import audit_json

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "fixture_event_parser",
    ROOT / "custom_components/tapo_s200b_cloud/event_parser.py",
)
parser = importlib.util.module_from_spec(spec)
spec.loader.exec_module(parser)


class FixtureKitEventTests(unittest.TestCase):
    def setUp(self):
        sources = ROOT / "tests/fixture_sources"
        self.raw = json.loads((sources / "mixed-events.json").read_text())
        self.policy = json.loads((sources / "mixed-events-policy.json").read_text())
        self.fixture = json.loads((ROOT / "tests/fixtures/mixed-events.json").read_text())

    def test_reproducible_audited_projection(self):
        generated = build_fixture(self.raw, self.policy, profile="events")
        self.assertEqual(generated, self.fixture)
        self.assertEqual(audit_json(generated), [])
        self.assertNotIn("note", generated["data"][2]["params"])

    def test_parser_contract(self):
        button = {"thingName": "REDACTED_THING_ID", "model": "S200B"}
        events = [parser.normalize_event(item, button) for item in self.fixture["data"]]
        self.assertEqual([item["action"] for item in events],
                         ["single_click", "double_click", "rotate_clockwise",
                          "rotate_anti_clockwise", "unknown"])
        self.assertEqual([item["log_id"] for item in events], [101, 102, 103, 104, 105])
        self.assertEqual([events[2]["degrees"], events[3]["degrees"]], [15, -30])
        self.assertEqual(events[4]["native_name"], "futureEvent")
        self.assertEqual(events[1]["params"], {})

    def test_present_invalid_optional_value_rejected(self):
        self.raw[2]["params"]["rotate_deg"] = "15"
        with self.assertRaises(FixtureError):
            build_fixture(self.raw, self.policy, profile="events")
