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
"""Summary tables over the verification reports: ``.. verification-overview::``.

``:by: module`` (default) gives one row per module verification report, counted
like ``module_verification_report.need`` of docs-as-code: the module of a
``mod_ver_report`` is its ``belongs_to`` target, the components are the module's
``includes`` with at least one requirement in the report's
``applies_to_module_version`` scope, and status and test coverage come from the
same shared helpers. Both pages therefore agree.

``:by: feature`` gives one row per Feature of the platform verification report,
in its ``report_version`` scope: the Feature's own requirements, plus the
components that ``belongs_to`` the Feature, summed over all modules including them.

The tables are built once all Needs are collected (``doctree-resolved``); the
directive itself only leaves a placeholder.

Prototype: candidate for a docs-as-code template once the columns are settled.
"""

from __future__ import annotations

import html
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, ClassVar

from docutils import nodes
from docutils.parsers.rst import directives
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
COMPONENT_TYPES = ("comp_req", "comp_arc_sta", "comp_arc_dyn")

# Colours of the module verification report charts.
GREEN, YELLOW, ORANGE, RED, GREY = "#37a12d", "#f5c518", "#f0a500", "#ca2828", "#b0b0b0"
# Line coverage bands of the coverage report: red below 44 %, green from 85 %.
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
class ModuleRow:
    title: str
    docname: str
    maturity: str
    scope: str
    components: int = 0
    reqs_asil_b: int = 0
    reqs_qm: int = 0
    req_status: Status = field(default_factory=Status)
    req_coverage: Coverage = field(default_factory=Coverage)
    arc_status: Status = field(default_factory=Status)
    lines_covered: int = 0
    lines_total: int = 0
    workproducts_found: int = 0
    workproducts_expected: int = 0

    def __iadd__(self, other: ModuleRow) -> ModuleRow:
        self.components += other.components
        self.reqs_asil_b += other.reqs_asil_b
        self.reqs_qm += other.reqs_qm
        self.req_status += other.req_status
        self.req_coverage += other.req_coverage
        self.arc_status += other.arc_status
        self.lines_covered += other.lines_covered
        self.lines_total += other.lines_total
        self.workproducts_found += other.workproducts_found
        self.workproducts_expected += other.workproducts_expected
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


def collect_rows(needs: Mapping[str, Mapping[str, Any]], coverage: Mapping[str, Mapping[str, Any]]) -> list[ModuleRow]:
    """Summarise every ``mod_ver_report`` Need, sorted by module title."""
    relevant, reqs_of = _component_needs(needs)
    documents = [n for n in needs.values() if n["type"] == "document"]

    rows = []
    for report in needs.values():
        if report["type"] != "mod_ver_report":
            continue
        module = next(
            (
                needs[m]
                for m in map(_base, _as_list(report.get("belongs_to")))
                if m in needs and needs[m]["type"] == "mod"
            ),
            None,
        )
        if module is None:
            continue
        version = report.get("applies_to_module_version") or None
        row = ModuleRow(
            title=str(module["title"]),
            docname=str(report["docname"]),
            maturity=str(module.get("maturity") or "—"),
            scope=version or "all",
        )
        component_ids = dict.fromkeys(c for c in map(_base, _as_list(module.get("includes"))) if c in needs)
        for component_id in component_ids:
            if not any_req_in_report_version(reqs_of[component_id], version):
                continue
            row.components += 1
            figures = _component_figures(relevant, component_id, version)
            row.req_status += figures.req_status
            row.req_coverage += figures.req_coverage
            row.arc_status += figures.arc_status
            row.reqs_asil_b += figures.reqs_asil_b
            row.reqs_qm += figures.reqs_qm
            row.lines_covered, row.lines_total = _add_lines(row.lines_covered, row.lines_total, coverage, component_id)
            component = needs[component_id]
            row.workproducts_expected += len(WORKPRODUCTS)
            row.workproducts_found += sum(_workproduct_present(documents, wp, component) for wp in WORKPRODUCTS)
        rows.append(row)
    return sorted(rows, key=lambda r: r.title.lower())


def _component_needs(needs: Mapping[str, Mapping[str, Any]]) -> tuple[list[Any], dict[str, list[Any]]]:
    """Component requirements and architecture, and the requirements per component."""
    relevant = [_PlainLinks(n) for n in needs.values() if n["type"] in COMPONENT_TYPES]
    reqs_of: dict[str, list[Any]] = defaultdict(list)
    for need in relevant:
        if need["type"] == "comp_req":
            for component_id in need.get("satisfied_by"):
                reqs_of[component_id].append(need)
    return relevant, reqs_of


@dataclass
class Figures:
    req_status: Status = field(default_factory=Status)
    req_coverage: Coverage = field(default_factory=Coverage)
    arc_status: Status = field(default_factory=Status)
    reqs_asil_b: int = 0
    reqs_qm: int = 0


def _component_figures(relevant: list[Any], component_id: str, version: str | None) -> Figures:
    """Count one component like its section in the module verification report."""
    figures = Figures()
    for safety in SAFETY_CLASSES:
        args = (relevant, component_id, "requirements", version, req_in_report_version, safety)
        req_status = count_status_filtered(*args)
        figures.req_status.add(req_status)
        if safety == "QM":
            figures.reqs_qm += sum(req_status.values())
        else:
            figures.reqs_asil_b += sum(req_status.values())
        req_coverage = count_coverage_filtered(*args)
        figures.req_coverage += Coverage(
            req_coverage["fully_covered"], req_coverage["partially_covered"], req_coverage["not_covered"]
        )
        figures.arc_status.add(
            count_status_filtered(relevant, component_id, "architecture", None, req_in_report_version, safety)
        )
    return figures


