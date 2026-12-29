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
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from known_good.models.known_good import KnownGood
from module_tests import (
    STATUS_LINE,
    _collect_coverage,
    _target_module,
    codeql_command,
    combine_reports,
    copy_lint_reports,
    count_testcases,
    coverage_args,
    graph_modules,
    lcov_percentages,
    lint_command,
    lint_query,
    list_static_analysis_modules,
    normalize_lcov,
    override_rc,
    reached_pins,
    report,
    sarif_findings,
)


def test_graph_modules_walks_nested_and_indirect_deps():
    graph = {
        "key": "<root>",
        "dependencies": [
            {"name": "rules_cc", "version": "0.2.22", "dependencies": [{"name": "platforms", "version": "1.1.0"}]},
            {"name": "bazel_tools", "version": ""},
        ],
        "indirectDependencies": [{"name": "zlib", "version": "1.3.1"}],
    }
    assert graph_modules(graph) == {"rules_cc", "platforms", "zlib"}


def _node(name, *deps, unexpanded=False):
    node = {"key": name, "name": name, "dependencies": list(deps)}
    return {**node, "unexpanded": True} if unexpanded else node


def test_pins_the_module_no_longer_reaches_with_ref_int_versions_are_dropped():
    # The module's version of "b" needs "c"; ref_int's does not and gets "c" through "d" instead.
    own = _node("root", _node("a", _node("b", _node("c"))))
    ref = _node("score_ref_int", _node("a", _node("b")), _node("d", _node("c")))
    assert reached_pins("root", own, ref, {"a", "b", "c"}) == {"a", "b"}


def test_unpinned_modules_keep_their_own_dependencies():
    own = _node("root", _node("unfetched", _node("c")))
    ref = _node("score_ref_int", _node("unfetched"), _node("d", _node("c")))
    assert reached_pins("root", own, ref, {"c"}) == {"c"}


def test_reached_pins_follow_deps_listed_on_another_occurrence_of_an_unexpanded_module():
    own = _node("root", _node("a", _node("zlib", unexpanded=True)), _node("zlib", _node("platforms")))
    ref = _node("score_ref_int", _node("zlib", _node("platforms")), _node("a", _node("zlib", unexpanded=True)))
    assert reached_pins("root", own, ref, {"a", "zlib", "platforms"}) == {"a", "zlib", "platforms"}


def test_override_rc_is_sorted_one_line_per_module():
    rc = override_rc({"zlib": Path("/o/zlib+"), "platforms": Path("/o/platforms")})
    assert rc == "common --override_module=platforms=/o/platforms\ncommon --override_module=zlib=/o/zlib+\n"


def test_override_rc_appends_extra_test_config_as_build_flags():
    rc = override_rc({"zlib": Path("/o/zlib+")}, ["@m//p:flag=v"])
    assert rc == "common --override_module=zlib=/o/zlib+\nbuild --@m//p:flag=v\n"


def _lint_module(**metadata):
    defaults = {
        "test_args": ["--config=x86_64-linux", "--config=asan_ubsan_lsan", "//score/..."],
        "langs": ["cpp", "rust"],
        "code_root_path": "//score/...",
        "exclude_test_targets": ["//score/a:b_test"],
    }
    return SimpleNamespace(name="score_mod", metadata=SimpleNamespace(**(defaults | metadata)))


def test_lint_query_selects_production_targets_of_all_languages_without_manual_ones():
    query = lint_query(_lint_module())
    selected = 'kind("^(cc|rust|py)_", //score/... - //score/a:b_test)'
    manual = f'attr(tags, "[\\[ ]manual[,\\]]", {selected})'
    assert query == f"{selected} except attr(testonly, 1, {selected}) except {manual}"


def test_codeql_command_runs_the_module_target_with_ref_int_platform_and_llvm(tmp_path):
    command = codeql_command(_lint_module(), Path("/w/bin/bazel"), tmp_path)
    assert command[:5] == ["bazel", "run", "--lockfile_mode=update", "//quality/static_analysis:codeql", "--"]
    assert [arg for arg in command if arg.startswith("--build-config=")] == [
        "--build-config=x86_64-linux",
        "--build-config=unified-base",
        "--build-config=unified-rust",
    ]
    assert "--bazel=/w/bin/bazel" in command
    assert "--bazel-arg=--extra_toolchains=@unified_llvm_toolchain//:cc-toolchain-x86_64-linux" in command
    assert command[-2:] == [f"--output-dir={tmp_path}", "--output-prefix=score_mod"]


