---
title: OBI Interface Specification
revision: v1.6.0
source: https://github.com/openhwgroup/obi/blob/main/OBI-v1.6.0.pdf
type: specification
status: active
tags: [inteface, bus, obi, fits-lib]
related: []
---

# OBI Interface Specification

Point-to-point manager/subordinate bus protocol with A (address) and R (response) channels, handshake via req/gnt and rvalid/rready. Parametric widths for data, address, user signals, and optional integrity extensions.

## Port Specification (Structure)

YAML spec shows the formalized port structure with additional semantics used in point-to-point OBI links.
Note that this list differs slightly from the used OBI port names in RI5CY and CV32E40P (as in these CPUs the OBI port names are prefixed with instr*or data* (to differentiate the instruction and data side bus interfaces) and postfixed with \_i or \_o (to indicate the port direction)).
Furthermore, RI5CY and CV32E40P do not support the err, auser, wuser, atop, memtype, prot, dbg, ruser, aid, mid, rid, reqpar, gntpar, rvalidpar, rreadypar, achk, rchk extensions nor the rready handshake signal.
Additions to the RI5CY bus interface are highlighted in green.
Furthermore, non-used signals are omitted from these RISC-V cores (e.g. we, be, and wdata on the instruction interface).

```YAML
# Table 1
revision: v1.6.0
source: https://github.com/openhwgroup/obi/blob/main/OBI-v1.6.0.pdf

constraints:
  endianness:
    value: little
    note: "The OBI protocol is defined only for little-endian systems."

parameters:
  COMB_GNT:
    default: False
    comment: "Defines whether gnt is allowed to combinatorially depend on OBI inputs."
  AUSER_WIDTH:
    default: 0
    comment: "Width of the auser signal. RI5CY, Ibex, CV32E40P do not have the auser
      signal."
  WUSER_WIDTH:
    default: 0
    comment: "Width of the wuser signal. RI5CY, Ibex, CV32E40P do not have the wuser
      signal."
  RUSER_WIDTH:
    default: 0
    comment: "Width of the ruser signal. RI5CY, Ibex, CV32E40P do not have the ruser
      signal."
  ADDR_WIDTH:
    default: 32
    comment: "Width of the addr signal."
  DATA_WIDTH:
    default: 32
    comment: "Width of the rdata and wdata signals. be width is DATA_WIDTH / 8.
      Valid DATA_WIDTH settings are 32 and 64."
  ID_WIDTH:
    default: 0
    comment: "Width of the aid and rid signals."
  MID_WIDTH:
    default: 0
    comment: "Width of the mid signal."
  ACHK_WIDTH:
    default: 0
    comment: "Width of the achk signal."
  RCHK_WIDTH:
    default: 0
    comment: "Width of the rchk signal."
  INTEGRITY:
    default: 0
    comment: "Defines whether interface integrity signals are present."
  BE_FULL:
    default: 0
    comment: "Defines whether full be flexibility is allowed."

features:
  HAS_A_EXT:
    description: "Only present on cores that (optionally) support the A extension."
  HAS_IF_INTEGRITY:
    description: "Only present on cores that (optionally) support interface
      integrity. rreadypar can be omitted if rready is omitted."

ports:
  global:
    clk:
      src: clock_source
      dst: all
      width: 1
      description: "The bus clock times all bus transfers. All signal timings are
        related to the rising edge of clk."
    reset_n:
      src: reset_controller
      dst: all
      width: 1
      description: "The bus reset signal is active LOW and resets the system and the
        bus. This is the only active LOW signal."
  a_channel:
    req:
      src: manager
      dst: subordinate
      width: 1
      description: "Address transfer request. req=1 signals the availability of valid
        address phase signals."
    gnt:
      src: subordinate
      dst: manager
      width: 1
      description: "Grant. Ready to accept address transfer. Address transfer is
        accepted on rising clk with req=1 and gnt=1."
    addr:
      src: manager
      dst: subordinate
      width: ADDR_WIDTH
      description: "Address"
    we:
      src: manager
      dst: subordinate
      width: 1
      description: "Write Enable, high for writes, low for reads."
      tieoff:
        default: "1’b0"
        description: "Read-only"
    be:
      src: manager
      dst: subordinate
      width: "DATA_WIDTH / 8"
      description: "Byte Enable. Is set for the bytes to write/read."
      tieoff:
        default: "{(DATA_WIDTH / 8){1'b1}}"
        description: "All byte lanes enabled"
    wdata:
      src: manager
      dst: subordinate
      width: DATA_WIDTH
      description: "Write data. Only valid for write transactions. Undefined for read
        transactions."
      tieoff:
        default: "'b0"
        description: "Write data ignored"
    auser:
      src: manager
      dst: subordinate
      width: AUSER_WIDTH
      description: "Address Phase User signals. Valid for both read and write transactions."
      optional: true
      present_when: "AUSER_WIDTH > 0"
      note: "The semantics of these signals is implementation defined. New signals not
        present on RI5CY, Ibex, or CV32E40P. The tie-off values as specified in
        section 3.7 shall be assumed if signals are not present."
      tieoff:
        default: "'b0"
        description: "All bits 0"
    wuser:
      src: manager
      dst: subordinate
      width: WUSER_WIDTH
      description: "Additional Address Phase User signals. Only valid for write
        transactions. Undefined for read transactions."
      optional: true
      present_when: "AUSER_WIDTH > 0"
      note: "The semantics of these signals is implementation defined. New signals not
        present on RI5CY, Ibex, or CV32E40P. The tie-off values as specified in
        section 3.7 shall be assumed if signals are not present."
      tieoff:
        default: "'b0"
        description: "All bits 0"
    aid:
      src: manager
      dst: subordinate
      width: 1
      description: "Address Phase transaction identifier."
      note: "New signals not present on RI5CY, Ibex, or CV32E40P. The tie-off values
        as specified in section 3.7 shall be assumed if signals are not
        present."
      tieoff:
        default: "'b0"
        description: "All bits 0"
    atop:
      src: manager
      dst: subordinate
      width: 6
      description: "Atomic Operation."
      optional: true
      present_when: HAS_A_EXT
      note: "New signals not present on RI5CY, Ibex, or CV32E40P. The tie-off values
        as specified in section 3.7 shall be assumed if signals are not
        present."
      tieoff:
        default: "'b0"
        description: "All bits 0 (no atomic/exclusive transaction)"
    memtype:
      src: manager
      dst: subordinate
      width: 2
      description: "Memory type attributes."
      note: "New signals not present on RI5CY, Ibex, or CV32E40P. The tie-off values
        as specified in section 3.7 shall be assumed if signals are not
        present."
      optional: true
      tieoff:
        default: "2'b0"
        description: "Non-bufferable, non-cacheable"
    mid:
      src: manager
      dst: subordinate
      width: MID_WIDTH
      description: "Manager ID."
      optional: true
      present_when: "MID_WIDTH > 0"
      note: "The semantics of this signals is implementation defined. New signals not
        present on RI5CY, Ibex, or CV32E40P. The tie-off values as specified in
        section 3.7 shall be assumed if signals are not present."
      tieoff:
        default: "'b0"
        description: "All bits 0"
    prot:
      src: manager
      dst: subordinate
      width: 3
      description: "Protection attributes."
      note: "New signals not present on RI5CY, Ibex, or CV32E40P. The tie-off values
        as specified in section 3.7 shall be assumed if signals are not
        present."
      optional: true
      tieoff:
        default: "3'b111"
        description: "Data access, Machine mode"
    dbg:
      src: manager
      dst: subordinate
      width: 1
      description: "Debug access."
      optional: true
      tieoff:
        default: "1'b0"
        description: "Non debug access"
    reqpar:
      src: manager
      dst: subordinate
      width: 1
      description: "Parity bit for req signal (odd parity)."
      optional: true
      present_when: HAS_IF_INTEGRITY
      note: "New signals not present on RI5CY, Ibex, or CV32E40P. The tie-off values
        as specified in section 3.7 shall be assumed if signals are not
        present."
    gntpar:
      src: subordinate
      dst: manager
      width: 1
      description: "Parity bit for gnt signal (odd parity)."
      optional: true
      present_when: OBI_HAS_IF_INTEGRITY
      note: "New signals not present on RI5CY, Ibex, or CV32E40P. The tie-off values
        as specified in section 3.7 shall be assumed if signals are not
        present."
    achk:
      src: manager
      dst: subordinate
      width: ACHK_WIDTH
      description: "Checksum for address phase signals (except achk itself)."
      optional: true
      present_when: OBI_HAS_IF_INTEGRITY
      note: "New signals not present on RI5CY, Ibex, or CV32E40P. The tie-off values
        as specified in section 3.7 shall be assumed if signals are not
        present."
  r_channel:
    rvalid:
      src: subordinate
      dst: manager
      width: 1
      description: "Response transfer request. rvalid=1 signals the availability of
        valid response phase signals. Used for both reads and writes."
    rready:
      src: manager
      dst: subordinate
      width: 1
      description: "Ready to accept response transfer. Response transfer is accepted
        on rising clk with rvalid=1 and rready=1."
      note: "New signals not present on RI5CY, Ibex, or CV32E40P. The tie-off values
        as specified in section 3.7 shall be assumed if signals are not
        present."
      tieoff:
        default: "1'b1"
        description: "RI5CY, Ibex, and CV32E40P do not have an rready signal. They are
          always ready to accept the response transfer for any granted
          transaction they issued."
    rdata:
      src: subordinate
      dst: manager
      width: DATA_WIDTH
      description: "Read data. Only valid for read transactions. Undefined for write
        transactions."
      tieoff:
        default: "'0"
        description: "All bits 0 (this tie off is for write-only OBI ports)"
    err:
      src: subordinate
      dst: manager
      width: 1
      description: "Error."
      note: "New signals not present on RI5CY, Ibex, or CV32E40P. The tie-off values
        as specified in section 3.7 shall be assumed if signals are not
        present."
      tieoff:
        default: "1'b0"
        description: "No error"
    ruser:
      src: subordinate
      dst: manager
      width: AUSER_WIDTH
      description: "Response phase User signals. Only valid for read transactions.
        Undefined for write transactions."
      optional: true
      present_when: "AUSER_WIDTH > 0"
      note: "New signals not present on RI5CY, Ibex, or CV32E40P. The tie-off values
        as specified in section 3.7 shall be assumed if signals are not
        present."
      tieoff:
        default: "'b0"
        description: "All bits 0"
    rid:
      src: subordinate
      dst: manager
      width: ID_WIDTH
      description: "Response Phase transaction identifier."
      note: "New signals not present on RI5CY, Ibex, or CV32E40P. The tie-off values
        as specified in section 3.7 shall be assumed if signals are not
        present."
    exokay:
      src: subordinate
      dst: manager
      width: 1
      description: "Exclusive transaction okay."
      optional: true
      present_when: HAS_A_EXT
      note: "New signals not present on RI5CY, Ibex, or CV32E40P. The tie-off values
        as specified in section 3.7 shall be assumed if signals are not
        present."
      tieoff:
        default: "1'b0"
        description: "Cause exclusive transaction failure"
    rvalidpar:
      src: subordinate
      dst: manager
      width: 1
      description: "Parity bit for rvalid signal (odd parity)."
      optional: true
      present_when: HAS_IF_INTEGRITY
      note: "New signals not present on RI5CY, Ibex, or CV32E40P. The tie-off values
        as specified in section 3.7 shall be assumed if signals are not
        present."
    rreadypar:
      src: manager
      dst: subordinate
      width: 1
      description: "Parity bit for rready signal (odd parity)."
      optional: true
      present_when: HAS_IF_INTEGRITY
      note: "New signals not present on RI5CY, Ibex, or CV32E40P. The tie-off values
        as specified in section 3.7 shall be assumed if signals are not
        present."
    rchk:
      src: subordinate
      dst: manager
      width: RCHK_WIDTH
      description: "Checksum for address phase signals (except rchk itself)."
      optional: true
      present_when: HAS_IF_INTEGRITY
      note: "New signals not present on RI5CY, Ibex, or CV32E40P. The tie-off values
        as specified in section 3.7 shall be assumed if signals are not
        present."
```

