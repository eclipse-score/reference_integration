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
load("@score_itf//:defs.bzl", "py_itf_test")

py_itf_test(
    name = "logging",
    srcs = ["test_logging_showcase.py"],
    args = select(
        {
            "//platform_integration_tests:config_linux_x86_64": [
                "--docker-image-bootstrap=$(location //images/linux_x86_64:image_load)",
                "--docker-image=score_showcases:latest",
            ],
            "//platform_integration_tests:config_qnx_x86_64": [
                "--qemu-config=$(location //feature_integration_tests/configs:qemu_bridge_config.json)",
                "--qemu-image=$(location //images/qnx_x86_64:image)",
            ],
            "//platform_integration_tests:config_qnx_aarch64": [],
        },
        no_match_error = "Unsupported platform",
    ),
    data = select({
        "//platform_integration_tests:config_linux_x86_64": [
            "//images/linux_x86_64:image_load",
        ],
        "//platform_integration_tests:config_qnx_x86_64": [
            "//feature_integration_tests/configs:qemu_bridge_config.json",
            "//images/qnx_x86_64:image",
        ],
        "//platform_integration_tests:config_qnx_aarch64": [],
    }),
    plugins = select(
        {
            "//platform_integration_tests:config_linux_x86_64": [
                "@score_itf//score/itf/plugins:docker_plugin",
            ],
            "//platform_integration_tests:config_qnx_x86_64": [
                "@score_itf//score/itf/plugins:qemu_plugin",
            ],
            "//platform_integration_tests:config_qnx_aarch64": [
                "//platform_integration_tests/board:board_plugin",
            ],
        },
        no_match_error = "Unsupported platform",
    ) + [
        # Records PartiallyVerifies (via the `@add_test_properties` decorator)
        # into the JUnit XML. docs-as-code's source code linker turns those
        # properties into `testlink` attributes on the referenced stakeholder
        # requirement needs.
        "@score_itf//score/itf/plugins:attribute_plugin",
        # Needed to import DltRecord for parsing the kFile-written DLT binary.
        "@score_itf//score/itf/plugins:dlt_plugin",
    ],
    tags = [
        "manual",
    ],
    # The board runs ITF's native API through its target file. The other platforms use the legacy plugins above.
    target = select({
        "//platform_integration_tests:config_qnx_aarch64": "//platform_integration_tests/board",
        "//conditions:default": None,
    }),
    deps = [
        "//platform_integration_tests:showcase_runner",
    ],
)

# Separate target (own container or VM): records DLT multicast on the host
# while the full showcase runs via the showcase CLI, confirming the kRemote
# backend works end-to-end.
py_itf_test(
    name = "logging_dlt",
    srcs = ["test_logging_dlt_showcase.py"],
    args = select(
        {
            "//platform_integration_tests:config_linux_x86_64": [
                "--dlt-config=$(location //feature_integration_tests/configs:dlt_config_x86_64.json)",
                "--docker-image-bootstrap=$(location //images/linux_x86_64:image_load)",
                "--docker-image=score_showcases:latest",
            ],
            "//platform_integration_tests:config_qnx_x86_64": [
                "--dlt-config=$(location //feature_integration_tests/configs:dlt_config_qnx_x86_64.json)",
                "--qemu-config=$(location //feature_integration_tests/configs:qemu_bridge_config.json)",
                "--qemu-image=$(location //images/qnx_x86_64:image)",
            ],
            "//platform_integration_tests:config_qnx_aarch64": [
                "--dlt-config=$(location //feature_integration_tests/configs:dlt_config_qnx_aarch64.json)",
            ],
        },
        no_match_error = "Unsupported platform",
    ),
    data = select({
        "//platform_integration_tests:config_linux_x86_64": [
            "//feature_integration_tests/configs:dlt_config_x86_64.json",
            "//images/linux_x86_64:image_load",
        ],
        "//platform_integration_tests:config_qnx_x86_64": [
            "//feature_integration_tests/configs:dlt_config_qnx_x86_64.json",
            "//feature_integration_tests/configs:qemu_bridge_config.json",
            "//images/qnx_x86_64:image",
        ],
        "//platform_integration_tests:config_qnx_aarch64": [
            "//feature_integration_tests/configs:dlt_config_qnx_aarch64.json",
        ],
    }) + ["conftest.py"],
    plugins = select(
        {
            "//platform_integration_tests:config_linux_x86_64": [
                "@score_itf//score/itf/plugins:dlt_plugin",
                "@score_itf//score/itf/plugins:docker_plugin",
            ],
            "//platform_integration_tests:config_qnx_x86_64": [
                "@score_itf//score/itf/plugins:dlt_plugin",
                "@score_itf//score/itf/plugins:qemu_plugin",
            ],
            "//platform_integration_tests:config_qnx_aarch64": [
                "//platform_integration_tests/board:board_plugin",
                "@score_itf//score/itf/plugins:dlt_plugin",
            ],
        },
        no_match_error = "Unsupported platform",
    ) + [
        "@score_itf//score/itf/plugins:attribute_plugin",
    ],
    tags = [
        # Records DLT multicast on the host: other PITs running at the same time would leak into the recording.
        "exclusive",
        "manual",
    ],
    # The board runs ITF's native API through its target file. The other platforms use the legacy plugins above.
    target = select({
        "//platform_integration_tests:config_qnx_aarch64": "//platform_integration_tests/board",
        "//conditions:default": None,
    }),
    deps = [
        "//platform_integration_tests:showcase_runner",
    ],
)

