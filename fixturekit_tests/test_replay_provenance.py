"""Offline integrity check for the reviewed FixtureKit test helper."""
import hashlib
from pathlib import Path
import unittest

EXPECTED = "08ef7c58e90b6819b9c5ebb0c5dac98f22ddd36fce20ff719b0dd85cfa36c0aa"


class ReplayProvenanceTests(unittest.TestCase):
    def test_exact_reviewed_helper(self):
        source = Path(__file__).with_name("replay_contract.py")
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), EXPECTED,
                         "Replay helper differs from the reviewed revision")
