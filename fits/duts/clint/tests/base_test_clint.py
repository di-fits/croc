# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""CLINT-specific base test (compatibility shim).

With the OBI feature model, all CLINT-specific setup is now declarative
in duts/clint/config.yaml:

  extra_port_init:
    rtc_i: 0          →  BaseTest.run_phase drives rtc_i=0 before reset

  capabilities.is_memory: false  →  ObiProtocolEnv selected (no scoreboard)

This file is kept for backward compatibility in case external code imports
ClintBaseTest.  The tests in fits/tests/test_*.py inherit directly from
BaseTest and pick up the CLINT config transparently via OBI_DUT_CONFIG.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../.."))

from tests.base_test import BaseTest

# ClintBaseTest is now identical to BaseTest.
# CLINT-specific setup (rtc_i=0, protocol-only env) is driven by config.yaml.
ClintBaseTest = BaseTest
