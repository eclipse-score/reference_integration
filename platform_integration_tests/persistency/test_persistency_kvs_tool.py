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
"""Platform integration tests that drive kvs_tool and kvs_counter directly, without a showcase."""

import re

import pytest
from attribute_plugin import add_test_properties

_KVS_DIR = "/data/kvs_pit"
_KVS_TOOL = "/showcases/bin/kvs_tool"
_KVS_COUNTER = "/showcases/bin/kvs_counter"
# kvs_counter logs through mw::log; without this config it logs nothing to the console.
_KVS_COUNTER_ENV = "export MW_LOG_CONFIG_FILE=/showcases/data/persistency/etc/logging.json;"


class KnownDefect(AssertionError):
    """Raised only for the KVS defect an xfail test documents, so that any other failure is still reported."""


@pytest.mark.xfail(
    raises=KnownDefect,
    strict=True,
    # Rust flush() still rotates snapshots in v1.1.0; follow-up to persistency#436.
    reason="https://github.com/eclipse-score/persistency/issues/875",
)
@add_test_properties(
    partially_verifies=["feat_req__persistency__snapshot_create"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_persistency_store_creates_no_implicit_snapshot(target):
    """Shows: every store creates a snapshot; there is no API to create one explicitly.

    Covers only the part of snapshot_create that implicit snapshots, e.g. during a store, shall be prevented: a second
    store leaves the snapshot count unchanged.
    """
    kvs_dir = f"{_KVS_DIR}/implicit_snapshot"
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


@pytest.mark.xfail(
    raises=KnownDefect,
    strict=True,
    reason="https://github.com/eclipse-score/persistency/issues/770",
)
@add_test_properties(
    partially_verifies=["feat_req__persistency__integrity_check"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_persistency_missing_hash_file_is_rejected(target):
    """Shows: a KVS whose hash file is missing opens as an empty store (persistency#770).

    A stored KVS file without its hash file fails the integrity check when the KVS is opened again.
    """
    kvs_dir = f"{_KVS_DIR}/missing_hash"
    tool = f"{_KVS_TOOL} -d {kvs_dir}"
    setup_code, setup_out = target.execute(
        f"rm -rf {kvs_dir} && mkdir -p {kvs_dir} && {tool} -o setkey -k speed -p 42 2>&1"
        f" && rm {kvs_dir}/kvs_0_0.hash 2>&1"
    )
    assert setup_code == 0, f"Setup failed:\n{setup_out.decode(errors='replace')}"
    exit_code, out = target.execute(f"{tool} -o getkey -k speed 2>&1")
    output = out.decode(errors="replace")
    # "Read Key" is printed only after the KVS opened. kvs_tool then fails in is_value_default
    # (KeyNotFound) before it can print "does not exist!", so detect the empty store by the open itself.
    if "Read Key speed" in output and "Key 'speed' exists!" not in output:
        raise KnownDefect(f"KVS without hash file was opened as an empty store:\n{output}")
    assert exit_code != 0, f"KVS without hash file was opened:\n{output}"
    # The error persistency#770 expects, the same one the C++ KVS reports.
    assert "KvsHashFileReadError" in output, f"KVS was rejected for another reason than the missing hash:\n{output}"


@pytest.mark.xfail(
    raises=KnownDefect,
    strict=True,
    reason="https://github.com/eclipse-score/persistency/issues/794",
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
    kvs_dir = f"{_KVS_DIR}/single_process"
    exit_code, out = target.execute(
        f"{_KVS_COUNTER_ENV} rm -rf {kvs_dir}; mkdir -p {kvs_dir};"
        f" {_KVS_COUNTER} {kvs_dir} 0 1 0 --wait-after-flush </dev/null >{kvs_dir}/holder.log 2>&1 & holder=$!;"
        f" n=0; while [ ! -f {kvs_dir}/kvs_counter_0.ready ] && [ $n -lt 10 ]; do n=$((n + 1)); sleep 1; done;"
        f" [ -f {kvs_dir}/kvs_counter_0.ready ]; echo holder_ready=$?;"
        f" {_KVS_COUNTER} {kvs_dir} 0 1 0 2>&1; echo second_exit=$?;"
        f" kill -KILL $holder; wait $holder; echo holder_exit=$?; cat {kvs_dir}/holder.log"
    )
    output = out.decode(errors="replace")
    assert exit_code == 0, output
    assert "holder_ready=0" in output, f"The first process did not open the instance:\n{output}"
    # 137 = ended by our SIGKILL, so the first process still held the instance during the attempt; a process that
    # crashed or exited before has another status.
    assert "holder_exit=137" in output, f"The first process ended before the second attempt was over:\n{output}"
    if "second_exit=0" in output:
        raise KnownDefect(f"A second process opened and wrote the held instance:\n{output}")
    assert "[kvs_counter instance=0] FAILED: open KVS" in output, output


@pytest.mark.xfail(
    raises=KnownDefect,
    strict=True,
    reason="https://github.com/eclipse-score/persistency/issues/515",
)
@add_test_properties(
    partially_verifies=[
        "feat_req__persistency__reset_resistant",
        "feat_req__persistency__recovery_from_reset",
        "feat_req__persistency__atomic_store",
    ],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_persistency_interrupted_store_keeps_data(target):
    """Shows: SIGKILL during a store loses the stored data.

    A writer killed while it stores without pause leaves the last completed or the interrupted store.

    Two causes of data loss with the pinned persistency v1.0.0:
    - the C++ Flush() first moves the current file away to rotate snapshots, so a kill before the new file is written
      leaves no current file; this is most of the kill window;
    - the JSON and hash files are written separately, not atomically (persistency#515).

    Where the SIGKILL hits is random, so the test repeats it and stops at the first data loss.

    TODO(persistency v1.1.0): the C++ rotation is gone, so random kills may miss the JSON/hash gap of #515.
    Replace them with a deterministic torn store: store counter=1, keep its hash, store counter=2, put the
    old hash back (new JSON + old hash), then relaunch and expect counter 1 or 2 to load.
    """
    kvs_dir = f"{_KVS_DIR}/interrupted_store"
    for attempt in range(20):
        _, out = target.execute(
            f"{_KVS_COUNTER_ENV} rm -rf {kvs_dir}; mkdir -p {kvs_dir};"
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
        if "FAILED: open KVS" in output:
            raise KnownDefect(f"Attempt {attempt}: KVS could not be opened after SIGKILL during a store:\n{output}")
        loaded = re.search(r"loaded counter=(\d+)", output)
        assert loaded, f"Attempt {attempt}: the relaunched process loaded nothing:\n{output}"
        # The interrupted store may have completed without being reported.
        if int(loaded[1]) not in (stored, stored + 1):
            raise KnownDefect(f"Attempt {attempt}: counter {stored} was lost by SIGKILL during a store:\n{output}")
        assert "relaunch_exit=0" in output, f"Attempt {attempt}: the relaunched process failed:\n{output}"
