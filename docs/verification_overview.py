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
"""One summary row per module verification report: ``.. verification-overview::``.

The figures are counted like the module verification reports of docs-as-code
(``module_verification_report.need``): the module of a ``mod_ver_report`` is its
``belongs_to`` target, the components are the module's ``includes`` with at least
one requirement in the report's ``applies_to_module_version`` scope, and status
and test coverage come from the same shared helpers. Both pages therefore agree.

The table is built once all Needs are collected (``doctree-resolved``); the
directive itself only leaves a placeholder.

Prototype: candidate for a docs-as-code template once the columns are settled.
"""

from __future__ import annotations

import html
from collections import defaultdict
from collections.abc import Iterable, Mapping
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
COMPONENT_TYPES = ("comp_req", "comp_arc_sta", "comp_arc_dyn")

# Colours of the module verification report charts.
GREEN, YELLOW, ORANGE, RED, GREY = "#37a12d", "#f5c518", "#f0a500", "#ca2828", "#b0b0b0"
# Line coverage bands of the coverage report: red below 44 %, green from 85 %.
COVERAGE_BANDS = ((85, GREEN), (44, YELLOW), (0, RED))


@dataclass
class Status:
    """Status split as in the report charts; QM ``valid`` already counts as done."""

    done: int = 0
    pending: int = 0
    invalid: int = 0

    @property
    def total(self) -> int:
        return self.done + self.pending + self.invalid

    def add(self, counts: Mapping[str, int], safety: str) -> None:
        if safety == "QM":
            self.done += counts["valid"] + counts["valid_inspected"]
        else:
            self.done += counts["valid_inspected"]
            self.pending += counts["valid"]
        self.invalid += counts["invalid"]

    def __iadd__(self, other: Status) -> Status:
        self.done += other.done
        self.pending += other.pending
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
        if wp_id not in _as_list(doc.get("realizes")):
            continue
        owners = [_base(owner) for owner in _as_list(doc.get("belongs_to"))]
        if component["id"] in owners or (not owners and slug in str(doc["id"]).replace("_", "").lower()):
            return True
    return False


def collect_rows(needs: Mapping[str, Mapping[str, Any]], coverage: Mapping[str, Mapping[str, Any]]) -> list[ModuleRow]:
    """Summarise every ``mod_ver_report`` Need, sorted by module title."""
    relevant = [_PlainLinks(n) for n in needs.values() if n["type"] in COMPONENT_TYPES]
    reqs_of: dict[str, list[Any]] = defaultdict(list)
    for need in relevant:
        if need["type"] == "comp_req":
            for component_id in need.get("satisfied_by"):
                reqs_of[component_id].append(need)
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
            for safety in SAFETY_CLASSES:
                args = (relevant, component_id, "requirements", version, req_in_report_version, safety)
                req_status = count_status_filtered(*args)
                row.req_status.add(req_status, safety)
                if safety == "QM":
                    row.reqs_qm += sum(req_status.values())
                else:
                    row.reqs_asil_b += sum(req_status.values())
                req_coverage = count_coverage_filtered(*args)
                row.req_coverage += Coverage(
                    req_coverage["fully_covered"], req_coverage["partially_covered"], req_coverage["not_covered"]
                )
                row.arc_status.add(
                    count_status_filtered(relevant, component_id, "architecture", None, req_in_report_version, safety),
                    safety,
                )
            lines = coverage.get(component_id, {}).get("lines", {})
            if lines.get("total") and lines.get("percent") is not None:
                row.lines_total += lines["total"]
                row.lines_covered += round(lines["total"] * lines["percent"] / 100)
            component = needs[component_id]
            row.workproducts_expected += len(WORKPRODUCTS)
            row.workproducts_found += sum(_workproduct_present(documents, wp, component) for wp in WORKPRODUCTS)
        rows.append(row)
    return sorted(rows, key=lambda r: r.title.lower())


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
            (status.done, GREEN, word),
            (status.pending, YELLOW, "valid, not inspected"),
            (status.invalid, RED, "invalid"),
        ],
        f"{_percent(status.done, status.total)} {word}",
    )


def _coverage_cell(row: ModuleRow) -> nodes.Node:
    if not row.lines_total:
        return nodes.Text("no data")
    percent = 100 * row.lines_covered / row.lines_total
    color = next(c for limit, c in COVERAGE_BANDS if percent >= limit)
    return _dot(f"{round(percent)}%", color)


def _workproduct_cell(row: ModuleRow) -> nodes.Node:
    found, expected = row.workproducts_found, row.workproducts_expected
    if not expected:
        return nodes.Text("—")
    color = GREEN if found == expected else (YELLOW if found else RED)
    return _dot(f"{found}/{expected}", color)


HEADERS = (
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


def _cells(row: ModuleRow, module_cell: nodes.Node) -> list[nodes.Node | str]:
    coverage = row.req_coverage
    covered_total = coverage.fully + coverage.partially + coverage.not_covered
    return [
        module_cell,
        row.maturity,
        row.scope,
        str(row.components),
        f"{row.req_status.total} ({row.reqs_asil_b} / {row.reqs_qm})",
        _status_bar(row.req_status, "done"),
        _bar(
            [
                (coverage.fully, GREEN, "fully covered"),
                (coverage.partially, ORANGE, "partially covered"),
                (coverage.not_covered, RED, "not covered"),
            ],
            f"{_percent(coverage.fully, covered_total)} fully, {_percent(coverage.partially, covered_total)} partly",
        ),
        str(row.arc_status.total),
        _status_bar(row.arc_status, "done"),
        _coverage_cell(row),
        _workproduct_cell(row),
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


def _render(app: Sphinx, doctree: nodes.document, docname: str) -> None:
    placeholders = list(doctree.findall(VerificationOverviewPlaceholder))
    if not placeholders:
        return
    needs = SphinxNeedsData(app.env).get_needs_view()
    rows = collect_rows(needs, read_coverage_summaries(app))
    total = ModuleRow(title="All modules", docname="", maturity="", scope="")
    for row in rows:
        total += row

    def module_cell(row: ModuleRow) -> nodes.Node:
        if app.builder.format != "html":
            return nodes.Text(row.title)
        uri = app.builder.get_relative_uri(docname, row.docname)
        return nodes.reference("", row.title, refuri=uri, internal=True)

    table_rows = [_cells(row, module_cell(row)) for row in rows]
    table_rows.append(_cells(total, nodes.strong(text=total.title)))
    for placeholder in placeholders:
        placeholder.replace_self(_table(table_rows))


def setup(app: Sphinx) -> dict[str, Any]:
    app.add_node(VerificationOverviewPlaceholder)
    app.add_directive("verification-overview", VerificationOverviewDirective)
    # After score_coverage (600), so its summaries are final; Needs are frozen by then.
    app.connect("doctree-resolved", _render, priority=650)
    return {"version": "0.1", "parallel_read_safe": True, "parallel_write_safe": True}
