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
"""Generate the deterministic skeleton of an S-CORE platform release note.

Everything that can be derived from ``known_good.json`` (platform scope and the
module tables) is rendered here. Narrative sections are emitted as
``.. AI-FILL: ...`` comments that the release-note agent replaces.

Examples:
    # Skeleton for an already tagged release (known_good.json is read from the tag)
    python3 scripts/release_note/generate_release_note.py --release v0.8.0 --origin v0.7.0

    # Skeleton for an upcoming release, run on its release candidate branch (known_good.json of the checkout)
    python3 scripts/release_note/generate_release_note.py --release v0.10.0 --origin v0.9.0

    # Module version changes between the two releases
    python3 scripts/release_note/generate_release_note.py --release v0.8.0 --origin v0.7.0 --changes

The release date is the due date of the milestone ``v<major>.<minor>`` in the
eclipse-score/score repository.

The skeleton embeds an architecture diagram that is rendered from scratch on every
run (``architecture_diagram.py``) to ``docs/releases/_assets/architecture_v<X>_<Y>.svg``.
Its components come from the needs.json of the checkout, built with ``bazel build //:needs_json_file``.
"""

from __future__ import annotations

import argparse
import functools
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ORG_URL = "https://github.com/eclipse-score"
RELEASE_REPO = "reference_integration"
# Repository whose milestones v<major>.<minor> carry the planned platform release dates.
MILESTONE_REPO = "score"

# known_good.json group -> section title; score_platform is moved from "tooling" to "target_sw".
PLATFORM_MODULE = "score_platform"
SECTIONS = {
    "target_sw": "Integrated Software Modules",
    "tooling": "Associated Infrastructure Modules",
}

# Module verification reports are linked from the current docs tree (same convention as the platform report).
VERIFICATION_INDEX = "docs/verification_report/modules/index.rst"
# Docs sections the modules are mounted in, see DOCS_SECTION_BY_GROUP in update_module_from_known_good.py.
MODULE_DOC_SECTIONS = ("modules/functional_modules", "modules/process_methods_tools")
# Modules that publish their verification evidence as dependable elements (with L.O.B.S.T.E.R. traceability
# reports) in their own versioned docs instead of an S-CORE module verification report: key -> docs URL of a tag.
MODULE_DOCS = {
    "score_communication": "https://eclipse-score.github.io/communication/{tag}/",
}
# Dependable element name -> label in the table, also the display order; other elements keep their name.
DEPENDABLE_ELEMENT_LABELS = {
    "mw_com": "LoLa (mw::com)",
    "dependable_element_message_passing": "Message Passing",
    "dependable_element_memory_shared": "Shared Memory",
}
DEPENDABLE_ELEMENT_TITLE = "Dependable element: "
# A known_good.json "version" of this form is a commit hash, anything else a release version.
COMMIT_HASH = re.compile(r"^[0-9a-fA-F]{7,40}$")
# Module maturity classification shown in the architecture diagram.
DR_003_URL = "https://github.com/eclipse-score/score/blob/main/docs/design_decisions/strategy/DR-003-strat.md"
EMPTY_CELL = "---"
# Architecture diagram of the note; components come from the Sphinx-Needs of the checkout's docs.
DIAGRAM_DIR = "docs/releases/_assets"
# Share of the content width, so that the whole diagram fits on screen.
DIAGRAM_WIDTH = "50%"
NEEDS_TARGET = "//:needs_json_file"
# Old module names in earlier known_good.json versions -> current name used in the docs tree.
KEY_ALIASES = {"score_lifecycle_health": "score_lifecycle", "score_process": "score_process_description"}

# (path, heading or None) of a how-to document; candidates are tried in order.
HowTo = tuple[str, "str | None"]


@dataclass(frozen=True)
class Platform:
    """One row of the Images table and one tile of the diagram's target images."""

    os: str
    arch: str
    requires: str  # path that must exist at the release ref, else the platform is not part of the release
    comment: str
    assets: tuple[str, ...] = ()  # GitHub release assets, built by `workflow` when the release is created
    workflow: str = ""
    build: tuple[HowTo, ...] = ()  # Artifacts column of a platform without assets
    links: tuple[tuple[str, tuple[HowTo, ...]], ...] = ()  # (label, how-to candidates), appended to the comment
    experimental: bool = False

    @property
    def name(self) -> str:
        return f"{self.os} {self.arch}" + (" (Experimental)" if self.experimental else "")


