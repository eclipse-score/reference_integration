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
load("@pip_score_venv_test//:requirements.bzl", "all_requirements", "requirement")
load("@rules_python//python:pip.bzl", "compile_pip_requirements")
load("@score_itf//:defs.bzl", "py_itf_test")
load("@score_tooling//python_basics:defs.bzl", "score_py_pytest")

exports_files(["requirements.txt.lock"])

# In order to update the requirements, change the `requirements.txt` file and run:
# `bazel run //feature_integration_tests/test_cases:requirements.update`.
# This will update the `requirements.txt.lock` file.
# To upgrade all dependencies to their latest versions, run:
# `bazel run //feature_integration_tests/test_cases:requirements.update -- --upgrade`.
compile_pip_requirements(
    name = "requirements",
    srcs = [
        "requirements.txt",
        "@score_tooling//python_basics:requirements.txt",
    ],
    extra_args = [
        "--no-annotate",
    ],
    requirements_txt = "requirements.txt.lock",
    tags = [
        "manual",
    ],
)

# Tests targets
score_py_pytest(
    name = "fit_rust",
    srcs = glob(["tests/**/*.py"]),
    args = [
        "-m rust",
        "--traces=all",
        "--rust-target-path=$(rootpath //feature_integration_tests/test_scenarios/rust:rust_test_scenarios)",
    ],
    data = [
        "conftest.py",
        "fit_scenario.py",
        "persistency_scenario.py",
        "test_properties.py",
        "//feature_integration_tests/test_scenarios/rust:rust_test_scenarios",
    ],
    env = {
        "RUST_BACKTRACE": "1",
    },
    pytest_config = "//:pyproject.toml",
    deps = all_requirements,
)

score_py_pytest(
    name = "fit_cpp",
    srcs = glob(["tests/**/*.py"]),
    args = [
        "-m cpp",
        "--traces=all",
        "--cpp-target-path=$(rootpath //feature_integration_tests/test_scenarios/cpp:cpp_test_scenarios)",
    ],
    data = [
        "conftest.py",
        "fit_scenario.py",
        "persistency_scenario.py",
        "test_properties.py",
        "//feature_integration_tests/test_scenarios/cpp:cpp_test_scenarios",
    ],
    pytest_config = "//:pyproject.toml",
    deps = all_requirements,
)

test_suite(
    name = "fit",
    tests = [
        ":fit_cpp",
        ":fit_rust",
    ],
)

# The same test cases on the QNX image in QEMU: pytest runs on the host, the scenarios run on the image.
# One target for both languages, so the image boots once.
py_itf_test(
    name = "fit_qnx",
    srcs = glob(["tests/**/*.py"]),
    args = [
        "--traces=all",
        "--rust-target-path=$(location //feature_integration_tests/test_scenarios/rust:rust_test_scenarios)",
        "--cpp-target-path=$(location //feature_integration_tests/test_scenarios/cpp:cpp_test_scenarios)",
        # The emulated aarch64 CPU is slow.
        "--default-execution-timeout=30",
        # Session scope for the target fixture, which the class-scoped fixtures need.
        "--keep-target",
        "--qemu-config=$(location //platform_integration_tests:qemu_config)",
        "--qemu-image=$(location //platform_integration_tests:qnx_image)",
    ],
    data = [
        "conftest.py",
        "fit_scenario.py",
        "persistency_scenario.py",
        "test_properties.py",
        "//feature_integration_tests/test_scenarios/cpp:cpp_test_scenarios",
        "//feature_integration_tests/test_scenarios/rust:rust_test_scenarios",
        "//platform_integration_tests:qemu_config",
        "//platform_integration_tests:qnx_image",
    ],
    plugins = [
        "@score_itf//score/itf/plugins:attribute_plugin",
        "@score_itf//score/itf/plugins:qemu_plugin",
    ],
    pytest_config = "//:pyproject.toml",
    tags = ["manual"],
    deps = [requirement("testing-utils")],
)
