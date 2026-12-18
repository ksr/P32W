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

## Milestone 4: the control store in SRAM (2026-12-15; Ken: "Yes, start step 4", then "Yes, build it")

**What it is.** The microword is read from seven CY7C199 (32K × 8, 15 ns) in place of the seven
SST39SF010A (55 ns). The flash stays on the card, programmed as before; it is now the image the loader
copies into the SRAMs at every reset. The decode tables stay in flash: no decode path fails at 5 MHz
(milestone 1).

**Parts added (CPU card, `generators/card_cpu.py`, U197-U210; no part number before them moved):**

| Part | Count | What |
|---|---|---|
| CY7C199 | 7 | the control store (U197-U203); `-OE` = LOADING, `-WE` = `-SWE`, I/O on the microword lines UW |
| 74HCT161 | 4 | the loader's count, 14 bits and DONE (U204-U207); clock LDCLK, clear `LDCLR_N` |
| GAL LOADER | 1 | the count's clock and clear, `-SWE`, LOADING, BUSY (U208), on the oscillator |
| 74ACT157 | 2 | the store's address bits NCOND, NSTEP0-3, NUSEQ: the sequencer's, or the count while LOADING (U209-U210) |

196 → 210 ICs, 35 → 36 GALs. No part type changed: the scope had the opcode mux's four 74F153 becoming
74F253, but a 74HCT161's outputs cannot be turned off, so the count reaches NOP0-7 through the 74F153's
fourth input instead (it was tied to GND), and NEXT selects it in reset (OPS = 3). Nothing on the bus,
J3 or the backplane. Changed GALs: CLKGEN (no CCLK while LOADING), PANEL (RESET held while the loader is
BUSY), NEXT (OPS = 3 in reset).

