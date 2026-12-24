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
"""Platform integration test for the persistency (KVS) showcases (showcases/standalone/persistency.score.json)."""

import json
import re

from attribute_plugin import add_test_properties
from showcase_runner import run_showcases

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

    data = _read_kvs(target, "/data/kvs_0_0.json")
    assert set(data) == _EXPECTED_KEYS, f"Unexpected keys in KVS data file: {set(data)}"
    assert data.get("number", {}).get("t") == "f64", f"'number' has wrong type tag: {data.get('number')}"
    assert data.get("number", {}).get("v") == 123.0, f"'number' has wrong value: {data.get('number')}"

    exit_code, out = target.execute("/showcases/bin/kvs_tool -d /data -o getkey -k number")
    out = out.decode(errors="replace")
    assert exit_code == 0, f"kvs_tool getkey failed:\n{out}"
    # kvs_tool prints "exists!" and exits 0 even if reading the value fails, so check the read value.
    assert "Key Value: F64(123.0)" in out, f"number was not read back:\n{out}"


_SHOWCASE_DIR = "/data/kvs_showcase"
_KVS_TOOL = "/showcases/bin/kvs_tool"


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
    """Shows: set, list, get and remove keys with number, string, bool, array and object values.

    Partially covers support_datatype_value: kvs_tool stores every number as f64, so only f64, bool, str, arr and obj
    are covered here; the integer types i32..u64 are not.
    Each kvs_tool call is a new process, so every getkey reloads the values stored by earlier calls.
    """
    output = run_showcases(target, "Persistency KVS Store and Load")
    assert "Persistency store and load: PASSED" in output, output
    # kvs_tool prints "exists!" and exits 0 even if reading the value fails, so check the read values.
    assert "Key Value: F64(42.0)" in output, f"speed was not read back:\n{output}"
    assert 'Key Value: String("eco")' in output, f"mode was not read back:\n{output}"

    data = _read_kvs(target, f"{_SHOWCASE_DIR}/store_load/kvs_0_0.json")
    assert set(data) == {"speed", "enabled", "gears", "seat"}, f"Unexpected keys after removekey: {set(data)}"
    assert data["speed"] == {"t": "f64", "v": 42.0}, data
    assert data["enabled"] == {"t": "bool", "v": True}, data
    # Composite values keep the type of every member.
    assert data["gears"] == {
        "t": "arr",
        "v": [{"t": "f64", "v": 1.0}, {"t": "bool", "v": False}, {"t": "str", "v": "D"}],
    }, data
    assert data["seat"] == {"t": "obj", "v": {"height": {"t": "f64", "v": 3.0}, "heated": {"t": "bool", "v": True}}}, (
        data
    )


