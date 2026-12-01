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

"""Checks that a pull request title and description form a Conventional Commits 1.0.0 message.

The title comes from PR_TITLE and the description from PR_BODY.
The squash merge turns them into the commit subject and body on main.
The description may be empty but must stay at most BODY_MAX characters long, not counting HTML comments.
Each violation prints as a GitHub error annotation, and any violation makes the exit status 1.
The job summary lists every rule as met, broken or not judged.
On a violation, the same list for the PR comment goes to the file that PR_COMMENT_FILE names.
"""

import os
import re
import sys

TYPES = ("build", "chore", "ci", "docs", "feat", "fix", "perf", "refactor", "revert", "style", "test")
TITLE_EXAMPLE = "fix(images): boot the QNX aarch64 QEMU image"
# The first line of the bot comment, by which the workflow finds the comment again.
COMMENT_MARKER = "<!-- pr-description-check -->"
TITLE_MIN = 10
TITLE_MAX = 72
# Long enough for what changes and why, short enough for a commit message; reports belong in PR comments.
BODY_MAX = 5000

PASS = "pass"
FAIL = "fail"
# A rule that cannot be judged because the title has no "<type>(<scope>): " prefix to split.
SKIP = "skip"
_ICONS = {PASS: "✅", FAIL: "❌", SKIP: "➖"}

# "<type>[(<scope>)][!]: <description>", with exactly one space after the colon.
_TITLE = re.compile(r"^(?P<type>\w+)(?:\((?P<scope>[^()]*)\))?!?: (?P<description>\S.*)$")
_SCOPE = re.compile(r"^[a-z0-9][a-z0-9_/.-]*$")
# A capitalized word such as "Add", while acronyms such as "QNX" stay allowed.
_CAPITALIZED = re.compile(r"^[A-Z][a-z]")
# Past tense, third person and gerund forms of the verbs that usually open a title.
_NOT_IMPERATIVE = re.compile(
    r"^(?:add|fix|remov|updat|chang|implement|refactor|enabl|disabl|mov|renam|clos|introduc|improv|"
    r"clean|bump|creat|delet|support|integrat|replac|rework|merg)(?:ed|es|s|ing)$",
    re.IGNORECASE,
)
_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)


def _result(rule, failure):
    """Returns the (rule, status, detail) triple, which passes when failure is empty."""
    return (rule, FAIL, failure) if failure else (rule, PASS, "")


def title_results(title):
    """Returns one (rule, status, detail) triple per title rule, in reading order."""
    title = title.strip()
    match = _TITLE.match(title)
    results = [
        _result("Title follows `<type>(<scope>): <description>`", "" if match else f"Use e.g. `{TITLE_EXAMPLE}`."),
        _result(
            f"Title is {TITLE_MIN} to {TITLE_MAX} characters long",
            "" if TITLE_MIN <= len(title) <= TITLE_MAX else f"It has {len(title)}.",
        ),
    ]
    rules = [
        f"Type is one of {', '.join(f'`{t}`' for t in TYPES)}",
        "Scope, when present, is a lowercase noun such as `images`",
        "Description starts in lowercase",
        "Description uses the imperative mood",
        "Title has no trailing period",
    ]
    if not match:
        return results + [(rule, SKIP, "Needs the format above.") for rule in rules]

    kind, scope, description = match["type"], match["scope"], match["description"]
    first_word = description.split(maxsplit=1)[0]
    failures = [
        "" if kind in TYPES else f"`{kind}` is not one of them.",
        "" if scope is None or _SCOPE.match(scope) else f"`{scope}` is not.",
        f"Write `{first_word.lower()}`." if _CAPITALIZED.match(first_word) else "",
        f"Write e.g. `add`, not `{first_word}`." if _NOT_IMPERATIVE.match(first_word) else "",
        "Drop the final `.`." if title.endswith(".") else "",
    ]
    return results + [_result(rule, failure) for rule, failure in zip(rules, failures)]


def body_text(body):
    """Returns the description without HTML comments, such as the guidance of .github/pull_request_template.md."""
    return _COMMENT.sub("", body.replace("\r\n", "\n")).strip()


def body_results(body):
    """Returns one (rule, status, detail) triple per description rule."""
    length = len(body_text(body))
    rule = f"Description is at most {BODY_MAX} characters long"
    failure = (
        f"It has {length}. Keep what changes and why; move logs and reports into a PR comment."
        if length > BODY_MAX
        else ""
    )
    return [_result(rule, failure)]


def _errors(results):
    return [f"{rule}: {detail}" for rule, status, detail in results if status == FAIL]


def check_title(title):
    """Returns the violations of the title rules, one message each."""
    return _errors(title_results(title))


def check_body(body):
    """Returns the violations of the description rules, one message each."""
    return _errors(body_results(body))


def report(results):
    """Returns the Markdown that marks every rule and shows the expected message shape."""
    failed = any(status == FAIL for _, status, _ in results)
    heading = "need changes" if failed else "follow Conventional Commits"
    lines = [COMMENT_MARKER, f"### Pull request title and description {heading}", ""]
    for rule, status, detail in results:
        lines.append(f"- {_ICONS[status]} {rule}" + (f" — {detail}" if detail else ""))

    if failed:
        lines += [
            "",
            "Title and description form one [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) message:",
            "",
            "```text",
            TITLE_EXAMPLE,
            "",
            "What changes and why, in plain text.",
            "```",
            "",
            "The check runs again on every edit of the title or description.",
        ]

    return "\n".join(lines) + "\n"


def main():
    results = title_results(os.environ.get("PR_TITLE", "")) + body_results(os.environ.get("PR_BODY", ""))
    errors = _errors(results)
    for error in errors:
        print(f"::error title=Pull request description::{error}")

    text = report(results)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as out:
            out.write(text)

    comment = os.environ.get("PR_COMMENT_FILE")
    if comment and errors:
        with open(comment, "w", encoding="utf-8") as out:
            out.write(text)

    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
