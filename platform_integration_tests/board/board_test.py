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
"""Unit tests of the board policy and the board plugin, against a fake board that answers by command."""

import hashlib
import io
import logging
import tarfile

import pytest
from board_plugin import BoardTarget
from board_policy import BoardDeploy, DeploySettings, checked_path, interface_of, make_deploy, read_deploy

IFCONFIG = """lo0: flags=8049<UP,LOOPBACK,RUNNING,MULTICAST> metric 0 mtu 16384
\tinet 127.0.0.1 netmask 0xff000000
emac0: flags=8943<UP,BROADCAST,RUNNING,PROMISC,SIMPLEX,MULTICAST> metric 0 mtu 1500
bridge0: flags=8843<UP,BROADCAST,RUNNING,SIMPLEX,MULTICAST> metric 0 mtu 1500
\tinet 192.168.1.1 netmask 0xffffff00 broadcast 192.168.1.255
emac1: flags=8843<UP,BROADCAST,RUNNING,SIMPLEX,MULTICAST> metric 0 mtu 1500
\tinet 192.168.2.1 netmask 0xffffff00 broadcast 192.168.2.255
"""

SSH_CONNECTION = "192.168.2.254 50110 192.168.2.1 22"

LINKS = ("/showcases", "/usr/bin/crypto", "/usr/bin/datarouter", "/usr/bin/launch_manager")

#: Keys of the commands each step sends, which tests use to give a command its reply.
SURVEY = "command -v slay"
CLEAR = "echo taken"
LINK = "ln -sP"
ROUTE = "route add"
CLOSE_SURVEY = "echo owner"
CLOSE = "ok=1"


def survey(links=None, ssh=SSH_CONNECTION):
    """Return the reply of the board survey with the link targets ``links`` and no link at the other paths."""
    lines = [f"ssh {ssh}", *(f"link {path} {target}" for path, target in (links or {}).items())]
    return (0, "\n".join([*lines, "=== ifconfig", IFCONFIG]).encode())


#: A board without the deploy: free paths, no lock, the SSH session arriving from 192.168.2.254 on emac1.
FRESH_BOARD = {
    SURVEY: survey(),
    "echo $SSH_CONNECTION": (0, f"{SSH_CONNECTION}\n".encode()),
    "echo foreign": (0, b""),
}


class FakeBoard:
    """Answers each command with the reply of the first key the command contains, test replies before
    :data:`FRESH_BOARD`, else exit code 0 and no output."""

    def __init__(self, replies=None):
        self.replies = [*(replies or {}).items(), *FRESH_BOARD.items()]
        self.commands = []
        self.timeouts = []
        self.uploads = []

    def exec(self, command, timeout=30.0):
        self.commands.append(command)
        self.timeouts.append(timeout)
        return next((reply for key, reply in self.replies if key in command), (0, b""))

    def upload(self, local_path, remote_path):
        self.commands.append(f"<upload {remote_path}>")
        self.timeouts.append(None)
        self.uploads.append((local_path, remote_path))

    def index(self, fragment):
        """Return the position of the first command containing ``fragment``."""
        return next(i for i, command in enumerate(self.commands) if fragment in command)

    def command(self, fragment):
        """Return the first command containing ``fragment``."""
        return self.commands[self.index(fragment)]

    def sent(self, fragment):
        return any(fragment in command for command in self.commands)


def _make_tar(path, names, directories=()):
    with tarfile.open(path, "w:gz") as tar:
        for name in directories:
            info = tarfile.TarInfo(name)
            info.type = tarfile.DIRTYPE
            tar.addfile(info)
        for name in names:
            info = tarfile.TarInfo(name)
            info.size = len(name)
            info.mode = 0o755
            tar.addfile(info, io.BytesIO(name.encode()))
    return path