def test_codeql_command_with_a_database_only_creates_it(tmp_path):
    command = codeql_command(_lint_module(), Path("/w/bin/bazel"), tmp_path, tmp_path / "db")
    assert command[:5] == ["bazel", "run", "--lockfile_mode=update", "//quality/static_analysis:codeql", "--"]
    assert command[-2:] == [f"--database={tmp_path / 'db'}", "--phase=create-database"]
    assert "--phase=create-database" not in codeql_command(_lint_module(), Path("/w/bin/bazel"), tmp_path)


def test_lint_command_uses_the_module_lint_config_with_sarif_flags(tmp_path):
    command = lint_command(_lint_module(), tmp_path / "targets.txt")
    assert command[:2] == ["bazel", "build"]
    configs = [arg for arg in command if arg.startswith("--config=")]
    assert configs == ["--config=x86_64-linux", "--config=lint"]
    assert "--output_groups=rules_lint_machine" in command
    assert "--@aspect_rules_lint//lint:fail_on_violation=false" in command
    assert f"--target_pattern_file={tmp_path / 'targets.txt'}" in command


def test_copy_lint_reports_keeps_their_paths_below_bazel_out(tmp_path):
    reports = tmp_path / "bazel-out" / "k8-fastbuild" / "bin" / "score" / "a"
    reports.mkdir(parents=True)
    (reports / "a.AspectRulesLintClangTidy.report").write_text("{}")
    (reports / "a.AspectRulesLintClangTidy.report.exit_code").write_text("0")
    (reports / "a.o").write_text("")

    assert copy_lint_reports(tmp_path / "bazel-out", tmp_path / "lint") == 1
    assert [p.relative_to(tmp_path / "lint").as_posix() for p in (tmp_path / "lint").rglob("*") if p.is_file()] == [
        "k8-fastbuild/bin/score/a/a.AspectRulesLintClangTidy.report"
    ]


def test_coverage_args_put_unified_config_before_target_separator():
    args = coverage_args(["--config=x86_64-linux", "--", "//score/...", "-//score/test/..."], ["cpp"])
    assert args == [
        "coverage",
        "--lockfile_mode=update",
        "--config=unified-base",
        "--build_tests_only",
        "--config=llvm_cov",
        "--",
        "//score/...",
        "-//score/test/...",
    ]


@pytest.mark.parametrize("enabled", [True, False])
def test_coverage_args_nocache_test_results_goes_before_target_separator(enabled):
    args = coverage_args(["--", "//score/..."], ["cpp"], enabled=enabled, nocache_test_results=True)
    assert args.count("--nocache_test_results") == 1
    assert args.index("--nocache_test_results") < args.index("--")
    assert "--nocache_test_results" not in coverage_args(["--", "//score/..."], ["cpp"], enabled=enabled)


def test_coverage_args_register_ferrocene_only_for_rust():
    args = coverage_args(["//src/..."], ["rust"])
    assert args[-2:] == ["--config=llvm_cov", "--config=unified-rust"]
    assert "--config=unified-rust" not in coverage_args(["//score/..."], ["cpp"])


def test_coverage_args_exclude_targets_after_separator():
    args = coverage_args(["--config=x86_64-linux", "//..."], ["rust"], ["//score/rust:miri_tests"])
    assert args[-3:] == ["--config=unified-rust", "--", "-//score/rust:miri_tests"]
    # An existing separator is reused, the excludes go after the module's own targets.
    args = coverage_args(["--", "//score/...", "-//score/test/..."], ["cpp"], ["//score/a:b"])
    assert args[-5:] == ["--config=llvm_cov", "--", "//score/...", "-//score/test/...", "-//score/a:b"]


def test_baselibs_coverage_preserves_targets_and_only_adds_llvm_exclusions():
    """LLVM exceptions must not disable these tests in a regular GCC test run."""
    test_args = ["--config=score-linux-x86_64", "--", "//..."]
    normal = coverage_args(test_args, ["cpp"], enabled=False, module="score_baselibs")
    assert normal == [
        "test",
        "--lockfile_mode=update",
        "--config=score-linux-x86_64",
        "--config=unified",
        "--",
        "//...",
    ]

    coverage = coverage_args(test_args, ["cpp"], module="score_baselibs")
    assert "--config=score-linux-x86_64" not in coverage
    assert "--build_tests_only" in coverage
    assert coverage[coverage.index("--") + 1 :] == [
        "//...",
        "-//score/language/safecpp/aborts_upon_exception/...",
        "-//score/os/linux/utils/test:network_interface_test",
    ]
    # Baselibs 0.2.17 has no vajson_serialize_test target. The coverage_tool compatibility
    # test excludes that target on the consumer's default branch, which can be newer.
    assert not any("vajson" in target for target in coverage)
    assert "-//score/os/linux/utils/test:network_interface_test" not in coverage_args(
        ["--", "//score/..."], ["cpp"], module="score_logging"
    )


