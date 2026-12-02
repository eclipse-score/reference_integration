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

.. _reporting:

Step 7 — Add coverage and verification reports
==============================================

.. admonition:: What it unlocks
   :class: tip

   **Consolidated reports** — Your module shows up in the **consolidated
   coverage and verification / status reports** that are published alongside the
   docs — the evidence side of the integration.

.. note::

   **No extra action is required here.** As already explained in
   :doc:`Step 3 <step_3_unit_tests>`, the ``module_tests`` workflow already
   executes your module's unit tests and collects its coverage. If your module
   passes Step 3, it is automatically part of the reports described below —
   this chapter only explains *how* that collection, aggregation and publishing
   happens.

How unit-test results and coverage are collected
------------------------------------------------

``scripts/module_tests.py run <module>`` (Step 3) leaves one report per module:
the JUnit ``test.xml`` files of the run and, for the modules with coverage
enabled, the coverage export. ``module_tests.yml`` uploads each report as an
artifact; ``test_and_docs.yml`` downloads them all and runs:

.. code-block:: bash

   python3 scripts/module_tests.py report _module_reports

Coverage is measured only for the modules listed in ``COVERAGE_MODULES`` in
`scripts/module_tests.py <https://github.com/eclipse-score/reference_integration/blob/main/scripts/module_tests.py>`_,
i.e. modules whose integrated version uses ``coverage_tool``
(``@score_coverage``). For them the test run is a ``bazel coverage`` with the
module's ``llvm_cov`` configuration; the others run ``bazel test`` and appear in
the unit-test table only. To enrol your module, provide an ``llvm_cov`` config
and ``coverage_tool`` in your module and add it to ``COVERAGE_MODULES`` once a
version with them is integrated.

Where the results are exported
------------------------------

``module_tests.py report`` **exports the results** in three forms:

* **Markdown summaries in the docs.** A unit-test execution table and a
  coverage table are written to
  `docs/verification_report/unit_test_summary.md <https://github.com/eclipse-score/reference_integration/blob/main/docs/verification_report/unit_test_summary.md>`_
  (columns: module, status, passed, failed, skipped, total) and
  `docs/verification_report/coverage_summary.md <https://github.com/eclipse-score/reference_integration/blob/main/docs/verification_report/coverage_summary.md>`_
  (columns: module, status, lines, functions, branches). These two files are
  pulled into the published documentation by
  `docs/verification_report/platform_verification_report.rst <https://github.com/eclipse-score/reference_integration/blob/main/docs/verification_report/platform_verification_report.rst>`_,
  so every module's unit-test and coverage numbers appear in the
  **Platform Verification Report** on the docs site. A module without a report
  is listed as failed, not left out.
* **Component coverage.** The modules' LCOV files are combined into
  ``coverage-report/coverage_report.dat`` for the documentation build, see
  below. Each module report also contains the detailed HTML coverage report.
* **CI job summary.** Each module job and the ``report`` step append their
  summaries to the GitHub Actions **job summary** (``$GITHUB_STEP_SUMMARY``),
  so failed targets and the tables are visible directly on the workflow run.

Component coverage in the documentation
---------------------------------------

``scripts/module_tests.py`` uses ``--config=llvm_cov`` and exports reports through
``@score_coverage//:generate_coverage_html`` for the integrated Baselibs, Crypto,
Persistency, Logging, Kyron, Lifecycle and Time versions. Communication and Config
Management run their unit tests without coverage until a version using
``coverage_tool`` is integrated; the
activation points are commented in ``COVERAGE_MODULES`` in the script.

The export uses ``COVERAGE_THRESHOLD=0`` to collect evidence without adding a
percentage gate. It contains plain LCOV at ``coverage/coverage_report.dat`` and
the detailed HTML report. Source paths are translated to the reference
integration's repository identities before upload; for example,
``score/foo.cpp`` in Baselibs becomes
``external/score_baselibs+/score/foo.cpp``.

The ``report`` command combines these files into
``coverage-report/coverage_report.dat``, which docs-as-code reads when the
published documentation is built. Component coverage uses only the
``primary_need_id`` and ``code_targets`` already exported by the pinned modules.
Missing ownership or measurements remain unavailable; the integration does not
add component metadata through patches.

To include coverage in a local documentation build:

.. code-block:: bash

   python3 scripts/module_tests.py run score_persistency
   python3 scripts/module_tests.py report _module_tests/reports
   bazel run //:docs_shim

Verification & status reports
-----------------------------

The consolidated reports live under
`docs/verification_report <https://github.com/eclipse-score/reference_integration/tree/main/docs/verification_report>`_, the S-CORE v1.x target under
`docs/s_core_v_1/roadmap <https://github.com/eclipse-score/reference_integration/tree/main/docs/s_core_v_1/roadmap>`_
and the release-wide progress overview next to the release notes under
`docs/s_core_v_1/releases <https://github.com/eclipse-score/reference_integration/tree/main/docs/s_core_v_1/releases>`_.
Your module appears in the platform and module
verification reports as soon as its documentation is part of the build. Once it
is listed in the ``target_sw`` section of ``known_good.json`` it also gets a
colour slot in the per-release progress charts of
``docs/s_core_v_1/releases/progress_overview.rst`` with the next refresh.
The full catalogue of reports is under :ref:`reports`.
