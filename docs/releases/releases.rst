..
   # *******************************************************************************
   # Copyright (c) 2025 Contributors to the Eclipse Foundation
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

Releases
============

Versioning
----------

S-CORE distinguishes between the versions of the individual modules and the
version of the platform as a whole. The following rules were agreed in the
Technical Lead Circle (TLC), see the
`TLC meeting minutes of 2026-11-23 <https://github.com/orgs/eclipse-score/discussions/434#discussioncomment-19676235>`_.

Modules
^^^^^^^

Modules are versioned according to `Semantic Versioning <https://semver.org/>`_:

* **MAJOR** is increased for breaking changes,
* **MINOR** for backwards-compatible, additive changes,
* **PATCH** for backwards-compatible bug fixes.

From S-CORE v1.0 on, SemVer applies strictly. A module may still release
``0.x.y`` versions as long as its quality does not yet justify a stable
release; with the first ``1.x.y`` release, the module has to follow the SemVer
concept strictly.

Platform (S-CORE releases)
^^^^^^^^^^^^^^^^^^^^^^^^^^

The platform, i.e. the S-CORE releases built in reference_integration, does
**not** use SemVer. It uses two-part versions: ``1.0``, ``1.1``, ``1.2``, …

* For now there are no compatibility guarantees between platform versions;
  breaking API changes are allowed with every release.
* Further ideas, such as a stable release every six months, will be discussed
  later, once a stable platform exists.

Release Notes
-------------

.. toctree::
   :titlesonly:

   Release-wide Progress Overview <progress_overview>

.. toctree::
   :titlesonly:

   release_note_score_v0_5_alpha
   release_note_score_v0_5_beta
   release_note_score_v0_6
   release_note_score_v0_7
   release_note_score_v0_8
   release_note_score_v0_9
   release_note_score_v0_10
   release_note_score_v1_0
