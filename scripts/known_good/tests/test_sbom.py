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
"""Unit tests for selecting the SBOM-tracked modules from known_good.json.

Self-contained: builds known_good.json data in memory. Needs no Bazel, git or network.
"""

import re
import sys
from pathlib import Path

import pytest

_SCRIPTS_DIR = Path(__file__).resolve().parents[2]
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from known_good.models.known_good import KnownGood  # noqa: E402
from known_good.update_module_from_known_good import generate_sbom_module_content  # noqa: E402


def _entry(name: str, **extra) -> dict:
    return {"repo": f"https://github.com/eclipse-score/{name}.git", "version": "1.0.0", **extra}


def _known_good(target_sw: dict, tooling: dict | None = None) -> KnownGood:
    return KnownGood.from_dict({"modules": {"target_sw": target_sw, "tooling": tooling or {}}})


def _tracked(known_good: KnownGood) -> list[str]:
    """The module names score_sbom.MODULE.bazel tracks, in order."""
    return re.findall(r'^sbom_ext\.track_module\(name = "([^"]+)"\)$', generate_sbom_module_content(known_good), re.M)


def test_every_target_sw_module_is_tracked_by_default():
    """No list to keep in sync: a target_sw module is in the SBOM unless it opts out."""
    kg = _known_good({"score_baselibs": _entry("baselibs"), "score_logging": _entry("logging")})

    assert _tracked(kg) == ["score_baselibs", "score_logging"]


def test_tooling_modules_are_not_tracked():
    """Only deployed (target_sw) modules go into the product SBOM."""
    kg = _known_good({"score_baselibs": _entry("baselibs")}, tooling={"score_itf": _entry("itf")})

    assert _tracked(kg) == ["score_baselibs"]


def test_sbom_false_opts_a_module_out():
    kg = _known_good({"score_baselibs": _entry("baselibs"), "score_logging": _entry("logging", sbom=False)})

    assert _tracked(kg) == ["score_baselibs"]


def test_opt_out_round_trips_and_default_is_not_written():
    """to_dict writes 'sbom' only for an opt-out, so the common case leaves the JSON unchanged."""
    kg = _known_good({"score_baselibs": _entry("baselibs"), "score_logging": _entry("logging", sbom=False)})
    target_sw = kg.to_dict()["modules"]["target_sw"]

    assert "sbom" not in target_sw["score_baselibs"]
    assert target_sw["score_logging"]["sbom"] is False
    assert _tracked(KnownGood.from_dict(kg.to_dict())) == ["score_baselibs"]


def test_sbom_must_be_a_bool():
    with pytest.raises(ValueError, match="invalid 'sbom' value"):
        _known_good({"score_baselibs": _entry("baselibs", sbom="no")})


def test_sbom_key_outside_target_sw_is_rejected():
    """A tooling module is never tracked, so an 'sbom' key there would be silently ignored."""
    with pytest.raises(ValueError, match="'score_itf': sbom is only valid for target_sw modules"):
        _known_good({}, tooling={"score_itf": _entry("itf", sbom=True)})


def test_top_level_sbom_section_is_rejected():
    """The old 'sbom.tracked_modules' list is refused rather than silently ignored."""
    with pytest.raises(ValueError, match="top-level 'sbom' section is no longer supported"):
        KnownGood.from_dict({"modules": {}, "sbom": {"tracked_modules": []}})


def test_generated_sbom_module_uses_the_extension():
    content = generate_sbom_module_content(_known_good({"score_baselibs": _entry("baselibs")}))

    assert 'sbom_ext = use_extension("@score_sbom//:extensions.bzl", "sbom_metadata")\n' in content
    assert content.endswith('use_repo(sbom_ext, "sbom_metadata")\n')
