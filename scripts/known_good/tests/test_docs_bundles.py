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
"""Unit tests for generating the docs() bundle mounts from known_good.json.

Self-contained: builds KnownGood objects in memory. Needs no Bazel, git or network.
"""

import sys
from pathlib import Path

import pytest

# Make scripts/ importable so known_good.* package resolves when run via plain pytest.
_SCRIPTS_DIR = Path(__file__).resolve().parents[2]
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from known_good.models.known_good import KnownGood  # noqa: E402
from known_good.models.module import Docs, Module, TargetSwModule, ToolingModule  # noqa: E402
from known_good.update_module_from_known_good import (  # noqa: E402
    generate_docs_bundles_content,
)


def _known_good(groups: dict[str, list[Module]]) -> KnownGood:
    return KnownGood(
        modules={group: {m.name: m for m in modules} for group, modules in groups.items()},
    )


def _module(name: str, **kwargs) -> Module:
    return Module(name=name, hash="0" * 40, repo=f"https://github.com/eclipse-score/{name}.git", **kwargs)


def test_group_decides_the_section():
    """target_sw mounts under modules/functional_modules/, tooling under modules/process_methods_tools/."""
    content = generate_docs_bundles_content(
        _known_good({"target_sw": [_module("score_logging")], "tooling": [_module("score_itf")]})
    )

    assert '"bundle": "@score_logging//:docs_bundle",' in content
    assert '"mount_at": "modules/functional_modules/score_logging",' in content
    assert '"mount_at": "modules/process_methods_tools/score_itf",' in content


def test_docs_are_mounted_by_default():
    """A module that says nothing about docs is mounted: that is the common case."""
    content = generate_docs_bundles_content(_known_good({"target_sw": [_module("score_baselibs")]}))

    assert '"mount_at": "modules/functional_modules/score_baselibs",' in content


def test_docs_false_opts_a_module_out():
    """A module exposing no //:docs_bundle must be excludable, or the docs build breaks."""
    content = generate_docs_bundles_content(
        _known_good(
            {
                "target_sw": [
                    _module("score_communication", docs=Docs(enabled=False)),
                    _module("score_logging"),
                ]
            }
        )
    )

    assert "score_communication" not in content
    assert '"mount_at": "modules/functional_modules/score_logging",' in content


def test_overrides_are_passed_through():
    """bundle and mount_at override the defaults."""
    content = generate_docs_bundles_content(
        _known_good(
            {
                "target_sw": [
                    _module("score_kyron", docs=Docs(bundle="@score_kyron//docs:bundle", mount_at="modules/kyron"))
                ]
            }
        )
    )

    assert '"bundle": "@score_kyron//docs:bundle",' in content
    assert '"mount_at": "modules/kyron",' in content
    assert "attach_to" not in content


def test_unmapped_group_with_docs_fails():
    """A new group needs a docs section; silently dropping its modules would hide docs."""
    with pytest.raises(SystemExit, match="no docs section"):
        generate_docs_bundles_content(_known_good({"new_group": [_module("score_new")]}))


def test_unmapped_group_is_fine_when_opted_out():
    """A group of modules that all opt out needs no section."""
    content = generate_docs_bundles_content(
        _known_good(
            {
                "target_sw": [_module("score_logging")],
                "new_group": [_module("score_new", docs=Docs(enabled=False))],
            }
        )
    )

    assert "score_new" not in content


def test_duplicate_mount_fails():
    """Two bundles at one mount point would silently shadow each other."""
    with pytest.raises(SystemExit, match="both mount their docs at"):
        generate_docs_bundles_content(
            _known_good(
                {
                    "target_sw": [
                        _module("score_logging"),
                        _module("score_other", docs=Docs(mount_at="modules/functional_modules/score_logging")),
                    ]
                }
            )
        )


def test_no_mounts_at_all_fails():
    """An empty DOCS_BUNDLES means a docs site with no module documentation in it."""
    with pytest.raises(SystemExit, match="No modules to mount"):
        generate_docs_bundles_content(_known_good({"target_sw": [_module("score_logging", docs=Docs(enabled=False))]}))


def test_generated_banner_names_the_generator():
    """The file is generated; a reader who edits it by hand must be told not to."""
    content = generate_docs_bundles_content(_known_good({"target_sw": [_module("score_logging")]}))

    # No timestamp: regenerating from an unchanged known_good.json must not change the file.
    assert "# Generated from known_good.json\n" in content
    assert "Do not edit manually" in content
    assert "SPDX-License-Identifier: Apache-2.0" in content


# --- The known_good.json "docs" value: always an object, {"enabled", "bundle", "mount_at"} ---


def _entry(docs=None) -> dict:
    """A module entry; docs=None leaves the "docs" key out."""
    return {"repo": "r", "version": "1.0.0", **({} if docs is None else {"docs": docs})}


