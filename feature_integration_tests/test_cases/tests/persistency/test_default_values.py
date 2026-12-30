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

import json
import re
from collections.abc import Generator
from math import isclose
from pathlib import Path
from typing import Any

import pytest
from fit_scenario import FitScenario, ResultCode, temp_dir_common
from persistency_scenario import (
    PersistencyScenario,
    create_kvs_defaults_file,
    read_kvs_snapshot,
    verify_kvs_snapshot_hash,
    write_kvs_file,
)
from score.itf.plugins.core import Target
from test_properties import add_test_properties
from testing_utils import ScenarioResult

pytestmark = pytest.mark.parametrize("version", ["rust", "cpp"], scope="class")


@add_test_properties(
    partially_verifies=["feat_req__persistency__default_values", "feat_req__persistency__default_value_get"],
    test_type="requirements-based",
    derivation_technique="requirements-analysis",
)
class TestDefaultValuesIgnored(PersistencyScenario):
    """
    Verifies that with KvsDefaults::Ignored mode the explicitly set value is
    persisted to storage and is present in the KVS snapshot.

    For Rust: also verifies that defaults are NOT loaded — get_value_as() fails
    before set_value is called, as required by feat_req__persistency__default_values.

    For C++: the KvsBuilder API maps both Ignored and Optional to
    need_defaults_flag(false); when a defaults file is present the KVS still loads
    it.  The C++ path therefore only verifies the "explicit set persists" half of
    the requirement.  The "not loaded" invariant is covered by the Rust path.
    """

    # Constants scoped to this class; shared with test methods.
    _DEFAULT_KEY = "test_key"
    _OVERRIDE_VALUE = 432.1

    @pytest.fixture(scope="class")
    def scenario_name(self) -> str:
        return "persistency.default_values_ignored"

    @pytest.fixture(scope="class")
    def defaults_file(self, target: Target, temp_dir: Path) -> Path:
        """
        Create a defaults file on disk so the scenario can confirm KVS ignores it.

        Having the file present and confirming it is not loaded (Ignored mode)
        is the meaningful test; without the file the ignored flag would have
        nothing to ignore.
        """
        return create_kvs_defaults_file(
            target,
            temp_dir,
            1,
            {self._DEFAULT_KEY: ("f64", 999.0)},
        )

    @pytest.fixture(scope="class")
    def test_config(self, temp_dir: Path, defaults_file: Path) -> dict[str, Any]:
        # defaults_file dependency ensures the file is created before the scenario runs.
        return {
            "kvs_parameters_1": {
                "kvs_parameters": {
                    "instance_id": 1,
                    "dir": str(temp_dir),
                    "defaults": "ignored",
                },
            },
            "test": {
                "key": self._DEFAULT_KEY,
                "override_value": self._OVERRIDE_VALUE,
            },
        }

    def test_explicit_set_persisted(self, results: ScenarioResult, target: Target, temp_dir: Path) -> None:
        """Verify that the explicitly set value is written to the KVS snapshot."""
        assert results.return_code == ResultCode.SUCCESS
        snapshot = read_kvs_snapshot(target, temp_dir, 1)
        assert self._DEFAULT_KEY in snapshot, f"Expected key '{self._DEFAULT_KEY}' in snapshot"
        assert isclose(snapshot[self._DEFAULT_KEY]["v"], self._OVERRIDE_VALUE, abs_tol=1e-5)

    def test_snapshot_hash_matches_content(self, results: ScenarioResult, target: Target, temp_dir: Path) -> None:
        """Verify the hash file matches the Adler-32 of the snapshot JSON after normalization."""
        assert results.return_code == ResultCode.SUCCESS
        verify_kvs_snapshot_hash(target, temp_dir, instance_id=1, snapshot_id=0)


