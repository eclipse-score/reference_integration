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
load("@rules_pkg//pkg:tar.bzl", "pkg_tar")
load("@rules_python//python:defs.bzl", "py_library")
load("@score_itf//:defs.bzl", "itf_target")
load("@score_itf//bazel:py_itf_plugin.bzl", "py_itf_plugin")
load("@score_tooling//python_basics:defs.bzl", "score_py_pytest")

package(default_visibility = ["//platform_integration_tests:__subpackages__"])

# A QNX board that boots its own image, reached over SSH.
# board.itf.yaml names the variables that select the board, and its policy puts the deploy on the board.
itf_target(
    name = "board",
    src = "board.itf.yaml",
    srcs = ["board_policy.py"],
    files = {"BOARD_DEPLOY": ":deploy"},
    packs = [
        "@score_itf//score/itf/packs/net",
        "@score_itf//score/itf/packs/ssh",
    ],
)

# The platform and the showcases the QNX images carry, as one tar that board_policy.py unpacks on the board.
pkg_tar(
    name = "deploy",
    srcs = [
        "//deploy:platform_bundle",
        "//showcases:showcases_bundle",
    ],
    extension = "tar.gz",
)

py_library(
    name = "board_policy_lib",
    srcs = ["board_policy.py"],
    imports = ["."],
    deps = ["@score_itf//score/itf/core"],
)

py_library(
    name = "board_lib",
    srcs = ["board_plugin.py"],
    imports = ["."],
    deps = ["@score_itf//score/itf/core"],
)

py_itf_plugin(
    name = "board_plugin",
    enabled_plugins = ["board_plugin"],
    py_library = ":board_lib",
)

score_py_pytest(
    name = "board_test",
    srcs = ["board_test.py"],
    pytest_config = "//:pyproject.toml",
    visibility = ["//visibility:public"],
    deps = [
        ":board_lib",
        ":board_policy_lib",
    ],
)