## Protocol Specification (Behavior)

### 3.3 Protocol adherence

OBI is a point-to-point protocol (between manager and subordinate), similar to a much simplified AXI protocol.
The protocol works as follows (simplified, details omitted in this initial description).

An OBI link consists of two channels (plus a global clk and reset_n):

- The address channel, called the A channel.
- The response channel, called the R channel.

An OBI transaction consists of two transfers:

- An address phase transfer over the A channel.
- A response phase transfer over the R channel.

The address phase transfer is as follows:

- The manager indicates the validity of its address phase signals (i.e. addr, wdata, we, be, auser, aid, mid, wuser, prot, memtype, dbg, atop, achk) by settings its request (req) high.
- The subordinate indicates its readiness to accept the address phase signals by setting grant (gnt) high.
- The address phase of a transaction starts in the cycle in which req goes high and completes on the rising clk edge when both req and gnt are high.

> Note that the write data (wdata) is also part of the address phase signals in the A channel.

The response phase transfer is as follows:

- After a granted request (in the A channel), the subordinate indicates the validity of its response phase signals (i.e. rdata, err, ruser, rid, exokay, rchk) by setting rvalid high.
- The manager indicates its readiness to accept the response phase signals by setting rready high.
- The response phase of a transaction starts in the cycle in which rvalid goes high and completes on the rising clk edge when both rvalid and rready are high.