class DefaultValuesParityScenario(FitScenario):
    """
    Common fixtures for default value parity scenarios.
    """

    _PARITY_KEY = "test_number"
    _PARITY_DEFAULT_VALUE = 123.4
    _RESET_KEY_COUNT = 5
    _RESET_DEFAULT_BASE = 10.0

    @staticmethod
    def _reset_default_value(index: int) -> float:
        """Return the default value for a given key index used in reset scenarios."""
        return DefaultValuesParityScenario._RESET_DEFAULT_BASE * (index + 1)

    @pytest.fixture(scope="class")
    def temp_dir(
        self,
        target: Target,
        version: str,
        defaults: str,
    ) -> Generator[Path, None, None]:
        yield from temp_dir_common(target, self.__class__.__name__, version, defaults)

    @pytest.fixture(scope="class")
    def defaults(self, request: pytest.FixtureRequest) -> str:
        """
        Provide defaults mode for parity scenarios.
        """
        return getattr(request, "param", "optional")

    @pytest.fixture(scope="class")
    def defaults_values(self) -> dict[str, tuple[str, float]]:
        """
        Provide default values for parity scenarios.
        """
        values: dict[str, tuple[str, float]] = {
            self._PARITY_KEY: ("f64", self._PARITY_DEFAULT_VALUE),
        }
        for idx in range(self._RESET_KEY_COUNT):
            values[f"{self._PARITY_KEY}_{idx}"] = ("f64", self._reset_default_value(idx))
        return values

    @pytest.fixture(scope="class")
    def defaults_file(
        self,
        target: Target,
        temp_dir: Path,
        defaults_values: dict[str, tuple[str, float]],
        defaults: str,
    ) -> Path | None:
        """
        Create defaults file for parity scenarios unless overridden.
        """
        if defaults == "without":
            return None
        return create_kvs_defaults_file(target, temp_dir, 1, defaults_values)

    @pytest.fixture(scope="class")
    def test_config(self, temp_dir: Path, defaults: str, defaults_file: Path | None) -> dict[str, Any]:
        """
        Provide the test configuration for parity scenarios.
        """
        kvs_parameters: dict[str, Any] = {
            "instance_id": 1,
            "dir": str(temp_dir),
        }
        if defaults is not None:
            kvs_parameters["defaults"] = "optional" if defaults == "without" else defaults
        return {
            "kvs_parameters_1": {
                "kvs_parameters": kvs_parameters,
            },
        }


@pytest.mark.parametrize("defaults", ["optional", "required"], scope="class")
@add_test_properties(
    partially_verifies=["feat_req__persistency__default_values"],
    test_type="requirements-based",
    derivation_technique="requirements-analysis",
)
class TestDefaultValuesChecksum(DefaultValuesParityScenario):
    """
    Verify that the KVS snapshot checksum file matches the snapshot content.
    """

    @pytest.fixture(scope="class")
    def scenario_name(self) -> str:
        return "persistency.default_values.checksum"

    def test_checksum(self, results: ScenarioResult, target: Target, temp_dir: Path) -> None:
        """
        Compare the snapshot bytes with the adler32 hash written by KVS.
        Both files are at the conventional paths derived from instance_id.
        """
        assert results.return_code == ResultCode.SUCCESS
        verify_kvs_snapshot_hash(target, temp_dir, instance_id=1, snapshot_id=0)


@add_test_properties(
    partially_verifies=[
        "feat_req__persistency__default_values",
        "feat_req__persistency__default_value_file",
    ],
    test_type="requirements-based",
    derivation_technique="requirements-analysis",
)
class TestDefaultValuesMissingDefaultsFile(DefaultValuesParityScenario):
    """
    Verify required defaults mode fails when defaults file is missing.
    """

    @pytest.fixture(scope="class")
    def defaults(self) -> str:
        return "required"

    @pytest.fixture(scope="class")
    def defaults_file(self, temp_dir: Path) -> Path | None:
        return None

    @pytest.fixture(scope="class")
    def scenario_name(self) -> str:
        return "persistency.default_values.checksum"

    def expect_command_failure(self) -> bool:
        return True

    def test_missing_defaults_file(self, results: ScenarioResult) -> None:
        """
        Ensure execution fails when defaults file is missing.
        """
        assert results.return_code != ResultCode.SUCCESS


@pytest.mark.parametrize("defaults", ["required"], scope="class")
@add_test_properties(
    partially_verifies=[
        "feat_req__persistency__default_values",
        "feat_req__persistency__default_value_file",
    ],
    test_type="requirements-based",
    derivation_technique="requirements-analysis",
)
class TestDefaultValuesMalformedDefaultsFile(DefaultValuesParityScenario):
    """
    Verify that KVS fails to start when the defaults file contains malformed JSON
    and defaults mode is 'required'. A truncated JSON payload triggers the
    JsonParserError / KvsFileReadError code path.
    """

    @pytest.fixture(scope="class")
    def defaults_file(self, target: Target, temp_dir: Path) -> Path | None:
        """
        Create a malformed defaults file (truncated JSON) to trigger parsing errors.
        """
        json_path = temp_dir / "kvs_1_default.json"
        json_str = json.dumps({"test_number": {"t": "f64", "v": 123.4}})[:-2]
        write_kvs_file(target, json_path, json_str)
        return json_path

    @pytest.fixture(scope="class")
    def scenario_name(self) -> str:
        return "persistency.default_values.checksum"

    def expect_command_failure(self) -> bool:
        return True

    def test_malformed_defaults_file(self, results: ScenarioResult) -> None:
        """
        Ensure execution fails with malformed defaults file.
        """
        assert results.return_code != ResultCode.SUCCESS
        assert results.stderr is not None
        assert re.search(r"(JsonParserError|KvsFileReadError|JSON parser error|KVS file read error)", results.stderr)


