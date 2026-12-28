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
   tested by the pipelines** — built for every target platform (Linux, QNX,
   AutoSD, EBcLfSA), deployed as part of the platform into every image,
   demonstrated by a showcase in the interactive CLI,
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
     - `unified_workflow.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/unified_workflow.yml>`_ (integration-test job)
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

The QNX x86_64 image boots under QEMU with a bridged network (``virbr0``), which
needs a one-time host setup (TUN device, bridge helper, libvirt network). Follow
the QEMU runner how-to in
`runners/qemu_x86_64/README.md <https://github.com/eclipse-score/reference_integration/blob/main/runners/qemu_x86_64/README.md>`_ before the
first run. The aarch64 images (QNX, EB corbos Linux) use QEMU user-mode
networking with port forwarding and need no host setup. The release archives
for stock Linux distributions are installed and run as described in
`deploy/README.md <https://github.com/eclipse-score/reference_integration/blob/main/deploy/README.md>`_.

Getting your module onto the images
-----------------------------------

The image content is split into three layers:

* **Image** (``images/<variant>``) — boot, kernel, drivers, rootfs skeleton.
* **Platform** (``deploy/``) — the S-CORE modules as deployed. This is what a
  conformance check treats as the system under test.
* **Showcases** (``showcases/``) — applications that demonstrate and verify the
  platform, removable without touching the two layers below.

Your module's deployable binaries — daemons and services — go into the
**platform**: package them under ``deploy/<module>`` and add them to
``//deploy:platform_bundle``, which every image consumes (see
:ref:`add_directly`). This is done once and reaches every image. Modules that
ship only libraries (for example communication or persistency) have nothing to
deploy and get no package there.

Configuration follows the contract in
`deploy/README.md <https://github.com/eclipse-score/reference_integration/blob/main/deploy/README.md>`_:
only configuration the platform itself needs (for example the datarouter's) is
deployed under ``deploy/<module>/etc/``. Application configuration belongs to
the application, and configuration that describes a particular demo belongs to
the showcase — the launch manager configuration lives in
``//showcases/simple_lifecycle``, the configuration the demos pass to the
deployed ``config_daemon`` and ``crypto_daemon`` in
``showcases/standalone/configs``, and the CDA configuration and ECU databases
in ``//showcases/diagnostics``.

**Showcases** are only for showcase applications: small programs that
demonstrate or exercise the deployed platform, are started from the
interactive CLI and are what the platform integration tests of Step 6 run (see
:ref:`add_showcase`). A showcase must never ship the component it exercises,
otherwise it verifies the binary it brought along instead of the one the
platform deployed. The lifecycle module is the illustrative case — the
``launch_manager`` daemon is deployed from ``deploy/lifecycle``, while the
applications it supervises stay in ``showcases/simple_lifecycle``.

.. note::

   **Known deviations, to be aligned.** The repository does not follow this
   split everywhere yet:

   * ``//showcases/standalone:crypto`` ships the module's PKCS#11 library
     ``cryptoki_cdylib`` next to its example program. It belongs to
     ``deploy/crypto``, where the ``crypto_daemon`` already is.
   * ``//deploy/diagnostics`` also ships ``sovd-client``, an example client that
     only the diagnostics showcase uses. It belongs to ``showcases/diagnostics``.
   * ``//showcases/standalone:persistency`` ships the module's ``kvs_tool``, a
     tool rather than an example program. Whether it belongs to the platform is
     still open.

   Do not take these as a pattern for a new module.

.. _add_directly:

Deploy your module as part of the platform
------------------------------------------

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

**3. Document the deployed location.** Add your component and its path to the
contract table in
`deploy/README.md <https://github.com/eclipse-score/reference_integration/blob/main/deploy/README.md>`_;
showcases may rely on exactly these locations and nothing else.
`images/qnx_x86_64/build/BUILD <https://github.com/eclipse-score/reference_integration/blob/main/images/qnx_x86_64/build/BUILD>`_
shows how an image consumes the bundle.

**4. Add it to the product SBOM.** List the deployed target in ``targets`` of
the ``sbom(name = "sbom")`` rule in the top-level
`BUILD <https://github.com/eclipse-score/reference_integration/blob/main/BUILD>`_.
Every ``target_sw`` module of ``known_good.json`` is tracked in the SBOM by
default; set ``"sbom": false`` on a module entry to leave it out. The generator
of Step 1 writes the tracked modules to
`bazel_common/score_sbom.MODULE.bazel <https://github.com/eclipse-score/reference_integration/blob/main/bazel_common/score_sbom.MODULE.bazel>`_.
``//:sbom`` is built by the integration-test job of the unified CI pipeline and
attached to each release (by ``build_and_test_linux.yml`` until the pipeline publishes
releases).

.. _add_showcase:

Add a showcase application
--------------------------

A *showcase* demonstrates or verifies the deployed platform at runtime: you
bundle a small runnable program, register it in the two showcase aggregates
(step 3 below) and it is deployed into every image and offered in the
interactive CLI. There is no per-image work. The showcase uses your
module's platform components from their deployed locations; it does not bring
its own copy.

There are two patterns under `showcases/ <https://github.com/eclipse-score/reference_integration/tree/main/showcases>`_:

* **Standalone** (`showcases/standalone <https://github.com/eclipse-score/reference_integration/tree/main/showcases/standalone>`_) — bundle
  an example program that already exists in your module's repo.
* **Composed** — a small program defined *here* that combines several modules.

**1. Define the bundle.** Add a ``score_pkg_bundle`` target. To re-use an
example program that lives in your module:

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

**3. Register the bundle in both showcase aggregates.**
`showcases/BUILD <https://github.com/eclipse-score/reference_integration/blob/main/showcases/BUILD>`_
holds two lists that are maintained by hand:

* the ``score_pkg_bundle`` ``showcases``, whose ``showcases_pkg_tar`` goes into
  the Linux, AutoSD and EB corbos Linux images and the Linux release archive;
* the ``pkg_filegroup`` ``showcases_bundle``, which the QNX images consume.
  Its ``:showcases_pkg_files`` entry only carries the CLI, because
  ``other_package_files`` go into the tar only.

Add your bundle to both, otherwise it is missing from the QNX images:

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

   pkg_filegroup(
       name = "showcases_bundle",
       srcs = [
           ":showcases_pkg_files",
           # ...
           "//showcases/standalone:my_module_pkg_files",
       ],
       prefix = "showcases",
       visibility = ["//visibility:public"],
   )

Once your bundle is part of both aggregates, it is reachable from every image
target (``//images/<platform>:image``, and ``//images/autosd:bootc_qemu`` for
AutoSD) and is therefore **built by every platform CI job** automatically.

If your module simply cannot run on a given platform, mark the affected targets
with ``target_compatible_with`` in your module, or do not add the showcase to
that platform's aggregate: ``//showcases:showcases_bundle`` is an opt-in list,
and ``drive_replay`` is not on it, so it is not deployed to QNX.
``metadata.exclude_test_targets`` only affects the unit-test run of Step 3,
not the images.