def test_status_line_reads_bazel_failures():
    log = (
        "//a:ok_test      PASSED in 1.0s\n"
        "//a:bad_test     FAILED in 2.0s\n"
        "//b:slow_test    TIMEOUT in 60.0s\n"
        "//c:lib_test     FAILED TO BUILD\n"
    )
    assert STATUS_LINE.findall(log) == [
        ("//a:bad_test", "FAILED"),
        ("//b:slow_test", "TIMEOUT"),
        ("//c:lib_test", "FAILED TO BUILD"),
    ]


def test_test_counts_classifies_testcases(tmp_path):
    xml = tmp_path / "a" / "test.xml"
    xml.parent.mkdir()
    xml.write_text(
        "<testsuites><testsuite>"
        '<testcase name="ok"/><testcase name="bad"><failure/></testcase>'
        '<testcase name="crash"><error/></testcase><testcase name="off" status="notrun"/>'
        "</testsuite></testsuites>"
    )
    assert count_testcases(tmp_path) == {"passed": 1, "failed": 2, "skipped": 1, "total": 4}


def test_lcov_percentages_sums_all_records(tmp_path):
    lcov = tmp_path / "lcov.dat"
    lcov.write_text("SF:a.cpp\nLF:10\nLH:5\nFNF:2\nFNH:2\nend_of_record\nSF:b.cpp\nLF:10\nLH:10\nend_of_record\n")
    assert lcov_percentages(lcov) == {"lines": "75.0%", "functions": "100.0%", "branches": ""}


def test_equal_relative_paths_in_different_modules_remain_distinct(tmp_path):
    for module, hits in [("first", 1), ("second", 0)]:
        report = tmp_path / module / "coverage" / "coverage_report.dat"
        report.parent.mkdir(parents=True)
        report.write_text(normalize_lcov(f"SF:src/lib.rs\nDA:1,{hits}\nend_of_record\n", module))
    output = tmp_path / "coverage-report" / "coverage_report.dat"
    combine_reports(tmp_path, ["second", "first", "missing"], output)
    assert output.read_text() == (
        "SF:external/first+/src/lib.rs\nDA:1,1\nend_of_record\nSF:external/second+/src/lib.rs\nDA:1,0\nend_of_record\n"
    )


@pytest.mark.parametrize("prefix", ["external/dep+/", "../dep+/"])
def test_external_dependency_is_not_reassigned_to_tested_module(prefix):
    assert normalize_lcov(f"SF:{prefix}src/lib.h\nDA:2,1\n", "owner") == ("SF:external/dep+/src/lib.h\nDA:2,1\n")


@pytest.mark.parametrize(
    "path", ["/unknown/lib.cpp", "src/../../lib.cpp", "../dep+/../lib.cpp", "_virtual_includes/a.h"]
)
def test_unresolvable_sources_fail_instead_of_silently_matching_wrong_files(path):
    with pytest.raises(ValueError, match="coverage source"):
        normalize_lcov(f"SF:{path}\n", "owner")


def test_coverage_tool_export_is_rebased_for_documentation(tmp_path, monkeypatch):
    """Packaging belongs to coverage_tool; ref_int consumes its exported plain LCOV."""
    workspace = tmp_path / "workspace"
    out = tmp_path / "reports" / "score_persistency"
    out.mkdir(parents=True)

    def export(args, cwd, env):
        assert cwd == workspace
        assert env == {"EXISTING": "value", "COVERAGE_THRESHOLD": "0"}
        assert args == [
            "run",
            "--lockfile_mode=update",
            "@score_coverage//:generate_coverage_html",
            "--",
            "--testlogs-subdir=",
            "--archive-dir",
            str(out / "coverage"),
        ]
        report = out / "coverage" / "coverage_report.dat"
        report.parent.mkdir()
        report.write_text("SF:score/kvs/kvs.cpp\nDA:1,3\nBRDA:1,0,0,-\nend_of_record\n")
        return SimpleNamespace(stdout="exported", returncode=0)

    monkeypatch.setattr("module_tests.bazel", export)
    assert _collect_coverage(workspace, out, {"EXISTING": "value"}) == 0
    assert (out / "coverage" / "coverage_report.dat").read_text() == (
        "SF:external/score_persistency+/score/kvs/kvs.cpp\nDA:1,3\nBRDA:1,0,0,-\nend_of_record\n"
    )


