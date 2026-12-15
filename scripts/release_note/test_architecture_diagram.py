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
import pytest

from architecture_diagram import in_scope


@pytest.mark.parametrize("component_id", ["comp__fault_lib", "comp__fault_manager", "comp__uds_data_bridge"])
def test_diagnostics_scope_excludes_prototypes_with_in_scope_requirements(component_id):
    needs = {
        "feature": {"type": "feat_req", "valid_from": "v1.0.0"},
        "requirement": {
            "type": "comp_req",
            "docname": "modules/diagnostics/component/requirements/index",
            "derived_from": ["feature"],
        },
    }
    component = {"id": component_id, "docname": "modules/diagnostics/component/index"}

    assert not in_scope(needs, component, "v1.0.0")
    assert not in_scope(needs, component, "v1.0.1")
    assert in_scope(needs, component, "v2.0.0")


def test_other_components_follow_feature_scope():
    component = {"id": "comp__other", "docname": "modules/other/index"}
    needs = {
        "feature": {"type": "feat_req", "valid_from": "v2.0.0"},
        "requirement": {
            "type": "comp_req",
            "docname": "modules/other/requirements/index",
            "derived_from": ["feature"],
        },
    }

    assert not in_scope(needs, component, "v1.0.0")
    assert in_scope(needs, component, "v2.0.0")


def test_unversioned_feature_requirement_keeps_component_in_scope():
    component = {"id": "comp__other", "docname": "modules/other/index"}
    needs = {
        "unversioned": {"type": "feat_req"},
        "later": {"type": "feat_req", "valid_from": "v2.0.0"},
        "requirement": {
            "type": "comp_req",
            "docname": "modules/other/requirements/index",
            "derived_from": ["unversioned", "later"],
        },
    }

    assert in_scope(needs, component, "v1.0.0")
