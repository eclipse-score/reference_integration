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
load("@score_lifecycle//:defs.bzl", "launch_manager_config")
load("@score_tooling//python_basics:defs.bzl", "score_py_pytest")
load("//bazel_common:bundlers.bzl", "score_pkg_bundle")

launch_manager_config(
    name = "lifecycle_persistency_configs",
    config = "//showcases/combined/lifecycle_persistency/configs:launch_manager_config.json",
    flatbuffer_out_dir = "etc",
)

score_py_pytest(
    name = "test_recovery_sequence",
    size = "small",
    srcs = ["test_recovery_sequence.py"],
    data = [":recovery_sequence.sh"],
    pytest_config = "//:pyproject.toml",
    deps = ["//showcases:script_test_support"],
)

score_pkg_bundle(
    name = "lifecycle_persistency",
    bins = [],  # kvs_counter ships with //showcases/standalone:persistency,
    config_data = [
        "//showcases/combined/lifecycle_persistency:lifecycle_persistency.score.json",
    ],
    custom_layout = {
        ":lifecycle_persistency_configs": "etc/",
        ":recovery_sequence.sh": "recovery_sequence.sh",
        "//showcases/combined/lifecycle_persistency/configs:logging.json": "etc/logging.json",
        "@score_lifecycle//score/launch_manager:example_com_config": "etc/mw_com_config.json",
    },
    package_dir = "lifecycle_persistency",
)
