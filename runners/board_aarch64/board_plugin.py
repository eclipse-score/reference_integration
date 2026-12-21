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
"""Pytest plugin that hands the platform integration tests a :class:`BoardTarget` as their ``target`` fixture.

The policy of board.itf.yaml puts the deploy on the board, so this plugin changes nothing on the board.
"""

from __future__ import annotations

import pytest
from score.itf.core import Facade

#: How long ``execute`` lets a command run, in seconds.
EXECUTE_TIMEOUT_S = 180.0


class BoardTarget(Facade):
    """ITF's target over the roles of board.itf.yaml, with the methods the tests call."""

    def execute(self, command: str) -> tuple[int, bytes]:
        """Run ``command`` in a login shell on the board and return its exit code and output.

        The output is stdout and stderr interleaved.
        Raises TimeoutError when the command runs longer than :data:`EXECUTE_TIMEOUT_S` or the connection drops.
        """
        return self.role("command").exec(command, timeout=EXECUTE_TIMEOUT_S)

    def upload(self, local_path: str, remote_path: str) -> None:
        self.role("files").upload(local_path, remote_path)

    def download(self, remote_path: str, local_path: str) -> None:
        self.role("files").download(remote_path, local_path)

    def get_gateway(self) -> str:
        """Return the test host's address on the board's network, where the DLT tests join the multicast group.

        The DLT conftests call this method when the target has it and use the result as the host address.
        """
        return self.role("deploy").host_address()


@pytest.fixture(scope="session")
def target(target):
    """ITF's target as a :class:`BoardTarget`."""
    return BoardTarget(target)
