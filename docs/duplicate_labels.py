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
"""Report labels defined in more than one document, independent of parallel reading.

Sphinx warns about a duplicate label only when the process that reads the second
definition already holds the first one. docs-as-code reads with ``--jobs auto``: documents
are split into chunks per process, and labels from different chunks are merged without a
check (``StandardDomain.merge_domaindata``). Whether a clash is reported therefore depends
on the CPU count and on the number of documents, and under ``-W`` the build passes or fails
by chance.

This extension records the explicit labels of every document, carries them across the
parallel reading processes and, once all documents are read, warns about every label that
is defined in more than one document. Sphinx's own warning may still appear in addition.

Workaround: remove this file and its entry in ``conf.py`` once docs-as-code reports duplicate
labels consistently itself, see https://github.com/eclipse-score/docs-as-code/issues/1126.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterator
from typing import Any

from docutils import nodes
from sphinx.application import Sphinx
from sphinx.environment import BuildEnvironment
from sphinx.util import logging

logger = logging.getLogger(__name__)

# Explicit labels per docname as (label, line), stored on the environment so that they are
# pickled with it and merged from the parallel reading processes.
_ENV_ATTR = "ref_int_explicit_labels"


def _labels(env: BuildEnvironment) -> dict[str, list[tuple[str, int]]]:
    if not hasattr(env, _ENV_ATTR):
        setattr(env, _ENV_ATTR, {})
    return getattr(env, _ENV_ATTR)


def _explicit_labels(document: nodes.document) -> Iterator[tuple[str, int]]:
    """The labels StandardDomain.process_doc registers for ``document``, with their line."""
    for name, explicit in document.nametypes.items():
        if not explicit:
            continue
        labelid = document.nameids[name]
        if labelid is None:
            continue
        node = document.ids[labelid]
        if isinstance(node, nodes.target) and "refid" in node:
            # indirect hyperlink target, e.g. a label in front of a section
            node = document.ids[node["refid"]]
        if node.tagname == "footnote" or "refuri" in node or node.tagname.startswith("desc_"):
            continue
        yield name, node.line or 0


def _record(app: Sphinx, doctree: nodes.document) -> None:
    _labels(app.env)[app.env.docname] = sorted(set(_explicit_labels(doctree)))


def _purge(_app: Sphinx, env: BuildEnvironment, docname: str) -> None:
    _labels(env).pop(docname, None)


def _merge(_app: Sphinx, env: BuildEnvironment, docnames: set[str], other: BuildEnvironment) -> None:
    ours, theirs = _labels(env), _labels(other)
    for docname in docnames:
        if docname in theirs:
            ours[docname] = theirs[docname]


def _check(_app: Sphinx, env: BuildEnvironment) -> None:
    places: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for docname, labels in _labels(env).items():
        for name, line in labels:
            places[name].append((docname, line))
    for name in sorted(places):
        first, *others = sorted(places[name])
        for docname, line in others:
            if docname == first[0]:
                continue  # docutils already reports a duplicate target within one document
            logger.warning(
                "duplicate label %s, other instance in %s",
                name,
                env.doc2path(first[0]),
                location=(docname, line),
                type="ref_int",
                subtype="duplicate_label",
            )


def setup(app: Sphinx) -> dict[str, Any]:
    app.connect("doctree-read", _record)
    app.connect("env-purge-doc", _purge)
    app.connect("env-merge-info", _merge)
    app.connect("env-check-consistency", _check)
    return {"version": "1", "env_version": 1, "parallel_read_safe": True, "parallel_write_safe": True}
