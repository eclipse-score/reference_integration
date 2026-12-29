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
import shutil
from pathlib import Path
from typing import Generator

import pytest
from testing_utils import (
    BazelTools,
    BuildTools,
    LogContainer,
    Scenario,
    ScenarioResult,
)


class ResultCode:
    """
    Test scenario exit codes.
    """

    SUCCESS = 0
    PANIC = 101
    SIGKILL = -9
    SIGABRT = -6


def temp_dir_common(
    tmp_path_factory: pytest.TempPathFactory, base_name: str, *args: str
) -> Generator[Path, None, None]:
    """
    Create temporary directory and remove it after test.
    Common implementation to be reused by fixtures.

    Returns generator providing numbered path to temporary directory.
    E.g., '<TMP_PATH>/<BASE_NAME>-<ARG1>-<ARG2><NUMBER>/'.

    Parameters
    ----------
    tmp_path_factory : pytest.TempPathFactory
        Factory for temporary directories.
    base_name : str
        Base directory name.
        'self.__class__.__name__' use is recommended.
    *args : Any
        Other parameters to be included in directory name.
    """
    parts = [base_name, *args]
    dir_name = "-".join(parts)
    dir_path = tmp_path_factory.mktemp(dir_name, numbered=True)
    yield dir_path
    shutil.rmtree(dir_path)


class FitScenario(Scenario):
    """
    FIT test scenario definition.
    """

    @pytest.fixture(scope="class")
    def build_tools(self, request: pytest.FixtureRequest) -> BuildTools:
        # Use test parametrization when available; default to rust for non-parametrized tests.
        if "version" in request.fixturenames:
            return BazelTools(option_prefix=request.getfixturevalue("version"))
        return BazelTools(option_prefix="rust")

    def expect_command_failure(self, *args, **kwargs) -> bool:
        """
        Expect command failure (e.g., non-zero return code or hang).
        """
        return False

    @pytest.fixture(scope="class")
    def results(
        self,
        command: list[str],
        execution_timeout: float,
        request: pytest.FixtureRequest,
        *args,
        **kwargs,
    ) -> ScenarioResult:
        if request.config.pluginmanager.hasplugin("score.itf.plugins.qemu"):
            result = self._run_on_target(request, command, execution_timeout)
        else:
            result = self._run_command(command, execution_timeout, args, kwargs)
        success = result.return_code == ResultCode.SUCCESS and not result.hang
        if self.expect_command_failure() and success:
            raise RuntimeError(f"Command execution succeeded unexpectedly: {result=}")
        if not self.expect_command_failure() and not success:
            raise RuntimeError(f"Command execution failed unexpectedly: {result=}")
        return result

    def _run_on_target(
        self, request: pytest.FixtureRequest, command: list[str], execution_timeout: float
    ) -> ScenarioResult:
        """
        Execute test scenario executable on the ITF target.
        The content of 'temp_dir' is copied to the target before the run and back after it.

        Parameters
        ----------
        request : FixtureRequest
            Test request built-in fixture.
        command : list[str]
            Command to invoke, with host paths.
        execution_timeout : float
            Test execution timeout in seconds.
        """
        target = request.getfixturevalue("target")
        # The executables do not fit on the RAM disk behind /data. /tmp is shared memory, which has no directories.
        executable = f"/tmp/{Path(command[0]).name}"
        remote_command = shlex.join([executable, *command[1:]])
        temp_dir = request.getfixturevalue("temp_dir") if "temp_dir" in request.fixturenames else None

        with target.ssh() as ssh, target.sftp(ssh) as sftp:
            if not sftp.exists(executable):
                sftp.upload(command[0], executable)
                assert ssh.execute_command(f"chmod +x {executable}") == 0
            if temp_dir:
                remote_dir = f"/data/{temp_dir.name}"
                remote_command = remote_command.replace(str(temp_dir), remote_dir)
                assert ssh.execute_command(f"mkdir -p {remote_dir}") == 0
                sftp.upload_dir(temp_dir, remote_dir)

            return_code, stdout, stderr = ssh.execute_command_output(remote_command, max_exec_time=execution_timeout)

            if temp_dir:
                sftp.download_dir(remote_dir, temp_dir)
                assert ssh.execute_command(f"rm -rf {remote_dir}") == 0

        # ITF returns -1 when the command exceeds its time limit.
        return ScenarioResult("".join(stdout), "".join(stderr), return_code, hang=return_code == -1)

    @pytest.fixture(scope="class")
    def logs_target(self, target_path: Path, logs: LogContainer) -> LogContainer:
        """
        Logs with messages generated strictly by the tested code.

        Parameters
        ----------
        target_path : Path
            Path to test scenario executable.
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