def test_coverage_export_failure_is_propagated(tmp_path, monkeypatch):
    monkeypatch.setattr("module_tests.bazel", lambda *_args: SimpleNamespace(stdout="export failed", returncode=2))
    assert _collect_coverage(tmp_path, tmp_path / "score_persistency", {}) == 2


def test_modules_awaiting_coverage_tool_still_run_tests():
    args = coverage_args(["--config=x86_64-linux", "--", "//score/..."], ["cpp"], enabled=False)
    assert args[0] == "test"
    assert "--config=unified" in args
    assert "--config=llvm_cov" not in args
    assert args[-2:] == ["--", "//score/..."]


def test_documentation_ignores_coverage_from_modules_awaiting_coverage_tool(tmp_path, monkeypatch):
    """Old artifacts must not bring an unsupported module back into the documentation report.

    Which modules have coverage comes from their metadata.coverage in known_good.json.
    """
    modules = {
        name: SimpleNamespace(name=name, metadata=SimpleNamespace(langs=["cpp"], static_analysis=[], coverage=coverage))
        for name, coverage in (("score_persistency", True), ("score_communication", False), ("score_new", True))
    }
    monkeypatch.setattr("module_tests.REF_INT", tmp_path)
    monkeypatch.setattr("module_tests.load_known_good", lambda _path: KnownGood(modules={"target_sw": modules}))
    for name in modules:
        lcov = tmp_path / "reports" / name / "coverage" / "coverage_report.dat"
        lcov.parent.mkdir(parents=True)
        lcov.write_text(f"SF:external/{name}+/source.cpp\nDA:1,1\nLF:1\nLH:1\nend_of_record\n")
    assert report(SimpleNamespace(reports_dir=tmp_path / "reports", out_dir=tmp_path / "summaries")) == 0
    combined = (tmp_path / "coverage-report" / "coverage_report.dat").read_text()
    assert "score_persistency+" in combined
    assert "score_new+" in combined
    assert "score_communication+" not in combined
    summary = (tmp_path / "summaries" / "coverage_summary.md").read_text()
    assert "score_persistency" in summary
    assert "score_communication" not in summary


def test_missing_reports_remove_stale_coverage_instead_of_reusing_it(tmp_path):
    output = tmp_path / "coverage-report" / "coverage_report.dat"
    output.parent.mkdir()
    output.write_text("SF:external/old+/a.cpp\nDA:1,1\n")
    combine_reports(tmp_path, ["missing"], output)
    assert output.read_text() == ""


@pytest.mark.parametrize("platform", ["score-linux-x86_64", "x86_64-linux"])
def test_coverage_uses_module_instrumentation_without_regular_test_presets(platform):
    """Time's sanitizer run and GCC presets must not override the module's LLVM coverage setup."""
    presets = [f"--config={platform}", "--config=asan_ubsan_lsan"]
    args = coverage_args([*presets, "--", "//score/..."], ["cpp"])
    assert not set(presets) & set(args)
    assert "--config=unified-base" in args
    assert "--config=unified" not in args
    assert "--config=llvm_cov" in args
    assert args[-2:] == ["--", "//score/..."]
    normal = coverage_args([*presets, "--", "//score/..."], ["cpp"], enabled=False)
    assert set(presets) <= set(normal)


def test_baselibs_uses_shared_floating_point_exclusion_once():
    """The release integration already excludes this GCC-only test for regular runs too."""
    target = "//score/language/safecpp/safe_math/details:floating_point_environment_test"
    args = coverage_args(["--", "//..."], ["cpp"], [target], module="score_baselibs")
    assert args.count(f"-{target}") == 1


def _module(name, static_analysis=()):
    return SimpleNamespace(name=name, metadata=SimpleNamespace(static_analysis=list(static_analysis), coverage=True))


