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
"""Platform integration test for the communication showcase.

These tests exercise the demo applications shipped in ``//showcases`` as
end-to-end platform integration tests. Each test drives one showcase on the
deployed target image through the showcase entrypoint
(``/showcases/bin/cli``) and asserts that it runs to completion.

Unlike the feature integration tests (which verify individual ``feat_req``),
these tests demonstrate platform-level capabilities and are therefore linked
to the stakeholder requirements (``stkh_req``) they partially verify via
``@add_test_properties``. docs-as-code's source code linker turns those
properties into ``testlink`` attributes on the referenced requirement needs,
which surface in the "Stakeholder Requirements" chapter of the platform
verification report.

All such tests in this package are combined into a single suite by the
``pit`` target in this package's ``BUILD`` file.
"""

import re

from attribute_plugin import add_test_properties
from showcase_runner import run_showcases


@add_test_properties(
    partially_verifies=["stkh_req__communication__inter_process"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_communication_showcase(target):
    """The communication showcase exchanges tire-pressure data between a
    producer process and a consumer process, demonstrating inter-process
    communication on the platform."""

    output = run_showcases(target, "Communication Sender Receiver Example")
    # SAMPLE_COUNT=5 in chapter_3; == 5 is intentional (not >= 1).
    assert output.count("Tire data sent") == 5, (
        f"Expected 5 sends from producer (one per loop iteration), got:\n{output}"
    )
    # Rust Debug for f32 omits ".0" on whole numbers; >= 1 because sync discovery may drop the first sample.
    pressures = [float(m) for m in re.findall(r"Tire \{ pressure: (\d+(?:\.\d+)?) \}", output)]
    assert len(pressures) >= 1, f"Consumer received no tire pressure samples:\n{output}"
    assert all(5.0 <= p <= 9.0 for p in pressures), (
        f"Received tire pressures out of expected range [5.0, 9.0]: {pressures}:\n{output}"
    )
    assert "Successfully unoffered the service" in output, (
        f"Producer did not successfully unoffer the service:\n{output}"
    )
    assert "Producer operation completed" in output, f"Producer did not complete:\n{output}"
    assert "Consumer operation completed" in output, f"Consumer did not complete:\n{output}"


# The showcases below run the C++ mw::com tutorial chapters, see
# showcases/standalone/comm_tutorial.score.json and the "Communication Feature
# Showcases" section of showcases/README.md.


@add_test_properties(
    partially_verifies=["stkh_req__communication__inter_process"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_communication_method_call_showcase(target):
    """A consumer calls the methods of a provider process and receives the
    results (request/response, tutorial chapter 8)."""

    output = run_showcases(target, "Communication Method Call Example")
    assert re.search(r"add\(\d+, \d+\) = \d+", output), f"Provider did not handle 'add':\n{output}"
    assert re.search(r"add returned: \d+", output), f"Consumer got no 'add' result:\n{output}"
    assert "arithmetic_mean over 500 elements returned:" in output, (
        f"Consumer got no 'arithmetic_mean' result:\n{output}"
    )
    assert "All method calls completed." in output, f"Consumer did not complete its calls:\n{output}"


@add_test_properties(
    partially_verifies=["stkh_req__communication__inter_process"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_communication_event_callback_showcase(target):
    """The consumer is notified of new event samples through a receive handler
    (tutorial chapter 5)."""

    output = run_showcases(target, "Communication Event Callback Example")
    assert "Subscribed to 'message' event. Waiting for event-driven sample reception" in output, (
        f"Consumer did not subscribe:\n{output}"
    )
    assert output.count("Sample received (event-driven):") >= 1, f"Consumer was not notified of any sample:\n{output}"


@add_test_properties(
    partially_verifies=["stkh_req__communication__inter_process"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_communication_field_notification_showcase(target):
    """The consumer receives the initial values and the updates of the
    provider's fields (tutorial chapter 7)."""

    output = run_showcases(target, "Communication Field Notification Example")
    for field in ("front_left", "front_right", "rear_left", "rear_right"):
        # >= 2: the initial value on subscription plus at least one update.
        received = output.count(f"Field 'tire_pressure_{field}' update received (event-driven):")
        assert received >= 2, (
            f"Expected initial value and an update of tire_pressure_{field}, got {received}:\n{output}"
        )


@add_test_properties(
    partially_verifies=["stkh_req__communication__secure"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_communication_access_control_showcase(target):
    """A consumer whose allowedProvider list contains the provider uid receives
    data; a consumer that accepts only another uid refuses the provider
    (tutorial chapter 10)."""

    output = run_showcases(target, "Communication Access Control Example")
    assert 'Sample received. Event "message" update received:' in output, (
        f"Allowed consumer received no sample:\n{output}"
    )
    assert "Failed to create HelloWorldProxy" in output, (
        f"Consumer with allowedProvider 777 was not rejected:\n{output}"
    )
    assert "consumer_app showed the expected output" in output, f"Rejection was not confirmed:\n{output}"


@add_test_properties(
    partially_verifies=["stkh_req__communication__x_lang_comp", "stkh_req__communication__inter_process"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_communication_multi_language_showcase(target):
    """A C++ provider sends tire-pressure samples that the Rust tutorial
    consumer receives with the same values."""

    output = run_showcases(target, "Communication Multi Language Example")
    assert output.count("C++ provider sent tire pressure") == 8, f"Expected 8 sends from the C++ provider:\n{output}"
    assert "C++ provider stopped offering after sending 8 samples" in output, (
        f"C++ provider did not complete:\n{output}"
    )
    pressures = [float(m) for m in re.findall(r"Tire \{ pressure: (\d+(?:\.\d+)?) \}", output)]
    assert len(pressures) >= 1, f"Rust consumer received no tire pressure samples:\n{output}"
    # The C++ provider sends 5.0, 6.0, ... 12.0.
    assert all(5.0 <= p <= 12.0 and p.is_integer() for p in pressures), (
        f"Rust consumer received unexpected pressures {pressures}:\n{output}"
    )
    assert "Consumer operation completed" in output, f"Rust consumer did not complete:\n{output}"


@add_test_properties(
    partially_verifies=["stkh_req__communication__inter_process"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_communication_multiple_service_instances_showcase(target):
    """The provider offers three instances of one service; the consumer finds
    and receives from each of them (tutorial chapter 3)."""

    output = run_showcases(target, "Communication Multiple Service Instances Example")
    for instance in (1, 2, 3):
        assert f"Created and offered HelloWorld service instance: MyHelloWorldServiceInstance_{instance}" in output, (
            f"Provider did not offer instance {instance}:\n{output}"
        )
        assert f"Hello World from MyHelloWorldServiceInstance_{instance}" in output, (
            f"Consumer received nothing from instance {instance}:\n{output}"
        )
    assert output.count("Found new HelloWorld service instance") == 3, (
        f"Consumer did not discover exactly 3 instances:\n{output}"
    )


@add_test_properties(
    partially_verifies=["stkh_req__communication__inter_process"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_communication_queue_sizing_showcase(target):
    """Two consumers hold up to 4 and 5 samples; with 10 sample slots the
    provider never runs out of slots (tutorial chapter 6)."""

    output = run_showcases(target, "Communication Queue Sizing Example")
    assert output.count("Subscribed to 'message' event.") == 2, f"Both consumers must subscribe:\n{output}"
    assert "Sample received (polling):" in output, f"Consumers received no samples:\n{output}"
    assert "Failed to allocate sample_allocatee_ptr" not in output, (
        f"Provider ran out of sample slots although 4 + 5 + 1 = 10:\n{output}"
    )


@add_test_properties(
    partially_verifies=["stkh_req__communication__inter_process"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_communication_queue_overflow_showcase(target):
    """A subscription asking for more samples than the provider's free slots
    is rejected (tutorial chapter 6)."""

    output = run_showcases(target, "Communication Queue Overflow Example")
    assert "Subscribed to 'message' event." in output, f"First consumer did not subscribe:\n{output}"
    assert "Failed to subscribe with max_sample_count = 6" in output, (
        f"Oversubscribing consumer was not rejected:\n{output}"
    )


@add_test_properties(
    partially_verifies=["stkh_req__communication__inter_process"],
    test_type="interface-test",
    derivation_technique="requirements-analysis",
)
def test_communication_tracing_showcase(target):
    """Producer and consumer exchange data with tracing enabled in their
    configuration and a trace filter for the exchanged event."""

    output = run_showcases(target, "Communication Tracing Example")
    assert 'Sample received. Event "message" update received:' in output, (
        f"Consumer received no sample with tracing enabled:\n{output}"
    )
    assert "Parsing tracing config failed" not in output, f"Tracing configuration was rejected:\n{output}"
    assert "has been disabled in mw_com_config but is present in trace filter" not in output, (
        f"Tracing is not enabled for the traced event:\n{output}"
    )