# Its release-publish job uploads the assets that the platform workflows build.
PIPELINE_WORKFLOW = ".github/workflows/unified_workflow.yml"
LINUX_WORKFLOW = ".github/workflows/build_and_test_linux_target.yml"
LINUX_COMMENT = (
    "Two archives: the S-CORE platform components and the showcases. Unpack both into ``/`` and run "
    "``/showcases/bin/cli --examples all``; CI runs them on stock Ubuntu 24.04 and Debian 12."
)
QNX_COMMENT = "Not published: the image is built with the licensed QNX SDP 8.0."
QNX_BUILD = (("README.md", "Build and deploy showcases on Raspberry Pi (QNX aarch64)"),)
QNX_QEMU = ("Run in QEMU", (("README.md", "Run in QEMU (development and testing)"),))
PLATFORMS = [
    Platform(
        "Linux",
        "x86_64",
        LINUX_WORKFLOW,
        LINUX_COMMENT,
        assets=("score-platform-linux-x86_64.tar.gz", "score-showcases-linux-x86_64.tar.gz"),
        workflow=LINUX_WORKFLOW,
        links=(("Install and run", (("deploy/README.md", "Release downloads: layer 2 and layer 3 separately"),)),),
    ),
    Platform(
        "Linux",
        "aarch64",
        LINUX_WORKFLOW,
        LINUX_COMMENT + " Also for Raspberry Pi OS (64-bit).",
        assets=("score-platform-linux-aarch64.tar.gz", "score-showcases-linux-aarch64.tar.gz"),
        workflow=LINUX_WORKFLOW,
        links=(
            ("Install and run", (("deploy/README.md", "Release downloads: layer 2 and layer 3 separately"),)),
            ("Raspberry Pi", (("deploy/README.md", "Linux aarch64, e.g. Raspberry Pi 4"),)),
        ),
    ),
    Platform(
        "QNX 8.0",
        "x86_64",
        "images/qnx_x86_64",
        QNX_COMMENT + " Same steps as for aarch64 with ``--config=qnx-x86_64`` and ``//images/qnx_x86_64``; "
        "QEMU needs bridge networking.",
        build=QNX_BUILD,
        links=(QNX_QEMU, ("QEMU networking", (("runners/qemu_x86_64/README.md", None),))),
    ),
    Platform(
        "QNX 8.0",
        "aarch64",
        "images/qnx_aarch64",
        QNX_COMMENT + " Runs in QEMU (user-mode networking, SSH on port 2222) or on a Raspberry Pi 4/5.",
        build=QNX_BUILD,
        links=(QNX_QEMU, ("Raspberry Pi", (("README.md", "Flash QNX on Raspberry Pi"),))),
    ),
    Platform(
        "Red Hat AutoSD",
        "x86_64",
        "images/autosd",
        "QEMU image (qcow2) with the showcases, and the platform and showcases archives built for AutoSD.",
        assets=(
            "eclipse-autosd-bootc-qemu-x86_64.qcow2.xz",
            "score-platform-autosd-x86_64.tar.gz",
            "score-showcases-autosd-x86_64.tar.gz",
        ),
        workflow=".github/workflows/build_and_test_autosd.yml",
        links=(("Operating system integrations", (("README.md", "Operating system integrations"),)),),
        experimental=True,
    ),
    Platform(
        "Red Hat AutoSD",
        "aarch64",
        "images/autosd",
        "QEMU image (qcow2) with the showcases, and the platform and showcases archives built for AutoSD.",
        assets=(
            "eclipse-autosd-bootc-qemu-aarch64.qcow2.xz",
            "score-platform-autosd-aarch64.tar.gz",
            "score-showcases-autosd-aarch64.tar.gz",
        ),
        workflow=".github/workflows/build_and_test_autosd.yml",
        links=(("Operating system integrations", (("README.md", "Operating system integrations"),)),),
        experimental=True,
    ),
    Platform(
        "EB corbos Linux",
        "aarch64",
        "images/ebclfsa_aarch64",
        "Platform and showcases archives built for Elektrobit corbos Linux for Safety Applications.",
        assets=("score-platform-eb-aarch64.tar.gz", "score-showcases-eb-aarch64.tar.gz"),
        workflow=".github/workflows/build_and_test_ebclfsa.yml",
        links=(("Build and run", (("images/ebclfsa_aarch64/README.md", None),)),),
        experimental=True,
    ),
]
# Architecture part of an asset name; workflows write it as a matrix or shell variable.
ARCH_IN_ASSET = re.compile(r"x86_64|aarch64")
ARCH_IN_WORKFLOW = r"(?:x86_64|aarch64|\$\{\{\s*matrix\.\w+\s*\}\}|\$\{?\w+\}?)"


