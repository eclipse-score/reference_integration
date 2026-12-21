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
"""ITF policy that puts the platform and the showcases on a QNX board booting its own image.

The ``deploy`` role of board.itf.yaml uploads one tar of ``//deploy`` and the showcases and unpacks it under ``root``.
It links ``/showcases`` and each ``/usr/bin/<name>`` of the tar into the unpacked tree with ``ln -sP``.
The showcases then find the platform at the absolute paths they expect, and the next boot drops the links.
The session also routes multicast out of the interface the SSH session arrives on, so DLT reaches the test host.
A lock directory beside ``root`` keeps a second session off the board until the first one ends.
Each board command costs a login shell, so each step sends one script and decides from its output.
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import shlex
import socket
import tarfile
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Protocol

from score.itf.core import capability, state

logger = logging.getLogger(__name__)

#: How long one board command may run, in seconds, unless it says otherwise.
COMMAND_TIMEOUT_S = 180.0

_MULTICAST_NET = "224.0.0.0/4"
_SAFE_PATH = re.compile(r"/[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*")
_ROOT_MARKER = ".score_pit"
_DIGEST_FILE = ".deploy.sha256"
_IFCONFIG_MARK = "=== ifconfig"


class Command(Protocol):
    __contract__ = "exec.command"

    def exec(self, command: str, timeout: float | None = 30.0) -> tuple[int, bytes]: ...


class Files(Protocol):
    __contract__ = "files.transfer"

    def upload(self, local_path, remote_path): ...


@dataclass
class DeploySettings:
    """The ``with:`` settings of the ``deploy`` role.

    ``runtime_dirs`` lists, separated by spaces, the writable directories the deploy expects, such as ``/run``.
    ``dlt_host`` is the test host's address on the board's network; empty means the SSH client address.
    """

    archive: str
    root: str = "/data/score_pit"
    runtime_dirs: str = "/run"
    dlt_host: str = ""
    stale_lock_s: int = 7200
    unpack_timeout_s: int = 900


def checked_path(path: str, setting: str, depth: int = 1) -> str:
    """Return ``path`` without a trailing slash.

    Raises ValueError unless ``path`` is absolute, made of plain names and at least ``depth`` levels deep.
    The policy passes such paths to ``rm``, so ``.`` and ``..`` are refused too.
    """
    path = path.rstrip("/")
    parts = path.split("/")
    if not _SAFE_PATH.fullmatch(path) or "." in parts or ".." in parts or len(parts) - 1 < depth:
        raise ValueError(f"{setting} must be an absolute path of plain names at least {depth} deep, not {path!r}")
    return path


def read_deploy(archive: Path) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Return the board paths the tar ``archive`` links and the names of the executables it holds.

    A path under ``usr/`` links at its third level (``/usr/bin/crypto``), since the board has its own ``/usr/bin``.
    Any other path links at its first level (``/showcases``).
    An executable is a file without a dot in its name, directly in a ``bin`` directory or in a ``usr/bin/<name>``
    directory, because the bundles mark every file executable.
    Raises ValueError when the tar holds no files, or a path that is not made of plain names.
    """
    links: set[str] = set()
    processes: set[str] = set()
    with tarfile.open(archive) as tar:
        for member in tar.getmembers():
            parts = PurePosixPath(member.name).parts
            if not parts:
                continue
            depth = 3 if parts[0] == "usr" else 1
            if len(parts) >= depth:
                link = "/" + "/".join(parts[:depth])
                if not _SAFE_PATH.fullmatch(link) or ".." in parts:
                    raise ValueError(f"{archive} holds {member.name}, which is not a path of plain names")
                links.add(link)
            if not member.isfile() or "." in parts[-1]:
                continue
            if parts[-2:-1] == ("bin",) or (parts[:2] == ("usr", "bin") and len(parts) == 4):
                processes.add(parts[-1])
    if not links:
        raise ValueError(f"{archive} holds no files, so it is not a deploy tar")
    return tuple(sorted(links)), tuple(sorted(processes))


def interface_of(ifconfig: str, address: str) -> str:
    """Return the interface that ``ifconfig`` output lists with the IPv4 ``address``.

    Raises RuntimeError when no interface has ``address``.
    """
    interface = None
    for line in ifconfig.splitlines():
        if line and not line[0].isspace():
            interface = line.split(":", 1)[0]
        elif line.split()[:2] == ["inet", address] and interface:
            return interface
    raise RuntimeError(f"no interface of the board has the address {address}")


