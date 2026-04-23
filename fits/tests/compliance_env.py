"""OBI compliance test environment.

Wires:
  ObiAgent.monitor.ap → ObiScoreboard.analysis_export

The ObiProtocolChecker runs independently in run_phase, sampling every rising
clock edge.  It does NOT consume the analysis port — it reads DUT signals
directly so it can perform cycle-accurate checks that require observing the bus
state before and after handshake signals change.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pyuvm import uvm_env

from vip.obi_agent            import ObiAgent
from vip.obi_scoreboard       import ObiScoreboard
from vip.obi_protocol_checker import ObiProtocolChecker


class ObiComplianceEnv(uvm_env):

    def build_phase(self):
        self.agent   = ObiAgent("agent", self)
        self.scoreboard = ObiScoreboard("scoreboard", self)
        self.checker = ObiProtocolChecker("checker", self)

    def connect_phase(self):
        self.agent.monitor.ap.connect(self.scoreboard.analysis_export)
