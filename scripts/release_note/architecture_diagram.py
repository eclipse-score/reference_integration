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
"""Architecture diagram (SVG) of the reference integration for the platform release note.

Rendered by generate_release_note.py together with the skeleton; never edited by hand.
Modules and images come from known_good.json and the repository, components from the
Sphinx-Needs ``comp``/``mod`` needs of the needs.json of the docs build.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from xml.sax.saxutils import escape

import generate_release_note as grn

W = 1280
M = 40
NAVY = "#0b1f3a"
INK = "#1d2b3f"
MUTED = "#5b6b80"
FAINT = "#9aa8bb"
RELEASED = "#0f9d8a"
UNRELEASED = "#e39a2d"
NEW = "#6d4aff"
# Header bar of the S-CORE docs theme (--pst-color-secondary in docs-as-code score.css)
HEADER = "#2d1942"
HEADER_TEXT = "#d8cce6"
HEADER_FAINT = "#a996bf"
FONT = "Inter, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "'JetBrains Mono', Menlo, Consolas, monospace"

# Module maturity (DR-003-Strat, eclipse-score/score), assessed by assess_maturity().
MATURITY_COLORS = {"Release": "#1e7b34", "Preview": "#b25e00", "Experimental": "#6b7a90"}

# The v1.0 platform scope excludes these components, but their needs either
# trace to an in-scope feature or do not declare a component release scope.
# https://github.com/eclipse-score/score/pull/3497
RELEASE_SCOPE_EXCLUSIONS = {
    (1, 0): {"comp__fault_lib", "comp__fault_manager", "comp__uds_data_bridge"},
}

# Components of modules without comp/mod needs, taken by hand from the module docs; check them on a version bump.
UNDOCUMENTED_COMPONENTS = {
    # README "Overview", communication v0.7.0
    "score_communication": ["LoLa/mw::com", "Message Passing", "Shared Memory"],
    # docs/components, config_management v0.3.8
    "score_config_management": ["ConfigDaemon", "ConfigProvider"],
}


def text_width(s: str, size: float, weight: int = 400) -> float:
    return len(s) * size * (0.64 if weight >= 600 else 0.56)


def fit(s: str, size: float, weight: int, available: float, min_size: float = 11) -> tuple[str, float]:
    while size > min_size and text_width(s, size, weight) > available:
        size -= 0.5
    while len(s) > 4 and text_width(s, size, weight) > available:
        s = s[:-2] + "\u2026"
    return s, size


def wrap(s: str, size: float, weight: int, available: float) -> tuple[list[str], float]:
    """Split a too-long name into two balanced lines instead of shrinking it."""
    if text_width(s, size, weight) <= available or " " not in s:
        label, size = fit(s, size, weight, available)
        return [label], size
    words = s.split()
    cut = min(range(1, len(words)), key=lambda i: max(len(" ".join(words[:i])), len(" ".join(words[i:]))))
    lines = [" ".join(words[:cut]), " ".join(words[cut:])]
    size = min(fit(line, size, weight, available)[1] for line in lines)
    return [fit(line, size, weight, available)[0] for line in lines], size


def text(x, y, s, size=14, weight=400, fill=INK, anchor="start", family=FONT, extra=""):
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" font-weight="{weight}" '
        f'fill="{fill}" text-anchor="{anchor}" {extra}>{escape(s)}</text>'
    )


def pill(x_right, y, label, color, h=18):
    w = 12 + 7 * len(label)
    return f'<rect x="{x_right - w:.1f}" y="{y:.1f}" width="{w}" height="{h}" rx="{h / 2}" fill="{color}"/>' + text(
        x_right - w / 2, y + h / 2 + 4, label, 10, 700, "#fff", "middle", extra='letter-spacing="0.8"'
    )


def badge_width(label: str) -> float:
    return 14 + 7.4 * len(label)


def badge(x_right, y, label, color, h=16):
    """Outlined pill, so the maturity does not compete with the filled release/NEW markers."""
    w = badge_width(label)
    return (
        f'<rect x="{x_right - w:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h}" rx="{h / 2}" fill="#ffffff" '
        f'stroke="{color}" stroke-width="1.4"/>'
        + text(x_right - w / 2, y + h / 2 + 3.5, label, 9, 700, color, "middle", extra='letter-spacing="0.8"')
    )


def card_base(x, y, w, h, accent):
    return [
        f'<rect x="{x + 2:.1f}" y="{y + 4:.1f}" width="{w:.1f}" height="{h:.1f}" rx="12" '
        f'fill="{NAVY}" opacity="0.07"/>',
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="12" fill="#ffffff" stroke="#d9e1ec"/>',
        f'<rect x="{x:.1f}" y="{y:.1f}" width="6" height="{h:.1f}" rx="3" fill="{accent}"/>',
    ]


def row_card(x, y, w, h, entry: grn.Entry, is_new: bool):
    accent = RELEASED if entry.tag else UNRELEASED
    out = card_base(x, y, w, h, accent)
    version = entry.tag or entry.pin[:7]
    name = re.sub(r"\s*\(.*\)$", "", entry.name)
    label, size = fit(name, 12, 600, w - 36 - text_width(version, 10) - (40 if is_new else 0), min_size=10)
    out.append(text(x + 16, y + h / 2 + 4, label, size, 600))
    if is_new:
        out.append(pill(x + 16 + text_width(label, size, 600) + 38, y + (h - 14) / 2, "NEW", NEW, 14))
    out.append(text(x + w - 12, y + h / 2 + 4, version, 10, 400, MUTED, "end", family=MONO))
    return "\n".join(out)


def section(x, y, w, h, title_lines, subtitle="", stacked=False):
    """stacked: subtitle goes below the title (narrow columns) instead of right-aligned."""
    out = [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="18" fill="#f4f7fb" stroke="#e3e9f2"/>']
    for i, line in enumerate(title_lines):
        out.append(text(x + 24, y + 30 + i * 18, line.upper(), 12, 700, MUTED, extra='letter-spacing="1.8"'))
    if subtitle and stacked:
        out.append(text(x + 24, y + 30 + len(title_lines) * 18 + 4, subtitle, 12, 400, MUTED))
    elif subtitle:
        out.append(text(x + w - 24, y + 30, subtitle, 12, 400, MUTED, "end"))
    return "".join(out)


CHIP_H, CHIP_GAP = 22, 6


def read_needs(path: Path) -> dict[str, dict]:
    data = json.loads(path.read_text())
    versions = data["versions"]
    return versions.get(data.get("current_version", ""), next(iter(versions.values())))["needs"]


def load_components(needs: dict[str, dict], entries: list[grn.Entry], release: str) -> dict[str, list[str]]:
    """Module key -> titles of the components in the scope of the release (comp/mod needs of a needs.json)."""
    found: dict[str, dict[str, str]] = {e.key: {} for e in entries}

    def owner(need: dict) -> grn.Entry | None:
        docname = need.get("docname") or ""
        return next((e for e in entries if grn.module_docname(docname, e.key)), None)

    for need in needs.values():
        if need["type"] == "comp" and (e := owner(need)):
            found[e.key][need["id"]] = need["title"]
        elif need["type"] == "mod":
            # module descriptions can also live in score_platform, so fall back to the title
            e = owner(need) or next((e for e in entries if e.name == need["title"]), None)
            for ref in need.get("includes", []) if e else []:
                if comp := needs.get(ref.split("[")[0]):
                    found[e.key][comp["id"]] = comp["title"]
    return {
        key: sorted(
            (title for cid, title in comps.items() if in_scope(needs, needs[cid], release)),
            key=lambda t: (t.lower(), t),
        )
        or UNDOCUMENTED_COMPONENTS.get(key, [])
        for key, comps in found.items()
    }


def _version(tag: str) -> tuple[int, ...]:
    return tuple(int(p) for p in re.findall(r"\d+", tag))


def in_scope(needs: dict[str, dict], comp: dict, release: str) -> bool:
    """False if every feature requirement the component's requirements derive from is valid only after the release.

    The component requirements are the comp_req needs in the component's docs directory. A feature requirement
    without ``valid_from`` is always in scope.
    """
    if comp["id"] in RELEASE_SCOPE_EXCLUSIONS.get(_version(release)[:2], set()):
        return False
    directory = (comp.get("docname") or "").rsplit("/", 1)[0] + "/"
    valid_from = set()
    for req in needs.values():
        if req["type"] != "comp_req" or not (req.get("docname") or "").startswith(directory):
            continue
        for ref in (req.get("derived_from") or []) + (req.get("satisfied_by") or []):
            feat_req = needs.get(ref.split("[")[0])
            if feat_req and feat_req["type"] == "feat_req":
                if not feat_req.get("valid_from"):
                    return True
                valid_from.add(feat_req["valid_from"])
    return not valid_from or min(map(_version, valid_from)) <= _version(release)


def _inspected(req: dict) -> bool:
    # QM needs are not formally inspected, so valid is their final state
    return req.get("status") == "valid_inspected" or (req.get("safety") == "QM" and req.get("status") == "valid")


def declared_maturity(needs: dict[str, dict], entries: list[grn.Entry]) -> dict[str, str]:
    """Module key -> level set in the `maturity` option of the module's `mod` need."""
    result = {}
    for need in needs.values():
        level = (need.get("maturity") or "").capitalize()
        if need["type"] != "mod" or level not in MATURITY_COLORS:
            continue
        docname = need.get("docname") or ""
        e = next((e for e in entries if grn.module_docname(docname, e.key)), None)
        e = e or next((e for e in entries if e.name == need["title"]), None)
        if e:
            result[e.key] = level
    return result