@dataclass
class Entry:
    key: str
    name: str
    repo_url: str
    tag: str | None  # release tag the pin resolves to, None if unreleased
    ref: str  # tag or commit used for the source link
    pin: str  # version or hash as written in known_good.json
    verification_doc: str | None = None  # absolute Sphinx doc path of the module verification report
    at_tag: str | None = None  # tag on the pinned commit of a hash pin; only bounds the release range
    # Dependable element docs that reference_integration publishes itself (known_good.json metadata).
    published_elements: tuple[str, ...] = ()

    @property
    def source_url(self) -> str:
        return f"{self.repo_url}/tree/{self.ref}"

    @property
    def release_notes_url(self) -> str | None:
        return f"{self.repo_url}/releases/tag/{self.tag}" if self.tag else None

    @property
    def version_label(self) -> str:
        return self.tag if self.tag else f"{self.pin[:7]} (unreleased)"


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO_ROOT, check=True, capture_output=True, text=True).stdout


def _tag_exists(tag: str) -> bool:
    cmd = ["git", "rev-parse", "-q", "--verify", f"refs/tags/{tag}"]
    return subprocess.run(cmd, cwd=REPO_ROOT, stdout=subprocess.DEVNULL).returncode == 0


def load_known_good(ref: str | None) -> dict:
    text = _git("show", f"{ref}:known_good.json") if ref else (REPO_ROOT / "known_good.json").read_text()
    return json.loads(text)


def remote_tags(repo: str, cache: dict[str, dict[str, str]]) -> dict[str, str]:
    """Map tag name -> commit sha (peeled for annotated tags)."""
    if repo not in cache:
        out = subprocess.run(
            ["git", "ls-remote", "--tags", repo], check=True, capture_output=True, text=True, timeout=60
        ).stdout
        tags: dict[str, str] = {}
        for line in out.splitlines():
            sha, ref = line.split("\t")
            name = ref.removeprefix("refs/tags/")
            if name.endswith("^{}"):
                tags[name[:-3]] = sha
            else:
                tags.setdefault(name, sha)
        cache[repo] = tags
    return cache[repo]


def _version_key(tag: str) -> tuple[int, ...]:
    return tuple(int(p) for p in re.findall(r"\d+", tag))


@functools.cache
def _contains(slug: str, ref: str, tag: str) -> bool:
    """True if the commit ref contains the tag commit (GitHub compare: ref is ahead of or identical to tag)."""
    return _github_get(f"/repos/{slug}/compare/{tag}...{ref}")["status"] in ("ahead", "identical")


@functools.cache
def _github_releases(slug: str) -> tuple[str, ...]:
    """Tag names of the published (non-draft) GitHub releases of a repository."""
    tags: list[str] = []
    for page in range(1, 20):
        batch = _github_get(f"/repos/{slug}/releases?per_page=100&page={page}")
        tags += [r["tag_name"] for r in batch if not r["draft"]]
        if len(batch) < 100:
            break
    return tuple(tags)


def releases_between(old: Entry | None, new: Entry) -> list[str]:
    """Tags of the GitHub releases after the origin pin up to the new pin, oldest first.

    Decided by commit containment, not by date, so releases on maintenance branches are skipped and a release
    whose origin was tagged on a side commit is still found.
    """
    if old is None or old.pin == new.pin:
        return [new.tag] if new.tag else []
    low = _version_key(old.tag or old.at_tag) if old.tag or old.at_tag else None
    high = _version_key(new.tag or new.at_tag) if new.tag or new.at_tag else None
    slug = new.repo_url.removeprefix("https://github.com/")
    try:
        return sorted(
            (
                tag
                for tag in _github_releases(slug)
                if (low is None or _version_key(tag) > low)
                and (high is None or _version_key(tag) <= high)
                and _contains(slug, new.ref, tag)
                and not _contains(slug, old.ref, tag)
            ),
            key=_version_key,
        )
    except OSError as err:
        print(f"warning: {new.key}: cannot compare releases ({err}), listing the current one only", file=sys.stderr)
        return [new.tag] if new.tag else []


