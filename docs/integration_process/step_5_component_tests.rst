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

Step 5 — Add component tests
============================

.. admonition:: What it unlocks
   :class: tip

   **Component-level verification** — Your module is verified **in isolation as
   a component** — its public interfaces are tested against their specification,
   independently of the other modules and of the full integration images.

.. warning::

   **Only partially available.** The Reference Integration has no component-test
   stage of its own yet. What exists: a module can declare its own component or
   integration test suites in ``metadata.integration_test_targets`` (e.g.
   ``//score/kvs/tests/test_cases:cit`` of persistency) and the integration runs
   them against its dependency set, see :ref:`module_integration_tests` in
   Step 6. A stage that tests a single module's components and interfaces in
   isolation, between the unit tests of Step 3 and the runtime integration tests
   of Step 6, still needs to be designed and wired into the integration and its
   CI. Update this step once the mechanism exists.
