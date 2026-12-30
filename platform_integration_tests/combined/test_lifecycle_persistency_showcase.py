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
"""Platform integration test for the combined showcase showcases/combined/lifecycle_persistency."""

import json
import re

from attribute_plugin import add_test_properties
from showcase_runner import run_showcases


@add_test_properties(
    partially_verifies=[
        "stkh_req__execution__process_lifecycle",
        "feat_req__persistency__load_data",
        "feat_req__persistency__cpp_rust",
    ],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_lifecycle_persistency_recovery_showcase(target):
    """Shows: launch_manager runs kvs_counter; after SIGKILL (no store in progress) the fallback run target relaunches
    it and it continues from the stored counter; launch_manager then shuts down on SIGTERM and Rust kvs_tool reads the
    C++-written KVS.
    """
    output = run_showcases(target, "Lifecycle-managed Persistency Recovery")
    assert "Lifecycle persistency recovery: PASSED" in output, output

    # Lifecycle: Startup -> writer killed -> fallback_run_target -> Off, then launch_manager exits.
    run_targets = re.findall(r"Completed the request for Run Target (\S+)", output)
    assert run_targets == ["Startup", "fallback_run_target", "Off"], f"Unexpected transitions {run_targets}:\n{output}"
    unexpected = re.findall(
        r"Component:\s*(\S+)\s+pid:\s*\d+\s+terminated while (?:starting|ready) \(unexpected\)", output
    )
    assert unexpected == ["kvs_writer"], (
        f"Only the killed writer may terminate unexpectedly, got {unexpected}:\n{output}"
    )
    _assert_in_order(
        output,
        "Completed the request for Run Target Startup",
        "(unexpected)",
        "Problem discovered, activating recovery state: fallback_run_target",
        "Completed the request for Run Target fallback_run_target",
        "Completed the request for Run Target Off",
        "Lifecycle persistency recovery: launch_manager exited with 0",
    )

    # Persistency: the relaunched process continues from the stored counter.
    loaded = [int(count) for count in re.findall(r"loaded counter=(\d+)", output)]
    assert loaded == [0, 3], f"Relaunch did not reload the flushed checkpoint:\n{output}"
    assert "Key Value: I32(6)" in output, f"Rust did not decode the C++-written counter:\n{output}"
    kvs_file = "/data/kvs_showcase/lifecycle/kvs_0_0.json"
    exit_code, out = target.execute(f"cat {kvs_file}")
    assert exit_code == 0, f"KVS file not found at {kvs_file}"
    stored = json.loads(out.decode(errors="replace"))["v"]["counter"]
    assert stored == {"t": "i32", "v": 6}, stored


def _assert_in_order(output: str, *messages: str) -> None:
    """Assert that the messages appear in the output one after the other."""
    position = 0
    for message in messages:
        found = output.find(message, position)
        assert found >= 0, f"'{message}' is missing or out of order:\n{output}"
        position = found + len(message)
