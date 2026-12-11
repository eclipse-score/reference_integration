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
import unittest

from architecture_diagram import in_scope


class ReleaseScopeTest(unittest.TestCase):
    def test_diagnostics_scope_excludes_prototypes_with_in_scope_requirements(self):
        needs = {
            "feature": {"type": "feat_req", "valid_from": "v1.0.0"},
            "requirement": {
                "type": "comp_req",
                "docname": "modules/diagnostics/component/requirements/index",
                "derived_from": ["feature"],
            },
        }
        for component_id in ("comp__fault_lib", "comp__fault_manager", "comp__uds_data_bridge"):
            with self.subTest(component_id=component_id):
                component = {"id": component_id, "docname": "modules/diagnostics/component/index"}
                self.assertFalse(in_scope(needs, component, "v1.0.0"))
                self.assertFalse(in_scope(needs, component, "v1.0.1"))
                self.assertTrue(in_scope(needs, component, "v2.0.0"))

    def test_other_components_follow_feature_scope(self):
        component = {"id": "comp__other", "docname": "modules/other/index"}
        needs = {
            "feature": {"type": "feat_req", "valid_from": "v2.0.0"},
            "requirement": {
                "type": "comp_req",
                "docname": "modules/other/requirements/index",
                "derived_from": ["feature"],
            },
        }
        self.assertFalse(in_scope(needs, component, "v1.0.0"))
        self.assertTrue(in_scope(needs, component, "v2.0.0"))


if __name__ == "__main__":
    unittest.main()
