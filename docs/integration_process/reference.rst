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

Reference
=========

This section is a catalogue of *what already exists* in the integration — the
CI checks that run on every change and the consolidated reports — together with
the touch-point a new module has in each. Use it to understand where your module
shows up once it is wired in via the steps above. The supported target platforms
and their images are listed in :ref:`supported_platforms` (Step 4).

.. _ci_checks:

CI checks
---------

The pipelines live under `.github/workflows <https://github.com/eclipse-score/reference_integration/tree/main/.github/workflows>`_. They
build or test explicit aggregate targets (``//images/<platform>:image``,
``//platform_integration_tests:pit``, ...) or run scripts over all modules in
``known_good.json``, so most of them pick up your module without changes; the
table says what each check verifies and whether you typically need to touch
anything.

**Gating** marks the checks that run in the merge queue
(``merge_group``) and must therefore be green before a pull request can be
merged. The remaining checks are informational, run only on ``push``/schedule,
or gate a different event (release approvals). The definitive list of *required*
status checks is configured in the repository's GitHub branch-protection /
merge-queue settings; the column below reflects merge-queue participation
declared in the workflows.

.. list-table::
   :header-rows: 1
   :widths: 30 36 12 22

   * - Check (workflow)
     - What it verifies
     - Gating
     - Your action
   * - `build_and_test_qnx.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/build_and_test_qnx.yml>`_
     - Builds the QNX x86_64 IFS and runs the platform integration tests on QEMU;
       builds the QNX aarch64 IFS. Called by the unified pipeline; runs on its own only
       for pull requests from forks and Dependabot (``pull_request_target``), which get
       no QNX secrets in the pipeline.
     - via the pipeline
     - none (graph-wide)
   * - `build_and_test_autosd.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/build_and_test_autosd.yml>`_
     - Builds the AutoSD bootc OCI images (``//images/autosd:bootc_qemu``,
       x86_64 and aarch64), switches an eclipse-autosd QEMU image to them with
       ``bootc switch`` and runs the showcases in it. On ``release`` events it
       also packages the AutoSD release archives. Called by the unified pipeline; runs
       on its own only for releases.
     - via the pipeline
     - none (graph-wide)
   * - `build_and_test_ebclfsa.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/build_and_test_ebclfsa.yml>`_
     - Builds the EBcLfSA image and runs the high-integrity safety tests. Called by the
       unified pipeline; runs on its own only for releases.
     - via the pipeline
     - none (graph-wide)
   * - `pr_description.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/pr_description.yml>`_
     - Checks the pull request title (Conventional Commits) and description.
     - **yes**
     - fix title or description
   * - `codeql-multiple-repo-scan.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/codeql-multiple-repo-scan.yml>`_
     - *Legacy:* multi-repository CodeQL MISRA C++ scan without a build across
       all repositories pinned in ``known_good.json``; superseded by the
       per-module CodeQL jobs of ``module_tests.yml``.
     - **yes**
     - none
   * - `test_and_docs.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/test_and_docs.yml>`_
     - Calls ``module_tests.yml`` (module unit tests and coverage), runs the
       feature, Linux platform and module integration tests, builds the docs
       and reports and publishes them to Pages.
     - **yes**
     - ``metadata`` in Step 1, docs in Step 2, reports in Step 7
   * - `module_tests.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/module_tests.yml>`_
     - One job per ``target_sw`` module: its own unit tests (and coverage)
       against the integration's dependency set (Step 3), plus the CodeQL and
       lint jobs of the modules listed in ``metadata.static_analysis`` (Step 8).
     - via ``test_and_docs.yml``
     - set ``metadata.test_args`` and ``metadata.static_analysis``
   * - `check_release_approvals.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/check_release_approvals.yml>`_
     - Enforces required approvals on PRs targeting ``releases/*`` branches.
     - release branches only
     - none
   * - `build_and_test_linux.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/build_and_test_linux.yml>`_
     - Builds the Linux x86_64 image and product SBOM and runs the unit tests of
       ``deploy/``; the Linux platform integration tests run in ``test_and_docs.yml``.
       Called by the unified pipeline; runs on its own only for releases and manual runs.
     - via the pipeline
     - none (graph-wide)
   * - `build_and_test_linux_target.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/build_and_test_linux_target.yml>`_
     - Builds the Linux x86_64 and aarch64 release archives, runs the showcases from them on
       stock Ubuntu and Debian containers and attaches them to releases. Called by the
       unified pipeline; runs on its own only for releases and manual runs.
     - via the pipeline
     - none (graph-wide)
   * - `docs_check.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/docs_check.yml>`_
     - Fast documentation build with the shared ``cicd-workflows`` docs workflow,
       to surface warnings early; publishes nothing.
     - no
     - fix docs warnings
   * - `daily.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/daily.yml>`_
     - Scheduled maintenance from ``cicd-workflows`` (e.g. stale pull requests).
     - no
     - none
   * - `drive_replay_preview.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/drive_replay_preview.yml>`_
     - Temporary preview of the drive replay showcase.
     - no
     - none
   * - `on_repo_change.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/on_repo_change.yml>`_ /
       `unified_workflow.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/unified_workflow.yml>`_
     - Unified pipeline for pull requests, the merge queue, ``main`` and releases (check
       ``Pipeline / CI status``). It alone runs the formatting, copyright and Bzlmod lockfile
       checks (``Common checks``), the ``known_good.json`` consistency check and the
       integration tooling tests (``//:internal_tests``), and calls the build workflows above.
     - not yet
     - fix the format, copyright header, lockfile or generated files if they fail
   * - `on_schedule.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/on_schedule.yml>`_
     - Manual run of the unified pipeline, by default against the latest module ``main`` branches.
       The nightly schedule is currently deactivated.
     - no
     - none
   * - `docs_publish.yml <https://github.com/eclipse-score/reference_integration/blob/main/.github/workflows/docs_publish.yml>`_
     - Deploys the documentation built by a successful unified pipeline run to GitHub Pages,
       including previews of fork pull requests (see `Documentation publishing`_).
       Switched off until the unified pipeline is the required check.
     - no
     - none

.. _unified_ci_pipeline:

Unified CI pipeline
~~~~~~~~~~~~~~~~~~~

All CI runs through one reusable pipeline, ``.github/workflows/unified_workflow.yml``.
It has no event triggers of its own (``workflow_call`` only) and is called by two
thin callers:

.. list-table::
   :header-rows: 1
   :widths: 14 26 14 14 32

   * - Caller
     - Event
     - Test level
     - known_good
     - Publishing
   * - ``on_repo_change.yml``
     - ``pull_request`` (same repo and forks)
     - ``pr``
     - pinned
     - documentation preview under ``pr-<number>/`` (by ``docs_publish.yml``)
   * - ``on_repo_change.yml``
     - ``merge_group``
     - ``merge``
     - pinned
     - none
   * - ``on_repo_change.yml``
     - ``push`` to ``main``
     - ``full``
     - pinned
     - documentation under ``main/`` (by ``docs_publish.yml``)
   * - ``on_repo_change.yml``
     - ``release`` created
     - ``full_clean``
     - pinned
     - release assets; documentation under ``<tag>/`` (by ``docs_publish.yml``)
   * - ``on_schedule.yml``
     - ``schedule`` (02:30 UTC, currently deactivated)
     - ``full``
     - latest
     - none
   * - ``on_schedule.yml``
     - ``workflow_dispatch``
     - choice, default ``full``
     - choice, default latest
     - none

Test levels
^^^^^^^^^^^

The levels are cumulative: ``pr`` < ``merge`` < ``full`` < ``full_clean``.

- **pr**: fast checks (common checks for format, copyright and the Bzlmod lockfile,
  internal tooling tests, known_good consistency), module unit/coverage tests and module
  static analysis (CodeQL, lint), Linux FIT/PIT and module integration tests, Linux image
  and SBOM, Linux release archives on stock distributions, EB corbos Linux and AutoSD,
  documentation build.
- **merge**: ``pr`` on the merge-queue candidate, where QNX is mandatory. Test results
  may come from the Bazel cache.
- **full**: reserved for future expansion. Today it runs exactly what ``merge`` runs.
- **full_clean**: ``full`` built and tested from scratch. Disk caches are neither
  restored nor saved in any job. Every ``bazel test`` call additionally gets
  ``--nocache_test_results`` on its command line (the Linux, QNX and integration-test
  jobs, ``scripts/module_tests.py run --nocache-test-results`` and
  ``scripts/quality_runners.py`` without ``--trust-cache``). The AutoSD, EB corbos Linux
  and Linux release-archive jobs only build with Bazel and test outside of it, so for
  them the disabled disk cache is what makes the run clean. The QNX job, which may run
  on a persistent self-hosted runner, also runs ``bazel clean --expunge`` first, so no
  output base or local action cache survives from an earlier run. ``~/.bazelrc`` is
  never modified for this, because it persists on self-hosted runners.

The QNX x86_64 image and PIT and the QNX aarch64 image run whenever the QNX secrets
(``SCORE_QNX_LICENSE``, ``SCORE_QNX_USER``, ``SCORE_QNX_PASSWORD``,
``SCORE_BOT_QNX_PKG_PAT``) are available to the run. Pull requests from branches of
this repository therefore build QNX; fork and Dependabot pull requests, which GitHub
gives no secrets, skip it. From the ``merge`` level up, missing secrets fail the run
in ``eclipse-score/reference_integration`` instead of silently dropping QNX.

For ``pull_request``, ``merge_group``, ``push`` and ``release`` the ``prepare`` job
derives the level from the event and ignores all workflow inputs. Inputs are honored
for ``schedule`` and ``workflow_dispatch`` only. This guards against inputs, not
against edits: for ``pull_request`` and ``merge_group`` the pipeline itself comes from
the candidate commit, so a change can modify it like any other file. That grants
nothing extra, because fork pull requests run with a read-only token and without
secrets, and branch authors already have write access.

Pipeline stages
^^^^^^^^^^^^^^^

.. mermaid::

   flowchart TB
       Trigger(["Pull request · Merge queue · Push to main · Release · Nightly · Manual"])
       Trigger --> Prepare["prepare<br/>Derive test level, known_good mode,<br/>QNX, release publishing and required jobs"]

       subgraph Fast["Fast checks (parallel)"]
           direction LR
           Common["Common checks<br/>(format, copyright,<br/>Bzlmod lockfile)"]
           Internal["Internal tooling tests"]
           KnownGood["known_good consistency"]
       end

       Prepare --> Fast
       Fast --> Gate["gate<br/>All fast checks passed"]
       Gate --> Resolve["resolve<br/>Resolve the module graph once<br/>(pinned · latest · override)"]

       subgraph Intensive["Builds and tests (parallel)"]
           direction LR
           Modules["Module tests"]
           Linux["Linux image,<br/>unit tests and SBOM"]
           Integration["Linux FIT, PIT and<br/>module integration tests"]
           Target["Linux release<br/>archives"]
           Ebclfsa["EB corbos Linux"]
           AutoSD["AutoSD"]
           Qnx["QNX<br/>(if secrets available)"]
       end

       Resolve --> Intensive
       Intensive --> Docs["docs<br/>Build documentation from<br/>test reports and coverage"]
       Docs --> Publish["release-publish<br/>(releases, only when permitted)"]
       Publish --> Status["CI status<br/>Compare all job results<br/>with the required set"]
       Status -. "workflow_run" .-> DocsPublish["docs_publish.yml (separate workflow)<br/>Deploy the documentation"]

#. ``prepare`` (``scripts/prepare_pipeline.py``) derives the level, the known_good
   mode, whether QNX runs, whether to publish release assets and the list of required jobs. Every
   job builds ``github.sha``: the PR merge commit, the merge-queue head or the pushed
   commit.
#. Fast checks run in parallel on the committed candidate. The ``gate`` job requires
   all of them. The common checks and the internal tooling tests call the shared
   ``on-pr.yml`` and ``bazel.yml`` workflows of
   `eclipse-score/cicd-workflows <https://github.com/eclipse-score/cicd-workflows>`_;
   the common checks run formatting, copyright and the Bzlmod lockfile checks one
   after another in a single job.
#. ``resolve`` resolves the module graph once: ``pinned`` uses the committed files,
   ``latest`` the module ``main`` branches (``scripts/known_good/update_module_latest.py``),
   ``override`` one module (``scripts/known_good/override_known_good_repo.py``). It
   regenerates the Bazel fragments and the lockfile and uploads them as the
   ``resolved-inputs`` artifact. Every later job restores it before setting up Bazel
   and builds with ``--lockfile_mode=error``.
#. The execution leaves (``build_and_test_*.yml``, ``module_tests.yml``) and the Linux
   FIT/PIT/module-integration-test job run in parallel, QNX only when its secrets are
   available (see above).
#. ``docs`` builds the documentation from the uploaded test reports.
#. ``release-publish`` runs for ``release`` only, only in
   ``eclipse-score/reference_integration`` and only from artifacts of the same run. It
   checks the downloaded assets against an explicit list (Linux, EB corbos Linux and
   AutoSD packages, the AutoSD images, the test-report ZIP, the build tools SBOM and the
   product SBOM): a missing or unexpected asset fails the job. The product SBOM
   ``sbom.spdx.json`` is never replaced once attached, because consumers pin its sha256.
   It is switched off as long as ``PUBLISHING_ENABLED`` in ``unified_workflow.yml`` is
   ``'false'`` (see `Migration status`_).
#. ``CI status`` (check name ``Pipeline / CI status``) compares every job result with the
   required set. A required job that failed, was cancelled or was skipped fails the
   run. Intentional skips (QNX without secrets, ``release-publish``) are listed but do
   not fail it.

The pipeline deploys no documentation itself; see `Documentation publishing`_.

Documentation publishing
^^^^^^^^^^^^^^^^^^^^^^^^

``docs_publish.yml`` runs on ``workflow_run`` after every completed run of
``on_repo_change.yml`` (workflow name ``CI``) and deploys the ``github-pages-<sha>``
artifact of a successful run to the ``gh-pages`` branch and GitHub Pages:

- ``pull_request``: ``pr-<number>/``, plus a comment with the preview link on the pull
  request. This covers pull requests from branches of this repository, from forks and
  from Dependabot alike. The pull request is looked up by the run's head commit, so a
  run that was overtaken by a newer push publishes nothing.
- ``push`` to ``main``: ``main/``.
- ``release``: ``<tag>/``. The tag must still point at the commit of the CI run.
- ``merge_group``, and failed or cancelled runs: nothing.

It runs from the default branch's copy of the workflow with a write token, after the
CI run and separate from it, and never checks out or runs code of the run's commit: it
only unpacks the static documentation archive, rejecting anything other than regular
files and directories below ``_build/``. That is what lets fork pull requests, whose
own CI run has a read-only token, get a deployed preview without giving their code
write access. GitHub triggers ``workflow_run`` only from the default branch, so a
change to ``docs_publish.yml`` takes effect once it is merged. A failed deployment
shows up as a failed run of ``docs_publish.yml``; it is not part of ``CI status``.

Deployments share the ``docs-publish`` concurrency group with ``test_and_docs.yml`` and
the daily maintenance workflow (``daily.yml``), which cleans up old documentation
versions: all of them push to ``gh-pages``, so they run one at a time, and waiting
deploys are queued instead of cancelled. ``docs_publish.yml`` has its own
``PUBLISHING_ENABLED`` switch, which must equal the one in ``unified_workflow.yml``
(``//scripts:prepare_pipeline_tests`` checks that).

Artifacts
^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 34 33 33

   * - Artifact
     - Producer
     - Consumers
   * - ``resolved-inputs``
     - ``resolve``
     - every Bazel job
   * - ``module-tests-<module>``, ``module-codeql-<module>``, ``module-lint-<module>``
     - ``module_tests.yml``
     - ``docs``, release ZIP
   * - ``test-reports-<suite>-<platform>``
     - Linux, QNX and integration-test jobs
     - ``docs``, release ZIP
   * - ``test-reports-zip``
     - ``docs``
     - ``release-publish``
   * - ``build-tools-sbom-<sha>``, ``score-release-*``, AutoSD images
     - build jobs
     - ``release-publish``
   * - ``github-pages-<sha>``
     - ``docs``
     - ``docs_publish.yml``

Test report artifacts keep the ``bazel-testlogs/``-relative layout
(``external/<repo>+/.../test.xml``), because the documentation's source code linker
and the release ZIP depend on it. Linux reports are the documentation evidence; QNX
reports are kept in a separate artifact.

Caller contract
^^^^^^^^^^^^^^^

``unified_workflow.yml`` accepts the inputs ``test_level``, ``known_good_mode`` and
``module_override`` (``<module>@<sha>`` or ``<module>@<repo_url>@<sha>``);
``on_repo_change.yml`` passes no inputs. It declares no secrets, because both callers
use ``secrets: inherit``. It uses ``SCORE_QNX_LICENSE``, ``SCORE_QNX_USER``,
``SCORE_QNX_PASSWORD``, ``SCORE_BOT_QNX_PKG_PAT`` and ``UBUNTU_SNAPSHOT_MIRROR_URL``
when they are available. Callers grant
the maximum permissions, ``contents: write`` (for the release jobs). GitHub checks the
permissions every nested job requests against that grant, even for jobs that are
skipped. Every job in the pipeline declares its own minimum, and jobs that run
candidate code get ``contents: read``. Concurrency of a pipeline run is defined in the
callers. The ``build_and_test_*.yml`` leaves keep a concurrency group for their
standalone runs; when called, their group is unique per run.

Forks and the merge queue
^^^^^^^^^^^^^^^^^^^^^^^^^

- Fork pull requests run at the ``pr`` level with a read-only token and no secrets.
  They skip QNX, and module tests use the public Ubuntu snapshots instead of the
  ``UBUNTU_SNAPSHOT_MIRROR_URL`` mirror. Their documentation preview is deployed by
  ``docs_publish.yml`` after the run (see `Documentation publishing`_).
- The unified pipeline never runs under ``pull_request_target``, so it never runs fork
  code with secrets. Pull requests from branches of this repository get the secrets, as
  their authors already have write access.
- QNX for fork and Dependabot pull requests therefore still comes from the standalone
  ``pull_request_target`` run of ``build_and_test_qnx.yml``, whose jobs skip pull
  requests from branches of this repository (the pipeline builds QNX for those). This
  stays until a merge queue gives fork pull requests their first QNX run after review.
  ``test_and_docs.yml`` also keeps its ``pull_request_target`` trigger until
  documentation publishing moves over (see `Migration status`_).
- Forks of this repository never publish, and GitHub disables scheduled workflows in
  forks.

Migration status
^^^^^^^^^^^^^^^^

The unified pipeline currently runs alongside the previous per-topic workflows as a
non-required check and publishes nothing (``PUBLISHING_ENABLED: 'false'`` in both
``unified_workflow.yml`` and ``docs_publish.yml``), so the previous workflows remain the
only ones that deploy documentation and upload release assets. The ``build_and_test_*.yml``
workflows already run through the pipeline for pull requests and pushes to ``main``; on
their own they only run for releases (and ``build_and_test_qnx.yml`` for fork and
Dependabot pull requests, see `Forks and the merge queue`_). Once the pipeline is
required, their ``release`` triggers and the event triggers of ``test_and_docs.yml`` will
be removed and both ``PUBLISHING_ENABLED`` switches set to ``'true'`` in the same change.

Already replaced by the unified pipeline and removed: ``format.yml``, ``copyright.yml``
and ``bzlmod-lock.yml`` (``Common checks``), ``known_good_correct.yml``
(``known_good.json matches Bazel``), ``internal_tests.yml`` (``Internal tooling
tests``), ``reusable_smoke-test.yml``, ``reusable_integration-build.yml`` and
``test_integration.yml``.

.. _reports:

Reports
-------

The consolidated outputs published by the integration. They are built by
``test_and_docs.yml`` and rendered into the documentation site.

.. list-table::
   :header-rows: 1
   :widths: 30 40 30

   * - Report
     - Contents
     - Source / target
   * - Consolidated documentation
     - All integrated module docs merged into one Sphinx site.
     - `BUILD <https://github.com/eclipse-score/reference_integration/blob/main/BUILD>`_ ``docs(...)`` → ``bazel run //:docs``
   * - Platform verification report
     - Verification overview (one row per feature), then requirements,
       architecture and inspection statistics of every feature in the build,
       plus the unit-test, coverage and static analysis summaries.
     - `docs/verification_report/platform_verification_report.rst <https://github.com/eclipse-score/reference_integration/blob/main/docs/verification_report/platform_verification_report.rst>`_
   * - Module verification reports
     - Links to each module's own ``module_verification_report`` page
       (maintained by hand).
     - `docs/verification_report/modules/index.rst <https://github.com/eclipse-score/reference_integration/blob/main/docs/verification_report/modules/index.rst>`_
   * - Unit test summary
     - Per-module unit-test execution table (generated at build time by
       ``module_tests.py report``).
     - `docs/verification_report/unit_test_summary.md <https://github.com/eclipse-score/reference_integration/blob/main/docs/verification_report/unit_test_summary.md>`_
   * - Coverage summary
     - Per-module line/function/branch coverage table for the modules with
       ``metadata.coverage`` (generated at build time by
       ``module_tests.py report``).
     - `docs/verification_report/coverage_summary.md <https://github.com/eclipse-score/reference_integration/blob/main/docs/verification_report/coverage_summary.md>`_
   * - Static analysis summary
     - Per-module status of the CodeQL and lint analyses (generated at build
       time by ``module_tests.py report``); the findings themselves are in the
       module verification reports.
     - `docs/verification_report/static_analysis_summary.md <https://github.com/eclipse-score/reference_integration/blob/main/docs/verification_report/static_analysis_summary.md>`_
   * - Component coverage
     - Combined LCOV of the modules, rendered per component by docs-as-code;
       the detailed HTML report per module is in its ``module_tests`` artifact.
     - ``coverage-report/coverage_report.dat`` ←
       ``python3 scripts/module_tests.py report <reports dir>``
   * - Release-wide progress overview
     - Per-release progress charts, current release split by module.
     - `docs/releases/progress_overview.rst <https://github.com/eclipse-score/reference_integration/blob/main/docs/releases/progress_overview.rst>`_
   * - Integration status dashboard
     - Live build/health overview of the integration.
     - `status_dashboard.html <../status_dashboard.html>`_
