#!/usr/bin/env python3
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
"""Collect per-release, per-module metrics for the release-wide progress overview charts.

For every ``reference_integration`` release tag the module pins are read from
that tag's ``known_good.json``; the working tree's ``known_good.json`` supplies
the column of the release in progress. Metrics are then counted from bare clones using git
plumbing, which keeps the whole run local and free of API rate limits.

Only the modules of the ``target_sw`` section of the working tree's
``known_good.json`` are counted, and only needs whose ``valid_from`` is not
later than the last column.

Requires ``GITHUB_PAT`` for the tag/pin lookups. Writes
``progress_overview_data.json``; run ``generate_progress_charts.py`` afterwards.
"""

import argparse
import base64
import json
import math
import os
import re
import subprocess
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_FILE = REPO_ROOT / "docs" / "releases" / "progress_overview_data.json"
API = "https://api.github.com"
# A known_good.json "version" of this form is a commit hash, anything else a release version.
COMMIT_HASH = re.compile(r"^[0-9a-fA-F]{7,40}$")
REF_INT = "eclipse-score/reference_integration"

SCORE_REPO = "eclipse-score/score"
SCORE_KEY = "score_platform"
SOMEIP = "some_ip_gateway"

# reference_integration hosts the feature and platform integration tests; the module a
# test belongs to is taken from a directory below these directories, else from the file name.
RI_TEST_DIRS = {"feature_integration_tests": "feat_int_tests", "platform_integration_tests": "plat_int_tests"}
# slots for counts that belong to no module
PLATFORM = "Platform"
PLATFORM_INTEGRATION = "Platform Integration"

# What cannot be derived from a target_sw key score_<id>: older known_good keys, further
# score-repo path fragments and further reference_integration test names.
EXTRA_NAMES = {
    "score_lifecycle": {"keys": ["score_lifecycle_health"]},
    "score_logging": {"score_paths": ["features/analysis-infra/logging", "features/log_and_trace/logging"]},
    "score_config_management": {
        "score_paths": ["features/configuration", "modules/config"],
        "aliases": ["config", "configuration"],
    },
    "score_crypto": {
        "score_paths": ["features/security_crypto", "modules/security"],
        "aliases": ["security", "security_crypto"],
    },
}
# module colours in target_sw order
PALETTE = [
    "#1f77b4",
    "#ff7f0e",
    "#2ca02c",
    "#d62728",
    "#9467bd",
    "#8c564b",
    "#e377c2",
    "#17becf",
    "#bcbd22",
    "#aec7e8",
    "#ffbb78",
    "#98df8a",
]


def target_sw_modules():
    """Modules, test aliases and colours from the target_sw section of the working tree's known_good.json.

    A module is ``display name -> (repo, known_good keys, score-repo path fragments)``.
    """
    known_good = json.loads((REPO_ROOT / "known_good.json").read_text(encoding="utf-8"))
    target_sw = known_good["modules"]["target_sw"]
    if len(target_sw) > len(PALETTE):
        raise SystemExit(f"error: {len(target_sw)} target_sw modules, but only {len(PALETTE)} colours in PALETTE")
    modules, aliases, colors = {}, {}, {}
    for (key, entry), color in zip(target_sw.items(), PALETTE, strict=False):
        ident = key.removeprefix("score_")
        name = ident.replace("_", " ").title()
        extra = EXTRA_NAMES.get(key, {})
        repo = re.sub(r"^https://github\.com/|\.git$", "", entry["repo"])
        paths = [f"features/{ident}", f"modules/{ident}", *extra.get("score_paths", [])]
        modules[name] = (repo, [key, *extra.get("keys", [])], paths)
        aliases[name] = {ident, *extra.get("aliases", [])}
        colors[name] = color
    colors[PLATFORM] = "#7f7f7f"
    colors[PLATFORM_INTEGRATION] = "#c7c7c7"
    return modules, aliases, colors


MODULES, RI_ALIASES, MODULE_COLORS = target_sw_modules()

