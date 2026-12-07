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
load("//bazel_common:bundlers.bzl", "score_pkg_bundle")

exports_files(
    ["lifecycle_signal.sh"],
    visibility = ["//showcases:__subpackages__"],
)

launch_manager_config(
    name = "lifecycle_configs",
    config = "//showcases/simple_lifecycle/configs:launch_manager_config.json",
    flatbuffer_out_dir = "etc",
)

# The launch manager itself is part of the deployed platform
# (//deploy/lifecycle), not of this showcase. What ships here are the
# applications it supervises and the configuration that declares them.
score_pkg_bundle(
    name = "simple_lifecycle",
    bins = [
        "@score_lifecycle//examples/cpp_health_monitor_supervised_app",
        "@score_lifecycle//examples/rust_health_monitor_supervised_app",
        "@score_lifecycle//examples/control_application:control_daemon",
        ":lifecycle_signal.sh",
    ],
    config_data = [
        "//showcases/simple_lifecycle:simple_lifecycle.score.json",
    ],
    custom_layout = {
        ":lifecycle_configs": "etc/",
        "//showcases/simple_lifecycle/configs:logging.json": "etc/logging.json",
        # The launch manager offers its control service over mw::com and needs this config to start.
        "@score_lifecycle//score/launch_manager:example_com_config": "etc/mw_com_config.json",
    },
)
