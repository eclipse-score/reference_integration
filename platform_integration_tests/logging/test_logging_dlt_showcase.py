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
"""Platform integration test: logging showcase's DLT output reaches the host.

Wraps the 'LoggingApp Demo' showcase in a ``DltWindow`` recording and
verifies that ``EXA/DFLT`` (logging_app) and ``LGGG/LOGG`` (dlt_generator)
messages arrived over the kRemote (datarouter → UDP multicast) backend.
The recording is kept as ``logging.dlt`` in the test's undeclared outputs.
"""

import os
import re
from pathlib import Path

from attribute_plugin import add_test_properties
from score.itf.plugins.dlt.dlt_receive import Protocol
from score.itf.plugins.dlt.dlt_window import DltWindow
from showcase_runner import run_showcases

# Routes DLT multicast out of the container to the host-side dlt-receive.
_MULTICAST_ROUTE_CMD = "ip route add 224.0.0.0/4 dev eth0 2>/dev/null || true"

# (apid, ctid, payload pattern) that the logging showcase must put on DLT.
EXPECTED_DLT = [
    ("EXA", "DFLT", r"Logging Application DoLogging"),
    ("LGGG", "LOGG", r"DLT generator finished"),
]


@add_test_properties(
    partially_verifies=["stkh_req__dev_experience__logging_support"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_logging_dlt_showcase(target, dlt_config):
    """The LoggingApp Demo showcase's mw::log messages reach the host as DLT."""
    target.execute(_MULTICAST_ROUTE_CMD)
    with DltWindow(
        protocol=Protocol.UDP,
        host_ip=dlt_config.host_ip,
        multicast_ips=dlt_config.multicast_ips,
        print_to_stdout=False,
        binary_path=dlt_config.dlt_receive_path,
        file_name=str(Path(os.environ["TEST_UNDECLARED_OUTPUTS_DIR"]) / "logging.dlt"),
    ) as window:
        output = run_showcases(target, "LoggingApp Demo")

    record = window.record()
    findings = []
    for apid, ctid, pattern in EXPECTED_DLT:
        query = {"apid": apid, "ctid": ctid, "payload_decoded": re.compile(pattern)}
        if not record.find(query=query, full_match=False):
            findings.append(f"no DLT message {apid}/{ctid} matching '{pattern}'")

    assert not findings, "\n".join(findings) + f"\n\nConsole output:\n{output}"