CHARTS = [
    ("stakeholder_requirements", "stkh_req", "pa1_stkh_req_progress.svg", "Stakeholder requirements per release"),
    ("feature_requirements", "feat_req", "pa2_feat_req_progress.svg", "Feature requirements per release"),
    (
        "component_requirements",
        "comp_req",
        "pa2_comp_req_progress.svg",
        "Component requirements per release (incl. assumptions of use)",
    ),
    ("feature_architecture", "feat_arc", "pa3_feat_arc_progress.svg", "Feature architecture elements per release"),
    (
        "component_architecture",
        "comp_arc",
        "pa3_comp_arc_progress.svg",
        "Component architecture elements per release",
    ),
    ("implementation", "loc", "pa4_impl_progress.svg", "Lines of code per release"),
    (
        "platform_integration_tests",
        "plat_int_tests",
        "pa5_platform_integration_test_progress.svg",
        "Platform integration tests per release",
    ),
    (
        "feature_integration_tests",
        "feat_int_tests",
        "pa5_feat_integration_test_progress.svg",
        "Feature integration tests per release",
    ),
    (
        "component_integration_tests",
        "comp_int_tests",
        "pa5_comp_integration_test_progress.svg",
        "Component integration tests per release",
    ),
    ("unit_tests", "unit_tests", "pa5_unit_test_progress.svg", "Unit tests per release"),
]
# language -> (metric, colour) for the per-module language share of the latest column
LANGUAGES = {"C++": ("loc_cpp", "#00599c"), "Rust": ("loc_rust", "#b7410e")}
LANGUAGE_CHART = "pa4_language_share.svg"

DIRECTIVE = re.compile(r"^\s*\.\.\s+(\w+)::")
VALID_FROM = re.compile(r"^\s+:valid_from:\s*v?(\d+)\.(\d+)(?:\.(\d+))?")
NEED_METRICS = {
    "feat_req": "feat_req",
    "comp_req": "comp_req",
    "aou_req": "comp_req",
    **dict.fromkeys(
        ("feat", "feat_arc", "feat_arc_sta", "feat_arc_dyn", "logic_arc_int", "logic_arc_int_op"), "feat_arc"
    ),
    **dict.fromkeys(
        ("comp", "comp_arc", "comp_arc_sta", "comp_arc_dyn", "real_arc_int", "real_arc_int_op"), "comp_arc"
    ),
}
TRLC_OBJ = re.compile(r"^[ \t]*(?:\w+\.)?([A-Z]\w*)[ \t]+\w+[ \t]*\{", re.M)
TRLC_REQ_TYPES = {
    "FeatReq": "feat_req",
    "CompReq": "comp_req",
    "ExternalCompReq": "comp_req",
    "AoU": "comp_req",
    "AssumedSystemReq": "comp_req",
}
TEST_PAT = re.compile(
    r"\bTEST(?:_F|_P)?\s*\(|\bTYPED_TEST(?:_P)?\s*\(|^\s*#\[\s*test\s*\]"
    r"|^\s*(?:async\s+)?def\s+test_",
    re.M,
)
CPP_EXT = (".cpp", ".cc", ".cxx", ".c", ".h", ".hpp", ".hh")
SRC_EXT = (*CPP_EXT, ".rs", ".py")
# a test whose path crosses one of these directories is not a unit test
INT_TEST_DIRS = {
    "component",
    "integration",
    "integration_test",
    "integration_tests",
    "integration_testing",
    "itf",
    *RI_TEST_DIRS,
}

_api_cache: dict[str, object] = {}


def gh(path):
    if path not in _api_cache:
        req = urllib.request.Request(
            API + path,
            headers={
                "Authorization": f"Bearer {os.environ['GITHUB_PAT']}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "progress-overview",
            },
        )
        with urllib.request.urlopen(req) as r:
            _api_cache[path] = json.load(r)
    return _api_cache[path]


def resolve_tag(repo, tag):
    """Return the commit a tag points at, dereferencing annotated tags."""
    try:
        d = gh(f"/repos/{repo}/git/ref/tags/{tag}")
    except urllib.error.HTTPError:
        return None
    sha = d["object"]["sha"]
    if d["object"]["type"] == "tag":
        sha = gh(f"/repos/{repo}/git/tags/{sha}")["object"]["sha"]
    return sha


def commit_before(repo, iso_date):
    try:
        c = gh(f"/repos/{repo}/commits?until={iso_date}&per_page=1")
    except urllib.error.HTTPError:
        return None
    return c[0]["sha"] if c else None


def flatten(known_good):
    flat = {}
    for key, value in known_good.get("modules", {}).items():
        if isinstance(value, dict) and "repo" in value:
            flat[key] = value
        elif isinstance(value, dict):
            flat.update(value)
    return flat


