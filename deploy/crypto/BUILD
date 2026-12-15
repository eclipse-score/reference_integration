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

# Deployment of the S-CORE crypto module (layer 2, see //deploy:README.md).
#
# Only the crypto daemon is deployed. Without a configuration it starts with
# the OpenSSL software provider and no key slots, which is enough for hashing.
# Key slots (etc/crypto_config.bin in the working directory or
# CRYPTO_CONFIG_FILE) belong to the user of the platform.

load("@rules_pkg//pkg:mappings.bzl", "pkg_attributes", "pkg_files", "strip_prefix")

package(default_visibility = ["//deploy:__pkg__"])

# Crypto daemon binary, placed as /usr/bin/crypto/crypto_daemon.
pkg_files(
    name = "crypto_daemon_bin",
    srcs = ["@score_crypto//score/crypto/src/daemon:crypto_daemon"],
    attributes = pkg_attributes(mode = "0755"),
    prefix = "usr/bin/crypto",
    strip_prefix = strip_prefix.files_only(),
)
