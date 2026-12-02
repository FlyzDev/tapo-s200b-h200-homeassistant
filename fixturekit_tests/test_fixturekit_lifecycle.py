"""Offline lifecycle regression using FixtureKit-reviewed event batches."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace
import sys
from unittest import IsolatedAsyncioTestCase
from unittest.mock import MagicMock

from iot_fixturekit import build_fixture
from iot_fixturekit.audit import audit_json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from test_event_lifecycle import namespace, runtime


class ProjectedLifecycleTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.raw = json.loads((ROOT / "tests/fixture_sources/mixed-events.json").read_text())
        self.policy = json.loads((ROOT / "tests/fixture_sources/mixed-events-policy.json").read_text())
        self.policy["items"]["fields"]["timestamp"] = {"type": "integer", "min": 1, "max": 10000}
        for index, event in enumerate(self.raw, 1):
            event["timestamp"] = index * 10
        self.hass = SimpleNamespace(bus=SimpleNamespace(async_fire=MagicMock()))
        self.rt = runtime()
        self.button = {"thingName": "TEST_A", "model": "S200B"}
        namespace["_queue_click"].reset_mock()

    def project(self, events):
        fixture = build_fixture(events, self.policy, profile="events")
        self.assertEqual(audit_json(fixture), [])
        return fixture["data"]

    async def poll(self, events):
        await namespace["_process_button_events"](
            self.hass, self.rt, "TEST_A", self.button, self.project(events))

    async def test_duplicate_fresh_events_in_same_poll(self):
        await self.poll([self.raw[0]])
        self.hass.bus.async_fire.assert_not_called()
        await self.poll([self.raw[2], self.raw[1], copy.deepcopy(self.raw[1]),
                         self.raw[0], copy.deepcopy(self.raw[2])])
        raw = [call.args[1]["log_id"] for call in self.hass.bus.async_fire.call_args_list
               if call.args[0] == "tapo_s200b_event"]
        rotated = [call.args[1]["degrees"] for call in self.hass.bus.async_fire.call_args_list
                   if call.args[0] == "tapo_s200b_rotated"]
        self.assertEqual(raw, [102, 103])
        self.assertEqual(rotated, [15])
        namespace["_queue_click"].assert_called_once()
        await self.poll([self.raw[2], self.raw[1]])
        self.assertEqual(self.hass.bus.async_fire.call_count, 3)

    async def test_reused_id_with_new_timestamp_is_distinct(self):
        await self.poll([self.raw[0]])
        event = copy.deepcopy(self.raw[0])
        event["timestamp"] += 100
        await self.poll([event, self.raw[0]])
        self.assertEqual(self.hass.bus.async_fire.call_count, 1)
        namespace["_queue_click"].assert_called_once()