> Note that the response phase of a transaction per definition has no overlap with the address phase of that same transaction. However, the response phase does not necessarily immediately follow the address phase as wait states can be inserted in between these two phases by keeping rvalid low (and this is not considered part of the response phase).

The following definitions will be used in the remainder of this document:

- Address phase signals

  The signals from manager to subordinate of which the validity is controlled by req (and gnt): addr, wdata, we, be, auser, wuser, aid, mid, prot, memtype, dbg, atop, achk.
  The value of the address phase signals is undefined outside the address phase.

  > In figures addr is often used as a representative of the address phase signals. Timing and validity of addr, wdata, we, be, auser, wuser, aid, mid, prot, memtype, dbg, atop, achk are equal.

- Response phase signals

  The signals from subordinate to manager of which the validity is controlled by rvalid (and rready): rdata, err, ruser, rid, exokay.
  The value of the response phase signals is undefined outside the response phase. Note that this also implies that the value of err is undefined when rvalid is low.

  > In figures rdata is often used as a representative of the response phase signals. Timing and validity of rdata, err, ruser, rid, exokay, rchk are equal (although rdata and ruser are undefined for write transactions).

- Address channel (A)

  The address channel (A) is the combination of req, gnt, and the address phase signals. An address channel is similar to AXI’s write address channel, read address channel, and write data channel (although in OBI these channels are basically all mapped onto one channel).

