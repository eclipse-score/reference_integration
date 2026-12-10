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

S-CORE Platform v1.0 release note (DRAFT)
===========================================

.. warning::

   **DRAFT - release in progress.** v1.0.0 is not released yet (planned for
   2026-12-14). This note shows the current state of the integration and changes
   until the release is published.


.. document:: S-CORE v1.0 release note
   :id: doc__score_v10_release_note
   :status: draft
   :safety: QM
   :security: YES
   :realizes: wp__platform_sw_release_note
   :version: 1

| **Platform Name:** S-CORE
| **Release Tag:** v1.0.0
| **Origin Release Tag:** v0.10.0
| **Release Date:** 2026-12-14


📋 Overview
^^^^^^^^^^^^

This document provides an overview of the changes, improvements, and bug fixes
included in the software platform release version v1.0.0 as compared to the
previous platform release (v0.10.0).

.. figure:: /s_core_v_1/releases/_assets/architecture_v1_0.svg
   :width: 50%
   :alt: S-CORE v1.0 reference integration architecture

   Modules, components and images of the reference integration v1.0.0.

The maturity classification of the software modules (Release, Preview,
Experimental) is explained in `DR-003-Strat: Module Maturity Classification <https://github.com/eclipse-score/score/blob/main/docs/design_decisions/strategy/DR-003-strat.md>`__.

.. important::

   **External ISO 26262 safety audit:** The independent assessor exida audited
   the S-CORE processes against ISO 26262:2018, see the
   `exida Safety Audit Report, Intermediate Summary R087 V4R0 (PDF) <https://github.com/eclipse-score/process_description/blob/v2.3.1/process/release_notes/_assets/ECLIPSE-1902-152_2025-R087-Safety-Audit-Summary-SCORE-V4R0.pdf>`__.
   The audit found no deviation (major finding) and no direct conflict with the
   objectives of ISO 26262. According to exida, the audited processes enable
   the development of safety-related software in the S-CORE open source
   development environment. This shows that a platform developed with the
   S-CORE processes and tools in open source can be brought to a qualifiable
   level. The open actions and recommendations are listed in the
   `process description release note v2.3.0 <https://github.com/eclipse-score/process_description/blob/v2.3.1/process/release_notes/release_note_v_2_3_0.rst>`__.

.. note::

   **Maturity level names swapped (Experimental ↔ Preview):** In earlier
   releases and drafts, the two lower DR-003 maturity levels were named the
   wrong way round due to a bug/misunderstanding. With ``v1.0.0``
   (`score#3577 <https://github.com/eclipse-score/score/pull/3577>`__), the
   names have been corrected so the progression is now **Experimental → Preview
   → Release** (what was previously labelled *Preview* is now *Experimental*,
   and what was previously labelled *Experimental* is now *Preview*). The
   underlying criteria and each module's actual maturity level did not change.


📜 Disclaimer
--------------

This release note does not "release for production", as it does not come with a
safety argumentation and a performed safety assessment.
The work products compiled in the safety package are created with care according
to a process satisfying standards, but the project, being a non-profit and open
source organization, can not take over any liability for its content.


🔄 Changes to the Platform
^^^^^^^^^^^^^^^^^^^^^^^^^^^

✨ New Features
----------------

Module set
~~~~~~~~~~

- New software modules:

  - **Crypto** ``v0.1.0`` provides cryptographic services to applications: a
    crypto daemon, a PKCS#11 library (cryptoki) and a post-quantum
    cryptography (PQC) provider. ``reference_integration`` deploys the daemon
    via ``//deploy/crypto`` and runs it in the Crypto Hashing Demo and Drive
    Replay showcases
    (`#490 <https://github.com/eclipse-score/reference_integration/pull/490>`__,
    `#559 <https://github.com/eclipse-score/reference_integration/pull/559>`__,
    `#567 <https://github.com/eclipse-score/reference_integration/pull/567>`__).
  - **Diagnostics** ``v0.6.0`` provides vehicle diagnostics based on Eclipse
    OpenSOVD: the SOVD gateway offers the diagnostic services of the platform
    and its applications, and the classic diagnostic adapter (CDA) connects
    classic UDS-based ECUs. Both run in the Linux, EB corbos, AutoSD and QNX
    images. The components are prototypes; the showcase uses development
    credentials, not production authentication
    (`#482 <https://github.com/eclipse-score/reference_integration/pull/482>`__,
    `#558 <https://github.com/eclipse-score/reference_integration/pull/558>`__,
    `integration guide <https://github.com/eclipse-score/diagnostics/blob/v0.6.0/docs/module/platform_integration.rst>`__).
- New infrastructure modules: ``score_cpp_policies``, ``score_openssl``,
  ``score_os_images`` and ``score_rules_imagefs``.
- First major releases: Kyron ``v1.0.1``, Persistency ``v1.0.0`` (see
  *Breaking Changes*) and ITF ``v1.0.0``; Docs-as-code moves from ``v8.6.0`` to
  ``v10.0.0``.

Diagnostics for consumer applications
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The v1.0 Diagnostics scope gives a diagnostic client application a prototype
SOVD HTTP entry point to configured classic ECUs. Through the gateway and
classic diagnostic adapter (CDA), the client is intended to discover ECUs, read
and clear their diagnostic trouble codes, read identification data, and start,
observe and stop supported ECU routines. The CDA translates requests to UDS over
DoIP (`platform scope <https://github.com/eclipse-score/score/blob/v0.7.9/docs/features/diagnostics/index.rst>`__).

The platform bundle includes the gateway, CDA and an example client in the
Linux, EB corbos, AutoSD and QNX images. It does not configure or start them:
integrators must provide ECU-specific configuration and databases, networking,
startup and security controls. The showcase uses development credentials and
is not a production security configuration. It checks gateway-to-CDA discovery
without a real ECU; it does not verify vehicle communication or diagnostic
operations (`integration guide <https://github.com/eclipse-score/diagnostics/blob/v0.6.0/docs/module/platform_integration.rst>`__).

