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
"""KnownGood dataclass for score reference integration."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict

from .module import Module, TargetSwModule, ToolingModule

# The model of each known_good.json group's entries; a group not listed here is an error.
MODULE_TYPES: dict[str, type[Module]] = {"target_sw": TargetSwModule, "tooling": ToolingModule}


@dataclass
class KnownGood:
    """Known good configuration with modules and metadata.

    Module structure: modules = {"group1": {"module1": Module}, "group2": {"module2": Module}}
    Each group holds its MODULE_TYPES class; see target_sw and tooling.
    """

    modules: Dict[str, Dict[str, Module]]

    @property
    def target_sw(self) -> Dict[str, TargetSwModule]:
        """The target_sw modules by name, in known_good.json order."""
        return self.modules.get("target_sw", {})  # type: ignore[return-value]

    @property
    def tooling(self) -> Dict[str, ToolingModule]:
        """The tooling modules by name, in known_good.json order."""
        return self.modules.get("tooling", {})  # type: ignore[return-value]

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> KnownGood:
        """Create a KnownGood instance from a dictionary.

        Expected structure:
        {"modules": {"group1": {"score_baselibs": {...}}, "group2": {"score_logging": {...}}}}

        Args:
                data: Dictionary containing known_good.json data

        Returns:
                KnownGood instance
        """
        if "sbom" in data:
            raise ValueError(
                "Invalid known_good.json (top-level 'sbom' section is no longer supported): every "
                'target_sw module is tracked in the SBOM; set "sbom": false on a module entry to exclude it'
            )
        modules_dict = data.get("modules", {})

        parsed_modules: Dict[str, Dict[str, Module]] = {}
        for group_name, group_modules in modules_dict.items():
            if isinstance(group_modules, dict):
                if group_name not in MODULE_TYPES:
                    raise ValueError(
                        f"Invalid known_good.json (unknown group 'modules.{group_name}', "
                        f"expected one of: {', '.join(MODULE_TYPES)})"
                    )
                module_cls = MODULE_TYPES[group_name]
                modules_list = module_cls.parse_modules(group_modules)
                parsed_modules[group_name] = {m.name: m for m in modules_list}

        return cls(modules=parsed_modules)

    def to_dict(self) -> Dict[str, Any]:
        """Convert KnownGood instance to dictionary for JSON output.

        Returns:
                Dictionary with known_good configuration
        """
        modules_output = {
            group_name: {name: module.to_dict() for name, module in group_modules.items()}
            for group_name, group_modules in self.modules.items()
        }

        return {"modules": modules_output}

    def write(self, output_path: Path, dry_run: bool = False) -> None:
        """Write known_good data to file or print for dry-run.

        Args:
                output_path: Path to output file
                dry_run: If True, print instead of writing
        """

        output_json = json.dumps(self.to_dict(), indent=4, sort_keys=False) + "\n"

        if dry_run:
            print(f"\nDry run: would write to {output_path}\n")
            print("---- BEGIN UPDATED JSON ----")
            print(output_json, end="")
            print("---- END UPDATED JSON ----")
        else:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(output_json)
            print(f"Successfully wrote updated known_good.json to {output_path}")


def load_known_good(path: Path) -> KnownGood:
    """Load and parse the known_good.json file.

    Args:
            path: Path to known_good.json file

    Returns:
            KnownGood instance with parsed modules
    """

    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            lines = text.splitlines()
            line = lines[e.lineno - 1] if 0 <= e.lineno - 1 < len(lines) else ""
            pointer = " " * (e.colno - 1) + "^"

            hint = ""
            if "Expecting value" in e.msg:
                hint = "Possible causes: trailing comma, missing value, or extra comma."

            raise ValueError(
                f"Invalid JSON at line {e.lineno}, column {e.colno}\n{line}\n{pointer}\n{e.msg}. {hint}"
            ) from None

    if not isinstance(data, dict) or not isinstance(data.get("modules"), dict):
        raise ValueError(f"Invalid known_good.json at {path} (expected object with 'modules' dict)")

    return KnownGood.from_dict(data)