@pytest.fixture
def archive(tmp_path):
    return _make_tar(
        tmp_path / "deploy.tar.gz",
        [
            "./usr/bin/launch_manager",
            "./usr/bin/crypto/crypto_daemon",
            "./usr/bin/datarouter/etc/logging.json",
            "./usr/bin/datarouter/etc/filters",
            "./showcases/bin/cli",
            "./showcases/bin/run_crypto_check.sh",
            "./showcases/data/crypto/crypto_daemon_minimal.bin",
            "showcases/data/config",
        ],
        directories=["./", "./usr/", "./showcases/bin/"],
    )


def _deploy(board, archive, **settings):
    return BoardDeploy(board, board, DeploySettings(archive=str(archive), **settings))


def _locked(board, archive, **settings):
    deploy = _deploy(board, archive, **settings)
    deploy.lock()
    return deploy


def _owned_by(deploy):
    return (0, f"owner {deploy.owner} 1000\n".encode())


def test_read_deploy_links_top_level_paths_and_usr_entries(archive):
    links, _ = read_deploy(archive)

    assert links == LINKS


def test_read_deploy_names_only_executables_in_bin_directories(archive):
    _, processes = read_deploy(archive)

    assert processes == ("cli", "crypto_daemon", "launch_manager")


def test_read_deploy_rejects_empty_tar(tmp_path):
    with pytest.raises(ValueError, match="holds no files"):
        read_deploy(_make_tar(tmp_path / "empty.tar.gz", []))


@pytest.mark.parametrize("name", ["./my showcases/a", "./showcases$(reboot)/a", "../etc/passwd"])
def test_read_deploy_rejects_paths_that_are_not_plain_names(tmp_path, name):
    with pytest.raises(ValueError, match="not a path of plain names"):
        read_deploy(_make_tar(tmp_path / "odd.tar.gz", [name]))


@pytest.mark.parametrize(
    "path", ["/", "/data", "data/x", "/data/../etc", "/data/.", "/data/my dir", "/data/$HOME", "/data;reboot"]
)
def test_checked_path_rejects_unsafe_paths(path):
    with pytest.raises(ValueError):
        checked_path(path, "root", depth=2)


def test_settings_reject_missing_archive_and_unsafe_runtime_dir(tmp_path, archive):
    board = FakeBoard()
    with pytest.raises(ValueError, match="not a file"):
        _deploy(board, tmp_path / "missing.tar.gz")
    with pytest.raises(ValueError, match="runtime_dirs"):
        _deploy(board, archive, runtime_dirs="/run /tmp/..")


def test_interface_of_finds_interface_by_address():
    assert interface_of(IFCONFIG, "192.168.2.1") == "emac1"
    with pytest.raises(RuntimeError, match="10.0.0.1"):
        interface_of(IFCONFIG, "10.0.0.1")


def test_lock_takes_free_board(archive):
    board = FakeBoard()

    deploy = _locked(board, archive)

    assert board.commands[0].startswith("mkdir /data/score_pit.lock 2>/dev/null && echo ")
    assert deploy.owner in board.commands[0]


def test_lock_refuses_board_held_by_live_session(archive):
    board = FakeBoard(
        {"mkdir /data/score_pit.lock": (1, b""), "cat /data/score_pit.lock/owner": (0, b"ci:42 1000\n1500\n")}
    )

    with pytest.raises(RuntimeError, match="in use by ci:42"):
        _locked(board, archive)


def test_lock_breaks_stale_lock(archive):
    board = FakeBoard(
        {"mkdir /data/score_pit.lock": (1, b""), "cat /data/score_pit.lock/owner": (0, b"ci:42 1000\n9000\n")}
    )
    board.replies.insert(0, ("rm -rf /data/score_pit.lock && mkdir", (0, b"")))

    _locked(board, archive, stale_lock_s=7200)

    assert any(command.startswith("rm -rf /data/score_pit.lock && mkdir") for command in board.commands)


def test_unpack_stages_then_replaces_root_in_order(archive):
    board = FakeBoard()
    deploy = _locked(board, archive)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()

    deploy.unpack()

    assert board.uploads == [(str(archive), "/data/score_pit.tar.gz")]
    order = [
        "rm -rf /data/score_pit.new /data/score_pit.tar.gz && mkdir -p /data/score_pit.new",
        "<upload /data/score_pit.tar.gz>",
        "tar xzf /data/score_pit.tar.gz",
        f"echo {digest} > /data/score_pit.new/.deploy.sha256 && rm -rf /data/score_pit && mv",
    ]
    assert [board.index(step) for step in order] == sorted(board.index(step) for step in order)
    assert board.timeouts[board.index("tar xzf")] == 900


