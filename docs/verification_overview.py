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
"""Summary table over the verification reports: ``.. verification-overview::``.

One row per Feature of the platform verification report, in its
``report_version`` scope: the Feature's own requirements, plus the components
that ``belongs_to`` the Feature, summed over all modules including them.
Component figures are counted with the helpers of the module verification
reports (``module_verification_report.need`` of docs-as-code), so both agree.

The table is built once all Needs are collected (``doctree-resolved``); the
directive itself only leaves a placeholder.

Prototype: candidate for a docs-as-code template once the columns are settled.
"""

from __future__ import annotations

import html
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from docutils import nodes
from score_coverage import read_coverage_summaries
from score_sphinx_needs_templates import any_req_in_report_version, req_in_report_version
from sphinx.util.docutils import SphinxDirective
from sphinx_needs.data import SphinxNeedsData
from src.helper_lib.verification_metrics import count_coverage_filtered, count_status_filtered

if TYPE_CHECKING:
    from sphinx.application import Sphinx

# Same list as ``component_workproducts`` in module_verification_report.need.
WORKPRODUCTS = (
    "wp__requirements_inspect",
    "wp__sw_arch_verification",
    "wp__sw_implementation_inspection",
    "wp__sw_component_dfa",
    "wp__sw_component_fmea",
)
SAFETY_CLASSES = ("ASIL_B", "QM")
COMPONENT_TYPES = ("comp_req",)

# Colours of the module verification report charts.
GREEN, YELLOW, ORANGE, RED = "#37a12d", "#f5c518", "#f0a500", "#ca2828"
# Coverage bands of the coverage report: red below 44 %, green from 85 %.
COVERAGE_BANDS = ((85, GREEN), (44, YELLOW), (0, RED))


@dataclass
class Status:
    """``valid`` and ``valid_inspected`` both count as valid: the overview does not split by safety class."""

    valid: int = 0
    invalid: int = 0

    @property
    def total(self) -> int:
        return self.valid + self.invalid

    def add(self, counts: Mapping[str, int]) -> None:
        self.valid += counts["valid"] + counts["valid_inspected"]
        self.invalid += counts["invalid"]

    def __iadd__(self, other: Status) -> Status:
        self.valid += other.valid
        self.invalid += other.invalid
        return self


@dataclass
class Coverage:
    fully: int = 0
    partially: int = 0
    not_covered: int = 0

    def __iadd__(self, other: Coverage) -> Coverage:
        self.fully += other.fully
        self.partially += other.partially
        self.not_covered += other.not_covered
        return self


@dataclass
class Measured:
    """Covered and total lines or branches, summed over the measured components."""

    covered: int = 0
    total: int = 0

    def add(self, summary: Mapping[str, Any]) -> None:
        if summary.get("total") and summary.get("percent") is not None:
            self.covered += round(summary["total"] * summary["percent"] / 100)
            self.total += summary["total"]

    def __iadd__(self, other: Measured) -> Measured:
        self.covered += other.covered
        self.total += other.total
        return self


def _as_list(value: Any) -> list[str]:
    if not value:
        return []
    return [value] if isinstance(value, str) else list(value)


def _base(link: str) -> str:
    """Strip a link condition such as ``[version==1]``."""
    return str(link).split("[", 1)[0]


class _PlainLinks:
    """A Need whose component links carry no link condition.

    The shared helpers compare ``satisfied_by``/``belongs_to`` with the plain
    component ID, so a ``comp__x[version==1]`` link would not count.
    """

    __slots__ = ("_need",)

    def __init__(self, need: Mapping[str, Any]) -> None:
        self._need = need

    def __getitem__(self, key: str) -> Any:
        return self._need[key]

    def get(self, key: str, default: Any = None) -> Any:
        value = self._need.get(key, default)
        if key in ("satisfied_by", "belongs_to"):
            return [_base(link) for link in _as_list(value)]
        return value