- Response channel (R)

  The response channel (R) is the combination of rvalid, rready, and the response phase signals. A response channel is similar to AXI’s write response channel and read data channel (although in OBI these channels are basically all mapped onto one channel).

- OBI link

  An OBI link is the combination of an address channel (A) with its associated response channel (R). An OBI link relies on the presence of a global clk and reset_n as well.

- Address phase

  The first cycle of the address phase is the cycle in which req=1; the last cycle of the address phase is the cycle in which both req=1 and gnt=1.

- Address phase transfer

  The transfer of address phase signals over the A channel from manager to subordinate that takes place during the address phase.

- Response phase

  The first cycle of the response phase is the cycle in which rvalid=1; the last cycle of the response phase is the cycle in which both rvalid=1 and rready=1.

- Response phase transfer

  The transfer of response phase signals over the R channel from subordinate to manager that takes place during the response phase.

- In order

  OBI links are in order, i.e. the response phase transfers are sent in in the same order as their corresponding address phase transfers were issued.

- Transaction

  An OBI (read or write) transaction consists of an address phase transfer which is (not necessarily immediately) followed by an associated response phase transfer. A transaction starts when its address phase transfer starts. A transaction ends when its response phase transfer ends.

- Exclusive transaction

  An exclusive OBI transaction is an OBI transaction with atop[5] = 1 and atop[4:0] = 5'h2 (LR.W/D) or atop[4:0] = 5'h3 (SC.W/D).

  > A RISC-V core with support for the A extension and an OBI interface would use such transactions on its data interface for load-reserved and store-conditional instructions.

- Atomic transaction

  An atomic OBI transaction is an OBI transaction with atop[5] = 1.

  > A RISC-V core with support for the A extension and an OBI interface would use such transactions on its data interface for LR.W/D, SC.W/D, AMOSWAP.W/D, AMOADD.W/D, AMOXOR.W/D, AMOAND.W/D, AMOOR.W/D, AMOMIN.W/D, AMOMAX.W/D, AMOMINU.W/D, AMOMAXU.W/D

- Outstanding (accepted) transaction

  A transaction that has been accepted, but has not ended yet is called an outstanding transaction (or equivalently, an outstanding accepted transaction). Multiple outstanding transactions can be present at the same time as new address phase transfers can be issued by the manager before the subordinate has issued all corresponding response transfers.

#### 3.3.1 Clock and reset

**R-1**:
OBI links shall rely on a single interface clock (clk) and reset (reset_n) that is common between the manager and subordinate.

**R-1.1**:
Managers and subordinates shall only ever sample OBI signals on the positive edge of clk.

> Any other sampled address or response channel signals shall be considered unstable and ignored, including data sampled on faster clock edges or negative clock edges.

**R-1.2**:
Managers and subordinates shall never generate OBI signals on the negative edge of clk.

**R-1.3**:
OBI signals shall not be assumed to remain stable between clk edges (i.e. multi-cycle path exceptions shall never be used).

**R-2**:
OBI protocol compliance requirements always apply except for during OBI reset assertion.

**R-2.1**:
During reset assertion req shall be driven low.

**R-2.2**:
During reset assertion rvalid shall be driven low.

> OBI manager or subordinate reconfiguration, software-based resets, clock disabling, etc. are no valid reasons to break OBI protocol compliance.

#### 3.3.2 Handshake process

The OBI address channel uses a handshake process to transfer address phase info.
The protocol is similar to AXI’s VALID/READY handshake process (with OBI’s req signal acting as AXI’s VALID signal, and OBI’s gnt signal acting as AXI’s READY signal).

**R-3**:
The address channel A shall use a two-way control handshake (req+gnt) between manager and subordinate.

**R-3.1**:
The manager shall assert req to indicate the validity of the address phase signals.

**R-3.1.1**:
The manager shall keep its address phase signals stable during the address phase.

> This requirement does not apply to undefined signals, i.e. the values of wdata and wuser are not required to be kept stable during the address phase of a read transaction. The value of the Byte Enable (be) signal does not affect the stability requirement of any signal.

**R-3.1.2**:
The manager shall not de-assert (retract) req until after the last cycle of the address phase.

> Request retraction is allowed during reset activation when both manager and subordinate are being reset.

**R-3.2**:
The subordinate shall indicate its readiness to accept the address phase transfer by asserting gnt.

**R-3.2.1**:
The subordinate shall be allowed to assert gnt at any time (even before the corresponding req).

**R-3.2.2**:
The subordinate shall be allowed to de-assert (retract) gnt at any time.

