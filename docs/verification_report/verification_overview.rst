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

Verification Overview
=====================

One row per :doc:`module verification report <modules/index>`, summed over the
components of the module. The figures are counted from the needs of this
documentation build exactly like the module reports, so a module name leads to
the details behind its row.

.. verification-overview::

How to read the table
---------------------

* **Scope** — the release the module report is limited to
  (``applies_to_module_version``); requirements whose ``valid_from`` is later are
  not counted. ``all`` means the report is unscoped. Only components with at
  least one requirement in scope are counted.
* **Requirement status** and **Architecture status** — green is done: ASIL B
  elements in ``valid_inspected``, QM elements in ``valid`` (QM is not formally
  inspected). Yellow is ``valid`` but not yet inspected (ASIL B only), red is
  ``invalid``.
* **Requirement test coverage** — green: at least one test fully verifies the
  requirement, orange: only partially verifying tests, red: no verifying test.
* **Line coverage** — lines covered by unit tests over all instrumented
  components of the module; green from 85 %, yellow from 44 %, red below.
  ``no data`` means no component of the module has a coverage measurement.
* **Work products** — requirements, architecture and implementation
  inspection, DFA and FMEA per component: documents found over documents
  expected.

Hover over a bar to see the counts behind it.

.. note::

   Prototype. The overview reuses the counting helpers of docs-as-code; once
   the columns are agreed it is meant to move to docs-as-code as a template
   next to the module and platform verification reports.
