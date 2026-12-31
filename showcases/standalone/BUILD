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
load("@rules_cc//cc:defs.bzl", "cc_binary", "cc_library")
load("@score_lifecycle//:defs.bzl", "launch_manager_config")
load("//bazel_common:bundlers.bzl", "score_pkg_bundle")

score_pkg_bundle(
    name = "comm",
    bins = [
        "@score_communication//score/mw/com/doc/tutorial/rust/chapter_3:producer_app",
        "@score_communication//score/mw/com/doc/tutorial/rust/chapter_4:consumer_app",
    ],
    config_data = [
        "//showcases/standalone:com.score.json",
    ],
    custom_layout = {
        "@score_communication//score/mw/com/doc/tutorial/rust/common:etc/mw_com_config.json": "etc/mw_com_config.json",
    },
    package_dir = "standalone",
)

score_pkg_bundle(
    name = "kyron",
    bins = [
        "@score_kyron//examples:select",
        "@score_kyron//examples:safety_task",
        "@score_kyron//examples:main_macro",
    ],
    config_data = [
        "//showcases/standalone:kyron.score.json",
    ],
    package_dir = "standalone",
)

score_pkg_bundle(
    name = "time",
    bins = [
        "@score_time//examples/time/vehicle_time",
        "@score_time//examples/time/system_time",
        "@score_time//examples/time/steady_time",
        "@score_time//examples/time/high_res_steady_time",
    ],
    config_data = [
        "//showcases/standalone:time.score.json",
    ],
    package_dir = "standalone",
)

score_pkg_bundle(
    name = "logging",
    bins = [
        "@score_logging//score/test/component/logging_app:logging_app",
        "@score_logging//score/test/component/dlt_generator_app:dlt_generator",
    ],
    config_data = [
        "//showcases/standalone:logging.score.json",
    ],
    custom_layout = {
        "//showcases/standalone/configs:logging_app.json": "logging_app/etc/logging.json",
        "//showcases/standalone/configs:dlt_generator.json": "dlt_generator/etc/logging.json",
    },
    package_dir = "standalone",
)

# The config daemon and its configuration are part of the deployed platform
# (//deploy/config_management). This showcase only contributes the manifest
# that drives the deployed daemon and the console logging config it runs with.
score_pkg_bundle(
    name = "logging_file",
    bins = [],
    config_data = [
        "//showcases/standalone:logging_file.score.json",
    ],
    custom_layout = {
        "//showcases/standalone/configs:logging_app_file.json": "logging_app/etc/logging.json",
    },
    package_dir = "standalone",
)

score_pkg_bundle(
    name = "config_management",
    bins = [],
    config_data = [
        "//showcases/standalone:config_management.score.json",
    ],
    custom_layout = {
        "//showcases/standalone/configs:config_daemon_logging.json": "etc/logging.json",
    },
    package_dir = "standalone",
)

score_pkg_bundle(
    name = "baselibs",
    bins = [
        "@score_baselibs//examples/integration/log_builtin:log_builtin",
        "@score_baselibs//examples/integration/log_custom:log_custom",
        "@score_baselibs//examples/integration/log_cpp_init:log_cpp_init",
    ],
    config_data = ["//showcases/standalone:baselibs.score.json"],
    package_dir = "standalone",
)

score_pkg_bundle(
    name = "persistency",
    bins = [
        "@score_persistency//score/kvs/rust_kvs_tool:kvs_tool",
    ],
    config_data = ["//showcases/standalone:persistency.score.json"],
    package_dir = "standalone",
)

cc_binary(
    name = "platform_info_consumer",
    srcs = ["platform_info_consumer.cpp"],
    deps = [
        "//deploy/platform_info:platform_info_interface",
        "@score_baselibs//score/string_manipulation/arguments",
        "@score_communication//score/mw/com",
        "@score_logging//score/mw/log",
    ],
)

score_pkg_bundle(
    name = "platform_info",
    bins = ["//showcases/standalone:platform_info_consumer"],
    config_data = ["//showcases/standalone:platform_info.score.json"],
    custom_layout = {
        "//showcases/standalone/configs:platform_info_consumer.json": "etc/logging.json",
    },
    package_dir = "standalone",
)

exports_files([
    "run_crypto_check.sh",
    "run_crypto_clients.sh",
    "run_crypto_clients_concurrent.sh",
])

cc_library(
    name = "crypto_showcase_helpers",
    hdrs = ["crypto_showcase_helpers.hpp"],
    deps = ["@score_logging//score/mw/log"],
)

cc_binary(
    name = "crypto_no_daemon_client",
    srcs = ["crypto_no_daemon_test.cpp"],
    deps = [
        ":crypto_showcase_helpers",
        "@score_crypto//score/crypto:crypto_stack",
        "@score_logging//score/mw/log",
    ],
)