@add_test_properties(
    fully_verifies=["feat_req__persistency__default_value_get"],
    partially_verifies=[
        "feat_req__persistency__default_values",
        "feat_req__persistency__default_value_file",
    ],
    test_type="requirements-based",
    derivation_technique="requirements-analysis",
)
class TestGetDefaultValue(PersistencyScenario):
    """
    Verify that get_value returns the default value for a key that was
    provisioned via the defaults file but never explicitly set.

    The scenario reads the default, writes it to a probe key, and flushes.
    Python checks the probe key equals the expected default — the first test
    in this suite that fully exercises feat_req__persistency__default_value_get.
    """

    _GET_DEFAULT_EXPECTED = 123.456

    @pytest.fixture(scope="class")
    def scenario_name(self) -> str:
        return "persistency.default_values.get_default_value"

    @pytest.fixture(scope="class")
    def defaults_file(self, target: Target, temp_dir: Path) -> Path:
        """Provision a default value for the probe key."""
        return create_kvs_defaults_file(
            target,
            temp_dir,
            1,
            {"default_probe_key": ("f64", self._GET_DEFAULT_EXPECTED)},
        )

    @pytest.fixture(scope="class")
    def test_config(self, temp_dir: Path, defaults_file: Path) -> dict[str, Any]:
        return {
            "kvs_parameters_1": {
                "kvs_parameters": {
                    "instance_id": 1,
                    "dir": str(temp_dir),
                    "defaults": "optional",
                },
            },
        }

    def test_default_value_readable(self, results: ScenarioResult, target: Target, temp_dir: Path) -> None:
        """
        The probe key written by the scenario must equal the expected default.
        This confirms the KVS returned the correct default via get_value without
        any prior set_value call.
        """
        assert results.return_code == ResultCode.SUCCESS
        snapshot = read_kvs_snapshot(target, temp_dir, 1)
        assert "result_key" in snapshot, "Probe key 'result_key' must be present in snapshot"
        assert isclose(snapshot["result_key"]["v"], self._GET_DEFAULT_EXPECTED, abs_tol=1e-4), (
            f"Expected probe key value ≈ {self._GET_DEFAULT_EXPECTED}, got {snapshot['result_key']['v']}"
        )

    def test_snapshot_hash_matches_content(self, results: ScenarioResult, target: Target, temp_dir: Path) -> None:
        """Verify the hash file matches the Adler-32 of the snapshot JSON after normalization."""
        assert results.return_code == ResultCode.SUCCESS
        verify_kvs_snapshot_hash(target, temp_dir, instance_id=1, snapshot_id=0)


