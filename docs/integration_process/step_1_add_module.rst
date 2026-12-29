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

Step 1 — Adding module to reference integration
=================================================

.. admonition:: What it unlocks
   :class: tip

   **Module in the graph** — Your module becomes a *known* part of the
   integration, pinned at an exact version or commit, enters the **Bazel module graph** and
   builds cleanly against every other module. This is the foundation every later
   step builds on — afterwards ``@score_my_module//...`` resolves and any other
   target can depend on your module.

1.1 Register the module in ``known_good.json``
----------------------------------------------

``known_good.json`` is the single source of truth for which modules — and at
which version or commit — are part of the integration. Every other generated file is
derived from it, so this is always the first change.

Open `known_good.json <https://github.com/eclipse-score/reference_integration/blob/main/known_good.json>`_. It has two top-level groups
under ``modules``:

* ``target_sw`` — the S-CORE software modules that are built and shipped
  (baselibs, communication, persistency, logging, …). **Your module goes here.**
* ``tooling`` — supporting tooling repos (docs-as-code, process, platform, …).

Add an entry for your module under ``modules.target_sw``:

.. code-block:: json

   "score_my_module": {
       "repo": "https://github.com/eclipse-score/my_module.git",
       "version": "1.2.0",
       "metadata": {
           "langs": ["cpp", "rust"],
           "test_args": ["--config=x86_64-linux", "//score/..."],
           "extra_test_config": [],
           "exclude_test_targets": []
       }
   }

Field reference
~~~~~~~~~~~~~~~

Entries of every group take ``repo``, ``version``, ``bazel_patches``, ``docs``
and ``pin_version``. ``sbom`` and ``metadata`` are read only for ``target_sw``
entries; in a ``tooling`` entry they are an error, as is any key not listed
here.

``repo`` (required)
   HTTPS clone URL of the module repository.

``version`` (required)
   What the module is pinned to; the form of the value decides how:

   * a release of the module in the S-CORE Bazel registry (preferred), e.g.
     ``"1.2.0"``: emits a ``bazel_dep`` with a ``single_version_override``;
   * a commit hash (7 to 40 hex characters, use the full 40), for a module that
     has no suitable release yet: emits a ``bazel_dep`` with a ``git_override``.

   Switching between a release and a commit changes only this value, so the
   entry's keys stay where they are. There is no ``hash`` key.

``display_name`` (optional)
   The module's name in the release notes. Absent, it is derived from the key
   (``score_test_scenarios`` → "Test Scenarios"); set it only where that is
   wrong, e.g. ``"Configuration Management"`` for ``score_config_management``.

``bazel_patches`` (optional)
   List of patch labels applied on top of the pinned version or commit (see
   :ref:`patches`).

``docs`` (optional)
   How the module's documentation is mounted: an object with the optional keys
   ``enabled`` (default ``true`` for ``target_sw``, ``false`` for ``tooling``),
   ``bundle`` and ``mount_at``; see Step 2.

``pin_version`` (optional, default ``false``)
   Meant to exclude the module from automatic bumps. No working CI script reads
   it at the moment: ``update_module_latest_release.py`` ignores it.

``sbom`` (optional, default ``true``; ``target_sw`` only)
   Whether the module is tracked in the product SBOM (see Step 4). Every
   ``target_sw`` module is tracked unless its entry sets ``"sbom": false``.
   Tooling modules are never tracked.

``metadata`` (optional; ``target_sw`` only)
   How the integration tests and analyses the module; the ``metadata.*`` keys
   below. Absent, every key takes its default.

``metadata.langs`` (default ``["cpp", "rust"]``)
   Languages used by the module. ``rust`` adds the integration's Rust toolchain
   configuration to the unit-test run of Step 3.

``metadata.test_args``
   The module's own unit-test arguments — configs, filters and target patterns,
   as in the module's own CI (e.g. ``["--config=x86_64-linux", "//score/..."]``).
   Step 3 uses them as the base of the run in the module's workspace and adapts
   them: it adds the integration's unified configuration, appends
   ``exclude_test_targets`` as negative patterns and, for modules with coverage
   enabled, drops ``--config=x86_64-linux``, ``--config=score-linux-x86_64`` and
   ``--config=asan_ubsan_lsan``. Without ``test_args`` no test runs and the
   module's ``Test`` job fails.