cc_binary(
    name = "crypto_rng_example",
    srcs = ["crypto_rng_example.cpp"],
    deps = [
        ":crypto_showcase_helpers",
        "@score_crypto//score/crypto:crypto_stack",
        "@score_crypto//score/crypto/config:context_configs",
        "@score_crypto//score/crypto/contexts:crypto_contexts",
        "@score_logging//score/mw/log",
    ],
)

cc_binary(
    name = "crypto_aes_cbc_example",
    srcs = ["crypto_aes_cbc_example.cpp"],
    deps = [
        ":crypto_showcase_helpers",
        "@score_crypto//score/crypto:crypto_stack",
        "@score_crypto//score/crypto/config:context_configs",
        "@score_crypto//score/crypto/contexts:crypto_contexts",
        "@score_logging//score/mw/log",
    ],
)

cc_binary(
    name = "crypto_ecdsa_example",
    srcs = ["crypto_ecdsa_example.cpp"],
    deps = [
        ":crypto_showcase_helpers",
        "@score_crypto//score/crypto:crypto_stack",
        "@score_crypto//score/crypto/config:context_configs",
        "@score_crypto//score/crypto/contexts:crypto_contexts",
        "@score_logging//score/mw/log",
    ],
)

cc_binary(
    name = "crypto_key_management_example",
    srcs = ["crypto_key_management_example.cpp"],
    deps = [
        ":crypto_showcase_helpers",
        "@score_crypto//score/crypto:crypto_stack",
        "@score_crypto//score/crypto/config:context_configs",
        "@score_crypto//score/crypto/contexts:crypto_contexts",
        "@score_logging//score/mw/log",
    ],
)

cc_binary(
    name = "crypto_mac_verify_example",
    srcs = ["crypto_mac_verify_example.cpp"],
    deps = [
        ":crypto_showcase_helpers",
        "@score_crypto//score/crypto:crypto_stack",
        "@score_crypto//score/crypto/config:context_configs",
        "@score_crypto//score/crypto/contexts:crypto_contexts",
        "@score_logging//score/mw/log",
    ],
)

cc_binary(
    name = "crypto_ecdsa_extended_example",
    srcs = ["crypto_ecdsa_extended_example.cpp"],
    deps = [
        ":crypto_showcase_helpers",
        "@score_crypto//score/crypto:crypto_stack",
        "@score_crypto//score/crypto/config:context_configs",
        "@score_crypto//score/crypto/contexts:crypto_contexts",
        "@score_logging//score/mw/log",
    ],
)

cc_binary(
    name = "crypto_key_slot_queries_example",
    srcs = ["crypto_key_slot_queries_example.cpp"],
    deps = [
        ":crypto_showcase_helpers",
        "@score_crypto//score/crypto:crypto_stack",
        "@score_crypto//score/crypto/config:context_configs",
        "@score_crypto//score/crypto/contexts:crypto_contexts",
        "@score_logging//score/mw/log",
    ],
)

cc_binary(
    name = "crypto_aes_cbc_lengths_example",
    srcs = ["crypto_aes_cbc_lengths_example.cpp"],
    deps = [
        ":crypto_showcase_helpers",
        "@score_crypto//score/crypto:crypto_stack",
        "@score_crypto//score/crypto/config:context_configs",
        "@score_crypto//score/crypto/contexts:crypto_contexts",
        "@score_logging//score/mw/log",
    ],
)

cc_binary(
    name = "crypto_query_capabilities_example",
    srcs = ["crypto_query_capabilities_example.cpp"],
    deps = [
        ":crypto_showcase_helpers",
        "@score_crypto//score/crypto:crypto_stack",
        "@score_crypto//score/crypto/config:context_configs",
        "@score_crypto//score/crypto/contexts:crypto_contexts",
        "@score_logging//score/mw/log",
    ],
)

cc_binary(
    name = "crypto_key_persistence_example",
    srcs = ["crypto_key_persistence_example.cpp"],
    deps = [
        ":crypto_showcase_helpers",
        "@score_crypto//score/crypto:crypto_stack",
        "@score_crypto//score/crypto/config:context_configs",
        "@score_crypto//score/crypto/contexts:crypto_contexts",
        "@score_logging//score/mw/log",
    ],
)

cc_binary(
    name = "crypto_unsupported_algo_example",
    srcs = ["crypto_unsupported_algo_example.cpp"],
    deps = [
        ":crypto_showcase_helpers",
        "@score_crypto//score/crypto:crypto_stack",
        "@score_crypto//score/crypto/config:context_configs",
        "@score_crypto//score/crypto/contexts:crypto_contexts",
        "@score_logging//score/mw/log",
    ],
)

cc_binary(
    name = "crypto_daemon_shutdown_example",
    srcs = ["crypto_daemon_shutdown_example.cpp"],
    deps = [
        ":crypto_showcase_helpers",
        "@score_crypto//score/crypto:crypto_stack",
        "@score_crypto//score/crypto/config:context_configs",
        "@score_crypto//score/crypto/contexts:crypto_contexts",
        "@score_logging//score/mw/log",
    ],
)

