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
load("@score_baselibs//score/flatbuffers/bazel:tools.bzl", "serialize_buffer")

exports_files([
    "logging_app.json",
    "logging_app_file.json",
    "config_daemon_logging.json",
    "crypto_logging.json",
    "dlt_generator.json",
    "platform_info_consumer.json",
    "lifecycle_run_target_recovery_lm_config.json",
    "hmac_rfc4231.kv",
    "aes_cbc_nist.kv",
    "kvs_0_default.json",
    "kvs_counter_logging.json",
])

serialize_buffer(
    name = "crypto_daemon_minimal_bin",
    data = "crypto_daemon_minimal.json",
    output = "crypto_daemon_minimal.bin",
    schema = "@score_crypto//score/crypto/src/daemon/config:crypto_config_fbs_schema",
    visibility = ["//showcases/standalone:__pkg__"],
)

serialize_buffer(
    name = "crypto_daemon_key_slots_bin",
    data = "crypto_daemon_key_slots.json",
    output = "crypto_daemon_key_slots.bin",
    schema = "@score_crypto//score/crypto/src/daemon/config:crypto_config_fbs_schema",
    visibility = ["//showcases/standalone:__pkg__"],
)

# RFC 4231 test case 1 HMAC key: twenty 0x0b bytes.
genrule(
    name = "hmac_rfc4231_key",
    outs = ["hmac_rfc4231.key"],
    cmd = "printf '\\013%.0s' $$(seq 20) > $@",
    visibility = ["//showcases/standalone:__pkg__"],
)

# NIST SP 800-38A F.2.5 AES-256-CBC key (32 bytes).
genrule(
    name = "aes_cbc_nist_key",
    outs = ["aes_cbc_nist.key"],
    cmd = "printf '\\x60\\x3d\\xeb\\x10\\x15\\xca\\x71\\xbe\\x2b\\x73\\xae\\xf0\\x85\\x7d\\x77\\x81\\x1f\\x35\\x2c\\x07\\x3b\\x61\\x08\\xd7\\x2d\\x98\\x10\\xa3\\x09\\x14\\xdf\\xf4' > $@",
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
