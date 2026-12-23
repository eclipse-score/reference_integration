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
"""Unit tests for the model of each group's module entries: TargetSwModule and ToolingModule.

Self-contained: builds known_good.json data in memory. Needs no Bazel, git or network.
"""

import sys
from pathlib import Path

import pytest

_SCRIPTS_DIR = Path(__file__).resolve().parents[2]
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from known_good.models.known_good import KnownGood, load_known_good  # noqa: E402
from known_good.models.module import TargetSwModule, ToolingModule  # noqa: E402


def _entry(name: str, **extra) -> dict:
    return {"repo": f"https://github.com/eclipse-score/{name}.git", "version": "1.0.0", **extra}


def _known_good(target_sw: dict, tooling: dict) -> KnownGood:
    return KnownGood.from_dict({"modules": {"target_sw": target_sw, "tooling": tooling}})


def test_each_group_has_its_model():
    kg = _known_good({"score_baselibs": _entry("baselibs")}, {"score_itf": _entry("itf")})

    assert type(kg.target_sw["score_baselibs"]) is TargetSwModule
    assert type(kg.tooling["score_itf"]) is ToolingModule
    assert not hasattr(kg.tooling["score_itf"], "metadata")


def test_unknown_group_is_rejected():
    """Every group has its model, so a misspelt group fails instead of losing its keys."""
    with pytest.raises(ValueError, match=r"unknown group 'modules\.toolng', expected one of: target_sw, tooling"):
        KnownGood.from_dict({"modules": {"target_sw": {}, "toolng": {"score_itf": _entry("itf")}}})


@pytest.mark.parametrize("key", ["metadata", "sbom"])
def test_target_sw_keys_are_rejected_in_other_groups(key: str):
    """No group but target_sw reads them, so there they would be silently ignored."""
    with pytest.raises(ValueError, match=f"'score_itf': {key} is only valid for target_sw modules"):
        _known_good({}, {"score_itf": _entry("itf", **{key: {} if key == "metadata" else True})})


@pytest.mark.parametrize("cls", [ToolingModule, TargetSwModule])
def test_unknown_keys_are_rejected(cls):
    """A misspelt key (here 'pinned_version') fails loudly instead of being dropped."""
    with pytest.raises(ValueError, match="'score_x': unknown keys: pinned_version"):
        cls.from_dict("score_x", _entry("x", pinned_version=True))


def test_tooling_entry_is_written_without_metadata():
    """A tooling module carries no metadata, so to_dict no longer writes one of defaults."""
    entry = _entry("itf", bazel_patches=["//p:a.patch"], pin_version=True, docs={"enabled": True})

    assert ToolingModule.from_dict("score_itf", entry).to_dict() == {
        "repo": entry["repo"],
        "version": "1.0.0",
        "bazel_patches": ["//p:a.patch"],
        "pin_version": True,
        "docs": {"enabled": True},
    }


def test_target_sw_entry_writes_metadata_after_version():
    module = TargetSwModule.from_dict("score_baselibs", _entry("baselibs", bazel_patches=["//p:a.patch"]))

    assert list(module.to_dict()) == ["repo", "version", "metadata", "bazel_patches"]


def test_known_good_json_round_trips_through_the_models():
    """Every entry of the repository's known_good.json parses, and only target_sw has metadata."""
    kg = load_known_good(_SCRIPTS_DIR.parent / "known_good.json")
    written = kg.to_dict()["modules"]

    assert all("metadata" in entry for entry in written["target_sw"].values())
    assert not any(
        "metadata" in entry for group, entries in written.items() if group != "target_sw" for entry in entries.values()
    )
