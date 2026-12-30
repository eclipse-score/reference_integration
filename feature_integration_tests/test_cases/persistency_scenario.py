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
"""
Helpers and base scenario class for persistency feature integration tests.

``create_kvs_defaults_file`` and ``read_kvs_snapshot`` provide the file-system
operations that test methods use to set up and inspect KVS state on the ITF target.
``PersistencyScenario`` is a :class:`FitScenario` subclass that supplies the
shared ``temp_dir`` fixture so individual test classes do not have to duplicate it.
"""

import json
from collections.abc import Generator
from pathlib import Path
from zlib import adler32

import pytest
from fit_scenario import FitScenario, read_file_on_target, temp_dir_common, write_file_on_target
from score.itf.plugins.core import Target


def write_kvs_file(target: Target, path: Path, content: str) -> None:
    """
    Write a KVS file and its matching hash file "<name>.hash" in the same directory on the target.

    The hash is adler32 of the content, written as 4 big-endian bytes.
    """
    data = content.encode()
    write_file_on_target(target, path, data)
    write_file_on_target(target, path.with_suffix(".hash"), adler32(data).to_bytes(length=4, byteorder="big"))


def create_kvs_defaults_file(target: Target, dir_path: Path, instance_id: int, values: dict) -> Path:
    """
    Create a KVS defaults JSON file and matching hash file at conventional paths.

    KVS expects defaults at: {dir}/kvs_{instance_id}_default.json
    and the hash at:         {dir}/kvs_{instance_id}_default.hash

    The JSON format is: {"t": "obj", "v": {"key": {"t": "type_tag", "v": value}, ...}}
    The hash is adler32 of the JSON string, written as 4 big-endian bytes.

    Parameters
    ----------
    target : Target
        Target the KVS instance runs on.
    dir_path : Path
        Working directory for the KVS instance.
    instance_id : int
        KVS instance identifier.
    values : dict
        Mapping of key -> (type_tag, value), e.g. {"my_key": ("f64", 1.0)}.

    Returns
    -------
    Path
        Path to the created JSON defaults file.
    """
    json_path = dir_path / f"kvs_{instance_id}_default.json"

    data = {key: {"t": type_tag, "v": val} for key, (type_tag, val) in values.items()}
    # KVS only accepts the type-tagged top-level object since persistency#490.
    write_kvs_file(target, json_path, json.dumps({"t": "obj", "v": data}))
    return json_path


def read_kvs_snapshot(target: Target, dir_path: Path, instance_id: int, snapshot_id: int = 0) -> dict:
    """
    Read and parse the KVS snapshot JSON for a given instance.

    Supports both the Rust/normalized envelope format {"t":"obj","v":{...}}
    and the raw C++ format {key: {...}}. Returns the inner key -> tagged-value mapping.

    Parameters
    ----------
    target : Target
        Target the KVS instance runs on.
    dir_path : Path
        Working directory containing the KVS snapshot files.
    instance_id : int
        KVS instance identifier used in the filename convention.
    snapshot_id : int, optional
        Snapshot sequence number (default 0).

    Returns
    -------
    dict
        Mapping of key -> tagged-value dict, e.g. {"mykey": {"t": "f64", "v": 1.0}}.
    """
    path = dir_path / f"kvs_{instance_id}_{snapshot_id}.json"
    data = json.loads(read_file_on_target(target, path))
    if isinstance(data, dict) and data.get("t") == "obj" and "v" in data:
        return data["v"]
    return data


def verify_kvs_snapshot_hash(target: Target, dir_path: Path, instance_id: int, snapshot_id: int = 0) -> None:
    """
    Assert that the snapshot hash file content matches the Adler-32 of the JSON file.

    After ``normalize_snapshot_file_to_rust_envelope`` rewrites the JSON, the
    companion ``.hash`` file must also be rewritten.  This helper detects any
    mismatch between the two, catching stale hashes introduced by manual or
    tool-driven JSON modifications.

    Parameters
    ----------
    target : Target
        Target the KVS instance runs on.
    dir_path : Path
        Working directory containing the KVS snapshot files.
    instance_id : int
        KVS instance identifier used in the filename convention.
    snapshot_id : int, optional
        Snapshot sequence number (default 0).
    """
    json_path = dir_path / f"kvs_{instance_id}_{snapshot_id}.json"
    hash_path = dir_path / f"kvs_{instance_id}_{snapshot_id}.hash"
    json_bytes = read_file_on_target(target, json_path)
    expected = adler32(json_bytes).to_bytes(4, byteorder="big")
    actual = read_file_on_target(target, hash_path)
    assert actual == expected, (
        f"Hash mismatch for kvs_{instance_id}_{snapshot_id}: "
        f"hash file contains {actual.hex()} but Adler-32 of the JSON is {expected.hex()}"
    )


class PersistencyScenario(FitScenario):
    """
    Base class for persistency feature integration tests.

    Provides the ``temp_dir`` fixture shared by all persistency test classes,
    avoiding fixture duplication across subclasses.
    """

    @pytest.fixture(scope="class")
    def temp_dir(
        self,
        target: Target,
        version: str,
    ) -> Generator[Path, None, None]:
        """
        Provide a temporary working directory on the target for the KVS instance.

        The directory is named after the test class and parametrized version,
        and is automatically removed after the test class completes.

        Parameters
        ----------
        target : Target
            Target to create the directory on.
        version : str
            Parametrized scenario version (``"rust"`` or ``"cpp"``).
        """
        yield from temp_dir_common(target, self.__class__.__name__, version)