def assess_maturity(needs: dict[str, dict], entries: list[grn.Entry]) -> dict[str, str]:
    """DR-003 maturity per module: the declared one, else derived, see the release-note skill."""
    declared = declared_maturity(needs, entries)
    result = {}
    for e in entries:
        if e.key in declared:
            result[e.key] = declared[e.key]
            continue
        own = [n for n in needs.values() if grn.module_docname(n.get("docname") or "", e.key)]
        has_report = (
            any(n["type"] == "mod_ver_report" for n in own)
            or bool(grn.dependable_elements(e))
            or bool(e.published_elements)
        )
        reqs = [n for n in own if n["type"] == "comp_req"]
        complete = bool(reqs) and all(n.get("fully_verifies_back") and _inspected(n) for n in reqs)
        result[e.key] = "Experimental" if not has_report else "Release" if complete else "Preview"
    return result


def chip_lines(labels: list[str], available: float) -> list[list[tuple[str, float]]]:
    lines: list[list[tuple[str, float]]] = []
    line: list[tuple[str, float]] = []
    used = 0.0
    for label in labels:
        label = fit(label, 11, 500, available - 16)[0]
        width = text_width(label, 11, 500) + 16
        if line and used + CHIP_GAP + width > available:
            lines.append(line)
            line, used = [], 0.0
        used += (CHIP_GAP if line else 0) + width
        line.append((label, width))
    return lines + [line] if line else lines