def test_unpack_failure_keeps_root_and_writes_no_digest(archive):
    board = FakeBoard({"tar xzf": (2, b"tar: short read")})
    deploy = _locked(board, archive)

    with pytest.raises(RuntimeError, match="short read"):
        deploy.unpack()

    assert not board.sent(".deploy.sha256 &&")


def test_unpack_refuses_directory_not_made_by_policy(archive):
    board = FakeBoard({"echo foreign": (0, b"foreign\n")})
    deploy = _locked(board, archive)

    with pytest.raises(RuntimeError, match="not made by the board policy"):
        deploy.unpack()

    assert board.uploads == []
    assert not board.sent("rm -rf /data/score_pit")


def test_unpack_skips_root_with_digest_of_this_tar(archive):
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    board = FakeBoard({"echo foreign": (0, f"{digest}\n".encode())})

    _locked(board, archive).unpack()

    assert board.uploads == []
    assert len(board.commands) == 2


def test_unpack_replaces_root_with_digest_of_other_tar(archive):
    board = FakeBoard({"echo foreign": (0, b"0000\n")})

    _locked(board, archive).unpack()

    assert board.uploads == [(str(archive), "/data/score_pit.tar.gz")]


def test_link_sends_survey_clear_link_and_route_in_order(archive):
    board = FakeBoard()
    deploy = _locked(board, archive)
    board.commands.clear()

    deploy.link()

    assert [SURVEY in board.commands[0], CLEAR in board.commands[1], LINK in board.commands[2]] == [True] * 3
    assert board.commands[3].startswith("route add -net 224.0.0.0/4 -interface emac1 2>&1;")
    assert "slay -f -Q -s SIGKILL cli crypto_daemon launch_manager" in board.commands[0]
    assert "$(cat /data/score_pit.links 2>/dev/null) /showcases /usr/bin/crypto" in board.commands[0]
    assert board.commands[2] == " && ".join(
        [
            "echo '/showcases /usr/bin/crypto /usr/bin/datarouter /usr/bin/launch_manager' > /data/score_pit.links",
            *(f"ln -sP /data/score_pit{link} {link} && echo linked {link}" for link in LINKS),
        ]
    )
    assert deploy._linked == []


def test_link_records_links_the_board_reports(archive):
    board = FakeBoard({LINK: (0, "".join(f"linked {link}\n" for link in LINKS).encode())})
    deploy = _locked(board, archive)

    deploy.link()

    assert deploy._linked == list(LINKS)


def test_link_requires_slay(archive):
    board = FakeBoard({SURVEY: (3, b"no slay\n")})
    deploy = _locked(board, archive)

    with pytest.raises(RuntimeError, match="no slay"):
        deploy.link()


def test_link_checks_every_path_before_linking_any(archive):
    board = FakeBoard({CLEAR: (0, b"taken /usr/bin/crypto\ntaken /showcases\n")})
    deploy = _locked(board, archive)

    with pytest.raises(RuntimeError, match="has /usr/bin/crypto, /showcases of its own"):
        deploy.link()

    assert all(f"{{ [ -e {link} ] || [ -L {link} ]; }} && echo taken {link}" in board.command(CLEAR) for link in LINKS)
    assert not board.sent(LINK)


def test_link_removes_own_leftovers_and_keeps_board_links(archive):
    board = FakeBoard(
        {
            SURVEY: survey(
                {
                    "/showcases": "/data/score_pit/showcases",
                    "/usr/bin/old_daemon": "/data/score_pit/usr/bin/old_daemon",
                    "/usr/bin/crypto": "/opt/vendor/crypto",
                    "/run": "/data/score_pit-runtime/run",
                    "/usr/bin/datarouter": "",
                }
            )
        }
    )
    deploy = _locked(board, archive)

    deploy.link()

    clear = board.command(CLEAR)
    assert clear.startswith("rm -f /showcases || echo stuck /showcases; rm -f /usr/bin/old_daemon ||")
    assert "rm -f /run || echo stuck /run" in clear
    assert "rm -f /usr/bin/crypto" not in clear
    assert "rm -f /usr/bin/datarouter" not in clear


