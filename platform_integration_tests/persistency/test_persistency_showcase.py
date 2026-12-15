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
"""Platform integration test for the persistency (KVS) standalone showcase."""

import json

from attribute_plugin import add_test_properties
from showcase_runner import run_showcases

_KVS_FILE = "/data/kvs_0_0.json"
_EXPECTED_KEYS = {"i8", "u8", "i16", "u16", "f32", "number", "bool", "string", "null", "array", "object"}


@add_test_properties(
    partially_verifies=["stkh_req__storage__data_persistency"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_persistency_kvs_showcase(target):
    """Verifies that the KVS showcase writes eleven typed key-value pairs to disk
    and that a second KVS process can reload them — exercising hash validation."""
    output = run_showcases(target, "Persistency KVS Example")
    assert "Done!" in output, f"createtestdata did not complete:\n{output}"

    exit_code, out = target.execute(f"cat {_KVS_FILE}")
    assert exit_code == 0, f"KVS data file not found at {_KVS_FILE}"
    root = json.loads(out.decode(errors="replace"))
    data = root.get("v", {})
    assert set(data) == _EXPECTED_KEYS, f"Unexpected keys in KVS data file: {set(data)}"
    assert data.get("number", {}).get("t") == "f64", f"'number' has wrong type tag: {data.get('number')}"
    assert data.get("number", {}).get("v") == 123.0, f"'number' has wrong value: {data.get('number')}"

    exit_code, out = target.execute("/showcases/bin/kvs_tool -d /data -o getkey -k number")
    out = out.decode(errors="replace")
    assert exit_code == 0, f"kvs_tool getkey failed:\n{out}"
    assert "Key 'number' exists!" in out, f"getkey did not confirm key presence:\n{out}"


_SHOWCASE_DIR = "/data/kvs_showcase"


def _read_kvs(target, path: str) -> dict:
    """Return the key -> {"t", "v"} map of a KVS JSON file on the target."""
    exit_code, out = target.execute(f"cat {path}")
    assert exit_code == 0, f"KVS file not found at {path}"
    return json.loads(out.decode(errors="replace")).get("v", {})


@add_test_properties(
    partially_verifies=[
        "feat_req__persistency__store_data",
        "feat_req__persistency__load_data",
        "feat_req__persistency__support_datatype_value",
    ],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_persistency_store_and_load_showcase(target):
    """Each kvs_tool call is a new process, so every getkey reloads the values stored by earlier calls."""
    output = run_showcases(target, "Persistency KVS Store and Load")
    assert "Persistency store and load: PASSED" in output, output
    assert "Key 'speed' exists!" in output, output
    assert "Key 'mode' exists!" in output, output

    data = _read_kvs(target, f"{_SHOWCASE_DIR}/store_load/kvs_0_0.json")
    assert set(data) == {"speed", "enabled"}, f"Unexpected keys after removekey: {set(data)}"
    assert data["speed"] == {"t": "f64", "v": 42.0}, data
    assert data["enabled"] == {"t": "bool", "v": True}, data


@add_test_properties(
    partially_verifies=[
        "feat_req__persistency__snapshot_create",
        "feat_req__persistency__snapshot_restore",
    ],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_persistency_snapshots_showcase(target):
    """Four stores of 1..4 leave snapshots 4/3/2; restoring snapshot 2 makes counter 2 current."""
    output = run_showcases(target, "Persistency KVS Snapshots")
    assert "Persistency snapshots: PASSED" in output, output
    assert "Snapshots Maximum Count: 3" in output, output
    assert "Snapshot Count: 3" in output, output
    assert "Key Value: F64(2.0)" in output, f"Restored value was not read back:\n{output}"

    data = _read_kvs(target, f"{_SHOWCASE_DIR}/snapshots/kvs_0_0.json")
    assert data.get("counter") == {"t": "f64", "v": 2.0}, f"Snapshot 2 was not restored: {data}"


@add_test_properties(
    partially_verifies=[
        "feat_req__persistency__default_values",
        "feat_req__persistency__default_value_file",
        "feat_req__persistency__default_value_get",
        "feat_req__persistency__reset_to_default",
    ],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_persistency_default_values_showcase(target):
    """volume comes from the defaults file, is overridden, and is the default again after reset."""
    output = run_showcases(target, "Persistency KVS Default Values")
    assert "Persistency default values: PASSED" in output, output
    # Unset volume before the override, after reset, and the never-set language all read as defaults.
    assert output.count("Key is default value!") == 3, output
    assert "Key 'volume' exists!" in output, f"Override of volume was not stored:\n{output}"
    assert "Key Value: F64(7.0)" in output, f"Override value was not read back:\n{output}"

    shipped = _read_kvs(target, "/showcases/data/persistency/etc/kvs_0_default.json")
    assert output.count(f"Default Value: I32({shipped['volume']['v']})") == 3, output
    data = _read_kvs(target, f"{_SHOWCASE_DIR}/defaults/kvs_0_0.json")
    assert "volume" not in data, f"reset left a stored volume: {data}"
    defaults = _read_kvs(target, f"{_SHOWCASE_DIR}/defaults/kvs_0_default.json")
    assert defaults == shipped, f"reset modified the defaults file: {defaults}"


@add_test_properties(
    partially_verifies=["feat_req__persistency__integrity_check"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_persistency_integrity_check_showcase(target):
    """A KVS file changed after its hash was written is rejected when the KVS is opened again."""
    output = run_showcases(target, "Persistency KVS Integrity Check")
    assert "Persistency integrity check: PASSED" in output, output
    assert "ValidationFailed" in output, f"Modified file was not rejected by the hash check:\n{output}"

    exit_code, out = target.execute(f"/showcases/bin/kvs_tool -d {_SHOWCASE_DIR}/integrity -o getkey -k speed")
    assert exit_code != 0, f"kvs_tool opened the modified KVS file:\n{out.decode(errors='replace')}"


@add_test_properties(
    partially_verifies=["feat_req__persistency__multiple_kvs", "feat_req__persistency__multiple_app"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_persistency_multiple_apps_showcase(target):
    """Two concurrent processes write instances 0 and 1; each relaunch reloads only its own counter."""
    output = run_showcases(target, "Persistency KVS Multiple Apps")
    assert "Persistency multiple apps: PASSED" in output, output
    assert "[kvs_counter instance=0] loaded counter=5" in output, output
    assert "[kvs_counter instance=1] loaded counter=3" in output, output
    assert _read_kvs(target, f"{_SHOWCASE_DIR}/multi_app/kvs_0_0.json")["counter"] == {"t": "i32", "v": 6}
    assert _read_kvs(target, f"{_SHOWCASE_DIR}/multi_app/kvs_1_0.json")["counter"] == {"t": "i32", "v": 4}


@add_test_properties(
    partially_verifies=[
        "feat_req__persistency__recovery_from_reset",
        "feat_req__persistency__reset_resistant",
        "feat_req__persistency__cpp_rust",
    ],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_lifecycle_persistency_recovery_showcase(target):
    """The relaunched C++ writer reloads the counter stored before SIGKILL; Rust kvs_tool reads the same file."""
    output = run_showcases(target, "Lifecycle-managed Persistency Recovery")
    assert "Lifecycle persistency recovery: PASSED" in output, output
    assert "Key Value: I32(6)" in output, f"Rust did not decode the C++-written counter:\n{output}"
    loaded = [int(line.rsplit("=", 1)[1]) for line in output.splitlines() if "loaded counter=" in line]
    assert loaded == [0, 3], f"Relaunch did not reload the flushed checkpoint:\n{output}"
    stored = _read_kvs(target, "/data/kvs_showcase/lifecycle/kvs_0_0.json")["counter"]
    assert stored == {"t": "i32", "v": 6}, stored
