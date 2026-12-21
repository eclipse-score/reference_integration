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
"""Platform integration test for the persistency (KVS) standalone showcase.

Known KVS issues, each covered by a strict xfail test that fails once the issue is fixed, so the marker must be removed
then:

- persistency#794: a second process can open a KVS instance that is already open (feat_req__persistency__multiple_app),
  see test_persistency_second_process_cannot_open_instance.
- persistency#515: KVS files are not stored atomically, so SIGKILL during a store can lose the stored data
  (feat_req__persistency__reset_resistant), see test_persistency_interrupted_store_keeps_data.
- No issue yet: every store creates a snapshot, and there is no API to create one explicitly
  (feat_req__persistency__snapshot_create), see test_persistency_store_creates_no_implicit_snapshot.

The showcases (showcases/standalone/persistency.score.json) run kvs_tool against their own directory under
/data/kvs_showcase/. Each kvs_tool call is a new process, so every read reloads what earlier calls stored on disk.
"""

import json
import re

import pytest
from attribute_plugin import add_test_properties
from showcase_runner import run_showcases

_ISSUE_SINGLE_PROCESS_ACCESS = "https://github.com/eclipse-score/persistency/issues/794"
_ISSUE_ATOMIC_STORE = "https://github.com/eclipse-score/persistency/issues/515"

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
_KVS_TOOL = "/showcases/bin/kvs_tool"
_KVS_COUNTER = "/showcases/bin/kvs_counter"