def info_width(w: float) -> float:
    """Width of the module info column of a tile; the components fill the rest."""
    return min(190.0, w * 0.45)


def component_layout(entry: grn.Entry, w: float, is_new: bool, note: str, comps: list[str]):
    """Name lines, name size and the minimum tile height (info column next to the components)."""
    info_w = info_width(w)
    lines, size = wrap(entry.name, 15, 700, info_w - 30)
    info_h = 26 + (len(lines) - 1) * (size + 4) + 20 + (14 if note else 0) + 28
    n = len(chip_lines(comps, w - info_w - 18))
    block = n * CHIP_H + (n - 1) * CHIP_GAP if n else 20
    return lines, size, max(info_h, block + 28)


def component_tile(x, y, w, h, entry: grn.Entry, is_new: bool, note: str, comps: list[str], maturity: str | None):
    accent = RELEASED if entry.tag else UNRELEASED
    out = card_base(x, y, w, h, accent)
    info_w = info_width(w)
    lines, size, _ = component_layout(entry, w, is_new, note, comps)
    for i, line in enumerate(lines):
        out.append(text(x + 18, y + 26 + i * (size + 4), line, size, 700, NAVY))
    vy = y + 26 + (len(lines) - 1) * (size + 4) + 20
    version = entry.tag or entry.pin[:7]
    out.append(text(x + 18, vy, version, 12, 700, INK if entry.tag else accent, family=MONO))
    if is_new:
        out.append(pill(x + 18 + text_width(version, 12, 700) + 46, vy - 12, "NEW", NEW, 15))
    if note:
        vy += 14
        out.append(text(x + 18, vy, note, 10, 400, FAINT, family=MONO))
    if maturity:
        out.append(badge(x + 18 + badge_width(maturity.upper()), vy + 10, maturity.upper(), MATURITY_COLORS[maturity]))
    out.append(
        f'<line x1="{x + info_w:.1f}" y1="{y + 12:.1f}" x2="{x + info_w:.1f}" y2="{y + h - 12:.1f}" stroke="#e3e9f2"/>'
    )
    rows = chip_lines(comps, w - info_w - 18)
    block = len(rows) * CHIP_H + (len(rows) - 1) * CHIP_GAP if rows else 20
    cy = y + (h - block) / 2
    for line in rows:
        cx = x + info_w + 12
        for label, cw in line:
            out.append(
                f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cw:.1f}" height="{CHIP_H}" rx="{CHIP_H / 2}" '
                f'fill="#eef3fa" stroke="#d6e0ee"/>'
            )
            out.append(text(cx + cw / 2, cy + 15, label, 11, 500, INK, "middle"))
            cx += cw + CHIP_GAP
        cy += CHIP_H + CHIP_GAP
    if not comps:
        out.append(
            text(x + info_w + 12, cy + 14, "no components documented", 11, 400, FAINT, extra='font-style="italic"')
        )
    return "\n".join(out)


