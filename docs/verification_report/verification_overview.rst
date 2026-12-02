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

Two summaries of the verification reports, counted from the needs of this
documentation build exactly like the reports themselves: one row per module
and one row per feature. A module or feature name leads to the details behind
its row.

Per Module
----------

One row per :doc:`module verification report <modules/index>`, summed over the
components of the module.

.. verification-overview::
   :by: module

Per Feature
-----------

One row per feature of the
:doc:`platform verification report <platform_verification_report>`, in its
release scope. The feature requirements are the feature's own; the components
are all components that belong to the feature, summed over every module that
includes them.

.. verification-overview::
   :by: feature

How to read the tables
----------------------

* **Scope** — the release a module report is limited to
  (``applies_to_module_version``); requirements whose ``valid_from`` is later are
  not counted. ``all`` means the report is unscoped. The feature table uses the
  ``report_version`` of the platform report. Only components with at least one
  requirement in scope are counted, and only features with at least one feature
  requirement in scope are listed.
* **Status** columns — green is ``valid`` or ``valid_inspected``, red is
  ``invalid``. The overview does not split by safety class, so it does not
  tell inspected from not yet inspected elements; the module and platform
  reports do.
* **Test coverage** columns — green: at least one test fully verifies the
  requirement, orange: only partially verifying tests, red: no verifying test.
* **Line coverage** — lines covered by unit tests over all instrumented
  components of the row; green from 85 %, yellow from 44 %, red below.
  ``—`` means none of these components has a coverage measurement.
* **Work products** — requirements, architecture and implementation
  inspection, DFA and FMEA per component: documents found over documents
  expected.

``—`` in any cell means there is nothing to count or no measurement. Hover
over a bar to see the counts behind it.

.. note::

   Prototype. The overview reuses the counting helpers of docs-as-code; once
   the columns are agreed it is meant to move to docs-as-code as a template
   next to the module and platform verification reports.
