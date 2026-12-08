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
"""Collect the evidence for the platform-level "Changes to the Platform" chapter.

Platform-level means: changes of this repository (reference_integration), and
module changes that matter for integrators. The latter come from the modules' own
release notes (their "breaking" and "new features" sections) together with hints
where this repository uses an affected flag, label or target. Detailed per-module
PR lists are only produced on request (``--module-prs``).

Examples:
    python3 scripts/release_note/collect_changes.py --release v0.9.0 --origin v0.8.0 --output changes.md
    python3 scripts/release_note/collect_changes.py --release v0.10.0 --origin v0.9.0 --module-prs --module score_logging
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import generate_release_note as grn

API = "https://api.github.com"

BOT_AUTHORS = ("[bot]", "dependabot", "renovate", "eclipse-score-bot")
NOISE_TITLE = re.compile(r"^(chore|build|ci)\(deps\)|\bbump\b|update dependency|^update .* to v?\d", re.I)
BREAKING_TITLE = re.compile(r"^\w+(\([^)]*\))?!:|\bbreaking\b", re.I)
FEATURE_TITLE = re.compile(r"^(feat|feature)(\([^)]*\))?:|^add(ed)?\b|^introduce|^implement|^support", re.I)
CLOSES = re.compile(r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#(\d+)", re.I)
RELEASE_NOTES_DIR = "docs/s_core_v_1/releases/"


def api(path: str, params: dict[str, Any] | None = None) -> Any:
    url = f"{API}{path}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    if token := os.environ.get("GITHUB_TOKEN") or os.environ.get("GITHUB_PAT"):
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def paged(path: str, params: dict[str, Any] | None = None, key: str | None = None) -> list[Any]:
    items: list[Any] = []
    for page in range(1, 30):
        data = api(path, {**(params or {}), "per_page": 100, "page": page})
        batch = data[key] if key else data
        items += batch
        if len(batch) < 100:
            break
    return items


@dataclass
class Issue:
    number: int
    title: str
    labels: list[str]
    url: str


@dataclass
class PullRequest:
    number: int
    title: str
    labels: list[str]
    author: str
    url: str
    body: str
    issues: list[Issue] = field(default_factory=list)

    @property
    def is_noise(self) -> bool:
        return any(b in self.author.lower() for b in BOT_AUTHORS) or bool(NOISE_TITLE.search(self.title))

    @property
    def kind(self) -> str:
        labels = " ".join(self.labels).lower() + " " + " ".join(l for i in self.issues for l in i.labels).lower()
        if "breaking" in labels or BREAKING_TITLE.search(self.title) or "BREAKING CHANGE" in self.body:
            return "breaking"
        if re.search(r"feature|enhancement|\bfeat\b", labels) or FEATURE_TITLE.search(self.title):
            return "feature"
        return "other"


def repo_slug(repo_url: str) -> str:
    return repo_url.removeprefix("https://github.com/")


def ref_date(slug: str, ref: str) -> str:
    return api(f"/repos/{slug}/commits/{ref}")["commit"]["committer"]["date"]


def merged_pulls(slug: str, start: str, end: str) -> list[dict]:
    """Closed PRs merged in [start, end]; sorted by update time so paging stops once PRs predate the window."""
    found: list[dict] = []
    for page in range(1, 60):
        batch = api(
            f"/repos/{slug}/pulls",
            {"state": "closed", "sort": "updated", "direction": "desc", "per_page": 100, "page": page},
        )
        found += [p for p in batch if p.get("merged_at") and start <= p["merged_at"] <= end]
        if len(batch) < 100 or batch[-1]["updated_at"] < start:
            break
    return found


def load_issue(slug: str, number: int) -> Issue | None:
    try:
        data = api(f"/repos/{slug}/issues/{number}")
    except urllib.error.HTTPError:
        return None
    return Issue(number, data["title"], [l["name"] for l in data["labels"]], data["html_url"])


def collect_prs(slug: str, base: str, head: str) -> list[PullRequest]:
    prs = []
    for data in sorted(merged_pulls(slug, ref_date(slug, base), ref_date(slug, head)), key=lambda p: p["merged_at"]):
        pr = PullRequest(
            data["number"],
            data["title"],
            [l["name"] for l in data["labels"]],
            data["user"]["login"],
            data["html_url"],
            data.get("body") or "",
        )
        for issue_number in dict.fromkeys(int(n) for n in CLOSES.findall(pr.body)):
            if issue := load_issue(slug, issue_number):
                pr.issues.append(issue)
        prs.append(pr)
    return prs


def collect_prs_by_commits(slug: str, base: str, head: str) -> list[PullRequest]:
    """PRs of a small repository via the commit range (squash commits end in "(#N)")."""
    numbers: dict[int, None] = {}
    for commit in paged(f"/repos/{slug}/compare/{base}...{head}", key="commits"):
        subject = commit["commit"]["message"].splitlines()[0]
        if match := re.search(r"\(#(\d+)\)\s*$", subject):
            numbers.setdefault(int(match.group(1)))
    prs = []
    for number in numbers:
        try:
            data = api(f"/repos/{slug}/pulls/{number}")
        except urllib.error.HTTPError:
            continue
        pr = PullRequest(
            number,
            data["title"],
            [l["name"] for l in data["labels"]],
            data["user"]["login"],
            data["html_url"],
            data.get("body") or "",
        )
        for issue_number in dict.fromkeys(int(n) for n in CLOSES.findall(pr.body)):
            if issue := load_issue(slug, issue_number):
                pr.issues.append(issue)
        prs.append(pr)
    return prs


def closed_issues(slug: str, base: str, head: str, linked: set[int]) -> list[Issue]:
    start, end = ref_date(slug, base), ref_date(slug, head)
    issues = paged(f"/repos/{slug}/issues", {"state": "closed", "since": start})
    return [
        Issue(i["number"], i["title"], [l["name"] for l in i["labels"]], i["html_url"])
        for i in issues
        if "pull_request" not in i and start <= i["closed_at"] <= end and i["number"] not in linked
    ]


def _line(pr: PullRequest, with_body: bool) -> str:
    labels = f" [{', '.join(pr.labels)}]" if pr.labels else ""
    text = f"- #{pr.number} {pr.title}{labels} ({pr.url})"
    for issue in pr.issues:
        issue_labels = f" [{', '.join(issue.labels)}]" if issue.labels else ""
        text += f"\n    - closes #{issue.number} {issue.title}{issue_labels} ({issue.url})"
    if with_body and pr.body.strip():
        excerpt = re.sub(r"\s+", " ", re.sub(r"<!--.*?-->", "", pr.body, flags=re.S)).strip()[:240]
        if excerpt:
            text += f"\n    - body: {excerpt}"
    return text


def render_module(name: str, slug: str, base: str, head: str, own_repo: bool = False) -> str:
    """own_repo: this repository; every PR is listed (version bumps and tooling updates are platform-level here)."""
    prs = collect_prs_by_commits(slug, base, head) if own_repo else collect_prs(slug, base, head)
    relevant = prs if own_repo else [p for p in prs if not p.is_noise]
    out = [
        f"## {name}: {base} -> {head} ({slug}, {len(prs)} merged PRs, {len(prs) - len(relevant)} bot/dependency PRs omitted)",
        "",
    ]
    for kind, title in (
        ("breaking", "Breaking candidates"),
        ("feature", "Feature candidates"),
        ("other", "Other merged PRs"),
    ):
        group = [p for p in relevant if p.kind == kind]
        out += [f"### {title} ({len(group)})"] + [_line(p, with_body=kind != "other") for p in group] + [""]
    linked = {i.number for p in prs for i in p.issues}
    extra = closed_issues(slug, base, head, linked)
    out += [f"### Closed issues in the release window, not linked to a PR ({len(extra)})"]
    out += [
        f"- #{i.number} {i.title}" + (f" [{', '.join(i.labels)}]" if i.labels else "") + f" ({i.url})" for i in extra
    ]
    return "\n".join(out) + "\n"


SECTION_HEADING = re.compile(r"^(#{2,4})\s+(.*?)\s*$", re.M)
WANTED_SECTION = re.compile(
    r"breaking|deprecat|incompatible|new feature|features|public api|api changes|removed|migration|upgrade", re.I
)
# Release texts without such sections (e.g. GitHub's generated "What's Changed" list) still name these items.
CANDIDATE_LINE = re.compile(
    r"breaking|deprecat|\bremov|\brenam|incompatib|no longer|\bfeat\b|feat\(|new feature|adds? support|introduc", re.I
)
# One entry of GitHub's generated "What's Changed" list; that list is the scope of a release.
SCOPE_PR = re.compile(r"^[*-]\s+(.+?) by @(\S+) in (https://github\.com/\S+?/pull/\d+)\s*$", re.M)
# Skip criteria of the Baselibs release-notes skill, applied to the PR title only; they are hints, not verdicts.
SKIP_HINTS = [
    (re.compile(r"^(ci|build\(ci\)|chore\(ci\))\b|\bworkflows?\b|github actions?|\bci:", re.I), "CI/workflow"),
    (re.compile(r"^docs?\b|^docs?\(|documentation|requirements?\b|readme|traceability", re.I), "docs/requirements"),
    (re.compile(r"visibility", re.I), "Bazel visibility"),
]
REVERT_TITLE = re.compile(r"^revert|\brestore|\bre-?add|\bre-?introduc|\bbring back|\bundo\b", re.I)
# Files most PRs touch; an overlap there does not hint at a later change of the same behaviour.
OVERLAP_IGNORED = re.compile(
    r"^\.(github|vscode)/|(^|/)docs/|\.(md|rst)$|(^|/)(MODULE\.bazel\.lock|Cargo\.lock|CHANGELOG[^/]*)$"
    r"|^(MODULE\.bazel|BUILD(\.bazel)?|\.bazelrc|\.clang-tidy)$"
)
IMPACT_PATHS = [
    "known_good.json",
    ".bazelrc",
    "bazel_common",
    "patches",
    "images",
    "showcases",
    "MODULE.bazel",
    "feature_integration_tests",
    "platform_integration_tests",
]


def release_sections(body: str) -> list[tuple[str, str]]:
    """(heading, text) of the breaking / new-feature sections of a GitHub release body."""
    marks = list(SECTION_HEADING.finditer(body))
    sections = []
    for i, mark in enumerate(marks):
        if WANTED_SECTION.search(mark.group(2)):
            end = marks[i + 1].start() if i + 1 < len(marks) else len(body)
            sections.append((mark.group(2), body[mark.end() : end].strip()))
    return sections


def candidate_lines(body: str, sections: list[tuple[str, str]]) -> list[str]:
    """List items outside the wanted sections and the PR list that look like a feature or a breaking change."""
    covered = "\n".join(text for _, text in sections)
    lines = (line.strip() for line in body.splitlines())
    return [
        l
        for l in lines
        if l.startswith(("-", "*")) and CANDIDATE_LINE.search(l) and l not in covered and not SCOPE_PR.match(l)
    ][:30]


def skip_hint(title: str, author: str) -> str | None:
    if any(b in author.lower() for b in BOT_AUTHORS) or NOISE_TITLE.search(title):
        return "dependency bump"
    if re.match(r"revert", title, re.I):
        return None  # may undo a breaking change or a feature of an earlier release in the range
    return next((reason for pattern, reason in SKIP_HINTS if pattern.search(title)), None)


@dataclass
class ScopePR:
    tag: str
    title: str
    author: str
    url: str
    skip: str | None
    files: frozenset[str] = frozenset()

    @property
    def number(self) -> str:
        return "#" + self.url.rsplit("/", 1)[-1]


def pr_files(url: str) -> frozenset[str]:
    """Changed files of a PR (old and new path of renames), without the files in OVERLAP_IGNORED."""
    owner, repo, _, number = url.removeprefix("https://github.com/").split("/")[:4]
    try:
        files = paged(f"/repos/{owner}/{repo}/pulls/{number}/files")
    except urllib.error.HTTPError:
        return frozenset()
    paths = {f["filename"] for f in files} | {f["previous_filename"] for f in files if f.get("previous_filename")}
    return frozenset(p for p in paths if not OVERLAP_IGNORED.search(p))


def release_scope(body: str, tag: str) -> list[ScopePR]:
    """Every PR of the release's "What's Changed" list, PRs to review first, then those with a skip hint."""
    prs = [ScopePR(tag, t, a, u, skip_hint(t, a)) for t, a, u in dict.fromkeys(SCOPE_PR.findall(body))]
    for pr in prs:
        if pr.skip != "dependency bump":
            pr.files = pr_files(pr.url)
    return [p for p in prs if not p.skip] + [p for p in prs if p.skip]


