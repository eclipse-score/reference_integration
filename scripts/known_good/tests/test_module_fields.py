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
"""Unit tests for the display_name and metadata.coverage keys of known_good.json module entries.

Self-contained: builds module entries in memory. Needs no Bazel, git or network.
"""

import sys
from pathlib import Path

import pytest

_SCRIPTS_DIR = Path(__file__).resolve().parents[2]
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from known_good.models.module import TargetSwModule, ToolingModule  # noqa: E402


def _entry(**extra) -> dict:
    return {"repo": "https://github.com/eclipse-score/x.git", "version": "1.0.0", **extra}


# --- display_name: every group ---


@pytest.mark.parametrize("cls", [TargetSwModule, ToolingModule])
def test_display_name_is_read_and_written_back(cls):
    module = cls.from_dict("score_itf", _entry(display_name="ITF (Integration Testing Framework)"))

    assert module.display_name == "ITF (Integration Testing Framework)"
    assert module.to_dict()["display_name"] == "ITF (Integration Testing Framework)"


@pytest.mark.parametrize("cls", [TargetSwModule, ToolingModule])
def test_display_name_is_optional_and_not_invented(cls):
    """Most names derive from the key (score_time -> Time); only an exception is written down."""
    module = cls.from_dict("score_time", _entry())

    assert module.display_name is None
    assert "display_name" not in module.to_dict()


@pytest.mark.parametrize("value", ["", 1, None, ["ITF"]])
def test_display_name_must_be_a_non_empty_string(value):
    with pytest.raises(ValueError, match="Module 'score_itf': invalid 'display_name' value"):
        ToolingModule.from_dict("score_itf", _entry(display_name=value))


# --- metadata.coverage: target_sw ---


def test_coverage_is_enabled_by_default():
    assert TargetSwModule.from_dict("score_time", _entry()).metadata.coverage
    assert TargetSwModule.from_dict("score_time", _entry(metadata={"langs": ["cpp"]})).metadata.coverage


def test_coverage_false_opts_a_module_out():
    """A module whose integrated version has no coverage_tool runs bazel test instead of bazel coverage."""
    module = TargetSwModule.from_dict("score_communication", _entry(metadata={"coverage": False}))

    assert not module.metadata.coverage


def test_coverage_is_written_only_when_opted_out():
    enabled = TargetSwModule.from_dict("score_time", _entry()).to_dict()["metadata"]
    disabled = TargetSwModule.from_dict("score_communication", _entry(metadata={"coverage": False})).to_dict()

    assert "coverage" not in enabled
    assert disabled["metadata"]["coverage"] is False


@pytest.mark.parametrize("value", ["no", 0, None])
def test_coverage_must_be_a_bool(value):
    with pytest.raises(ValueError, match="Module 'score_time': invalid 'metadata.coverage' value"):
        TargetSwModule.from_dict("score_time", _entry(metadata={"coverage": value}))
