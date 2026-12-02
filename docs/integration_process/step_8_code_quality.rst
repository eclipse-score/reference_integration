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

   **Static analysis** — Your module's C++ source is **statically analysed**
   on every pull request, on top of the unit, component and integration tests of
   the previous steps.

The CodeQL scan checks out every module pinned in ``known_good.json``, so it
picks up your module automatically once it is listed there — there is nothing
module-specific to wire in. The formatting and copyright checks cover the files
of this repository, e.g. your showcase and tests.

What runs today
---------------

* **Formatting checks** (all languages) —
  `format.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/format.yml>`_ runs the shared S-CORE
  formatter (a reusable workflow from
  `cicd-workflows <https://github.com/eclipse-score/cicd-workflows>`_) and fails
  if any file is not formatted. Reproduce / fix locally by running the format
  targets before pushing.
* **Copyright check** (all files of this repository) —
  `copyright.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/copyright.yml>`_
  runs ``cr_checker`` from ``score_tooling`` and fails on files without a
  copyright header. It checks this repository only, not the module sources.
* **CodeQL multi-repo scan** (C++) —
  `codeql-multiple-repo-scan.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/codeql-multiple-repo-scan.yml>`_
  checks out every module pinned in ``known_good.json`` and runs CodeQL with the
  **MISRA C++ coding standards** pack across all of them.

.. note::

   **Missing — to be introduced.** There is no **clang-tidy** stage for C++ and
   no **Clippy** stage for Rust in the integration yet. Until then, static
   analysis in the integration relies on the CodeQL scan only; Rust code is not
   statically analysed here, only in the modules' own CI.

Generated reports
-----------------

The CodeQL scan exports its findings as build artifacts on the workflow run:

* a **SARIF** result file (``sarif-results/cpp.sarif``), uploaded as the
  ``codeql-sarif-results`` artifact, and
* a human-readable **HTML report** (``codeql-report.html``), generated from the
  SARIF with ``sarif-tools`` and uploaded as the ``codeql-html-report``
  artifact.

Download these from the *Artifacts* section of the CodeQL workflow run to review
the C++ findings. The SARIF is also uploaded to GitHub code scanning. The
formatting and copyright checks do not produce a separate report — they pass or
fail directly on the workflow run, with the offending files shown in the job
log.
