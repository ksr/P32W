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
