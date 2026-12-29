---
name: release-note
description: "How-to reference for creating the S-CORE platform release note (docs/releases/release_note_score_vX_Y.rst). Defines the document format, the data sources (known_good.json, merged PRs and removed files of reference_integration, module GitHub releases), the generator script for the deterministic parts and the rules for the AI-written narrative sections. Use when preparing, regenerating or reviewing a platform release note. The release-note agent orchestrates the run; this skill holds the 'how'."
argument-hint: "release tag, e.g. v0.10.0 (and optionally origin tag)"
---

# Platform Release Note

The [release-note agent](../../agents/release-note.agent.md) runs the procedure;
this skill holds the rules. Template basis: `wp__platform_sw_release_note`
(`process_description/process/folder_templates/platform/docs/release/release_note.rst`).
Numbers in parentheses refer to sections of this skill.

## 1. Principles

| Principle | Rule |
|---|---|
| Script writes, AI fills in | The generator writes the whole note except *New Features* and *Breaking Changes* (the two `.. AI-FILL:` markers). Never edit generated parts (tables, versions, links, diagram, fixed text) by hand; if they need other content, change the generator in a separate commit and regenerate. |
| Always from scratch | Every run regenerates the whole note and the diagram, also if they exist (pin bump, new commits, draft → final). Nothing of the previous version is kept; compare with it (`git diff`) and report what disappeared or changed. |
| Evidence only | Every narrative statement traces back to a PR, issue, commit or module release note. No invented features, dates or versions. |
| Net change | The note describes what differs between the origin release and this release, not the history in between (5.3). |
| Release branch is the source | Run both scripts on the checked-out, pushed release candidate branch. Do not pass `--known-good-ref`, `--needs` or `--date` unless the user asks. |
| Warnings are findings | A generator warning on stderr means a broken link or missing data: fix it or report it, never silence it. |

## 2. Files

| File | Role |
|---|---|
| `scripts/release_note/generate_release_note.py` | Generator: note, tables, `--changes` table |
| `scripts/release_note/architecture_diagram.py` | Diagram and DR-003 maturity (called by the generator) |
| `scripts/release_note/collect_changes.py` | Evidence for the narrative |
| `docs/releases/release_note_score_v<major>_<minor>.rst` | The note |
| `docs/releases/_assets/architecture_v<major>_<minor>.svg` | The diagram |
| `docs/releases/releases.rst` | Release-note `toctree` (explicit list in release order) |

## 3. Generated content

### 3.1 Commands

```bash
# Note with tables, diagram and AI-FILL markers; add --final only for the final note (3.3)
python3 scripts/release_note/generate_release_note.py --release vX.Y.0 --origin vX.W.0 \
    --output docs/releases/release_note_score_vX_Y.rst

# Module version changes origin -> release (input for the narrative)
python3 scripts/release_note/generate_release_note.py --release vX.Y.0 --origin vX.W.0 --changes
```

- `known_good.json` is read from the release tag if it exists, else from the checkout.
- The note run builds `needs.json` with Bazel (3.6); the first run takes minutes.

### 3.2 Note structure

