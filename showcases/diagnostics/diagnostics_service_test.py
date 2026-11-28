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
"""Exercise the showcase: the check starts the stack (service.sh), checks it with the OpenSOVD client, stops it."""

import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

CHECK, SERVICE = (Path(arg).resolve() for arg in sys.argv[1:3])
del sys.argv[1:3]

# The tools the check uses besides the fakes below. Only these are on PATH, so the address lookup
# sees exactly the fake tools of each test case.
TOOLS = ["awk", "cat", "grep", "kill", "ln", "mkdir", "mktemp", "printf", "seq", "sleep", "tail"]


class DiagnosticsCheckTest(unittest.TestCase):
    # The address tool of the image: "ip", "ifconfig" or "hostname".
    address_tool = "ip"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.processes = []
        root = self.root
        self.addCleanup(self.cleanup)
        bin_dir = root / "bin"
        bin_dir.mkdir()
        for tool in TOOLS:
            path = shutil.which(tool)
            if path:
                (bin_dir / tool).symlink_to(path)

        # The fake launch manager records its pid and the name it runs under, until it is stopped.
        self.write_executable(
            "manager",
            "#!/bin/sh\n"
            f'echo "$$" >> "{root}/starts"\n'
            f'[ ! -f "{root}/manager-fails" ] || exit 3\n'
            f'trap \'echo "$$" >> "{root}/stops"; exit 0\' TERM INT\n'
            "while :; do sleep 0.1; done\n",
        )
        # The fake OpenSOVD client answers like the gateway once a manager runs and the test marks
        # the stack ready. "apps" holds the app ids it lists.
        (root / "apps").write_text("score-diagnostics\nsovd2uds\n")
        self.write_executable(
            "sovd-client",
            "#!/bin/sh\n"
            f'echo "$SOVD_CLIENT_ID:$SOVD_CLIENT_SECRET $*" >> "{root}/client-calls"\n'
            f'[ "$1" = list-apps ] && [ -f "{root}/starts" ] && [ -f "{root}/ready" ] || exit 1\n'
            f'cat "{root}/apps"\n',
        )
        address = {
            "ip": f'#!/bin/sh\n[ -f "{root}/network" ] && echo "2: eth0 inet 192.0.2.1/24"\nexit 0\n',
            "ifconfig": f'#!/bin/sh\n[ -f "{root}/network" ] && printf "vtnet0:\\n    inet 192.0.2.1 netmask 0xffffff00\\n"\nexit 0\n',
            "hostname": f'#!/bin/sh\n[ "$1" = -I ] && [ -f "{root}/network" ] && echo 192.0.2.1\nexit 0\n',
        }[self.address_tool]
        self.write_executable(f"bin/{self.address_tool}", address)

        service = SERVICE.read_text().replace("/showcases/data/diagnostics", str(root))
        service = service.replace("/usr/bin/launch_manager", str(root / "manager"))
        service = service.replace("/data/diagnostics", str(root / "data"))
        self.write_executable("service.sh", service)
        check = CHECK.read_text().replace("/showcases/data/diagnostics", str(root))
        check = check.replace("/usr/bin/diagnostics/sovd-client", str(root / "sovd-client"))
        check = check.replace("/data/diagnostics", str(root / "data"))
        self.write_executable("check.sh", check)
        self.env = {"PATH": str(bin_dir), "HOME": str(root)}

    def write_executable(self, name, content):
        path = self.root / name
        path.write_text(content)
        path.chmod(0o755)

    def shorten_check(self, attempts):
        check = self.root / "check.sh"
        check.write_text(check.read_text().replace("seq 1 120", f"seq 1 {attempts}"))

    def start(self, name="check.sh"):
        output = self.root / f"{name}-{len(self.processes)}.log"
        with output.open("w") as log:
            process = subprocess.Popen(
                ["/bin/sh", str(self.root / name)], stdout=log, stderr=subprocess.STDOUT, env=self.env
            )
        self.processes.append(process)
        return process, output

    def run_check(self, expected_status):
        check, output = self.start()
        status = check.wait(timeout=30)
        assert status == expected_status, output.read_text()
        return output.read_text()

    def lines(self, name):
        path = self.root / name
        return path.read_text().splitlines() if path.exists() else []

    def cleanup(self):
        for process in reversed(self.processes):
            if process.poll() is None:
                process.send_signal(signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        self.temp.cleanup()

    def test_check_starts_checks_and_stops_the_stack(self):
        (self.root / "network").touch()
        (self.root / "ready").touch()
        output = self.run_check(0)
        assert "diagnostics_check: the gateway answers on port 7690" in output
        assert "diagnostics_check: the gateway lists the app of the CDA next to its own" in output
        assert output.rstrip().endswith("diagnostics_check: PASSED")
        assert len(self.lines("starts")) == 1, "the check did not start exactly one launch manager"
        assert self.lines("stops") == self.lines("starts"), "the check did not stop its launch manager"

    def test_check_queries_the_gateway_with_the_client(self):
        (self.root / "network").touch()
        (self.root / "ready").touch()
        self.run_check(0)
        calls = set(self.lines("client-calls"))
        assert calls == {"diagnostics-check:test list-apps http://127.0.0.1:7690/sovd/v1"}, calls

    def test_check_fails_without_the_app_of_the_cda(self):
        (self.root / "network").touch()
        (self.root / "ready").touch()
        (self.root / "apps").write_text("score-diagnostics\n")
        self.shorten_check(3)
        output = self.run_check(1)
        assert "diagnostics_check: FAILED: the gateway does not list the apps of the CDA" in output
        assert "PASSED" not in output
        assert self.lines("stops") == self.lines("starts")

    def test_check_fails_when_the_gateway_does_not_answer(self):
        (self.root / "network").touch()
        self.shorten_check(3)
        output = self.run_check(1)
        assert "diagnostics_check: FAILED: the gateway does not answer on port 7690" in output
        assert self.lines("stops") == self.lines("starts")

    def test_check_fails_when_the_launch_manager_exits(self):
        (self.root / "network").touch()
        (self.root / "manager-fails").touch()
        output = self.run_check(1)
        assert "diagnostics_check: FAILED: the launch manager exited (status 3)" in output

    def test_check_waits_for_an_address_before_starting(self):
        (self.root / "ready").touch()
        check, output = self.start()
        time.sleep(2)
        assert self.lines("starts") == [], "the check started the stack before the host had an address"
        (self.root / "network").touch()
        assert check.wait(timeout=30) == 0, output.read_text()

    def test_service_becomes_the_launch_manager(self):
        # The check stops the service by its pid, so the service must be the launch manager itself.
        (self.root / "network").touch()
        service, _ = self.start("service.sh")
        deadline = time.monotonic() + 15
        while not self.lines("starts") and time.monotonic() < deadline:
            time.sleep(0.05)
        assert self.lines("starts") == [str(service.pid)]
        service.terminate()
        assert service.wait(timeout=5) == 0
        assert self.lines("stops") == [str(service.pid)]

    def test_check_keeps_its_logs_in_the_data_directory(self):
        # /tmp is /dev/shmem on QNX, which cannot hold the log directory.
        (self.root / "network").touch()
        (self.root / "ready").touch()
        self.run_check(0)
        assert list((self.root / "data").glob("check.*")), "the check did not keep its logs in /data/diagnostics"

    def test_check_reports_an_unexpected_exit(self):
        # A command failing under set -e must not end the check silently.
        (self.root / "data").write_text("not a directory")
        output = self.run_check(1)
        assert "diagnostics_check: FAILED: unexpected exit (status 1)" in output, output

    def test_check_does_not_define_a_function_named_stop(self):
        # QNX ksh predefines the alias stop='kill -STOP', which breaks a function of that name.
        assert not re.search(r"^\s*stop\s*\(\)", CHECK.read_text(), re.MULTILINE)


class IfconfigDiagnosticsCheckTest(DiagnosticsCheckTest):
    """Like QNX, which has ifconfig but no ip."""

    address_tool = "ifconfig"


class HostnameDiagnosticsCheckTest(DiagnosticsCheckTest):
    """Like minimal Linux images, which have neither ip nor ifconfig."""

    address_tool = "hostname"


if __name__ == "__main__":
    unittest.main()
