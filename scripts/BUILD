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
load("@rules_python//python:defs.bzl", "py_library")
load("@score_tooling//python_basics:defs.bzl", "score_py_pytest")

py_library(
    name = "module_tests",
    srcs = [
        "module_tests.py",
        "quality_runners.py",
    ],
    imports = ["."],
    deps = ["//scripts/known_good"],
)

py_library(
    name = "release_note",
    srcs = [
        "release_note/architecture_diagram.py",
        "release_note/generate_release_note.py",
    ],
    imports = ["release_note"],
)

py_library(
    name = "prepare_pipeline",
    srcs = ["prepare_pipeline.py"],
    imports = ["."],
)

score_py_pytest(
    name = "prepare_pipeline_tests",
    srcs = ["tests/test_prepare_pipeline.py"],
    data = [
        "//:.github/workflows/docs_publish.yml",
        "//:.github/workflows/unified_workflow.yml",
    ],
    pytest_config = "//:pyproject.toml",
    deps = [":prepare_pipeline"],
)

score_py_pytest(
    name = "module_tests_tests",
    srcs = ["tests/test_module_tests.py"],
    pytest_config = "//:pyproject.toml",
    deps = [":module_tests"],
)

score_py_pytest(
    name = "architecture_diagram_tests",
    srcs = ["release_note/test_architecture_diagram.py"],
    pytest_config = "//:pyproject.toml",
    deps = [":release_note"],
)

score_py_pytest(
    name = "release_note_tests",
    srcs = ["release_note/test_generate_release_note.py"],
    data = [
        "//:.github/workflows/build_and_test_autosd.yml",
        "//:.github/workflows/build_and_test_ebclfsa.yml",
        "//:.github/workflows/build_and_test_linux_target.yml",
        "//:.github/workflows/unified_workflow.yml",
    ],
    pytest_config = "//:pyproject.toml",
    deps = [":release_note"],
)
