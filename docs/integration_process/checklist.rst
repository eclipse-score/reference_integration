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

Checklist
=========

Use this as a final review before opening your pull request:

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Step
     - Done when…
   * - 1 · Add module (register, regenerate, patches)
     - module entry added under ``modules.target_sw`` with ``repo`` +
       ``version`` (a release or a commit hash); ``update_module_from_known_good.py`` ran,
       ``MODULE.bazel.lock`` refreshed and both committed; patches referenced if
       needed; ``known_good.json matches Bazel`` and ``Common checks`` jobs green.
   * - 2 · Documentation
     - mounted automatically from ``known_good.json`` (no ``"docs": {"enabled": false}``);
       ``bazel run //:docs`` shows the module in its section.
   * - 3 · Unit tests (default platform)
     - ``metadata.test_args`` set; ``module_tests.py run <module>`` passes
       (``Test <module>`` job of ``module_tests``); exclusions documented in
       ``metadata.test_notes``.
   * - 4 · Platforms (build & test)
     - module daemons and services packaged under ``deploy/<module>``,
       registered in ``//deploy:platform_bundle``, listed in
       ``deploy/README.md`` and in the product SBOM; configuration placed as
       ``deploy/README.md`` defines; showcase applications only
       (``score_pkg_bundle`` + ``*.score.json``, registered in both
       ``showcases`` and ``showcases_bundle`` of ``showcases/BUILD``); the
       image builds are green.
   * - 5 · Component tests
     - *no own stage yet;* module component/integration suites declared in
       ``metadata.integration_test_targets`` if available.
   * - 6 · Integration tests
     - platform integration test for the showcase under
       ``platform_integration_tests/<module>`` (in the ``pit`` suite); feature
       integration tests under ``feature_integration_tests`` where needed.
   * - 7 · Reporting
     - module listed in the unit-test summary; its module verification report
       linked in ``docs/verification_report/modules/index.rst``;
       ``metadata.coverage`` not ``false`` once its integrated version
       supports ``coverage_tool``.
   * - 8 · Code quality
     - ``//quality/static_analysis:codeql`` (C++) and ``build:lint`` provided
       by the module and listed in ``metadata.static_analysis``; ``CodeQL`` and
       ``Lint`` jobs green; formatting and copyright checks pass.