def gitdir(repo, cache):
    """reference_integration is measured from this checkout, not from a clone."""
    if repo == REF_INT:
        return REPO_ROOT / ".git"
    return cache / f"{repo.split('/')[-1]}.git"


def git(repo, cache, *args):
    return subprocess.run(
        ["git", f"--git-dir={gitdir(repo, cache)}", *args],
        capture_output=True,
    )


def ensure_clone(repo, cache):
    target = gitdir(repo, cache)
    if target.exists():
        subprocess.run(["git", f"--git-dir={target}", "fetch", "-q", "--all", "--tags"], check=False)
        return
    token = os.environ["GITHUB_PAT"]
    print(f"  cloning {repo}")
    subprocess.run(
        ["git", "clone", "-q", "--bare", f"https://x-access-token:{token}@github.com/{repo}.git", str(target)],
        check=True,
    )


def ls_tree(repo, sha, cache):
    out = git(repo, cache, "ls-tree", "-r", "--long", sha)
    if out.returncode:
        return []
    entries = []
    for line in out.stdout.decode("utf-8", "replace").splitlines():
        meta, path = line.split("\t", 1)
        parts = meta.split()
        if parts[1] == "blob":
            entries.append((parts[2], path))
    return entries


def read_blobs(repo, shas, cache):
    """Stream several blobs through a single `git cat-file --batch` call."""
    if not shas:
        return {}
    p = subprocess.run(
        ["git", f"--git-dir={gitdir(repo, cache)}", "cat-file", "--batch"],
        input=("\n".join(shas) + "\n").encode(),
        capture_output=True,
    )
    res, buf, pos = {}, p.stdout, 0
    for sha in shas:
        nl = buf.index(b"\n", pos)
        header = buf[pos:nl].decode()
        pos = nl + 1
        if "missing" in header:
            continue
        size = int(header.split()[2])
        res[sha] = buf[pos : pos + size].decode("utf-8", "replace")
        pos += size + 1
    return res


def is_doc(path):
    return path.endswith(".rst") and "chklst" not in path


def is_src(path):
    p = path.lower()
    if not p.endswith(SRC_EXT) or p.startswith("bazel-"):
        return False
    return not (p.startswith(("docs/", "third_party/")) or "/docs/" in p or "/third_party/" in p)


def is_integration_test(path):
    return bool(INT_TEST_DIRS & set(path.split("/")[:-1]))


def rst_needs(body):
    """Yield (directive, valid_from) for every directive; valid_from is a version tuple or None."""
    kind, since = None, None
    for line in body.splitlines():
        if m := DIRECTIVE.match(line):
            if kind:
                yield kind, since
            kind, since = m.group(1), None
        elif kind and (v := VALID_FROM.match(line)):
            since = tuple(int(x or 0) for x in v.groups())
    if kind:
        yield kind, since


def count_needs(body, scope, counts, metrics=NEED_METRICS):
    for kind, since in rst_needs(body):
        if kind in metrics and (since is None or since <= scope):
            counts[metrics[kind]] += 1


def measure(repo, sha, cache, scope, path_ok=None, *, with_code=True):
    entries = [e for e in ls_tree(repo, sha, cache) if path_ok is None or path_ok(e[1])]
    counts = Counter()
    if not entries:
        return counts

    docs = [s for s, p in entries if is_doc(p)]
    blobs = read_blobs(repo, docs, cache)
    for sha_ in docs:
        count_needs(blobs.get(sha_, ""), scope, counts)

    trlc = [s for s, p in entries if p.endswith(".trlc")]
    blobs = read_blobs(repo, trlc, cache)
    for sha_ in trlc:
        for kind in TRLC_OBJ.findall(blobs.get(sha_, "")):
            if kind in TRLC_REQ_TYPES:
                counts[TRLC_REQ_TYPES[kind]] += 1

    if with_code:
        src = [(s, p) for s, p in entries if is_src(p)]
        blobs = read_blobs(repo, [s for s, _ in src], cache)
        for sha_, path in src:
            body = blobs.get(sha_, "")
            lines = body.count("\n")
            counts["loc"] += lines
            if path.lower().endswith(CPP_EXT):
                counts["loc_cpp"] += lines
            elif path.lower().endswith(".rs"):
                counts["loc_rust"] += lines
            bucket = "comp_int_tests" if is_integration_test(path) else "unit_tests"
            counts[bucket] += len(TEST_PAT.findall(body))
    return counts


