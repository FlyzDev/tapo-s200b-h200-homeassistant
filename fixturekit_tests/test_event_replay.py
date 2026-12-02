"""Replay reviewed synthetic response sequences through the real event client.

The HTTP session and HA bus are test doubles; no cloud traffic is performed.
"""
import copy
import json
from collections import deque
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock

from replay_contract import reviewed_json_frame, fault_frame
from test_fixturekit_lifecycle import namespace, runtime
from test_auth_lifecycle import cloud

ROOT = Path(__file__).resolve().parents[1]


class Response:
    def __init__(self, status, body):
        self.status = status
        self.body = body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False

    async def text(self):
        return self.body


class ReplaySession:
    """Strict, ordered response double; no fallback transport."""
    def __init__(self, frames):
        self.frames = deque(frames)

    def get(self, url, *, params, headers, ssl, timeout):
        if not self.frames:
            raise AssertionError("Unexpected extra replay request")
        expected_url, status, body = self.frames[0]
        if url != expected_url or params != {
            "fetchSize": 50, "order": "DESC", "fetchType": "normal"
        }:
            raise AssertionError("Unexpected replay request")
        self.frames.popleft()
        return Response(status, body)


class EventReplayTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.policy = json.loads((ROOT / "tests/fixture_sources/mixed-events-policy.json").read_text())
        self.policy["items"]["fields"]["timestamp"] = {
            "type": "integer", "min": 1, "max": 10000
        }
        self.button = {"thingName": "TEST_A", "model": "S200B"}
        self.url = "https://example.invalid/v1/things/TEST_A/events"
        self.hass = SimpleNamespace(bus=SimpleNamespace(async_fire=MagicMock()))
        self.rt = runtime()
        namespace["_queue_click"].reset_mock()

    def frame(self, events):
        frame = reviewed_json_frame(events, self.policy, profile="events", envelope="events")
        return (self.url, frame.status, frame.body)

    def fault(self, kind):
        frame = fault_frame(kind)
        return (self.url, frame.status, frame.body)

    def client(self, frames):
        session = ReplaySession(frames)
        client = cloud.TapoCloudClient(
            session, "", "", token="TEST", terminal_uuid="TEST",
            app_server_url="https://example.invalid", ssl_context=object(),
        )
        return client, session

    async def poll(self, client):
        events = await client.thing_events(self.button)
        await namespace["_process_button_events"](
            self.hass, self.rt, "TEST_A", self.button, events)

    async def test_history_error_recovery_and_duplicate_replay(self):
        old = {"logId": 100, "timestamp": 10, "name": "singleClick"}
        fresh = {"logId": 7, "timestamp": 20, "name": "rotation",
                 "params": {"rotate_deg": 15}}
        click = {"logId": 8, "timestamp": 30, "name": "doubleClick"}
        client, session = self.client([
            self.frame([old]),
            self.fault("unavailable"),
            self.frame([click, fresh, copy.deepcopy(fresh), old]),
            self.frame([click, fresh, old]),
        ])
        await self.poll(client)
        self.hass.bus.async_fire.assert_not_called()
        with self.assertRaisesRegex(cloud.TapoCloudError, "^Thing events HTTP 503$"):
            await self.poll(client)
        self.hass.bus.async_fire.assert_not_called()
        await self.poll(client)
        await self.poll(client)
        raw = [c.args[1]["log_id"] for c in self.hass.bus.async_fire.call_args_list
               if c.args[0] == "tapo_s200b_event"]
        rotations = [c.args[1]["degrees"] for c in self.hass.bus.async_fire.call_args_list
                     if c.args[0] == "tapo_s200b_rotated"]
        self.assertEqual(raw, [7, 8])
        self.assertEqual(rotations, [15])
        namespace["_queue_click"].assert_called_once()
        self.assertFalse(session.frames)

    async def test_unauthorized_and_malformed_responses_do_not_emit(self):
        client, session = self.client([
            self.fault("unauthorized"),
            self.fault("malformed-json"),
            self.frame([]),
        ])
        with self.assertRaises(cloud.TapoTokenExpired):
            await self.poll(client)
        with self.assertRaisesRegex(cloud.TapoCloudError, "^Invalid Thing event response$"):
            await self.poll(client)
        self.assertFalse(self.rt["seeded"])
        self.hass.bus.async_fire.assert_not_called()
        await self.poll(client)
        self.assertEqual(self.rt["seeded"], {"TEST_A"})
        self.assertFalse(session.frames)

    async def test_unmatched_request_is_not_consumed(self):
        client, session = self.client([self.frame([])])
        with self.assertRaisesRegex(AssertionError, "^Unexpected replay request$"):
            await client.thing_events(self.button, fetch_size=1)
        self.assertEqual(len(session.frames), 1)
        await self.poll(client)
        with self.assertRaisesRegex(AssertionError, "^Unexpected extra replay request$"):
            await self.poll(client)
        self.hass.bus.async_fire.assert_not_called()
