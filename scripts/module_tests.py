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
"""Run a known_good module's own unit tests against the dependency set ref_int resolves.

  run <module>      test <module> at its known_good commit with those versions forced
  codeql <module>   run <module>'s //quality/static_analysis:codeql target the same way
                    (--database-only: only the traced build into a CodeQL database, no queries)
  lint <module>     build the SARIF reports of <module>'s --config=lint the same way
  list-static-analysis-modules  print the codeql and lint job matrices as GitHub Actions outputs
  report <dir>      write the verification report's unit test, coverage and static analysis summaries

Every module in the module's dependency graph that ref_int also resolves is pinned with
``--override_module``, pointing at ref_int's own fetched copy (so ref_int's patches come along);
ones ref_int cannot fetch, or that only the module's own versions of other modules depend on, are
reported as not pinned. ``bazel_common/unified.bazelrc`` and the
module's ``extra_test_config`` are layered over the module's .bazelrc. The only edits to the module
are one ``include()`` of ref_int's ``unified_toolchains.MODULE.bazel``, as toolchains can only be
defined in MODULE files, and a ``bazel_dep`` raising score_devcontainer to its known_good version.
"""

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from known_good.models.known_good import load_known_good
from quality_runners import STATUS_LABELS, append_to_step_summary, generate_markdown_report, with_status

REF_INT = Path(__file__).resolve().parents[1]
UNIFIED_RC = REF_INT / "bazel_common" / "unified.bazelrc"
UNIFIED_TOOLCHAINS = REF_INT / "bazel_common" / "unified_toolchains.MODULE.bazel"
# Bazel's per-target result lines, e.g. "//score/foo:bar_test   FAILED in 2.1s".
STATUS_LINE = re.compile(r"^(//\S+|@\S+)\s+(FAILED TO BUILD|FAILED|TIMEOUT|NO STATUS|INCOMPLETE|FLAKY)\b", re.M)


def bazel(args: list[str], cwd: Path = REF_INT, env: dict | None = None) -> subprocess.CompletedProcess:
    print("+ bazel " + " ".join(args), file=sys.stderr, flush=True)
    return subprocess.run(["bazel", *args], cwd=cwd, env=env, text=True, stdout=subprocess.PIPE)


def streamed(command: list[str], cwd: Path, env: dict) -> tuple[int, str]:
    """Run a command, echoing its output live (the test run takes too long to stay silent)."""
    print("+ " + " ".join(command), file=sys.stderr, flush=True)
    lines = []
    with subprocess.Popen(
        command, cwd=cwd, env=env, text=True, errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    ) as proc:
        for line in proc.stdout:
            print(line, end="", flush=True)
            lines.append(line)
    return proc.returncode, "".join(lines)


def graph_modules(graph: dict) -> set[str]:
    """Every module name in a ``bazel mod graph --output=json`` dump."""
    names, stack = set(), [graph]
    while stack:
        node = stack.pop()
        for dep in node.get("dependencies", []) + node.get("indirectDependencies", []):
            names.add(dep["name"])
            stack.append(dep)
    return names - {"bazel_tools"}


def graph_deps(graph: dict) -> dict[str, set[str]]:
    """Each module's direct dependencies in a ``bazel mod graph --output=json`` dump."""
    deps, stack = {}, [graph]
    while stack:
        node = stack.pop()
        children = node.get("dependencies", []) + node.get("indirectDependencies", [])
        if not node.get("unexpanded"):  # a repeated module lists its deps only once
            deps.setdefault(node["name"], set()).update(child["name"] for child in children)
        stack.extend(children)
    return deps


def reached_pins(root: str, own_graph: dict, ref_graph: dict, pinned: set[str]) -> set[str]:
    """The pinned modules ``root`` still depends on once they come in ref_int's versions.

    A pinned module brings the dependencies of ref_int's version, so a module only the module's own
    versions needed leaves the graph, and Bazel rejects an override of a module not in it.
    """
    own, ref = graph_deps(own_graph), graph_deps(ref_graph)
    seen, stack = set(), [root]
    while stack:
        name = stack.pop()
        if name not in seen:
            seen.add(name)
            stack.extend((ref if name in pinned else own).get(name, ()))
    return pinned & seen