def _workproduct_present(documents: Iterable[Mapping[str, Any]], wp_id: str, component: Mapping[str, Any]) -> bool:
    """Mirror the document filter of ``workproduct_rows`` in docs-as-code."""
    slug = str(component["title"]).replace("_", "").replace(" ", "").lower()
    for doc in documents:
        if wp_id not in map(_base, _as_list(doc.get("realizes"))):
            continue
        owners = [_base(owner) for owner in _as_list(doc.get("belongs_to"))]
        if component["id"] in owners or (not owners and slug in str(doc["id"]).replace("_", "").lower()):
            return True
    return False


def _component_needs(needs: Mapping[str, Mapping[str, Any]]) -> tuple[list[Any], dict[str, list[Any]]]:
    """Component requirements, and the requirements per component."""
    relevant = [_PlainLinks(n) for n in needs.values() if n["type"] in COMPONENT_TYPES]
    reqs_of: dict[str, list[Any]] = defaultdict(list)
    for need in relevant:
        for component_id in need.get("satisfied_by"):
            reqs_of[component_id].append(need)
    return relevant, reqs_of


def _component_figures(relevant: list[Any], component_id: str, version: str | None) -> tuple[Status, Coverage]:
    """Count one component's requirements like its section in the module verification report."""
    status, coverage = Status(), Coverage()
    for safety in SAFETY_CLASSES:
        args = (relevant, component_id, "requirements", version, req_in_report_version, safety)
        status.add(count_status_filtered(*args))
        counts = count_coverage_filtered(*args)
        coverage += Coverage(counts["fully_covered"], counts["partially_covered"], counts["not_covered"])
    return status, coverage


def _tally(reqs: Iterable[Mapping[str, Any]]) -> tuple[Status, Coverage]:
    """Status and test coverage of requirements counted directly, as for feature requirements."""
    reqs = list(reqs)
    status, coverage = Status(), Coverage()
    for safety in SAFETY_CLASSES:
        in_class = [r for r in reqs if r.get("safety") == safety]
        counts = {
            state: sum(r.get("status") == state for r in in_class) for state in ("valid", "valid_inspected", "invalid")
        }
        status.add(counts)
        for req in in_class:
            if req.get("status") not in counts:
                continue
            if req.get("fully_verifies_back"):
                coverage.fully += 1
            elif req.get("partially_verifies_back"):
                coverage.partially += 1
            else:
                coverage.not_covered += 1
    return status, coverage


@dataclass
class FeatureRow:
    title: str
    anchor: str
    # module title -> (maturity, docname of its module verification report or "")
    modules: dict[str, tuple[str, str]] = field(default_factory=dict)
    components: int = 0
    feat_status: Status = field(default_factory=Status)
    feat_coverage: Coverage = field(default_factory=Coverage)
    comp_status: Status = field(default_factory=Status)
    comp_coverage: Coverage = field(default_factory=Coverage)
    lines: Measured = field(default_factory=Measured)
    branches: Measured = field(default_factory=Measured)
    workproducts_found: int = 0
    workproducts_expected: int = 0

    def __iadd__(self, other: FeatureRow) -> FeatureRow:
        self.components += other.components
        self.feat_status += other.feat_status
        self.feat_coverage += other.feat_coverage
        self.comp_status += other.comp_status
        self.comp_coverage += other.comp_coverage
        self.lines += other.lines
        self.branches += other.branches
        self.workproducts_found += other.workproducts_found
        self.workproducts_expected += other.workproducts_expected
        return self


