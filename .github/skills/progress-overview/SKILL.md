---
name: progress-overview
description: "How-to reference for the Release-wide Progress Overview (docs/s_core_v_1/releases/progress_overview.rst): per-release progress charts next to the release notes. Explains the two scripts (collect_metrics.py, generate_progress_charts.py), the counting model, the release-in-progress column and the module/colour mapping. Use when refreshing the progress overview after a release, a known_good.json ref bump, or when adding a module. The progress-overview agent orchestrates the run; this skill holds the 'how'."
argument-hint: "optional: release name, e.g. v1.0"
---

# Release-wide Progress Overview — the "how"

`docs/s_core_v_1/releases/progress_overview.rst` is a **thin page** in the
Releases section, next to the release notes: an intro, eleven
`figure::` directives and links to the verification reports. It carries no
per-module tables — those were replaced by the **Platform Verification Report**
and the per-module **Module Verification Reports**
(`docs/verification_report/`), which are generated from the needs data of the
documentation build and are the authoritative source for the *current* state.

The only thing this page owns is the **multi-release trend**. Refreshing it is
two commands.

## Files

| File | Role |
|---|---|
| `scripts/progress_overview/collect_metrics.py` | counts every release from the module sources, writes the data file |
| `docs/s_core_v_1/releases/progress_overview_data.json` | generated data; safe to hand-tune, but a re-collect overwrites it |
| `scripts/progress_overview/generate_progress_charts.py` | renders the SVGs; never hand-edit the SVGs |
| `docs/_assets/pa{1,2,3,4,5}_*.svg` | generated output |
| `docs/s_core_v_1/releases/progress_overview.rst` | only the *data collection date* changes on a refresh |

## Charts

| Section | Chart | Metric | File |
|---|---|---|---|
| Requirements | Stakeholder requirements | `stkh_req` | `pa1_stkh_req_progress.svg` |
| Requirements | Feature requirements | `feat_req` | `pa2_feat_req_progress.svg` |
| Requirements | Component requirements (incl. AoU) | `comp_req` | `pa2_comp_req_progress.svg` |
| Architecture | Feature architecture | `feat_arc` | `pa3_feat_arc_progress.svg` |
| Architecture | Component architecture | `comp_arc` | `pa3_comp_arc_progress.svg` |
| Implementation | Lines of code | `loc` | `pa4_impl_progress.svg` |
| Implementation | C++ / Rust share per module | `loc_cpp`, `loc_rust` | `pa4_language_share.svg` |
| Verification | Platform integration tests | `plat_int_tests` | `pa5_platform_integration_test_progress.svg` |
| Verification | Feature integration tests | `feat_int_tests` | `pa5_feat_integration_test_progress.svg` |
| Verification | Component integration tests | `comp_int_tests` | `pa5_comp_integration_test_progress.svg` |
| Verification | Unit tests | `unit_tests` | `pa5_unit_test_progress.svg` |

The table order is the page order; Verification runs from the widest to the
narrowest test scope. The stacked charts come from `CHARTS` in `collect_metrics.py`; the language
share chart is the only one that is not a per-release series — it has one
100 % bar per module for the **last column** (release in progress, or the
latest release), split by `LANGUAGES`. Modules without code are left out.

## Procedure

```bash
export GITHUB_PAT=...                                      # for tag / pin lookups
python3 scripts/progress_overview/collect_metrics.py       # ~5 min, clones to /tmp
python3 scripts/progress_overview/generate_progress_charts.py
```

Then bump the date in the `.. important::` admonition of `progress_overview.rst`
to the `data_collected` value, and verify with
`python3 scripts/progress_overview/generate_progress_charts.py --check`.

The first run clones the module repositories as bare repositories into
`/tmp/progress_overview_repos`; later runs only fetch. Use `--cache` to relocate.

## How the columns are built

One column per `reference_integration` release tag, ordered by version (a
pre-release such as `v0.5.0-beta` before its final release, `v0.10.0` after
`v0.9.0`), plus a trailing column for the release in progress:

- **Release columns** — the tag's `known_good.json` gives each module's pin.
  Entries carrying only a `version` are resolved to `v<version>` in the module's
  own repository. A module not pinned in an older release (e.g. integrated
  later) falls back to the commit on `main` as of the release date.
