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

load("@rules_cc//cc:defs.bzl", "cc_binary")

# Small apps written for the standalone showcases.

cc_binary(
    name = "kvs_counter",
    srcs = ["kvs_counter.cpp"],
    visibility = ["//showcases:__subpackages__"],
    deps = [
        "@score_baselibs//score/mw/log",
        "@score_persistency//score/kvs",
    ],
)