def collect_feature_rows(
    needs: Mapping[str, Mapping[str, Any]], coverage: Mapping[str, Mapping[str, Any]]
) -> tuple[list[FeatureRow], Mapping[str, Any] | None]:
    """Summarise every Feature of the platform verification report over its components.

    A component belongs to a Feature through its ``belongs_to`` link; the modules
    are the ``mod`` Needs including such a component. Scope is the platform
    report's ``report_version``. Returns the rows and the platform report Need.
    """
    report = next(
        (n for n in needs.values() if n.get("post_template") == "platform_verification_report"),
        None,
    )
    version = (report.get("report_version") if report else None) or None
    relevant, reqs_of = _component_needs(needs)
    feat_reqs: dict[str, list[Any]] = defaultdict(list)
    components_of: dict[str, list[str]] = defaultdict(list)
    modules_of: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    report_of: dict[str, str] = {}
    documents = []
    for need in needs.values():
        if need["type"] == "feat_req":
            for feature_id in map(_base, _as_list(need.get("satisfied_by"))):
                feat_reqs[feature_id].append(need)
        elif need["type"] == "comp":
            for feature_id in map(_base, _as_list(need.get("belongs_to"))):
                components_of[feature_id].append(need["id"])
        elif need["type"] == "mod":
            for component_id in dict.fromkeys(map(_base, _as_list(need.get("includes")))):
                modules_of[component_id].append(need)
        elif need["type"] == "mod_ver_report":
            for module_id in map(_base, _as_list(need.get("belongs_to"))):
                report_of[module_id] = str(need["docname"])
        elif need["type"] == "document":
            documents.append(need)

    rows = []
    for feature in needs.values():
        if feature["type"] != "feat" or not any_req_in_report_version(feat_reqs[feature["id"]], version):
            continue
        title = str(feature["title"])
        row = FeatureRow(title=title, anchor=nodes.make_id("feat-" + title.replace("_", "-").replace(" ", "-")))
        row.feat_status, row.feat_coverage = _tally(
            r for r in feat_reqs[feature["id"]] if req_in_report_version(r, version)
        )
        for component_id in dict.fromkeys(components_of[feature["id"]]):
            if not any_req_in_report_version(reqs_of[component_id], version):
                continue
            row.components += 1
            for module in modules_of[component_id]:
                row.modules[str(module["title"])] = (
                    str(module.get("maturity") or "—"),
                    report_of.get(module["id"], ""),
                )
            status, req_coverage = _component_figures(relevant, component_id, version)
            row.comp_status += status
            row.comp_coverage += req_coverage
            summary = coverage.get(component_id, {})
            row.lines.add(summary.get("lines", {}))
            row.branches.add(summary.get("branches", {}))
            row.workproducts_expected += len(WORKPRODUCTS)
            row.workproducts_found += sum(
                _workproduct_present(documents, wp, needs[component_id]) for wp in WORKPRODUCTS
            )
        rows.append(row)
    return sorted(rows, key=lambda r: r.title.lower()), report


def _percent(part: int, total: int) -> str:
    return f"{round(100 * part / total)}%" if total else "—"


def _bar(segments: Iterable[tuple[int, str, str]], caption: str) -> nodes.raw:
    """A 100 % bar in the report colours, followed by a short caption."""
    segments = [s for s in segments if s[0]]
    total = sum(value for value, _, _ in segments)
    if not total:
        return nodes.raw("", '<span class="vo-none">—</span>', format="html")
    parts = "".join(
        f'<span style="width:{100 * value / total:.2f}%;background:{color}"'
        f' title="{html.escape(label)}: {value}"></span>'
        for value, color, label in segments
    )
    return nodes.raw(
        "",
        f'<div class="vo-bar">{parts}</div><div class="vo-caption">{html.escape(caption)}</div>',
        format="html",
    )


def _dot(text: str, color: str) -> nodes.raw:
    return nodes.raw("", f'<span class="vo-dot" style="background:{color}"></span>{html.escape(text)}', format="html")


def _status_bar(status: Status, word: str) -> nodes.raw:
    return _bar(
        [
            (status.valid, GREEN, word),
            (status.invalid, RED, "invalid"),
        ],
        f"{_percent(status.valid, status.total)} {word}",
    )


def _coverage_cell(measured: Measured) -> nodes.Node:
    if not measured.total:
        return nodes.Text("—")
    percent = 100 * measured.covered / measured.total
    color = next(c for limit, c in COVERAGE_BANDS if percent >= limit)
    return _dot(f"{round(percent)}%", color)


def _workproduct_cell(found: int, expected: int) -> nodes.Node:
    if not expected:
        return nodes.Text("—")
    color = GREEN if found == expected else (YELLOW if found else RED)
    return _dot(f"{found}/{expected}", color)


