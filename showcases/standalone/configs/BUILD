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
load("@score_baselibs//score/flatbuffers/bazel:tools.bzl", "serialize_buffer")

exports_files([
    "logging_app.json",
    "logging_app_file.json",
    "config_daemon_logging.json",
    "dlt_generator.json",
    "platform_info_consumer.json",
    "lifecycle_run_target_recovery_lm_config.json",
    "kvs_0_default.json",
])

serialize_buffer(
    name = "crypto_daemon_minimal_bin",
    data = "crypto_daemon_minimal.json",
    output = "crypto_daemon_minimal.bin",
    schema = "@score_crypto//score/crypto/src/daemon/config:crypto_config_fbs_schema",
    visibility = ["//showcases/standalone:__pkg__"],
)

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