def display_names(known_good: dict) -> dict[str, str]:
    """The ``display_name`` of each module of a known_good.json that sets one, by key."""
    return {
        key: module["display_name"]
        for modules in known_good["modules"].values()
        for key, module in modules.items()
        if module.get("display_name")
    }


def display_name(key: str, module: dict, current: dict[str, str]) -> str:
    """The module's name in the note.

    Its own ``display_name``; else, for a known_good.json that predates it (a released tag), the
    current checkout's name for the key or the key it was renamed to; else derived from the key.
    """
    return (
        module.get("display_name")
        or current.get(KEY_ALIASES.get(key, key))
        or key.removeprefix("score_").replace("_", " ").title()
    )


def resolve(key: str, module: dict, cache: dict[str, dict[str, str]], names: dict[str, str]) -> Entry:
    repo = module["repo"]
    repo_url = repo.removesuffix(".git")
    tags = remote_tags(repo, cache)
    name = display_name(key, module, names)

    # "version" is a release version or a commit hash.
    version = module.get("version") or ""
    commit = ""
    if COMMIT_HASH.match(version):
        version, commit = "", version
    published = tuple(module.get("metadata", {}).get("dependable_element_docs", ()))
    if version:
        tag = next((c for c in (f"v{version}", version) if c in tags), None)
        if tag is None:
            print(f"warning: {key}: no tag for version {version} in {repo}", file=sys.stderr)
            tag = f"v{version}"
        return Entry(key, name, repo_url, tag, tag, version, published_elements=published)

    matches = sorted((t for t, c in tags.items() if c == commit), key=_version_key)
    # A hash pin is not a registry release, even if a tag points at the commit.
    return Entry(
        key, name, repo_url, None, commit, commit, at_tag=matches[-1] if matches else None, published_elements=published
    )


def module_docname(docname: str, key: str) -> bool:
    """Whether a Sphinx docname belongs to the docs mounted for module *key*."""
    return docname.startswith(tuple(f"{section}/{key}/" for section in MODULE_DOC_SECTIONS))


def verification_docs() -> dict[str, str]:
    """Map module key -> Sphinx doc path, parsed from the module verification report index."""
    text = (REPO_ROOT / VERIFICATION_INDEX).read_text()
    sections = "|".join(re.escape(s) for s in MODULE_DOC_SECTIONS)
    pattern = rf":doc:`[^`<]*<(/(?:{sections})/(\w+)/[^>\s]+)>`"
    return {m.group(2): m.group(1) for m in re.finditer(pattern, text)}


def collect(known_good: dict) -> dict[str, list[Entry]]:
    cache: dict[str, dict[str, str]] = {}
    names = display_names(load_known_good(None))
    reports = verification_docs()
    result: dict[str, list[Entry]] = {}
    for group, modules in known_good["modules"].items():
        if group not in SECTIONS:
            raise SystemExit(f"error: unknown known_good group '{group}', extend SECTIONS")
        result[group] = [resolve(k, m, cache, names) for k, m in modules.items() if m.get("enabled", True)]
    for entries in result.values():
        for e in entries:
            e.verification_doc = reports.get(KEY_ALIASES.get(e.key, e.key))

    platform = next((e for e in result.get("tooling", []) if e.key == PLATFORM_MODULE), None)
    if platform:
        result["tooling"].remove(platform)
        result.setdefault("target_sw", []).insert(0, platform)
    return result