| Section | Content | Source |
|---|---|---|
| Status banner | DRAFT or FINAL (3.3) | `--final` |
| Header | `document` directive, platform name, release tag, origin tag, release date | Arguments; the date is the due date of milestone `v<major>.<minor>` in [eclipse-score/score](https://github.com/eclipse-score/score/milestones) (`TBD` and a warning if missing) |
| Overview | Intro sentence, architecture diagram (3.6), link to DR-003 | Generator |
| Disclaimer | Fixed text | Generator |
| Changes to the Platform | *New Features*, *Breaking Changes* (5) | **AI** |
| Reference Integration scope | Links only: version, source, release notes, Platform Verification Report | Release tag |
| Integrated Software Modules | Table (3.4), `score_platform` first | `known_good.json` group `target_sw` + `score_platform` |
| Associated Infrastructure Modules | Table (3.4) | `known_good.json` group `tooling` |
| Images | Table (3.5) | `PLATFORMS` |
| Known Issues, Upgrade Instructions, Contact | Fixed text | Generator |

- Chapter headings carry an icon from `ICONS` (add one for a new chapter);
  the title and the `~~~` items do not.
- An unknown `known_good.json` group aborts the run; extend `SECTIONS`.

### 3.3 Draft and final

The note is finished before the tag exists, so the state is set explicitly.
Draft is the default; use `--final` only when the user says the note is final.

| | Draft | Final |
|---|---|---|
| Title | Suffix "(DRAFT)" | No suffix |
| Banner | `.. warning::` | `.. note::` with link to the release tag |
| `:status:` | `draft` | `valid` |
| Diagram | DRAFT badge, "planned <date>" | FINAL badge, "released <date>" |

### 3.4 Module tables

| Column | Content |
|---|---|
| Name | Link to the repository at the pinned tag or commit |
| Version | Release pin (`version` is a release): its release tag (`v<ver>` or `<ver>`). Hash pin (`version` is a commit hash): `<sha7> (unreleased)`, also if a tag points at the commit; report it and propose a release pin. |
| Release notes | One link per module release of the release range (4.2), oldest first; unchanged module: its current release |
| Module verification report (software modules only) | `:doc:` link from `docs/verification_report/modules/index.rst`; modules in `MODULE_DOCS`: one link per dependable element |

- Empty cell: `---`, with a warning if a link is missing.
- `MODULE_DOCS` modules publish dependable elements (L.O.B.S.T.E.R. reports)
  in their own versioned docs. The links come from their `searchindex.js` at
  the pinned tag (pages titled "Dependable element: <name>");
  `DEPENDABLE_ELEMENT_LABELS` sets label and order.
- Modules with `"enabled": false` are skipped.

### 3.5 Images table

One row per target platform from `PLATFORMS`; a platform is listed only if its
`requires` path exists at the release ref.

| Column | Content |
|---|---|
| Platform | Operating system and architecture; "(Experimental)" for experimental platforms |
| Artifacts | Release assets: `.../releases/download/<release>/<asset>`, one per line. Platforms without assets (QNX, built with the licensed QNX SDP): link to the build how-to. |
| Comment | What the artifacts contain and how to use them, with how-to links |

| Platform | Artifacts | Built by |
|---|---|---|
| Linux x86_64, Linux aarch64 | `score-platform-linux-<arch>.tar.gz`, `score-showcases-linux-<arch>.tar.gz` | "Linux - Release Archives on Stock Distributions" (`build_and_test_linux_target.yml`) |
| QNX 8.0 x86_64, QNX 8.0 aarch64 | Build how-to (the x86_64 steps follow the aarch64 ones) | --- |
| Red Hat AutoSD x86_64, Red Hat AutoSD aarch64 (Experimental) | qcow2 image, platform and showcases archives | `build_and_test_autosd.yml` |
| EB corbos Linux aarch64 (Experimental) | Platform and showcases archives | `build_and_test_ebclfsa.yml` |

- Creating the release starts the `CI` workflow (`on_repo_change.yml`). Its
  unified pipeline (`unified_workflow.yml`) calls the workflows above, and its
  `release-publish` job uploads all assets once every job has passed, so the
  links point to the release tag. The generator checks at the release ref that
  the workflow still builds each asset and that it is uploaded, else warning
  and no link.
- Final note (`--final`): the generator also checks that the published
  release has each asset; a missing asset gives a warning and no link. If the
  release is not published yet, it warns that the links are not verified;
  regenerate the final note once the `CI` run of the release has passed.
- Platform, asset or how-to added, dropped or renamed → update `PLATFORMS`.
- Images of upstream projects are not S-CORE images; do not list them.

### 3.6 Architecture diagram

Rendered by every note run and embedded in the Overview with `.. figure::`.

| Area | Content |
|---|---|
| Header | Release, DRAFT/FINAL badge, release date, origin, key figures |
| Left column | `score_platform` and group `tooling`; below: target images (dashed = experimental) |
| Right | One tile per software module: on the left version, origin version ("was ..."), NEW and maturity badge (3.7); on the right its components. Modules with more than 5 components span the full width, the others share a row |
| Colour bar | Green = release tag, orange = commit pin; NEW = not in the origin release |
| Legend | Number of modules per maturity level |
| Footer | Commit of the checkout |

- **Components** come from `needs.json` of the checkout (`bazel build
  //:needs_json_file`): every `comp` need in `modules/<module key>/` plus the
  `includes` of the module's `mod` need. A component is left out if all
  feature requirements its component requirements derive from are valid only
  from a later release (`valid_from`). None found: the tile shows "no
  components documented"; report it, do not add components by hand.
  Exception: `UNDOCUMENTED_COMPONENTS` in `architecture_diagram.py` lists the
  components of modules that do not use sphinx-needs for them yet
  (Communication, Config Management), taken from the module docs; it is used
  only while no `comp` need is found, check it on every bump of these modules.
  The generator also records explicit release-scope exclusions where the needs
  do not express the platform's agreed scope: for v1.0, Diagnostics excludes
  the fault library, fault manager and UDS data bridge.
- **Bazel build fails:** fix it; never use another `needs.json` (`--needs` is
  only for reproducing an old diagram).
- **Size:** `:width:` is `DIAGRAM_WIDTH`, a percentage so it scales with the
  page; a click opens the full size. Never set `:height:`.
- **Colours** follow the S-CORE docs theme; change them only in
  `architecture_diagram.py`.
- **Deterministic:** the same inputs (both `known_good.json`, the `PLATFORMS`
  paths, `needs.json`, date, state) give a byte-identical SVG. Check: generate twice
  to a scratch path and `cmp`.

### 3.7 Module maturity (DR-003)

Every software module gets one level of
[DR-003-Strat](https://github.com/eclipse-score/score/blob/main/docs/design_decisions/strategy/DR-003-strat.md).
`assess_maturity()` takes the `maturity` option (`experimental`, `preview`,
`release`) of the module's `mod` need. Only if it is missing, the level is
derived:

| Level | Derived when |
|---|---|
| Experimental | No verification report: no `mod_ver_report` need in `modules/<key>/` and no dependable elements (neither in the module's versioned docs nor published by `reference_integration` via `dependable_element_docs` in `known_good.json`) |
| Preview | A verification report exists and shows gaps (untested or uninspected requirements, missing safety analyses or checklists) |
| Release | Every component requirement is fully verified (`fully_verifies_back`) and inspected (`valid_inspected`; QM: `valid`) |

- Never set a level by hand. A module declares its level in its own `mod`
  need; the derivation rule changes only after agreement.
- The generator prints `maturity (DR-003): ...` with `(mod)` or `(derived)`
  per module.
- The local `needs.json` has no test results, so Release cannot be derived
  locally. Before a final note, check the module verification reports in the
  docs that CI built for the release candidate pull request (preview under
  `pr-<number>/`, or the `github-pages-<sha>` artifact of its `CI` run, kept
  for 3 days) and report modules that would reach Release and borderline
  Preview ones (e.g. report without FMEA/DFA).

## 4. Evidence (`collect_changes.py`)

### 4.1 Command

```bash
python3 scripts/release_note/collect_changes.py --release vX.Y.0 --origin vX.W.0 --output changes.md
```

| Option | Effect |
|---|---|
| `--module <key>` | Only these modules (repeatable) |
| `--include-infra` | Also the infrastructure modules |
| `--module-prs` | Also all merged PRs of a module (slow, deep dive only) |

Needs the release branch pushed (commits are compared through the GitHub API)
and `GITHUB_TOKEN` set (never print it).

### 4.2 Release range

The module releases between the origin pin and the pin. The module tables
(3.4) use the same function, `releases_between()`.

- A published GitHub release counts if the pin contains its tag and the origin
  pin does not. Releases on maintenance branches are skipped; tags without a
  GitHub release are ignored.
- Read **all** releases of the range: a change of an intermediate release
  matters for an integrator coming from the origin, unless a later release
  takes it back (5.3).

### 4.3 Output

| Section | Content |
|---|---|
| reference_integration | Merged PRs and closed issues, origin tag → release branch |
| Commits without PR | Direct commits on the release branch with their files (commits that only touch `docs/releases/` are left out) |
| Removed or renamed files | Per directory, without `docs/` and `patches/` |
| Per changed module | Compare link origin pin → pin, then the parts below per release of the range |

| Part per module release | Content |
|---|---|
|  Headed sections | Breaking, deprecations, removals, public API, migrations, features; with impact hints |
|  Candidate lines | Matching list items elsewhere in the release text |
|  Release scope | Every PR of "What's Changed", marked `review` or `skip? (<reason>)`; reverts are always `review (revert/restore, check the net effect)` |
|  Follow-ups | Under a `review` PR: *same files changed again in a later release* with those PRs and a *net diff* command. Repo-wide files (root `MODULE.bazel`, `BUILD`, `.bazelrc`, `.github/`, docs) do not count. |

## 5. Narrative (AI-FILL)

*Changes to the Platform* has two chapters, *New Features* and *Breaking
Changes*, with **platform-level** changes only. Module internals stay in the
module release notes, which the tables link.

### 5.1 What is platform-level

1. **Module set:** new, removed or renamed modules; major version jumps
   (`--changes` table).
2. **reference_integration:** images and platforms, Bazel and toolchain
   updates, build and integration mechanisms, demos, documentation or process
   deliverables.
3. **Cross-module changes:** the same change in several modules.
4. **Module breaking changes that affect integrators or other modules** (e.g.
   a removed flag that `known_good.json` still sets).

### 5.2 Step 1: one pass per release

Classify each module release in its own pass: one module, one release,
nothing else in view. This keeps the context small and the decisions
independent. The evidence of reference_integration (PRs, commits without PR,
removed files) is one more pass.

| Step | Rule |
|---|---|
| Scope | The "What's Changed" list. Without it, use only the headed sections and candidate lines and say so in the report; do not rebuild the scope from `git log`. |
| Read | Every `review` PR: title, description, author; the diff if that is not enough. Commits without PR: `git show`. |
| Skip | CI/workflow, dependency bumps, Bazel visibility, requirements or docs only, repo sync, agent tooling, pin bumps. The `skip?` marks are title-based hints; confirm them. Never skip a revert or restore. |
| Notable | Breaking API or behaviour changes, deprecations, new public features or libraries, removed or renamed mechanisms of reference_integration. Bug fixes are not notable, unless they undo a breaking change or feature of an earlier release of the range (class `revert`). |
| Record | One candidate line per notable item: module, release, link, class (breaking, feature, revert), impact-hint verdict, follow-up PRs if listed. Each statement of the sections "Breaking", "Upgrade instructions", "Removed" and "Deprecated" is its own line. |

Result: one candidate list per pass, without platform filter and without
wording.

### 5.3 Step 2: merge and decide

Put all candidate lists together and work through them in this order:

1. **Merge** related candidates into one item: the same change in several
   modules; a deprecation and its later removal; a follow-up of an
   announcement in the previous platform release note; a chain of changes to
   the same API, flag or target (renamed A → B, later B → C: one item
   "A → C").
2. **Check the net effect** of every candidate with follow-up PRs or of class
   `revert`: read the net diff in a clone of the module
   (`git clone --filter=blob:none <repo>`).
   - Same as at the origin pin → drop it; report it as "net zero" with the
     PRs that took it back.
   - Different from what was first released (e.g. compatibility shim, restored
     default) → describe the end state only.
   - The diff does not settle it → keep a breaking item and report it as "net
     effect unclear".
3. **Filter:** keep platform-level items only (5.1).
4. **Classify:**

   | Class | Criteria |
   |---|---|
   | Breaking — reference_integration | Removed or renamed script, target, configuration file or mechanism (read the PR that removed it) |
   | Breaking — module | Removed or renamed module, target, flag or public API, or changed behaviour that requires action; only if reference_integration or applications use it (say which) |
   | New feature | New module, platform, image, integration capability or deliverable; module feature visible across the platform |
   | Omit | Everything else. When unsure: omit and report it. |

5. **Account for every candidate:** it ends in the note or in the report with
   a reason; nothing is dropped silently.

- **Impact hints** are leads: valid only if the hit really uses what changed;
  a shared name alone is a false alarm.
- **PR labels** (`breaking`, `feature`) are not used consistently; decide from
  the description and the release note.

### 5.4 Writing rules

- One `~~~` subsection per item: short noun-phrase title, written for
  integrators, with RST links (`` `text <url>`__ ``) to the PR, issue, commit
  or module release note. Name new scripts, targets and settings.
- Order: module set → integration and build → images and platforms → tests →
  documentation. Breaking changes: reference_integration first, then the
  modules in table order.
- Every breaking change ends with "Action required: ...".
- Write ``reference_integration``, never "this repository" (the note is read
  outside the repository).
- How reference_integration itself handles a change (patch, workaround,
  excluded tests) goes into a ``.. note::`` starting with "Important for
  integrators:", only if it matters for integrators.
- Remove *Breaking Changes* only if there is none. No `AI-FILL` marker may
  remain.
- Same inputs → same items; only the wording may differ.

### 5.5 Known limits

| Limit | Consequence |
|---|---|
| Release text without headed sections and without "What's Changed" | No module evidence; say so in the report, do not guess. |
| Long release scopes | Still read every `review` PR; report the number per module. |
| Origin tagged on a side commit | "What's Changed" may list PRs already in the origin; drop those the origin release note lists. |
| Hash pins | Changes after the latest tag on the pinned commit are not covered. |
| Change taken back in other files | Follow-ups match by file only; a behaviour restored elsewhere (e.g. a default in another configuration) is not linked. Report unclear cases. |
| Impact hints | Text search in `known_good.json`, `.bazelrc`, `bazel_common`, `patches`, `images`, `showcases` and the integration tests; they do not understand code. |

## 6. Validation and report

### 6.1 Checks

- [ ] `grep -n "AI-FILL" <note>` is empty.
- [ ] Every generator warning is fixed or reported.
- [ ] The SVG was written by this run; the Overview figure uses `DIAGRAM_WIDTH`.
- [ ] Every software module has a maturity badge.
- [ ] The note is the last entry of the `toctree` in `releases.rst` (explicit
      list; a glob would sort `v0_10` before `v0_5`).
- [ ] The Artifacts column links every asset of `PLATFORMS`; scope links
      point to the release tag.
- [ ] Every item has a PR, issue, commit or release-note link.
- [ ] Every new module of the `--changes` table, every removed mechanism of
      reference_integration and every breaking candidate is in the note or in
      the report.
- [ ] Optional (heavy, CI runs it): `bazel run --lockfile_mode=error //:docs_shim -- --github_user=eclipse-score --github_repo=reference_integration`.

### 6.2 Report

- Paths of note and diagram; state (draft or final).
- Generator warnings.
- Hash pins, each with a proposed release pin.
- Modules shown with "no components documented".
- Maturity per module (`mod` or derived) and borderline cases (3.7).
- Omitted candidates with module, release, link and reason, including "net
  zero" and "net effect unclear" (5.3).
- Items that disappeared or changed compared to the previous version of the
  note.
- Modules without releases in the range or without module evidence; PRs read
  per module.
- Anything that could not be verified.