**At reset.** A reset's source (the RESET button, or PWROK low: power-on, the supervisor, the debug
card's MRES) clears the count and sets BUSY, which holds RESET. Once it has gone, LOADING rises at phase
4: the flash (addressed by the count, bit for bit as the SRAMs are) drives UW, `-SWE` writes the SRAMs in
phases 6-7, the count steps at phase 1. Each loader signal changes at one phase only (LOADING and the
count's clear at 4, the count at 1, `-SWE` at 6 and 0), at least three phases from the edges that take
it, and the count's carry chain starts from VCC. CCLK does not rise while LOADING, so the pipeline register keeps
the word it had; at a RESET press, the reset word read before the load began. At 16384 (DONE) the count
stops, LOADING falls, and the machine stays in reset four more microcycles with the store read (its low
8 bits 0: the reset sequence's address, ISEQ RESET = 0), so the pipeline register takes the reset word
from the SRAMs; then BUSY falls. 16388 microcycles: **3.3 ms at 5 MHz**. `-SWE` and BUSY come up high
from the GAL's power-up reset, so a power-up always loads, and writes nothing before its first edge.

At power-on the SRAMs hold nothing yet: while PWROK is low the pipeline register takes whatever they
give, as it took the flash's reset word before. Every card is held in -RES meanwhile.

**Checked (gate level, `generators/sim_cpu.py`, `sim_sys.py`):** with the store preloaded (the SRAMs
given the flash's bytes, the count jumped to DONE: `card_cpu.preload_store`), hello, isa_test, d59_test,
trap_test and irq_test on the CPU card alone are identical to p32uemu, cycles too. `sim_cpu.py --load`
runs the loader itself: 16384 words in 16388 microcycles, every SRAM byte as the flash has it, then hello
as before (a test in `run_tests.sh`). The debug card's MRES and power-cycle tests allow the loader's few
microcycles of reset (`card_cpu.RESET_TICKS`); its firmware needed no change (a comment).

**Timed (`generators/p32timing.py`, `docs/timing.md`).** The runs now hold GAL LOADER idle while the
machine runs (no reset, DONE), and a new run times the load itself: "the control store's loader at 5
MHz", the CPU card alone, CCLK stopped, the count stepping. Two changes to the tool for it: a phase
generator may take inputs from another's known nets (LOADER's phase is CLKGEN's P0-P2), and a run may give
one a register state to start from (`_init`). One exception: the store's SRAMs are written only from the
count and the flash, never from the sequencer's address sources (a false path, `p32timing_config.py`).

| Run | Before milestone 4 | After |
|---|---|---|
| 3 MHz, worst case | 0 failing, oscillator 39.7 ns | 0 failing, 38.7 ns |
| 3 MHz and 4 MHz, typical | 0 failing, 26.0 ns | 0 failing, 22.4 ns |
| **5 MHz, typical** | 56 failing, 25.7 ns: 4.86 MHz | **0 failing, 22.4 ns: 5.58 MHz** |
| 5 MHz, worst case | 731 failing, 38.8 ns | 731 failing, 38.8 ns (the MAR path, milestone 3) |
| the loader at 5 MHz | | 0 failing: worst case 19.3 ns, typical 11.3 ns |

The fetch into the pipeline register at 5 MHz worst case: **302 ns before, 262.5 ns now**, against 200
(56.5 ns short), as the scope said (about 65). The SRAM's 15 ns for the flash's 55 takes 40 ns off; what
is left is the boot ROM's 70 ns (the memory card's flash; a RAM fetch is 15 ns less) and the TLB match
chain in front of BUSCYC (the ASID compare, LOCKG, XLAT's TW, FAULTB). The report lists those endpoints
under "cpu 74ACT574" with the register file's write data, the same part.

**Power (`docs/power-budget.md`).** The CPU card 4.74 → 5.40 A typical, 8.23 → 9.48 A at most; the
machine with four memory cards 17.0 → 17.7 A typical, **30.6 → 31.9 A at most** (D78: "30 A at least";
40 A is still the recommendation). The scope said 31.6: the budget counts the flash as reading, not in
standby, 0.2-0.3 A more than it draws.


## Milestone 5: what is left at worst case (2026-12-16; Ken: "start milestone 5", then "build 1 and 3 first")

**Scoped.** After milestone 4, 731 endpoints failed at 5 MHz worst case. By the worst path into each:
the interrupt acknowledge and other device reads (516), a memory card's reads, the fetch (88), the
address adder (68), the rest (59: the cause latch, the PC). The causes, as numbered to Ken: 1, the TLB
match in front of every bus strobe; 2, device registers read in one clock through 74HCT buffers; 3, the
address adder; 4, the fetch; 5, the cause latch (74HCT148, 74HCT153); 6, the PC's top bits. A wait on the
interrupt acknowledge alone was tried (a scratch exception): 731 → 718, so not enough by itself.

**Built: 1 and 3.**

- **1, the match.** It cannot be registered ahead of the edge as the scope hoped: MAR, one side of the
  74F521s, is loaded at that edge, from R when it is a load's or store's address, and R is late. So
  the chain is made shorter instead. The ASID register (U82) is a 74ABT377 (it was a 74HCT377: 48 ns
  clock to output, the comparators' latest input). GAL FAULTB makes BUSCYC from LOCKG's MATCH itself
  (with ERVALID, ERHALF and TWQ: XLAT's XMATCH and TW again), not from XLAT's pins: one GAL after the
  comparators, not three. Its causes, PRE and TLBF still use XLAT's XMATCH (they are taken at the
  commit); the GAL does not fit both from the raw inputs.
- **3, the address adder.** The 74F283 has no carry generate and propagate for a lookahead (74F182,
  obsolete at onsemi; its partner the 74F381 has no clear stock), so bits 16-31 are a carry-select:
  U109-U112 add them with no carry in, four more 74F283s (U211-U214) with one, and four 74F257s
  (U115, U116 in the two 74ACT541s' places, U215, U216) put the one AGC4 (the carry out of bit 15)
  chooses onto R. The MDR's input muxes (CPU card) and TLBHI's (MMU card) are 74ACT157s, not 74HCT157s.

The CPU card 210 → 216 ICs; the MMU card 139, unchanged (two part types). Gate level: the CPU card's
five programs, CPU + MMU (isa, vm, irq), with a memory card (vm), the bus lock's three cases, all as
p32uemu.

**Timed.**

| Run | After milestone 4 | After 1 and 3 |
|---|---|---|
| 3 MHz, worst case | 0 failing, 38.7 ns | 0 failing, 36.5 ns |
| 3 and 4 MHz, typical | 0, 22.4 ns | 0, 21.4 ns |
| 5 MHz, typical | 0, 22.4 ns: 5.58 MHz | 0, 21.4 ns: 5.84 MHz |
| **5 MHz, worst case** | 731 failing, 38.8 ns | **622 failing, 36.5 ns** |

Gone: the MDR (24) and TLBHI (28) endpoints, the adder's, and the match chain from the front of every
read path. But the fetch is still 262.5 ns: as slow a path ran beside the match all along, through the
physical-address mux's select, which the interrupt acknowledge drives (MEM → the two 74ACT08s →
IACKSEL → **74HCT157 select (U55 and its fellows), 40 ns** → the backplane → the memory card's **74HCT541, 29 ns** → the
flash, 70). The next steps, for Ken (part types, not yet built): the address mux in 74ACT157 (about
−27 ns on every read and write path) and the memory card's address receivers in 74ACT541 (−21.5): the
fetch then about 214 ns from the boot flash and about 199 from the RAM, against 200; MAR's own input
mux (U3 and its fellows, 74HCT157) in 74ACT157 (−26 on the stack read and every MAR load from R).

**Power.** The machine with four memory cards, at most 31.9 → 32.3 A (typical 17.7 → 18.0).

**Built: the two faster parts** (Ken, 2026-12-16, through the PM: "Yes, build both"). The MMU / data
card's physical-address muxes (the five for PA12-31 and U55, A4:A2 in the acknowledge cycle) are
74ACT157s, and the memory card's three address buffers 74ACT541s; MAR's input mux is left as it is (not
asked). No chip counts change. Gate level: CPU + MMU (isa, vm, irq), with a memory card, the bus lock,
all as p32uemu.

| Run | After 1 and 3 | With the two faster parts |
|---|---|---|
| 3 MHz, worst case | 0 failing, 36.5 ns | 0 failing, 33.1 ns |
| 3 and 4 MHz, typical; 5 MHz, typical | 0, 21.4 ns: 5.84 MHz | 0, 18.7 ns: 6.68 MHz |
| **5 MHz, worst case** | 622 failing, 36.5 ns | **259 failing, 33.1 ns** |

The fetch into the pipeline register is 214.2 ns from the boot flash (8.2 short, as estimated); the IR
now passes (13.8 ns to spare). What is left at worst case: the device reads through the cards'
74HCT buffers and decoders (item 2: MAR's stack-read path as timed through the disk card's vector, the
register file's write data, the debug card's sample latch, IMASK, MMUCTL, the disk card's DMA word),
the cause latch (item 5), the register file's address (40), the real-time clock's write (8).

**Power.** At most 32.3 → 32.4 A with four memory cards (typical 18.0).

**The boot ROM's wait state** (Ken, 2026-12-16, through the PM, asked to compare it with a two-speed
clock: "The wait state"). Compared on paper first. A two-speed clock (slow from reset, a bit set by
software for 5 MHz) needs a glitch-free switch between two unrelated oscillators (flip-flops and gates,
or two GALs: a 22V10 has one clock pin), a speed bit, and the I/O card's timer prescaler following it;
software must set it and never read the flash at 5 MHz (the monitor stays in the flash, and a booted
program may RET to it); and the switch itself can be neither simulated nor timed (one root clock). A
wait state needs no part, no software, and is tested like the others. Built:

- **GAL MWE** (memory card) is a register on CLK as well: W1 marks a ROM read's second clock, WAIT is
  high through the first, to `-WAIT` through the 7406's spare gate (as the I/O card's byte devices,
  D72). The flash's data has a whole clock more; nothing else on the card waits.
- **p32uemu -C** counts the wait on each ROM read; `sim_sys` counts the memory card's waits; the test
  of the CPU, MMU and memory cards (vm_test) compares with `p32uemu -C`: 4796 cycles, both (3683 with
  no wait: every fetch of a program in the ROM window waits).
- **Timed** with a multicycle exception through the flash (`p32timing_config.py`); `-WAIT` itself, from
  the ROM's select, is timed as it is, and meets the first clock.

| Run | With the two faster parts | With the ROM's wait |
|---|---|---|
| 3 and 4 MHz; 5 MHz, typical | 0 failing | 0 failing; 5 MHz typical 18.3 ns, 6.83 MHz |
| **5 MHz, worst case** | 259 failing, 33.1 ns | **203 failing, 33.1 ns** |
| the fetch into the pipeline register | 214.2 ns (from the boot flash) | **204.5 ns, from the RAM: passes, 1.5 ns to spare** |
| the IR | passes, 13.8 ns to spare | passes, 23.5 |

**The fetch passes at worst case.** Its worst path is now a fetch from the RAM: MAR → the 74F521s →
LOCKG → FAULTB's BUSCYC → STROBE's `-MRD` → the memory card's select → the AS6C4008's 55 ns → the
74ACT245 → the steering → the opcode mux → the control store's SRAM. 1.5 ns is little: a slower RAM
grade or another gate on that path takes it away.

What is left at 5 MHz worst case (203): the device reads (item 2: through the cards' 74HCT buffers and
decoders, the register file's write data, the debug card's sample latch, IMASK, MMUCTL, the disk card's
DMA word; MAR's stack-read path as timed through the disk card's vector), the cause latch (item 5), the
register file's address (40), the real-time clock's write (8). Power unchanged (32.4 A at most).

## Track delays and a hold check (2026-12-16; Ken: "Yes, add both")

`p32timing.py` takes two new options; without them it times exactly as before (5 MHz worst case: 203
failing, checked).

- `--tracks DIR`: each pin's own delay from the tracks that bring its net to it, from `board_tracks.py`'s
  files (`<card>-card-tracks.json` for each card, `backplane-tracks.json`), at 5.9 ps/mm outer and 7.0
  inner (D108). A net with one driver gets its track to each pin. A bus line gets the track from the
  path's own driver, over its connector, the backplane between the two slots, and the far card to the
  pin; the debug card, listening, is no driver. A clock pin's track delays its register's launch and its
  capture alike, so the skew between two registers on one clock shows. The backplane line's old 3 ns
  allowance is then dropped (its tracks are counted instead).
- `--hold`: a hold check, a "min" run of each analysis. The datasheets publish no minimum delays, so
  every delay is taken as `MIN_FRACTION` of its maximum (0.25; `--hold-fraction`), and each family's hold
  time as in `p32delays.HOLD_FAMILY` (HCT 3 ns, ACT / ABT / LVC 1.5, F 2, GALs and SRAMs 0). The earliest
  arrival at each register is checked against that clock's latest edge at or before the launch, plus its
  hold. The capture's clock, where its route leaves the launch's (another chip, not the same chip's
  other output), may be later by a factor (`--hold-late`): 1 for no spread between chips, up to 4 (every
  chip on one side at its fastest, on the other at its slowest). Captures on strobes that the bus logic
  makes (a GAL output from the bus clock, not a phase generator) are counted, not checked: which edge's
  data each takes is the design's, and needs a rule for each.

The track lengths used here are **estimates**: each card placed into a scratch directory by
`p32kicad_pcb.py` (the MMU card without its hand-made rows, which leave out a part the branch added; the
CPU card's placement overflows its card by 11 mm), and each net's pads joined by a spanning tree. Only
the backplane is routed. A routed card can be shorter (a router chains pins in order) or longer (detours).

Results, the machine at 5 MHz:

| | Failing (worst case) | Phase needed | RAM fetch into the pipeline register |
|---|---|---|---|
| Without tracks | 203 | 33.1 ns | arrives 204.5 ns, slack +1.5 |
| With tracks | 316 | 34.8 ns | arrives 243.3 ns, slack **-35.6** |

The fetch's 38.8 ns: CCLK reaches MAR's counter (MMU card, U15) 8.1 ns after CLKGEN but the pipeline
register (CPU card, U6) 0.8 ns after it, so 7.3 ns of skew; and 41.4 ns of tracks over its 15 steps, less
the 9 ns the three bus lines were allowed before. The longest steps: LR31 from the MMU card to the CPU
card's opcode mux, 1351 mm; -MRD to the memory card, 945 mm; BANK1_N to the SRAM, 710 mm; D31 to the MMU
card, 703 mm.

Hold, 5 MHz, 2861 endpoints, 56 on strobes not checked:

| Spread between chips (`--hold-late`) | Failing | Worst |
|---|---|---|
| none (1) | 148 | -8.0 ns |
| 2 | 447 | -19.4 ns |
| full (4) | 1469 | -55.0 ns |

With no spread, the failures:
- the debug card (52): its sample latches take bus lines, CLK itself among them, on the bus clock, as a
  logic analyser does; by design.
- the ALU's result latches (most of the CPU and MMU cards' 93: into the PC, the shadow PC, TLBLO, the
  ASID, the register copy's write data, the MDR, the IR): they are clocked by the FPGA's CKLO / CKHI,
  modelled as "at most 200 ns after ACLK", a figure from 3 MHz. At 5 MHz the cycle is 200 ns, so the
  latch closes at the commit edge itself. What it is at 5 MHz is the FPGA's divider's: its figure is
  needed before these mean anything.
- the bus grant: -BGNT5 from the arbiter (MMU card, U65) to the disk card's DMA GAL (U42), -5.2 ns: the
  grant crosses the backplane from a GAL on the bus clock to a GAL on a later copy of it.
- skew on a card, -0.1 to -1.9 ns: BADADDR from MAR (MMU card), the RTC's and the UART's chip selects.

Each fix here would be a board or a part change (placement, the FPGA's strobes at 5 MHz, the grant's
timing), so none is made: they are Ken's.

### The tool's rules (2026-12-16; Ken: "Yes, add the tool rules on explore/5mhz first")

Main's routed boards, timed with tracks (on a scratch copy of main, 00ce2c6), showed three findings; two
were the tool's, not the design's, and now have rules here first:

- **An acknowledge cycle writes no hardware control register** (`MACHINE_EXC`, a false path): the IACK
  microword writes CAUSE in the register file, so ASIDW_N and TLBHIW_N cannot move in it, whatever its
  -ACK does to ABORT. `p32ucode.check_word` now fails an IACK word whose RDST is CRHW, so the rule cannot
  go stale. (On main with routed tracks this path was -4.8 ns at 3 MHz worst case; without it the worst
  path into those enables has +8.7 ns.)
- **The hold check's own rules** (`HOLD_EXC`, used by `--hold` only, never by the setup check): MAR is held
  at the edge where BADADDR loads (a fault aborts, and ABORT_N gates MAR's load, count and MARPC); a byte
  device's strobes (the clock's AS, the UARTs' -WR: D72, D161) act within its access, at least half a
  clock before the bus moves.
- The clock's hold is its own address hold, tAHL 10 ns (it took the 3 ns default before).

With them, branch at 3 and 4 MHz, hold with tracks (no spread): 31 failing (was 43): the debug card's
sampling (by design), the bus grant to the disk card (-5.2 ns: a real race, a board fix proposed, Ken's),
the cause latch (-1.3 ns) and eight small ones on the MMU card (better than -1 ns). At 5 MHz 136, most of
them the ALU result latches' (the FPGA's CKLO / CKHI at 5 MHz, still to be known). Setup is unchanged
without tracks (203 failing at 5 MHz worst case).

### The bus grant through U2 (2026-12-16; Ken: "Yes, do the grant fix on the disk card", then "All three")

The race: -BGNT came from the backplane straight to DKENG (U42), whose registers sample it on BCLK, and
BCLK reaches U42 through U2 (a 74HCT541 bus buffer) while -BGNT did not. At the minimum corner the grant
could change before U42's clock edge had passed through U2, so a hold fault. The fix sends -BGNT through
U2's spare eighth channel (A7, grounded before, to Y7, unused before), so the grant and the clock it is
sampled on pass through the same chip: their delays track each other, part for part.

- `card_disk.py`: U2.A7 is -BGNT, U2.Y7 is the new net BBGNTN, and DKENG's BGNTN input is BBGNTN. No part
  is added or changed; the card is not ordered or built ("uploaded and held", D150).
- The routed board was reworked, not re-routed: the old -BGNT track (5 segments, 45.6 mm on In2) and U2.A7's
  ground were taken off, and Freerouting routed only the two new connections with every other wire and
  via fixed (8209 wires, 360 vias; 2 nets, 0 unrouted, 0 violations, 12 s). The new tracks: -BGNT J2.A17 to
  U2.A7 278.5 mm, BBGNTN U2.Y7 to U42 246.8 mm, 3 vias. Only three pads changed net (U2.9, U2.11, U42.7);
  every other track and via is as it was. DRC with schematic parity: 0 errors, 0 unconnected (the five
  LED footprint notes as before). pcb-check (scratch copy, its own zip): PASS but for the D150 hold and a
  bus-pin step that could not find its tool from the scratch folder; no J1-J3 pad changed.
- The schematic regenerated: KiCad ERC 0, KiCad's netlist the generator's (419 nets). The disk card's
  `p32.kicad_sym` had a stale LED pin numbering (A 1, K 2) that the other six cards' libraries had already
  lost; the boards all have K on pad 1 (D90), so it was schematic-only and the regeneration corrects it.
  The regenerated sheets also took the GALs' values from the -7 grade's part table; they were put back to
  the board's ATF22V10C-10 so the sheets and board agree, and the -7 values stay a question for every card.
  (Answered 2026-12-17: every board the -7PX; see "The -7 GALs on the boards" below.)

Timed on the branch, 3 MHz, hold with tracks (branch placement estimates for the other cards, the disk
card's routed tracks; "before" is the previous commit's netlist with the old routed board), slack in ns:

| hold fraction | spread 1 | spread 2 | spread 4 |
|---|---|---|---|
| before, 25 % | -4.36 | -16.30 | -40.18 |
| after, 25 % | **+5.90** | -6.04 | -29.92 |
| before, 100 % | -21.98 | -55.68 | -123.05 |
| after, 100 % | **+10.03** | -23.66 | -91.04 |

(After, 50 %, spread 1: +7.28. Before, 100 %, spread 4, from the same terms: not run.) The fix buys about
10 ns at 25 % and 32 ns at 100 %: before, the race grew with the delays (U2 on the clock side only); now it
shrinks (U2 on both sides).

What the spread multiplies here: the capture clock's steps after its route leaves the launch's. The
arbiter (mmu/U65) launches -BGNT on CLK; U42 takes it on BCLK, CLK through disk/U2; so the one step not
shared is disk/U2 itself (11.94 ns at 25 %, 33.69 at 100 %, its tracks in), taken late by (spread - 1) times
that. The grant now goes through the same package, at its minimum: one channel of a 74HCT541 at its fastest
and another of the same chip at 2 or 4 times that. The tool's rule that a step by the same chip is shared
looks at the two clock routes only, not at a data path through that chip; one package's channels share
die, supply and temperature, so spread 1 is the physical case for this path. A rule for it (a data path
through the chip of the capture clock's unshared step counts it as shared, to the lesser of the two
delays) is the tool's, and Ken's to say. Setup is unchanged: 3 MHz worst case with tracks, 0 failing. The
hold count at 3 and 4 MHz is 30 (was 31: the grant gone).

### A clock step the data pass through in the same chip (2026-12-17; Ken: "Yes, add the rule")

The hold check's spread (`--hold-late`) takes the capture clock late on each step of its route that the
launch's clock does not take. A step both routes take, or one made by the same chip, gets no spread. The
new rule: a step made by a chip **the data path passes through too** gets no spread either. One package's
channels share its die, supply and temperature, so its two channels cannot be 2 or 4 times apart.
`p32delays.HOLD_SHARE_BY_DATA` turns it off. The hold report names every endpoint whose worst path it was
used on ("no spread on a clock step the data pass through in the same chip"); `res.shared_chips` counts
every chip it was used for, over all paths.

Where it applies (branch, tracks, 25 %, spread 4, 5 MHz, over every path): five chips, each one package:
cpu/U2 the clock generator GAL (2768 paths: launched by one of its registered outputs, WPH, and taken on
another, -WSTB or a phase), disk/U2 the bus buffer (602: the grant, and the bus strobes beside BCLK), io/U23
the timer GAL (96), io/U2 (66) and video/U2 (2) the bus buffers. No FPGA, no path across two chips.

Hold, 3 MHz and 4 MHz alike, tracks, 25 %: failing without the rule / with it:

| spread | without | with | the grant |
|---|---|---|---|
| 1 | 30 | 30 | +5.90 (no change: at spread 1 there is no spread to drop) |
| 2 | 294 | 199 | -6.04 -> +5.90 |
| 4 | 1314 (4 MHz 1315) | 1005 | -29.92 -> +5.90 |

What turns from failing to passing: at spread 2, 93 CPU endpoints (76 with cpu/U2 on their worst path; 17
where the worst path is now another one, no step shared on it), one MMU endpoint (cpu/U2) and the grant.
At spread 4, 309 (310 at 4 MHz): 195 CPU (165 with cpu/U2 on the worst path, 30 another), 113 MMU (35 and
78), the grant, and at 4 MHz one debug endpoint. The rule never lowers a slack. The debug card's
sampling (23 + 4) and the I/O card's 32 paths through io/U23 still fail at spreads 2 and 4. The rule only
narrows them.

## The -7 GALs on the boards (2026-12-17)

Ken: "Use the -7 GALs on the boards". All 88 GALs on the seven cards (CPU 35, MMU 8, memory 3, I/O 16, disk
15, video 5, debug 6) are now ATF22V10C-7PX on the boards and in the sheets; the CPU card's CKSEL already
was. Only the parts' Value fields changed (the silkscreen's type line, one character longer): no footprint,
pad, track, via or zone moved. The I/O, disk, video and debug sheets were regenerated, the GAL values their
only change. The CPU, MMU and memory sheets were edited in place: regenerating them brings in the circuit
changes of milestones 4 and 5, which their boards (and their committed sheets) do not have yet, so their
sheets stay matched to their boards. Timing is unchanged: the netlist has given every GAL the -7 since
e13db33. `sim_video_timing.py` still models the video card's GALs with the -10's figures, slower than the
-7's at every maximum and the same at every minimum it uses.