@functools.cache
def _dependable_elements(key: str, tag: str | None) -> tuple[tuple[str, str], ...]:
    if key not in MODULE_DOCS:
        return ()
    if not tag:
        print(f"warning: {key}: unreleased pin, no versioned docs for its dependable elements", file=sys.stderr)
        return ()
    base = MODULE_DOCS[key].format(tag=tag)
    try:
        with urllib.request.urlopen(f"{base}searchindex.js", timeout=60) as response:
            text = response.read().decode()
    except OSError as err:
        print(f"warning: {key}: no docs at {base} ({err})", file=sys.stderr)
        return ()
    index = json.loads(text[text.index("(") + 1 : text.rindex(")")])
    found = {
        title.removeprefix(DEPENDABLE_ELEMENT_TITLE): f"{base}{doc}.html"
        for doc, title in zip(index["docnames"], index["titles"], strict=True)
        if title.startswith(DEPENDABLE_ELEMENT_TITLE) and doc.endswith("/index")
    }
    if not found:
        print(f"warning: {key}: no dependable elements in {base}", file=sys.stderr)
    order = list(DEPENDABLE_ELEMENT_LABELS)
    names = sorted(found, key=lambda n: (order.index(n) if n in order else len(order), n))
    return tuple((DEPENDABLE_ELEMENT_LABELS.get(n, n), found[n]) for n in names)


def dependable_elements(e: Entry) -> list[tuple[str, str]]:
    """(label, URL) of the dependable elements in the module's own docs of the pinned release tag."""
    return list(_dependable_elements(e.key, e.tag))


def verification_cell(e: Entry) -> list[str]:
    if e.verification_doc:
        return [f"     - :doc:`Verification report <{e.verification_doc}>`"]
    elements = dependable_elements(e)
    if not elements:
        return [f"     - {EMPTY_CELL}"]
    return ["     - Dependable elements:", ""] + [f"       * `{label} <{url}>`__" for label, url in elements]


def render_table(entries: list[Entry], origin: dict[str, Entry], with_verification: bool = False) -> str:
    widths = "25 15 25 35" if with_verification else "30 25 45"
    rows = [
        "",
        ".. list-table::",
        "   :header-rows: 1",
        f"   :widths: {widths}",
        "",
        "   * - Name",
        "     - Version",
        "     - Release notes",
    ]
    if with_verification:
        rows.append("     - Module verification report")
    for e in entries:
        tags = releases_between(origin.get(KEY_ALIASES.get(e.key, e.key)), e)
        notes = " · ".join(f"`{t} <{e.repo_url}/releases/tag/{t}>`__" for t in tags) or EMPTY_CELL
        rows += [
            f"   * - `{e.name} <{e.source_url}>`__",
            f"     - ``{e.version_label}``",
            f"     - {notes}",
        ]
        if with_verification:
            rows += verification_cell(e)
    return "\n".join(rows)


def _exists(ref: str | None, path: str) -> bool:
    if ref is None:
        return (REPO_ROOT / path).exists()
    return (
        subprocess.run(["git", "cat-file", "-e", f"{ref}:{path}"], cwd=REPO_ROOT, capture_output=True).returncode == 0
    )


def _read(ref: str | None, path: str) -> str:
    return _git("show", f"{ref}:{path}") if ref else (REPO_ROOT / path).read_text()


def _anchors(ref: str | None, path: str) -> set[str]:
    text = _read(ref, path)
    anchors = set()
    for line in text.splitlines():
        if line.startswith("#"):
            slug = re.sub(r"[^\w\- ]", "", line.lstrip("# ").strip().lower())
            anchors.add(slug.replace(" ", "-"))
    return anchors


def _howto(ref: str | None, release: str, candidates: list[tuple[str, str | None]]) -> str | None:
    for path, heading in candidates:
        if not _exists(ref, path):
            continue
        base = f"{ORG_URL}/{RELEASE_REPO}/blob/{release}/{path}"
        if heading is None:
            return base
        slug = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        if slug in _anchors(ref, path):
            return f"{base}#{slug}"
    return None


def _github_get(path: str) -> object:
    request = urllib.request.Request(f"https://api.github.com{path}", headers={"Accept": "application/vnd.github+json"})
    if token := os.environ.get("GITHUB_TOKEN") or os.environ.get("GITHUB_PAT"):
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def milestone_date(release: str) -> str:
    """Due date of the milestone v<major>.<minor> in the S-CORE repository, e.g. v0.10.0 -> milestone v0.10."""
    title = "v" + ".".join(release.removeprefix("v").split(".")[:2])
    milestones = _github_get(f"/repos/eclipse-score/{MILESTONE_REPO}/milestones?state=all&per_page=100")
    due = next((m["due_on"] for m in milestones if m["title"] == title and m["due_on"]), None)
    if due is None:
        print(f"warning: no milestone {title} with a due date in eclipse-score/{MILESTONE_REPO}", file=sys.stderr)
        return "TBD"
    return due[:10]