The OBI response channel uses a handshake process to transfer response phase info.
The protocol is similar to AXI’s VALID/READY handshake process (with OBI’s rvalid signal acting as AXI’s VALID signal, and OBI’s rready signal acting as AXI’s READY signal).

> Certain managers (e.g. RI5CY) do not implement the rready signal. Such managers are always ready to accept the response transfer of any transaction they initiated. These managers can be thought of as having rready tied high.

**R-4**:
The response channel R shall use a two-way control (rvalid+rready) between subordinate and manager.

**R-4.1**:
The subordinate shall assert rvalid to indicate the validity of the response phase signals.

**R-4.1.1**:
The subordinate shall keep its response phase signals stable during the response phase.

> This requirement does not apply to undefined signals, i.e. the values of rdata and ruser are not required to be kept stable during the response phase of a write transaction. The value of the Byte Enable (be) signal does not affect the stability requirement of any signal.

**R-4.1.2**:
The subordinate shall not de-assert (retract) rvalid until after the last cycle of the response phase.

**R-4.1.3**:
Validity of rdata shall only be implied for read transactions.

**R-4.2**:
The manager shall indicate its readiness to accept the response phase transfer by asserting rready.

**R-4.2.1**:
The manager shall be allowed to assert rready at any time (even before the corresponding rvalid).

**R-4.2.2**:
The manager shall be allowed to de-assert (retract) rready at any time.

In addition to the above requirements for A and R channels separately, some requirements exist on the interaction between the A and R channels.

**R-5**:
The response phase transfer for a transaction shall not start before the corresponding address phase transfer has finished (i.e. req and gnt need to have been sampled high before rvalid=1 is allowed).

> So, for a single transaction the earliest that rvalid=1 can happen is in the clk cycle after both req and gnt have been sampled high. A subordinate can postpone its response by keeping rvalid=0 the initial cycles after both req and gnt have been sampled high.

**R-6**:
Response phase transfers shall be sent in the same order as their corresponding address phase transfers.

### 3.4 Signals

#### 3.4.1 be

Not all be signal values are considered valid.
The only valid be signals values are the ones needed to support transfers resulting from (possibly mis-aligned) byte, halfword, word, or double-word (for `DATA_WIDTH=64`) loads/stores.

> A misaligned load/store is a load/store in which the address is not aligned to the related data, i.e. a load/store of a halfword with a non-halfword-aligned address or a load/store of a word with a non-word-aligned address. Managers that perform misaligned load/stores might have to issue multiple OBI transactions for each such load/store.

**R-7**:
(BE_FULL = 0) The be values during the address phase of a transaction shall be as follows:

- At least one of the be bits shall be set to 1.
- The 1’s in be shall be contiguous.

> So (for `DATA_WIDTH=32`) `be = 4’b1000`, `be = 4’b0110`, `be = 4’b1110` are valid values whereas for example `be = 4’b0000` and `be = 4’b1010` are not valid values during the address phase of a transaction. Outside of the address phase of a transfer the be signal is not constrained and e.g. `be = 4’b0000` is allowed.

**R-7.1**:
`be[N]` shall be the byte enable signal for (r/w) `data[(N*8)+7 : (N*8)+0]`.

The subordinate behavior in case of invalid be signaling is **unpredictable**.
There is no requirement for subordinates to signal an OBI error in case of invalid `be` signaling.

**R-8**:
(`BE_FULL = 1`) The be values during the address phase of a transaction shall not have any value restrictions.

> All bits in be are allowed to be set to 0. The 1’s in be do not need to be contiguous.

**R-8.1**:
`be[N]` shall be the byte enable signal for (r/w) `data[(N*8)+7 : (N*8)+0]`.

#### 3.4.2 addr

**R-9**:
The least significant addr bits (i.e. `addr[1:0]` in case `DATA_WIDTH = 32`, `addr[2:0]` in case `DATA_WIDTH = 64`) shall be consistent with the be value during the address phase of a transaction, i.e.:

- If i is the index of the least signification bit in be that is 1, then the least significant addr bits shall be <= i.

> For example for `DATA_WIDTH = 32`: If `be[] = 4’b0001`, then as `be[0]` is the least significant set bit in `be[]`, `addr[1:0]` shall `be <= 0`; if `be[] = 4’b0100`, then as `be[2]` is the least significant set bit in `be[]`, `addr[1:0]` shall `be <= 2`; if `be[] = 4’b0110`, then as `be[1]` is the least significant set bit in `be[]`, `addr[1:0]` shall `be <= 1`; reversely, `addr[1:0] = 2’b00` is consistent with all `be[]` values that are allowed according to R-7: , and `addr[1:0] = 2’b11` is consistent only with `be[] = 4’b1000`.

The subordinate behavior in case of invalid addr signaling is **unpredictable**.
There is no requirement for subordinates to signal an OBI error in case of invalid addr-be combinations.

#### 3.4.3 aid, rid

