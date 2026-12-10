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
"""Platform integration test for the crypto showcase."""

from attribute_plugin import add_test_properties
from showcase_runner import run_showcases

_SHA256_HELLO_WORLD = "dffd6021bb2bd5b0af676290809ec3a53191dd81c7f70a4b28688a362182986f"
_SHA256_REUSE = "8f585fe7ca7042a029007ca4236b2a7ae5b7c1c34f3cb11da03ad121e80222c0"


@add_test_properties(
    partially_verifies=["stkh_req__security__cryptographic_services"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_crypto_showcase(target):
    """The crypto showcase starts the crypto daemon with a minimal config and
    runs the hashing example, demonstrating the platform's crypto service
    with end-to-end SHA-256 hashing via the IPC-based API."""

    output = run_showcases(target, "Crypto Hashing Demo")

    assert f"Streaming SHA-256: {_SHA256_HELLO_WORLD}" in output, (
        f"Streaming SHA-256 digest of 'Hello, World!' is wrong:\n{output}"
    )
    assert f"SingleShot SHA-256: {_SHA256_HELLO_WORLD}" in output, (
        f"Single-shot SHA-256 digest of 'Hello, World!' is wrong:\n{output}"
    )
    assert "OK: Streaming and single-shot digests match" in output, (
        f"Streaming and single-shot SHA-256 digests do not match:\n{output}"
    )
    assert f"Reused-ctx SHA-256: {_SHA256_REUSE}" in output, (
        f"SHA-256 of 'Context reuse is efficient!' after context reset is wrong:\n{output}"
    )
    assert "OK: Reset mid-stream + re-hash matches" in output, (
        f"Context reset and re-hash SHA-256 digests do not match:\n{output}"
    )
    assert "Digest size: 32 bytes" in output, f"Digest size is not 32 bytes — SHA-256 may not be configured:\n{output}"
