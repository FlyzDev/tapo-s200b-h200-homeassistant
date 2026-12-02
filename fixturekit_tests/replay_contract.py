"""Source-only helpers for reviewed synthetic response replay.

No transport, recording, credentials, file I/O or network access.
"""
from dataclasses import dataclass
import json

from iot_fixturekit import FixtureError, build_fixture
from iot_fixturekit.audit import audit_json


@dataclass(frozen=True)
class ResponseFrame:
    status: int
    body: str


def reviewed_json_frame(raw, policy, *, profile, envelope=None):
    """Project and audit a successful synthetic response, then serialize it."""
    if envelope not in (None, "events"):
        raise FixtureError("unsupported replay envelope")
    fixture = build_fixture(raw, policy, profile=profile)
    data = fixture["data"]
    if envelope == "events":
        if not isinstance(data, list):
            raise FixtureError("invalid event replay data")
        data = {"events": data}
    if audit_json(fixture) or audit_json(data):
        raise FixtureError("replay audit findings")
    return ResponseFrame(200, json.dumps(data, sort_keys=True,
                                        separators=(",", ":"), allow_nan=False))


def fault_frame(kind):
    """Fixed synthetic failures; never copy raw error bodies."""
    if kind == "unauthorized":
        return ResponseFrame(401, "{}")
    if kind == "unavailable":
        return ResponseFrame(503, "{}")
    if kind == "malformed-json":
        return ResponseFrame(200, "{")
    raise FixtureError("unsupported replay fault")
