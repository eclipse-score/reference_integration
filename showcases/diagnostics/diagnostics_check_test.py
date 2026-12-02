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

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK = Path(sys.argv[1]).resolve()
del sys.argv[1]

# The tools the check uses besides the fakes below.
TOOLS = ["cat", "grep", "printf", "seq", "sleep"]


class DiagnosticsCheckTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = self.root = Path(self.temp.name)
        bin_dir = root / "bin"
        bin_dir.mkdir()
        for tool in TOOLS:
            path = shutil.which(tool)
            if path:
                (bin_dir / tool).symlink_to(path)

        # The fake OpenSOVD client answers like the gateway once the test marks it ready. "apps"
        # holds the app ids it lists.
        (root / "apps").write_text("score-diagnostics\nsovd2uds\n")
        self.write_executable(
            "sovd-client",
            "#!/bin/sh\n"
            f'echo "$SOVD_CLIENT_ID:$SOVD_CLIENT_SECRET $*" >> "{root}/client-calls"\n'
            f'[ "$1" = list-apps ] && [ -f "{root}/ready" ] || exit 1\n'
            f'cat "{root}/apps"\n',
        )
        # The fake lifecycle_signal.sh records the processes the check stops.
        self.write_executable("signal", f'#!/bin/sh\necho "$1 $2" >> "{root}/signals"\n')

        check = CHECK.read_text().replace("/usr/bin/diagnostics/sovd-client", str(root / "sovd-client"))
        check = check.replace("/showcases/bin/lifecycle_signal.sh", str(root / "signal"))
        self.write_executable("check.sh", check)
        self.env = {"PATH": str(bin_dir), "HOME": str(root)}

    def write_executable(self, name, content):
        path = self.root / name
        path.write_text(content)
        path.chmod(0o755)

    def shorten_check(self, attempts):
        check = self.root / "check.sh"
        check.write_text(check.read_text().replace("seq 1 120", f"seq 1 {attempts}"))

    def run_check(self, expected_status):
        result = subprocess.run(
            ["/bin/sh", str(self.root / "check.sh")],
            capture_output=True,
            text=True,
            env=self.env,
            timeout=30,
            check=False,
        )
        output = result.stdout + result.stderr
        assert result.returncode == expected_status, output
        return output

    def lines(self, name):
        path = self.root / name
        return path.read_text().splitlines() if path.exists() else []

    def assert_stopped_the_stack(self):
        assert self.lines("signals") == ["opensovd-gateway SIGTERM", "opensovd-cda SIGTERM"], self.lines("signals")

    def test_check_passes_and_stops_the_stack(self):
        (self.root / "ready").touch()
        output = self.run_check(0)
        assert "diagnostics_check: the gateway answers on port 7690" in output
        assert "diagnostics_check: the gateway lists the app of the CDA next to its own" in output
        assert output.rstrip().endswith("diagnostics_check: PASSED")
        self.assert_stopped_the_stack()

    def test_check_queries_the_gateway_with_the_client(self):
        (self.root / "ready").touch()
        self.run_check(0)
        calls = set(self.lines("client-calls"))
        assert calls == {"diagnostics-check:test list-apps http://127.0.0.1:7690/sovd/v1"}, calls

    def test_check_waits_for_the_app_of_the_cda(self):
        # The gateway lists only its own app while the CDA loads the databases.
        (self.root / "ready").touch()
        (self.root / "apps").write_text("score-diagnostics\n")
        self.write_executable(
            "sovd-client",
            "#!/bin/sh\n"
            f'calls=$(cat "{self.root}/count" 2>/dev/null || echo 0)\n'
            f'echo $((calls + 1)) > "{self.root}/count"\n'
            f'[ "$calls" -ge 2 ] && echo sovd2uds\n'
            "echo score-diagnostics\n",
        )
        output = self.run_check(0)
        assert output.rstrip().endswith("diagnostics_check: PASSED")
        assert int((self.root / "count").read_text()) == 3

    def test_check_fails_without_the_app_of_the_cda(self):
        (self.root / "ready").touch()
        (self.root / "apps").write_text("score-diagnostics\n")
        self.shorten_check(3)
        output = self.run_check(1)
        assert "diagnostics_check: FAILED: the gateway does not list the apps of the CDA" in output
        assert "PASSED" not in output
        self.assert_stopped_the_stack()

    def test_check_fails_when_the_gateway_does_not_answer(self):
        self.shorten_check(3)
        output = self.run_check(1)
        assert "diagnostics_check: FAILED: the gateway does not answer on port 7690" in output
        assert "PASSED" not in output
        self.assert_stopped_the_stack()

    def test_check_does_not_define_a_function_named_stop(self):
        # QNX ksh predefines the alias stop='kill -STOP', which breaks a function of that name.
        assert not re.search(r"^\s*stop\s*\(\)", CHECK.read_text(), re.MULTILINE)


if __name__ == "__main__":
    unittest.main()
