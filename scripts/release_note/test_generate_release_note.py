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
"""Unit tests for the module names (from known_good.json) and the asset links of the release note."""

from pathlib import Path

import generate_release_note as grn
import pytest
from generate_release_note import display_name, display_names


def _known_good(**modules) -> dict:
    return {"modules": {"tooling": modules}}


def test_display_names_lists_only_the_modules_that_set_one():
    known_good = _known_good(score_itf={"display_name": "ITF"}, score_crates={"repo": "r"})

    assert display_names(known_good) == {"score_itf": "ITF"}


def test_the_entry_s_own_display_name_wins():
    assert display_name("score_itf", {"display_name": "ITF"}, {"score_itf": "Other"}) == "ITF"


def test_an_older_known_good_takes_the_name_from_the_current_one():
    """A note for a released tag reads that tag's known_good.json, which may predate display_name."""
    assert display_name("score_docs_as_code", {}, {"score_docs_as_code": "Docs-as-code"}) == "Docs-as-code"


def test_a_renamed_module_takes_the_current_name_of_its_new_key():
    assert display_name("score_process", {}, {"score_process_description": "Process description"}) == (
        "Process description"
    )


def test_without_display_name_the_name_derives_from_the_key():
    assert display_name("score_test_scenarios", {}, {}) == "Test Scenarios"


@pytest.mark.parametrize(
    ("workflow", "asset"), [(platform.workflow, asset) for platform in grn.PLATFORMS for asset in platform.assets]
)
def test_the_current_workflows_upload_every_asset(monkeypatch, workflow, asset):
    """Otherwise the note silently loses the download link."""
    # Not resolved: under Bazel this file is a runfiles symlink, and the workflows sit next to it there.
    monkeypatch.setattr(grn, "REPO_ROOT", Path(__file__).parents[2])
    assert grn._uploads(None, workflow, asset)
