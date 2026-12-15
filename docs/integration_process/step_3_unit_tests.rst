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

Step 3 — Get compiled and unit-tested on the default platform
=============================================================

.. admonition:: What it unlocks
   :class: tip

   **Default-platform unit tests** — Every module under ``modules.target_sw``
   in ``known_good.json`` is automatically **compiled and run through its own
   unit tests** on the default platform (Linux ``x86_64``), against the
   dependency versions of the integration. As soon as your module is in the
   graph (Step 1) and declares its ``metadata.test_args``, its unit tests are
   part of the integration's quality gate.

Unit tests are driven by
`scripts/module_tests.py <https://github.com/eclipse-score/reference_integration/blob/main/scripts/module_tests.py>`_.
The ``module_tests`` workflow
(`module_tests.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/module_tests.yml>`_)
starts one job per module under ``modules.target_sw``, each running:

.. code-block:: bash

   python3 scripts/module_tests.py run score_my_module

The script does **not** test your module inside the integration's workspace. It
runs your module's own tests in your module's own workspace, but with the
integration's dependency set:

#. It copies the integration's fetched copy of your module — the pinned version
   or commit with the ``bazel_patches`` of Step 1 applied — to
   ``_module_tests/score_my_module``.
#. It pins every module that your module and the integration share to the
   integration's copy with ``--override_module``, so your tests run against the
   same baselibs, communication, … as the integration. Modules that cannot be
   pinned are listed in the job summary.
#. It layers the integration's unified toolchain configuration
   (`bazel_common/unified.bazelrc <https://github.com/eclipse-score/reference_integration/blob/main/bazel_common/unified.bazelrc>`_)
   over your module's ``.bazelrc`` and uses the integration's Bazel version.
#. It runs ``bazel test`` — or ``bazel coverage`` for the modules with coverage
   enabled, see :ref:`reporting` — with your ``metadata.test_args``, adding the
   unified configuration before any ``--``: ``--config=unified``, or for
   coverage ``--config=unified-base`` with ``--build_tests_only`` and
   ``--config=llvm_cov``, plus ``--config=unified-rust`` for Rust modules. For
   coverage it drops ``--config=x86_64-linux``, ``--config=score-linux-x86_64``
   and ``--config=asan_ubsan_lsan`` from your arguments, since they conflict
   with your module's ``llvm_cov`` config.

What you can tune from ``known_good.json``
------------------------------------------

You do not edit ``module_tests.py`` to control what is tested — the per-module
``metadata`` in ``known_good.json`` (Step 1) drives it:

* ``metadata.test_args`` — the configs, filters and target patterns of your
  module's own unit-test CI, e.g. ``["--config=x86_64-linux", "//score/..."]``.
  Without them no test runs and the job fails.
* ``metadata.extra_test_config`` — extra build settings (without ``--``) for
  this module, e.g. feature flags.
* ``metadata.exclude_test_targets`` — test targets that must **not** run
  (flaky, environment-specific or not meaningful against the integration's
  versions). The runner turns each into a negative target pattern. Record the
  reason in ``metadata.test_notes``.
* ``metadata.langs`` — ``rust`` adds the integration's Rust toolchain
  (``--config=unified-rust``).

So enrolling your module into unit testing requires no extra step beyond Step 1
and a correct ``metadata.test_args``.

Reproduce locally
-----------------

.. code-block:: bash

   python3 scripts/module_tests.py run score_my_module
   python3 scripts/module_tests.py report _module_tests/reports

The report of a module run lands under ``_module_tests/reports/<module>``:
the JUnit ``test.xml`` files, the coverage export (if enabled), the
``overrides.bazelrc`` that was used and a ``summary.md`` with the failed targets.
``report`` turns all module reports into the unit-test and coverage summaries of
the verification report (Step 7).

In CI, ``module_tests.yml`` is called from the ``test_and_docs`` workflow
(`test_and_docs.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/test_and_docs.yml>`_),
which then builds the documentation with the results (see :ref:`ci_checks`).
It can also be started on its own via ``workflow_dispatch``. The same workflow
runs the static analyses of Step 8 the same way, as ``CodeQL <module>`` and
``Lint <module>`` jobs.

.. note::

   **Planned refactoring.** The unit tests already run in their own reusable
   workflow, but it still lives in this repository. A **unit-test workflow shared
   across all S-CORE repositories**, hosted centrally in the
   `cicd-workflows <https://github.com/eclipse-score/cicd-workflows>`_
   repository, is still to be introduced.
