# Exploring 5 MHz (branch explore/5mhz)

**Status:** EXPLORATION (2026-12-11; Ken: "since nothing is ordered lets explore the 5mhz in a branch
and see if it passess all test"). Nothing here is built or ordered. Ken allowed an SRAM control store
of about 11 chips ("Yes, allow it"); whether 5 MHz may replace the 4 MHz jumper setting is still open.

## Milestone 0: the machine timed at 5 MHz as it stands

`generators/p32timing_config.py` has a run "the machine at 5 MHz" (a 40 MHz oscillator, 25 ns a
phase), both corners, the same cards, exceptions and modes as the 3 MHz run.

| Corner | Endpoints | Failing | Fastest clock every path allows |
|---|---|---|---|
| worst case | 2847 | 920 | 40.4 ns a phase: 3.09 MHz |
| typical | 2847 | 56 | 26.8 ns a phase: 4.66 MHz |

The 3 MHz (both corners), 4 MHz (typical), disk DMA and debug-card runs are unchanged and pass.

What fails at worst case, by the structure of the paths (a path can be in more than one class):

| Path | Endpoints | Worst slack | To cure it |
|---|---|---|---|
| The bus round trip: a card's address decode (74HCT85 / 74HCT688), `-ACK`, GAL FAULT, then the ASID, MAR and MDR enables | 158 | −123.5 ns (mmu ASID 74HCT377 `-E`) | the bus error decided a cycle later |
| Translation inside the bus cycle: the TLB's SRAM, the physical-address mux (74HCT157), the backplane, the card's decoder | most of the 626 paths through an SRAM | −120.1 ns (MAR 74F161) | translation in the cycle that loads MAR |
| A fetch: TLB, the memory card's flash (70 ns), 74ACT245, the load steering, the opcode mux, the control-store flash (55 ns), the pipeline register | 56 (the same 56 fail at typical delays) | −107.6 ns | translation earlier; the control store in SRAM |
| The PC's carry: seven 74HCT161s in a ripple chain, 40 ns each (PC and the shadow PC) | 38 | −109.0 ns | 74F161s, or a carry lookahead (not in the first plan) |
| The register file's write data and the debug card's sample latches, through the card decoders | 106 and 184 | −92.0 and −48.4 ns | with the bus round trip and translation |
| The address adder (74F283) into TLBHI, internal cycle | 52 | −49.7 ns | to look at again once translation moves |
| Memory writes into the RAM (AS6C4008); the register file's address | 256 and 40 | −8.1 and −3.6 ns | small: faster buffers or a later edge |

The changes planned, by card: the decode table latched with IR (CPU card); the bus error decided a
cycle later (CPU card, microcode); translation in the MAR-load cycle (MMU / data card, microcode); the
control store in SRAM loaded from the flash at reset (CPU card); the ALU's division held a clock or
made faster (sequencer or FPGA); a 40 MHz oscillator with the I/O card's timer dividing by 5 (CPU
and I/O cards' GALs); and now the PC counters in 74F. The debug card is checked by its own run; the
front panel (design/front-panel) is noted, not changed.

## Milestone 1: the decode tables (2026-12-14): no change needed

The plan carried "the decode table latched with IR" over from `docs/speed.md` §1, which was written
before every path was timed (D157). Measured now, at 5 MHz worst case, **no failing path starts at the
IR**: of the 920 failing endpoints, 822 are launched by the pipeline register (`cpu/U14`, the `MEM`
field), 40 by the register-write address latch (`cpu/U48`), 6 by the PC and shadow-PC counters, and
the rest by the clocks. The IR (4 × 74ABT377) launches none, so neither decode table (`decop`,
`deccr`, SST39SF010A) is on the worst path to any endpoint.

The two kinds of path through the tables, and why they fit:

- **A load's or a store's size and sign** (`SIZE0`, `SIZE1`, `SIGNED`) reach the byte enables and the
  bus. They already have two cycles: the microcode starts no load, store or swap in the step after a
  fetch, which `p32timing_config.py`'s `_no_access_after_fetch` checks at every run. Latching the
  table with the IR would give them nothing more.
- **The decode trap** in step 1, taken by hand from `p32delays.py` because a worse path to the
  pipeline register hides it in the failing list: CCLK, the IR 7.3 ns, the opcode table 55 ns,
  GAL DECODE 10 ns (`DECTRAP`), GAL EVENTS 10 ns, GAL NEXT 10 ns, the control store 55 ns, the pipeline
  register's set-up 2.5 ns: **about 150 ns of the 200 ns cycle**, about 50 ns in hand. With the control store
  in SRAM (milestone 4) the store's 55 ns becomes 15 ns. Once the paths in front of it are cured, the
  analysis will show this path itself, and that will replace the estimate.

So milestone 1 costs no chip. The work starts with milestone 2, the bus error a cycle later,
which takes the round trip (158 endpoints, -123.5 ns) out of the microaddress.

## Milestone 2: the bus error a cycle later (2026-12-14): designed, and it needs milestone 3 first

**What fails today.** In the cycle of an access, `-ACK` goes to GAL FAULT2 (`FAULT`, a missing
`-ACK` being a BUSERROR), then GAL EVENTS (`ABORT_N`), and `ABORT_N` cancels every write of that cycle:
PC, MAR, MDR, IR, the control registers, the TLB, BADADDR, the cause latch and the next
microaddress (microarch.md §5, D10). 172 failing endpoints at worst case have `-ACK` on their path.
Grouped by what comes after `FAULT`: PCINC 17, the disk card's DMA counters 12, MARINC 9, the
control-register write 8, the shadow PC 8, the PC's load 8, MARPC 8, the MDR 16, the IR 4, the
rest one or two each.

**Why a cycle later is not enough on its own.** `-ACK` itself arrives late. Measured from the
pipeline register's edge at worst case:

| From | `-ACK` arrives | Its path |
|---|---|---|
| the disk card | 205.5 ns | MEM → the MMU's address mux (74HCT157, 40 ns) → 74ACT541 → the card's 74HCT541 (29) → 74HCT85 (50) → two GALs → 74HC05 (33) |
| the I/O card (an acknowledge) | 191.6 ns | MEM → the TLB's SRAM and 74F521 compare → GALs LOCKG, FAULTB, STROBE → `-IACK` → the card's 74HCT541 and GAL |

The cycle is 200 ns, so `-ACK` cannot even be clocked into a register in the same cycle. Milestone
3 (the TLB looked up as MAR loads, so the bus cycle starts with its physical address) takes the
address mux and the TLB out of the front of this path: about 40 to 60 ns, which puts `-ACK` near
145 to 165 ns. That leaves room to clock it, but nothing after it. **So milestone 3 goes first;**
then a bus error can be decided one cycle later.

**The design, keeping D10 exact** (a faulting instruction has no effect). What a bus cycle's
microword commits besides the access, from the microcode (every bus word, `p32ucode`):

| Bus words | Also commit | With the decision a cycle later |
|---|---|---|
| FETCH (4) | IR, PC += 4; one pair also MAR += 4 and a register | trap entry already takes EPC ← PC − 4 after a fetch; IR and MAR are overwritten by trap entry (MAR ← VBR) |
| LOAD, LOADW, IACK (36) | a register (the late write, done in the next cycle's phases 0-2), or the MAR (RET's LOADW); 20 also MAR ← PC | the late write is cancelled by the fault flag, early in the next cycle; the MAR is scratch |
| STORE, STOREW (24) | nothing but the ALU's latches (scratch); 12 also MAR ← PC | a store with no `-ACK` wrote nothing |

So the faulting cycle may commit as it does now, if:

1. a **fault flag** clocks "a bus cycle and no `-ACK`" at the commit edge (a GAL output register);
2. the flag **aborts the next cycle** through today's `ABORT_N`, now from a register: its loads, its
   bus strobe and its microaddress (to trap entry, the cause BUSERROR);
3. the flag **cancels the late register write** (the register file is written in phases 0-2 of the
   next cycle, from the latch `cpu/U48`), so a load's register is never changed;
4. **BADADDR** keeps the faulting address. Today it loads in the faulting cycle on `FAULT`; it would load on every
   bus cycle into a holding latch and copy across on the flag, or MAR's value at the commit would be kept.
   That is to settle with milestone 3, where the physical address register exists anyway.

What has to change: GAL FAULT2 (the flag), GAL EVENTS (abort from the flag), the late-write enable,
BADADDR's loading, the microcode's trap entry (none expected: EPC is already PC − 4 after a fetch;
to be checked on every path by `p32ucode`'s rules), `p32uemu`'s model of the abort, and the timing
analysis (the `-ACK` paths then end at the flag). No ISA change, no new card, no bus or
connector change. The kernel's probe (`trap.c`, `epc += 4` on a probing bus error) relies on EPC
being the faulting load's, which this keeps.

### Built (2026-12-15; Ken: "Yes, build step 2")

As designed above, with option B (milestone 3's TLB entry register) already in, and no new
parts or pins:

- **MMU / data card.** GAL FAULT2 is clocked on CCLK. Its register FC2 holds "a bus cycle, not the
  acknowledge cycle, and no `-ACK`"; FC2 is BUSERROR's cause bit (no fault found before the bus
  has bit 2: `check_faults` checks it) and `FAULT` in the cycle after. FC0, FC1, FC3 pass C0, C1, C3.
  STALL has no translation wait while FC2 (the cycle aborts). BADADDR loads at every bus cycle
  (the physical address) and every fault before the bus (MAR): `BADLDN`, its mux selected by
  BUSCYC; BEF and the FAULT inverter are gone. GAL FAULTB decides nothing while FC2.
- **CPU card.** Two spare 74ACT32 gates: `RFWE_N = -WSTB | WEL_N | FC2` cancels the faulting load's
  late register write, and COND's FIRSTN is `FIRST_N | FC2`, so a bus error is never "a fault in
  the fetch" (EPC = PC − 4, the access that faulted; COND had no free pin for FC2 itself). GAL
  EVENTS takes FC2: the fault cause wins over a decode trap, since the aborted cycle may be the
  step after a fetch that had no `-ACK`.
- **The microcode.** LI32 takes a 4th step: its immediate's load (a bus cycle that may fault) no
  longer steps the PC in the same word, so a bus error there leaves the PC at the LI32. Cost:
  +0.53% cycles (boot 20,374,336 → 20,482,672; session 15 49,733,857 → 49,998,985).
- **The emulators and benches.** `p32uemu` commits the faulting cycle without its register write
  and aborts the next; `sim_cpu` and `sim_sys` do the same, and skip the aborted fetch's trace
  line and count (the reference `p32emu` has none). Found on the way: since bb514be the CPU-card
  bench's MMU model (`p32busmodel.c`, which includes `p32uemu.c`) never drove the TLB entry
  register's edge, so `trap_test` ran away there; the edge is now one function both use, and the
  bench holds STALL for the translation wait.

Checked: all 38 test programs give `p32emu`'s state trace on `p32uemu`; at gate level (both cards)
`vm_test`, `isa_test`, `irq_test`, `trap_test` and `bus_test` are identical, cycles too; the CPU
card alone (`sim_cpu`): `hello`, `isa_test`, `d59_test`, `trap_test`, `irq_test` identical, cycles as
`p32uemu`; session 15 as recorded.

Timed (5 MHz worst case; 3 and 4 MHz: 0; 5 MHz typical: 56, as before):

| | failing | through `-ACK` |
|---|---|---|
| option B, before milestone 2 | 904 | 217, by `-ACK` → FAULT → the abort |
| milestone 2 | 731 | 12 + 1, none through FAULT |

No failing path goes through `FAULT` any more. What `-ACK` still reaches: the disk card's DMA
counters (12, −2.5 ns: their enable sees the card's own `-ACK` in an acknowledge cycle) and the
debug card's sample latch (1, with `-WAIT`). What is left at 5 MHz is milestone 3's and later:
the translation wait's paths (TW, 160 + 39) and the rest (519: the register file's write data,
the control store and decode flash, the adders).

## The PC counters in 74F (2026-12-14; Ken: "Yes, design them")

`card_cpu.py` (the PC, 8 chips) and `card_mmu.py` (the shadow PC, 8 chips) now use the 74F161, as the
MAR already did. Pin for pin with the 74HCT161, so no re-route. Timed again: 5 MHz worst case has **906
failing** (from 920); typical is unchanged (56). **No failing path runs through a counter's carry (RCO) any
more**: the carry chain (38 endpoints, -109 ns) is gone. What still fails at the counters comes from
elsewhere: their `-LOAD` and `ENP` through the abort (`-ACK`, `FAULT`, `ABORT_N`: milestone 2, -78 and
-68 ns), and the PC's data inputs from the address adder's 74F283 carry chain in an internal cycle
(-17.2 ns: the adder class). Supply: the 74F161 is about 37 mA typical, 55 mA maximum (`p32power.py`),
against well under 1 mA for the 74HCT161, so about +0.6 A typical, +0.9 A maximum for 16 chips.

## Milestone 3: translation in the MAR-load cycle (2026-12-14): measured; a choice for Ken

**The idea.** A physical-address register on the MMU / data card (the PFN, 20 bits, and the entry's
V, W, X and match) is loaded as MAR loads, so a bus cycle starts with its physical address and its
TLB fault already known: the TLB SRAM, the tag compare and the PA mux leave the front of every bus
cycle, and `-ACK` comes back about 40-60 ns sooner (milestone 2's condition).

**When it can translate in time.** When MAR takes the PC (`MARPC`, the next fetch), the TLB is looked up
from the shadow PC, which is a register: early, no time lost. When MAR counts within its page
(`MARINC`), the frame is unchanged. But when MAR takes **R** (a load's or a store's address from the
adder, a jump's target, RET's stack word), R comes late in the cycle (the adder's path already fails
by itself at 5 MHz), and there is no time for the TLB after it. Those accesses wait one cycle for
their translation, unless a cycle without the bus came between (it translates the MAR it began with).

**Measured** with `p32uemu -T` (new, explore/5mhz: the waits counted and added; the boot, root
logged in, halt, on a4b34b9's software and microcode):

| | Cycles | Cycles an instruction | MIPS at 5 MHz |
|---|---|---|---|
| as now (no waits) | 20,368,341 | 3.17 | 1.58 |
| translation in the MAR-load cycle, an R-loaded access waits a cycle | 24,122,967 (+18.4%) | 3.75 | 1.33 |
| the same, and a translation guessed from the base register's page (below) | about 20.9 M (+3.2%) | about 3.27 | about 1.53 |
| for comparison: 4 MHz (the jumper, typical delays only) | 20,368,341 | 3.17 | 1.26 |
| for comparison: 3 MHz (worst case, as built) | 20,368,341 | 3.17 | 0.95 |

Of the 3,754,626 waits, 3,732,554 follow a MAR loaded from R and 14,309 a jump outside the PC's page;
page crossings, mode changes and control-register writes are 7,763 together. Loads and stores already
take the cycle after the fetch for their address (`LW`: fetch, address, access), so there is no idle
step in the microcode to hide the wait in.

**The guess from the base.** 3,098,918 of the waits (83%) are accesses in the same page as their base
register (or, for a jump, as the PC). If the TLB were indexed in the address cycle by the base's page
bits (17:12, from the register file, early) rather than the sum's, its entry would be right for those,
and checked against MAR's tag at the start of the access cycle (registered values: about 35 ns); a
miss waits a cycle and translates MAR. That needs the base's six index bits on the MMU / data card:
**J3 has exactly six spare pins** (C25-C30, `bus.md`), so it would use all of them. That is a
connector-assignment change, and it needs the backplane's J3 to carry those pins between slots 1 and 2
(to check: the backplane is uploaded and held).

**Parts, roughly** (to be counted in the design): option A, the PFN and flags register (3-4 ×
74ABT377), the TLB index from the shadow PC or MAR (the two 74ACT157s become 74ACT153s, or two more
chips), the tag compare's VPN from the shadow PC or MAR (5 × 74ACT157) and GAL changes: about 8-10
chips. Option B, with the guess: the TLB entry registered whole (about 7 chips in place of the 3-4),
the index from J3, the compare after the register: about 12-14 chips, and the six J3 pins.

### Measured again, supervisor accesses untranslated; Ken's choice (2026-12-14)

The first figures above made every access wait; but in supervisor mode the MMU / data card puts MAR
itself on the bus (no translation, `pre_fault`), so only user-mode accesses can wait. `-T` corrected,
on a4b34b9's software (the sessions as recorded, on p32uemu):

| Run | Cycles as now | Option A: R-loaded user accesses wait | Option B: and the guess from the base |
|---|---|---|---|
| the boot to halt | 20,368,341 | +1.9% | +0.1% |
| session 15 (MicroPython) | 49,614,095 | +2.9% | +0.3% |
| session 12 | 1,022,342,539 | +13.9% | +1.1% |
| session 7 | 4,311,570,961 | +15.9% | +1.3% |

In user programs that compute (sessions 7 and 12) A costs 14-16% and B about 1%. **Ken, 2026-12-14:
"Option B, and yes, use the J3 spares."** So milestone 3 is option B, with the base's six TLB-index
bits on J3's spare pins C25-C30 (they join slots 0, 1 and 2 already, D99; no backplane change).

## Every GAL the -7 grade (2026-12-14)

Ken: "use the -7 GALs in the 5 MHz design". The parts check that day found
the ATF22V10C-10PU out of stock at Digi-Key (34 weeks) and the
ATF22V10C-7PX in stock (185, $2.99). The -7PX has the same DIP-24 package
and pinout; tPD is 7.5 ns (10), tCO 5.5 (6.5), tSU 3.5 (4.5), and the same
supply current (about 85 mA each). So every GAL on every card is now the
-7PX, not just CKSEL. Timing at 5 MHz, worst case: 863 failing endpoints
(906 with the -10s), the worst -111 ns; the typical corner is still 56. At
3 and 4 MHz nothing fails. Hold times are no worse checked than before:
neither grade's datasheet gives a minimum delay.

## Option B timed (2026-12-14)

With the base on J3, the TLB entry register and GAL XLAT in (98f9a38), and
one new exception (a TLB write's index is TLBHI's alone: in the TLBWP cycle
XLAT selects it whatever its other inputs do, so nothing else reaches the
TLB's address while -WE is low):

| | 3 MHz | 4 MHz | 5 MHz worst case | 5 MHz typical |
|---|---|---|---|---|
| before option B (-7 GALs) | 0 | 0 | 863 | 56 |
| option B | 0 | 0 | 906 | 56 |

- **Gone (16):** the disk card's read latches, whose worst path was the
  TLB looked up within the cycle (ISFETCH → the TLB → the physical
  address → the disk card's decode). The physical address now comes from
  the entry register, loaded a cycle earlier: that is what option B is for.
- **New (59):** the entry register's inputs (U132-U138), worst -80.5 ns,
  every one of them through the abort: a late -ACK → FAULT → ABORT_N →
  MARPC (gated by the abort on the CPU card) → XLAT's select → the index →
  the TLB → the register. If the index moved that late at the edge, the
  register could take a mixture of two entries, so these are real, not
  false paths. They are the abort class, like most of the 863: milestone 2
  (the bus error a cycle later) takes -ACK out of the abort, and these go
  with it. Nothing else into the register fails; what margin it has
  without the abort shows only once the abort is fixed.