The transaction identifiers (`aid`, `rid`) are intended to be used by interconnect infrastructure to route back the response transfers to the manager from which the corresponding address phase transfer originated.
For this purpose the interconnect will add bits to `aid` when routing a transfer towards a subordinate.
A subordinate will mirror back the received `aid` via the `rid` of the same transaction, after which the interconnect will use (and strip) the added bits from rid to route back the response transfer to the correct manager.

OBI links are always in-order (no matter `aid` or `rid`); the ordering model is not in any way related to the transaction identifiers.

**R-10**:
For each OBI transaction an OBI subordinate shall ‘mirror back’ the value received on `aid` via `rid` (i.e. the `rid` for the response phase transfer shall be equal to the aid of the corresponding address phase transfer).

#### 3.4.4 mid

The manager identifier (`mid`) is intended to be used by subordinates to identify the manager that initiated the transaction.
There is no requirement that all transactions from the same manager use the same identifier (although this would be the typical behavior) nor that manager identifiers used by different managers are unique (although typically they would be unique).
The semantics of this signal is implementation defined.

#### 3.4.5 prot

The `prot` signal is used to specify additional protection attributes for a transaction.
The `prot` signal is an optional signal.
If it is not used, then it is recommended to tie it off.

Bits:

- `prot[0]`
  - Usage: Instruction access (`1’b0`) vs. Data access (`1’b1`)
- `prto[2:1]`
  - Usage: User/Application (`2’b00`), Supervisor (`2’b01`), Reserved (`2’b10`), Machine (`2’b11`)
  - Comment: This matches the privilege levels.

> The prot signal is expected to be extended with the following information in the future:
>
> - Trust status of the requesting instruction.
> - Trust status of the memory access.
> - Trusted domain identification.

#### 3.4.6 memtype

The memtype signal is used to specify additional memory attributes for a transaction.
The memtype signal is an optional signal.
If it is not used, then it is recommended to tie it off.

Bits:

- `memtype[0]`
  - Usage: Non-bufferable (0) or Bufferable (1)
  - Comment: A manager can drive this signal based on its Physical Memory Attribution (PMA) definition.
- `memtype[1]`
  - Usage: Non-cacheable (0) or Cacheable (1)
  - Comment: A manager can drive this signal based on its Physical Memory Attribution (PMA) definition.

#### 3.4.7 dbg

The `dbg` signal is used to specify whether the transaction is initiated (directly or indirectly) by a debugger (`dbg = 1’b1`) or not (`dbg = 1’b0`).
The `dbg` signal is an optional signal.
If it is not used, then it is recommended to tie it off.

#### 3.4.8 atop

The atop signal is used to signal the type of atomic memory transaction (from the RISC-V A extension) that needs to be performed.
The atop signal is an optional signal.
If it is not used, then it is recommended to tie it off.

**R-11**:
The atop values during the address phase of a transaction shall be as defined in R-11.1-6.

**R-11.1**:
`atop[5]` shall be 1 for a transaction related to any atomic memory transaction (`LR.W/D`, `SC.W/D`, `AMOSWAP.W/D`, `AMOADD.W/D`, `AMOXOR.W/D`, `AMOAND.W/D`, `AMOOR.W/D`, `AMOMIN.W/D`, `AMOMAX.W/D`, `AMOMINU.W/D`, `AMOMAXU.W/D` as specified in [^RISC-V-UNPRIV]) and 0 otherwise.

**R-11.2**:
`atop[4:0]` shall be equal to bits `[31:27]` of the instruction as specified in [^RISC-V-UNPRIV] if the transaction is due to the execution of an Atomic instruction and 0 otherwise:

- `5'h2 : LR.W/D`
- `5'h3 : SC.W/D`
- `5'h1 : AMOSWAP.W/D`
- `5'h0 : AMOADD.W/D`
- `5'h4 : AMOXOR.W/D`
- `5'hC : AMOAND.W/D`
- `5'h8 : AMOOR.W/D`
- `5'h10 : AMOMIN.W/D`
- `5'h14 : AMOMAX.W/D`
- `5'h18 : AMOMINU.W/D`
- `5'h1C : AMOMAXU.W/D`

> The atomic memory operation (AMO*) transactions perform read-modify-write operations as defined in [^RISC-VUNPRIV] at the target. For address `addr` and write data `wdata`, the AMO* transactions atomically return the original content from address `addr` via `rdata`, apply the associated operator (e.g. ADD, XOR) to this `rdata` and `wdata`, and store the resulting data at address `addr`.

**R-11.3**:
The transaction associated with a LR.W shall have we = 0; the other atomic memory transactions (i.e. SC.W, AMO\*) shall use we = 1.

**R-11.4**:
The address addr used in an atomic memory transaction shall be naturally aligned.

> Naturally aligned means eight-byte aligned for 64-bit words (i.e. when related to *.D instructions) and four-byte aligned for 32-bit words (i.e. when related to*.W instructions).

