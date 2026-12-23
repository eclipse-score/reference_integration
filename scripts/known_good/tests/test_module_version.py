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
"""Unit tests for a module's single "version" key (commit hash or release) and the timestamp format.

Self-contained: needs no Bazel, git or network.
"""

import json
import re
import sys
from pathlib import Path

import pytest

# Make scripts/ importable so the known_good.* package resolves when run via plain pytest, and
# scripts/known_good/ so override_known_good_repo's own "from models import ..." resolves.
_SCRIPTS_DIR = Path(__file__).resolve().parents[2]
for _path in (_SCRIPTS_DIR, _SCRIPTS_DIR / "known_good"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import override_known_good_repo  # noqa: E402
from known_good.models.known_good import KnownGood, load_known_good, utc_timestamp  # noqa: E402
from known_good.models.module import Module, is_commit_hash  # noqa: E402
from known_good.update_module_from_known_good import generate_git_override_blocks  # noqa: E402

SHA = "158fe6a7b791c58f6eac5f7e4662b8db0cf9ac6e"
TIMESTAMP = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")


@pytest.mark.parametrize("ref", [SHA, SHA.upper(), "abc1234", "deadbeef"])
def test_hex_of_7_to_40_characters_is_a_commit_hash(ref):
    assert is_commit_hash(ref)


@pytest.mark.parametrize("ref", ["1.0.0", "0.8.0-rc1", "abc123", SHA + "0", "v1.0.0", "main", ""])
def test_anything_else_is_a_release_version(ref):
    assert not is_commit_hash(ref)


def test_version_with_a_commit_hash_pins_the_commit():
    module = Module.from_dict("score_a", {"repo": "r", "version": SHA})
    assert (module.hash, module.version, module.ref) == (SHA, None, SHA)


def test_version_with_a_release_pins_the_release():
    module = Module.from_dict("score_a", {"repo": "r", "version": "1.2.0"})
    assert (module.hash, module.version, module.ref) == ("", "1.2.0", "1.2.0")


@pytest.mark.parametrize("key", ["hash", "commit"])
def test_hash_key_is_rejected(key):
    with pytest.raises(ValueError, match=f"'{key}' key"):
        Module.from_dict("score_a", {"repo": "r", key: SHA})


def test_switching_between_hash_and_release_keeps_the_key_order():
    module = Module.from_dict("score_a", {"repo": "r", "version": "1.2.0", "bazel_patches": ["//p:a.patch"]})
    release_keys = list(module.to_dict())

    module.hash, module.version = SHA, None
    hash_dict = module.to_dict()

    assert list(hash_dict) == release_keys
    assert hash_dict["version"] == SHA


def test_git_override_for_a_hash_and_single_version_override_for_a_release():
    by_hash = Module.from_dict("score_a", {"repo": "https://github.com/o/a.git", "version": SHA})
    by_release = Module.from_dict("score_b", {"repo": "https://github.com/o/b.git", "version": "1.2.0"})
    hash_block, release_block = generate_git_override_blocks([by_hash, by_release], {})
    assert "git_override(" in hash_block
    assert f'commit = "{SHA}"' in hash_block
    assert "single_version_override(" in release_block
    assert 'version = "1.2.0"' in release_block


def test_utc_timestamp_has_a_single_zone_designator():
    assert TIMESTAMP.match(utc_timestamp())


def test_write_stamps_the_known_good_timestamp_format(tmp_path):
    known_good = KnownGood(modules={"target_sw": {}}, timestamp="")
    path = tmp_path / "known_good.json"
    known_good.write(path)
    assert TIMESTAMP.match(json.loads(path.read_text())["timestamp"])


def test_override_pins_the_commit_and_stamps_the_known_good_timestamp_format(tmp_path):
    path = tmp_path / "known_good.json"
    data = {"modules": {"target_sw": {"score_a": {"repo": "https://github.com/o/a.git", "version": "1.0.0"}}}}
    path.write_text(json.dumps(data))
    known_good = override_known_good_repo.apply_overrides(load_known_good(path), [f"score_a@{SHA}"])

    assert TIMESTAMP.match(known_good.timestamp)
    module = known_good.to_dict()["modules"]["target_sw"]["score_a"]
    assert module["version"] == SHA
    assert "hash" not in module


def test_committed_known_good_uses_only_the_version_key():
    data = json.loads((_SCRIPTS_DIR.parent / "known_good.json").read_text())
    assert TIMESTAMP.match(data["timestamp"])
    for group in data["modules"].values():
        for name, module in group.items():
            assert "hash" not in module, name
            assert "commit" not in module, name