def scope_lines(prs: list[ScopePR], later: dict[str, list[ScopePR]], old_ref: str, new_ref: str) -> list[str]:
    """Scope PRs; a review PR whose files are changed again in the range gets the follow-ups and the net diff."""
    lines = []
    for pr in prs:
        if pr.skip:
            lines.append(f"- skip? ({pr.skip}) {pr.title} ({pr.url})")
            continue
        mark = " (revert/restore, check the net effect)" if REVERT_TITLE.search(pr.title) else ""
        lines.append(f"- review{mark}: {pr.title} (@{pr.author}, {pr.url})")
        if follow_ups := later.get(pr.url):
            shared = sorted(set().union(*(pr.files & q.files for q in follow_ups)))
            lines.append(
                "    - same files changed again in a later release: "
                + ", ".join(f"{q.number} ({q.tag})" for q in follow_ups[:10])
                + (f" (+{len(follow_ups) - 10} more)" if len(follow_ups) > 10 else "")
            )
            shown = " ".join(shared[:10]) + (" ..." if len(shared) > 10 else "")
            lines.append(f"    - net diff: `git diff {old_ref}..{new_ref} -- {shown}`")
    return lines


def follow_ups(scopes: list[list[ScopePR]]) -> dict[str, list[ScopePR]]:
    """Review PR url -> PRs of a later release of the range that change one of its files.

    Later releases only: the release text of the same release already shows the net effect of that release.
    """
    result: dict[str, list[ScopePR]] = {}
    for i, scope in enumerate(scopes):
        for pr in (p for p in scope if not p.skip and p.files):
            hits = [q for s in scopes[i + 1 :] for q in s if q.files & pr.files]
            if hits:
                result[pr.url] = hits
    return result


