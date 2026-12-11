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

Step 8 — Code quality
=====================

.. admonition:: What it unlocks
   :class: tip

   **Static analysis** — Your module's source is **statically analysed** —
   CodeQL MISRA C++ and the clang-tidy, Clippy and Ruff linters of the central
   S-CORE policies — against the integration's dependency set, and the findings
   appear in your module verification report, on top of the unit, component and
   integration tests of the previous steps.

Static analysis per module
--------------------------

The ``module_tests`` workflow
(`module_tests.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/module_tests.yml>`_)
analyses every module that lists the analyses in ``metadata.static_analysis``
of ``known_good.json``. Like the unit tests of Step 3, each analysis runs in
the module's own workspace with the integration's versions pinned, one job per
module and analysis:

.. code-block:: json

   "metadata": {
       "static_analysis": ["codeql", "lint"]
   }

``codeql`` — job ``CodeQL <module>``
   ``python3 scripts/module_tests.py codeql <module>`` runs the module's
   ``//quality/static_analysis:codeql`` target: a traced CodeQL build with the
   MISRA C++ coding standards, defined with the ``codeql_analysis`` macro of
   ``@score_tools//codeql:defs.bzl``. The traced build uses the module's own
   test configs plus the integration's LLVM toolchain (the hermetic GCC cannot be
   traced). For C++ modules.

``lint`` — job ``Lint <module>``
   ``python3 scripts/module_tests.py lint <module>`` builds the module's
   ``--config=lint`` with ``--output_groups=rules_lint_machine`` and collects the
   SARIF reports of its ``rules_lint`` aspects — clang-tidy from
   ``score_cpp_policies``, Clippy from ``score_rust_policies``, Ruff for Python.
   It covers the non-test, non-``manual`` ``cc_``, ``rust_`` and ``py_`` targets
   below ``metadata.code_root_path`` without ``metadata.exclude_test_targets``.

Your module provides the contract the two commands rely on:

.. code-block:: python

   # quality/static_analysis/BUILD
   load("@score_tools//codeql:defs.bzl", "codeql_analysis")

   codeql_analysis(
       name = "codeql",
       targets = ["//score/..."],
       keep_going = True,
   )

.. code-block:: text

   # .bazelrc
   build:lint --aspects=//tools/lint:linters.bzl%clang_tidy_aspect
   build:lint --output_groups=+rules_lint_human

Findings do not fail the job (``fail_on_violation=false``); a job fails only
when the analysis itself fails. ``module_tests.py report`` copies the SARIF
files to ``static-analysis-report/<module>+/``, from which docs-as-code renders
the static analysis section of your **module verification report**, and writes
the per-module status table
`docs/verification_report/static_analysis_summary.md <https://github.com/eclipse-score/reference_integration/blob/main/docs/verification_report/static_analysis_summary.md>`_
(see :ref:`reporting`). Reproduce locally with:

.. code-block:: bash

   python3 scripts/module_tests.py codeql score_my_module
   python3 scripts/module_tests.py lint score_my_module

.. note::

   Most modules get the contract through a ``*-static-analysis-contract.patch``
   in ``patches/<module>/`` today. Add the targets to your module itself instead,
   so the integration does not need a patch.

Further checks
--------------

* **CodeQL multi-repo scan** (C++, *legacy*) —
  `codeql-multiple-repo-scan.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/codeql-multiple-repo-scan.yml>`_
  checks out every repository pinned in ``known_good.json`` and runs CodeQL
  without a build (``build-mode: none``) with the **MISRA C++ coding
  standards** pack across all of them. It is superseded by the per-module
  ``codeql`` analysis above, which analyses a traced build and reports per
  module; do not rely on it for a new module. Its SARIF
  (``codeql-sarif-results``) and HTML report (``codeql-html-report``) are
  artifacts of the workflow run; the SARIF is also uploaded to GitHub code
  scanning.
* **Formatting checks** (all languages) —
  `format.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/format.yml>`_ runs the shared S-CORE
  formatter (a reusable workflow from
  `cicd-workflows <https://github.com/eclipse-score/cicd-workflows>`_) on the
  files of this repository, e.g. your showcase and tests, and fails if any file
  is not formatted.
* **Copyright check** —
  `copyright.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/copyright.yml>`_
  runs ``cr_checker`` from ``score_tooling`` and fails on files of this
  repository without a copyright header.

The formatting and copyright checks pass or fail directly on the workflow run,
with the offending files shown in the job log.