def component_rows(sw: list[grn.Entry], components: dict[str, list[str]], inner_w: float, gap: float, history, origin):
    """Justified rows of up to 2 column units; modules with more than 5 components span the full row."""
    rows: list[list[tuple[grn.Entry, int]]] = [[]]
    for e in sw:
        units = 2 if len(components.get(e.key, [])) > 5 else 1
        if sum(u for _, u in rows[-1]) + units > 2:
            rows.append([])
        rows[-1].append((e, units))
    layout = []
    for row in rows:
        total = sum(u for _, u in row)
        unit_w = (inner_w - gap * (len(row) - 1)) / total
        tiles, height = [], 0.0
        for e, units in row:
            is_new, previous = history(e)
            note = f"was {previous}" if previous else ("" if is_new else f"unchanged since {origin}")
            w = unit_w * units
            comps = components.get(e.key, [])
            height = max(height, component_layout(e, w, is_new, note, comps)[2])
            tiles.append((e, w, is_new, note, comps))
        layout.append((tiles, height))
    return layout


def render(
    release: str,
    origin: str,
    date: str,
    final: bool,
    groups: dict[str, list[grn.Entry]],
    origin_groups: dict[str, list[grn.Entry]],
    ref: str | None,
    ref_label: str,
    components: dict[str, list[str]],
    maturity: dict[str, str],
) -> str:
    old = {grn.KEY_ALIASES.get(e.key, e.key): e for es in origin_groups.values() for e in es}

    def history(e: grn.Entry) -> tuple[bool, str | None]:
        o = old.get(grn.KEY_ALIASES.get(e.key, e.key))
        if o is None:
            return True, None
        return False, (o.tag or o.pin[:7]) if o.pin != e.pin else None

    sw = [e for e in groups["target_sw"] if e.key != grn.PLATFORM_MODULE]
    infra = [e for e in groups["target_sw"] if e.key == grn.PLATFORM_MODULE] + groups["tooling"]

    images = [((p.os, p.arch), p.experimental) for p in grn.PLATFORMS if grn._exists(ref, p.requires)]
    new_count = sum(history(e)[0] for e in sw + infra)

    parts: list[str] = []

    # Header with key figures
    short = ".".join(release.removeprefix("v").split(".")[:2])
    parts.append(f'<rect x="0" y="0" width="{W}" height="64" fill="{HEADER}"/>')
    title = f"S-CORE Platform v{short}"
    parts.append(text(M, 31, title, 20, 800, "#ffffff"))
    parts.append(text(M, 50, "Reference integration architecture", 12, 400, HEADER_TEXT))
    state, color = ("FINAL", RELEASED) if final else ("DRAFT", UNRELEASED)
    parts.append(pill(M + text_width(title, 20, 800) + 16 + 12 + 7 * len(state), 16, state, color, 18))
    when = f"released {date}" if final else f"planned {date}"
    parts.append(
        text(W - M, 20, f"{release}  \u00b7  {when}  \u00b7  compared to {origin}", 11, 400, HEADER_FAINT, "end")
    )
    figures = [
        (str(len(sw)), "software modules"),
        (str(sum(map(len, components.values()))), "components"),
        (str(len(infra)), "infrastructure modules"),
        (str(len(images)), "target images"),
    ]
    x = W - M
    for value, label in reversed(figures):
        w = max(text_width(label, 10) + 8, 60)
        parts.append(text(x, 42, value, 16, 800, "#ffffff", "end"))
        parts.append(text(x, 55, label, 10, 400, HEADER_TEXT, "end"))
        x -= w + 20
    top = 84.0
    side_x, side_w = float(M), 300.0
    right_x = side_x + side_w + 20
    right_w = W - M - right_x

    # Left column: platform, infrastructure & tooling, target images below
    card_h, card_gap, cards_top = 32, 6, 88
    infra_min = cards_top + len(infra) * (card_h + card_gap) - card_gap + 20
    box_h, box_gap = 44, 8
    images_h = 70 + ((len(images) + 1) // 2) * (box_h + box_gap) - box_gap + 20
    gap = 16
    comp_rows = component_rows(sw, components, right_w - 48, gap, history, origin)
    right_min = 52 + sum(h for _, h in comp_rows) + (len(comp_rows) - 1) * gap + 20
    body_h = max(infra_min + gap + images_h, right_min)

    infra_h = body_h - gap - images_h
    parts.append(
        section(side_x, top, side_w, infra_h, ["Platform, infrastructure", "& tooling"], f"{len(infra)} modules", True)
    )
    for i, e in enumerate(infra):
        y = top + cards_top + i * (card_h + card_gap)
        parts.append(row_card(side_x + 20, y, side_w - 40, card_h, e, history(e)[0]))

    y = top + infra_h + gap
    parts.append(section(side_x, y, side_w, images_h, ["Target images"], "dashed: experimental", True))
    box_w = (side_w - 48 - 12) / 2
    for i, ((os_name, arch), experimental) in enumerate(images):
        row, col = divmod(i, 2)
        x = side_x + 24 + col * (box_w + 12)
        by = y + 70 + row * (box_h + box_gap)
        dash = ' stroke-dasharray="5 4"' if experimental else ""
        parts.append(
            f'<rect x="{x:.1f}" y="{by:.1f}" width="{box_w:.1f}" height="{box_h}" rx="10" fill="#ffffff" '
            f'stroke="#9fb1c9"{dash}/>'
        )
        label, size = fit(os_name, 12, 700, box_w - 12, min_size=10)
        parts.append(text(x + box_w / 2, by + 19, label, size, 700, NAVY, "middle"))
        parts.append(text(x + box_w / 2, by + 35, arch, 10, 400, MUTED, "middle", family=MONO))

    # Right column: integrated software modules, info next to the components
    parts.append(section(right_x, top, right_w, body_h, ["Integrated software modules"], f"{len(sw)} modules"))
    extra = (body_h - right_min) / len(comp_rows)
    y = top + 52
    for tiles, h in comp_rows:
        x = right_x + 24
        for e, w, is_new, note, comps in tiles:
            parts.append(component_tile(x, y, w, h + extra, e, is_new, note, comps, maturity.get(e.key)))
            x += w + gap
        y += h + extra + gap
    y = top + body_h + 20

    # Legend
    x = float(M)
    for color, label in ((RELEASED, "released (tag)"), (UNRELEASED, "unreleased (commit pin)")):
        parts.append(f'<rect x="{x:.1f}" y="{y + 2:.1f}" width="14" height="14" rx="3" fill="{color}"/>')
        parts.append(text(x + 22, y + 14, label, 12, 400, MUTED))
        x += 40 + text_width(label, 12)
    parts.append(pill(x + 40, y, "NEW", NEW))
    parts.append(text(x + 48, y + 14, f"new since {origin}  ({new_count})", 12, 400, MUTED))
    x += 48 + text_width(f"new since {origin}  ({new_count})", 12) + 24
    parts.append(text(x, y + 14, f"was \u2026 = version in {origin}", 12, 400, MUTED, family=FONT))
    parts.append(
        text(W - M, y + 14, f"generated from known_good.json @ {ref_label}", 11, 400, FAINT, "end", family=MONO)
    )
    y += 26
    if any(e.key in maturity for e in sw):
        label = "Module maturity (DR-003):"
        parts.append(text(M, y + 12, label, 12, 400, MUTED))
        x = M + text_width(label, 12) + 14
        for level, color in MATURITY_COLORS.items():
            count = sum(maturity.get(e.key) == level for e in sw)
            x += badge_width(level.upper())
            parts.append(badge(x, y, level.upper(), color))
            parts.append(text(x + 8, y + 12, f"({count})", 12, 400, MUTED))
            x += 8 + text_width(f"({count})", 12) + 18
        y += 26
    y += 10

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {y:.0f}" width="{W}" height="{y:.0f}" '
        f'role="img" aria-label="S-CORE v{short} reference integration architecture">'
        f'<rect width="{W}" height="{y:.0f}" fill="#ffffff"/>' + "\n".join(parts) + "</svg>"
    )
