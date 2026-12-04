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

load("@score_os_images//score/common/img_edit:defs.bzl", "img_edit")

# img_ebclfsa_extract of score_os_images requires qemu_config.template.json, which only the QEMU
# release archive contains, so the Raspberry Pi archive is extracted here.
genrule(
    name = "base_wic",
    srcs = ["@ebclfsa_rpi4b_release_archive//file"],
    outs = ["release/score-image-trixie-ebclfsa-rpi4b.wic"],
    cmd = "tar -xzOf $< score-image-trixie-ebclfsa-rpi4b.wic > $@",
    tags = ["manual"],
)

# The payload must use the ABI of the EB corbos base image.
config_setting(
    name = "eb_aarch64",
    constraint_values = [
        "@platforms//cpu:aarch64",
        "@platforms//os:linux",
        "@score_bazel_platforms//runtime_es:ebclfsa",
        "@score_bazel_platforms//version:sdk_2.0.0-beta3",
    ],
)

# The platform and the showcases, written into the root file system without booting the image. The
# showcases are started on demand from /showcases/bin/cli; nothing is started at boot.
img_edit(
    name = "image",
    srcs = [
        "//deploy:platform_tar",
        "//showcases:showcases_pkg_tar",
    ],
    image = ":base_wic",
    tags = ["manual"],
    target_compatible_with = select({
        ":eb_aarch64": [],
        "//conditions:default": ["@platforms//:incompatible"],
    }),
    visibility = ["//images/ebclfsa_rpi4b:__pkg__"],
)
