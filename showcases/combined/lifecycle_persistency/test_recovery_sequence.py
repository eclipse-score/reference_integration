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
from pathlib import Path

import pytest

from showcases.script_test_support import ScriptSandbox

SCRIPT = Path(__file__).with_name("recovery_sequence.sh")
SLEEP = shutil.which("sleep")
PASSED = "Lifecycle persistency recovery: PASSED"


class TestRecoverySequence:
    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        self.sandbox = ScriptSandbox(tmp_path, ["mkdir", "rm", "touch"])
        self.sandbox.write_executable(
            "bin/sleep", f"exec {SLEEP} $(printf '%d.%02d' $(($1 * 5 / 100)) $(($1 * 5 % 100)))\n"
        )
        self.fake_signal(f'touch "{tmp_path}/killed"')
        self.fake_kvs_tool('echo "Key Value: I32(6)"')
        self.sandbox.install_script(
            SCRIPT,
            "sequence.sh",
            {
                "/data/kvs_showcase/lifecycle": "kvs",
                "/usr/bin/launch_manager": "manager",
                "/showcases/bin/lifecycle_signal.sh": "signal",
                "/showcases/bin/kvs_tool": "kvs_tool",
            },
        )

    def fake_signal(self, command):
        self.sandbox.write_executable("signal", f'echo "$1 $2" >> "{self.sandbox.root}/events"\n{command}\n')

    def fake_kvs_tool(self, command):
        self.sandbox.write_executable("kvs_tool", f'echo readback >> "{self.sandbox.root}/events"\n{command}\n')

    def fake_manager(self, checkpoint_s=0, recovery_s=0, term_status=0):
        """Fake launch_manager whose writers finish after the given (scaled) seconds; exits with term_status on
        SIGTERM."""
        root = self.sandbox.root
        self.sandbox.write_executable(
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
        output = self.sandbox.run("sequence.sh", expected_status)
        assert (PASSED in output) == (expected_status == 0), output
        return output

    def events(self):
        return self.sandbox.lines("events")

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
        self.fake_signal("exit 1")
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