@add_test_properties(
    partially_verifies=[
        "feat_req__persistency__reset_to_default",
        "feat_req__persistency__default_values",
        "feat_req__persistency__default_value_file",
        "feat_req__persistency__store_data",
    ],
    test_type="requirements-based",
    derivation_technique="requirements-analysis",
)
class TestSelectiveReset(PersistencyScenario):
    """
    Verify selective reset_key: even-indexed keys revert to absent (default),
    odd-indexed keys keep their override values.

    Six keys (sel_key_0 .. sel_key_5) receive optional defaults and override
    values. reset_key is called on even-indexed keys (0, 2, 4). After the
    second flush, even-indexed keys must be absent from the snapshot while
    odd-indexed keys (1, 3, 5) must still hold their override values.
    """

    _KEY_COUNT = 6
    _DEFAULT_VALUE = 50.0

    @staticmethod
    def _override_value(index: int) -> float:
        """
        Return the override value written by the scenario for the given key index.
        Matches the value computed by the scenario: 100.0 * (index + 1).
        """
        return 100.0 * (index + 1)

    @pytest.fixture(scope="class")
    def scenario_name(self) -> str:
        return "persistency.default_values.selective_reset"

    @pytest.fixture(scope="class")
    def defaults_file(self, target: Target, temp_dir: Path) -> Path:
        """Provision optional defaults for all six sel_key_i keys."""
        return create_kvs_defaults_file(
            target,
            temp_dir,
            1,
            {f"sel_key_{i}": ("f64", self._DEFAULT_VALUE) for i in range(self._KEY_COUNT)},
        )

    @pytest.fixture(scope="class")
    def test_config(self, temp_dir: Path, defaults_file: Path) -> dict[str, Any]:
        return {
            "kvs_parameters_1": {
                "kvs_parameters": {
                    "instance_id": 1,
                    "dir": str(temp_dir),
                    "defaults": "optional",
                },
            },
        }

    def test_selective_reset_state(self, results: ScenarioResult, target: Target, temp_dir: Path) -> None:
        """
        Even-indexed keys must be back at their default after reset (absent, or stored
        with the default value since set_value_to_default); odd-indexed must retain
        their override values in the final flushed snapshot.
        """
        assert results.return_code == ResultCode.SUCCESS
        snapshot = read_kvs_snapshot(target, temp_dir, 1)
        for i in range(self._KEY_COUNT):
            key = f"sel_key_{i}"
            if i % 2 == 0:
                if key in snapshot:
                    assert isclose(snapshot[key]["v"], self._DEFAULT_VALUE, abs_tol=1e-4), (
                        f"Even key '{key}' must hold the default {self._DEFAULT_VALUE} after reset, "
                        f"got {snapshot[key]['v']}"
                    )
            else:
                assert key in snapshot, f"Odd key '{key}' must be present with override"
                assert isclose(snapshot[key]["v"], self._override_value(i), abs_tol=1e-4), (
                    f"Expected {key} ≈ {self._override_value(i)}, got {snapshot[key]['v']}"
                )

    def test_snapshot_hash_matches_content(self, results: ScenarioResult, target: Target, temp_dir: Path) -> None:
        """Verify the hash file matches the Adler-32 of the snapshot JSON after normalization."""
        assert results.return_code == ResultCode.SUCCESS
        verify_kvs_snapshot_hash(target, temp_dir, instance_id=1, snapshot_id=0)

    def test_reset_key_returns_default(self, results: ScenarioResult, logs_info_level: Any) -> None:
        """
        Verify that after reset_key on sel_key_0, KVS still reports its default value
        via get_value — confirming the key was reset to default rather than deleted.
        Checks structured log fields emitted by the scenario after reset_key.
        """
        assert results.return_code == ResultCode.SUCCESS
        log = logs_info_level.find_log("key", value="sel_key_0")
        assert log is not None, "Expected log entry for sel_key_0 default value after reset_key"
        assert isclose(float(log.value), self._DEFAULT_VALUE, abs_tol=1e-4), (
            f"Expected sel_key_0 default ≈ {self._DEFAULT_VALUE}, got {log.value}"
        )


# ---------------------------------------------------------------------------
# Full reset: reset() clears all keys; subsequent writes persist correctly
# ---------------------------------------------------------------------------


