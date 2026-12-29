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
import shlex
import tempfile
import uuid
from collections.abc import Generator
from pathlib import Path

import pytest
from score.itf.plugins.core import Target
from testing_utils import (
    BuildTools,
    LogContainer,
    Scenario,
    ScenarioResult,
)

# Directory on the target for files created by the tests.
# Not /tmp: on the QNX image it is shared memory, which has no directories.
TARGET_DATA_DIR = Path("/data")


class ResultCode:
    """
    Test scenario exit codes.
    """

    SUCCESS = 0
    PANIC = 101
    SIGKILL = -9
    SIGABRT = -6


def execute_checked(target: Target, command: str) -> str:
    """
    Execute command on the target, fail if it exits with an error. Returns its output.
    """
    exit_code, output = target.execute(command)
    assert exit_code == 0, f"Command `{command}` failed with exit code {exit_code}: {output.decode()}"
    return output.decode()


def write_file_on_target(target: Target, path: Path, content: bytes) -> None:
    """
    Write a file on the target.
    """
    with tempfile.TemporaryDirectory() as host_dir:
        host_path = Path(host_dir) / path.name
        host_path.write_bytes(content)
        target.upload(str(host_path), str(path))


def read_file_on_target(target: Target, path: Path) -> bytes:
    """
    Content of a file on the target, byte for byte: it is downloaded, not printed through the shell.
    """
    with tempfile.TemporaryDirectory() as host_dir:
        host_path = Path(host_dir) / path.name
        target.download(str(path), str(host_path))
        return host_path.read_bytes()


def temp_dir_common(target: Target, base_name: str, *args: str) -> Generator[Path, None, None]:
    """
    Create temporary directory on the target and remove it after test.
    Common implementation to be reused by fixtures.

    Returns generator providing unique path to temporary directory.
    E.g., '/data/<BASE_NAME>-<ARG1>-<ARG2>-<UNIQUE_ID>/'.

    Parameters
    ----------
    target : Target
        Target to create directory on.
    base_name : str
        Base directory name.
        'self.__class__.__name__' use is recommended.
    *args : Any
        Other parameters to be included in directory name.
    """
    dir_path = TARGET_DATA_DIR / "-".join([base_name, *args, uuid.uuid4().hex[:8]])
    execute_checked(target, shlex.join(["mkdir", "-p", str(dir_path)]))
    yield dir_path
    execute_checked(target, shlex.join(["rm", "-rf", str(dir_path)]))


def run_scenario_on_target(target: Target, command: list[str], execution_timeout: float) -> ScenarioResult:
    """
    Execute test scenario executable on the target and return results.

    Parameters
    ----------
    target : Target
        Target to execute test scenario on.
    command : list[str]
        Command to invoke.
    execution_timeout : float
        Test execution timeout in seconds.
    """
    # Stderr goes to a file: Docker's 'execute' mixes it into the output, QEMU's drops it.
    stderr_path = "/tmp/scenario.stderr"
    exit_code, stdout = target.execute(
        f"RUST_BACKTRACE=1 timeout -s KILL {execution_timeout} {shlex.join(command)} 2>{stderr_path}"
    )
    stderr = execute_checked(target, f"cat {stderr_path}")

    # Shell reports a process killed by signal N as 128 + N.
    return_code = 128 - exit_code if exit_code > 128 else exit_code
    return ScenarioResult(stdout.decode(), stderr, return_code, hang=return_code == ResultCode.SIGKILL)


class FitScenario(Scenario):
    """
    FIT test scenario definition.
    """

    @pytest.fixture(scope="class")
    def build_tools(self) -> BuildTools:
        # Required by 'Scenario', unused: Bazel builds the executables, 'scenario_executables' uploads them.
        raise NotImplementedError

    @pytest.fixture(scope="class")
    def target_path(self, scenario_executables: dict[str, Path], version: str) -> Path:
        """
        Path to test scenario executable on the target.
        """
        return scenario_executables[version]

    def expect_command_failure(self, *args, **kwargs) -> bool:
        """
        Expect command failure (e.g., non-zero return code or hang).
        """
        return False

    @pytest.fixture(scope="class")
    def results(self, target: Target, command: list[str], execution_timeout: float) -> ScenarioResult:
        """
        Execute test scenario executable on the target and return results.
        """
        result = run_scenario_on_target(target, command, execution_timeout)
        success = result.return_code == ResultCode.SUCCESS and not result.hang
        if self.expect_command_failure() and success:
            raise RuntimeError(f"Command execution succeeded unexpectedly: {result=}")
        if not self.expect_command_failure() and not success:
            raise RuntimeError(f"Command execution failed unexpectedly: {result=}\n{result.stderr}")
        return result

    @pytest.fixture(scope="class")
    def logs_target(self, target_path: Path, logs: LogContainer) -> LogContainer:
        """
        Logs with messages generated strictly by the tested code.

        Parameters
        ----------
        target_path : Path
            Path to test scenario executable on the target.
        logs : LogContainer
            Unfiltered logs.
        """
        return logs.get_logs(field="target", pattern=f"{target_path.name}.*")

    @pytest.fixture(scope="class")
    def logs_info_level(self, logs_target: LogContainer) -> LogContainer:
        """
        Logs with messages with INFO level.

        Parameters
        ----------
        logs_target : LogContainer
            Logs with messages generated strictly by the tested code.
        """
        return logs_target.get_logs(field="level", value="INFO")

    @pytest.fixture(autouse=True)
    def print_to_report(
        self,
        request: pytest.FixtureRequest,
        logs: LogContainer,
        logs_target: LogContainer,
    ) -> None:
        """
        Print traces to stdout.

        Allowed "--traces" values:
        - "none" - show no traces.
        - "target" - show traces generated by test code.
        - "all" - show all traces.

        Parameters
        ----------
        request : FixtureRequest
            Test request built-in fixture.
        logs : LogContainer
            Test scenario execution logs.
        logs_target : LogContainer
            Logs with messages generated strictly by the tested code.
        """
        traces_param = request.config.getoption("--traces")
        match traces_param:
            case "all":
                traces = logs
            case "target":
                traces = logs_target
            case "none":
                traces = LogContainer()
            case _:
                raise RuntimeError(f'Invalid "--traces" value: {traces_param}')

        for trace in traces:
            print(trace)
