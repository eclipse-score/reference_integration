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

from math import isclose
from pathlib import Path
from typing import Any

import pytest
from fit_scenario import ResultCode
from persistency_scenario import (
    PersistencyScenario,
    create_kvs_defaults_file,
    read_kvs_snapshot,
    verify_kvs_snapshot_hash,
)
from score.itf.plugins.core import Target
from test_properties import add_test_properties
from testing_utils import ScenarioResult

pytestmark = pytest.mark.parametrize("version", ["rust", "cpp"], scope="class")


@add_test_properties(
    partially_verifies=["feat_req__persistency__reset_to_default"],
    test_type="requirements-based",
    derivation_technique="requirements-analysis",
)
class TestResetToDefault(PersistencyScenario):
    """
    Verifies that remove_key() resets a key to default by removing it from storage.
    After removing key2 and flushing: key1 and key3 remain in the snapshot with their
    override values, while key2 is absent (reverts to default lookup at runtime).
    """

    _KEYS = ["key1", "key2", "key3"]
    _DEFAULT_VALUES = [100.0, 200.0, 300.0]
    _OVERRIDE_VALUES = [111.0, 222.0, 333.0]

    @pytest.fixture(scope="class")
    def scenario_name(self) -> str:
        return "persistency.reset_to_default"

    @pytest.fixture(scope="class")
    def defaults_file(self, target: Target, temp_dir: Path) -> Path:
        """
        Create KVS defaults JSON and hash files at the conventional paths.
        KVS finds defaults automatically by convention: kvs_{instance_id}_default.json
        """
        return create_kvs_defaults_file(
            target,
            temp_dir,
            1,
            {key: ("f64", val) for key, val in zip(self._KEYS, self._DEFAULT_VALUES)},
        )

    @pytest.fixture(scope="class")
    def test_config(self, temp_dir: Path, defaults_file: Path) -> dict[str, Any]:
        # defaults_file fixture must run first to create the file before KVS initializes
        return {
            "kvs_parameters_1": {
                "kvs_parameters": {
                    "instance_id": 1,
                    "dir": str(temp_dir),
                    "defaults": "optional",
                },
            },
            "test": {
                "keys": self._KEYS,
                "override_values": self._OVERRIDE_VALUES,
                "default_values": self._DEFAULT_VALUES,
            },
        }

    def test_storage_state(self, results: ScenarioResult, target: Target, temp_dir: Path) -> None:
        """
        Verify the KVS snapshot reflects the expected state after remove_key:
        - key2 (index 1) was removed and must be absent from the snapshot
        - key1 and key3 remain with their override values
        """
        assert results.return_code == ResultCode.SUCCESS
        snapshot = read_kvs_snapshot(target, temp_dir, 1)

        # key2 was removed — must be absent from snapshot
        assert self._KEYS[1] not in snapshot, (
            f"Reset key '{self._KEYS[1]}' should be absent from snapshot after remove_key"
        )

        # key1 and key3 remain with override values
        for i, key in enumerate(self._KEYS):
            if i == 1:
                continue  # key2 already checked above
            assert key in snapshot, f"Key '{key}' should be present in snapshot"
            assert isclose(snapshot[key]["v"], self._OVERRIDE_VALUES[i], abs_tol=1e-4), (
                f"Key '{key}': expected override {self._OVERRIDE_VALUES[i]}, got {snapshot[key]['v']}"
            )

    def test_default_value_reported_after_reset(self, results: ScenarioResult, logs_info_level: Any) -> None:
        """
        Verify that after remove_key on key2, KVS still reports its default value
        via get_value — confirming the key was reset to default rather than deleted.

        Checks structured log fields emitted by the scenario after reset.
        """
        assert results.return_code == ResultCode.SUCCESS
        expected_default = self._DEFAULT_VALUES[1]  # key2's default is 200.0
        log = logs_info_level.find_log("key", value="key2")
        assert log is not None, "Expected log entry for key2 default value after reset"
        assert isclose(float(log.value), expected_default, abs_tol=1e-4), (
            f"Expected key2 default ≈ {expected_default}, got {log.value}"
        )

    def test_snapshot_hash_matches_content(self, results: ScenarioResult, target: Target, temp_dir: Path) -> None:
        """Verify the hash file matches the Adler-32 of the snapshot JSON after normalization."""
        assert results.return_code == ResultCode.SUCCESS
        verify_kvs_snapshot_hash(target, temp_dir, instance_id=1, snapshot_id=0)