def impact_hints(text: str, module_key: str) -> list[str]:
    """Lines in this repository that mention an identifier named in backticks and belong to the module."""
    short = module_key.removeprefix("score_")
    hints = []
    seen: set[tuple[str, str]] = set()
    for token in dict.fromkeys(re.findall(r"`([^`\s]{8,})`", text)):
        if not re.search(r"[/:_.-]", token):
            continue  # plain words like `result` match everywhere
        needles = {token, re.split(r"[:/]", token)[-1]} if re.search(r"[:/]", token) else {token}
        for needle in (n for n in needles if len(n) >= 8):
            result = subprocess.run(
                ["git", "grep", "-n", "-F", "-I", needle, "--", *IMPACT_PATHS],
                cwd=grn.REPO_ROOT,
                capture_output=True,
                text=True,
            )
            for line in result.stdout.splitlines():
                path = line.split(":", 1)[0]
                if (
                    short in line.lower() and (needle, path) not in seen
                ):  # one hint per file, line must concern this module
                    seen.add((needle, path))
                    hints.append(f"`{needle}` is used in {line[:160]}")
    return hints[:8]


def render_release_notes(name: str, slug: str, old: grn.Entry, new: grn.Entry) -> str:
    """Release notes of every module release since the origin pin (same range as the module tables)."""
    tags = grn.releases_between(old, new)
    out = [
        f"## {name}: {old.version_label} -> {new.version_label} ({slug}), module release notes",
        "",
        f"Net diff of the range: {new.repo_url}/compare/{old.ref}...{new.ref}",
        "",
    ]
    if not tags:
        out += ["No releases in this range.", ""]
    releases = [api(f"/repos/{slug}/releases/tags/{tag}") for tag in tags]
    scopes = [release_scope(r.get("body") or "", tag) for tag, r in zip(tags, releases)]
    later = follow_ups(scopes)
    for tag, release, scope_prs in zip(tags, releases, scopes):
        out += [f"### {tag} ({(release.get('published_at') or '')[:10]}, {release['html_url']})", ""]
        body = release.get("body") or ""
        sections = release_sections(body)
        candidates = candidate_lines(body, sections)
        scope = scope_lines(scope_prs, later, old.ref, new.ref)
        if not sections and not candidates and not scope:
            out += ["No breaking/new-feature items and no PR list found in the release text.", ""]
        for heading, text in sections:
            out += [f"#### {heading}", text, ""]
            if re.search(r"breaking|deprecat|incompatible|removed|api", heading, re.I):
                out += [f"- impact hint: {hint}" for hint in impact_hints(text, new.key)] + [""]
        if candidates:
            out += ["#### Candidate lines (outside the sections above)", *candidates, ""]
            out += [f"- impact hint: {hint}" for hint in impact_hints("\n".join(candidates), new.key)] + [""]
        if scope:
            reviewed = sum(not pr.skip for pr in scope_prs)
            out += [f'#### Release scope: {len(scope_prs)} PRs of "What\'s Changed", {reviewed} to review', *scope, ""]
        else:
            out += ["#### Release scope: no PR list in the release text, scope cannot be determined", ""]
    return "\n".join(out)


