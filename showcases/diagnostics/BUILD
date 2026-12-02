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

load("@rules_pkg//pkg:mappings.bzl", "pkg_filegroup")
load("@rules_python//python:defs.bzl", "py_test")
load("//bazel_common:bundlers.bzl", "score_pkg_bundle")

py_test(
    name = "diagnostics_check_test",
    srcs = ["diagnostics_check_test.py"],
    args = ["$(location :check.sh)"],
    data = [":check.sh"],
)

# Showcase for the OpenSOVD gateway and the classic diagnostic adapter (CDA) that the platform
# deploys in /usr/bin/diagnostics. The ECU databases are test data (the databases of the CDA's ECU
# simulator), so they are part of the showcases and not of the platform. Like the other showcases of
# deployed daemons, diagnostics.score.json starts the CDA and the gateway; check.sh checks them and
# stops them with lifecycle_signal.sh of //showcases/simple_lifecycle.
score_pkg_bundle(
    name = "diagnostics",
    bins = [],
    config_data = [":diagnostics.score.json"],
    custom_layout = {
        ":check.sh": "check.sh",
        ":opensovd-cda.toml": "opensovd-cda.toml",
    },
    package_dir = "diagnostics",
)

# The configuration of the CDA: the paths and the address of this showcase, followed by the settings
# that the ECUs of the CDA's ECU simulator need (some of them only work with it). The CDA listens on
# a Unix domain socket only, /run/opensovd-cda.sock: its clients use the gateway.
genrule(
    name = "cda_config",
    srcs = [
        ":cda-config.toml",
        "@score_diagnostics//score/opensovd-cda:cda-ecu-sim.toml",
    ] + select({
        "@platforms//os:qnx": [":cda-config-qnx.toml"],
        "//conditions:default": [],
    }),
    outs = ["opensovd-cda.toml"],
    # On QNX the settings of cda-config-qnx.toml go into the [doip] section, since TOML allows a
    # table only once.
    cmd = select({
        "@platforms//os:qnx": " ".join([
            "awk -v extra=$(location :cda-config-qnx.toml)",
            "'{ print } /^\\[doip\\]$$/ { while ((getline line < extra) > 0) print line }'",
            "$(location :cda-config.toml) > $@ &&",
            "cat $(location @score_diagnostics//score/opensovd-cda:cda-ecu-sim.toml) >> $@",
        ]),
        "//conditions:default": "cat $(SRCS) > $@",
    }),
)

pkg_filegroup(
    name = "diagnostics_databases",
    srcs = ["@score_diagnostics//score/opensovd-cda:cda_test_databases_files"],
    prefix = "data/diagnostics/databases",
    visibility = ["//visibility:public"],
)