def _uploads(ref: str | None, workflow: str, asset: str) -> bool:
    """Whether the workflow at the ref builds the asset and it is uploaded to the GitHub release.

    The unified pipeline uploads it; up to v1.0 each platform workflow uploaded its own.
    """
    if not _exists(ref, workflow):
        return False
    text = _read(ref, workflow)
    pattern = ARCH_IN_ASSET.sub(lambda _: ARCH_IN_WORKFLOW, re.escape(asset))
    pipeline = _read(ref, PIPELINE_WORKFLOW) if _exists(ref, PIPELINE_WORKFLOW) else ""
    return "gh release upload" in text + pipeline and re.search(pattern, text) is not None


def release_assets(release: str) -> frozenset[str] | None:
    """Asset names of the published GitHub release, None if the release does not exist yet."""
    try:
        data = _github_get(f"/repos/eclipse-score/{RELEASE_REPO}/releases/tags/{release}")
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return None
        raise
    return frozenset(a["name"] for a in data["assets"])


def _links(items: list[str]) -> str:
    """One link per line inside a list-table cell."""
    return "\n       ".join(f"| {item}" for item in items)


def render_images(release: str, ref: str | None, final: bool) -> str:
    published = release_assets(release) if final else None
    if final and published is None:
        print(f"warning: release {release} is not published yet; download links not verified", file=sys.stderr)
    rows = [
        "",
        ".. list-table::",
        "   :header-rows: 1",
        "   :widths: 20 35 45",
        "",
        "   * - Platform",
        "     - Artifacts",
        "     - Comment",
    ]
    for p in PLATFORMS:
        if not _exists(ref, p.requires):
            continue
        artifacts = []
        for asset in p.assets:
            if not _uploads(ref, p.workflow, asset):
                print(f"warning: {p.workflow} does not build {asset}, or nothing uploads it", file=sys.stderr)
            elif published is not None and asset not in published:
                print(f"warning: release {release} has no asset {asset}", file=sys.stderr)
            else:
                artifacts.append(f"`{asset} <{ORG_URL}/{RELEASE_REPO}/releases/download/{release}/{asset}>`__")
        if not p.assets and (build := _howto(ref, release, list(p.build))):
            artifacts.append(f"`Build how-to <{build}>`__")
        comment = p.comment
        howtos = [f"`{label} <{url}>`__" for label, c in p.links if (url := _howto(ref, release, list(c)))]
        if howtos:
            comment += f" How-to{'s' if len(howtos) > 1 else ''}: {', '.join(howtos)}."
        rows += [
            f"   * - {p.name}",
            f"     - {_links(artifacts)}" if artifacts else f"     - {EMPTY_CELL}",
            f"     - {comment}",
        ]
    return "\n".join(rows)


# Chapter icons; emoji are double-width, so the underline gets extra length.
ICONS = {
    "Overview": "📋",
    "Disclaimer": "📜",
    "Changes to the Platform": "🔄",
    "New Features": "✨",
    "Breaking Changes": "💥",
    "Reference Integration scope": "🎯",
    "Integrated Software Modules": "🧩",
    "Associated Infrastructure Modules": "🔧",
    "Images": "💿",
    "Known Issues/Vulnerabilities and Bug Fixes": "🐞",
    "Upgrade Instructions": "🚀",
    "Contact Information": "📧",
}


def _heading(text: str, char: str) -> str:
    icon = ICONS.get(text)
    if icon:
        text = f"{icon} {text}"
    return f"{text}\n{char * (len(text) + 2)}"


def status_banner(release: str, date: str, status: str) -> str:
    if status == "draft":
        return f"""
.. warning::

   **DRAFT - release in progress.** {release} is not released yet (planned for
   {date}). This note shows the current state of the integration and changes
   until the release is published.
"""
    return f"""
.. note::

   **FINAL.** This is the release note of release
   `{release} <{ORG_URL}/{RELEASE_REPO}/releases/tag/{release}>`__ ({date}).
"""


