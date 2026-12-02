..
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

Step 4 — Get built and tested on the target platforms
=====================================================

.. admonition:: What it unlocks
   :class: tip

   **Target-platform builds & tests** — Your module is actually **compiled and
   tested by the pipelines** — built for and deployed to every target platform
   (Linux, QNX, AutoSD, EBcLfSA), offered in the interactive CLI,
   and exercised by CI. This is the rung that turns a library into something
   that *runs* inside the integration images.

The integration provides build definitions for the target platforms below, each
built (and, where noted, tested) by its own CI job — it does not distribute
ready-to-flash images; you build them yourself from these definitions. The table
lists the platforms, the image target, the runner used to execute it, and the
per-platform CI check.

.. _supported_platforms:

.. list-table:: Supported target platforms
   :header-rows: 1
   :widths: 22 14 22 22 20

   * - Platform
     - Arch
     - Image
     - Runner
     - Build & test workflow
   * - Linux
     - x86_64
     - `images/linux_x86_64 <https://github.com/eclipse-score/reference_integration/tree/main/images/linux_x86_64>`_
     - Docker (`runners/docker_x86_64 <https://github.com/eclipse-score/reference_integration/tree/main/runners/docker_x86_64>`_)
     - `build_and_test_linux.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/build_and_test_linux.yml>`_
   * - QNX 8
     - x86_64
     - `images/qnx_x86_64 <https://github.com/eclipse-score/reference_integration/tree/main/images/qnx_x86_64>`_
     - QEMU (`runners/qemu_x86_64 <https://github.com/eclipse-score/reference_integration/tree/main/runners/qemu_x86_64>`_)
     - `build_and_test_qnx.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/build_and_test_qnx.yml>`_
   * - QNX 8
     - aarch64
     - `images/qnx_aarch64 <https://github.com/eclipse-score/reference_integration/tree/main/images/qnx_aarch64>`_
     - QEMU (`runners/qemu_aarch64 <https://github.com/eclipse-score/reference_integration/tree/main/runners/qemu_aarch64>`_)
     - `build_and_test_qnx.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/build_and_test_qnx.yml>`_
       (build only)
   * - Red Hat AutoSD
     - x86_64, aarch64
     - `images/autosd <https://github.com/eclipse-score/reference_integration/tree/main/images/autosd>`_
     - Docker (`runners/docker_x86_64 <https://github.com/eclipse-score/reference_integration/tree/main/runners/docker_x86_64>`_)
     - `build_and_test_autosd.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/build_and_test_autosd.yml>`_
   * - EB corbos Linux (Safety Apps)
     - aarch64
     - `images/ebclfsa_aarch64 <https://github.com/eclipse-score/reference_integration/tree/main/images/ebclfsa_aarch64>`_
     - QEMU (`runners/qemu_aarch64 <https://github.com/eclipse-score/reference_integration/tree/main/runners/qemu_aarch64>`_)
     - `build_and_test_ebclfsa.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/build_and_test_ebclfsa.yml>`_
   * - Linux (stock distributions, e.g. Raspberry Pi OS)
     - x86_64, aarch64
     - no image: release archives ``//deploy:platform_tar`` and
       ``//showcases:showcases_pkg_tar``
     - Ubuntu and Debian containers
     - `build_and_test_linux_target.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/build_and_test_linux_target.yml>`_

.. note::

   The EB corbos *Safety Applications* image is special: it runs a
   high-integrity application demo under additional constraints. Read
   `images/ebclfsa_aarch64/README.md <https://github.com/eclipse-score/reference_integration/blob/main/images/ebclfsa_aarch64/README.md>`_
   before targeting it.

The ``autosd-x86_64`` Bazel configuration uses the AutoSD SDK's package-specific
link flags instead of the toolchain's generic Linux ``default_link_flags``.
The generic flags request static ``libstdc++``, which the AutoSD SDK does not
provide; AutoSD binaries must link against the SDK's shared C++ runtime.

Run any image locally
---------------------

Every image exposes a ``:run`` target that boots it in Docker or QEMU, so you
can try your module on the real target without hardware:

.. code-block:: bash

   bazel run --config=linux-x86_64 //images/linux_x86_64:run
   bazel run --config=qnx-x86_64 //images/qnx_x86_64:run
   bazel run --config=qnx-aarch64 //images/qnx_aarch64:run
   bazel run --config=autosd-x86_64 //images/autosd:run
   bazel run --config=eb-aarch64 //images/ebclfsa_aarch64:run

The QNX and aarch64 images boot under QEMU, which needs a one-time host setup
(TUN device, bridge helper, libvirt network). Follow the QEMU runner how-to in
`runners/qemu_x86_64/README.md <https://github.com/eclipse-score/reference_integration/blob/main/runners/qemu_x86_64/README.md>`_ before the
first run. The release archives for stock Linux distributions are installed and
run as described in
`deploy/README.md <https://github.com/eclipse-score/reference_integration/blob/main/deploy/README.md>`_.

Two ways to get your module onto the images
-------------------------------------------

There are two ways to make your binary part of the images. Both are done once
and reach every image:

* **As a showcase.** Bundle your binary into the aggregate ``//showcases``
  package; it is deployed into every image and offered in the interactive CLI.
  This is the route for applications that demonstrate or exercise a module.
  See :ref:`add_showcase` below.
* **As part of the platform.** Package the component under ``deploy/`` and add
  it to ``//deploy:platform_bundle``, which every image consumes. This is the
  route for components that must always be present, typically a daemon such as
  the ``datarouter`` or the ``launch_manager``. See :ref:`add_directly` below.

