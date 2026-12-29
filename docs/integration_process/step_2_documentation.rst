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

Step 2 — Join the documentation and process-compliance checks
=============================================================

.. admonition:: What it unlocks
   :class: tip

   **Docs & process checks** — Your module's documentation appears in the
   single, combined docs site that is built and published for the whole
   integration — and, just as importantly, your module's **requirements,
   architecture and other process artifacts are validated against the S-CORE
   process** as part of the same build. This is usually the first thing you
   *extend the integration with* after the module is in the graph.

Building the docs is not only about rendering pages. The integration uses the
docs-as-code toolchain (`score_docs_as_code
<https://github.com/eclipse-score/docs-as-code>`_, pulled in via
``score_sphinx_bundle`` in `docs/conf.py <https://github.com/eclipse-score/reference_integration/blob/main/docs/conf.py>`_), which runs the
**S-CORE metamodel checks** on every ``needs`` object: requirements,
architecture elements, safety artifacts and their links must conform to the
process model defined in `score_process
<https://github.com/eclipse-score/process_description>`_. If your module's
requirements/architecture are malformed, unlinked or violate the metamodel, the
docs build (and therefore CI) fails — so wiring your module in here is what gets
its process artifacts continuously checked, not just published.

The integration builds one Sphinx site that merges the docs of every integrated
module, and it does so straight from ``known_good.json``: **a software module
(``modules.target_sw``) has its documentation in the site by default**. There is
nothing to add to the top-level ``BUILD`` file. Tooling modules opt in instead;
see :ref:`below <docs_tooling_opt_in>`.

What happens under the hood: a module that calls docs-as-code's ``docs()`` macro
automatically exposes a public ``//:docs_bundle`` target.
``scripts/known_good/update_module_from_known_good.py`` turns every mounted
module in ``known_good.json`` into one mount entry in
`bazel_common/docs_bundles.bzl <https://github.com/eclipse-score/reference_integration/blob/main/bazel_common/docs_bundles.bzl>`_,
which the ``docs(bundles = DOCS_BUNDLES, ...)`` call in the top-level `BUILD
<https://github.com/eclipse-score/reference_integration/blob/main/BUILD>`_ file
consumes. **Which of the two site sections your module lands in follows from the
group it sits in** — no extra declaration, and no toctree to edit: the section
pages (``docs/modules/functional_modules/index.rst`` and
``docs/modules/process_methods_tools/index.rst``) carry empty toctrees that the
mounts fill at build time.

.. list-table::
   :header-rows: 1
   :widths: 26 26 48

   * - Group in ``known_good.json``
     - Mounted under
     - Your module belongs here if it is…
   * - ``modules.target_sw``
     - ``modules/functional_modules/<module_name>``
     - an S-CORE **software module** that ships in the integration
       (communication, persistency, logging, kyron, baselibs, …). This is the
       common case.
   * - ``modules.tooling``
     - ``modules/process_methods_tools/<module_name>``
     - a **tooling / process** repo (process_description, docs-as-code, …)
       rather than a shipped software module. Mounted only with
       ``"docs": {"enabled": true}``.

A module can be listed in the other section with an explicit ``docs.mount_at``
in ``known_good.json``; ``score_platform`` uses this to appear under the
functional modules.

So for a normal module you do nothing beyond adding it to ``known_good.json``
and re-running the generator:

.. code-block:: bash

   scripts/known_good/update_module_from_known_good.py --known known_good.json \
       --output-dir-modules bazel_common

Commit the regenerated files together with your ``known_good.json`` change —
the :ref:`ci_checks` regenerate them and fail if they drift.

Opting a module out
~~~~~~~~~~~~~~~~~~~

Some software modules expose no ``//:docs_bundle``: they do not call ``docs()``
at all, or their root package cannot be loaded from the integration's dependency
graph. Mounting those would fail the docs build on a missing target, so they opt
out explicitly with ``"docs": {"enabled": false}``:

.. code-block:: json

   "score_my_module": {
       "repo": "https://github.com/eclipse-score/my_module.git",
       "docs": {"enabled": false},
       "version": "1.2.0"
   }

For a software module, treat ``"enabled": false`` as a gap to close, not a normal
state — the point of the default is that documentation and its process checks
are opt-out, not opt-in.

.. _docs_tooling_opt_in:

Opting a tooling module in
~~~~~~~~~~~~~~~~~~~~~~~~~~

Most tooling repos (toolchains, crates, container images, …) have no
documentation to mount, so a ``modules.tooling`` entry is not mounted unless it
sets ``"docs": {"enabled": true}``. Opt in for a tooling repo
that exposes a ``//:docs_bundle``, such as docs-as-code or process_description:

.. code-block:: json

   "score_process_description": {
       "repo": "https://github.com/eclipse-score/process_description.git",
       "docs": {"enabled": true},
       "version": "2.3.1"
   }

``docs`` is always an object; each of its keys is optional:

``enabled``
   Whether the module's documentation is mounted. Defaults to ``true`` for
   ``modules.target_sw`` and ``false`` for ``modules.tooling``.

``bundle``
   The bundle label. Defaults to ``@<module_name>//:docs_bundle``.

``mount_at``
   The site path to mount at. Defaults to the group's section plus the module
   name; ``score_platform`` uses it to appear under the functional modules.

``bundle`` and ``mount_at`` are passed through to the ``docs()`` macro, and are
an error on docs that are not mounted. There is no ``true``/``false``/``null``
shorthand: ``null`` cannot be told apart from a missing key by most readers.

Build the full docs locally to verify your module shows up — or use the
live-preview server which rebuilds on every change:

.. code-block:: bash

   # one-shot full build incl. all modules
   bazel run //:docs

   # live preview in the browser (auto-rebuild)
   bazel run //:live_preview

The docs are built by the ``docs`` job of the unified CI pipeline and published by
``docs_publish.yml`` (see :ref:`ci_checks`). On pull requests the ``docs_check`` workflow additionally
builds them with the shared ``docs.yml`` workflow of
`cicd-workflows <https://github.com/eclipse-score/cicd-workflows>`_, so warnings
and errors show up without waiting for the tests.

.. note::

   **Planned refactoring.** The published documentation is still built in the
   unified CI pipeline
   (`unified_workflow.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/unified_workflow.yml>`_),
   after the tests whose results it renders. Only the fast check uses the shared
   workflow. Building and publishing should move to the shared workflow as well.
