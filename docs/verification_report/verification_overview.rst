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

One row per feature of the
:doc:`platform verification report <platform_verification_report>`, counted
from the needs of this documentation build like the verification reports
themselves. The feature requirements are the feature's own; the components are
all components that belong to the feature, summed over every module that
includes them. A feature name leads to its section in the platform report, a
module name to the :doc:`module verification report <modules/index>`.

.. verification-overview::

How to read the table
---------------------

* **Scope** — the ``report_version`` of the platform report; requirements whose
  ``valid_from`` is later are not counted. Only features with at least one
  feature requirement in scope are listed, and only components with at least one
  component requirement in scope are counted.
* **Status** columns — green is ``valid`` or ``valid_inspected``, red is
  ``invalid``. The overview does not split by safety class, so it does not
  tell inspected from not yet inspected elements, and its percentages combine
  ASIL B and QM; the module and platform reports show them separately.
* **Test coverage** columns — green: at least one test fully verifies the
  requirement, orange: only partially verifying tests, red: no verifying test.
* **Line coverage** and **Branch coverage** — lines and branches covered by
  unit tests over all measured components of the feature; green from 85 %,
  yellow from 44 %, red below.
* **Work products** — requirements, architecture and implementation
  inspection, DFA and FMEA per component: documents found over documents
  expected.

``—`` in any cell means there is nothing to count or no measurement. Hover
over a bar to see the counts behind it.

.. note::

   Prototype. The overview reuses the counting helpers of docs-as-code; once
   the columns are agreed it is meant to move to docs-as-code as a template
   next to the module and platform verification reports.
