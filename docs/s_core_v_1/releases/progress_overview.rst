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

:hide-toc:

Release-wide Progress Overview
==============================

.. important::

   **Data collected on: 2026-12-13**

This page shows how the S-CORE platform grew across releases. Each chart
aggregates one metric over all tracked modules; every bar is split into colour
slots, one slot per contributing module. The grey slots hold counts that
belong to no single module: *Platform* for the stakeholder requirements,
*Platform Integration* for integration tests of the platform as a whole.

The last column, named after the release in progress (the next release
milestone), shows the state of the modules pinned in ``known_good.json`` on
the release branch; it is replaced by the release tag once the release is
published.

The charts cover the modules integrated as target software, i.e. the
``target_sw`` section of ``known_good.json``. Requirements and architecture
elements whose ``valid_from`` names a release later than the last column
(currently v1.0.0) are left out; elements without ``valid_from`` are always
counted.

For the **current** state — per-module and per-component requirements,
architecture, traceability, coverage and work-product status — use the
verification reports, which are generated from the needs data of this
documentation build:

* :doc:`Platform Verification Report </verification_report/platform_verification_report>`
  — feature-level requirements, architecture and inspection statistics.
* :doc:`Module Verification Reports </verification_report/modules/index>`
  — per module: components, component requirements, architectural elements,
  requirements traceability, test coverage and verification work products.

.. note::

   All columns are recounted from the module sources pinned by each release, so
   the series is internally comparable. The counts are source-derived and
   therefore differ from CI figures — test counts are test *definitions*, not
   parameterised CI runs. Treat the numbers as indicative; the verification
   reports are the authoritative source.

.. _progress_overview_requirements:

Requirements
------------

.. figure:: /_assets/pa1_stkh_req_progress.svg
   :alt: Stakeholder requirements per release
   :width: 880px

   Stakeholder requirements of the platform per release. They belong to the
   platform as a whole, not to a module.

.. figure:: /_assets/pa2_feat_req_progress.svg
   :alt: Feature requirements per release, split by module
   :width: 880px

   Feature requirements across the tracked modules per release.

.. figure:: /_assets/pa2_comp_req_progress.svg
   :alt: Component requirements per release, split by module
   :width: 880px

   Component requirements, including assumptions of use, across the tracked
   modules per release.

.. _progress_overview_architecture:

Architecture
------------

.. figure:: /_assets/pa3_feat_arc_progress.svg
   :alt: Feature architecture elements per release, split by module
   :width: 880px

   Feature architecture elements, including logical interfaces, across the
   tracked modules per release.

.. figure:: /_assets/pa3_comp_arc_progress.svg
   :alt: Component architecture elements per release, split by module
   :width: 880px

   Component architecture elements, including real interfaces, across the
   tracked modules per release.

.. _progress_overview_implementation:

Implementation
--------------

.. figure:: /_assets/pa4_impl_progress.svg
   :alt: Lines of code per release, split by module
   :width: 880px

   Lines of code across the tracked modules per release, excluding
   documentation and third-party sources.

.. figure:: /_assets/pa4_language_share.svg
   :alt: C++ and Rust share of the code per module
   :width: 880px

   Share of C++ and Rust in the code of each module, for the last column of
   the charts above. Other languages, such as Python, are left out.

.. _progress_overview_verification:

Verification
------------

.. figure:: /_assets/pa5_platform_integration_test_progress.svg
   :alt: Platform integration tests per release, split by module
   :width: 880px

   Platform integration test definitions hosted in ``reference_integration``
   per release, attributed to the module under test. Tests of the platform as
   a whole, such as SSH access or the combined showcases, form the *Platform
   Integration* slot.

.. figure:: /_assets/pa5_feat_integration_test_progress.svg
   :alt: Feature integration tests per release, split by module
   :width: 880px

   Feature integration test definitions hosted in ``reference_integration``
   per release, attributed to the module under test. Before the platform
   integration tests got their own directory, platform-wide tests were kept
   here and form the *Platform Integration* slot.

.. figure:: /_assets/pa5_comp_integration_test_progress.svg
   :alt: Component integration tests per release, split by module
   :width: 880px

   Component integration test definitions kept in the module repositories per
   release.

.. figure:: /_assets/pa5_unit_test_progress.svg
   :alt: Unit tests per release, split by module
   :width: 880px

   Unit test definitions across the tracked modules per release.