def _test_coverage_bar(coverage: Coverage) -> nodes.raw:
    total = coverage.fully + coverage.partially + coverage.not_covered
    return _bar(
        [
            (coverage.fully, GREEN, "fully covered"),
            (coverage.partially, ORANGE, "partially covered"),
            (coverage.not_covered, RED, "not covered"),
        ],
        f"{_percent(coverage.fully, total)} fully, {_percent(coverage.partially, total)} partly",
    )


HEADERS = (
    "Feature",
    "Involved modules (maturity)",
    "Components",
    "Feature requirement status",
    "Feature requirement test coverage",
    "Component requirement status",
    "Component requirement test coverage",
    "Line coverage",
    "Branch coverage",
    "Work products",
)


def _cells(
    row: FeatureRow, feature_cell: nodes.Node, module_link: Callable[[str, str], nodes.Node]
) -> list[nodes.Node | str]:
    modules = nodes.inline()
    for i, (title, (maturity, report_doc)) in enumerate(sorted(row.modules.items())):
        if i:
            modules += nodes.Text(", ")
        modules += module_link(title, report_doc)
        modules += nodes.Text(f" ({maturity})")
    return [
        feature_cell,
        modules if row.modules else "—",
        str(row.components),
        _status_bar(row.feat_status, "valid"),
        _test_coverage_bar(row.feat_coverage),
        _status_bar(row.comp_status, "valid"),
        _test_coverage_bar(row.comp_coverage),
        _coverage_cell(row.lines),
        _coverage_cell(row.branches),
        _workproduct_cell(row.workproducts_found, row.workproducts_expected),
    ]


def _table(rows: list[list[nodes.Node | str]]) -> nodes.table:
    table = nodes.table(classes=["verification-overview"])
    group = nodes.tgroup(cols=len(HEADERS))
    table += group
    group.extend(nodes.colspec(colwidth=1) for _ in HEADERS)
    head = nodes.thead()
    head += _row(list(HEADERS))
    body = nodes.tbody()
    body.extend(_row(r) for r in rows)
    group += [head, body]
    return table


def _row(cells: list[nodes.Node | str]) -> nodes.row:
    row = nodes.row()
    for cell in cells:
        entry = nodes.entry()
        entry += nodes.paragraph(text=cell) if isinstance(cell, str) else nodes.paragraph("", "", cell)
        row += entry
    return row


class VerificationOverviewPlaceholder(nodes.General, nodes.Element):
    pass


class VerificationOverviewDirective(SphinxDirective):
    def run(self) -> list[nodes.Node]:
        return [VerificationOverviewPlaceholder()]


def _link(app: Sphinx, fromdocname: str, text: str, docname: str, anchor: str = "") -> nodes.Node:
    if app.builder.format != "html" or not docname:
        return nodes.Text(text)
    uri = app.builder.get_relative_uri(fromdocname, docname) + (f"#{anchor}" if anchor else "")
    return nodes.reference("", text, refuri=uri, internal=True)


def _render(app: Sphinx, doctree: nodes.document, docname: str) -> None:
    placeholders = list(doctree.findall(VerificationOverviewPlaceholder))
    if not placeholders:
        return
    rows, report = collect_feature_rows(SphinxNeedsData(app.env).get_needs_view(), read_coverage_summaries(app))
    report_doc = str(report["docname"]) if report else ""
    total = FeatureRow(title="All features", anchor="")
    for row in rows:
        total += row
    table_rows = [
        _cells(
            row,
            _link(app, docname, row.title, report_doc, row.anchor),
            lambda title, doc: _link(app, docname, title, doc),
        )
        for row in rows
    ]
    # the total row leaves the module column empty: every module is listed above
    total_cells = _cells(total, nodes.strong(text=total.title), lambda title, _doc: nodes.Text(title))
    total_cells[1] = ""
    table_rows.append(total_cells)
    for placeholder in placeholders:
        placeholder.replace_self(_table(table_rows))


def setup(app: Sphinx) -> dict[str, Any]:
    app.add_node(VerificationOverviewPlaceholder)
    app.add_directive("verification-overview", VerificationOverviewDirective)
    # After score_coverage (600), so its summaries are final; Needs are frozen by then.
    app.connect("doctree-resolved", _render, priority=650)
    return {"version": "0.1", "parallel_read_safe": True, "parallel_write_safe": True}