``metadata.extra_test_config``
   Extra build settings, written without the leading ``--`` (e.g.
   ``@score_my_module//flags:feature=False``), added to the unit-test run.

``metadata.exclude_test_targets``
   Test targets that must **not** run in the integration (flaky, environment
   specific, or not meaningful out-of-tree), as module-relative labels. Supports
   wildcards such as ``//score/json/examples:*``.

``metadata.test_notes``
   Why a target is excluded or a flag is added, keyed by that target or flag.
   JSON has no comments, so the reason goes here. Documentation only.

``metadata.integration_test_targets`` / ``metadata.integration_test_config``
   The module's own integration or component test suites and the extra flags
   (without ``--``) for running them from the integration; see Step 6.

``metadata.coverage`` (optional, default ``true``)
   Whether the unit tests of Step 3 run under ``bazel coverage`` and produce
   the module's coverage report (see Step 7). Set ``false`` while the
   integrated version has no ``coverage_tool`` support.

``metadata.dependable_element_docs``
   Labels of the module's dependable element documentation targets. Step 3
   builds them and the published documentation includes their HTML.

``metadata.static_analysis``
   The static analyses the integration runs on the module: ``codeql`` and/or
   ``lint``; see Step 8.

``metadata.code_root_path`` (default ``//score/...``)
   Target pattern of the module's source root. It scopes the ``lint`` analysis
   of Step 8.

``metadata.rust_coverage_config`` is still accepted but no longer used by the
CI.

.. note::

   To bump existing entries to their latest registry release you can use
   ``scripts/known_good/update_module_latest_release.py --apply`` instead of
   editing by hand; it pins by ``version`` where a release exists. The first
   integration, however, is added manually.


1.2 Regenerate the Bazel module fragments
-----------------------------------------

   Your module now enters the **Bazel module graph**. From now on
   ``@score_my_module//...`` resolves and any other target — showcases, docs,
   other modules — can depend on it.

The Bazel files are **generated** from ``known_good.json`` — never edit them by
hand. After editing the JSON, regenerate them:

.. code-block:: bash

   python3 scripts/known_good/update_module_from_known_good.py

This (re)writes:

* `bazel_common/score_modules_target_sw.MODULE.bazel <https://github.com/eclipse-score/reference_integration/blob/main/bazel_common/score_modules_target_sw.MODULE.bazel>`_
  (and ``score_modules_tooling.MODULE.bazel`` for the ``tooling`` group) — a
  ``bazel_dep`` plus ``single_version_override`` (``version``) or
  ``git_override`` (``hash``) for your module, including its patches. These
  files are pulled into the build via ``include(...)`` in
  `MODULE.bazel <https://github.com/eclipse-score/reference_integration/blob/main/MODULE.bazel>`_.
* `bazel_common/docs_bundles.bzl <https://github.com/eclipse-score/reference_integration/blob/main/bazel_common/docs_bundles.bzl>`_
  — the documentation mount of your module (see Step 2).

Next, refresh the Bazel lockfile so it reflects the updated module graph:

.. code-block:: bash

   bazel mod deps --lockfile_mode=update

Adding your module introduces a new ``bazel_dep`` / ``git_override`` into the
module graph, which changes the set of resolved dependencies. Running ``bazel
mod deps`` with ``--lockfile_mode=update`` re-resolves the graph and writes the
new dependencies into `MODULE.bazel.lock <https://github.com/eclipse-score/reference_integration/blob/main/MODULE.bazel.lock>`_. Committing
an up-to-date lockfile keeps the dependency resolution reproducible for everyone
and is required by the Bzlmod lockfile check of the CI pipeline (see section 1.4),
which fails if the committed lockfile is out of sync with the module graph.

Commit the regenerated files together with the ``known_good.json`` change. CI
verifies that the generated files are in sync with the JSON (see the
``known_good.json matches Bazel`` job in section 1.4), so a manual edit that drifts from
the JSON will fail.

.. _patches:

1.3 (optional) Add Bazel patches
--------------------------------

If the module does not build cleanly out-of-tree (e.g. label visibility issues),
add patch files under ``patches/<module>/`` (named ``NNN-<what-it-fixes>.patch``)
and reference them from the ``bazel_patches`` list of the module entry in
``known_good.json``. See
`patches/communication <https://github.com/eclipse-score/reference_integration/tree/main/patches/communication>`_ for a worked example. The
generator emits ``patches = [...]`` with ``patch_strip = 1`` automatically. The
patches also apply to the module's unit-test run in Step 3.

.. note::

   Patching a module should be the **exception, not the rule**. A patch keeps a
   local divergence from the upstream module that has to be maintained and
   re-based on every update. Prefer fixing the underlying issue in the module's
   own repository so it builds cleanly out-of-tree, and only reach for a patch
   as a temporary, last-resort workaround.

1.4 CI checks that the module was added correctly
-------------------------------------------------

Once the changes above are pushed, two jobs of the unified CI pipeline verify that the
module was wired in consistently. They do not build your module's code — they only
check that the generated metadata is in sync with ``known_good.json``:

.. list-table::
   :header-rows: 1
   :widths: 28 48 24

   * - Check (workflow)
     - What it verifies
     - Fix if it fails
   * - known_good.json matches Bazel
       (job ``known-good`` of `unified_workflow.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/unified_workflow.yml>`_)
     - Re-runs ``update_module_from_known_good.py`` and fails if the generated
       files differ from what you committed — i.e. ``known_good.json`` and the
       generated ``*.MODULE.bazel`` / ``docs_bundles.bzl`` are out of sync.
     - re-run step 1.2 and commit the regenerated files
   * - Common checks
       (job ``common-checks`` of `unified_workflow.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/unified_workflow.yml>`_)
     - Among the formatting and copyright checks, verifies ``MODULE.bazel.lock`` is
       consistent with the updated module graph (your new ``bazel_dep`` /
       ``git_override``).
     - refresh and commit ``MODULE.bazel.lock``

Both jobs run on every pull request, shown as ``CI / Pipeline / ...`` checks. The full
catalogue of checks is under :ref:`ci_checks`.
