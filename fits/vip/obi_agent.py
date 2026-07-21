# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""OBI agent.

Active agent: contains sequencer, driver, and monitor.
The driver and sequencer are wired together in connect_phase.
The monitor's analysis port is exposed so the environment can subscribe
external scoreboards or coverage collectors.
"""

from pyuvm import (
    uvm_agent,
    uvm_sequencer,
    ConfigDB,
)

from .obi_driver  import ObiDriver
from .obi_monitor import ObiMonitor


class ObiAgent(uvm_agent):

    def build_phase(self):
        self.seqr    = uvm_sequencer("seqr", self)
        self.driver  = ObiDriver("driver", self)
        self.monitor = ObiMonitor("monitor", self)

    def connect_phase(self):
        self.driver.seq_item_port.connect(self.seqr.seq_item_export)
