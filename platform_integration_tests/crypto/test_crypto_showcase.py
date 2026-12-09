# *******************************************************************************
# Copyright (c) 2026 Contributors to the Eclipse Foundation
#
# See the NOTICE file(s) distributed with this work for additional
# information regarding copyright ownership.
#
# This program and the accompanying materials are made available under the
# terms of the Apache License Version 2.0 which is available at
# https://www.apache.org/licenses/LICENSE-2.0
#
# SPDX-License-Identifier: Apache-2.0
# *******************************************************************************
"""Platform integration test for the crypto showcase.

See ``test_communication_showcase`` for background on these platform
integration tests. All such tests in this package are combined into a single
suite by the ``pit`` target in this package's ``BUILD`` file.
"""

from attribute_plugin import add_test_properties
from showcase_runner import run_showcases

# Expected SHA-256 hex digests for the fixed inputs in hashing_example.cpp (v0.1.0).
# Source: score_crypto @ v0.1.0 — examples/hashing_example.cpp
#   Streaming and single-shot both hash "Hello, " + "World!" == "Hello, World!".
#   The reused-context run hashes "Context reuse is efficient!" after Reset().
# Output labels (e.g. "Streaming SHA-256:", "SingleShot SHA-256:", "Reused-ctx SHA-256:",
# "OK: Streaming and single-shot digests match", "OK: Reset mid-stream + re-hash matches",
# "Digest size: 32 bytes") must be kept in sync with hashing_example.cpp when score_crypto
# is bumped to a new version.
_SHA256_HELLO_WORLD = "dffd6021bb2bd5b0af676290809ec3a53191dd81c7f70a4b28688a362182986f"
_SHA256_REUSE = "8f585fe7ca7042a029007ca4236b2a7ae5b7c1c34f3cb11da03ad121e80222c0"


@add_test_properties(
    partially_verifies=["stkh_req__dependability__security_features"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_crypto_showcase(target):
    """The crypto showcase starts the crypto daemon with a minimal config and
    runs the hashing example, demonstrating the platform's crypto service
    with end-to-end SHA-256 hashing via the IPC-based API."""

    output = run_showcases(target, "Crypto Hashing Demo")

    # Both streaming and single-shot must produce the correct SHA-256 of "Hello, World!".
    assert f"Streaming SHA-256: {_SHA256_HELLO_WORLD}" in output, (
        f"streaming SHA-256 digest value wrong or missing:\n{output}"
    )
    assert f"SingleShot SHA-256: {_SHA256_HELLO_WORLD}" in output, (
        f"single-shot SHA-256 digest value wrong or missing:\n{output}"
    )
    assert "OK: Streaming and single-shot digests match" in output, (
        f"streaming/single-shot match confirmation not found:\n{output}"
    )

    # Context reset must produce the correct SHA-256 of "Context reuse is efficient!".
    assert f"Reused-ctx SHA-256: {_SHA256_REUSE}" in output, (
        f"reused-context SHA-256 digest value wrong or missing:\n{output}"
    )
    assert "OK: Reset mid-stream + re-hash matches" in output, (
        f"context reset and re-hash confirmation not found:\n{output}"
    )

    # Digest size must be 32 bytes (SHA-256 produces 256 bits).
    assert "Digest size: 32 bytes" in output, (
        f"digest size assertion not found — SHA-256 may not be configured:\n{output}"
    )