def test_link_stops_when_leftover_stays(archive):
    board = FakeBoard({SURVEY: survey({"/showcases": "/data/score_pit/showcases"}), CLEAR: (0, b"stuck /showcases\n")})
    deploy = _locked(board, archive)

    with pytest.raises(RuntimeError, match="removing /showcases, left by an earlier session, failed"):
        deploy.link()

    assert not board.sent(LINK)


def test_link_provides_missing_runtime_dir_and_keeps_board_dir(archive):
    board = FakeBoard({CLEAR: (0, b"missing /run\n")})
    deploy = _locked(board, archive, runtime_dirs="/run /var/run")

    deploy.link()

    assert "[ -d /run ] || echo missing /run; [ -d /var/run ] || echo missing /var/run" in board.command(CLEAR)
    link = board.command(LINK)
    assert link.startswith("echo '/showcases /usr/bin/crypto /usr/bin/datarouter /usr/bin/launch_manager /run' >")
    assert link.endswith(
        "rm -rf /data/score_pit-runtime/run && mkdir -p /data/score_pit-runtime/run "
        "&& ln -sP /data/score_pit-runtime/run /run && echo linked /run"
    )
    assert "/var/run" not in link


def test_link_failure_keeps_links_made_for_close(archive):
    board = FakeBoard({LINK: (1, b"linked /showcases\nln: /usr/bin/crypto: File exists\n")})
    deploy = _locked(board, archive)

    with pytest.raises(RuntimeError, match="File exists"):
        deploy.link()

    assert deploy._linked == ["/showcases"]
    assert not board.sent(ROUTE)


def test_link_reports_malformed_ssh_connection(archive):
    board = FakeBoard({SURVEY: survey(ssh="")})
    deploy = _locked(board, archive)

    with pytest.raises(RuntimeError, match="no client and server address"):
        deploy.link()


def test_link_accepts_existing_route_and_warns_about_other_interface(archive, caplog):
    board = FakeBoard(
        {
            ROUTE: (
                1,
                b"add net 224.0.0.0: gateway emac1 fib 0: route already in table\n"
                b"Destination Gateway Flags Netif\n224.0.0.0/4 link#3 US bridge0\n",
            ),
        }
    )
    deploy = _locked(board, archive)

    with caplog.at_level(logging.WARNING):
        deploy.link()

    assert "through bridge0, not emac1" in caplog.text


def test_link_accepts_existing_route_on_same_interface(archive, caplog):
    board = FakeBoard(
        {ROUTE: (1, b"route already in table\nDestination Gateway Flags Netif\n224.0.0.0/4 link#3 US emac1\n")}
    )
    deploy = _locked(board, archive)

    with caplog.at_level(logging.WARNING):
        deploy.link()

    assert caplog.text == ""


def test_link_reports_failed_route(archive):
    board = FakeBoard({ROUTE: (1, b"route: writing to routing socket: Network is unreachable")})
    deploy = _locked(board, archive)

    with pytest.raises(RuntimeError, match="Network is unreachable"):
        deploy.link()


