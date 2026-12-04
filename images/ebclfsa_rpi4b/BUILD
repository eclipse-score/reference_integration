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

# The Raspberry Pi 4B counterpart of //images/ebclfsa_aarch64:image, see README.md.
alias(
    name = "image",
    actual = "//images/ebclfsa_rpi4b/build:image",
    tags = ["manual"],
    visibility = ["//visibility:public"],
)

# The SD card with the Raspberry Pi firmware and U-Boot that boots the image from USB.
alias(
    name = "boot_disk",
    actual = "@score_os_images//score/platforms/rpi4:image",
    tags = ["manual"],
    visibility = ["//visibility:public"],
)