def mod_graph(cwd: Path, env: dict | None = None, lockfile_mode: str = "update") -> dict:
    result = bazel(["mod", "graph", "--output=json", f"--lockfile_mode={lockfile_mode}"], cwd, env)
    if result.returncode:
        sys.exit(f"bazel mod graph failed in {cwd}")
    return json.loads(result.stdout)


def fetch(names: set[str]) -> dict[str, Path]:
    """Fetch modules in ref_int and return where their sources landed.

    Fetching in ref_int's context applies its ``git_override`` / ``single_version_override``
    (including the known_good.json patches) automatically. A repo that fails to fetch (e.g. a dead
    mirror of a module no build ever touches) is just missing from the result instead of failing
    the run. ``multiple_version_override`` is not supported: its repos are named
    ``<name>+<version>`` and are not found here.
    """
    bazel(["fetch", "--keep_going", "--lockfile_mode=error", *(f"--repo=@@{n}+" for n in sorted(names))])
    external = Path(bazel(["info", "output_base"]).stdout.strip()) / "external"
    found = {}
    for name in names:
        # ponytail: "<name>+" is bzlmod's canonical name; a few built-ins (platforms) have none.
        for repo in (external / f"{name}+", external / name):
            if (repo / "MODULE.bazel").is_file():
                found[name] = repo.resolve()
                break
    return found


def override_rc(paths: dict[str, Path], extra_test_config: list[str] = ()) -> str:
    """Pin each module to its path; the module's ``extra_test_config`` flags follow as build flags."""
    rc = "".join(f"common --override_module={name}={paths[name]}\n" for name in sorted(paths))
    return rc + "".join(f"build --{flag}\n" for flag in extra_test_config)


def coverage_args(
    test_args: list[str],
    langs: list[str],
    excludes: list[str] = (),
    *,
    enabled: bool = True,
    module: str = "",
    nocache_test_results: bool = False,
) -> list[str]:
    """The module's own test args with ref_int's unified config added before any ``--``.

    Modules awaiting coverage_tool integration run their unit tests without coverage.
    ``excludes`` (the module's ``exclude_test_targets``) become negative patterns after ``--``.
    ``nocache_test_results`` re-runs every test instead of reusing cached results (full_clean).
    """
    # Coverage modules provide their own instrumented toolchain (Kyron keeps GCC for C++).
    # Share the integration platform and fallback toolchain without forcing unified Clang.
    ours = ["--config=unified-base" if enabled else "--config=unified"]
    if enabled:
        ours.extend(["--build_tests_only", "--config=llvm_cov"])
    if "rust" in langs:
        ours.append("--config=unified-rust")
    split = test_args.index("--") if "--" in test_args else len(test_args)
    flags = test_args[:split]
    if enabled:
        # The module's llvm_cov config chooses the coverage toolchain and instrumentation.
        # Regular test presets select GCC or sanitizers and can override or conflict with it.
        flags = [
            arg
            for arg in flags
            if arg not in ("--config=score-linux-x86_64", "--config=x86_64-linux", "--config=asan_ubsan_lsan")
        ]
    targets = list(test_args[split + 1 :])
    if enabled and module == "score_baselibs":
        targets.extend(
            [
                # This library interposes __cxa_allocate_exception; ld.lld rejects the
                # duplicate definition from the statically linked C++ runtime.
                "-//score/language/safecpp/aborts_upon_exception/...",
                # The static mock fails gMock's leak check with static linking; the module
                # release's own Coverage CI excludes this test too.
                "-//score/os/linux/utils/test:network_interface_test",
            ]
        )
    targets.extend(f"-{target}" for target in excludes)
    separator = ["--"] if targets else []
    return [
        "coverage" if enabled else "test",
        "--lockfile_mode=update",
        *(["--nocache_test_results"] if nocache_test_results else []),
        *flags,
        *ours,
        *separator,
        *targets,
    ]


def _status(case: ET.Element) -> str:
    if case.find("failure") is not None or case.find("error") is not None:
        return "failed"
    return "skipped" if case.find("skipped") is not None or case.get("status") == "notrun" else "passed"


