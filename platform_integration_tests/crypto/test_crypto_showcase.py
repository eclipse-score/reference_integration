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
"""Platform integration tests for the crypto showcases."""

import re

from attribute_plugin import add_test_properties
from showcase_runner import run_showcases

_SHA256_HELLO_WORLD = "dffd6021bb2bd5b0af676290809ec3a53191dd81c7f70a4b28688a362182986f"
_SHA256_REUSE = "8f585fe7ca7042a029007ca4236b2a7ae5b7c1c34f3cb11da03ad121e80222c0"
_HMAC_SHA256_RFC4231_TEST_CASE_1 = "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7"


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


@add_test_properties(
    partially_verifies=["stkh_req__security__cryptographic_services"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_crypto_daemon_connectivity_error(target):
    """When crypto_daemon is absent, crypto_no_daemon_client connects with a
    2-second timeout and prints the connection failure error code and elapsed
    time, verifying that IPC connection failures are propagated within the
    configured timeout rather than hanging."""

    output = run_showcases(target, "Crypto Hashing No Daemon")

    # kConnectionFailed (0x01010003): IPC timed out after the configured 2-second timeout.
    assert "Error: Failed to create crypto stack: 0x01010003" in output, (
        f"crypto_no_daemon_client did not report kConnectionFailed when daemon is absent:\n{output}"
    )
    elapsed_match = re.search(r"Elapsed: (\d+) ms", output)
    assert elapsed_match, f"crypto_no_daemon_client did not print elapsed time:\n{output}"
    assert int(elapsed_match.group(1)) < 5000, (
        f"crypto_no_daemon_client took more than 5 s to time out: {elapsed_match.group(1)} ms\n{output}"
    )


@add_test_properties(
    partially_verifies=["stkh_req__security__cryptographic_services"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_crypto_sequential_hashing(target):
    """Two sequential hashing_example invocations against the same daemon
    produce identical output, verifying that the daemon keeps serving a
    second client after the first disconnects."""

    output = run_showcases(target, "Crypto Sequential Hashing")

    for expected in (
        f"Streaming SHA-256: {_SHA256_HELLO_WORLD}",
        f"SingleShot SHA-256: {_SHA256_HELLO_WORLD}",
        "OK: Streaming and single-shot digests match",
        f"Reused-ctx SHA-256: {_SHA256_REUSE}",
        "OK: Reset mid-stream + re-hash matches",
        "Digest size: 32 bytes",
    ):
        assert output.count(expected) == 2, (
            f"Expected '{expected}' exactly twice (once per run), got {output.count(expected)}:\n{output}"
        )


@add_test_properties(
    partially_verifies=["stkh_req__security__secure_random"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_crypto_random_generation(target):
    """The showcase is run twice to exercise two independent daemon starts.
    Each daemon start produces four 32-byte draws from the CTR-DRBG.  Every
    draw must be fully filled (64 hex chars) and no draw may repeat, neither
    within one run nor across the two independent daemon invocations."""

    all_values: list[str] = []
    for run in range(2):
        output = run_showcases(target, "Crypto Random Generation")
        draws = re.findall(r"^Random draw (\d+): (\d+) bytes ([0-9a-f]{64})\s*$", output, re.MULTILINE)
        assert [int(idx) for idx, _, _ in draws] == [0, 1, 2, 3], (
            f"Run {run}: expected draws 0-3 from one client:\n{output}"
        )
        for idx, size, data in draws:
            assert int(size) == 32, f"Run {run} draw {idx}: reported {size} bytes instead of 32:\n{output}"
            all_values.append(data)

    assert len(set(all_values)) == len(all_values), (
        f"Random draws repeat across two independent daemon starts:\n{all_values}"
    )
    # Stuck byte: each of the 32 positions must vary across all 8 draws.
    byte_columns = [[int(val[i * 2 : (i + 1) * 2], 16) for val in all_values] for i in range(32)]
    stuck = [i for i, col in enumerate(byte_columns) if len(set(col)) == 1]
    assert not stuck, (
        f"Byte positions {stuck} are identical across all 8 draws (partial fill or stuck byte):\n{all_values}"
    )


@add_test_properties(
    partially_verifies=["stkh_req__security__key_management"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_crypto_key_management(target):
    """The crypto daemon is deployed with two key slots over the RFC 4231 test
    case 1 HMAC key: one granting MAC and one granting no operations.  A client
    resolves the MAC slot by its application resource name and gets the test
    case's HMAC.  Resources mapped for a different uid and with no mapping at
    all are both refused.  A MAC context on the no-MAC slot is refused.  Two
    independently generated keys each produce a valid HMAC and their tags
    differ.  A key is refused after release."""

    output = run_showcases(target, "Crypto Key Management")

    assert f"Provisioned key HMAC-SHA256: {_HMAC_SHA256_RFC4231_TEST_CASE_1}" in output, (
        f"HMAC with the key provisioned in slot 'hmac_rfc4231' is not the RFC 4231 test case 1 value:\n{output}"
    )
    # Uid policy: uid=1000 mapping refused from uid=0; 'not_mapped' has no mapping.
    assert re.search(r"Other-app resource: refused with error 0x[0-9a-f]{8}", output), (
        f"Resource mapped for uid=1000 was not refused when called from uid=0:\n{output}"
    )
    assert re.search(r"Unmapped resource: refused with error 0x[0-9a-f]{8}", output), (
        f"Unmapped resource 'not_mapped' was not refused:\n{output}"
    )
    # kKeyOperationNotPermitted (0x0108000a)
    assert "No-MAC key MAC context: refused with error 0x0108000a" in output, (
        f"MAC context on the no-MAC slot was not refused as not permitted:\n{output}"
    )
    generated_match = re.search(r"^Generated key HMAC-SHA256: ([0-9a-f]{64})\s*$", output, re.MULTILINE)
    assert generated_match, f"HMAC with the first generated key did not succeed:\n{output}"
    generated_match_2 = re.search(r"^Generated key 2 HMAC-SHA256: ([0-9a-f]{64})\s*$", output, re.MULTILINE)
    assert generated_match_2, f"HMAC with the second generated key did not succeed:\n{output}"
    assert generated_match.group(1) != generated_match_2.group(1), (
        f"The two generated keys produced the same HMAC — may not be independently generated:\n{output}"
    )
    # kInvalidArgument (0x01030001) — v0.1.0 bug; documented value is kResourceNotFound (0x01030002).
    assert "Released key MAC context: refused with error 0x01030001" in output, (
        f"The generated key was still usable after its release:\n{output}"
    )