S-CORE v1.0 does not provide a supported facility for an S-CORE application to
publish its own faults and data through SOVD. The fault library and fault manager
are outside the v1.0 scope; the UDS data bridge is a prototype, not part of the
v1.0 delivery
(`score#3497 <https://github.com/eclipse-score/score/pull/3497>`__,
`bridge prototype <https://github.com/eclipse-score/diagnostics/blob/v0.6.0/docs/components/uds_data_bridge/index.rst>`__).


S-CORE Platform Run
~~~~~~~~~~~~~~~~~~~

In ``showcases/platform_run`` the Launch Manager starts the platform daemons
(datarouter, platform info service, config daemon) and then the test
applications in sequence and checks their exit codes;
``//platform_integration_tests/platform_run`` analyses the DLT output (Linux
x86_64)
(`#462 <https://github.com/eclipse-score/reference_integration/pull/462>`__,
`#484 <https://github.com/eclipse-score/reference_integration/pull/484>`__).

SBOM for all modules, attached to releases
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The product SBOM also covers Crypto, Config Management, Diagnostics and the
Launch Manager, and ``sbom.spdx.json`` is attached to the GitHub release
(`#551 <https://github.com/eclipse-score/reference_integration/pull/551>`__).

Same build and analysis settings in all modules
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A module is now built and checked the same way in its own repository and in
the integration:

- **Common Bazel configurations:** Baselibs, Logging and Persistency use the
  shared target configurations (``--config=score-linux-x86_64``,
  ``score-qnx-aarch64``, ...) and the same sanitizer configurations
  (``asan``, ``ubsan``, ``lsan``, ``tsan``)
  (`baselibs#892 <https://github.com/eclipse-score/baselibs/pull/892>`__,
  `logging#396 <https://github.com/eclipse-score/logging/pull/396>`__,
  `logging#454 <https://github.com/eclipse-score/logging/pull/454>`__,
  `persistency#774 <https://github.com/eclipse-score/persistency/pull/774>`__).
- **Central warning and static analysis rules:** compiler warnings, clang-tidy,
  Clippy and Miri are configured through the policy modules
  ``score_cpp_policies`` and ``score_rust_policies`` instead of per module;
  the software development plan requires this for all modules
  (`score#3516 <https://github.com/eclipse-score/score/pull/3516>`__,
  `logging#474 <https://github.com/eclipse-score/logging/pull/474>`__).
- **Coverage and coding rules:** C++ coverage is measured with LLVM
  (``llvm-cov``) on the Linux host instead of gcov, and a draft catalogue of
  Rust coding rules is available
  (`score#3137 <https://github.com/eclipse-score/score/pull/3137>`__,
  `score#3262 <https://github.com/eclipse-score/score/pull/3262>`__).
- **Static analysis per module in verification reports:**
  ``reference_integration`` runs CodeQL (MISRA C++) and linters
  (``clang-tidy``, Clippy, Ruff) per module via ``scripts/module_tests.py`` and
  includes the SARIF findings in each module's verification report
  (`#502 <https://github.com/eclipse-score/reference_integration/pull/502>`__,
  `#573 <https://github.com/eclipse-score/reference_integration/pull/573>`__,
  `docs-as-code v10.0.0 <https://github.com/eclipse-score/docs-as-code/releases/tag/v10.0.0>`__).

Showcases and platform integration tests
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

- The showcases are separated from the platform they run on: ``//deploy``
  provides the platform daemons (lifecycle, logging, config management, crypto,
  platform info, diagnostics) as ``//deploy:platform_bundle`` and
  ``//deploy:platform_tar``, every image consumes it, and releases carry
  platform and showcases as separate archives per target, see *Images*
  (`#401 <https://github.com/eclipse-score/reference_integration/pull/401>`__,
  `#445 <https://github.com/eclipse-score/reference_integration/pull/445>`__).