score_pkg_bundle(
    name = "crypto",
    bins = [
        "@score_crypto//score/cryptoki:cryptoki_cdylib",
        "@score_crypto//examples:hashing_example",
        "//showcases/standalone:crypto_no_daemon_client",
        "//showcases/standalone:crypto_aes_cbc_example",
        "//showcases/standalone:crypto_aes_cbc_lengths_example",
        "//showcases/standalone:crypto_ecdsa_example",
        "//showcases/standalone:crypto_ecdsa_extended_example",
        "//showcases/standalone:crypto_key_management_example",
        "//showcases/standalone:crypto_key_persistence_example",
        "//showcases/standalone:crypto_key_slot_queries_example",
        "//showcases/standalone:crypto_mac_verify_example",
        "//showcases/standalone:crypto_query_capabilities_example",
        "//showcases/standalone:crypto_unsupported_algo_example",
        "//showcases/standalone:crypto_daemon_shutdown_example",
        "//showcases/standalone:crypto_rng_example",
        "//showcases/standalone:run_crypto_check.sh",
        "//showcases/standalone:run_crypto_clients.sh",
        "//showcases/standalone:run_crypto_clients_concurrent.sh",
    ],
    config_data = [
        "//showcases/standalone:crypto.score.json",
        "//showcases/standalone:crypto_aes_cbc.score.json",
        "//showcases/standalone:crypto_aes_cbc_lengths.score.json",
        "//showcases/standalone:crypto_ecdsa.score.json",
        "//showcases/standalone:crypto_ecdsa_extended.score.json",
        "//showcases/standalone:crypto_key_management.score.json",
        "//showcases/standalone:crypto_key_persistence.score.json",
        "//showcases/standalone:crypto_key_slot_queries.score.json",
        "//showcases/standalone:crypto_mac_verify.score.json",
        "//showcases/standalone:crypto_unsupported_algo.score.json",
        "//showcases/standalone:crypto_concurrent.score.json",
        "//showcases/standalone:crypto_daemon_shutdown.score.json",
        "//showcases/standalone:crypto_no_daemon.score.json",
        "//showcases/standalone:crypto_query_capabilities.score.json",
        "//showcases/standalone:crypto_rng.score.json",
        "//showcases/standalone:crypto_sequential.score.json",
    ],
    custom_layout = {
        "//showcases/standalone/configs:crypto_daemon_key_slots_bin": "crypto_daemon_key_slots.bin",
        "//showcases/standalone/configs:crypto_daemon_minimal_bin": "crypto_daemon_minimal.bin",
        "//showcases/standalone/configs:crypto_logging.json": "etc/logging.json",
        "//showcases/standalone/configs:hmac_rfc4231.kv": "hmac_rfc4231.kv",
        "//showcases/standalone/configs:hmac_rfc4231_key": "hmac_rfc4231.key",
        "//showcases/standalone/configs:aes_cbc_nist.kv": "aes_cbc_nist.kv",
        "//showcases/standalone/configs:aes_cbc_nist_key": "aes_cbc_nist.key",
        "//showcases/standalone/configs:persist_test.kv": "persist_test.kv",
        "//showcases/standalone/configs:persist_test_key": "persist_test.key",
    },
    package_dir = "standalone",
)

launch_manager_config(
    name = "lifecycle_run_target_recovery_configs",
    config = "//showcases/standalone/configs:lifecycle_run_target_recovery_lm_config.json",
    flatbuffer_out_dir = "etc",
)

# The launch manager, the lifecycle control client and the supervised apps are
# built from @score_lifecycle. The signal helper is not packaged here: it is
# shipped once by //showcases/simple_lifecycle at /showcases/bin/lifecycle_signal.sh
# (as is rust_health_monitor_supervised_app),
# and packaging it twice makes mkifs fail on duplicate entries. The logging
# configuration is taken directly from //showcases/simple_lifecycle.
score_pkg_bundle(
    name = "lifecycle_run_target_recovery",
    bins = [
        "@score_lifecycle//score/launch_manager",
        "@score_lifecycle//examples/c_alive_supervised_app",
        "@score_lifecycle//examples/cpp_alive_supervised_app",
        "@score_lifecycle//examples/cpp_lifecycle_app",
        "@score_lifecycle//examples/control_application:lmcontrol",
    ],
    config_data = ["//showcases/standalone:lifecycle_run_target_recovery.score.json"],
    custom_layout = {
        ":lifecycle_run_target_recovery_configs": "etc/",
        "//showcases/simple_lifecycle/configs:logging.json": "etc/logging.json",
        # The launch manager serves lm_control over mw::com and reads this
        # from ./etc relative to its working directory; without it it aborts.
        "@score_lifecycle//score/launch_manager:example_com_config": "etc/mw_com_config.json",
    },
    package_dir = "standalone",
)