@add_test_properties(
    partially_verifies=["feat_req__persistency__snapshot_restore"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_persistency_snapshots_showcase(target):
    """Shows: snapshot 2 is restored; restoring a snapshot that does not exist fails and changes nothing.

    The setup depends on implicit snapshots for now: KVS creates one on every store, so the four stores of 1..4 leave
    the snapshots to restore.
    """
    output = run_showcases(target, "Persistency KVS Snapshots")
    assert "Persistency snapshots: PASSED" in output, output
    assert "Key Value: F64(2.0)" in output, f"Restored value was not read back:\n{output}"

    kvs_dir = f"{_SHOWCASE_DIR}/snapshots"
    data = _read_kvs(target, f"{kvs_dir}/kvs_0_0.json")
    assert data.get("counter") == {"t": "f64", "v": 2.0}, f"Snapshot 2 was not restored: {data}"

    exit_code, out = target.execute(f"{_KVS_TOOL} -d {kvs_dir} -o snapshotrestore -s 9 2>&1")
    output = out.decode(errors="replace")
    assert exit_code != 0, f"Restoring a missing snapshot succeeded:\n{output}"
    assert "InvalidSnapshotId" in output, output
    data = _read_kvs(target, f"{kvs_dir}/kvs_0_0.json")
    assert data.get("counter") == {"t": "f64", "v": 2.0}, f"Failed restore changed the counter: {data}"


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
    """Shows: defaults from showcases/standalone/configs/kvs_0_default.json; override, then reset.

    volume comes from the defaults file, is overridden, and is the default again after reset. The defaults file is only
    loaded together with kvs_0_default.hash (adler32, 4 bytes big-endian), which Bazel generates from the JSON.
    """
    output = run_showcases(target, "Persistency KVS Default Values")
    assert "Persistency default values: PASSED" in output, output
    # Unset volume before the override, after reset, and the never-set language and brightness all read as defaults.
    assert output.count("Key is default value!") == 4, output
    assert "Default Value: F64(0.8)" in output, f"Non-integer default brightness was not read:\n{output}"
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
    """Shows: a stored file changed afterwards fails the hash check.

    A KVS file changed after its hash was written is rejected when the KVS is opened again.
    """
    output = run_showcases(target, "Persistency KVS Integrity Check")
    assert "Persistency integrity check: PASSED" in output, output
    assert "ValidationFailed" in output, f"Modified file was not rejected by the hash check:\n{output}"

    exit_code, out = target.execute(f"{_KVS_TOOL} -d {_SHOWCASE_DIR}/integrity -o getkey -k speed 2>&1")
    out = out.decode(errors="replace")
    assert exit_code != 0, f"kvs_tool opened the modified KVS file:\n{out}"
    assert "ValidationFailed" in out, f"kvs_tool failed for another reason than the hash check:\n{out}"


@add_test_properties(
    partially_verifies=["feat_req__persistency__multiple_kvs"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_persistency_multiple_apps_showcase(target):
    """Shows: two kvs_counter (C++) processes write instances 0 and 1 concurrently, then one process opens instances
    2 and 3; each instance reloads only its own counter.
    """
    output = run_showcases(target, "Persistency KVS Multiple Apps")
    assert "Persistency multiple apps: PASSED" in output, output
    assert "[kvs_counter instance=0] loaded counter=5" in output, output
    assert "[kvs_counter instance=1] loaded counter=3" in output, output
    assert _read_kvs(target, f"{_SHOWCASE_DIR}/multi_app/kvs_0_0.json")["counter"] == {"t": "i32", "v": 6}
    assert _read_kvs(target, f"{_SHOWCASE_DIR}/multi_app/kvs_1_0.json")["counter"] == {"t": "i32", "v": 4}

    # Instance 2 starts with two stores more than instance 3; the last process reloads both.
    assert re.findall(r"instance=([23])\] loaded counter=(\d+)", output) == [
        ("2", "0"),
        ("2", "2"),
        ("3", "0"),
        ("2", "3"),
        ("3", "1"),
    ], output
    assert _read_kvs(target, f"{_SHOWCASE_DIR}/multi_app/kvs_2_0.json")["counter"] == {"t": "i32", "v": 4}
    assert _read_kvs(target, f"{_SHOWCASE_DIR}/multi_app/kvs_3_0.json")["counter"] == {"t": "i32", "v": 2}


@add_test_properties(
    partially_verifies=[
        "feat_req__persistency__load_data",
        "feat_req__persistency__cpp_rust",
    ],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_lifecycle_persistency_recovery_showcase(target):
    """Shows (showcases/combined/lifecycle_persistency): launch_manager runs kvs_counter; after SIGKILL (no store in
    progress) the fallback run target relaunches it and it continues from the stored counter; Rust kvs_tool reads the
    C++-written KVS.
    """
    output = run_showcases(target, "Lifecycle-managed Persistency Recovery")
    assert "Lifecycle persistency recovery: PASSED" in output, output
    assert "Key Value: I32(6)" in output, f"Rust did not decode the C++-written counter:\n{output}"
    loaded = [int(line.rsplit("=", 1)[1]) for line in output.splitlines() if "loaded counter=" in line]
    assert loaded == [0, 3], f"Relaunch did not reload the flushed checkpoint:\n{output}"
    stored = _read_kvs(target, "/data/kvs_showcase/lifecycle/kvs_0_0.json")["counter"]
    assert stored == {"t": "i32", "v": 6}, stored