- Platform Version Check showcase: the platform info service
  (``//deploy/platform_info``) reports the ``known_good.json`` timestamp and
  the module versions of the running platform over mw::com;
  ``//platform_integration_tests/platform_info`` checks it
  (`#446 <https://github.com/eclipse-score/reference_integration/pull/446>`__).
- Combined multi-module showcases in ``showcases/combined`` (Lifecycle with
  Communication, Kyron and Time; Kyron with Logging) and
  ``//platform_integration_tests/combined``
  (`#452 <https://github.com/eclipse-score/reference_integration/pull/452>`__).
- Drive replay demo: a replayed highway lap feeds a forward collision warning
  under Launch Manager supervision with recovery, extended with Time, Config
  Management and Crypto; optional visualisation with Lichtblick
  (`#478 <https://github.com/eclipse-score/reference_integration/pull/478>`__,
  `#559 <https://github.com/eclipse-score/reference_integration/pull/559>`__).
- Diagnostics Stack showcase: starts the classic diagnostic adapter with the
  ECU databases of the showcases and the OpenSOVD gateway in front of it, and
  checks with the OpenSOVD client that the gateway forwards discovery to the
  adapter; no ECU or diagnostic operation is tested.
  ``//platform_integration_tests/diagnostics`` runs it
  (`#482 <https://github.com/eclipse-score/reference_integration/pull/482>`__).
- New standalone showcases and platform integration tests for Baselibs,
  Crypto (hashing demo), Lifecycle run-target switching and crash recovery, the
  Config Management daemon, and Logging via DLT and file
  (`#411 <https://github.com/eclipse-score/reference_integration/pull/411>`__,
  `#441 <https://github.com/eclipse-score/reference_integration/pull/441>`__,
  `#484 <https://github.com/eclipse-score/reference_integration/pull/484>`__,
  `#532 <https://github.com/eclipse-score/reference_integration/pull/532>`__,
  `#567 <https://github.com/eclipse-score/reference_integration/pull/567>`__).
- New feature integration test for the Time clocks
  (`#300 <https://github.com/eclipse-score/reference_integration/pull/300>`__).

Platform scope
~~~~~~~~~~~~~~

- The stakeholder requirements are restructured and refined, see *Breaking
  Changes*
  (`score#3524 <https://github.com/eclipse-score/score/pull/3524>`__).
- The v1.0 scope of Diagnostics follows the OpenSOVD MVP (SOVD gateway and
  classic diagnostic adapter). Fault management and other capabilities are
  deferred until at least v2.0.0: 15 feature requirements moved, including
  eight previously planned for v1.0.0 and seven for v1.5.0. The UDS data
  bridge is a prototype, not part of the v1.0 delivery. The Orchestration
  feature requirements are part of v1.0
  (`score#3497 <https://github.com/eclipse-score/score/pull/3497>`__,
  `score#3564 <https://github.com/eclipse-score/score/pull/3564>`__).

Documentation
~~~~~~~~~~~~~

- Modules are grouped into *Functional Modules* and *Process, Methods & Tools*
  (`#505 <https://github.com/eclipse-score/reference_integration/pull/505>`__).
- The Release-wide Progress Overview replaces the Overall Status page
  (`#392 <https://github.com/eclipse-score/reference_integration/pull/392>`__,
  `#538 <https://github.com/eclipse-score/reference_integration/pull/538>`__).
- The dependable element documentation of Communication is published next to
  the main documentation
  (`#432 <https://github.com/eclipse-score/reference_integration/pull/432>`__,
  `#497 <https://github.com/eclipse-score/reference_integration/pull/497>`__).
- The Config Management documentation and the verification reports of Time
  and Kyron are integrated
  (`#535 <https://github.com/eclipse-score/reference_integration/pull/535>`__,
  `#469 <https://github.com/eclipse-score/reference_integration/pull/469>`__,
  `#534 <https://github.com/eclipse-score/reference_integration/pull/534>`__).
- A Verification Overview table summarizes requirement status, test coverage,
  code coverage and work products per feature at the top of the Platform
  Verification Report
  (`#541 <https://github.com/eclipse-score/reference_integration/pull/541>`__,
  `docs-as-code v10.0.0 <https://github.com/eclipse-score/docs-as-code/releases/tag/v10.0.0>`__).

💥 Breaking Changes
--------------------

reference_integration: platform and test targets moved
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The platform daemons are now built in ``//deploy``, and the ITF tests are part
of the platform integration tests. The old targets in ``//images/common/apps``
and ``//feature_integration_tests/itf`` were removed
(`#401 <https://github.com/eclipse-score/reference_integration/pull/401>`__,
`#515 <https://github.com/eclipse-score/reference_integration/pull/515>`__).

Action required: use ``//deploy:platform_tar`` and
``//platform_integration_tests:pit``.

reference_integration: EB corbos image build
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``images/ebclfsa_aarch64/build/build_image.sh`` and the targets
``//images/ebclfsa_aarch64/build:fastdev-image`` and ``:extract-fastdev-image``
were removed; the image is built with ``score_os_images``
(`#323 <https://github.com/eclipse-score/reference_integration/pull/323>`__).

Action required: use ``//images/ebclfsa_aarch64:image`` and ``:run``.

reference_integration: QNX builds need a GitHub token
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``score_bazel_cpp_toolchains`` ``v1.1.0`` downloads QNX SDP 8.0.5 from a
release of ``eclipse-score/qnx_sdp_pkg`` and reads ``GH_TOKEN``; without it
the download fails
(`#481 <https://github.com/eclipse-score/reference_integration/pull/481>`__,
`#514 <https://github.com/eclipse-score/reference_integration/pull/514>`__,
`#526 <https://github.com/eclipse-score/reference_integration/pull/526>`__).

.. note::

   Important for integrators: ``reference_integration`` aligns several modules
   to QNX SDP 8.0.5 with patches (``patches/*/*qnx-sdp-8.0.5*.patch``).

Action required: set ``GH_TOKEN`` to a token with read access to
``eclipse-score/qnx_sdp_pkg`` for QNX builds.

reference_integration: showcase CLI fails on failed examples
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``/showcases/bin/cli`` lists the examples that exited non-zero or were killed
by a signal and exits non-zero; before, exit codes were ignored
(`#511 <https://github.com/eclipse-score/reference_integration/pull/511>`__).

Action required: treat a non-zero exit code of the CLI as a failed showcase run.

Platform: stakeholder requirement IDs refined
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

84 stakeholder requirement IDs were removed or renamed and 80 added, for
example ``stkh_req__functional_req__base_libraries`` became
``stkh_req__common__base_libraries`` and
``stkh_req__dev_experience__logging_support`` became
``stkh_req__logging__support``. Links to an old ID fail the documentation build
(`score#3525 <https://github.com/eclipse-score/score/pull/3525>`__).

.. note::

   Important for integrators: ``reference_integration`` uses platform
   ``v0.8.0`` and relinks the Logging documentation with a patch
   (``patches/logging/010-platform-main-stakeholder-ids.patch``) and its own
   platform integration tests
   (`#557 <https://github.com/eclipse-score/reference_integration/pull/557>`__,
   `#562 <https://github.com/eclipse-score/reference_integration/pull/562>`__).

Action required: link module documentation and tests to the new stakeholder
requirement IDs.

Platform: feature and architecture IDs renamed or moved
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

- ``feat__security_crypto`` became ``feat__crypto``, and
  ``feat_req__sec_crypt__*`` became ``feat_req__crypto__*``
  (`score#3397 <https://github.com/eclipse-score/score/pull/3397>`__).
- ``feat__logging`` and ``feat__tracing`` are unified as
  ``feat__log_and_trace``; the feature requirement IDs are unchanged
  (`score#3420 <https://github.com/eclipse-score/score/pull/3420>`__).
- The Baselibs logical interfaces ``logic_arc_int__baselibs__utils_base64`` and
  ``__utils_scoped_op`` are replaced by finer-grained interfaces
  (`score#3511 <https://github.com/eclipse-score/score/pull/3511>`__).
- The Communication architecture and component needs and
  ``comp__orch_executor`` were removed from the platform repository; the
  Communication and Kyron modules document them
  (`score#3359 <https://github.com/eclipse-score/score/pull/3359>`__,
  `score#3554 <https://github.com/eclipse-score/score/pull/3554>`__).

Action required: update links to the renamed or removed IDs.

Baselibs
~~~~~~~~

- **Stricter JSON parsing:** ``JsonParser`` rejects duplicate object member
  names, numbers outside the RFC 8259 grammar (e.g. ``01``, ``+1``, ``.5``), raw
  control characters in strings, leading/repeated/trailing/lone commas and
  missing array or object entries, nesting deeper than 64 levels, and in
  ``FromFile`` non-regular files and files larger than 64 MiB; error codes are
  more specific (``kIoError``, ``kOutOfRange``, ``kInvalidValue``).
  ``FromJsonAny`` now deserializes JSON ``null`` into an empty
  ``std::optional<T>`` (including ``std::optional<Any>``). This applies to
  every module that reads JSON configuration with Baselibs
  (`baselibs#785 <https://github.com/eclipse-score/baselibs/pull/785>`__,
  `baselibs#827 <https://github.com/eclipse-score/baselibs/pull/827>`__,
  `baselibs#809 <https://github.com/eclipse-score/baselibs/pull/809>`__,
  `baselibs#788 <https://github.com/eclipse-score/baselibs/pull/788>`__,
  `baselibs#854 <https://github.com/eclipse-score/baselibs/pull/854>`__,
  `baselibs#1136 <https://github.com/eclipse-score/baselibs/pull/1136>`__,
  `baselibs#1152 <https://github.com/eclipse-score/baselibs/pull/1152>`__).
- **JSON headers:** the data model headers are public under ``score/json/``;
  ``score/json/internal/model/*`` was removed
  (`baselibs#812 <https://github.com/eclipse-score/baselibs/pull/812>`__,
  `baselibs#902 <https://github.com/eclipse-score/baselibs/pull/902>`__).
- **Removed flags:** ``//score/json:base_library`` and the logging flags
  ``//score/mw/log/detail/flags:KFile_Logging`` and ``:config_KFile_Logging``
  (now in Logging)
  (`baselibs#904 <https://github.com/eclipse-score/baselibs/pull/904>`__,
  `baselibs#861 <https://github.com/eclipse-score/baselibs/pull/861>`__).
- **SHA-1 removed** from ``score/hash``
  (`baselibs#765 <https://github.com/eclipse-score/baselibs/pull/765>`__).
- **Rust log examples moved** to ``examples/integration``
  (`baselibs#836 <https://github.com/eclipse-score/baselibs/pull/836>`__).

Action required: make JSON configuration files valid RFC 8259 without
duplicate keys or trailing commas; include ``score/json/<header>.h``; remove
the deleted flags from configurations; use another hash algorithm than SHA-1.

Communication
~~~~~~~~~~~~~

Communication ``v0.7.0`` removes deprecated public APIs and tightens handler
registration
(`v0.7.0 <https://github.com/eclipse-score/communication/releases/tag/v0.7.0>`__):

- Removed ``InitializeRuntime(argc, argv)`` and
  ``RuntimeConfiguration(argc, argv)``; use the span-based
  ``safecpp::zstring_view`` overloads
  (`communication#1544 <https://github.com/eclipse-score/communication/pull/1544>`__,
  `communication#1392 <https://github.com/eclipse-score/communication/pull/1392>`__).
- Removed the deprecated templated ``InstanceSpecifier::Create`` overload; pass
  a ``std::string`` rvalue to ``Create(std::string&&)``
  (`communication#1538 <https://github.com/eclipse-score/communication/pull/1538>`__).
- Registering a method or field set handler while a service is offered now
  fails with ``ComErrc::kRegisterHandlerNotAllowedWhileOffered``
  (`communication#1620 <https://github.com/eclipse-score/communication/pull/1620>`__,
  `communication#1624 <https://github.com/eclipse-score/communication/pull/1624>`__).

Action required: migrate ``InitializeRuntime``/``RuntimeConfiguration`` callers
to ``safecpp::zstring_view`` spans, pass ``std::string&&`` to
``InstanceSpecifier::Create``, and stop service offers before registering
method or field handlers.

Persistency
~~~~~~~~~~~

Persistency ``v1.0.0`` removes the deprecated API
(`persistency#812 <https://github.com/eclipse-score/persistency/pull/812>`__):

- C++ snake_case forwarders (e.g. ``build()``, ``set_value()``), the
  non-prefixed enumerators (use ``kXxx``), the namespace alias
  ``score::mw::per::kvs`` (use ``score::kvs``) and the ``.hpp`` headers.
- The Bazel aliases ``//:kvs_cpp`` and ``//score/kvs:kvs_cpp`` (use
  ``//score/kvs``), the test suite ``//score/kvs/tests/test_cases:cit`` (use
  ``//:cit_tests``) and the configurations ``per-*`` (use ``score-<os>-<arch>``).

Further changes in the range:

- ``KvsBuilder::Build()`` returns ``Result<std::shared_ptr<Kvs>>``; one ``Kvs``
  is shared per instance ID
  (`persistency#538 <https://github.com/eclipse-score/persistency/pull/538>`__).
- KVS operations wait for the mutex instead of failing;
  ``ErrorCode::kMutexLockFailed`` was removed
  (`persistency#633 <https://github.com/eclipse-score/persistency/pull/633>`__).
- New value types ``u8``, ``u16``, ``i8``, ``i16``, ``f32``; the numeric values
  of ``KvsValue::Type`` changed
  (`persistency#660 <https://github.com/eclipse-score/persistency/pull/660>`__).

.. note::

   Important for integrators: ``reference_integration`` adapted its feature
   integration tests and the drive replay showcase, and runs ``//:cit_tests``
   (`#508 <https://github.com/eclipse-score/reference_integration/pull/508>`__,
   `#552 <https://github.com/eclipse-score/reference_integration/pull/552>`__).

Action required: migrate to the PascalCase API in ``score::kvs`` and to
``//score/kvs``, and hold the ``std::shared_ptr<Kvs>`` returned by ``Build()``.

Lifecycle
~~~~~~~~~

- **Launch Manager configuration schema 3:** ``schema_version`` must be ``3``.
  ``deployment_config.activation_attempts`` (total attempts including the
  first) replaces ``activation_retry_attempts``,
  ``deployment_config.ready_recovery_action`` was removed, and the recovery
  action ``restart`` takes no options (``"restart": {}``). Component and run
  target names may contain only letters, digits, ``_`` and ``-``
  (`v0.10.1 <https://github.com/eclipse-score/lifecycle/releases/tag/v0.10.1>`__,
  `v0.12.0 <https://github.com/eclipse-score/lifecycle/releases/tag/v0.12.0>`__).
- **Health Monitor C++ API:** namespace ``score::mw::health`` became
  ``score::health_monitor``
  (`lifecycle#1117 <https://github.com/eclipse-score/lifecycle/pull/1117>`__).
- **Run target activation:** ``ILmControl::activate_run_target()`` takes an
  ``ActivationType`` (``Queued`` or ``Forced``); the ``bool`` overload is
  deprecated
  (`v0.12.0 <https://github.com/eclipse-score/lifecycle/releases/tag/v0.12.0>`__).
- **Watchdog:** the legacy ``/dev/watchdog`` implementation was removed; a
  custom one is set with ``--@score_lifecycle//config:watchdog_impl``
  (`lifecycle#1133 <https://github.com/eclipse-score/lifecycle/pull/1133>`__,
  `lifecycle#1134 <https://github.com/eclipse-score/lifecycle/pull/1134>`__).

.. note::

   Important for integrators: ``reference_integration`` migrated all showcase
   Launch Manager configurations to schema 3 and the drive replay showcase to
   the new APIs
   (`#517 <https://github.com/eclipse-score/reference_integration/pull/517>`__,
   `#552 <https://github.com/eclipse-score/reference_integration/pull/552>`__,
   `#553 <https://github.com/eclipse-score/reference_integration/pull/553>`__).

Action required: migrate Launch Manager configurations to schema 3 (old
``activation_retry_attempts`` + 1 = ``activation_attempts``), use
``score::health_monitor`` and, if needed, provide a watchdog implementation.

Logging
~~~~~~~

The datarouter client API was split: the Unix domain socket helpers moved to
namespace ``score::platform::unix_domain``, ``:libdrconfighdrs`` was renamed to
``:data_router_cfg`` (deprecated alias kept), and ``:libstructdatasource`` was
removed
(`logging#439 <https://github.com/eclipse-score/logging/pull/439>`__).

Action required: datarouter clients use the new namespace and targets.

Docs-as-code
~~~~~~~~~~~~

Docs-as-code ``v10.0.0`` makes ``:maturity:`` mandatory on ``mod`` needs
(``experimental``, ``preview``, or ``release``) and changes ``plat_saf_dfa`` to
link to ``feat`` instead of ``feat_arc_sta``
(`v10.0.0 <https://github.com/eclipse-score/docs-as-code/releases/tag/v10.0.0>`__).

Action required: declare ``:maturity:`` on every module's ``mod`` need and
update ``plat_saf_dfa`` links to target ``feat``.

🎯 Reference Integration scope
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

- **Version:** ``v1.0.0``
- **Source / tag:** `Reference integration <https://github.com/eclipse-score/reference_integration/tree/v1.0.0>`__
- **Release notes:** `Reference integration release notes <https://github.com/eclipse-score/reference_integration/releases/tag/v1.0.0>`__
- **Platform Verification Report:** :need:`doc__platform_verification_report_latest`

The *Release notes* column of the module tables links every release of a module
since v0.10.0, oldest first; modules unchanged since v0.10.0 show their current
release.


🧩 Integrated Software Modules
-------------------------------

.. list-table::
   :header-rows: 1
   :widths: 25 15 25 35

   * - Name
     - Version
     - Release notes
     - Module verification report
   * - `Platform <https://github.com/eclipse-score/score/tree/v0.8.0>`__
     - ``v0.8.0``
     - `v0.7.5 <https://github.com/eclipse-score/score/releases/tag/v0.7.5>`__ · `v0.7.6 <https://github.com/eclipse-score/score/releases/tag/v0.7.6>`__ · `v0.7.7 <https://github.com/eclipse-score/score/releases/tag/v0.7.7>`__ · `v0.7.8 <https://github.com/eclipse-score/score/releases/tag/v0.7.8>`__ · `v0.7.9 <https://github.com/eclipse-score/score/releases/tag/v0.7.9>`__ · `v0.8.0 <https://github.com/eclipse-score/score/releases/tag/v0.8.0>`__
     - ---
   * - `Baselibs <https://github.com/eclipse-score/baselibs/tree/v0.3.0>`__
     - ``v0.3.0``
     - `v0.2.18 <https://github.com/eclipse-score/baselibs/releases/tag/v0.2.18>`__ · `v0.2.19 <https://github.com/eclipse-score/baselibs/releases/tag/v0.2.19>`__ · `v0.2.20 <https://github.com/eclipse-score/baselibs/releases/tag/v0.2.20>`__ · `v0.2.21 <https://github.com/eclipse-score/baselibs/releases/tag/v0.2.21>`__ · `v0.2.22 <https://github.com/eclipse-score/baselibs/releases/tag/v0.2.22>`__ · `v0.3.0 <https://github.com/eclipse-score/baselibs/releases/tag/v0.3.0>`__
     - :doc:`Verification report </modules/functional_modules/score_baselibs/verification_report/module_verification_report>`
   * - `Communication <https://github.com/eclipse-score/communication/tree/v0.7.0>`__
     - ``v0.7.0``
     - `v0.7.0 <https://github.com/eclipse-score/communication/releases/tag/v0.7.0>`__
     - Dependable elements:

       * `LoLa (mw::com) <https://eclipse-score.github.io/communication/v0.7.0/docs/sphinx/mw_com_index/index.html>`__
       * `Message Passing <https://eclipse-score.github.io/communication/v0.7.0/docs/sphinx/dependable_element_message_passing_index/index.html>`__
       * `Shared Memory <https://eclipse-score.github.io/communication/v0.7.0/docs/sphinx/dependable_element_memory_shared_index/index.html>`__
   * - `Persistency <https://github.com/eclipse-score/persistency/tree/v1.0.0>`__
     - ``v1.0.0``
     - `v0.4.1 <https://github.com/eclipse-score/persistency/releases/tag/v0.4.1>`__ · `v0.5.0 <https://github.com/eclipse-score/persistency/releases/tag/v0.5.0>`__ · `v0.6.0 <https://github.com/eclipse-score/persistency/releases/tag/v0.6.0>`__ · `v1.0.0 <https://github.com/eclipse-score/persistency/releases/tag/v1.0.0>`__
     - :doc:`Verification report </modules/functional_modules/score_persistency/verification_report/module_verification_report>`
   * - `Kyron <https://github.com/eclipse-score/kyron/tree/v1.0.1>`__
     - ``v1.0.1``
     - `v0.2.0 <https://github.com/eclipse-score/kyron/releases/tag/v0.2.0>`__ · `v0.2.1 <https://github.com/eclipse-score/kyron/releases/tag/v0.2.1>`__ · `v1.0.0 <https://github.com/eclipse-score/kyron/releases/tag/v1.0.0>`__ · `v1.0.1 <https://github.com/eclipse-score/kyron/releases/tag/v1.0.1>`__
     - :doc:`Verification report </modules/functional_modules/score_kyron/verification_report/module_verification_report>`
   * - `Lifecycle <https://github.com/eclipse-score/lifecycle/tree/v0.12.1>`__
     - ``v0.12.1``
     - `v0.10.1 <https://github.com/eclipse-score/lifecycle/releases/tag/v0.10.1>`__ · `v0.11.0 <https://github.com/eclipse-score/lifecycle/releases/tag/v0.11.0>`__ · `v0.12.0 <https://github.com/eclipse-score/lifecycle/releases/tag/v0.12.0>`__ · `v0.12.1 <https://github.com/eclipse-score/lifecycle/releases/tag/v0.12.1>`__
     - :doc:`Verification report </modules/functional_modules/score_lifecycle/verification_report/module_verification_report>`
   * - `Logging <https://github.com/eclipse-score/logging/tree/v0.2.10>`__
     - ``v0.2.10``
     - `v0.2.7 <https://github.com/eclipse-score/logging/releases/tag/v0.2.7>`__ · `v0.2.8 <https://github.com/eclipse-score/logging/releases/tag/v0.2.8>`__ · `v0.2.9 <https://github.com/eclipse-score/logging/releases/tag/v0.2.9>`__ · `v0.2.10 <https://github.com/eclipse-score/logging/releases/tag/v0.2.10>`__
     - :doc:`Verification report </modules/functional_modules/score_logging/verification_report/module_verification_report>`
   * - `Time <https://github.com/eclipse-score/time/tree/v0.5.1>`__
     - ``v0.5.1``
     - `v0.3.2 <https://github.com/eclipse-score/time/releases/tag/v0.3.2>`__ · `v0.3.3 <https://github.com/eclipse-score/time/releases/tag/v0.3.3>`__ · `v0.4.0 <https://github.com/eclipse-score/time/releases/tag/v0.4.0>`__ · `v0.5.0 <https://github.com/eclipse-score/time/releases/tag/v0.5.0>`__ · `v0.5.1 <https://github.com/eclipse-score/time/releases/tag/v0.5.1>`__
     - :doc:`Verification report </modules/functional_modules/score_time/verification_report/module_verification_report>`
   * - `Crypto <https://github.com/eclipse-score/crypto/tree/v0.1.0>`__
     - ``v0.1.0``
     - `v0.1.0 <https://github.com/eclipse-score/crypto/releases/tag/v0.1.0>`__
     - :doc:`Verification report </modules/functional_modules/score_crypto/docs/verification_report/module_verification_report>`
   * - `Configuration Management <https://github.com/eclipse-score/config_management/tree/v0.3.7>`__
     - ``v0.3.7``
     - `v0.3.2 <https://github.com/eclipse-score/config_management/releases/tag/v0.3.2>`__ · `v0.3.4 <https://github.com/eclipse-score/config_management/releases/tag/v0.3.4>`__ · `v0.3.5 <https://github.com/eclipse-score/config_management/releases/tag/v0.3.5>`__ · `v0.3.6 <https://github.com/eclipse-score/config_management/releases/tag/v0.3.6>`__ · `v0.3.7 <https://github.com/eclipse-score/config_management/releases/tag/v0.3.7>`__
     - ---
   * - `Diagnostics <https://github.com/eclipse-score/diagnostics/tree/v0.6.0>`__
     - ``v0.6.0``
     - `v0.6.0 <https://github.com/eclipse-score/diagnostics/releases/tag/v0.6.0>`__
     - ---

🔧 Associated Infrastructure Modules
-------------------------------------

.. list-table::
   :header-rows: 1
   :widths: 30 25 45

   * - Name
     - Version
     - Release notes
   * - `Crates <https://github.com/eclipse-score/score-crates/tree/v0.0.16>`__
     - ``v0.0.16``
     - `v0.0.12 <https://github.com/eclipse-score/score-crates/releases/tag/v0.0.12>`__ · `v0.0.13 <https://github.com/eclipse-score/score-crates/releases/tag/v0.0.13>`__ · `v0.0.14 <https://github.com/eclipse-score/score-crates/releases/tag/v0.0.14>`__ · `v0.0.15 <https://github.com/eclipse-score/score-crates/releases/tag/v0.0.15>`__ · `v0.0.16 <https://github.com/eclipse-score/score-crates/releases/tag/v0.0.16>`__
   * - `Openssl <https://github.com/eclipse-score/openssl/tree/v0.2.3>`__
     - ``v0.2.3``
     - `v0.2.3 <https://github.com/eclipse-score/openssl/releases/tag/v0.2.3>`__
   * - `ITF (Integration Testing Framework) <https://github.com/eclipse-score/itf/tree/v1.0.0>`__
     - ``v1.0.0``
     - `v0.7.0 <https://github.com/eclipse-score/itf/releases/tag/v0.7.0>`__ · `v1.0.0 <https://github.com/eclipse-score/itf/releases/tag/v1.0.0>`__
   * - `Devcontainer <https://github.com/eclipse-score/devcontainer/tree/v1.15.0>`__
     - ``v1.15.0``
     - `v1.12.0 <https://github.com/eclipse-score/devcontainer/releases/tag/v1.12.0>`__ · `v1.13.0 <https://github.com/eclipse-score/devcontainer/releases/tag/v1.13.0>`__ · `v1.14.0 <https://github.com/eclipse-score/devcontainer/releases/tag/v1.14.0>`__ · `v1.15.0 <https://github.com/eclipse-score/devcontainer/releases/tag/v1.15.0>`__
   * - `Tools <https://github.com/eclipse-score/tools/tree/968417472bdb65dc38a47b2c012dbd5de14f0a81>`__
     - ``9684174 (unreleased)``
     - `v0.0.5 <https://github.com/eclipse-score/tools/releases/tag/v0.0.5>`__
   * - `Cpp Policies <https://github.com/eclipse-score/score_cpp_policies/tree/2d5f0600a654f62a7091696ef237706f6a3a6ede>`__
     - ``2d5f060 (unreleased)``
     - ---
   * - `Tooling <https://github.com/eclipse-score/tooling/tree/v3.2.1>`__
     - ``v3.2.1``
     - `v3.0.2 <https://github.com/eclipse-score/tooling/releases/tag/v3.0.2>`__ · `v3.1.0 <https://github.com/eclipse-score/tooling/releases/tag/v3.1.0>`__ · `v3.2.0 <https://github.com/eclipse-score/tooling/releases/tag/v3.2.0>`__ · `v3.2.1 <https://github.com/eclipse-score/tooling/releases/tag/v3.2.1>`__
   * - `Os Images <https://github.com/eclipse-score/os_images/tree/v0.0.6>`__
     - ``v0.0.6``
     - `v0.0.6 <https://github.com/eclipse-score/os_images/releases/tag/v0.0.6>`__
   * - `Rules Imagefs <https://github.com/eclipse-score/rules_imagefs/tree/v0.2.1>`__
     - ``v0.2.1``
     - `v0.2.1 <https://github.com/eclipse-score/rules_imagefs/releases/tag/v0.2.1>`__
   * - `Bazel Platforms <https://github.com/eclipse-score/bazel_platforms/tree/v1.3.0>`__
     - ``v1.3.0``
     - `v1.2.0 <https://github.com/eclipse-score/bazel_platforms/releases/tag/v1.2.0>`__ · `v1.3.0 <https://github.com/eclipse-score/bazel_platforms/releases/tag/v1.3.0>`__
   * - `Test Scenarios <https://github.com/eclipse-score/testing_tools/tree/v0.5.0>`__
     - ``v0.5.0``
     - `v0.5.0 <https://github.com/eclipse-score/testing_tools/releases/tag/v0.5.0>`__
   * - `Docs-as-code <https://github.com/eclipse-score/docs-as-code/tree/v10.0.0>`__
     - ``v10.0.0``
     - `v8.7.0 <https://github.com/eclipse-score/docs-as-code/releases/tag/v8.7.0>`__ · `v9.0.0 <https://github.com/eclipse-score/docs-as-code/releases/tag/v9.0.0>`__ · `v9.1.0 <https://github.com/eclipse-score/docs-as-code/releases/tag/v9.1.0>`__ · `v9.1.1 <https://github.com/eclipse-score/docs-as-code/releases/tag/v9.1.1>`__ · `v9.2.0 <https://github.com/eclipse-score/docs-as-code/releases/tag/v9.2.0>`__ · `v10.0.0 <https://github.com/eclipse-score/docs-as-code/releases/tag/v10.0.0>`__
   * - `Process description <https://github.com/eclipse-score/process_description/tree/v2.3.1>`__
     - ``v2.3.1``
     - `v2.2.3 <https://github.com/eclipse-score/process_description/releases/tag/v2.2.3>`__ · `v2.2.4 <https://github.com/eclipse-score/process_description/releases/tag/v2.2.4>`__ · `v2.2.5 <https://github.com/eclipse-score/process_description/releases/tag/v2.2.5>`__ · `v2.3.0 <https://github.com/eclipse-score/process_description/releases/tag/v2.3.0>`__ · `v2.3.1 <https://github.com/eclipse-score/process_description/releases/tag/v2.3.1>`__
   * - `Bazel CPP Toolchain <https://github.com/eclipse-score/bazel_cpp_toolchains/tree/v1.1.0>`__
     - ``v1.1.0``
     - `v1.0.4 <https://github.com/eclipse-score/bazel_cpp_toolchains/releases/tag/v1.0.4>`__ · `v1.0.5 <https://github.com/eclipse-score/bazel_cpp_toolchains/releases/tag/v1.0.5>`__ · `v1.0.5-rc1 <https://github.com/eclipse-score/bazel_cpp_toolchains/releases/tag/v1.0.5-rc1>`__ · `v1.0.6 <https://github.com/eclipse-score/bazel_cpp_toolchains/releases/tag/v1.0.6>`__ · `v1.0.6-rc1 <https://github.com/eclipse-score/bazel_cpp_toolchains/releases/tag/v1.0.6-rc1>`__ · `v1.0.6-rc2 <https://github.com/eclipse-score/bazel_cpp_toolchains/releases/tag/v1.0.6-rc2>`__ · `v1.1.0 <https://github.com/eclipse-score/bazel_cpp_toolchains/releases/tag/v1.1.0>`__

💿 Images
----------

.. list-table::
   :header-rows: 1
   :widths: 20 35 45

   * - Platform
     - Artifacts
     - Comment
   * - Linux x86_64
     - | `score-platform-linux-x86_64.tar.gz <https://github.com/eclipse-score/reference_integration/releases/download/v1.0.0/score-platform-linux-x86_64.tar.gz>`__
       | `score-showcases-linux-x86_64.tar.gz <https://github.com/eclipse-score/reference_integration/releases/download/v1.0.0/score-showcases-linux-x86_64.tar.gz>`__
     - Two archives: the S-CORE platform components and the showcases. Unpack both into ``/`` and run ``/showcases/bin/cli --examples all``; CI runs them on stock Ubuntu 24.04 and Debian 12. How-to: `Install and run <https://github.com/eclipse-score/reference_integration/blob/v1.0.0/deploy/README.md#release-downloads-layer-2-and-layer-3-separately>`__.
   * - Linux aarch64
     - | `score-platform-linux-aarch64.tar.gz <https://github.com/eclipse-score/reference_integration/releases/download/v1.0.0/score-platform-linux-aarch64.tar.gz>`__
       | `score-showcases-linux-aarch64.tar.gz <https://github.com/eclipse-score/reference_integration/releases/download/v1.0.0/score-showcases-linux-aarch64.tar.gz>`__
     - Two archives: the S-CORE platform components and the showcases. Unpack both into ``/`` and run ``/showcases/bin/cli --examples all``; CI runs them on stock Ubuntu 24.04 and Debian 12. Also for Raspberry Pi OS (64-bit). How-tos: `Install and run <https://github.com/eclipse-score/reference_integration/blob/v1.0.0/deploy/README.md#release-downloads-layer-2-and-layer-3-separately>`__, `Raspberry Pi <https://github.com/eclipse-score/reference_integration/blob/v1.0.0/deploy/README.md#linux-aarch64-eg-raspberry-pi-4>`__.
   * - QNX 8.0 x86_64
     - | `Build how-to <https://github.com/eclipse-score/reference_integration/blob/v1.0.0/README.md#build-and-deploy-showcases-on-raspberry-pi-qnx-aarch64>`__
     - Not published: the image is built with the licensed QNX SDP 8.0. Same steps as for aarch64 with ``--config=qnx-x86_64`` and ``//images/qnx_x86_64``; QEMU needs bridge networking. How-tos: `Run in QEMU <https://github.com/eclipse-score/reference_integration/blob/v1.0.0/README.md#run-in-qemu-development-and-testing>`__, `QEMU networking <https://github.com/eclipse-score/reference_integration/blob/v1.0.0/runners/qemu_x86_64/README.md>`__.
   * - QNX 8.0 aarch64
     - | `Build how-to <https://github.com/eclipse-score/reference_integration/blob/v1.0.0/README.md#build-and-deploy-showcases-on-raspberry-pi-qnx-aarch64>`__
     - Not published: the image is built with the licensed QNX SDP 8.0. Runs in QEMU (user-mode networking, SSH on port 2222) or on a Raspberry Pi 4/5. How-tos: `Run in QEMU <https://github.com/eclipse-score/reference_integration/blob/v1.0.0/README.md#run-in-qemu-development-and-testing>`__, `Raspberry Pi <https://github.com/eclipse-score/reference_integration/blob/v1.0.0/README.md#flash-qnx-on-raspberry-pi>`__.
   * - Red Hat AutoSD x86_64 (Experimental)
     - | `eclipse-autosd-bootc-qemu-x86_64.qcow2.xz <https://github.com/eclipse-score/reference_integration/releases/download/v1.0.0/eclipse-autosd-bootc-qemu-x86_64.qcow2.xz>`__
       | `score-platform-autosd-x86_64.tar.gz <https://github.com/eclipse-score/reference_integration/releases/download/v1.0.0/score-platform-autosd-x86_64.tar.gz>`__
       | `score-showcases-autosd-x86_64.tar.gz <https://github.com/eclipse-score/reference_integration/releases/download/v1.0.0/score-showcases-autosd-x86_64.tar.gz>`__
     - QEMU image (qcow2) with the showcases, and the platform and showcases archives built for AutoSD. How-to: `Operating system integrations <https://github.com/eclipse-score/reference_integration/blob/v1.0.0/README.md#operating-system-integrations>`__.
   * - EB corbos Linux aarch64 (Experimental)
     - | `score-platform-eb-aarch64.tar.gz <https://github.com/eclipse-score/reference_integration/releases/download/v1.0.0/score-platform-eb-aarch64.tar.gz>`__
       | `score-showcases-eb-aarch64.tar.gz <https://github.com/eclipse-score/reference_integration/releases/download/v1.0.0/score-showcases-eb-aarch64.tar.gz>`__
     - Platform and showcases archives built for Elektrobit corbos Linux for Safety Applications. How-to: `Build and run <https://github.com/eclipse-score/reference_integration/blob/v1.0.0/images/ebclfsa_aarch64/README.md>`__.

🐞 Known Issues/Vulnerabilities and Bug Fixes
----------------------------------------------

- See the release notes of the individual modules.
- Safety Package(s) not completed for modules and platform. To qualify the S-CORE platform these gaps must be filled.

🚀 Upgrade Instructions
------------------------

- Increase to the newest Bazel registry versions: https://eclipse-score.github.io/bazel_registry_ui
- Modules shown as *(unreleased)* are pinned to a commit and have no registry version; use the commit from ``known_good.json``.
- The module versions of this release are listed in `known_good.json <https://github.com/eclipse-score/reference_integration/blob/v1.0.0/known_good.json>`__.


📧 Contact Information
-----------------------

For any questions or support, please contact the *Project leads* or raise an issue/discussion.
https://projects.eclipse.org/projects/automotive.score