.. _add_showcase:

Add a runtime showcase
----------------------
A *showcase* is the vehicle that gets your module onto the platforms: you bundle
a runnable binary, and the aggregate ``//showcases`` package is deployed into
**every** image automatically. You do this once — there is no per-platform work.

There are two patterns under `showcases/ <https://github.com/eclipse-score/reference_integration/tree/main/showcases>`_:

* **Standalone** (`showcases/standalone <https://github.com/eclipse-score/reference_integration/tree/main/showcases/standalone>`_) — bundle
  a binary that already exists in your module's repo.
* **Composed** — a small binary defined *here* that combines several modules.

**1. Define the bundle.** Add a ``score_pkg_bundle`` target. To re-use a binary
that lives in your module:

.. code-block:: python

   load("//bazel_common:bundlers.bzl", "score_pkg_bundle")

   score_pkg_bundle(
       name = "my_module",
       bins = ["@score_my_module//examples:my_example"],
       config_data = ["//showcases/standalone:my_module.score.json"],
       package_dir = "standalone",
   )

**2. Add a CLI descriptor.** Create a ``*.score.json`` next to the bundle. The
CLI auto-discovers every ``*.score.json`` deployed under ``/showcases`` and
offers it in the interactive menu, so **no code change to the CLI is required**:

.. code-block:: json

   {
       "name": "My Module Example",
       "description": "Demonstrates my_module at runtime",
       "apps": [
           {
               "path": "/showcases/bin/my_example",
               "args": [],
               "env": {},
               "dir": "/showcases/data/my_module"
           }
       ]
   }

**3. Register the bundle in the top-level showcase package.** Add your bundle to
the aggregate ``score_pkg_bundle`` in
`showcases/BUILD <https://github.com/eclipse-score/reference_integration/blob/main/showcases/BUILD>`_ so it is packaged into the images:

.. code-block:: python

   score_pkg_bundle(
       name = "showcases",
       bins = ["//showcases/cli"],
       other_package_files = [
           "//showcases/standalone:comm_pkg_files",
           # ...
           "//showcases/standalone:my_module_pkg_files",
       ],
       package_dir = "showcases",
   )

Once your bundle is part of ``//showcases``, it is reachable from
``//images/<platform>:image`` and is therefore **built by every platform CI
job** automatically.

.. _add_directly:

Deploy a component as part of the platform
------------------------------------------

If your component is not a showcase — for example a background daemon that must
always be present — it belongs to the *deployed platform* rather than to the
demonstration layer. The image content is split into three layers:

* **Image** (``images/<variant>``) — boot, kernel, drivers, rootfs skeleton.
* **Platform** (``deploy/``) — the S-CORE modules as deployed. This is what a
  conformance check treats as the system under test.
* **Showcases** (``showcases/``) — applications that demonstrate and verify the
  platform, removable without touching the two layers below.

Keep the two apart: a showcase must never ship the component it exercises,
otherwise it verifies the binary it brought along instead of the one the
distribution deployed. The lifecycle module is the illustrative case — the
``launch_manager`` daemon is deployed from ``deploy/lifecycle``, while the
applications it supervises stay in ``showcases/simple_lifecycle``.

**1. Package the component.** Declare destination path and permissions as a
``pkg_files`` target in ``deploy/<module>/BUILD``. Because the binary is
resolved per platform (not per architecture), one definition serves every
image, and ``score_rules_imagefs`` generates the matching ``mkifs`` directives
so nothing has to be added to ``system.build``:

.. code-block:: python

   # deploy/logging/BUILD
   pkg_files(
       name = "datarouter_bin",
       srcs = ["@score_logging//score/datarouter"],
       attributes = pkg_attributes(mode = "0755"),
       prefix = "usr/bin/datarouter",
       strip_prefix = strip_prefix.files_only(),
   )

**2. Register it in the platform bundle.** This is *not* per-image work: every
image already consumes the aggregate — the QNX images as ``platform_bundle``,
the container-based images and the release archives as ``platform_tar`` — so
adding your target to it is enough.

.. code-block:: python

   # deploy/BUILD
   pkg_filegroup(
       name = "platform_bundle",
       srcs = [
           # ...
           "//deploy/logging:datarouter_bin",
       ],
       visibility = ["//visibility:public"],
   )

   # images/qnx_x86_64/build/BUILD  (already present, shown for context)
   qnx_ifs(
       name = "init",
       srcs = [
           # ...
           "//deploy:platform_bundle",
       ],
       build_file = "init.build",
       extra_build_files = ["system.build"],
   )

Note that ``qnx_ifs`` rejects anything in ``srcs`` that does not provide a
``rules_pkg`` provider, so a plain ``filegroup`` or a bare label will not work -
wrap it in ``pkg_files``.

See `deploy/README.md <https://github.com/eclipse-score/reference_integration/blob/main/deploy/README.md>`_
for the contract between the platform and the showcase layer, and
`images/qnx_x86_64/build/BUILD <https://github.com/eclipse-score/reference_integration/blob/main/images/qnx_x86_64/build/BUILD>`_
for how an image consumes it.

If your module simply cannot run on a given platform, mark the affected targets
with ``target_compatible_with`` in your module, or keep the showcase out of that
platform's bundle (``//showcases:showcases_bundle`` for QNX leaves out
``drive_replay`` this way). ``metadata.exclude_test_targets`` only affects the
unit-test run of Step 3, not the images.