**R-11.5**:
The byte enables be used in an atomic memory transaction shall indicate a word or double-word transfer as implied by the related *.W or*.D instruction.

**R-11.6**:
The required initiator ID for atomic transactions shall be aid.

> The aid identifier can be used by the circuit managing the reservation set for a LR.W.

**R-12**:
An OBI manager shall prevent initiating a transaction if it would lead to multiple outstanding transactions with the same aid of which at least one transaction is an atomic transaction.

#### 3.4.9 exokay

The exokay signal is used to signal success or failure for exclusive transactions (i.e. those transactions resulting from RISC-V load-reserved (LR.W/D) and store-conditional instructions (SC.W) [^RISC-V-UNPRIV].
The `exokay` signal is an optional signal.
If it is not used, then it is recommended to tie it off.

**R-13**: exokay shall indicate the success (exokay = 1) or failure (exokay = 0) for exclusive transactions.

**R-13.1**:
For a LR.W/D related transaction (i.e. atop[5] = 1’b1, atop[4:0] = 5’h2) success shall be signaled via exokay (only) if the target sending the response supports exclusive accesses.

> Success indicates that the reservation set has been updated according to the LR.W related transaction.

**R-13.2**:
For a SC.W/D related transaction (i.e. atop[5] = 1’b1, atop[4:0] = 5’h3) success shall be signaled via exokay (only) if the target sending the response supports exclusive accesses and the related reservation is still valid and the reservation set contains the bytes being written.

> See [^RISC-V-UNPRIV] for more information about LR.W/D and SC.W/D.

**R-13.3**:
Other transactions (i.e. with `atop[5] != 1’b1` or `atop[4:0]` not in `{5’h2, 5’h3}`) shall signal `exokay` = 0.

**R-13.4**:
The exokay and err signals shall adhere to (`{err, exokay}`):

- `2'b00`
  - Usage: Success of non-exclusive transaction Failure of exclusive transaction
  - Comment: Possible for any transaction type.
- `2'b01`
  - Usage: Success of exclusive transaction
  - Comment: Only possible for LR.W/D or SC.W/D.
- `2'b10`
  - Usage: Bus error
  - Comment: E.g. not supported data width, write to read-only location, etc.
- `2'b11`
  - Usage: Reserved
  - Comment: Target shall not issue this.

> The exact definition of success for a LR.W/D – SC.W/D transaction pair is platform specific (e.g. the platform needs to define the reservation set and potential requirements on other OBI signals as e.g. addr, be, prot).

#### 3.4.10 reqpar, gntpar, rvalidpar, rreadypar

The reqpar, gntpar, rvalidpar and rreadypar signals are optional OBI interface integrity related signals.
The reqpar, gntpar, rvalidpar and rreadypar signals are the (odd) parity signals for req, gnt, rvalid and rready respectively.
These signals can be used to increase robustness of the implementation (e.g. against transient errors).
The reqpar, gntpar, rvalidpar and rreadypar are neither address phase signals nor response phase signals (they are required to be valid always except for during reset).

**R-14**:
The reqpar signal shall be the inverse of req at each rising clk edge (when not in reset).

**R-15**:
The gntpar signal shall be the inverse of gnt at each rising clk edge (when not in reset).

**R-16**:
The rvalidpar signal shall be the inverse of rvalid at each rising clk edge (when not in reset).

**R-17**:
The rreadypar signal shall be the inverse of rready at each rising clk edge (when not in reset).

#### 3.4.11 achk, rchk

The achk and rchk signal are optional OBI interface integrity related signals.
The achk signal provides a checksum for the other (i.e. not achk itself) address phase signals.
The actual checksum format (e.g. odd parity or SECDED) as well as which exact address phase signals are covered is left open and only specified at the platform level.
Similarly, rchk provides a checksum for the other (i.e. not rchk itself) response phase signals.

> The actual checksum formats could get specified (or recommended) in a later version of this specification.

**R-18**:
The achk signal shall provide a checksum for the other (i.e. not achk itself) address phase signals in a platform defined manner.

**R-18.1**:
The achk only needs to provide a matching checksum for the other address phase signals at rising clk edges with req = 1.

**R-18.2**:
The wdata and wuser are allowed to be excluded from the integrity scheme for read transactions in one of the following manners: [R-18.2.1, R-18.2.2].

**R-18.2.1**:
The achk signal bit(s) can be specified to not depend on wdata or wuser for read transactions.

**R-18.2.2**:
The achk signal bit(s) that do depend on wdata or wuser for read transactions shall be clearly documented and shall not be required to be checked for read transactions.

> In contrast to version v1.2 and v1.3 of this specification on some platforms it can therefore now be the case that certain achk bits shall not be checked for read transactions at the subordinate.

**R-19**:
The rchk signal shall provide a checksum for the other (i.e. not rchk itself) response phase signals in a platform defined manner.

**R-19.1**:
The rchk only needs to provide a matching checksum for the other response phase signals at rising clk edges with `rvalid = 1`.

**R-19.2**:
The rdata and ruser signals are allowed to be excluded from the integrity scheme for write transactions in one of the following manners: [R-19.2.1, R-19.2.2]

**R-19.2.1**:
The rchk signal bit(s) can be specified to not depend on rdata or ruser for write transactions.

**R-19.2.2**:
The rchk signal bit(s) that do depend on rdata or ruser for write transactions shall be clearly documented and shall not be required to be checked for write transactions.

> In contrast to version v1.2 and v1.3 of this specification on some platforms it can therefore now be the case that certain rchk bits shall not be checked for write transactions at the manager.

**R-20**:
Atomic transactions shall be treated as both a read and a write transaction with respect to achk/rchk usage.

### 3.5 Dependencies

In order to ease system level integration and system level timing additional requirements are imposed on the OBI signals.
These requirements are aimed at preventing deadlock, combinatorial loops, and unnecessarily long paths at the system level.

**R-21**:
OBI link outputs (excluding gnt and gntpar) shall not combinatorially depend on OBI link inputs, specifically (but not limited to): [R-21.1, R-21.2, R-21.3]

**R-21.1**:
For a manager, req shall not combinatorially depend on gnt or rvalid (nor on gntpar or rvalidpar).

**R-21.2**:
For a manager, rready shall not combinatorially depend on gnt or rvalid (nor on gntpar or rvalidpar).

**R-21.3**:
For a subordinate, rvalid shall not combinatorially depend on req or rready (nor on reqpar or rreadypar).

**R-22**:
(COMB_GNT == False) gnt (and gntpar) shall not combinatorially depend on OBI link inputs (default COMB_GNT = false).

**R-23**:
(COMB_GNT == True) gnt (and gntpar) is allowed to combinatorially depend on OBI link inputs.

> Requirement R-21: would have been quite restrictive if it would apply to gnt/gntpar as well. For OBI implementations with relaxed frequency requirements or for OBI links which are internal to a module, the requirements on gnt/gntpar generation can sometimes be relaxed. An OBI link in which the gnt/gntpar output is allowed to combinatorially depend on OBI link inputs is called a combinatorial gnt OBI link. Such an OBI link (i.e. with COMB_GNT = True) might limit achievable performance and is therefore discouraged; functional behavior is however not compromised.

Above constraints apply to single OBI links. If a module contains multiple OBI links additional requirements exist between these links.

**R-24**:
OBI link outputs of any manager interface shall not combinatorially depend on OBI link inputs of any other manager interface.

> For example, a module’s manager port 0 req output shall not depend on that module’s manager port 1 gnt input.

**R-25**:
OBI link outputs of any subordinate interface shall not combinatorially depend on OBI link inputs of any other subordinate interface.

> For example, a module’s subordinate port 0 rvalid output shall not depend on that module’s subordinate port 1 rready input.

Above constraints are all timing related. The following requirements relate to deadlock prevention.

**R-26**:
A transaction’s req shall not depend on the gnt (or gntpar) for that transaction.

> Note that the above requirement is wider than only disallowing combinatorial paths. The reverse dependency is allowed (i.e. gnt is allowed do depend on req (as long as it does not introduce a combinatorial path)).

**R-27**:
A transaction’s rvalid shall not depend on the rready (or rreadypar) for that transaction.

> Note that the above requirement is wider than only disallowing combinatorial paths. The reverse dependency is allowed (i.e. rready is allowed do depend on rvalid (as long as it does not introduce a combinatorial path)).

### 3.6 Timing

OBI signals will have specific timing budgets allocated for manager, subordinate, and interconnect modules.
These budgets are considered vendor specific (and are not part of this public specification).

### 3.7 Tie offs

Some modules do not use all the OBI signals shown in Table 1 (e.g. the instruction OBI interface of RI5CY).
In case such incomplete OBI interfaces need to be converted to a complete OBI interface, the following applies.

**R-28**:
Incompletely connected OBI interfaces shall be tied off as shown in Table 1 unless specified otherwise.

> No default tie offs are defined for the reqpar, gntpar, rvalidpar, rreadypar, achk, rchk signals (as they are based on other dynamically changing signals).

## References

[^RISC-V-UNPRIV]: RISC-V Instruction Set Manual, Volume I: User-Level ISA, Document Version 20191213 (December 13, 2019) [riscv-spec-20191213](https://github.com/riscv/riscv-isa-manual/releases/download/Ratified-IMAFDQC/riscv-spec-20191213.pdf)

[^RISC-V-PRIV]: RISC-V Instruction Set Manual, Volume II: Privileged Architecture, document version 20190608-BaseRatified (June 8, 2019). [riscv-privileged-20190608](https://github.com/riscv/riscv-isa-manual/releases/download/RatifiedIMFDQC-and-Priv-v1.11/riscv-privileged-20190608.pdf)