def count_testcases(tests_dir: Path) -> dict[str, int]:
    """passed/failed/skipped/total over every testcase in a module report's test.xml files."""
    counts = Counter(_status(case) for xml in tests_dir.glob("**/test.xml") for case in ET.parse(xml).iter("testcase"))
    return {key: counts[key] for key in ("passed", "failed", "skipped")} | {"total": counts.total()}


def lcov_percentages(lcov: Path) -> dict[str, str]:
    """lines/functions/branches hit ratios summed over an lcov tracefile; "" where nothing is found."""
    totals = dict.fromkeys(("LF", "LH", "FNF", "FNH", "BRF", "BRH"), 0)
    for line in lcov.read_text(errors="replace").splitlines():
        key, _, value = line.partition(":")
        if key in totals and value.isdigit():
            totals[key] += int(value)

    def ratio(found: str, hit: str) -> str:
        return f"{100 * totals[hit] / totals[found]:.1f}%" if totals[found] else ""

    return {"lines": ratio("LF", "LH"), "functions": ratio("FNF", "FNH"), "branches": ratio("BRF", "BRH")}


def _setup_working_dir(work: Path, name: str) -> tuple[Path, Path]:
    """Fresh module workspace and report dir under ``work``."""
    workspace, out = work / name, work / "reports" / name
    shutil.rmtree(workspace, ignore_errors=True)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    return workspace, out


def _copy_fetch_module(name: str, workspace: Path) -> None:
    """Copy ref_int's fetched (and patched) copy of the module into ``workspace``."""
    source = fetch({name}).get(name)
    if source is None:
        sys.exit(f"could not fetch {name} in ref_int")
    shutil.copytree(source, workspace, symlinks=True)


def _append_unified_toolchain(workspace: Path) -> None:
    shutil.copy(UNIFIED_TOOLCHAINS, workspace)
    module_file = workspace / "MODULE.bazel"
    module_file.chmod(0o644)  # read-only when copied from Bazel's repo cache
    with module_file.open("a") as f:
        f.write(f'\ninclude("//:{UNIFIED_TOOLCHAINS.name}")\n')


def _apply_extra_dependency_overrides(workspace: Path, devcontainer_version: str) -> None:
    """Raise dependencies the module's own graph cannot resolve as is.

    The module's own graph is resolved before any ref_int pin applies. score_devcontainer 1.11.1
    (from score_docs_as_code 8.3.0) had its tag re-pushed, so its archive fails the registry
    checksum. A module that depends on it itself gets a single_version_override (a second bazel_dep
    is an error); otherwise a bazel_dep lets MVS raise it, as an override errors when the module is
    not in the graph.
    """
    module_file = workspace / "MODULE.bazel"
    if re.search(r'bazel_dep\(\s*name\s*=\s*"score_devcontainer"', module_file.read_text()):
        line = f'single_version_override(module_name = "score_devcontainer", version = "{devcontainer_version}")\n'
    else:
        line = f'bazel_dep(name = "score_devcontainer", version = "{devcontainer_version}", dev_dependency = True)\n'
    with module_file.open("a") as f:
        f.write(line)


def normalize_lcov(text: str, module: str) -> str:
    """Rebase coverage_tool's canonical paths into ref_int's external module namespace."""
    lines = []
    for line in text.splitlines():
        if line.startswith("SF:"):
            path = line[3:]
            if path.startswith("/"):
                raise ValueError(f"{module}: coverage source must be repository-relative: {path}")
            if path.startswith("../"):
                path = "external/" + path[3:]
            if not path.startswith("external/"):
                path = f"external/{module}+/{path}"
            parts = path.split("/")
            if len(parts) < 3 or any(part in ("", ".", "..", "_virtual_includes") for part in parts):
                raise ValueError(f"{module}: coverage source is not canonical: {path}")
            if parts[1] == "_main":
                parts[1] = f"{module}+"
            line = "SF:" + "/".join(parts)
        lines.append(line)
    return "\n".join(lines) + "\n" if lines else ""


def combine_reports(reports: Path, modules: list[str], output: Path) -> None:
    """Combine available module reports, leaving absent measurements unavailable."""
    chunks = []
    for module in sorted(modules):
        report = reports / module / "coverage" / "coverage_report.dat"
        if report.is_file():
            chunks.append(report.read_text(encoding="utf-8"))
        else:
            print(f"::warning::{module}: no documentation coverage report available")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("".join(chunk.rstrip("\n") + "\n" for chunk in chunks), encoding="utf-8")