def diagram_name(release: str) -> str:
    return "architecture_v" + "_".join(release.removeprefix("v").split(".")[:2]) + ".svg"


def render(
    release: str,
    origin: str,
    date: str,
    status: str,
    groups: dict[str, list[Entry]],
    ref: str | None,
    origin_groups: dict[str, list[Entry]],
) -> str:
    short = ".".join(release.removeprefix("v").split(".")[:2])
    doc_id = "v" + short.replace(".", "")
    title = f"S-CORE Platform v{short} release note" + (" (DRAFT)" if status == "draft" else "")
    release_url = f"{ORG_URL}/{RELEASE_REPO}"

    header = """..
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
"""
    parts = [
        header,
        _heading(title, "="),
        status_banner(release, date, status),
        f"""
.. document:: S-CORE v{short} release note
   :id: doc__score_{doc_id}_release_note
   :status: {status}
   :safety: QM
   :security: YES
   :realizes: wp__platform_sw_release_note
   :version: 1

| **Platform Name:** S-CORE
| **Release Tag:** {release}
| **Origin Release Tag:** {origin}
| **Release Date:** {date}

""",
        _heading("Overview", "^"),
        f"""
This document provides an overview of the changes, improvements, and bug fixes
included in the software platform release version {release} as compared to the
previous platform release ({origin}).

.. figure:: /{DIAGRAM_DIR.removeprefix("docs/")}/{diagram_name(release)}
   :width: {DIAGRAM_WIDTH}
   :alt: S-CORE v{short} reference integration architecture

   Modules, components and images of the reference integration {release}.

The maturity classification of the software modules (Release, Preview,
Experimental) is explained in `DR-003-Strat: Module Maturity Classification <{DR_003_URL}>`__.

""",
        _heading("Disclaimer", "-"),
        """
This release note does not "release for production", as it does not come with a
safety argumentation and a performed safety assessment.
The work products compiled in the safety package are created with care according
to a process satisfying standards, but the project, being a non-profit and open
source organization, can not take over any liability for its content.

""",
        _heading("Changes to the Platform", "^"),
        "\n" + _heading("New Features", "-"),
        "\n.. AI-FILL: New Features - platform-level only (see skill): one subsection (~~~) per item, each with links to PR, issue or module release note.\n",
        _heading("Breaking Changes", "-"),
        "\n.. AI-FILL: Breaking Changes - only changes with impact on integrators (see skill), with migration hint; remove the chapter if none.\n",
        _heading("Reference Integration scope", "^"),
        f"""
- **Version:** ``{release}``
- **Source / tag:** `Reference integration <{release_url}/tree/{release}>`__
- **Release notes:** `Reference integration release notes <{release_url}/releases/tag/{release}>`__
- **Platform Verification Report:** :need:`doc__platform_verification_report_latest`

The *Release notes* column of the module tables links every release of a module
since {origin}, oldest first; modules unchanged since {origin} show their current
release.

""",
    ]

    old = {KEY_ALIASES.get(e.key, e.key): e for entries in origin_groups.values() for e in entries}
    for group, title_text in SECTIONS.items():
        table = render_table(groups[group], old, with_verification=group == "target_sw")
        parts += [_heading(title_text, "-"), table + "\n"]
    parts += [_heading("Images", "-"), render_images(release, ref, status == "valid") + "\n"]

    unreleased = any(e.tag is None for entries in groups.values() for e in entries)
    unreleased_hint = (
        "\n- Modules shown as *(unreleased)* are pinned to a commit and have no registry version; "
        "use the commit from ``known_good.json``."
        if unreleased
        else ""
    )

    parts += [
        _heading("Known Issues/Vulnerabilities and Bug Fixes", "-"),
        (
            "\n- See the release notes of the individual modules."
            "\n- Safety Package(s) not completed for modules and platform. "
            "To qualify the S-CORE platform these gaps must be filled.\n"
        ),
        _heading("Upgrade Instructions", "-"),
        f"""
- Increase to the newest Bazel registry versions: https://eclipse-score.github.io/bazel_registry_ui{unreleased_hint}
- The module versions of this release are listed in `known_good.json <{release_url}/blob/{release}/known_good.json>`__.

""",
        _heading("Contact Information", "-"),
        """
For any questions or support, please contact the *Project leads* or raise an issue/discussion.
https://projects.eclipse.org/projects/automotive.score
""",
    ]
    return "\n".join(parts)


