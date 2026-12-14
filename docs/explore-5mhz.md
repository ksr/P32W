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