def stakeholder_requirements(repo, sha, cache, scope):
    docs = [s for s, p in ls_tree(repo, sha, cache) if is_doc(p)]
    counts = Counter()
    for body in read_blobs(repo, docs, cache).values():
        count_needs(body, scope, counts, {"stkh_req": "stkh_req"})
    return counts["stkh_req"]


def ri_module(path):
    """Module of a reference_integration test: a directory name first, else a word of the file name."""
    *dirs, name = path.split("/")[1:]
    stem = f"_{name.rsplit('.', 1)[0]}_"
    for module, aliases in RI_ALIASES.items():
        if aliases & set(dirs):
            return module
    for module, aliases in RI_ALIASES.items():
        if any(f"_{alias}_" in stem for alias in aliases):
            return module
    return PLATFORM_INTEGRATION


def ri_integration_tests(repo, sha, cache):
    """Count reference_integration's own feature and platform tests per module."""
    counts = {metric: Counter() for metric in RI_TEST_DIRS.values()}
    entries = [(s, p) for s, p in ls_tree(repo, sha, cache) if p.split("/", 1)[0] in RI_TEST_DIRS and is_src(p)]
    blobs = read_blobs(repo, [s for s, _ in entries], cache)
    for sha_, path in entries:
        n = len(TEST_PAT.findall(blobs.get(sha_, "")))
        if n:
            counts[RI_TEST_DIRS[path.split("/", 1)[0]]][ri_module(path)] += n
    return counts


VERSION = re.compile(r"^v(\d+)\.(\d+)(?:\.(\d+))?(?:-(.+))?$")


def version_key(tag):
    """Sort key for v<major>.<minor>[.<patch>][-<pre>]; a pre-release sorts before its final release."""
    major, minor, patch, pre = VERSION.match(tag).groups()
    return int(major), int(minor), int(patch or 0), pre is None, pre or ""


def next_release(last_tag):
    """The lowest release milestone (v<major>.<minor>) in eclipse-score/score after the latest tag."""
    titles = [m["title"] for m in gh(f"/repos/{SCORE_REPO}/milestones?state=all&per_page=100")]
    later = [t for t in titles if re.fullmatch(r"v\d+\.\d+", t) and version_key(t) > version_key(last_tag)]
    if not later:
        raise SystemExit(f"error: no release milestone after {last_tag} in {SCORE_REPO}; create it first")
    return min(later, key=version_key)


def release_pins(cache, release=None):
    """Return [(label, {module: (repo, sha)})] oldest first, release in progress last.

    The pseudo-entries ``__score__`` and ``__ri__`` carry the platform and
    reference_integration commits for the same release.
    """
    tags = [t["name"] for t in gh(f"/repos/{REF_INT}/tags?per_page=100")]
    columns = []
    for tag in sorted((t for t in tags if VERSION.match(t) and t != "v0.5.0-alpha"), key=version_key):
        ref = resolve_tag(REF_INT, tag)
        date = gh(f"/repos/{REF_INT}/commits/{ref}")["commit"]["committer"]["date"]
        blob = gh(f"/repos/{REF_INT}/contents/known_good.json?ref={ref}")
        flat = flatten(json.loads(base64.b64decode(blob["content"])))
        columns.append((tag, date, ref, flat))

    local = flatten(json.loads((REPO_ROOT / "known_good.json").read_text(encoding="utf-8")))
    # An explicit later --release (e.g. final after a pre-release tag) gets its column even with unchanged pins.
    explicit = release is not None and version_key(release) > version_key(columns[-1][0])
    # Once the release is tagged, the working tree equals the tag and needs no column of its own.
    if local != columns[-1][3] or explicit:
        head = git(REF_INT, cache, "rev-parse", "HEAD").stdout.decode().strip()
        label = release or next_release(columns[-1][0])
        # Pre-releases of the release in progress are superseded by its column.
        columns = [
            c for c in columns if not (version_key(c[0])[:3] == version_key(label)[:3] and not version_key(c[0])[3])
        ]
        columns.append((label, None, head, local))

    out = []
    for tag, date, ri_sha, flat in columns:
        resolved = {"__ri__": (REF_INT, ri_sha)}
        for name, (repo, keys, _) in list(MODULES.items()) + [("__score__", (SCORE_REPO, [SCORE_KEY], []))]:
            if repo is None:
                continue
            entry = next((flat[k] for k in keys if k in flat), None)
            # "version" is a release version or a commit hash.
            ref = entry.get("version") if entry else None
            if ref and COMMIT_HASH.match(ref):
                sha = ref
            elif ref:
                sha = resolve_tag(repo, f"v{ref}") or resolve_tag(repo, ref)
            else:
                sha = None
            if not sha:
                ensure_clone(repo, cache)
                sha = (
                    commit_before(repo, date)
                    if date
                    else git(repo, cache, "rev-parse", "main").stdout.decode().strip() or None
                )
            if sha:
                resolved[name] = (repo, sha)
        out.append((tag, resolved))
    return out