def _collect_coverage(workspace: Path, out: Path, env: dict) -> int:
    # Export through coverage_tool's public CLI. It owns the backend's report packaging;
    # ref_int only translates the exported source identities into its workspace context.
    # Threshold zero collects evidence without adding a new percentage gate to module tests.
    result = bazel(
        [
            "run",
            "--lockfile_mode=update",
            "@score_coverage//:generate_coverage_html",
            "--",
            "--testlogs-subdir=",
            "--archive-dir",
            str(out / "coverage"),
        ],
        workspace,
        {**env, "COVERAGE_THRESHOLD": "0"},
    )
    print(result.stdout)
    if result.returncode:
        return result.returncode
    lcov = out / "coverage" / "coverage_report.dat"
    lcov.write_text(normalize_lcov(lcov.read_text(encoding="utf-8"), out.name), encoding="utf-8")
    return 0


def _write_summary(
    name: str,
    out: Path,
    exit_code: int,
    log: str,
    *,
    no_tests: bool,
    pinned: dict,
    unpinned: list[str],
    dropped: list[str],
) -> None:
    failed = STATUS_LINE.findall(log)
    summary = [f"## {name}: bazel exit code {exit_code}", ""]
    summary += [f"- `{target}` {status}" for target, status in failed]
    if no_tests:
        summary.append("- no test was executed: all skipped or the build failed, see the job log")
    elif exit_code and not failed:
        summary.append("- no per-target results: the build or analysis failed, see the job log")
    if unpinned:
        summary.append(f"- not pinned (ref_int could not fetch them): {', '.join(unpinned)}")
    if dropped:
        summary.append(f"- not pinned (no longer in the graph with ref_int's versions): {', '.join(dropped)}")
    summary.append(f"- {len(pinned)} modules pinned to ref_int's versions (overrides.bazelrc)")
    text = "\n".join(summary) + "\n"
    (out / "summary.md").write_text(text)
    print(text)
    append_to_step_summary(text)


def _collect_dependable_element_docs(workspace: Path, out: Path, targets: list[str], env: dict) -> None:
    """Build the module's dependable element sphinx targets and keep their HTML for the main docs.

    The main docs build cannot depend on them via Bazel (docs_as_code only takes docs()/docs_bundle
    labels as external needs), so the HTML travels as part of the module report instead. A failure
    here is reported but does not fail the module's tests.
    """
    if not targets:
        return
    code, _ = streamed(["bazel", "build", "--keep_going", *targets], workspace, env)
    for target in targets:
        package, name = target.removeprefix("//").split(":")
        html = workspace / "bazel-bin" / package / name / "html"
        if code != 0 or not html.is_dir():
            print(f"WARNING: no HTML for {target}", file=sys.stderr)
            continue
        shutil.copytree(html, out / "dependable_element_docs" / name, symlinks=False, dirs_exist_ok=True)