@add_test_properties(
    partially_verifies=[
        "feat_req__persistency__reset_to_default",
        "feat_req__persistency__default_values",
        "feat_req__persistency__default_value_file",
        "feat_req__persistency__store_data",
    ],
    test_type="requirements-based",
    derivation_technique="requirements-analysis",
)
class TestFullReset(PersistencyScenario):
    """
    Verify that reset() clears all previously written keys from storage
    and that keys written after reset() are correctly persisted.

    Four initial keys (fr_key_0..3) are written and flushed. reset() is then
    called to remove all of them. Two new keys (fr_new_0, fr_new_1) are written
    and flushed. Python verifies that all four initial keys are absent and both
    new keys are present with the expected values.

    This is the only FIT scenario exercising the "all keys" variant of
    feat_req__persistency__reset_to_default. TestSelectiveReset covers the
    single-key variant (reset_key). Together they give full coverage of the
    "individual key or all keys" phrase in the requirement.
    """

    _KEY_COUNT = 4
    _NEW_KEYS = ("fr_new_0", "fr_new_1")
    _NEW_VALUES = (10.0, 20.0)

    @pytest.fixture(scope="class")
    def scenario_name(self) -> str:
        return "persistency.default_values.full_reset"

    @pytest.fixture(scope="class")
    def defaults_file(self, target: Target, temp_dir: Path) -> Path:
        """Provision optional defaults for all four initial keys."""
        return create_kvs_defaults_file(
            target,
            temp_dir,
            1,
            {f"fr_key_{i}": ("f64", 50.0) for i in range(self._KEY_COUNT)},
        )

    @pytest.fixture(scope="class")
    def test_config(self, temp_dir: Path, defaults_file: Path) -> dict[str, Any]:
        return {
            "kvs_parameters_1": {
                "kvs_parameters": {
                    "instance_id": 1,
                    "dir": str(temp_dir),
                    "defaults": "optional",
                },
            },
        }

    def test_full_reset_clears_initial_keys(self, results: ScenarioResult, target: Target, temp_dir: Path) -> None:
        """
        All four initial fr_key_i keys must be absent after reset() — they were
        removed by the all-keys reset, not individually.
        """
        assert results.return_code == ResultCode.SUCCESS
        snapshot = read_kvs_snapshot(target, temp_dir, 1)
        for i in range(self._KEY_COUNT):
            key = f"fr_key_{i}"
            assert key not in snapshot, f"Initial key '{key}' must be absent after reset()"

    def test_full_reset_new_keys_present(self, results: ScenarioResult, target: Target, temp_dir: Path) -> None:
        """
        Both keys written after reset() must be present in the snapshot with the
        correct values, proving that subsequent writes are unaffected by reset().
        """
        assert results.return_code == ResultCode.SUCCESS
        snapshot = read_kvs_snapshot(target, temp_dir, 1)
        for key, expected in zip(self._NEW_KEYS, self._NEW_VALUES):
            assert key in snapshot, f"Post-reset key '{key}' must be present in snapshot"
            assert isclose(snapshot[key]["v"], expected, abs_tol=1e-4), (
                f"Expected {key} ≈ {expected}, got {snapshot[key]['v']}"
            )

    def test_snapshot_hash_matches_content(self, results: ScenarioResult, target: Target, temp_dir: Path) -> None:
        """Verify the hash file matches the Adler-32 of the snapshot JSON after normalization."""
        assert results.return_code == ResultCode.SUCCESS
        verify_kvs_snapshot_hash(target, temp_dir, instance_id=1, snapshot_id=0)

    def test_full_reset_key_returns_default(self, results: ScenarioResult, logs_info_level: Any) -> None:
        """
        Verify that after reset(), fr_key_0 still returns its default value via
        get_value — confirming reset() reverts keys to defaults rather than deleting them.
        Checks structured log fields emitted by the scenario after reset().
        """
        assert results.return_code == ResultCode.SUCCESS
        log = logs_info_level.find_log("key", value="fr_key_0")
        assert log is not None, "Expected log entry for fr_key_0 default value after reset()"
        assert isclose(float(log.value), 50.0, abs_tol=1e-4), f"Expected fr_key_0 default ≈ 50.0, got {log.value}"


# ---------------------------------------------------------------------------
# Optional mode without defaults file: graceful degradation
# ---------------------------------------------------------------------------


@add_test_properties(
    partially_verifies=[
        "feat_req__persistency__default_values",
        "feat_req__persistency__default_value_file",
        "feat_req__persistency__store_data",
    ],
    test_type="requirements-based",
    derivation_technique="requirements-analysis",
)
class TestOptionalModeWithoutDefaults(DefaultValuesParityScenario):
    """
    Verify that KVS starts and operates normally when defaults=optional but
    no defaults file is present (graceful degradation).

    Unlike TestDefaultValuesMissingDefaultsFile which proves required mode fails
    without a file, this test proves optional mode succeeds — the KVS initialises,
    the scenario writes a key, flush completes, and the scenario returns SUCCESS.
    This is a distinct code path from both ignored mode (no attempt to read the file)
    and required mode (hard failure when file is absent).
    """

    @pytest.fixture(scope="class")
    def defaults(self) -> str:
        # "without" maps to defaults=optional in KVS config with no file created.
        return "without"

    @pytest.fixture(scope="class")
    def scenario_name(self) -> str:
        return "persistency.default_values.checksum"

    def test_optional_mode_succeeds(self, results: ScenarioResult) -> None:
        """Verify KVS initialises and completes successfully without a defaults file."""
        assert results.return_code == ResultCode.SUCCESS


# ---------------------------------------------------------------------------
# Multi-instance isolation: defaults for one instance must not leak into another
# ---------------------------------------------------------------------------