# Separate target (own container or VM): the datarouter it starts would clash
# with the one the logging showcase starts.
py_itf_test(
    name = "remote_logging",
    srcs = ["test_remote_logging.py"],
    args = select(
        {
            "//platform_integration_tests:config_linux_x86_64": [
                "--dlt-config=$(location //feature_integration_tests/configs:dlt_config_x86_64.json)",
                "--docker-image-bootstrap=$(location //images/linux_x86_64:image_load)",
                "--docker-image=score_showcases:latest",
            ],
            "//platform_integration_tests:config_qnx_x86_64": [
                "--dlt-config=$(location //feature_integration_tests/configs:dlt_config_qnx_x86_64.json)",
                "--qemu-config=$(location //feature_integration_tests/configs:qemu_bridge_config.json)",
                "--qemu-image=$(location //images/qnx_x86_64:image)",
            ],
            "//platform_integration_tests:config_qnx_aarch64": [
                "--dlt-config=$(location //feature_integration_tests/configs:dlt_config_qnx_aarch64.json)",
            ],
        },
        no_match_error = "Unsupported platform",
    ),
    data = select({
        "//platform_integration_tests:config_linux_x86_64": [
            "//feature_integration_tests/configs:dlt_config_x86_64.json",
            "//images/linux_x86_64:image_load",
        ],
        "//platform_integration_tests:config_qnx_x86_64": [
            "//feature_integration_tests/configs:dlt_config_qnx_x86_64.json",
            "//feature_integration_tests/configs:qemu_bridge_config.json",
            "//images/qnx_x86_64:image",
        ],
        "//platform_integration_tests:config_qnx_aarch64": [
            "//feature_integration_tests/configs:dlt_config_qnx_aarch64.json",
        ],
    }) + ["conftest.py"],
    plugins = select(
        {
            "//platform_integration_tests:config_linux_x86_64": [
                "@score_itf//score/itf/plugins:dlt_plugin",
                "@score_itf//score/itf/plugins:docker_plugin",
            ],
            "//platform_integration_tests:config_qnx_x86_64": [
                "@score_itf//score/itf/plugins:dlt_plugin",
                "@score_itf//score/itf/plugins:qemu_plugin",
            ],
            "//platform_integration_tests:config_qnx_aarch64": [
                "//platform_integration_tests/board:board_plugin",
                "@score_itf//score/itf/plugins:dlt_plugin",
            ],
        },
        no_match_error = "Unsupported platform",
    ) + [
        "@score_itf//score/itf/plugins:attribute_plugin",
    ],
    tags = [
        # Records DLT multicast on the host: other PITs running at the same time would leak into the recording.
        "exclusive",
        "manual",
    ],
    # The board runs ITF's native API through its target file. The other platforms use the legacy plugins above.
    target = select({
        "//platform_integration_tests:config_qnx_aarch64": "//platform_integration_tests/board",
        "//conditions:default": None,
    }),
)
