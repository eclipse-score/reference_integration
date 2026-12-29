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

package(default_visibility = ["//platform_integration_tests:__subpackages__"])

config_setting(
    name = "config_linux_x86_64",
    constraint_values = [
        "@platforms//os:linux",
        "@platforms//cpu:x86_64",
        "@score_bazel_platforms//runtime_es:posix",
    ],
)

# QNX PITs boot the image of the target architecture in QEMU ...
config_setting(
    name = "config_qnx_qemu",
    constraint_values = [
        "@platforms//os:qnx",
        "@score_bazel_platforms//runtime_es:posix",
    ],
)

# ... unless --config=itf-qnx-aarch64-board selects a board that boots its own image (//runners/board_aarch64).
# Bazel prefers this setting over config_qnx_qemu because it is the more specific one.
config_setting(
    name = "config_qnx_board",
    constraint_values = [
        "@platforms//os:qnx",
        "@platforms//cpu:aarch64",
        "@score_bazel_platforms//runtime_es:posix",
    ],
    define_values = {"pit_runner": "board"},
)

alias(
    name = "qnx_image",
    actual = select({
        "@platforms//cpu:aarch64": "//images/qnx_aarch64:image",
        "@platforms//cpu:x86_64": "//images/qnx_x86_64:image",
    }),
    visibility = [
        "//feature_integration_tests:__subpackages__",
        "//platform_integration_tests:__subpackages__",
    ],
)

alias(
    name = "qemu_config",
    actual = select({
        "@platforms//cpu:aarch64": "//feature_integration_tests/configs:qemu_bridge_config_aarch64.json",
        "@platforms//cpu:x86_64": "//feature_integration_tests/configs:qemu_bridge_config.json",
    }),
    visibility = [
        "//feature_integration_tests:__subpackages__",
        "//platform_integration_tests:__subpackages__",
    ],
)

py_library(
    name = "showcase_runner",
    srcs = ["showcase_runner.py"],
    # Lets sibling packages `import showcase_runner` as a flat top-level
    # module instead of `platform_integration_tests.showcase_runner`.
    imports = ["."],
)

# Collects the per-module showcase tests below into the single suite that CI
# runs (see the top-level module docstring of each test for the rationale).
test_suite(
    name = "pit",
    tags = [
        "manual",
    ],
    tests = [
        "//platform_integration_tests/baselibs",
        "//platform_integration_tests/combined",
        "//platform_integration_tests/communication",
        "//platform_integration_tests/config_management",
        "//platform_integration_tests/crypto",
        "//platform_integration_tests/diagnostics",
        "//platform_integration_tests/drive_replay",
        "//platform_integration_tests/kyron",
        "//platform_integration_tests/lifecycle",
        "//platform_integration_tests/logging",
        "//platform_integration_tests/logging:logging_dlt",
        "//platform_integration_tests/logging:remote_logging",
        "//platform_integration_tests/persistency",
        "//platform_integration_tests/platform_info",
        "//platform_integration_tests/platform_run",
        "//platform_integration_tests/ssh",
        "//platform_integration_tests/time",
    ],
)