class KnownDefect(AssertionError):
    """Raised only for the KVS defect an xfail test documents, so that any other failure is still reported."""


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

    Each kvs_tool call is a new process, so every getkey reloads the values stored by earlier calls.
    """
    output = run_showcases(target, "Persistency KVS Store and Load")
    assert "Persistency store and load: PASSED" in output, output
    assert "Key 'speed' exists!" in output, output
    assert "Key 'mode' exists!" in output, output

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
    """Shows: four stores keep 3 snapshots, and snapshot 2 is restored.

    Four stores of 1..4 leave snapshots 4/3/2; restoring snapshot 2 makes counter 2 current.
    """
    output = run_showcases(target, "Persistency KVS Snapshots")
    assert "Persistency snapshots: PASSED" in output, output
    assert "Snapshots Maximum Count: 3" in output, output
    assert "Snapshot Count: 3" in output, output
    assert "Key Value: F64(2.0)" in output, f"Restored value was not read back:\n{output}"

    data = _read_kvs(target, f"{_SHOWCASE_DIR}/snapshots/kvs_0_0.json")
    assert data.get("counter") == {"t": "f64", "v": 2.0}, f"Snapshot 2 was not restored: {data}"


@pytest.mark.xfail(
    raises=KnownDefect,
    strict=True,
    reason="KVS creates a snapshot on every store and has no API to create one explicitly",
)
@add_test_properties(
    partially_verifies=["feat_req__persistency__snapshot_create"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_persistency_store_creates_no_implicit_snapshot(target):
    """Shows: every store creates a snapshot; there is no API to create one explicitly (no issue yet).

    Snapshots are only created on explicit request, so a second store leaves the snapshot count unchanged.
    """
    kvs_dir = f"{_SHOWCASE_DIR}/implicit_snapshot"
    tool = f"{_KVS_TOOL} -d {kvs_dir}"
    exit_code, out = target.execute(
        f"rm -rf {kvs_dir} && mkdir -p {kvs_dir}"
        f" && {tool} -o setkey -k counter -p 1 && {tool} -o snapshotcount"
        f" && {tool} -o setkey -k counter -p 2 && {tool} -o snapshotcount"
    )
    output = out.decode(errors="replace")
    assert exit_code == 0, output
    counts = [int(count) for count in re.findall(r"Snapshot Count: (\d+)", output)]
    assert len(counts) == 2, output
    if counts[0] != counts[1]:
        raise KnownDefect(f"A store created a snapshot, count {counts[0]} -> {counts[1]}:\n{output}")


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
    """Shows: a stored file changed afterwards fails the hash check.

    A KVS file changed after its hash was written is rejected when the KVS is opened again.
    """
    output = run_showcases(target, "Persistency KVS Integrity Check")
    assert "Persistency integrity check: PASSED" in output, output
    assert "ValidationFailed" in output, f"Modified file was not rejected by the hash check:\n{output}"

    exit_code, out = target.execute(f"/showcases/bin/kvs_tool -d {_SHOWCASE_DIR}/integrity -o getkey -k speed")
    assert exit_code != 0, f"kvs_tool opened the modified KVS file:\n{out.decode(errors='replace')}"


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


@pytest.mark.xfail(
    raises=KnownDefect,
    strict=True,
    reason=_ISSUE_SINGLE_PROCESS_ACCESS,
)
@add_test_properties(
    partially_verifies=["feat_req__persistency__multiple_app"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_persistency_second_process_cannot_open_instance(target):
    """Shows: a second process opens an instance that is already open (persistency#794).

    While one process holds a KVS instance open, opening it in a second process fails.
    """
    kvs_dir = f"{_SHOWCASE_DIR}/single_process"
    exit_code, out = target.execute(
        f"rm -rf {kvs_dir}; mkdir -p {kvs_dir};"
        f" {_KVS_COUNTER} {kvs_dir} 0 1 0 --wait-after-flush </dev/null >{kvs_dir}/holder.log 2>&1 & holder=$!;"
        f" n=0; while [ ! -f {kvs_dir}/kvs_counter_0.ready ] && [ $n -lt 10 ]; do n=$((n + 1)); sleep 1; done;"
        f" {_KVS_COUNTER} {kvs_dir} 0 1 0 2>&1; second=$?;"
        # Exit 0 only if the first process held the instance during the whole attempt.
        f" [ -f {kvs_dir}/kvs_counter_0.ready ] && kill -KILL $holder; held=$?;"
        f" echo second_exit=$second; exit $held"
    )
    output = out.decode(errors="replace")
    assert exit_code == 0, f"The first process did not hold the instance open:\n{output}"
    if "second_exit=0" in output:
        raise KnownDefect(f"A second process opened and wrote the held instance:\n{output}")
    assert "[kvs_counter instance=0] FAILED: open KVS" in output, output


@add_test_properties(
    partially_verifies=[
        "feat_req__persistency__recovery_from_reset",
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


@pytest.mark.xfail(
    raises=KnownDefect,
    strict=True,
    reason=_ISSUE_ATOMIC_STORE,
)
@add_test_properties(
    partially_verifies=["feat_req__persistency__reset_resistant"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_persistency_interrupted_store_keeps_data(target):
    """Shows: SIGKILL during a store loses the stored data (persistency#515).

    A writer killed while it stores without pause leaves the last completed or the interrupted store.

    Where the SIGKILL hits is random, so the test repeats it and stops at the first data loss.
    """
    kvs_dir = f"{_SHOWCASE_DIR}/interrupted_store"
    for attempt in range(20):
        _, out = target.execute(
            f"rm -rf {kvs_dir}; mkdir -p {kvs_dir};"
            f" {_KVS_COUNTER} {kvs_dir} 0 0 0 </dev/null >{kvs_dir}/writer.log 2>&1 & writer=$!;"
            f" sleep 1; kill -KILL $writer; wait $writer; echo writer_exit=$?;"
            f' while read -r line; do case $line in *"stored counter="*) last=$line;; esac; done <{kvs_dir}/writer.log;'
            f' echo "last: $last";'
            f" {_KVS_COUNTER} {kvs_dir} 0 1 0 2>&1; echo relaunch_exit=$?"
        )
        output = out.decode(errors="replace")
        assert "writer_exit=137" in output, f"The writer was not ended by SIGKILL:\n{output}"
        last = re.search(r"last: .*stored counter=(\d+)", output)
        assert last, f"The writer stored nothing before SIGKILL:\n{output}"
        stored = int(last[1])
        loaded = re.search(r"loaded counter=(\d+)", output)
        # The interrupted store may have completed without being reported.
        if "relaunch_exit=0" not in output or not loaded or int(loaded[1]) not in (stored, stored + 1):
            raise KnownDefect(f"Attempt {attempt}: counter {stored} was lost by SIGKILL during a store:\n{output}")
