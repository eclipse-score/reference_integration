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

exports_files(["com_run_bounded.sh"])

# C++ provider of the Rust tutorial Vehicle interface, consumed by the Rust
# tutorial consumer (//showcases/standalone:comm, /showcases/bin/consumer_app).
cc_binary(
    name = "com_vehicle_provider",
    srcs = ["apps/com_vehicle_provider.cpp"],
    deps = [
        "@score_baselibs//score/string_manipulation/arguments",
        "@score_communication//score/mw/com",
        "@score_communication//score/mw/com/doc/tutorial/rust/common/com-api-gen:vehicle_gen_interface",
    ],
)

# mw::com feature showcases built from the C++ tutorial chapters
# (see comm_tutorial.score.json). Every C++ chapter names its apps
# provider_app/consumer_app, so they are not placed in the shared bin/ but next
# to the config they read: data/comm_tutorial/<case>/<role>/. Apps without a
# --service_instance_manifest argument read ./etc/mw_com_config.json relative to
# their working directory.
_TUTORIAL = "@score_communication//score/mw/com/doc/tutorial"

score_pkg_bundle(
    name = "comm_tutorial",
    bins = [
        ":com_run_bounded.sh",
        ":com_vehicle_provider",
    ],
    config_data = ["//showcases/standalone:comm_tutorial.score.json"],
    custom_layout = {
        # Methods (request/response): chapter 8.
        _TUTORIAL + "/chapter_8:provider_app": "method/provider/provider_app",
        _TUTORIAL + "/chapter_8:provider/mw_com_config.json": "method/provider/etc/mw_com_config.json",
        _TUTORIAL + "/chapter_8:consumer_app": "method/consumer/consumer_app",
        _TUTORIAL + "/chapter_8:consumer/mw_com_config.json": "method/consumer/etc/mw_com_config.json",
        # Event-driven reception (receive handler callback): chapter 5.
        _TUTORIAL + "/chapter_5:provider_app": "event_callback/provider/provider_app",
        _TUTORIAL + "/chapter_5:provider/mw_com_config.json": "event_callback/provider/etc/mw_com_config.json",
        _TUTORIAL + "/chapter_5:consumer_app": "event_callback/consumer/consumer_app",
        _TUTORIAL + "/chapter_5:consumer/mw_com_config.json": "event_callback/consumer/etc/mw_com_config.json",
        # Fields with update notifications: chapter 7.
        _TUTORIAL + "/chapter_7:provider_app": "field/provider/provider_app",
        _TUTORIAL + "/chapter_7:provider/mw_com_config.json": "field/provider/etc/mw_com_config.json",
        _TUTORIAL + "/chapter_7:consumer_app": "field/consumer/consumer_app",
        _TUTORIAL + "/chapter_7:consumer/mw_com_config.json": "field/consumer/etc/mw_com_config.json",
        # Access control per service instance: chapter 10 apps, configs adapted to uid 0
        # (the showcases run as root).
        _TUTORIAL + "/chapter_10:provider_app": "acl/provider_app",
        _TUTORIAL + "/chapter_10:consumer_app": "acl/consumer_app",
        "//showcases/standalone/configs:com_acl_provider.json": "acl/etc/mw_com_config.json",
        "//showcases/standalone/configs:com_acl_consumer_allowed.json": "acl/etc/consumer_allowed.json",
        "//showcases/standalone/configs:com_acl_consumer_denied.json": "acl/etc/consumer_denied.json",
        # Multiple service instances, find-any discovery: chapter 3.
        _TUTORIAL + "/chapter_3:provider_app": "multi_instance/provider/provider_app",
        _TUTORIAL + "/chapter_3:provider/mw_com_config.json": "multi_instance/provider/etc/mw_com_config.json",
        _TUTORIAL + "/chapter_3:consumer_app": "multi_instance/consumer/consumer_app",
        _TUTORIAL + "/chapter_3:consumer/mw_com_config.json": "multi_instance/consumer/etc/mw_com_config.json",
        # Queue (sample slot) sizing: chapter 6, one consumer binary run from two config dirs.
        _TUTORIAL + "/chapter_6:provider_app": "queues/provider/provider_app",
        _TUTORIAL + "/chapter_6:provider/mw_com_config.json": "queues/provider/etc/mw_com_config.json",
        _TUTORIAL + "/chapter_6:consumer_app": "queues/consumer_app",
        _TUTORIAL + "/chapter_6:consumer/client_1/mw_com_config.json": "queues/client_1/etc/mw_com_config.json",
        _TUTORIAL + "/chapter_6:consumer/client_2/mw_com_config.json": "queues/client_2/etc/mw_com_config.json",
        # Tracing enabled in the mw::com configuration: chapter 1 apps.
        _TUTORIAL + "/chapter_1:provider_app": "tracing/provider_app",
        _TUTORIAL + "/chapter_1:consumer_app": "tracing/consumer_app",
        "//showcases/standalone/configs:com_tracing_mw_com_config.json": "tracing/etc/mw_com_config.json",
        "//showcases/standalone/configs:com_tracing_filter_config.json": "tracing/etc/comtrace_filter_config.json",
        # One console logging config for all apps, passed via MW_LOG_CONFIG_FILE.
        "//showcases/standalone/configs:com_tutorial_logging.json": "etc/logging.json",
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

score_pkg_bundle(
    name = "crypto",
    bins = [
        "@score_crypto//score/cryptoki:cryptoki_cdylib",
        "@score_crypto//examples:hashing_example",
        "//showcases/standalone:crypto_no_daemon_client",
        "//showcases/standalone:crypto_aes_cbc_example",
        "//showcases/standalone:crypto_ecdsa_example",
        "//showcases/standalone:crypto_key_management_example",
        "//showcases/standalone:crypto_rng_example",
        "//showcases/standalone:run_crypto_check.sh",
        "//showcases/standalone:run_crypto_clients.sh",
    ],
    config_data = [
        "//showcases/standalone:crypto.score.json",
        "//showcases/standalone:crypto_aes_cbc.score.json",
        "//showcases/standalone:crypto_ecdsa.score.json",
        "//showcases/standalone:crypto_key_management.score.json",
        "//showcases/standalone:crypto_no_daemon.score.json",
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