def tagged(output: str) -> defaultdict[str, list[str]]:
    """Group the lines ``<tag> <value>`` of a board script's output by tag."""
    lines: defaultdict[str, list[str]] = defaultdict(list)
    for line in output.splitlines():
        tag, _, value = line.strip().partition(" ")
        if tag:
            lines[tag].append(value)
    return lines


def link_targets(values: Iterable[str]) -> dict[str, str]:
    """Map each path to its link target, from the values of ``link <path> <target>`` lines; empty when no link."""
    targets = {}
    for value in values:
        path, _, target = value.partition(" ")
        targets[path] = target.strip()
    return targets


def ssh_addresses_of(value: str) -> tuple[str, str]:
    """Return the client and the board address from the value of ``$SSH_CONNECTION``."""
    fields = value.split()
    if len(fields) != 4:
        raise RuntimeError(f"the board gives no client and server address in $SSH_CONNECTION: {fields}")
    return fields[0], fields[2]


class BoardDeploy:
    """The deploy of one session on the board, and everything that session changed there.

    :meth:`close` undoes only what this session did: the links it made, its processes and its lock.
    """

    def __init__(self, command: Command, files: Files, settings: DeploySettings):
        self._command = command
        self._files = files
        self.archive = Path(settings.archive)
        if not self.archive.is_file():
            raise ValueError(f"the archive setting names {settings.archive}, which is not a file in {Path.cwd()}")
        self.root = checked_path(settings.root, "root", depth=2)
        self.runtime_dirs = tuple(checked_path(d, "runtime_dirs") for d in settings.runtime_dirs.split())
        self.dlt_host = settings.dlt_host
        self.stale_lock_s = settings.stale_lock_s
        self.unpack_timeout_s = settings.unpack_timeout_s
        self.links, self.processes = read_deploy(self.archive)
        with self.archive.open("rb") as stream:
            self.digest = hashlib.file_digest(stream, "sha256").hexdigest()
        self.lock_dir = f"{self.root}.lock"
        self.runtime_root = f"{self.root}-runtime"
        self.session_file = f"{self.root}.links"
        self.owner = f"{socket.gethostname()}:{os.getpid()}"
        self._locked = False
        self._linked: list[str] = []

    def _exec(self, command: str, timeout: float = COMMAND_TIMEOUT_S) -> tuple[int, str]:
        exit_code, output = self._command.exec(command, timeout=timeout)
        return exit_code, output.decode(errors="replace")

    def _run(self, command: str, what: str, timeout: float = COMMAND_TIMEOUT_S) -> str:
        exit_code, text = self._exec(command, timeout)
        if exit_code != 0:
            raise RuntimeError(f"{what} failed on the board (exit {exit_code}): {command}\n{text}")
        return text

    def lock(self) -> None:
        """Take the board for this session.

        A lock older than ``stale_lock_s`` belongs to a session that died, so it is broken.
        Raises RuntimeError naming the owner when another session holds the board.
        """
        lock = shlex.quote(self.lock_dir)
        take = f"mkdir {lock} 2>/dev/null && echo {shlex.quote(self.owner)} $(date +%s) > {lock}/owner"
        if self._exec(take)[0] == 0:
            self._locked = True
            return
        fields = self._run(f"cat {lock}/owner 2>/dev/null; date +%s", "reading the board lock").split()
        owner, since = (fields[0], fields[1]) if len(fields) == 3 else ("an unknown session", "")
        now = fields[-1] if fields else ""
        age = int(now) - int(since) if since.isdigit() and now.isdigit() else None
        if age is None or age <= self.stale_lock_s:
            raise RuntimeError(
                f"the board is in use by {owner}, which holds {self.lock_dir}. Remove it if that session is gone."
            )
        logger.warning("Breaking the board lock of %s, taken %d s ago", owner, age)
        self._run(f"rm -rf {lock} && {take}", "taking the board lock")
        self._locked = True

    def unpack(self) -> None:
        """Unpack the tar into ``root``, unless ``root`` records the SHA-256 of this tar.

        The tar unpacks into ``<root>.new``, which replaces ``root`` only when the unpack succeeded.
        Raises RuntimeError when ``root`` exists without a marker or digest file of this policy, so a directory of the
        board is never deleted.
        """
        root, staging, remote_archive = (shlex.quote(p) for p in (self.root, f"{self.root}.new", f"{self.root}.tar.gz"))
        recorded = self._run(
            f"if [ -f {root}/{_DIGEST_FILE} ]; then cat {root}/{_DIGEST_FILE}; "
            f"elif [ -e {root} ] && [ ! -f {root}/{_ROOT_MARKER} ]; then echo foreign; fi",
            f"reading {self.root}/{_DIGEST_FILE}",
        ).strip()
        if recorded == self.digest:
            logger.info("%s holds this tar already", self.root)
            return
        if recorded == "foreign":
            raise RuntimeError(f"{self.root} exists and was not made by the board policy, so it is not replaced")
        self._run(
            f"rm -rf {staging} {remote_archive} && mkdir -p {staging} && touch {staging}/{_ROOT_MARKER}",
            f"preparing {self.root}.new",
        )
        self._files.upload(str(self.archive), f"{self.root}.tar.gz")
        self._run(
            f"(cd {staging} && tar xzf {remote_archive}); rc=$?; rm -f {remote_archive}; exit $rc",
            f"unpacking {self.root}.tar.gz",
            timeout=self.unpack_timeout_s,
        )
        self._run(
            f"echo {self.digest} > {staging}/{_DIGEST_FILE} && rm -rf {root} && mv {staging} {root}",
            f"replacing {self.root}",
            timeout=self.unpack_timeout_s,
        )

    def _owns(self, target: str) -> bool:
        return any(target.startswith(own + "/") for own in (self.root, self.runtime_root))

    def _slay_lines(self) -> list[str]:
        """Return the script line that kills every process named like an executable of the deploy, if it has any.

        ``slay -f`` does not prompt when several processes share a name, which would hang the SSH command.
        """
        if not self.processes:
            return []
        return [f"slay -f -Q -s SIGKILL {' '.join(map(shlex.quote, self.processes))} >/dev/null 2>&1"]

    def _survey(self) -> tuple[dict[str, str], str]:
        """Stop the deploy's processes and return the link targets of the paths to clear and the SSH interface.

        The paths are those of the session file, the deploy's links and the runtime directories.
        """
        paths = " ".join([*self.links, *self.runtime_dirs])
        exit_code, text = self._exec(
            "; ".join(
                [
                    "command -v slay >/dev/null 2>&1 || { echo no slay; exit 3; }",
                    *self._slay_lines(),
                    'echo "ssh $SSH_CONNECTION"',
                    f"for p in $(cat {shlex.quote(self.session_file)} 2>/dev/null) {paths}; "
                    'do echo "link $p $(readlink $p 2>/dev/null)"; done',
                    f"echo {_IFCONFIG_MARK}",
                    "ifconfig",
                ]
            )
        )
        if exit_code == 3 and "no slay" in text:
            raise RuntimeError("the board has no slay, which the policy needs to stop the deploy's processes")
        if exit_code != 0:
            raise RuntimeError(f"surveying the board failed (exit {exit_code}):\n{text}")
        head, _, ifconfig = text.partition(_IFCONFIG_MARK)
        lines = tagged(head)
        _, server = ssh_addresses_of(lines["ssh"][0] if lines["ssh"] else "")
        return link_targets(lines["link"]), interface_of(ifconfig, server)

    def link(self) -> None:
        """Clear what an earlier session left, link the tree into place, link runtime dirs and route multicast.

        Raises RuntimeError, before linking anything, when the board has a path of its own where the deploy links.
        """
        targets, interface = self._survey()
        leftovers = [path for path, target in targets.items() if self._owns(target) and _SAFE_PATH.fullmatch(path)]
        found = tagged(
            self._run(
                "; ".join(
                    [
                        *(f"rm -f {path} || echo stuck {path}" for path in leftovers),
                        *(f"{{ [ -e {link} ] || [ -L {link} ]; }} && echo taken {link}" for link in self.links),
                        *(f"[ -d {path} ] || echo missing {path}" for path in self.runtime_dirs),
                        "true",
                    ]
                ),
                "clearing what an earlier session left",
            )
        )
        if found["stuck"]:
            raise RuntimeError(f"removing {', '.join(found['stuck'])}, left by an earlier session, failed")
        if found["taken"]:
            raise RuntimeError(
                f"the board has {', '.join(found['taken'])} of its own, so the deploy cannot link its own there"
            )
        missing = found["missing"]
        steps = [f"echo {shlex.quote(' '.join([*self.links, *missing]))} > {shlex.quote(self.session_file)}"]
        for link in self.links:
            steps += [f"ln -sP {self.root}{link} {link}", f"echo linked {link}"]
        for path in missing:
            backing = self.runtime_root + path
            steps += [f"rm -rf {backing}", f"mkdir -p {backing}", f"ln -sP {backing} {path}", f"echo linked {path}"]
        exit_code, text = self._exec(" && ".join(steps))
        self._linked += tagged(text)["linked"]
        if exit_code != 0:
            raise RuntimeError(f"linking the deploy failed on the board (exit {exit_code}):\n{text}")
        self._route_multicast(interface)

    def ssh_addresses(self) -> tuple[str, str]:
        """Return the client and the board address of the SSH session, from ``$SSH_CONNECTION`` on the board."""
        return ssh_addresses_of(self._run("echo $SSH_CONNECTION", "reading the SSH session addresses"))

    def host_address(self) -> str:
        """Return the test host's address on the board's network: ``dlt_host``, else the SSH client address."""
        return self.dlt_host or self.ssh_addresses()[0]

    def _route_multicast(self, interface: str) -> None:
        """Route multicast out of ``interface``, unless a multicast route exists.

        Logs a warning when the existing route leaves through another interface, where DLT does not reach the host.
        """
        command = (
            f"route add -net {_MULTICAST_NET} -interface {shlex.quote(interface)} 2>&1; "
            "rc=$?; [ $rc = 0 ] || netstat -rn; exit $rc"
        )
        exit_code, text = self._exec(command)
        if exit_code == 0:
            return
        if "already in table" not in text:
            raise RuntimeError(f"routing multicast failed on the board (exit {exit_code}): {command}\n{text}")
        current = next((line.split()[-1] for line in text.splitlines() if line.startswith(_MULTICAST_NET)), None)
        if current is not None and current != interface:
            logger.warning(
                "Multicast leaves the board through %s, not %s, so DLT may not reach the host", current, interface
            )

    def close(self) -> None:
        """Undo what this session did on the board, step by step, even when a step fails.

        It removes only the links that still point into the deploy, and the lock only while this session owns it.
        Raises RuntimeError listing every step that failed.
        """
        if not self._locked:
            return
        self._locked = False
        lock = shlex.quote(self.lock_dir)
        exit_code, text = self._exec(
            "; ".join(
                [
                    *self._slay_lines(),
                    *(f"echo link {path} $(readlink {path} 2>/dev/null)" for path in self._linked),
                    f"echo owner $(cat {lock}/owner 2>/dev/null)",
                ]
            )
        )
        if exit_code != 0:
            raise RuntimeError(
                f"surveying the board for the cleanup failed (exit {exit_code}), so {self.lock_dir} stays"
            )
        lines = tagged(text)
        own = [path for path, target in link_targets(lines["link"]).items() if self._owns(target)]
        steps = ["ok=1", *(f"rm -f {path} || {{ echo stuck {path}; ok=0; }}" for path in own)]
        steps.append(f"[ $ok = 1 ] && rm -f {shlex.quote(self.session_file)}")
        if lines["owner"][:1] and lines["owner"][0].split()[:1] == [self.owner]:
            steps.append(f"rm -rf {lock} || echo stuck {self.lock_dir}")
        exit_code, text = self._exec("; ".join([*steps, "true"]))
        errors = [f"removing {path} failed" for path in tagged(text)["stuck"]]
        if exit_code != 0:
            errors.append(f"the cleanup command failed (exit {exit_code}): {text}")
        if errors:
            raise RuntimeError("cleaning up the board failed:\n" + "\n".join(errors))


class Deploy(Protocol):
    __contract__ = "board.deploy"

    def lock(self) -> None: ...
    def unpack(self) -> None: ...
    def link(self) -> None: ...


@capability("board.deploy", label="deploy")
def make_deploy(command: Command, files: Files, config: DeploySettings) -> Iterator[BoardDeploy]:
    """The deploy of the session; its teardown undoes what the session did on the board."""
    deploy = BoardDeploy(command, files, DeploySettings(**config))
    try:
        yield deploy
    finally:
        deploy.close()


@state("deploy.locked", after=("shell.open",), label="lock_board")
def lock_board(deploy: Deploy) -> None:
    deploy.lock()


@state("deploy.unpacked", after=("deploy.locked",), label="unpack_deploy")
def unpack_deploy(deploy: Deploy) -> None:
    deploy.unpack()


@state("deploy.linked", after=("deploy.unpacked",), label="link_deploy")
def link_deploy(deploy: Deploy) -> None:
    deploy.link()
