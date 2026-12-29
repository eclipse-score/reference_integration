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
load("@pip_score_venv_test//:requirements.bzl", "requirement")
load("@rules_oci//oci:defs.bzl", "oci_load")
load("@rules_python//python:pip.bzl", "compile_pip_requirements")
load("@score_itf//:defs.bzl", "py_itf_test")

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

# The Linux target: a plain container, the tests upload the scenario executables to it.
oci_load(
    name = "fit_image_load",
    image = "@ref_int_ubuntu_24_04_linux_amd64",
    repo_tags = ["score_fit:latest"],
)

# Tests targets: fit_rust and fit_cpp.
# Pytest runs on the host, the scenarios run on the ITF target: a Docker container on Linux, the QNX image in QEMU.
[
    py_itf_test(
        name = "fit_" + lang,
        srcs = glob(["tests/**/*.py"]),
        args = [
            "-m " + lang,
            # ITF hides captured output, so do not capture the traces.
            "-s",
            "--traces=all",
            "--{lang}-target-path=$(location //feature_integration_tests/test_scenarios/{lang}:{lang}_test_scenarios)".format(lang = lang),
            # Session scope for the target fixture, which the class-scoped fixtures need.
            "--keep-target",
        ] + select({
            "@platforms//os:qnx": [
                # The emulated aarch64 CPU is slow.
                "--default-execution-timeout=30",
                "--qemu-config=$(location //platform_integration_tests:qemu_config)",
                "--qemu-image=$(location //platform_integration_tests:qnx_image)",
            ],
            "//conditions:default": [
                "--docker-image-bootstrap=$(location :fit_image_load)",
                "--docker-image=score_fit:latest",
            ],
        }),
        data = [
            "conftest.py",
            "fit_scenario.py",
            "persistency_scenario.py",
            "test_properties.py",
            "//feature_integration_tests/test_scenarios/{lang}:{lang}_test_scenarios".format(lang = lang),
        ] + select({
            "@platforms//os:qnx": [
                "//platform_integration_tests:qemu_config",
                "//platform_integration_tests:qnx_image",
            ],
            "//conditions:default": [":fit_image_load"],
        }),
        plugins = ["@score_itf//score/itf/plugins:attribute_plugin"] + select({
            "@platforms//os:qnx": ["@score_itf//score/itf/plugins:qemu_plugin"],
            "//conditions:default": ["@score_itf//score/itf/plugins:docker_plugin"],
        }),
        pytest_config = "//:pyproject.toml",
        target_compatible_with = select({
            "@platforms//os:qnx": [],
            "//conditions:default": [
                "@platforms//cpu:x86_64",
                "@platforms//os:linux",
            ],
        }),
        deps = [requirement("testing-utils")],
    )
    for lang in [
        "cpp",
        "rust",
    ]
]

test_suite(
    name = "fit",
    tests = [
        ":fit_cpp",
        ":fit_rust",
    ],
)
