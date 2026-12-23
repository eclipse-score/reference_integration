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
"""Host test of recovery_sequence.sh with fakes for the target binaries. Time runs 20 times faster."""

import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).with_name("recovery_sequence.sh")
SLEEP = shutil.which("sleep")
PASSED = "Lifecycle persistency recovery: PASSED"


class TestRecoverySequence:
    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        root = self.root = tmp_path
        bin_dir = root / "bin"
        bin_dir.mkdir()
        for tool in ["mkdir", "rm", "touch"]:
            (bin_dir / tool).symlink_to(shutil.which(tool))
        self.write_executable("bin/sleep", f"exec {SLEEP} $(printf '%d.%02d' $(($1 * 5 / 100)) $(($1 * 5 % 100)))\n")
        self.write_executable("signal", f'echo "$1 $2" >> "{root}/events"\ntouch "{root}/killed"\n')
        self.fake_kvs_tool('echo "Key Value: I32(6)"')

        script = SCRIPT.read_text()
        for path, fake in {
            "/data/kvs_showcase/lifecycle": "kvs",
            "/usr/bin/launch_manager": "manager",
            "/showcases/bin/lifecycle_signal.sh": "signal",
            "/showcases/bin/kvs_tool": "kvs_tool",
        }.items():
            assert path in script
            script = script.replace(path, str(root / fake))
        (root / "sequence.sh").write_text(script)
        self.env = {"PATH": str(bin_dir)}

    def write_executable(self, name, content):
        path = self.root / name
        path.write_text("#!/bin/sh\n" + content)
        path.chmod(0o755)

    def fake_kvs_tool(self, command):
        self.write_executable("kvs_tool", f'echo readback >> "{self.root}/events"\n{command}\n')

    def fake_manager(self, checkpoint_s=0, recovery_s=0, term_status=0):
        """Fake launch_manager whose writers finish after the given (scaled) seconds; exits with term_status on
        SIGTERM."""
        root = self.root
        self.write_executable(
            "manager",
            f"trap 'echo shutdown >> \"{root}/events\"; exit {term_status}' TERM\n"
            f"sleep {checkpoint_s}\n"
            f'echo checkpoint >> "{root}/events"\n'
            f'touch "{root}/kvs/kvs_counter_0.ready"\n'
            f'while [ ! -f "{root}/killed" ]; do {SLEEP} 0.01; done\n'
            f"sleep {recovery_s}\n"
            f'echo recovered >> "{root}/events"\n'
            f'touch "{root}/kvs/kvs_counter_0.done"\n'
            f"while :; do {SLEEP} 0.01; done\n",
        )

    def run_sequence(self, expected_status):
        result = subprocess.run(
            ["/bin/sh", str(self.root / "sequence.sh")],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            env=self.env,
            timeout=30,
            check=False,
        )
        assert result.returncode == expected_status, result.stdout
        assert (PASSED in result.stdout) == (expected_status == 0), result.stdout
        return result.stdout

    def events(self):
        path = self.root / "events"
        return path.read_text().splitlines() if path.exists() else []

    # A slow checkpoint or a slow recovery (20 s each) delays the later steps instead of reordering them.
    @pytest.mark.parametrize(("checkpoint_s", "recovery_s"), [(0, 0), (20, 0), (0, 20)])
    def test_steps_stay_ordered(self, checkpoint_s, recovery_s):
        self.fake_manager(checkpoint_s, recovery_s)
        self.run_sequence(0)
        assert self.events() == ["checkpoint", "kvs_counter SIGKILL", "recovered", "shutdown", "readback"]

    def test_checkpoint_timeout(self):
        self.fake_manager(checkpoint_s=100)
        assert "KVS checkpoint timed out" in self.run_sequence(1)
        assert "kvs_counter SIGKILL" not in self.events()

    def test_recovery_timeout(self):
        self.fake_manager(recovery_s=100)
        assert "KVS recovery timed out" in self.run_sequence(1)
        assert "readback" not in self.events()

    def test_failed_kill_fails(self):
        self.fake_manager()
        self.write_executable("signal", f'echo "$1 $2" >> "{self.root}/events"\nexit 1\n')
        assert "no KVS writer to kill" in self.run_sequence(1)
        assert "recovered" not in self.events()
        assert "readback" not in self.events()

    def test_unclean_manager_shutdown_fails(self):
        self.fake_manager(term_status=1)
        assert "launch_manager did not shut down cleanly" in self.run_sequence(1)
        assert self.events()[-1] == "shutdown"

    @pytest.mark.parametrize(
        "command",
        [
            # What kvs_tool does if get_value fails: it logs the error and still exits 0.
            "echo \"Key 'counter' exists!\"; echo 'Get Key Error: KeyNotFound' >&2",
            'echo "Key Value: I32(3)"',
            'echo "Key Value: F64(6.0)"',
            'echo "Key Value: I32(6)"; exit 1',
        ],
    )
    def test_unsuccessful_readback_fails(self, command):
        self.fake_manager()
        self.fake_kvs_tool(command)
        self.run_sequence(1)
        assert self.events()[-1] == "readback"
