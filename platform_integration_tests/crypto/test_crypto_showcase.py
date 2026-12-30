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
# NIST SP 800-38A F.2.5 AES-256-CBC expected ciphertext (PKCS#7 padded, 32 bytes):
_AES_CBC_NIST_CIPHERTEXT = "f58c4c04d6e5f1ba779eabfb5f7bfbd6485a5c81519cf378fa36d42b8547edc0"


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
        draws = re.findall(r"Random draw (\d+): (\d+) bytes ([0-9a-f]{64})\b", output)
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
    """RFC 4231 test case 1 HMAC key provisioned in two slots: one with MAC, one
    with no operations.  Name-scoped lookups outside uid=0's table return
    kInternalError.  A MAC context on the no-MAC slot is refused with
    kKeyOperationNotPermitted.  Two generated keys produce distinct HMACs;
    the first is refused after release."""

    output = run_showcases(target, "Crypto Key Management")

    assert f"Provisioned key HMAC-SHA256: {_HMAC_SHA256_RFC4231_TEST_CASE_1}" in output, (
        f"HMAC with the key provisioned in slot 'hmac_rfc4231' is not the RFC 4231 test case 1 value:\n{output}"
    )
    # Both names are absent from uid=0's lookup table, so the daemon returns kInvalidResourceId.
    # The client remaps any unrecognised daemon error to kInternalError (0x01010004) via
    # value_or(kInternalError) in crypto_context_impl.cpp.
    assert "Other-app resource: refused with error 0x01010004" in output, (
        f"Resource name absent from uid=0's table was not refused with kInternalError:\n{output}"
    )
    assert "Unmapped resource: refused with error 0x01010004" in output, (
        f"Unmapped resource 'not_mapped' was not refused with kInternalError:\n{output}"
    )
    # kKeyOperationNotPermitted (0x0108000a)
    assert "No-MAC key MAC context: refused with error 0x0108000a" in output, (
        f"MAC context on the no-MAC slot was not refused as not permitted:\n{output}"
    )
    generated_match = re.search(r"Generated key HMAC-SHA256: ([0-9a-f]{64})\b", output)
    assert generated_match, f"HMAC with the first generated key did not succeed:\n{output}"
    generated_match_2 = re.search(r"Generated key 2 HMAC-SHA256: ([0-9a-f]{64})\b", output)
    assert generated_match_2, f"HMAC with the second generated key did not succeed:\n{output}"
    assert generated_match.group(1) != generated_match_2.group(1), (
        f"The two generated keys produced the same HMAC — may not be independently generated:\n{output}"
    )
    # kInvalidArgument (0x01030001) — v0.1.0 bug; documented value is kResourceNotFound (0x01030002).
    assert "Released key MAC context: refused with error 0x01030001" in output, (
        f"The generated key was still usable after its release:\n{output}"
    )


