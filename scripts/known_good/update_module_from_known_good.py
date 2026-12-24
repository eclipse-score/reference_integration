#!/usr/bin/env python3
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
Read a known_good.json file and generate a score_modules.MODULE.bazel file
with `bazel_dep` and `git_override` calls for each module in the JSON.
It generates also bazel_common/docs_bundles.bzl with the documentation bundle mounts consumed by the
`docs()` macro in the root BUILD file.

Usage:
  python3 scripts/known_good/update_module_from_known_good.py \
      --known known_good.json \
      --output-dir-modules bazel_common \
      --output-dir-docs-bundles bazel_common

The generated score_modules_NAME_.MODULE.bazel file is included by MODULE.bazel.

Note: To override repository commits before generating the MODULE.bazel file,
use scripts/known_good/override_known_good_repo.py first to create an updated known_good.json.
"""

import argparse
import logging
import os
import re
import sys
from pathlib import Path
from typing import Dict, List

# Importable both as a package module (from the tests and the py_library) and runnable as a
# plain script from the repo root, which is how CI invokes it.
try:
    from known_good.models import Module, is_commit_hash
    from known_good.models.known_good import KnownGood, load_known_good
except ImportError:
    _HERE = str(Path(__file__).resolve().parent)
    if _HERE not in sys.path:
        sys.path.insert(0, _HERE)
    from models import Module, is_commit_hash  # noqa: E402
    from models.known_good import KnownGood, load_known_good  # noqa: E402

# Configure logging
logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")

# Where each known_good group's documentation is mounted in the combined docs site. The two
# sections are a property of ref_int's site structure (docs/modules/functional_modules/index.rst
# and docs/modules/process_methods_tools/index.rst, whose toctrees are filled from these mounts at
# build time), not of the module set, so the mapping lives here rather than in known_good.json.
DOCS_SECTION_BY_GROUP = {
    "target_sw": "modules/functional_modules",
    "tooling": "modules/process_methods_tools",
}


def generate_git_override_blocks(modules: List[Module], repo_commit_dict: Dict[str, str]) -> List[str]:
    """Generate bazel_dep and git_override blocks for each module."""
    blocks = []

    for module in modules:
        commit = module.hash

        # Allow overriding specific repos via command line
        if module.repo in repo_commit_dict:
            commit = repo_commit_dict[module.repo]

        # Generate patches lines if bazel_patches exist
        patches_lines = ""
        if module.bazel_patches:
            patches_lines = "    patches = [\n"
            for patch in module.bazel_patches:
                patches_lines += f'        "{patch}",\n'
            patches_lines += "    ],\n"
        patch_strip_line = "    patch_strip = 1,\n" if patches_lines else ""

        if module.version:
            # A release version: bazel_dep with single_version_override
            block = (
                f'bazel_dep(name = "{module.name}")\n'
                "single_version_override(\n"
                f'    module_name = "{module.name}",\n'
                f"{patch_strip_line}"
                f"{patches_lines}"
                f'    version = "{module.version}",\n'
                ")\n"
            )
        else:
            if not module.repo or not commit:
                logging.warning(
                    "Skipping module %s with missing repo or commit: repo=%s, commit=%s",
                    module.name,
                    module.repo,
                    commit,
                )
                continue

            # An override from the command line must be a commit hash as well
            if not is_commit_hash(commit):
                logging.warning(
                    "Skipping module %s with invalid commit hash: %s",
                    module.name,
                    commit,
                )
                continue

            # A commit hash: bazel_dep with git_override
            # Only include patch_strip if there are patches to apply
            block = (
                f'bazel_dep(name = "{module.name}")\n'
                "git_override(\n"
                f'    module_name = "{module.name}",\n'
                f'    commit = "{commit}",\n'
                f"{patch_strip_line}"
                f"{patches_lines}"
                f'    remote = "{module.repo}",\n'
                ")\n"
            )
        blocks.append(block)

    return blocks


def generate_local_override_blocks(modules: List[Module]) -> List[str]:
    """Generate bazel_dep and local_path_override blocks for each module."""
    blocks = []

    for module in modules:
        block = (
            f'bazel_dep(name = "{module.name}")\n'
            "local_path_override(\n"
            f'    module_name = "{module.name}",\n'
            f'    path = "{module.name}",\n'
            ")\n"
        )

        blocks.append(block)

    return blocks


def generate_sbom_module_content(known_good: KnownGood) -> str:
    """Generate score_sbom.MODULE.bazel: every target_sw module not opted out with "sbom": false.

    Args:
            known_good: Parsed known_good.json.

    Returns:
            Content of score_sbom.MODULE.bazel
    """
    tracked = [name for name, module in known_good.target_sw.items() if module.sbom]
    header = (
        "# *******************************************************************************\n"
        "# Copyright (c) 2026 Contributors to the Eclipse Foundation\n"
        "#\n"
        "# See the NOTICE file(s) distributed with this work for additional\n"
        "# information regarding copyright ownership.\n"
        "#\n"
        "# This program and the accompanying materials are made available under the\n"
        "# terms of the Apache License Version 2.0 which is available at\n"
        "# https://www.apache.org/licenses/LICENSE-2.0\n"
        "#\n"
        "# SPDX-License-Identifier: Apache-2.0\n"
        "# *******************************************************************************\n"
        "# Generated from known_good.json\n"
        "# Do not edit manually - use scripts/known_good/update_module_from_known_good.py\n\n"
    )
    blocks = ['sbom_ext = use_extension("@score_sbom//:extensions.bzl", "sbom_metadata")']
    blocks.extend(f'sbom_ext.track_module(name = "{name}")' for name in tracked)
    blocks.append('use_repo(sbom_ext, "sbom_metadata")')
    return header + "\n".join(blocks) + "\n"


LICENSE_HEADER = (
    "# *******************************************************************************\n"
    "# Copyright (c) 2025 Contributors to the Eclipse Foundation\n"
    "#\n"
    "# See the NOTICE file(s) distributed with this work for additional\n"
    "# information regarding copyright ownership.\n"
    "#\n"
    "# This program and the accompanying materials are made available under the\n"
    "# terms of the Apache License Version 2.0 which is available at\n"
    "# https://www.apache.org/licenses/LICENSE-2.0\n"
    "#\n"
    "# SPDX-License-Identifier: Apache-2.0\n"
    "# *******************************************************************************\n"
    "\n"
)


# The 'do not edit' banner naming the generator, for a generated file. It carries no timestamp,
# so regenerating from an unchanged known_good.json leaves the generated files unchanged.
GENERATED_BANNER = (
    "# Generated from known_good.json\n"
    "# Do not edit manually - use scripts/known_good/update_module_from_known_good.py"
    " --known known_good.json --output-dir-modules bazel_common\n"
    "\n"
)


def generate_docs_bundles_content(known_good: KnownGood) -> str:
    """Generate docs_bundles.bzl: the docs() bundle mounts for the combined docs site.

    Unlike the other generated artifacts this one spans every group, since ref_int builds a
    single Sphinx site: each group's modules mount under that group's section (see
    DOCS_SECTION_BY_GROUP). Whether a module is mounted follows its docs setting, whose default
    depends on the group: target_sw modules opt out with ``"docs": {"enabled": false}``, tooling
    modules opt in with ``"docs": {"enabled": true}``.

    Args:
            known_good: Parsed known_good.json.

    Returns:
            Content of docs_bundles.bzl
    """
    entries: List[str] = []
    mounted_by: Dict[str, str] = {}

    for group_name, group_modules in known_good.modules.items():
        section = DOCS_SECTION_BY_GROUP.get(group_name)

        for module in group_modules.values():
            if not module.docs.enabled:
                continue

            if section is None:
                raise SystemExit(
                    f"Module {module.name} is in group '{group_name}', which has no docs section. "
                    f"Add it to DOCS_SECTION_BY_GROUP in {Path(__file__).name} (alongside a matching "
                    f'docs/<section>/index.rst), or set \'"docs": {{"enabled": false}}\' for the group\'s modules.'
                )

            bundle = module.docs.bundle or f"@{module.name}//:docs_bundle"
            mount_at = module.docs.mount_at or f"{section}/{module.name}"

            if mount_at in mounted_by:
                raise SystemExit(
                    f"Modules {mounted_by[mount_at]} and {module.name} both mount their docs at "
                    f"'{mount_at}'. Give one an explicit 'docs.mount_at'."
                )
            mounted_by[mount_at] = module.name

            lines = ["    {", f'        "bundle": "{bundle}",', f'        "mount_at": "{mount_at}",']
            lines.append("    },")
            entries.append("\n".join(lines) + "\n")

    if not entries:
        raise SystemExit("No modules to mount: no module in known_good.json has its docs mounted")

    return (
        LICENSE_HEADER
        + GENERATED_BANNER
        + "# Documentation bundle mounts for the docs() macro in the root BUILD file.\n"
        "DOCS_BUNDLES = [\n" + "".join(entries) + "]\n"
    )


def generate_file_content(
    args: argparse.Namespace,
    modules: List[Module],
    repo_commit_dict: Dict[str, str],
    file_type: str = "module",
) -> str:
    """Generate the complete content for score_modules.MODULE.bazel."""
    header = LICENSE_HEADER + GENERATED_BANNER
    if file_type == "module":
        if args.override_type == "git":
            blocks = generate_git_override_blocks(modules, repo_commit_dict)
        else:
            header += "# Note: This file uses local_path overrides. Ensure that local paths are set up correctly.\n\n"
            blocks = generate_local_override_blocks(modules)
    else:
        raise ValueError(f"Invalid file_type: {file_type}")

    if not blocks:
        raise SystemExit("No valid modules to generate git_override blocks")

    return header + "\n".join(blocks)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate score_modules.MODULE.bazel file(s) from known_good.json",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate MODULE.bazel from known_good.json
  python3 scripts/known_good/update_module_from_known_good.py

  # Use a custom input file (generates score_modules_{group}.MODULE.bazel for each group)
  python3 scripts/known_good/update_module_from_known_good.py \\
      --known custom_known_good.json

  # Specify output directory for grouped modules
  python3 scripts/known_good/update_module_from_known_good.py \\
      --output-dir-modules ./bazel_modules

  # Preview without writing
  python3 scripts/known_good/update_module_from_known_good.py --dry-run

Note:
  - Generates score_modules_{group}.MODULE.bazel for each group
  - Generates docs_bundles.bzl once, covering every group's documentation mounts
  - To override repository commits, use scripts/known_good/override_known_good_repo.py first.
        """,
    )
    parser.add_argument(
        "--known",
        default=Path(__file__).parents[2] / "known_good.json",
        help="Path to known_good.json (default: known_good.json in repo root)",
    )
    parser.add_argument(
        "--output-dir-modules",
        default=Path(__file__).parents[2] / "bazel_common",
        help="Output directory for grouped structure files (default: bazel_common in repo root)",
    )
    parser.add_argument(
        "--output-dir-docs-bundles",
        default=Path(__file__).parents[2] / "bazel_common",
        help="Output directory for docs_bundles.bzl (default: bazel_common in repo root)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print generated content instead of writing to file",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose logging")
    parser.add_argument(
        "--repo-override",
        action="append",
        help="Override commit for a specific repo (format: <REPO_URL>@<COMMIT_SHA>)",
    )
    parser.add_argument(
        "--override-type",
        choices=["local_path", "git"],
        default="git",
        help="Type of override to use (default: git)",
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.INFO)

    known_path = os.path.abspath(args.known)

    if not os.path.exists(known_path):
        raise SystemExit(f"known_good.json not found at {known_path}")

    # Parse repo overrides
    repo_commit_dict = {}
    if args.repo_override:
        repo_pattern = re.compile(r"https://[a-zA-Z0-9.-]+/[a-zA-Z0-9._/-]+\.git@[a-fA-F0-9]{7,40}$")
        for entry in args.repo_override:
            if not repo_pattern.match(entry):
                raise SystemExit(
                    f"Invalid --repo-override format: {entry}\n"
                    "Expected format: https://github.com/org/repo.git@<commit_sha>"
                )
            repo_url, commit_hash = entry.split("@", 1)
            repo_commit_dict[repo_url] = commit_hash

    # Load known_good.json
    try:
        known_good = load_known_good(Path(known_path))
    except FileNotFoundError as e:
        raise SystemExit(f"ERROR: {e}")
    except ValueError as e:
        raise SystemExit(f"ERROR: {e}")

    if not known_good.modules:
        raise SystemExit("No modules found in known_good.json")

    # Generate files based on structure (flat vs grouped)
    output_dir_modules = os.path.abspath(args.output_dir_modules)
    os.makedirs(output_dir_modules, exist_ok=True)

    generated_files = []
    total_module_count = 0

    for group_name, group_modules in known_good.modules.items():
        modules = list(group_modules.values())

        if not modules:
            logging.warning(f"Skipping empty group: {group_name}")
            continue

        # Determine output filename: score_modules_{group}.MODULE.bazel
        output_filename = f"score_modules_{group_name}.MODULE.bazel"

        output_path_modules = os.path.join(output_dir_modules, output_filename)

        # Generate file content of MODULE files
        content_module = generate_file_content(args, modules, repo_commit_dict, file_type="module")

        if args.dry_run:
            print(f"\nDry run: would write to {output_path_modules}\n")
            print("---- BEGIN GENERATED CONTENT FOR MODULE ----")
            print(content_module)
            print("---- END GENERATED CONTENT FOR MODULE ----")
            print(f"\nGenerated {len(modules)} {args.override_type}_override entries for group '{group_name}'")
        else:
            with open(output_path_modules, "w", encoding="utf-8") as f:
                f.write(content_module)
            generated_files.append(output_path_modules)
            total_module_count += len(modules)
            print(f"Generated {output_path_modules} with {len(modules)} {args.override_type}_override entries")

    # Generate score_sbom.MODULE.bazel once, covering the target_sw modules tracked in the SBOM.
    content_sbom = generate_sbom_module_content(known_good)
    output_path_sbom = os.path.join(output_dir_modules, "score_sbom.MODULE.bazel")

    if args.dry_run:
        print(f"\nDry run: would write to {output_path_sbom}\n")
        print("---- BEGIN GENERATED CONTENT FOR SBOM ----")
        print(content_sbom)
        print("---- END GENERATED CONTENT FOR SBOM ----")
    else:
        with open(output_path_sbom, "w", encoding="utf-8") as f:
            f.write(content_sbom)
        generated_files.append(output_path_sbom)
        print(f"Generated {output_path_sbom}")

    # Generate docs_bundles.bzl once, covering every group's documentation mounts.
    content_docs_bundles = generate_docs_bundles_content(known_good)
    output_dir_docs_bundles = os.path.abspath(args.output_dir_docs_bundles)
    output_path_docs_bundles = os.path.join(output_dir_docs_bundles, "docs_bundles.bzl")

    if args.dry_run:
        print(f"\nDry run: would write to {output_path_docs_bundles}\n")
        print("---- BEGIN GENERATED CONTENT FOR DOCS BUNDLES ----")
        print(content_docs_bundles)
        print("---- END GENERATED CONTENT FOR DOCS BUNDLES ----")
    else:
        os.makedirs(output_dir_docs_bundles, exist_ok=True)
        with open(output_path_docs_bundles, "w", encoding="utf-8") as f:
            f.write(content_docs_bundles)
        generated_files.append(output_path_docs_bundles)
        print(f"Generated {output_path_docs_bundles}")

    if not args.dry_run and generated_files:
        print(f"\nSuccessfully generated {len(generated_files)} file(s) with {total_module_count} total modules")


if __name__ == "__main__":
    main()