def _add_lines(
    covered: int, total: int, coverage: Mapping[str, Mapping[str, Any]], component_id: str
) -> tuple[int, int]:
    lines = coverage.get(component_id, {}).get("lines", {})
    if lines.get("total") and lines.get("percent") is not None:
        return covered + round(lines["total"] * lines["percent"] / 100), total + lines["total"]
    return covered, total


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
    lines_covered: int = 0
    lines_total: int = 0
    workproducts_found: int = 0
    workproducts_expected: int = 0

    def __iadd__(self, other: FeatureRow) -> FeatureRow:
        self.modules.update(other.modules)
        self.components += other.components
        self.feat_status += other.feat_status
        self.feat_coverage += other.feat_coverage
        self.comp_status += other.comp_status
        self.comp_coverage += other.comp_coverage
        self.lines_covered += other.lines_covered
        self.lines_total += other.lines_total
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
            figures = _component_figures(relevant, component_id, version)
            row.comp_status += figures.req_status
            row.comp_coverage += figures.req_coverage
            row.lines_covered, row.lines_total = _add_lines(row.lines_covered, row.lines_total, coverage, component_id)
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


def _coverage_cell(lines_covered: int, lines_total: int) -> nodes.Node:
    if not lines_total:
        return nodes.Text("no data")
    percent = 100 * lines_covered / lines_total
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


MODULE_HEADERS = (
    "Module",
    "Maturity",
    "Scope",
    "Components",
    "Component requirements (ASIL B / QM)",
    "Requirement status",
    "Requirement test coverage",
    "Architecture elements",
    "Architecture status",
    "Line coverage",
    "Work products",
)

FEATURE_HEADERS = (
    "Feature",
    "Involved modules (maturity)",
    "Components",
    "Feature requirement status",
    "Feature requirement test coverage",
    "Component requirement status",
    "Component requirement test coverage",
    "Line coverage",
    "Work products",
)


def _cells(row: ModuleRow, module_cell: nodes.Node) -> list[nodes.Node | str]:
    return [
        module_cell,
        row.maturity,
        row.scope,
        str(row.components),
        f"{row.req_status.total} ({row.reqs_asil_b} / {row.reqs_qm})",
        _status_bar(row.req_status, "valid"),
        _test_coverage_bar(row.req_coverage),
        str(row.arc_status.total),
        _status_bar(row.arc_status, "valid"),
        _coverage_cell(row.lines_covered, row.lines_total),
        _workproduct_cell(row.workproducts_found, row.workproducts_expected),
    ]


def _feature_cells(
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
        _coverage_cell(row.lines_covered, row.lines_total),
        _workproduct_cell(row.workproducts_found, row.workproducts_expected),
    ]


def _table(headers: tuple[str, ...], rows: list[list[nodes.Node | str]]) -> nodes.table:
    table = nodes.table(classes=["verification-overview"])
    group = nodes.tgroup(cols=len(headers))
    table += group
    group.extend(nodes.colspec(colwidth=1) for _ in headers)
    head = nodes.thead()
    head += _row(list(headers))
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
    """``.. verification-overview::`` with ``:by: module`` (default) or ``:by: feature``."""

    option_spec: ClassVar[dict[str, Any]] = {"by": lambda arg: directives.choice(arg, ("module", "feature"))}

    def run(self) -> list[nodes.Node]:
        return [VerificationOverviewPlaceholder(by=self.options.get("by", "module"))]


def _link(app: Sphinx, fromdocname: str, text: str, docname: str, anchor: str = "") -> nodes.Node:
    if app.builder.format != "html" or not docname:
        return nodes.Text(text)
    uri = app.builder.get_relative_uri(fromdocname, docname) + (f"#{anchor}" if anchor else "")
    return nodes.reference("", text, refuri=uri, internal=True)


def _module_table(app: Sphinx, docname: str, needs: Any, coverage: Any) -> nodes.table:
    rows = collect_rows(needs, coverage)
    total = ModuleRow(title="All modules", docname="", maturity="", scope="")
    for row in rows:
        total += row
    table_rows = [_cells(row, _link(app, docname, row.title, row.docname)) for row in rows]
    table_rows.append(_cells(total, nodes.strong(text=total.title)))
    return _table(MODULE_HEADERS, table_rows)


def _feature_table(app: Sphinx, docname: str, needs: Any, coverage: Any) -> nodes.table:
    rows, report = collect_feature_rows(needs, coverage)
    report_doc = str(report["docname"]) if report else ""
    total = FeatureRow(title="All features", anchor="")
    for row in rows:
        total += row
    table_rows = [
        _feature_cells(
            row,
            _link(app, docname, row.title, report_doc, row.anchor),
            lambda title, doc: _link(app, docname, title, doc),
        )
        for row in rows
    ]
    table_rows.append(_feature_cells(total, nodes.strong(text=total.title), lambda title, _doc: nodes.Text(title)))
    return _table(FEATURE_HEADERS, table_rows)


def _render(app: Sphinx, doctree: nodes.document, docname: str) -> None:
    placeholders = list(doctree.findall(VerificationOverviewPlaceholder))
    if not placeholders:
        return
    needs = SphinxNeedsData(app.env).get_needs_view()
    coverage = read_coverage_summaries(app)
    for placeholder in placeholders:
        build = _feature_table if placeholder["by"] == "feature" else _module_table
        placeholder.replace_self(build(app, docname, needs, coverage))


def setup(app: Sphinx) -> dict[str, Any]:
    app.add_node(VerificationOverviewPlaceholder)
    app.add_directive("verification-overview", VerificationOverviewDirective)
    # After score_coverage (600), so its summaries are final; Needs are frozen by then.
    app.connect("doctree-resolved", _render, priority=650)
    return {"version": "0.1", "parallel_read_safe": True, "parallel_write_safe": True}
