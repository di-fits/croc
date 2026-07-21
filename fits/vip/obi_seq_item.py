# Copyright 2026 FZI Forschungszentrum Informatik
# SPDX-License-Identifier: Apache-2.0

"""OBI transaction sequence item.

An OBI transfer has two phases:
  A-channel (manager → subordinate): req, addr, we, be, wdata, aid
  R-channel (subordinate → manager): rvalid, rdata, rid, err

The driver fills A-channel fields before sending; the driver populates
R-channel fields in-place before calling item_done() so the originating
sequence can inspect the response.
"""

import enum
from pyuvm import uvm_sequence_item


class ObiOpcode(enum.IntEnum):
    READ  = 0
    WRITE = 1


class ObiSeqItem(uvm_sequence_item):

    def __init__(self, name: str = "ObiSeqItem"):
        super().__init__(name)

        # A-channel (request)
        self.addr:  int = 0          # byte address (32-bit)
        self.we:    int = 0          # 1 = write, 0 = read
        self.be:    int = 0xF        # byte enables (4 bits; 0xF = all bytes active)
        self.wdata: int = 0          # write data (32-bit)
        self.aid:   int = 0          # transaction ID (1-bit for this config)

        # R-channel (response – filled by driver/monitor after completion)
        self.rdata: int = 0
        self.rid:   int = 0
        self.err:   int = 0

    @property
    def opcode(self) -> ObiOpcode:
        return ObiOpcode.WRITE if self.we else ObiOpcode.READ

    def __str__(self) -> str:
        op = "WR" if self.we else "RD"
        return (
            f"OBI {op} addr=0x{self.addr:08x} wdata=0x{self.wdata:08x} "
            f"be=0b{self.be:04b} aid={self.aid} | "
            f"rdata=0x{self.rdata:08x} rid={self.rid} err={self.err}"
        )

    # ------------------------------------------------------------------
    # Factory helpers
    # ------------------------------------------------------------------

    @classmethod
    def write(cls, addr: int, data: int, be: int = 0xF, aid: int = 0) -> "ObiSeqItem":
        item = cls("write_item")
        item.addr  = addr
        item.we    = 1
        item.be    = be
        item.wdata = data
        item.aid   = aid
        return item

    @classmethod
    def read(cls, addr: int, aid: int = 0) -> "ObiSeqItem":
        item = cls("read_item")
        item.addr = addr
        item.we   = 0
        item.be   = 0xF
        item.aid  = aid
        return item