def render_direct_commits(base: str, head: str) -> str:
    """Commits of this repository without a PR, e.g. pushed directly to the release candidate branch."""
    log = grn._git("log", "--no-merges", "--reverse", "--format=%H%x09%s", f"{base}..{head}")
    out = []
    for sha, subject in (line.split("\t", 1) for line in log.splitlines()):
        if re.search(r"\(#\d+\)\s*$", subject):
            continue  # squash-merged PR, listed above
        files = grn._git("diff-tree", "--no-commit-id", "--name-only", "-r", sha).split()
        if all(f.startswith(RELEASE_NOTES_DIR) for f in files):
            continue  # the release note itself
        shown = ", ".join(files[:10]) + (f" (+{len(files) - 10} more)" if len(files) > 10 else "")
        url = f"https://github.com/eclipse-score/{grn.RELEASE_REPO}/commit/{sha}"
        out.append(f"- {sha[:10]} {subject} ({url})\n    - files: {shown}")
    heading = f"## Reference integration: commits without PR {base} -> {head[:10]} ({len(out)})"
    return "\n".join([heading, "", *out] if out else [heading, "", "None."]) + "\n"


def render_removed_files(base: str, head: str) -> str:
    """Files of this repository deleted or renamed between the two refs, per directory (breaking candidates)."""
    result = subprocess.run(
        ["git", "diff", "--name-status", "-M", "--diff-filter=DR", base, head, "--", ".", ":!docs", ":!patches"],
        cwd=grn.REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    groups: dict[str, int] = {}
    for parts in (line.split("\t") for line in result.stdout.splitlines()):
        old_dir = os.path.dirname(parts[1]) or "."
        label = (
            f"renamed {old_dir} -> {os.path.dirname(parts[2]) or '.'}"
            if parts[0].startswith("R")
            else f"removed from {old_dir}"
        )
        if parts[0].startswith("R") and label.endswith(f"-> {old_dir}"):
            label = f"renamed within {old_dir}"
        groups[label] = groups.get(label, 0) + 1
    out = [f"## Reference integration: removed or renamed files {base} -> {head} (without docs/ and patches/)", ""]
    out += [f"- {label} ({count} files)" for label, count in groups.items()] or ["None."]
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--release", required=True)
    parser.add_argument("--origin", required=True)
    parser.add_argument(
        "--module", action="append", help="Restrict module sections to these known_good keys (repeatable)"
    )
    parser.add_argument(
        "--module-prs",
        action="store_true",
        help="Also list the merged PRs of each changed module (slow, large modules have hundreds)",
    )
    parser.add_argument("--include-infra", action="store_true", help="Also cover the Associated Infrastructure Modules")
    parser.add_argument(
        "--known-good-ref",
        help="Git ref for known_good.json and the evidence of this repository (default: release tag if it exists, else HEAD; must be pushed)",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    ref = args.known_good_ref or (args.release if grn._tag_exists(args.release) else "HEAD")
    current = {e.key: (g, e) for g, es in grn.collect(grn.load_known_good(ref)).items() for e in es}
    previous = {e.key: e for es in grn.collect(grn.load_known_good(args.origin)).values() for e in es}

    sections = []
    ref_slug = f"eclipse-score/{grn.RELEASE_REPO}"
    # One commit for all evidence of this repository, the same one known_good.json is read from.
    head = grn._git("rev-parse", f"{ref}^{{commit}}").strip()
    sections.append(render_module("Reference integration", ref_slug, args.origin, head, own_repo=True))
    sections.append(render_direct_commits(args.origin, head))
    sections.append(render_removed_files(args.origin, head))

    renamed_from = {new: old for old, new in grn.KEY_ALIASES.items()}
    for key, (group, entry) in current.items():
        if args.module and key not in args.module:
            continue
        if group == "tooling" and not args.include_infra:
            continue
        old = previous.get(key) or previous.get(renamed_from.get(key, ""))
        slug = repo_slug(entry.repo_url)
        if old is None:
            sections.append(f"## {entry.name}: newly integrated at {entry.version_label} ({slug})\n")
            continue
        if old.key != key:
            sections.append(f"## {entry.name}: RENAMED from `{old.key}` to `{key}` (breaking for integrators)\n")
        if old.pin != entry.pin:
            sections.append(render_release_notes(entry.name, slug, old, entry))
            if args.module_prs:
                sections.append(render_module(entry.name, slug, old.ref, entry.ref))
    for key, old in previous.items():
        if (
            key not in current
            and not (key in grn.KEY_ALIASES and grn.KEY_ALIASES[key] in current)
            and (not args.module or key in args.module)
        ):
            sections.append(f"## {old.name}: removed from the platform (was {old.version_label})\n")

    text = "\n".join(sections)
    if args.output:
        args.output.write_text(text)
    else:
        print(text)


if __name__ == "__main__":
    main()