def _prepare_module(module, known, work: Path):
    """The module as root workspace with ref_int's versions pinned.

    Returns the workspace, its report dir, the environment for the bazel wrapper and the
    pinned/unpinned/dropped modules.
    """
    # ref_int's committed lock plus --lockfile_mode=error make this the same set in every job.
    ref_graph = mod_graph(REF_INT, None, "error")
    resolved = graph_modules(ref_graph)

    workspace, out = _setup_working_dir(work, module.name)
    _copy_fetch_module(module.name, workspace)
    _append_unified_toolchain(workspace)
    _apply_extra_dependency_overrides(workspace, known.tooling["score_devcontainer"].version)

    # Every bazel call in the module goes through this wrapper, so they all see the overrides and
    # the unified config. Its own output base keeps
    # the overrides, which point into ref_int's output base, from pointing at the module's own repos
    # when ~/.bazelrc sets a shared one (setup-bazel does).
    rc = work / f"{module.name}.overrides.bazelrc"
    rc.write_text("")  # empty while the module's own graph is read
    wrapper = work / "bin" / "bazel"
    wrapper.parent.mkdir(parents=True, exist_ok=True)
    startup = [f"--output_base={work / 'output_base' / module.name}", f"--bazelrc={UNIFIED_RC}", f"--bazelrc={rc}"]
    wrapper.write_text(f'#!/bin/sh\nexec {shlex.quote(shutil.which("bazel"))} {shlex.join(startup)} "$@"\n')
    wrapper.chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{wrapper.parent}{os.pathsep}{os.environ['PATH']}",
        # Overrules the module's own .bazelversion: the module is tested with ref_int's Bazel.
        "USE_BAZEL_VERSION": (REF_INT / ".bazelversion").read_text().strip(),
    }

    # ponytail: single pass; modules that only enter the graph once these overrides apply stay
    # unpinned. Repeat until the set is stable if that ever matters.
    # Yanked versions in the module's own (unpinned) graph do not matter: only the module names are
    # used, and the test run below gets ref_int's versions.
    own_graph = mod_graph(workspace, {**env, "BZLMOD_ALLOW_YANKED_VERSIONS": "all"})
    shared = (graph_modules(own_graph) & resolved) - {module.name}
    fetched = fetch(shared)
    unpinned = sorted(shared - set(fetched))
    reached = reached_pins(module.name, own_graph, ref_graph, set(fetched))
    pinned = {name: path for name, path in fetched.items() if name in reached}
    dropped = sorted(set(fetched) - reached)
    rc.write_text(override_rc(pinned, module.metadata.extra_test_config))
    shutil.copy(rc, out / "overrides.bazelrc")
    return workspace, out, env, pinned, unpinned, dropped


def run(args: argparse.Namespace) -> int:
    known = load_known_good(REF_INT / "known_good.json")
    module = known.target_sw.get(args.module)
    if module is None:
        sys.exit(f"{args.module} is not a target_sw module in known_good.json")
    workspace, out, env, pinned, unpinned, dropped = _prepare_module(module, known, args.work_dir.resolve())

    command = coverage_args(
        module.metadata.test_args,
        module.metadata.langs,
        module.metadata.exclude_test_targets,
        enabled=module.metadata.coverage,
        module=module.name,
        nocache_test_results=args.nocache_test_results,
    )
    exit_code, log = streamed(["bazel", *command], workspace, env)

    results = list((workspace / "bazel-testlogs").glob("**/test.xml"))
    for xml in results:
        dest = out / "tests" / xml.relative_to(workspace / "bazel-testlogs")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(xml, dest)
    # Bazel exits 0 when every test is skipped (e.g. all incompatible with the platform).
    no_tests = not results
    exit_code = exit_code or int(no_tests)
    if module.metadata.coverage:
        coverage_exit = _collect_coverage(workspace, out, env)
        exit_code = exit_code or coverage_exit
    _collect_dependable_element_docs(workspace, out, module.metadata.dependable_element_docs, env)
    (out / "result.json").write_text(json.dumps({"exit_code": exit_code}) + "\n")
    _write_summary(
        module.name, out, exit_code, log, no_tests=no_tests, pinned=pinned, unpinned=unpinned, dropped=dropped
    )
    return exit_code


CODEQL_TARGET = "//quality/static_analysis:codeql"
LINT_CONFIG = "lint"
# The statically linked hermetic GCC cannot be traced by CodeQL, ref_int's LLVM toolchain can.
LLVM_TOOLCHAIN = "--extra_toolchains=@unified_llvm_toolchain//:cc-toolchain-x86_64-linux"
# Status of a CodeQL run with --database-only: the traced build worked, no query was evaluated.
DATABASE_ONLY_LABEL = "✅ database only"


def sarif_findings(reports: list[Path]) -> int:
    """Results in the SARIF files; empty reports (nothing linted) count as none."""
    total = 0
    for report in reports:
        try:
            runs = json.loads(report.read_text(encoding="utf-8")).get("runs", [])
        except json.JSONDecodeError:
            continue
        total += sum(len(run.get("results", [])) for run in runs)
    return total


def test_configs(module) -> list[str]:
    """The module's own test configs without sanitizers."""
    split = module.metadata.test_args.index("--") if "--" in module.metadata.test_args else None
    return [
        arg.removeprefix("--config=")
        for arg in module.metadata.test_args[:split]
        if arg.startswith("--config=") and arg != "--config=asan_ubsan_lsan"
    ]