def nice_axis(peak):
    """Round the axis maximum up to a readable step."""
    base = 10 ** math.floor(math.log10(peak))
    for mult in (0.1, 0.2, 0.25, 0.5, 1.0):
        step = base * mult
        if peak / step <= 10:
            top = math.ceil(peak / step) * step
            return int(top + step if top < peak * 1.04 else top), int(step)
    return int(peak), int(base)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path("/tmp/progress_overview_repos"))
    parser.add_argument("--out", type=Path, default=DATA_FILE)
    parser.add_argument("--collected", default=None, help="data collection date, default today")
    parser.add_argument(
        "--release", default=None, help="label of the release in progress, e.g. v1.0.0; default: next milestone"
    )
    args = parser.parse_args()
    if args.release and not VERSION.match(args.release):
        parser.error(f"--release must look like v<major>.<minor>[.<patch>], got {args.release}")
    args.cache.mkdir(parents=True, exist_ok=True)

    for repo, _, _ in MODULES.values():
        if repo:
            ensure_clone(repo, args.cache)
    ensure_clone(SCORE_REPO, args.cache)

    pins = release_pins(args.cache, args.release)
    scope_label = pins[-1][0]
    scope = version_key(scope_label)[:3]
    per_release = []
    for label, resolved in pins:
        print(f"== {label}")
        score_repo, score_sha = resolved["__score__"]
        ri_int = ri_integration_tests(*resolved["__ri__"], args.cache)
        totals = {}
        for name, (_, _, fragments) in MODULES.items():
            counts = Counter()

            def score_ok(path, fragments=fragments, name=name):
                if not any(f in path for f in fragments):
                    return False
                return not (name == "Communication" and SOMEIP in path)

            counts.update(measure(score_repo, score_sha, args.cache, scope, score_ok, with_code=False))
            if name in resolved:
                repo, sha = resolved[name]
                counts.update(measure(repo, sha, args.cache, scope))
            totals[name] = counts
        totals[PLATFORM] = Counter(stkh_req=stakeholder_requirements(score_repo, score_sha, args.cache, scope))
        totals[PLATFORM_INTEGRATION] = Counter()
        for metric, per_module in ri_int.items():
            for name, n in per_module.items():
                totals[name][metric] += n
        for name, counts in totals.items():
            summary = " ".join(f"{m}={counts[m]:>6d}" for _, m, _, _ in CHARTS)
            print(f"   {name:20s} {summary}")
        per_release.append((label, totals))

    from datetime import date

    data = {
        "data_collected": args.collected or date.today().isoformat(),
        "valid_from_scope": scope_label,
        "module_colors": MODULE_COLORS,
        "charts": {},
    }
    for key, metric, fname, title in CHARTS:
        releases = [
            {"name": label, "modules": {m: totals[m][metric] for m in MODULE_COLORS}} for label, totals in per_release
        ]
        peak = max(sum(r["modules"].values()) for r in releases)
        axis_max, axis_step = nice_axis(peak)
        data["charts"][key] = {
            "file": fname,
            "title": title,
            "axis_max": axis_max,
            "axis_step": axis_step,
            "releases": releases,
        }

    latest_label, latest = per_release[-1]
    data["language_share"] = {
        "file": LANGUAGE_CHART,
        "title": f"C++ and Rust share of the code per module ({latest_label})",
        "release": latest_label,
        "language_colors": {lang: color for lang, (_, color) in LANGUAGES.items()},
        "modules": {m: {lang: latest[m][metric] for lang, (metric, _) in LANGUAGES.items()} for m in MODULES},
    }

    args.out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"\nwrote {args.out}")
    print("now run scripts/progress_overview/generate_progress_charts.py")


if __name__ == "__main__":
    main()
