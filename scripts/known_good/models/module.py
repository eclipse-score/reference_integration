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
"""Module dataclass for score reference integration."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, ClassVar, Dict, List
from urllib.parse import urlparse

# A known_good.json "version" of 7-40 hex characters is a commit hash (pinned with
# git_override); anything else is a release version (pinned with single_version_override).
COMMIT_HASH_PATTERN = re.compile(r"^[0-9a-fA-F]{7,40}$")


def is_commit_hash(ref: str) -> bool:
    """Whether a known_good.json ``version`` value is a commit hash rather than a release version."""
    return bool(COMMIT_HASH_PATTERN.match(ref))


def parse_version(name: str, data: dict[str, Any]) -> tuple[str, str | None]:
    """Split a module entry's ``version`` into ``(commit_hash, release_version)``.

    ``version`` holds either a commit hash or a release version; which one is detected
    from its form (see is_commit_hash). Exactly one of the returned values is set, or
    neither when the entry has no ``version``. A ``hash`` or ``commit`` key is rejected.

    Args:
            name: The module name, for error messages
            data: The module's known_good.json entry

    Returns:
            (commit_hash, release_version); commit_hash is "" when not a hash pin
    """
    for key in ("hash", "commit"):
        if key in data:
            raise ValueError(f"Module '{name}' has a '{key}' key: pin it with 'version' (a commit hash or a release).")
    ref = data.get("version") or ""
    if ref and is_commit_hash(ref):
        return ref, None
    return "", ref or None


@dataclass
class Docs:
    """How a module's documentation bundle is mounted into the ref_int docs site.

    The known_good.json ``docs`` value is an object, ``{"enabled", "bundle", "mount_at"}``,
    each key optional; an absent ``docs`` is the same as ``{}``. There is no bool or null
    shorthand: ``null`` cannot be told apart from an absent key by most readers
    (``dict.get``, jq), so it could not mean "disabled".

    Docs are mounted by default: a module that calls docs-as-code's ``docs()`` macro
    automatically exposes a public ``//:docs_bundle``, and the integration wants that
    documentation in the combined site. One that does not expose one (it has no ``docs()``
    call, or its root package cannot be loaded from ref_int's graph) must opt out with
    ``{"enabled": false}``, otherwise the docs build fails on a missing target. A module
    class may change the default (Module.DOCS_DEFAULT); ToolingModule does.

    Attributes:
            enabled: Whether the module's bundle is mounted (default: True).
            bundle: Bundle label. Defaults to ``@<module_name>//:docs_bundle``.
            mount_at: Site path to mount at. Defaults to ``<section>/<module_name>``,
                    where the section is derived from the module's known_good group.
    """

    KEYS: ClassVar[tuple[str, ...]] = ("enabled", "bundle", "mount_at")

    enabled: bool = True
    bundle: str | None = None
    mount_at: str | None = None

    @classmethod
    def from_value(cls, value: Any, default: bool = True) -> Docs:
        """Create a Docs instance from a module's known_good.json ``docs`` value.

        Args:
                value: The ``docs`` value; call only when the key is present.
                default: The ``enabled`` used when the object has none (Module.DOCS_DEFAULT).

        Returns:
                Docs instance

        Raises:
                ValueError: On a value that is not an object, an unknown key, a value of the
                        wrong type, or a bundle/mount_at override on docs that are not mounted.
        """
        if not isinstance(value, dict):
            raise ValueError(f"invalid 'docs' value {value!r} (expected an object: {{{', '.join(cls.KEYS)}}})")
        unknown = set(value) - set(cls.KEYS)
        if unknown:
            raise ValueError(f"Unknown keys in 'docs': {', '.join(sorted(unknown))}")
        for key, expected in (("enabled", bool), ("bundle", str), ("mount_at", str)):
            if key in value and not isinstance(value[key], expected):
                raise ValueError(f"invalid 'docs.{key}' value {value[key]!r} (expected {expected.__name__})")

        docs = cls(enabled=value.get("enabled", default), bundle=value.get("bundle"), mount_at=value.get("mount_at"))
        if not docs.enabled and (docs.bundle or docs.mount_at):
            raise ValueError("'docs' overrides docs that are not mounted: set \"enabled\": true, or drop the override")
        return docs

    def to_value(self, default: bool = True) -> Dict[str, Any] | None:
        """Convert to the known_good.json ``docs`` value: only what differs from the defaults.

        Args:
                default: The ``enabled`` that is not written (Module.DOCS_DEFAULT).

        Returns:
                The object, or None so the key is omitted when everything is a default.
        """
        value: Dict[str, Any] = {}
        if self.enabled != default:
            value["enabled"] = self.enabled
        if self.bundle is not None:
            value["bundle"] = self.bundle
        if self.mount_at is not None:
            value["mount_at"] = self.mount_at
        return value or None


@dataclass
class Metadata:
    """Metadata configuration for a module.

    Attributes:
            code_root_path: Root path to the code directory
            extra_test_config: List of extra test configuration flags
            exclude_test_targets: List of test targets to exclude
            test_notes: Why a target is excluded or a test config flag is added, keyed by it (JSON has no
                    comments). Documentation only.
            langs: List of languages supported (e.g., ["cpp", "rust"])
            integration_test_targets: Module-relative labels of integration/component
                    test suites to run (e.g. ["//tests/integration/..."]). Empty means
                    the module has no integration tests to run from the integration.
            integration_test_config: Extra bazel flags (without the leading ``--``)
                    applied only to the integration test run (e.g. ["flaky_test_attempts=3"]).
            test_args: The module's own CI unit-test arguments (configs, filters, target
                    patterns). scripts/module_tests.py runs them under ``bazel coverage``,
                    with ref_int's unified config added before any ``--`` and ref_int's
                    resolved dependency versions forced.
            dependable_element_docs: Labels of the module's dependable element sphinx targets.
                    scripts/module_tests.py builds them and keeps their HTML for the main docs.
            static_analysis: The static analyses ref_int runs on the module: "codeql" (its
                    //quality/static_analysis:codeql target) and/or "lint" (its --config=lint).
                    Empty means none; see scripts/module_tests.py list-static-analysis-modules.
            coverage: Whether the module's unit tests run under ``bazel coverage`` with its
                    ``llvm_cov`` config (default: True). A module whose integrated version has no
                    coverage_tool sets false; it then runs ``bazel test`` and has no coverage report.
    """

    code_root_path: str = "//score/..."
    extra_test_config: list[str] = field(default_factory=lambda: [])
    exclude_test_targets: list[str] = field(default_factory=lambda: [])
    test_notes: dict[str, str] = field(default_factory=lambda: {})
    langs: list[str] = field(default_factory=lambda: ["cpp", "rust"])
    rust_coverage_config: str | None = "ferrocene-coverage"  # Optional field for Rust coverage configuration
    integration_test_targets: list[str] = field(default_factory=lambda: [])
    integration_test_config: list[str] = field(default_factory=lambda: [])
    test_args: list[str] = field(default_factory=lambda: [])
    dependable_element_docs: list[str] = field(default_factory=lambda: [])
    static_analysis: list[str] = field(default_factory=lambda: [])
    coverage: bool = True

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> Metadata:
        """Create a Metadata instance from a dictionary.

        Args:
                data: Dictionary containing metadata configuration

        Returns:
                Metadata instance

        Raises:
                ValueError: On a ``coverage`` that is not a bool.
        """
        coverage = data.get("coverage", True)
        if not isinstance(coverage, bool):
            raise ValueError(f"invalid 'metadata.coverage' value {coverage!r} (expected true or false)")
        return cls(
            code_root_path=data.get("code_root_path", "//score/..."),
            extra_test_config=data.get("extra_test_config", []),
            exclude_test_targets=data.get("exclude_test_targets", []),
            test_notes=data.get("test_notes", {}),
            langs=data.get("langs", ["cpp", "rust"]),
            rust_coverage_config=data.get("rust_coverage_config", "ferrocene-coverage"),
            integration_test_targets=data.get("integration_test_targets", []),
            integration_test_config=data.get("integration_test_config", []),
            test_args=data.get("test_args", []),
            dependable_element_docs=data.get("dependable_element_docs", []),
            static_analysis=data.get("static_analysis", []),
            coverage=coverage,
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert Metadata instance to dictionary representation.

        Returns:
                Dictionary with metadata configuration
        """
        return {
            "code_root_path": self.code_root_path,
            "extra_test_config": self.extra_test_config,
            "exclude_test_targets": self.exclude_test_targets,
            # Only where set, so modules without notes keep their JSON unchanged.
            **({"test_notes": self.test_notes} if self.test_notes else {}),
            "langs": self.langs,
            "rust_coverage_config": self.rust_coverage_config,
            "integration_test_targets": self.integration_test_targets,
            "integration_test_config": self.integration_test_config,
            "test_args": self.test_args,
            # Only where set, so modules without dependable element docs keep their JSON unchanged.
            **({"dependable_element_docs": self.dependable_element_docs} if self.dependable_element_docs else {}),
            # Only where set, so modules without static analysis keep their JSON unchanged.
            **({"static_analysis": self.static_analysis} if self.static_analysis else {}),
            # Only where opted out, so modules with coverage keep their JSON unchanged.
            **({"coverage": False} if not self.coverage else {}),
        }


@dataclass
class Module:
    """A known_good.json module entry: the keys every group's entries share.

    The entry's single ``version`` key is split by form into ``hash`` (a commit hash) and
    ``version`` (a release version); at most one of them is set, and to_dict writes
    whichever is set back to ``version``. Each group has its subclass: ``target_sw``
    entries are TargetSwModules, ``tooling`` entries ToolingModules.
    """

    # Whether the module's docs are mounted when its entry sets no "docs.enabled": the base
    # behaviour is mounted (see Docs); a subclass may opt its group out by default.
    DOCS_DEFAULT: ClassVar[bool] = True

    # The entry keys this class reads; from_dict rejects any other ("patches" is the legacy
    # spelling of "bazel_patches").
    KEYS: ClassVar[frozenset[str]] = frozenset(
        {"repo", "version", "display_name", "bazel_patches", "patches", "branch", "pin_version", "docs"}
    )

    name: str
    hash: str
    repo: str
    version: str | None = None
    # The module's name in the release notes, where it is not derived from the key (score_time -> Time).
    display_name: str | None = None
    bazel_patches: list[str] | None = None
    branch: str = "main"
    pin_version: bool = False
    docs: Docs = field(default_factory=Docs)

    @classmethod
    def from_dict(cls, name: str, module_data: Dict[str, Any]) -> Module:
        """Create an instance from a known_good.json module entry.

        Args:
                name: The module name
                module_data: Dictionary containing module configuration with keys:
                        - repo (str): Repository URL
                        - version (str): A commit hash (7-40 hex characters, pinned with
                                            git_override) or a release version (pinned with
                                            single_version_override). See parse_version.
                        - display_name (str, optional): The module's name in the release notes;
                                            when absent, derived from the key (score_time -> Time).
                        - bazel_patches (list[str], optional): List of patch files for Bazel
                        - branch (str, optional): Git branch name (default: main)
                        - pin_version (bool, optional): If true, module hash is not updated
                                            to latest HEAD by update scripts (default: false)
                        - docs (dict, optional): Documentation mount for the combined docs
                                            site, {"enabled", "bundle", "mount_at"}; "enabled"
                                            defaults to cls.DOCS_DEFAULT. See Docs.
                        plus, for a TargetSwModule, its own keys (see there).

        Returns:
                Instance of cls

        Raises:
                ValueError: On a key cls does not read, or an invalid value.
        """
        return cls(**cls._fields_from_dict(name, module_data))

    @classmethod
    def _fields_from_dict(cls, name: str, module_data: Dict[str, Any]) -> Dict[str, Any]:
        """The constructor arguments for the base keys of a module entry, validated."""
        commit_hash, version = parse_version(name, module_data)

        unknown = set(module_data) - cls.KEYS
        if unknown:
            target_sw_only = sorted(unknown & TargetSwModule.KEYS)
            if target_sw_only:
                raise ValueError(f"Module '{name}': {', '.join(target_sw_only)} is only valid for target_sw modules")
            raise ValueError(f"Module '{name}': unknown keys: {', '.join(sorted(unknown))}")

        display_name = module_data.get("display_name")
        if "display_name" in module_data and not (isinstance(display_name, str) and display_name):
            raise ValueError(
                f"Module '{name}': invalid 'display_name' value {display_name!r} (expected a non-empty string)"
            )

        # Support both 'bazel_patches' and legacy 'patches' keys
        bazel_patches = module_data.get("bazel_patches") or module_data.get("patches", [])

        try:
            # "docs" in module_data, not .get(): a null "docs" is an error, not an absent key.
            docs = (
                Docs.from_value(module_data["docs"], default=cls.DOCS_DEFAULT)
                if "docs" in module_data
                else Docs(enabled=cls.DOCS_DEFAULT)
            )
        except ValueError as e:
            raise ValueError(f"Module '{name}': {e}") from None

        return {
            "name": name,
            "hash": commit_hash,
            "repo": module_data.get("repo", ""),
            "version": version,
            "display_name": display_name,
            "bazel_patches": bazel_patches if bazel_patches else None,
            "branch": module_data.get("branch", "main"),
            "pin_version": module_data.get("pin_version", False),
            "docs": docs,
        }

    @classmethod
    def parse_modules(cls, modules_dict: Dict[str, Any]) -> List[Module]:
        """Parse modules dictionary into instances of cls.

        Args:
                modules_dict: Dictionary mapping module names to their configuration data

        Returns:
                List of instances, skipping invalid modules
        """
        modules = []
        for name, module_data in modules_dict.items():
            module = cls.from_dict(name, module_data)

            # Skip modules with missing repo and no version
            if not module.repo and not module.version:
                logging.warning("Skipping module %s with missing repo", name)
                continue

            modules.append(module)

        return modules

    @property
    def owner_repo(self) -> str:
        """Return owner/repo part extracted from HTTPS GitHub URL."""
        # Examples:
        # https://github.com/eclipse-score/logging.git -> eclipse-score/logging
        parsed = urlparse(self.repo)
        if parsed.netloc != "github.com":
            raise ValueError(f"Not a GitHub URL: {self.repo}")

        # Extract path, remove leading slash and .git suffix
        path = parsed.path.lstrip("/").removesuffix(".git")

        # Split and validate owner/repo format
        parts = path.split("/", 2)  # Split max 2 times to get owner and repo
        if len(parts) != 2:
            raise ValueError(f"Cannot parse owner/repo from: {self.repo}")

        return f"{parts[0]}/{parts[1]}"

    @property
    def ref(self) -> str:
        """The pinned release version or commit hash: the entry's ``version`` value."""
        return self.version or self.hash

    def to_dict(self) -> Dict[str, Any]:
        """Convert the instance to its known_good.json entry; optional keys only where set.

        Returns:
                Dictionary with module configuration
        """
        result: Dict[str, Any] = {"repo": self.repo, "version": self.ref}
        if self.display_name:
            result["display_name"] = self.display_name
        if self.bazel_patches:
            result["bazel_patches"] = self.bazel_patches
        if self.branch and self.branch != "main":
            result["branch"] = self.branch
        if self.pin_version:
            result["pin_version"] = True
        docs = self.docs.to_value(default=self.DOCS_DEFAULT)
        if docs is not None:
            result["docs"] = docs
        return result


@dataclass
class ToolingModule(Module):
    """A ``tooling`` module entry: a repo ref_int builds with or follows (toolchains, process,
    docs-as-code, ...), but does not test or deploy. It takes only Module's keys.

    Unlike the base behaviour, its docs are opted out by default: most tooling repos have
    no documentation bundle, so the entry sets ``"docs": {"enabled": true}`` to mount them.
    """

    DOCS_DEFAULT: ClassVar[bool] = False

    docs: Docs = field(default_factory=lambda: Docs(enabled=ToolingModule.DOCS_DEFAULT))


@dataclass
class TargetSwModule(Module):
    """A ``target_sw`` module entry: a Module that is built, tested and deployed by ref_int.

    Attributes:
            metadata: How the module's tests and analyses run in the integration. See Metadata.
            sbom: Whether the module is tracked in the product SBOM (default: true).
    """

    KEYS: ClassVar[frozenset[str]] = Module.KEYS | {"metadata", "sbom"}

    metadata: Metadata = field(default_factory=Metadata)
    sbom: bool = True

    @classmethod
    def from_dict(cls, name: str, module_data: Dict[str, Any]) -> TargetSwModule:
        """Create an instance from a known_good.json ``target_sw`` entry.

        Besides Module's keys, reads:
                - metadata (dict, optional): Test and analysis configuration; Metadata's
                                    defaults when absent.
                        Example: {
                                "code_root_path": "path/to/code/root",
                                "extra_test_config": [""],
                                "exclude_test_targets": [""],
                                "langs": ["cpp", "rust"]
                        }
                - sbom (bool, optional): Whether the module is tracked in the product SBOM
                                    (default: true).

        Returns:
                TargetSwModule instance
        """
        fields = cls._fields_from_dict(name, module_data)

        metadata_data = module_data.get("metadata")
        # Enable once we are able to remove '*' in known_good.json
        # if metadata_data and any("*" in target for target in metadata_data.get("exclude_test_targets", [])):
        #     raise Exception(
        #         f"Module {name} has wildcard '*' in exclude_test_targets, which is not allowed. "
        #         "Please specify explicit test targets to exclude or remove the key if no exclusions are needed."
        #     )
        try:
            metadata = Metadata.from_dict(metadata_data) if metadata_data is not None else Metadata()
        except ValueError as e:
            raise ValueError(f"Module '{name}': {e}") from None

        sbom = module_data.get("sbom", True)
        if not isinstance(sbom, bool):
            raise ValueError(f"Module '{name}': invalid 'sbom' value {sbom!r} (expected true or false)")

        return cls(**fields, metadata=metadata, sbom=sbom)

    def to_dict(self) -> Dict[str, Any]:
        """Convert the instance to its known_good.json entry; metadata follows version.

        Returns:
                Dictionary with module configuration
        """
        base = super().to_dict()
        result: Dict[str, Any] = {"repo": base.pop("repo"), "version": base.pop("version")}
        result["metadata"] = self.metadata.to_dict()
        result.update(base)
        if not self.sbom:
            result["sbom"] = False
        return result