def test_close_undoes_only_what_the_session_did(archive):
    board = FakeBoard(
        {CLEAR: (0, b"missing /run\n"), LINK: (0, b"linked /showcases\nlinked /usr/bin/crypto\nlinked /run\n")}
    )
    deploy = _locked(board, archive, runtime_dirs="/run")
    deploy.link()
    survey_reply = (
        "link /showcases /data/score_pit/showcases\n"
        "link /usr/bin/crypto /opt/vendor/crypto\n"
        "link /run /data/score_pit-runtime/run\n"
        f"owner {deploy.owner} 1000\n"
    )
    board.replies[:0] = [(CLOSE_SURVEY, (0, survey_reply.encode()))]
    board.commands.clear()

    deploy.close()

    assert len(board.commands) == 2
    assert board.commands[0] == "; ".join(
        [
            "slay -f -Q -s SIGKILL cli crypto_daemon launch_manager >/dev/null 2>&1",
            "echo link /showcases $(readlink /showcases 2>/dev/null)",
            "echo link /usr/bin/crypto $(readlink /usr/bin/crypto 2>/dev/null)",
            "echo link /run $(readlink /run 2>/dev/null)",
            "echo owner $(cat /data/score_pit.lock/owner 2>/dev/null)",
        ]
    )
    assert board.commands[1] == "; ".join(
        [
            "ok=1",
            "rm -f /showcases || { echo stuck /showcases; ok=0; }",
            "rm -f /run || { echo stuck /run; ok=0; }",
            "[ $ok = 1 ] && rm -f /data/score_pit.links",
            "rm -rf /data/score_pit.lock || echo stuck /data/score_pit.lock",
            "true",
        ]
    )


def test_close_reports_every_failed_step(archive):
    board = FakeBoard({CLOSE: (0, b"stuck /showcases\nstuck /data/score_pit.lock\n")})
    deploy = _locked(board, archive)
    board.replies[:0] = [(CLOSE_SURVEY, _owned_by(deploy))]

    with pytest.raises(RuntimeError, match=r"removing /showcases failed\nremoving /data/score_pit.lock failed"):
        deploy.close()


def test_close_keeps_lock_when_survey_fails(archive):
    board = FakeBoard({CLOSE_SURVEY: (-1, b"")})
    deploy = _locked(board, archive)

    with pytest.raises(RuntimeError, match="/data/score_pit.lock stays"):
        deploy.close()

    assert not board.sent(CLOSE)
    deploy.close()


def test_close_leaves_lock_of_another_owner(archive):
    board = FakeBoard({CLOSE_SURVEY: (0, b"owner ci:42 1000\n")})
    deploy = _locked(board, archive)

    deploy.close()

    assert "rm -rf /data/score_pit.lock" not in board.command(CLOSE)


def test_close_without_lock_touches_nothing(archive):
    board = FakeBoard()

    _deploy(board, archive).close()

    assert board.commands == []


def test_deploy_without_executables_stops_nothing(tmp_path):
    board = FakeBoard()
    deploy = _locked(board, _make_tar(tmp_path / "data.tar.gz", ["./showcases/data/a.json"]))

    deploy.link()
    deploy.close()

    assert not board.sent("slay -f")


def test_session_sends_eight_commands(archive):
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    board = FakeBoard({"echo foreign": (0, f"{digest}\n".encode())})
    deploy = _deploy(board, archive)
    board.replies[:0] = [(CLOSE_SURVEY, _owned_by(deploy))]

    deploy.lock()
    deploy.unpack()
    deploy.link()
    deploy.close()

    assert len(board.commands) == 8


def test_make_deploy_closes_deploy_at_teardown(archive):
    board = FakeBoard()
    factory = make_deploy(board, board, {"archive": str(archive)})
    deploy = next(factory)
    deploy.lock()

    factory.close()

    assert board.sent(CLOSE_SURVEY)


def test_host_address_prefers_dlt_host_setting(archive):
    assert _deploy(FakeBoard(), archive, dlt_host="192.168.100.106").host_address() == "192.168.100.106"
    assert _deploy(FakeBoard(), archive).host_address() == "192.168.2.254"


def test_ssh_addresses_rejects_malformed_connection(archive):
    board = FakeBoard({"echo $SSH_CONNECTION": (0, b"\n")})

    with pytest.raises(RuntimeError, match="no client and server address"):
        _deploy(board, archive).ssh_addresses()


def test_board_target_get_gateway_asks_deploy_role(archive):
    class Roles:
        def role(self, name):
            assert name == "deploy"
            return _deploy(FakeBoard(), archive, dlt_host="10.0.0.5")

    assert BoardTarget.get_gateway(Roles()) == "10.0.0.5"