def _known_good(monkeypatch, *modules):
    target_sw = {m.name: m for m in modules}
    monkeypatch.setattr("module_tests.load_known_good", lambda _path: KnownGood(modules={"target_sw": target_sw}))


def test_list_static_analysis_modules_prints_the_job_matrices(monkeypatch, capsys):
    _known_good(monkeypatch, _module("score_time", ["codeql", "lint"]), _module("score_kyron", ["lint"]), _module("x"))
    assert list_static_analysis_modules(SimpleNamespace()) == 0
    assert capsys.readouterr().out == 'codeql=["score_time"]\nlint=["score_kyron","score_time"]\n'


def test_list_static_analysis_modules_prints_empty_matrices_without_analysable_modules(monkeypatch, capsys):
    _known_good(monkeypatch, _module("score_time"), _module("score_kyron"))
    assert list_static_analysis_modules(SimpleNamespace()) == 0
    assert capsys.readouterr().out == "codeql=[]\nlint=[]\n"


def test_sarif_findings_counts_results_and_skips_empty_reports(tmp_path):
    (tmp_path / "a.report").write_text(json.dumps({"runs": [{"results": [{}, {}]}, {"results": [{}]}]}))
    (tmp_path / "b.report").write_text("")
    assert sarif_findings(sorted(tmp_path.iterdir())) == 3


def test_report_lists_static_analysis_and_hands_the_sarif_to_the_docs(tmp_path, monkeypatch):
    _known_good(monkeypatch, _module("score_time", ["codeql", "lint"]), _module("score_kyron", ["lint"]), _module("x"))
    monkeypatch.setattr("module_tests.REF_INT", tmp_path)
    reports = tmp_path / "reports"
    (reports / "score_time").mkdir(parents=True)
    (reports / "score_time" / "codeql_result.json").write_text('{"exit_code": 0, "findings": 3}')
    (reports / "score_time" / "lint_result.json").write_text('{"exit_code": 1, "findings": 0}')
    sarif = reports / "score_time" / "static_analysis" / "score_time+" / "codeql.sarif"
    sarif.parent.mkdir(parents=True)
    sarif.write_text("{}")
    (reports / "x" / "static_analysis" / "x+").mkdir(parents=True)
    stale = tmp_path / "static-analysis-report" / "old+" / "codeql.sarif"
    stale.parent.mkdir(parents=True)
    stale.write_text("{}")

    assert report(SimpleNamespace(reports_dir=reports, out_dir=tmp_path / "summaries")) == 0

    rows = (tmp_path / "summaries" / "static_analysis_summary.md").read_text().splitlines()[4:]
    assert rows == [
        "| score_time | ❌ FAILED | ✅ pass | ❌ FAILED |",
        "| score_kyron | ❌ FAILED |  | ❌ FAILED |",
        "| x | ⚪ skipped |  |  |",
    ]
    collected = tmp_path / "static-analysis-report"
    assert [p.relative_to(collected).as_posix() for p in collected.rglob("*")] == [
        "score_time+",
        "score_time+/codeql.sarif",
    ]


def test_report_shows_a_database_only_codeql_run_as_not_analysed(tmp_path, monkeypatch):
    _known_good(monkeypatch, _module("score_time", ["codeql"]), _module("score_bad", ["codeql"]))
    monkeypatch.setattr("module_tests.REF_INT", tmp_path)
    reports = tmp_path / "reports"
    for name, exit_code in (("score_time", 0), ("score_bad", 1)):
        (reports / name).mkdir(parents=True)
        (reports / name / "codeql_result.json").write_text(
            f'{{"exit_code": {exit_code}, "findings": null, "analyzed": false}}'
        )

    assert report(SimpleNamespace(reports_dir=reports, out_dir=tmp_path / "summaries")) == 0

    rows = (tmp_path / "summaries" / "static_analysis_summary.md").read_text().splitlines()[4:]
    assert rows == [
        "| score_time | ✅ pass | ✅ database only |  |",
        "| score_bad | ❌ FAILED | ❌ FAILED |  |",
    ]


def test_static_analysis_job_refuses_a_module_without_that_analysis(monkeypatch):
    _known_good(monkeypatch, _module("score_kyron", ["lint"]))
    assert _target_module(SimpleNamespace(module="score_kyron"), "lint")[1].name == "score_kyron"
    with pytest.raises(SystemExit, match="score_kyron has no codeql"):
        _target_module(SimpleNamespace(module="score_kyron"), "codeql")