- **Release in progress** (`v<major>.<minor>`, no suffix) — the **working
  tree's** `known_good.json`, i.e. the state of the release branch. Its name is
  read from the milestones of
  [eclipse-score/score](https://github.com/eclipse-score/score/milestones): the
  lowest `v<major>.<minor>` milestone after the latest release tag. Never
  hard-code it; if the milestone is missing the collector stops, create the
  milestone instead. `--release v1.0.0` overrides the label, e.g. to show the
  release branch as the final state of the release before it is tagged.
  Pre-release tags of that release (e.g. `v1.0.0-pre`) get no column of their
  own; the release-in-progress column supersedes them. The column is left out when the working tree's
  `known_good.json` equals the one of the latest release tag (the release is
  published and has its own column); there is no forecast for later releases.

Every bar is stacked by module. A module's colour comes from `PALETTE` by its
position in `target_sw` and is shared by every chart (`module_colors` in the
data file), so a module keeps its colour throughout the page; the same order
fixes the legend. The last two
entries are the grey slots for counts that belong to no module: `Platform`
(stakeholder requirements) and `Platform Integration` (integration tests of the
platform as a whole). Within a bar
the slots are sorted by size, largest at the bottom. Modules contributing `0` are
dropped from the stack and the legend.

## Counting model

Scope:

- **Modules** — the `target_sw` section of the working tree's `known_good.json`
  is the single source of truth (`target_sw_modules()`). For a key
  `score_<id>` the display name (`<Id>` title-cased), the repository (from
  `repo`), the score-repo path fragments `features/<id>` / `modules/<id>` and
  the test name `<id>` are derived. `EXTRA_NAMES` only holds what cannot be
  derived: older `known_good` keys (`score_lifecycle_health`), further
  score-repo paths (e.g. `features/configuration`) and further test names.
  Tooling modules are never counted.
- **Release scope** — a need whose `:valid_from:` names a version later than
  the last column (`valid_from_scope` in the data file, e.g. `v1.0`) is not
  counted, in any column. Needs without `:valid_from:` always count. Only `.rst`
  needs carry the attribute; TRLC objects, code and tests are not filtered.
  Because `valid_from` was introduced around v0.8.0, earlier columns count
  requirements that later got a v2.0.0 `valid_from`; expect a step there.

Per module, metrics are summed over **its own repository** plus the matching
feature paths in `eclipse-score/score` (`features/<id>`, `modules/<id>` plus
`EXTRA_NAMES` score paths, covering both the old `modules/<mod>` and the
current `features/<area>` layout).
Communication excludes `some_ip_gateway`, which is not part of it.

| Metric | Counted as |
|---|---|
| `stkh_req` | `.. stkh_req::` in `.rst` anywhere in `eclipse-score/score`; always the `Platform` slot |
| `feat_req` | `.. feat_req::` in `.rst`, plus `FeatReq` objects in `.trlc` |
| `comp_req` | `.. comp_req::` / `.. aou_req::` in `.rst`, plus `CompReq` / `ExternalCompReq` / `AoU` / `AssumedSystemReq` objects in `.trlc` |
| `feat_arc` | `.. feat::` / `.. feat_arc*::` / `.. logic_arc_int*::` in `.rst` |
| `comp_arc` | `.. comp::` / `.. comp_arc*::` / `.. real_arc_int*::` in `.rst` |
| `loc` | newlines in `.cpp .cc .cxx .c .h .hpp .hh .rs .py`, excluding `docs/`, `third_party/`, `bazel-*` |
| `loc_cpp` / `loc_rust` | the C++ (`CPP_EXT`) and Rust (`.rs`) part of `loc`; Python is in `loc` only |
| `unit_tests` | test definitions (`TEST(` / `TEST_F(` / `TEST_P(` / `TYPED_TEST(` / `TYPED_TEST_P(` / Rust `#[test]` / Python `def test_`) outside an `INT_TEST_DIRS` directory |
| `comp_int_tests` | the same patterns in a module repository **inside** a directory named `component`, `integration`, `integration_test(s)`, `integration_testing` or `itf` |
| `feat_int_tests` | the same patterns in `reference_integration/feature_integration_tests/` |
| `plat_int_tests` | the same patterns in `reference_integration/platform_integration_tests/` |

The feature and platform integration tests are read from this checkout (not
from a clone) at the release tag (`RI_TEST_DIRS`). `ri_module()` attributes a
test by its module id and `EXTRA_NAMES` aliases: first by a directory below that directory, else by a
`_`-separated word of the file name (`itf/test_remote_logging.py` → Logging).
A test that names no module (`ssh`, `platform_run`, `combined`, …) goes to the
`Platform Integration` slot. Before v0.10.0 the platform-level tests lived in
`feature_integration_tests/itf/`, so they appear as `Platform Integration` in
the feature integration test chart of those releases. Only the test count is taken from
`reference_integration` — never the lines of code, which belong to the modules.

Counts are **totals**, irrespective of `:status:` — the charts visualise scope
growth, not validation maturity. `chklst_*.rst` files are excluded.

## Rules

- Keep the cross-reference labels `progress_overview_requirements`,
  `progress_overview_architecture`, `progress_overview_implementation` and
  `progress_overview_verification` — `pi1.rst`, `pi2.rst` and `pi3.rst` link to them.
- The page is listed first in the toctree of `releases.rst`, before the release
  notes (explicit list in release order, no glob).
- Never hand-edit an SVG; regenerate it.
- Re-collect **all** columns rather than appending one by hand. The value of the
  series is that every column used the same counter.
- Adding or removing a module happens in `known_good.json` (`target_sw`) only;
  the next collector run picks it up. Add an `EXTRA_NAMES` entry only when its
  score-repo paths, test directories or former `known_good` keys differ from
  its id, and extend `PALETTE` if there are more modules than colours.
- Adding a chart means one entry in `CHARTS`, the metric in `measure()` (or
  `ri_integration_tests()`), and a `figure::` in `progress_overview.rst`. Delete
  the SVG of a chart you remove; `--check` does not notice orphaned files.
- These numbers are source-derived and will **not** match CI dashboards. Test
  counts are test definitions, not parameterised CI runs; expect the CI unit
  test total to be several times larger. Say so if a reader compares them.
