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

# Configuration file for the Sphinx documentation builder.

import os as _os
import sys as _sys

# Make docs/ importable so needs_filters.py (and similar helpers) can be used
# as :filter-func: targets in sphinx-needs directives.
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))


def _patch_needpie_suppress_legend() -> None:
    """Suppress all in-chart legends in sphinx-needs needpie charts."""
    try:
        import matplotlib.axes

        matplotlib.axes.Axes.legend = lambda self, *args, **kwargs: None
    except Exception:
        pass


_patch_needpie_suppress_legend()

project = "REF_INT"
project_url = "https://eclipse-score.github.io/reference_integration"
version = "0.1"

extensions = [
    # TODO: remove plantuml here once
    # https://github.com/useblocks/sphinx-needs/pull/1508 is merged and docs-as-code
    # is updated with new sphinx-needs version
    "sphinxcontrib.plantuml",
    "score_sphinx_bundle",
    # Reports duplicate labels regardless of how the documents are split for parallel reading.
    # Workaround: remove it (and docs/duplicate_labels.py) once
    # https://github.com/eclipse-score/docs-as-code/issues/1126 is fixed.
    "duplicate_labels",
]

# Some mounted baselibs and logging docs lack required architecture links.
score_cross_module_compatibility_allow_missing_mandatory_links = True

# Same as score_platform's conf.py: its logging/tracing IDs live under features/log_and_trace.
required_in_id = ["logging", "tracing"]

exclude_patterns = [
    # The following entries are not required when building the documentation via 'bazel
    # build //:docs', as that command runs in a sandboxed environment. However, when
    # building the documentation via 'bazel run //:docs' or esbonio, these
    # entries are required to prevent the build from failing.
    "**/CONTRIBUTION.md",
    "**/README.md",
    "**/.github/**",
    "**/improvement.md",
    "bazel-*",
    ".venv*",
    "_build",
]

# Enable markdown rendering
source_suffix = {
    ".rst": "restructuredtext",
    ".md": "markdown",
}

# Custom static assets (CSS, etc.)
html_static_path = ["_assets"]
html_css_files = ["custom.css"]


html_theme_options = {
    "secondary_sidebar_items": {
        "**": ["page-toc"],
        "feature_and_process_status": [],
        "s_core_v_1/releases/progress_overview": [],
    },
    "show_toc_level": 2,
    "navigation_with_keys": False,
}

# score_logging v0.2.5 symlinks design docs/PlantUML files from score/ into docs/,
# which sphinx-mounts reports as path_escape. Remove once its bundle is self-contained.
_PATH_CHECK_OFF = {"modules/functional_modules/score_logging"}


def _relax_path_check(_app, config) -> None:
    for mount in getattr(config, "mounts", None) or []:
        if isinstance(mount, dict) and mount.get("mount_at") in _PATH_CHECK_OFF:
            mount["path_check"] = "off"


def _link_cda_needs_to_cda_docs(_app, config) -> None:
    for source in getattr(config, "needs_external_needs", None) or []:
        if isinstance(source, dict) and "/score/opensovd-cda/needs_json/" in str(source.get("json_path", "")):
            source["base_url"] = "https://eclipse-opensovd.github.io/classic-diagnostic-adapter"


# Defined here, not as a docs/*.py extension: the sandboxed needs_json build only ships conf.py.
def setup(app):
    # After score_mounts (300) has filled config.mounts, before sphinx_mounts (400) reads it.
    app.connect("config-inited", _relax_path_check, priority=350)
    # After score_metamodel registers external Needs.
    app.connect("config-inited", _link_cda_needs_to_cda_docs, priority=500)
