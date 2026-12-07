<!--
Copyright (c) 2026 Contributors to the Eclipse Foundation

See the NOTICE file(s) distributed with this work for additional
information regarding copyright ownership.

This program and the accompanying materials are made available under the
terms of the Apache License Version 2.0 which is available at
https://www.apache.org/licenses/LICENSE-2.0

SPDX-License-Identifier: Apache-2.0
-->

# Eclipse S-CORE on Elektrobit corbos Linux for Safety Applications, Raspberry Pi 4B

This is the Raspberry Pi 4B counterpart of [`../ebclfsa_aarch64`](../ebclfsa_aarch64/README.md).
The base image is the `rpi4b` EBcLfSA release image of
[eclipse-score/os_images](https://github.com/eclipse-score/os_images), pinned in
`bazel_common/score_images.MODULE.bazel` next to the QEMU image of the same release.
The S-CORE platform (`//deploy:platform_tar`) and the showcases (`//showcases:showcases_pkg_tar`)
are written into its root file system.

## Build

```bash
bazel build --config=eb-aarch64 //images/ebclfsa_rpi4b:image //images/ebclfsa_rpi4b:boot_disk
```

| Target | Output | Flash to |
| --- | --- | --- |
| `:image` | `bazel-bin/images/ebclfsa_rpi4b/build/image.wic` | USB stick |
| `:boot_disk` | `bazel-bin/external/score_os_images+/score/platforms/rpi4/rpi4-boot.img` | SD card |

The image is not booted during the build. `img_edit` of `score_os_images` writes the files into
the image with `debugfs`, without privileges. The boot disk is assembled with `mtools` and `sfdisk`.
The build host therefore needs `e2fsprogs`, `mtools` and `util-linux`.

## Boot

The base image is a board neutral EFI image. The SD card carries the Raspberry Pi firmware and
U-Boot, which boots the image from the USB stick. Boot flow, serial console and troubleshooting are
described in
[UBOOT_IMAGES.md](https://github.com/eclipse-score/os_images/blob/main/UBOOT_IMAGES.md#raspberry-pi-4).

## Network and login

Network configuration, login and SSH access are those of the base image, see the
[EBcLfSA README](https://github.com/eclipse-score/os_images/blob/main/score/os/ebclfsa_aarch64/README.md)
of os_images: a static address `169.254.158.190/16` on `eth0` plus DHCP, and root login over SSH
with an empty password:

```bash
ssh root@169.254.158.190
```

The base image also authorizes the development SSH key published with its os_images release. These
are public development credentials. Use the image on isolated test networks only; it is meant for
integration tests, not for production.

## Showcases

Nothing is started at boot. Start the showcases on demand with `/showcases/bin/cli`, as on the
QEMU image.