def test_docs_are_enabled_by_default():
    """Base behaviour: Docs is mounted unless told otherwise; only a module class may change that."""
    assert Docs().enabled
    assert Docs.from_value({}).enabled
    assert Docs.from_value({}).to_value() is None
    assert Docs(enabled=False).to_value() == {"enabled": False}


@pytest.mark.parametrize(
    ("cls", "docs", "enabled"),
    [
        (TargetSwModule, None, True),
        (TargetSwModule, {}, True),
        (TargetSwModule, {"enabled": False}, False),
        (TargetSwModule, {"enabled": True}, True),
        (TargetSwModule, {"mount_at": "modules/x"}, True),
        (ToolingModule, None, False),
        (ToolingModule, {}, False),
        (ToolingModule, {"enabled": True}, True),
        (ToolingModule, {"enabled": False}, False),
        (ToolingModule, {"enabled": True, "mount_at": "modules/x"}, True),
    ],
)
def test_enabled_defaults_by_group(cls, docs, enabled):
    """target_sw docs are opt-out, tooling docs opt-in; "enabled" overrides the group's default."""
    assert cls.from_dict("score_x", _entry(docs)).docs.enabled == enabled


def test_bundle_and_mount_at_are_read():
    docs = TargetSwModule.from_dict("score_x", _entry({"bundle": "@x//:b", "mount_at": "modules/x"})).docs

    assert (docs.bundle, docs.mount_at) == ("@x//:b", "modules/x")


@pytest.mark.parametrize("value", [True, False, None, "yes", []])
def test_docs_must_be_an_object(value):
    """One shape only: no bool shorthand, and no null, which readers cannot tell from absent."""
    with pytest.raises(ValueError, match="Module 'score_x': invalid 'docs' value"):
        TargetSwModule.from_dict("score_x", {"repo": "r", "version": "1.0.0", "docs": value})


@pytest.mark.parametrize("key", ["attach_to", "mount", "enable"])
def test_unknown_docs_key_is_rejected(key: str):
    """A typo like 'mount' instead of 'mount_at' would otherwise be silently ignored."""
    with pytest.raises(ValueError, match=f"Unknown keys in 'docs': {key}"):
        TargetSwModule.from_dict("score_x", _entry({key: "x"}))


@pytest.mark.parametrize(("key", "value"), [("enabled", "yes"), ("enabled", None), ("bundle", 1), ("mount_at", None)])
def test_docs_field_types_are_checked(key: str, value):
    with pytest.raises(ValueError, match=f"invalid 'docs.{key}' value"):
        TargetSwModule.from_dict("score_x", _entry({key: value}))


@pytest.mark.parametrize(
    ("cls", "docs"),
    [(ToolingModule, {"mount_at": "modules/x"}), (TargetSwModule, {"enabled": False, "bundle": "@x//:b"})],
)
def test_overrides_on_unmounted_docs_are_rejected(cls, docs):
    """A mount override on docs that are not mounted does nothing; it is a forgotten "enabled": true."""
    with pytest.raises(ValueError, match="overrides docs that are not mounted"):
        cls.from_dict("score_x", _entry(docs))


@pytest.mark.parametrize(
    ("cls", "docs"),
    [
        (TargetSwModule, None),
        (TargetSwModule, {"enabled": False}),
        (TargetSwModule, {"mount_at": "modules/x"}),
        (TargetSwModule, {"bundle": "@x//:b", "mount_at": "modules/x"}),
        (ToolingModule, None),
        (ToolingModule, {"enabled": True}),
        (ToolingModule, {"enabled": True, "mount_at": "modules/x"}),
    ],
)
def test_docs_survive_a_round_trip(cls, docs):
    """Scripts that rewrite known_good.json must not drop or invent a docs setting."""
    assert cls.from_dict("score_x", _entry(docs)).to_dict().get("docs") == docs


@pytest.mark.parametrize(("cls", "docs"), [(TargetSwModule, {"enabled": True}), (ToolingModule, {"enabled": False})])
def test_group_default_is_not_written(cls, docs):
    """An "enabled" equal to the group's default carries no information and is dropped on rewrite."""
    assert "docs" not in cls.from_dict("score_x", _entry(docs)).to_dict()


def test_tooling_module_built_directly_is_not_mounted():
    """The dataclass default matches the from_dict default."""
    assert not ToolingModule(name="score_x", hash="", repo="r").docs.enabled


def test_tooling_module_without_docs_key_is_not_mounted():
    kg = KnownGood.from_dict(
        {
            "modules": {
                "target_sw": {"score_logging": _entry()},
                "tooling": {"score_crates": _entry(), "score_itf": _entry({"enabled": True})},
            }
        }
    )

    content = generate_docs_bundles_content(kg)

    assert '"mount_at": "modules/functional_modules/score_logging",' in content
    assert '"mount_at": "modules/process_methods_tools/score_itf",' in content
    assert "score_crates" not in content