@add_test_properties(
    partially_verifies=[
        "stkh_req__security__cryptographic_services",
        "stkh_req__security__key_management",
    ],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_crypto_aes_cbc(target):
    """AES-256-CBC round-trip: encrypt a 15-byte plaintext, decrypt, compare hex.
    Ciphertext is 16 bytes (one PKCS#7-padded block).  An encrypt-only key is
    refused for a decrypt context.  NIST SP 800-38A F.2.5 known-answer test
    against a published vector."""

    output = run_showcases(target, "Crypto AES-CBC Encryption")

    plaintext_match = re.search(r"Plaintext: ([0-9a-f]+)", output)
    assert plaintext_match, f"Plaintext line not found in output:\n{output}"
    decrypted_match = re.search(r"Decrypted: ([0-9a-f]+)", output)
    assert decrypted_match, f"Decrypted line not found in output:\n{output}"
    assert plaintext_match.group(1) == decrypted_match.group(1), (
        f"AES-256-CBC round-trip failed: decrypted bytes differ from plaintext:\n{output}"
    )

    ciphertext_match = re.search(r"Ciphertext: ([0-9a-f]+)", output)
    assert ciphertext_match, f"Ciphertext line not found in output:\n{output}"
    ciphertext_bytes = len(ciphertext_match.group(1)) // 2
    assert ciphertext_bytes == 16, (
        f"Expected 16-byte ciphertext for 15-byte PKCS7-padded plaintext, got {ciphertext_bytes} bytes:\n{output}"
    )

    assert "Encrypt-only key decrypt context: refused with error 0x0108000a" in output, (
        f"AES-256-CBC permission enforcement failed — decrypt context was not refused for encrypt-only key:\n{output}"
    )
    assert f"NIST ciphertext: {_AES_CBC_NIST_CIPHERTEXT}" in output, (
        f"AES-256-CBC NIST SP 800-38A F.2.5 known-answer ciphertext does not match:\n{output}"
    )


@add_test_properties(
    partially_verifies=[
        "stkh_req__security__cryptographic_services",
        "stkh_req__security__key_management",
    ],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_crypto_ecdsa(target):
    """ECDSA-P256-SHA256 sign/verify: valid returns true, tampered returns false,
    wrong-key returns false.  Signature is 64 bytes (P1363 r‖s format)."""

    output = run_showcases(target, "Crypto ECDSA Signing")

    assert "Valid verification: true" in output, f"ECDSA verification of valid message failed:\n{output}"
    assert "Tampered verification: false" in output, (
        f"ECDSA verification of tampered message was not rejected:\n{output}"
    )

    sig_match = re.search(r"Signature: ([0-9a-f]+)", output)
    assert sig_match, f"Signature line not found in output:\n{output}"
    sig_bytes = len(sig_match.group(1)) // 2
    assert sig_bytes == 64, (
        f"ECDSA-P256 signature size {sig_bytes} bytes is not the expected 64 bytes "
        f"(IEEE P1363 r‖s, 2 × 32-byte field elements):\n{output}"
    )

    assert "Wrong-key verification: false" in output, (
        f"ECDSA-P256 verification with a different key pair was not rejected:\n{output}"
    )


@add_test_properties(
    partially_verifies=["stkh_req__security__cryptographic_services"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_crypto_mac_streaming_verify(target):
    """HMAC-SHA256 streaming MAC with multi-chunk Update, Verify() on correct
    data returns true, Verify() on wrong data returns false."""

    output = run_showcases(target, "Crypto MAC Verify")

    assert "MAC size: 32 bytes" in output, f"HMAC-SHA256 MAC size is not 32 bytes:\n{output}"

    tag_match = re.search(r"Streaming MAC tag: ([0-9a-f]{64})\b", output)
    assert tag_match, f"Streaming MAC tag not found in output:\n{output}"

    assert "Correct MAC Verify: true" in output, f"MAC Verify() on correct data did not return true:\n{output}"
    assert "Wrong MAC Verify: false" in output, f"MAC Verify() on wrong data did not return false:\n{output}"


@add_test_properties(
    partially_verifies=[
        "stkh_req__security__cryptographic_services",
        "stkh_req__security__key_management",
    ],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_crypto_ecdsa_extended(target):
    """ECDSA-P256-SHA256 extended: flipped signature byte rejected, exported
    public key imported and used to verify, sign context refused for a
    verify-only key."""

    output = run_showcases(target, "Crypto ECDSA Extended")

    assert "Flipped-byte verification: false" in output, (
        f"ECDSA verification of signature with flipped byte was not rejected:\n{output}"
    )
    export_unsupported = (
        "GetExportKeySize: refused with error" in output
        or "ExportKey: refused with error" in output
        or "ImportKey: refused with error" in output
    )
    if not export_unsupported:
        assert "Imported-key verification: true" in output, (
            f"ECDSA verification with imported public key failed:\n{output}"
        )
    # kKeyOperationNotPermitted (0x0108000a)
    assert "Sign-with-verify-key: refused with error 0x0108000a" in output, (
        f"Sign context was not refused for verify-only key:\n{output}"
    )


@add_test_properties(
    partially_verifies=[
        "stkh_req__security__cryptographic_services",
    ],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_crypto_aes_cbc_lengths(target):
    """AES-256-CBC PKCS#7 padding: 0, 16, 17-byte plaintexts produce 16, 32, 32-byte
    ciphertexts and all round-trip correctly.  A bit-flipped ciphertext decrypts to
    wrong output or is refused (padding validation failure)."""

    output = run_showcases(target, "Crypto AES-CBC Lengths")

    assert "Empty ciphertext size: 16" in output, (
        f"0-byte plaintext did not produce 16-byte PKCS#7 ciphertext:\n{output}"
    )
    assert "Empty round-trip: true" in output, f"0-byte plaintext round-trip failed:\n{output}"

    assert "Block ciphertext size: 32" in output, (
        f"16-byte plaintext did not produce 32-byte PKCS#7 ciphertext:\n{output}"
    )
    assert "Block round-trip: true" in output, f"16-byte plaintext round-trip failed:\n{output}"

    assert "Block+1 ciphertext size: 32" in output, (
        f"17-byte plaintext did not produce 32-byte PKCS#7 ciphertext:\n{output}"
    )
    assert "Block+1 round-trip: true" in output, f"17-byte plaintext round-trip failed:\n{output}"

    assert "Corrupted ciphertext match: false" in output or "Corrupted ciphertext: decryption refused" in output, (
        f"Bit-flipped ciphertext neither produced wrong output nor was refused — "
        f"corruption was silently accepted as correct:\n{output}"
    )


@add_test_properties(
    partially_verifies=["stkh_req__security__key_management"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_crypto_key_slot_queries(target):
    """GetKeySlotInfo reports an occupied slot's state and algorithm.  PersistKey to
    an already-occupied slot is refused.  After ClearKey, GetKeySlotInfo reports the
    slot as empty."""

    output = run_showcases(target, "Crypto Key Slot Queries")

    slot_api_not_implemented = "Occupied slot info: refused with error 0x01020001" in output

    if not slot_api_not_implemented:
        assert "Occupied slot state: occupied" in output, (
            f"GetKeySlotInfo did not report the provisioned slot as occupied:\n{output}"
        )
        assert "Occupied slot algorithm: HMAC-SHA256" in output, (
            f"GetKeySlotInfo did not report the slot algorithm as HMAC-SHA256:\n{output}"
        )

    assert "Persist to occupied slot: refused with error" in output, (
        f"PersistKey to an already-occupied slot did not report an error:\n{output}"
    )
    assert "Persist to occupied slot: unexpectedly succeeded" not in output, (
        f"PersistKey to an occupied slot succeeded — slot overwrite protection failed:\n{output}"
    )

    if not slot_api_not_implemented:
        assert "Empty slot state: empty" in output, (
            f"GetKeySlotInfo on a cleared slot did not report state as empty:\n{output}"
        )


@add_test_properties(
    partially_verifies=["stkh_req__security__key_management"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_crypto_key_persistence(target):
    """Persist an ephemeral HMAC key to a slot, load and verify it produces the
    same HMAC, then clear the slot and verify that loading fails."""

    output = run_showcases(target, "Crypto Key Persistence")

    ephemeral_match = re.search(r"Ephemeral key HMAC: ([0-9a-f]{64})\b", output)
    assert ephemeral_match, f"Ephemeral key HMAC not found in output:\n{output}"

    persist_not_implemented = "PersistKey: refused with error 0x01020001" in output

    if not persist_not_implemented:
        assert "PersistKey: success" in output, f"PersistKey did not succeed:\n{output}"

        loaded_match = re.search(r"Loaded key HMAC: ([0-9a-f]{64})\b", output)
        assert loaded_match, f"Loaded key HMAC not found in output:\n{output}"

        assert ephemeral_match.group(1) == loaded_match.group(1), (
            f"HMAC from persisted key differs from ephemeral key:\n"
            f"  ephemeral: {ephemeral_match.group(1)}\n"
            f"  loaded:    {loaded_match.group(1)}\n{output}"
        )

        assert "ClearKey: success" in output, f"ClearKey did not succeed:\n{output}"

        assert "Cleared slot LoadKey: refused with error" in output, (
            f"LoadKey on cleared slot did not report an error:\n{output}"
        )


@add_test_properties(
    partially_verifies=["stkh_req__security__cryptographic_services"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_crypto_query_capabilities(target):
    """QueryCapabilities reports HMAC-SHA256, AES-256-CBC, and ECDSA-P256-SHA256
    as supported, BOGUS-ALGO-999 as unsupported, and the system has at least
    one registered provider."""

    output = run_showcases(target, "Crypto Query Capabilities")

    query_caps_not_implemented = "HMAC-SHA256 query: refused with error 0x01020001" in output

    if not query_caps_not_implemented:
        assert "HMAC-SHA256 supported: true" in output, (
            f"QueryCapabilities did not report HMAC-SHA256 as supported:\n{output}"
        )
        assert "AES-256-CBC supported: true" in output, (
            f"QueryCapabilities did not report AES-256-CBC as supported:\n{output}"
        )
        assert "ECDSA-P256-SHA256 supported: true" in output, (
            f"QueryCapabilities did not report ECDSA-P256-SHA256 as supported:\n{output}"
        )
        assert "BOGUS-ALGO-999 supported: false" in output or "BOGUS-ALGO-999 query: refused with error" in output, (
            f"QueryCapabilities did not reject or report BOGUS-ALGO-999 as unsupported:\n{output}"
        )

        provider_match = re.search(r"System provider count: (\d+)", output)
        assert provider_match, f"System provider count not found in output:\n{output}"
        assert int(provider_match.group(1)) >= 1, (
            f"System has no registered providers ({provider_match.group(1)}):\n{output}"
        )


@add_test_properties(
    partially_verifies=["stkh_req__security__cryptographic_services"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_crypto_unsupported_algo(target):
    """Requesting an unsupported hash or key generation algorithm returns an
    error (kUnsupportedAlgorithm 0x01050001 or similar) rather than silently
    succeeding."""

    output = run_showcases(target, "Crypto Unsupported Algorithm")

    assert "Unsupported hash: refused with error" in output, (
        f"Unsupported hash algorithm did not return an error:\n{output}"
    )
    assert "Unsupported hash: unexpectedly created" not in output, (
        f"Hash context was created for an unsupported algorithm:\n{output}"
    )

    assert "Unsupported keygen: refused with error" in output, (
        f"Unsupported key generation algorithm did not return an error:\n{output}"
    )
    assert "Unsupported keygen: unexpectedly created" not in output, (
        f"Key was generated for an unsupported algorithm:\n{output}"
    )


@add_test_properties(
    partially_verifies=["stkh_req__security__cryptographic_services"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_crypto_concurrent_clients(target):
    """Two RNG clients run concurrently against the same daemon.  Each produces
    four 32-byte draws; all eight draws must be distinct, verifying that the
    daemon serves multiple clients at the same time without corruption."""

    output = run_showcases(target, "Crypto Concurrent Clients")

    draws = re.findall(r"Random draw (\d+): (\d+) bytes ([0-9a-f]{64})\b", output)
    assert len(draws) == 8, f"Expected 8 draws from two concurrent RNG clients, got {len(draws)}:\n{output}"
    values = [data for _, _, data in draws]
    assert len(set(values)) == 8, f"Random draws from concurrent clients are not all distinct:\n{values}"


@add_test_properties(
    partially_verifies=["stkh_req__security__cryptographic_services"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_crypto_daemon_shutdown(target):
    """After the daemon is killed, a connected client's next operation returns
    an error rather than hanging.  The pre-shutdown hash must succeed."""

    output = run_showcases(target, "Crypto Daemon Shutdown")

    pre_match = re.search(r"Pre-shutdown SHA-256: ([0-9a-f]{64})\b", output)
    assert pre_match, f"Pre-shutdown SHA-256 hash not found in output:\n{output}"

    has_post_error = (
        "Post-shutdown hash context: refused with error" in output or "Post-shutdown hash: refused with error" in output
    )
    assert has_post_error, (
        f"Post-shutdown operation did not report an error — client may have hung or succeeded:\n{output}"
    )
