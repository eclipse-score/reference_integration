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

Reference
=========

This section is a catalogue of *what already exists* in the integration — the
CI checks that run on every change and the consolidated reports — together with
the touch-point a new module has in each. Use it to understand where your module
shows up once it is wired in via the steps above. The supported target platforms
and their images are listed in :ref:`supported_platforms` (Step 4).

.. _ci_checks:

CI checks
---------

The pipelines live under `.github/workflows <https://github.com/eclipse-score/reference_integration/tree/main/.github/workflows>`_. They
build or test explicit aggregate targets (``//images/<platform>:image``,
``//platform_integration_tests:pit``, ...) or run scripts over all modules in
``known_good.json``, so most of them pick up your module without changes; the
table says what each check verifies and whether you typically need to touch
anything.

**Gating** marks the checks that run in the merge queue
(``merge_group``) and must therefore be green before a pull request can be
merged. The remaining checks are informational, run only on ``push``/schedule,
or gate a different event (release approvals). The definitive list of *required*
status checks is configured in the repository's GitHub branch-protection /
merge-queue settings; the column below reflects merge-queue participation
declared in the workflows.

.. list-table::
   :header-rows: 1
   :widths: 30 36 12 22

   * - Check (workflow)
     - What it verifies
     - Gating
     - Your action
   * - `build_and_test_qnx.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/build_and_test_qnx.yml>`_
     - Builds the QNX x86_64 IFS and runs the platform integration tests on QEMU;
       builds the QNX aarch64 IFS.
     - **yes**
     - none (graph-wide)
   * - `build_and_test_autosd.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/build_and_test_autosd.yml>`_
     - Builds the AutoSD bootc OCI images (``//images/autosd:bootc_qemu``,
       x86_64 and aarch64), switches an eclipse-autosd QEMU image to them with
       ``bootc switch`` and runs the showcases in it. On ``release`` events it
       also packages the AutoSD release archives.
     - **yes**
     - none (graph-wide)
   * - `build_and_test_ebclfsa.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/build_and_test_ebclfsa.yml>`_
     - Builds the EBcLfSA image and runs the high-integrity safety tests.
     - **yes**
     - none (graph-wide)
   * - `known_good_correct.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/known_good_correct.yml>`_
     - Fails if the generated Bazel fragments drift from ``known_good.json``.
     - **yes**
     - commit step 1.2 output
   * - `bzlmod-lock.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/bzlmod-lock.yml>`_
     - Verifies ``MODULE.bazel.lock`` is consistent with the module graph.
     - **yes**
     - update lockfile if it fails
   * - `format.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/format.yml>`_
     - Runs the code-formatting checks.
     - **yes**
     - run the format targets
   * - `copyright.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/copyright.yml>`_
     - Checks the copyright headers of this repository's files.
     - **yes**
     - add the header to new files
   * - `pr_description.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/pr_description.yml>`_
     - Checks the pull request title (Conventional Commits) and description.
     - **yes**
     - fix title or description
   * - `codeql-multiple-repo-scan.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/codeql-multiple-repo-scan.yml>`_
     - *Legacy:* multi-repository CodeQL MISRA C++ scan without a build across
       all repositories pinned in ``known_good.json``; superseded by the
       per-module CodeQL jobs of ``module_tests.yml``.
     - **yes**
     - none
   * - `test_and_docs.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/test_and_docs.yml>`_
     - Calls ``module_tests.yml`` (module unit tests and coverage), runs the
       feature, Linux platform and module integration tests, builds the docs
       and reports and publishes them to Pages.
     - **yes**
     - ``metadata`` in Step 1, docs in Step 2, reports in Step 7
   * - `module_tests.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/module_tests.yml>`_
     - One job per ``target_sw`` module: its own unit tests (and coverage)
       against the integration's dependency set (Step 3), plus the CodeQL and
       lint jobs of the modules listed in ``metadata.static_analysis`` (Step 8).
     - via ``test_and_docs.yml``
     - set ``metadata.test_args`` and ``metadata.static_analysis``
   * - `check_release_approvals.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/check_release_approvals.yml>`_
     - Enforces required approvals on PRs targeting ``releases/*`` branches.
     - release branches only
     - none
   * - `build_and_test_linux.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/build_and_test_linux.yml>`_
     - Builds the Linux x86_64 image and product SBOM and runs the unit tests of
       ``deploy/``; the Linux platform integration tests run in ``test_and_docs.yml``.
     - no
     - none (graph-wide)
   * - `build_and_test_linux_target.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/build_and_test_linux_target.yml>`_
     - Builds the Linux x86_64 and aarch64 release archives, runs the showcases from them on
       stock Ubuntu and Debian containers and attaches them to releases.
     - no
     - none (graph-wide)
   * - `internal_tests.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/internal_tests.yml>`_
     - Runs the integration tooling tests (``//scripts/tooling:tooling_tests``).
     - no
     - only if you change scripts
   * - `docs_check.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/docs_check.yml>`_
     - Fast documentation build with the shared ``cicd-workflows`` docs workflow,
       to surface warnings early; publishes nothing.
     - no
     - fix docs warnings
   * - `daily.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/daily.yml>`_
     - Scheduled maintenance from ``cicd-workflows`` (e.g. stale pull requests).
     - no
     - none
   * - `drive_replay_preview.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/drive_replay_preview.yml>`_
     - Temporary preview of the drive replay showcase.
     - no
     - none
   * - `test_integration.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/test_integration.yml>`_ /
       `reusable_smoke-test.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/reusable_smoke-test.yml>`_ /
       `reusable_integration-build.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/reusable_integration-build.yml>`_
     - Smoke-test / reusable build of the latest module ``main`` branches.
     - no
     - none

.. _reports:

Reports
-------

The consolidated outputs published by the integration. They are built by
``test_and_docs.yml`` and rendered into the documentation site.

.. list-table::
   :header-rows: 1
   :widths: 30 40 30

   * - Report
     - Contents
     - Source / target
   * - Consolidated documentation
     - All integrated module docs merged into one Sphinx site.
     - `BUILD <https://github.com/eclipse-score/reference_integration/blob/main/BUILD>`_ ``docs(...)`` → ``bazel run //:docs``
   * - Platform verification report
     - Verification overview (one row per feature), then requirements,
       architecture and inspection statistics of every feature in the build,
       plus the unit-test, coverage and static analysis summaries.
     - `docs/verification_report/platform_verification_report.rst <https://github.com/eclipse-score/reference_integration/blob/main/docs/verification_report/platform_verification_report.rst>`_
   * - Module verification reports
     - Links to each module's own ``module_verification_report`` page
       (maintained by hand).
     - `docs/verification_report/modules/index.rst <https://github.com/eclipse-score/reference_integration/blob/main/docs/verification_report/modules/index.rst>`_
   * - Unit test summary
     - Per-module unit-test execution table (generated at build time by
       ``module_tests.py report``).
     - `docs/verification_report/unit_test_summary.md <https://github.com/eclipse-score/reference_integration/blob/main/docs/verification_report/unit_test_summary.md>`_
   * - Coverage summary
     - Per-module line/function/branch coverage table for the modules in
       ``COVERAGE_MODULES`` (generated at build time by
       ``module_tests.py report``).
     - `docs/verification_report/coverage_summary.md <https://github.com/eclipse-score/reference_integration/blob/main/docs/verification_report/coverage_summary.md>`_
   * - Static analysis summary
     - Per-module status of the CodeQL and lint analyses (generated at build
       time by ``module_tests.py report``); the findings themselves are in the
       module verification reports.
     - `docs/verification_report/static_analysis_summary.md <https://github.com/eclipse-score/reference_integration/blob/main/docs/verification_report/static_analysis_summary.md>`_
   * - Component coverage
     - Combined LCOV of the modules, rendered per component by docs-as-code;
       the detailed HTML report per module is in its ``module_tests`` artifact.
     - ``coverage-report/coverage_report.dat`` ←
       ``python3 scripts/module_tests.py report <reports dir>``
   * - Release-wide progress overview
     - Per-release progress charts, current release split by module.
     - `docs/s_core_v_1/releases/progress_overview.rst <https://github.com/eclipse-score/reference_integration/blob/main/docs/s_core_v_1/releases/progress_overview.rst>`_
   * - Integration status dashboard
     - Live build/health overview of the integration.
     - `status_dashboard.html <../status_dashboard.html>`_