def codeql_command(module, wrapper: Path, results: Path, database: Path | None = None) -> list[str]:
    """Run the module's CodeQL target; its traced build gets ref_int's platform and LLVM toolchain.

    With ``database``, only the traced build into that CodeQL database runs, no query.
    """
    configs = [*test_configs(module), "unified-base"]
    if "rust" in module.metadata.langs:
        configs.append("unified-rust")
    return [
        "bazel",
        "run",
        "--lockfile_mode=update",
        CODEQL_TARGET,
        "--",
        # Bazelisk puts the real bazel first on PATH, so the nested build must use the wrapper explicitly.
        f"--bazel={wrapper}",
        *(f"--build-config={config}" for config in configs),
        f"--bazel-arg={LLVM_TOOLCHAIN}",
        f"--output-dir={results}",
        f"--output-prefix={module.name}",
        *([f"--database={database}", "--phase=create-database"] if database else []),
    ]


def lint_query(module) -> str:
    """C++, Rust and Python rule targets below the module's code root that a wildcard build builds, without tests."""
    selected = f'kind("^(cc|rust|py)_", {module.metadata.code_root_path}'
    selected += "".join(f" - {target}" for target in module.metadata.exclude_test_targets) + ")"
    manual = rf'attr(tags, "[\[ ]manual[,\]]", {selected})'
    return f"{selected} except attr(testonly, 1, {selected}) except {manual}"


def lint_command(module, targets_file: Path) -> list[str]:
    """Build the SARIF reports of the module's lint config without failing on findings."""
    return [
        "bazel",
        "build",
        "--lockfile_mode=update",
        "--keep_going",
        "--skip_incompatible_explicit_targets",
        *(f"--config={config}" for config in test_configs(module)),
        f"--config={LINT_CONFIG}",
        "--output_groups=rules_lint_machine",
        "--@aspect_rules_lint//lint:fail_on_violation=false",
        f"--target_pattern_file={targets_file}",
    ]


def copy_lint_reports(bazel_out: Path, dest: Path) -> int:
    """Copy the per-target rules_lint reports; the docs build reads, merges and de-duplicates them."""
    reports = sorted(bazel_out.rglob("*.AspectRulesLint*.report"))
    for report in reports:
        target = dest / report.relative_to(bazel_out)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(report, target)
    return len(reports)


def static_analysis_dir(out: Path, module) -> Path:
    """docs-as-code reads SARIF below static-analysis-report/<repository>/ relative to that repository."""
    return out / "static_analysis" / f"{module.name}+"


def _target_module(args: argparse.Namespace, tool: str):
    known = load_known_good(REF_INT / "known_good.json")
    module = known.target_sw.get(args.module)
    if module is None:
        sys.exit(f"{args.module} is not a target_sw module in known_good.json")
    if tool not in module.metadata.static_analysis:
        sys.exit(f"{args.module} has no {tool} in its static_analysis metadata in known_good.json")
    return known, module


def _write_result(out: Path, tool: str, exit_code: int, findings: int | None, analyzed: bool = True) -> None:
    result = {"exit_code": exit_code, "findings": findings, "analyzed": analyzed}
    (out / f"{tool}_result.json").write_text(json.dumps(result) + "\n")


def _pinning_summary(pinned: dict, unpinned: list[str], dropped: list[str]) -> list[str]:
    summary = [f"- not pinned (ref_int could not fetch them): {', '.join(unpinned)}"] if unpinned else []
    if dropped:
        summary.append(f"- not pinned (no longer in the graph with ref_int's versions): {', '.join(dropped)}")
    return summary + [f"- {len(pinned)} modules pinned to ref_int's versions (overrides.bazelrc)"]


