# Shared response helper provenance

replay_contract.py is an unmodified test-only copy from
https://github.com/FlyzDev/fixturekit/blob/7a48e9b0f2da3c536d13af4b94f336fffa206e70/examples/replay/replay_contract.py
(Apache-2.0; see LICENSE in FixtureKit). SHA-256:

    08ef7c58e90b6819b9c5ebb0c5dac98f22ddd36fce20ff719b0dd85cfa36c0aa

Keep this copy byte-identical until a reviewed update to a new exact
revision. No checkout or network fetch is needed at test execution.
It is not imported by the Home Assistant runtime. Synthetic fault frames
are intentionally not projected; successful frames use explicit policies
and audit the final response body. This is not a privacy guarantee.

The offline provenance regression checks the pinned SHA-256 on every
replay test run. An intentional source update requires a reviewed new
revision and matching digest; do not change the digest to silence drift.