@add_test_properties(
    partially_verifies=[
        "feat_req__persistency__default_values",
        "feat_req__persistency__multiple_kvs",
    ],
    test_type="requirements-based",
    derivation_technique="requirements-analysis",
)
class TestMultiInstanceDefaultIsolation(FitScenario):
    """
    Verify that default values loaded for one KVS instance do not leak into a
    second instance sharing the same working directory.

    kvs_1_default.json contains key_a; kvs_2_default.json contains key_b.
    The scenario writes an override to each instance and flushes.  Python
    checks that snapshot 1 has key_a but not key_b, and snapshot 2 has key_b
    but not key_a, proving per-instance defaults file isolation.
    """

    @pytest.fixture(scope="class")
    def scenario_name(self) -> str:
        return "persistency.multi_instance_isolation"

    @pytest.fixture(scope="class")
    def temp_dir(
        self,
        target: Target,
        version: str,
    ) -> Generator[Path, None, None]:
        yield from temp_dir_common(target, self.__class__.__name__, version)

    @pytest.fixture(scope="class")
    def defaults_files(self, target: Target, temp_dir: Path) -> tuple[Path, Path]:
        """Create separate defaults files for each instance before the scenario runs."""
        file1 = create_kvs_defaults_file(target, temp_dir, 1, {"key_a": ("f64", 1.0)})
        file2 = create_kvs_defaults_file(target, temp_dir, 2, {"key_b": ("f64", 2.0)})
        return file1, file2

    @pytest.fixture(scope="class")
    def test_config(self, temp_dir: Path, defaults_files: tuple[Path, Path]) -> dict[str, Any]:
        return {
            "kvs_parameters_1": {
                "kvs_parameters": {
                    "instance_id": 1,
                    "dir": str(temp_dir),
                    "defaults": "optional",
                },
            },
            "kvs_parameters_2": {
                "kvs_parameters": {
                    "instance_id": 2,
                    "dir": str(temp_dir),
                    "defaults": "optional",
                },
            },
        }

    def test_instance_1_snapshot_isolation(self, results: ScenarioResult, target: Target, temp_dir: Path) -> None:
        """Instance 1 snapshot must contain key_a and must NOT contain key_b."""
        assert results.return_code == ResultCode.SUCCESS
        snapshot1 = read_kvs_snapshot(target, temp_dir, 1)
        assert "key_a" in snapshot1, "key_a must be present in instance 1 snapshot"
        assert "key_b" not in snapshot1, "key_b must not leak from instance 2 defaults into instance 1 snapshot"

    def test_instance_2_snapshot_isolation(self, results: ScenarioResult, target: Target, temp_dir: Path) -> None:
        """Instance 2 snapshot must contain key_b and must NOT contain key_a."""
        assert results.return_code == ResultCode.SUCCESS
        snapshot2 = read_kvs_snapshot(target, temp_dir, 2)
        assert "key_b" in snapshot2, "key_b must be present in instance 2 snapshot"
        assert "key_a" not in snapshot2, "key_a must not leak from instance 1 defaults into instance 2 snapshot"

    def test_snapshot_hash_matches_content(self, results: ScenarioResult, target: Target, temp_dir: Path) -> None:
        """Verify hash files match the Adler-32 of each instance snapshot after normalization."""
        assert results.return_code == ResultCode.SUCCESS
        verify_kvs_snapshot_hash(target, temp_dir, instance_id=1, snapshot_id=0)
        verify_kvs_snapshot_hash(target, temp_dir, instance_id=2, snapshot_id=0)

    def test_default_isolation_via_logs(self, results: ScenarioResult, logs_info_level: Any) -> None:
        """
        Verify that each instance's own default value is accessible and the
        other instance's default key is not, as confirmed by structured log entries
        emitted by the scenario before override writes.

        Instance 1 logs key_a with default value 1.0.
        Instance 2 logs key_b with default value 2.0.
        If either instance had cross-leaked defaults, the scenario would have
        terminated with a non-zero exit code (isolation guard in scenario code).
        """
        assert results.return_code == ResultCode.SUCCESS
        log_a = logs_info_level.find_log("key", value="key_a")
        assert log_a is not None, "Expected log entry for key_a default from instance 1"
        assert isclose(float(log_a.value), 1.0, abs_tol=1e-4), f"Expected key_a default ≈ 1.0, got {log_a.value}"
        log_b = logs_info_level.find_log("key", value="key_b")
        assert log_b is not None, "Expected log entry for key_b default from instance 2"
        assert isclose(float(log_b.value), 2.0, abs_tol=1e-4), f"Expected key_b default ≈ 2.0, got {log_b.value}"