def codeql(args: argparse.Namespace) -> int:
    """Run the module's CodeQL target as root workspace, like ``run`` with ref_int's versions."""
    known, module = _target_module(args, "codeql")
    work = args.work_dir.resolve()
    workspace, out, env, pinned, unpinned, dropped = _prepare_module(module, known, work)
    # Nested bazel calls of the analysis do not pass a lockfile mode, a module's own .bazelrc may set error.
    with (work / f"{module.name}.overrides.bazelrc").open("a") as rc:
        rc.write("common --lockfile_mode=update\n")

    results = out / "codeql"
    if args.database_only:
        # Outside the reports, which are uploaded; removed again, it is only built to check the setup.
        database = work / f"{module.name}.codeql_db"
        exit_code, _ = streamed(codeql_command(module, work / "bin" / "bazel", results, database), workspace, env)
        shutil.rmtree(database, ignore_errors=True)
        _write_result(out, "codeql", exit_code, None, analyzed=False)
        summary = [f"## {module.name}: CodeQL database exit code {exit_code}", ""]
        summary += ["- database only: the traced build was checked, no query was evaluated"]
        append_to_step_summary("\n".join(summary + _pinning_summary(pinned, unpinned, dropped)) + "\n")
        return exit_code

    exit_code, _ = streamed(codeql_command(module, work / "bin" / "bazel", results), workspace, env)
    sarif = results / f"{module.name}.sarif"
    findings = 0
    if sarif.is_file():
        findings = sarif_findings([sarif])
        target = static_analysis_dir(out, module) / "codeql.sarif"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(sarif, target)
    else:
        exit_code = exit_code or 1
    _write_result(out, "codeql", exit_code, findings)
    summary = [f"## {module.name}: CodeQL exit code {exit_code}", "", f"- {findings} findings (dependencies included)"]
    summary += _pinning_summary(pinned, unpinned, dropped)
    integrity = results / "analysis_reports" / module.name / "database_integrity_report.md"
    if integrity.is_file():
        summary += ["", integrity.read_text(encoding="utf-8")]
    append_to_step_summary("\n".join(summary) + "\n")
    return exit_code


def lint(args: argparse.Namespace) -> int:
    """Build the SARIF reports of the module's lint config as root workspace, like ``run``."""
    known, module = _target_module(args, "lint")
    workspace, out, env, pinned, unpinned, dropped = _prepare_module(module, known, args.work_dir.resolve())

    query = bazel(["query", "--lockfile_mode=update", lint_query(module), "--output=label"], workspace, env)
    if query.returncode:
        sys.exit(f"bazel query for the lint targets of {module.name} failed")
    targets_file = out / "lint_targets.txt"
    targets = query.stdout.split()
    targets_file.write_text("".join(f"{label}\n" for label in targets), encoding="utf-8")
    exit_code, _ = streamed(lint_command(module, targets_file), workspace, env)

    reports_dir = static_analysis_dir(out, module) / "lint"
    reports = copy_lint_reports((workspace / "bazel-out").resolve(), reports_dir)
    findings = sarif_findings(list(reports_dir.rglob("*.report")))
    _write_result(out, "lint", exit_code, findings)
    summary = [f"## {module.name}: lint exit code {exit_code}", ""]
    summary += [f"- {len(targets)} targets, {reports} reports, {findings} findings (dependencies included)"]
    summary += _pinning_summary(pinned, unpinned, dropped)
    append_to_step_summary("\n".join(summary) + "\n")
    return exit_code


def static_analysis_row(reports: Path, tools: list[str]) -> dict:
    """One status per analysis; a missing result (the job never got that far) counts as failed."""
    row, failed = {}, False
    for tool in tools:
        result_file = reports / f"{tool}_result.json"
        result = json.loads(result_file.read_text()) if result_file.is_file() else {"exit_code": 1}
        failed = failed or result["exit_code"] != 0
        if result["exit_code"]:
            row[tool] = STATUS_LABELS["FAILED"]
        else:
            row[tool] = STATUS_LABELS["pass"] if result.get("analyzed", True) else DATABASE_ONLY_LABEL
    return row | {"exit_code": int(failed)}


def collect_static_analysis(reports: Path, modules: list[str], output: Path) -> None:
    """Hand the modules' SARIF to the docs build, one ``<module>+/`` folder each."""
    shutil.rmtree(output, ignore_errors=True)
    output.mkdir(parents=True)
    for module in modules:
        source = reports / module / "static_analysis"
        if source.is_dir():
            shutil.copytree(source, output, dirs_exist_ok=True)