def render_changes(origin: dict[str, list[Entry]], current: dict[str, list[Entry]]) -> str:
    old = {KEY_ALIASES.get(e.key, e.key): e for entries in origin.values() for e in entries}
    new = {KEY_ALIASES.get(e.key, e.key): e for entries in current.values() for e in entries}
    lines = ["| Module | Previous | Current |", "|---|---|---|"]
    for key in sorted(old.keys() | new.keys()):
        o, n = old.get(key), new.get(key)
        renamed = f" **renamed from `{o.key}`**" if o and n and o.key != n.key else ""
        if o and n and o.pin == n.pin and not renamed:
            continue
        lines.append(
            f"| {(n or o).name} (`{key}`){renamed} | {o.version_label if o else 'new'} | {n.version_label if n else 'removed'} |"
        )
    return "\n".join(lines)


def build_needs() -> Path:
    """needs.json of the checked-out docs; Bazel rebuilds it only when the docs inputs changed."""
    print(f"building {NEEDS_TARGET} ...", file=sys.stderr)
    subprocess.run(["bazel", "build", NEEDS_TARGET], cwd=REPO_ROOT, check=True, stdout=sys.stderr)
    return REPO_ROOT / "bazel-bin" / "needs.json"


def write_diagram(args: argparse.Namespace, date: str, groups: dict[str, list[Entry]], ref: str | None) -> None:
    import architecture_diagram

    software = [e for e in groups["target_sw"] if e.key != PLATFORM_MODULE]
    needs = architecture_diagram.read_needs(args.needs or build_needs())
    components = architecture_diagram.load_components(needs, software, args.release)
    maturity = architecture_diagram.assess_maturity(needs, software)
    declared = architecture_diagram.declared_maturity(needs, software)
    print(
        "maturity (DR-003): "
        + ", ".join(f"{k}={v} ({'mod' if k in declared else 'derived'})" for k, v in maturity.items()),
        file=sys.stderr,
    )
    label = _git("rev-parse", "--short", f"{ref or 'HEAD'}^{{commit}}").strip()
    svg = architecture_diagram.render(
        args.release,
        args.origin,
        date,
        args.final,
        groups,
        collect(load_known_good(args.origin)),
        ref,
        label,
        components,
        maturity,
    )
    path = REPO_ROOT / DIAGRAM_DIR / diagram_name(args.release)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(svg + "\n")
    print(f"wrote {path.relative_to(REPO_ROOT)}", file=sys.stderr)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--release", required=True, help="Release tag, e.g. v0.10.0")
    parser.add_argument("--origin", required=True, help="Previous release tag, e.g. v0.9.0")
    parser.add_argument(
        "--known-good-ref",
        help="Git ref to read known_good.json from (default: release tag if it exists, else working tree)",
    )
    parser.add_argument(
        "--date",
        help="Override the release date YYYY-MM-DD (default: due date of the milestone in eclipse-score/score)",
    )
    # The note is part of the release and is finalised before the tag exists, so the state cannot be derived.
    parser.add_argument("--final", action="store_true", help="Final release note (default: draft)")
    parser.add_argument("--changes", action="store_true", help="Print module version changes instead of the skeleton")
    parser.add_argument("--output", type=Path, help="Write to file instead of stdout")
    parser.add_argument(
        "--needs",
        type=Path,
        help=f"needs.json for the components of the architecture diagram (default: bazel build {NEEDS_TARGET})",
    )
    args = parser.parse_args()

    ref = args.known_good_ref or (args.release if _tag_exists(args.release) else None)
    groups = collect(load_known_good(ref))

    if args.changes:
        text = render_changes(collect(load_known_good(args.origin)), groups)
    else:
        date = args.date or milestone_date(args.release)
        status = "valid" if args.final else "draft"
        text = render(args.release, args.origin, date, status, groups, ref, collect(load_known_good(args.origin)))
        write_diagram(args, date, groups, ref)

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n")
    else:
        print(text)


if __name__ == "__main__":
    main()
