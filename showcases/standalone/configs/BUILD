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

load("@rules_python//python:defs.bzl", "py_binary")

exports_files([
    "logging_app.json",
    "logging_app_file.json",
    "config_daemon_logging.json",
    "dlt_generator.json",
    "kvs_0_default.json",
    "platform_info_consumer.json",
    "lifecycle_run_target_recovery_lm_config.json",
])

py_binary(
    name = "gen_kvs_hash",
    srcs = ["gen_kvs_hash.py"],
)

# KVS loads defaults only together with a matching hash file; generate it so it cannot drift.
genrule(
    name = "kvs_0_default_hash",
    srcs = ["kvs_0_default.json"],
    outs = ["kvs_0_default.hash"],
    cmd = "$(execpath :gen_kvs_hash) $< $@",
    tools = [":gen_kvs_hash"],
    visibility = ["//showcases/standalone:__pkg__"],
)