def list_static_analysis_modules(_args: argparse.Namespace) -> int:
    """Print the codeql and lint job matrices as GitHub Actions step outputs.

    A module is in a tool's list when its known_good.json metadata names the tool in
    ``static_analysis``. When no module does, the list is empty (``[]``), never missing, so the
    workflow still gets valid outputs and simply skips that job.
    """
    modules = load_known_good(REF_INT / "known_good.json").target_sw.values()
    for tool in ("codeql", "lint"):
        names = sorted(module.name for module in modules if tool in module.metadata.static_analysis)
        print(f"{tool}={json.dumps(names, separators=(',', ':'))}")
    return 0


def report(args: argparse.Namespace) -> int:
    """Write the verification report's unit test, coverage and static analysis summaries.

    A module without a report (its run never got that far) is listed as failed, not left out.
    """
    known = load_known_good(REF_INT / "known_good.json")
    unit_tests, coverage, static_analysis = {}, {}, {}
    for module in known.target_sw.values():
        reports = args.reports_dir / module.name
        result_file = reports / "result.json"
        result = json.loads(result_file.read_text()) if result_file.is_file() else {"exit_code": 1}
        unit_tests[module.name] = {**count_testcases(reports / "tests"), "exit_code": result["exit_code"]}
        lcov = reports / "coverage" / "coverage_report.dat"
        if module.metadata.coverage:
            numbers = lcov_percentages(lcov) if lcov.is_file() else {}
            coverage[module.name] = {**numbers, "exit_code": 0 if numbers.get("lines") else 1}
        tools = module.metadata.static_analysis
        static_analysis[module.name] = static_analysis_row(reports, tools) if tools else {"status": "skipped"}

    args.out_dir.mkdir(parents=True, exist_ok=True)
    unit_tests_md = generate_markdown_report(
        with_status(unit_tests),
        title="Unit Test Execution Summary",
        columns=["module", "status", "passed", "failed", "skipped", "total"],
        output_path=args.out_dir / "unit_test_summary.md",
    )
    coverage_md = generate_markdown_report(
        with_status(coverage),
        title="Coverage Analysis Summary",
        columns=["module", "status", "lines", "functions", "branches"],
        output_path=args.out_dir / "coverage_summary.md",
    )
    static_analysis_md = generate_markdown_report(
        with_status(static_analysis),
        title="Static Analysis Execution Summary",
        columns=["module", "status", "codeql", "lint"],
        output_path=args.out_dir / "static_analysis_summary.md",
    )
    append_to_step_summary(unit_tests_md, coverage_md, static_analysis_md)
    combine_reports(
        args.reports_dir,
        sorted(name for name, module in known.target_sw.items() if module.metadata.coverage),
        REF_INT / "coverage-report" / "coverage_report.dat",
    )
    collect_static_analysis(
        args.reports_dir,
        sorted(name for name, module in known.target_sw.items() if module.metadata.static_analysis),
        REF_INT / "static-analysis-report",
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(required=True)
    run_parser = sub.add_parser("run")
    run_parser.add_argument("module")
    run_parser.add_argument("--work-dir", type=Path, default=REF_INT / "_module_tests")
    run_parser.add_argument(
        "--nocache-test-results",
        action="store_true",
        help="re-run every test instead of reusing cached results (full_clean pipeline level)",
    )
    run_parser.set_defaults(func=run)
    codeql_parser = sub.add_parser("codeql")
    codeql_parser.add_argument("module")
    codeql_parser.add_argument("--work-dir", type=Path, default=REF_INT / "_module_codeql")
    codeql_parser.add_argument(
        "--database-only",
        action="store_true",
        help="only create the CodeQL database (checks the traced build), do not evaluate the queries",
    )
    codeql_parser.set_defaults(func=codeql)
    lint_parser = sub.add_parser("lint")
    lint_parser.add_argument("module")
    lint_parser.add_argument("--work-dir", type=Path, default=REF_INT / "_module_lint")
    lint_parser.set_defaults(func=lint)
    sub.add_parser("list-static-analysis-modules").set_defaults(func=list_static_analysis_modules)
    report_parser = sub.add_parser("report")
    report_parser.add_argument("reports_dir", type=Path, help="directory with one 'run' report per module")
    report_parser.add_argument("--out-dir", type=Path, default=REF_INT / "docs" / "verification_report")
    report_parser.set_defaults(func=report)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
