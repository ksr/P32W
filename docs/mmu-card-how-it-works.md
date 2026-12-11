# MMU/data card: how it works

The MMU/data card is the CPU's door to memory. Every time the CPU reads an instruction, loads a value or stores one,
this card does the work. It holds the address, and translates it from the one the program uses into the address of a
real memory location. It checks that the program is allowed to make the access. It runs the cycle on the bus. For a
read, it moves the byte or halfword that came back to the bottom of the 32-bit value before handing it to the CPU. It
also decides which card may use the bus when another card asks for it. The name says both jobs: the **MMU** (memory
management unit) translates and checks; the **data** part is the path that every byte to and from memory takes, since
the CPU card has no wires of its own to the bus's address and data lines.

This page explains the card with pictures, for a reader who knows 74-series logic but has never seen the P32W. For every
signal, see [the MMU/data card: theory of operation](mmu-card-theory.md). For a one-page summary of the card, its parts
and how it was checked, see [the MMU/data card](mmu-card.md). The virtual memory this card makes possible is described
in [the system architecture](isa-system.md).

**Where the card stands today.** The card is designed, its board is laid out and routed, and its design has been
checked in simulation together with the CPU card, but it has not been ordered or built. Nothing on this page has been
measured on a real card: every time on it is a design figure worked out from the parts' datasheets. What is still open
is listed at the end, in "What is not yet confirmed".

![The MMU/data card standing in the machine, its three connectors along the bottom: J1 and J2 carry the bus, J3 the
local link to the CPU card. Each chip is tinted in its area's colour from the table in section 3, and a few chips carry
a label: MMUCTL, MAR and the shadow PC (orange), the TLB RAMs and the 74F521 comparators (teal), FAULTA (pink), STROBE
and ARB (violet), STEER (brown), TLBHI (yellow). The areas are spread across the board, not in blocks. The board's own
printing is still upside down in this picture](images/mmu-card-render-tinted.png)

## 1. Where the card sits in the machine

The P32W is a 32-bit computer built from ordinary logic chips on large cards (9U, that is 366.7 mm tall, and 340 mm
deep: the size used in industrial card racks). The cards plug into a **backplane**: a board that lies flat in the frame
and carries the same set of wires, **the bus**, to every card. The backplane is explained on
[its own page](backplane-how-it-works.md).

![The ten slots of the backplane with the cards standing in them: debug (slot 0), CPU (1), MMU/data (2, outlined
heavily), memory (3 and 4), I/O (5), disk (6), video (7), and two free slots. Below them the bus as three coloured
lines, address, data and control, past all ten slots, and the local link J3 as a black line under slots 0 to 2 only.
The MMU/data card drives the address, carries the data both ways and drives and hears control; the debug card can do
the same; the memory card in slot 3 is drawn as one example of a card that answers](images/mmu-card-in-the-machine.svg)

- **The CPU card** (slot 1, [its page](cpu-card-how-it-works.md)) runs the program. It has no connection to the bus's
  address or data lines: when it needs memory, it asks this card.
- **The MMU/data card** (slot 2) sits between the CPU card and the bus. On one side is the **local link** to the CPU
  card: the third connector, J3, wired only between slots 0, 1 and 2. On the other side is the **bus**, on J1 and J2,
  shared with every card.
- **The memory cards** (slots 3 and 4, [their page](mem-card-how-it-works.md)) and the **I/O, disk and video cards**
  answer the cycles this card runs.
- **The debug card** (slot 0) can watch everything and can borrow the bus. With the CPU card pulled out it can take the
  CPU's place and run the machine itself (section 12).

**The connectors.** Each card has three 96-pin connectors (DIN 41612) along its bottom edge. J1 carries the bus cycle:
the address, the data, the byte enables, the strobes and the answer lines. J2 carries the clock, reset, the interrupts,
and the bus requests and grants. J3 is the local link in slots 0 to 2. This card uses all three.

**The local link.** Everything that passes between the CPU card and this card goes over J3:

| Signals | From | What they carry |
|---|---|---|
| `LR0`–`LR31` | either | the CPU card's result bus R: addresses and store data to this card, loaded data and this card's registers back |
| `MEM0`–`MEM2`, `SIZE0`, `SIZE1`, `SIGNED` | CPU | what this microcycle needs from memory (nothing, a fetch, a load, a store, an interrupt acknowledge), and a load's or store's size and sign |
| `RSRC0`–`RSRC3`, `RDST0`–`RDST2`, `CRSEL0`–`CRSEL2` | CPU | who drives R this microcycle and who takes it at the commit; this card watches both for its own registers, and which control register is meant |
| `PCINC`, `MARPC`, `MARINC` | CPU | count the shadow PC with the CPU's PC; load MAR from the shadow PC; count MAR up by 4 |
| `CCLK`, `-WSTB` | CPU | the commit clock and the write strobe (below) |
| `SUPER` | CPU | the mode: supervisor or user |
| `TLBW`, `LOCKREQ` | CPU | write the TLB entry (section 6); lock the bus for `SWAP` (section 12) |
| `STALL` | MMU/data | hold the commit: another card has the bus, or a slow card asked for more time |
| `FAULT`, `FC0`–`FC3` | MMU/data | the access was refused, or no card answered, and why (section 7) |
| `-CPUIN`, `-MMUIN` | each | "this card is fitted", for the debug card |

**The clocks.** This card has no clock of its own; it uses three signals from the CPU card.

- `CLK` is the bus clock. It runs on the backplane to every card, one period per microcycle: 333 ns at the normal
  3 MHz, high for the first half.
- `CCLK` is the commit clock. It rises at the same moment as `CLK` and every register on the two cards takes its new
  value at that edge, but it skips an edge while the CPU is held (by `STALL`, for example), so a held microcycle simply
  repeats while `CLK` keeps ticking.
- `-WSTB` is a short write pulse in the second eighth of every microcycle. This card uses it only to write the TLB.

**Words this page uses.**

- **The chips.** Most are 74-series logic. The letters after "74" name a family: all families offer the same functions
  and differ in speed. This card uses the faster ones (74F, 74ABT, 74ACT) where time is short and 74HCT elsewhere. A
  **GAL** is a small programmable logic chip: its logic is a set of equations burned into it, and each GAL on the card
  is named after its job (GAL STROBE makes the strobes). A **static RAM** is a memory chip that keeps what is written
  while it has power, and reads back quickly. The **U numbers** (U47, U65) are the chips' references: the table in
  section 3 and the block diagram give them.
- A **register** chip, such as a 74ABT377, is eight flip-flops in one package: it takes the value on its inputs at a
  clock edge and holds it. A **counter** (74F161, 74HCT161) is a register that can also add one at a clock edge.
- A **multiplexer** passes one of several inputs to its output, chosen by select lines. A **buffer** (74HCT541) passes
  eight lines through when it is enabled, and lets go of them (**tri-states** them) when it is not, so that another
  chip can drive the same wires.
- A **byte** is 8 bits, a **halfword** 16 and a **word** 32.
- A **microcycle** is one step of the CPU's inner program, its **microcode**: one period of `CLK`. In each one the
  microcode tells this card over the local link what to do: nothing, **fetch** an instruction, **load** a value,
  **store** one, and so on. On the bus a fetch and a load are both **reads**, and a store is a **write**.
- The **commit** is the clock edge that ends one microcycle and starts the next. At that edge every register on both
  cards takes its new value, unless the CPU aborts the cycle (below).
- **R** is the CPU card's 32-bit result bus: whatever the CPU has just worked out travels on it, to a register on
  either card. It reaches this card over the local link as `LR0`–`LR31`.
- A **virtual address** is an address as a program sees it. A **physical address** is the address of a real memory
  location on the bus. The MMU turns one into the other.
- A **page** is a 4 KiB (4,096-byte) block of addresses. Translation works a page at a time: the bottom 12 bits of an
  address (the place inside the page) pass through unchanged, and only the top 20 bits (the **page number**) are
  translated.
- The **TLB** (translation lookaside buffer) is a small table of translations, one page each, on this card. The
  operating system fills it.
- A **fault** is an access this card refuses. The CPU then **aborts** the cycle: it cancels what the instruction would
  have changed. It runs a routine of the operating system instead, the **handler**; this change of course is a
  **trap**.
- **Supervisor mode** is the operating system's mode; **user mode** is for programs.

**Conventions.**

- A signal whose name starts with a dash, such as `-MRD`, is **active-low**: it does its job at 0 V. Inside the card a
  name ending in `N` or `_N` means the same.
- Numbers in hexadecimal are written `0x0040_1239`; the underscore only groups the digits.
- `MAR[17:12]` means bits 17 down to 12 of MAR.
- `A2`–`A31` are the bus's address lines. There are no `A0` and `A1`: the byte enables take their place (section 8).

## 2. What the card does in one microcycle

![The block diagram. The local link J3 on the left, with R running down it; the bus J1 and J2 on the right. Across the
top, MEM, SIZE and the commit from the CPU card to MAR and to the fault GALs, and FAULT, its cause and STALL back. MAR
and the shadow PC (orange) give the page number and index to the TLB (teal), whose MATCH is made in GAL LOCKG. The TLB
gives MATCH, V, W and X to the faults (pink), and the physical page to the bus cycle (violet). The faults give BUSCYC to
the bus cycle, and a fault also loads BADADDR and TLBHI. The bus cycle drives A2-A31, the strobes and byte enables, and
the store data from R. The bus's D0-D31 comes back through the load steering (brown) onto R. The control registers
(yellow) sit on R, give the ASID to the comparators and TLBHI and TLBLO to the TLB for TLBW, and are put on R by R's
sources (grey). The arbiter and lock (violet) exchange the requests, grants and -LOCK with the bus, and while another
card has the bus turn the bus cycle's drivers off and stall the CPU if it wants the bus](images/mmu-card-block-diagram.svg)

In every microcycle that uses memory, the whole path from the address to the data happens inside that one microcycle:

1. **The address is ready.** MAR (the memory address register) takes the address at the commit that starts the
   microcycle. The CPU worked it out in the microcycle before, so a load or a store takes two microcycles: one to put
   the address in MAR, one for the access.
2. **Translate.** The TLB looks up MAR's page.
3. **Check.** Two GALs decide whether the access is allowed. If it is not, they raise a fault, and no bus cycle runs.
4. **Run the bus cycle.** The physical address, the byte enables and a strobe go onto the bus; for a store, the data
   too. The card that owns the address answers.
5. **Hand back the data.** For a load, the data is moved to the bottom of R and extended to 32 bits. At the next commit
   the CPU card takes it.

At the normal clock of 3 MHz, memory is designed to answer in time, so each access takes exactly one microcycle.
(With parts of typical speed it does, with room to spare; with every part at its slowest it is being checked again:
see the last section.)

*Corrected 2026-12-08 (D157): the timing pass now times every path; with every part at its slowest, 182 endpoints fail at 3 MHz, up to 88 ns late (memory reads, mostly the fetch), and the fastest such clock is 2.37 MHz. With typical parts 3 MHz passes; 4 MHz does not (16.5 ns short). Ken chose faster parts on the read path (D162): with them 3 MHz passes at worst case again, with 3% in hand, and 4 MHz with typical parts, with 14% in hand.*

## 3. The card at a glance

The picture at the top of the page shows the board with every chip tinted in its area's colour. The chips of one area
are not grouped together on the board; they are scattered among the chips of the other areas.

<table>
<thead><tr><th>Colour</th><th>Area</th><th>Parts</th><th>What it does</th></tr></thead>
<tbody>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ffedd5;border:3px solid #c2410c;border-radius:3px"></span></td>
<td><b>MAR and the shadow PC</b></td><td>U1 GAL MMUCTL; U2–U9 8 × 74HCT157; U10–U17 8 × 74F161 (MAR); U18–U25 8 × 74HCT161 (the shadow PC)</td>
<td>Hold the address of this access, and a copy of the CPU's program counter.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ccfbf1;border:3px solid #0f766e;border-radius:3px"></span></td>
<td><b>The TLB</b></td><td>U26, U27 2 × 74ACT157 (the index); U28–U41: 7 × CY7C199 static RAM and 7 × 74ACT541 that write them; U42–U45 4 × 74F521 comparators</td>
<td>128 translations, and the comparison that says whether the one looked up is the right one.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fce7f3;border:3px solid #be185d;border-radius:3px"></span></td>
<td><b>The faults</b></td><td>U47–U49 GALs FAULTA, FAULTB, FAULT2</td>
<td>Decide whether the access is allowed; report a fault or a bus error with its cause; hold the CPU while it must wait.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ede9fe;border:3px solid #6d28d9;border-radius:3px"></span></td>
<td><b>The bus cycle, the arbiter and the lock</b></td><td>U50–U55 6 × 74HCT157 and U56–U59 4 × 74ACT541 (the physical address); U60 GAL STROBE; U61–U64 4 × 74HCT541 (the store data); U46 GAL LOCKG, U65 GAL ARB, U66 74HC05 (the lock and the arbiter); the request pull-ups</td>
<td>Put the address, strobes, byte enables and store data on the bus; decide which card may use the bus.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#eedfd0;border:3px solid #78350f;border-radius:3px"></span></td>
<td><b>Load steering</b></td><td>U115 GAL STEER; U116–U123 8 × 74F253; U124–U127 4 × 74F257</td>
<td>Move a loaded byte or halfword to the bottom of R and extend it to 32 bits.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fef08a;border:3px solid #a16207;border-radius:3px"></span></td>
<td><b>Control registers</b></td><td>TLBHI: U67–U74 8 × 74HCT157, U75–U78 4 × 74ABT377; TLBLO: U79–U81 3 × 74ABT377; ASID: U82 74HCT377; BADADDR: U83–U87 5 × 74HCT157, U88–U91 4 × 74HCT377; U92 74HCT138 (which register a write goes to)</td>
<td>The memory system's registers (section 4).</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#f3f4f6;border:3px solid #4b5563;border-radius:3px"></span></td>
<td><b>R's sources and glue</b></td><td>U93, U94 2 × 74HCT138; U95–U114 20 × 74HCT541; U128–U130 74ACT08, 74HCT00, 74HCT32 (AND, NAND and OR gates); the data and J3 pull-up and pull-down resistor networks</td>
<td>Puts MAR or a control register on R when the microcode asks. Also a few loose gates, and the resistors that hold idle lines at a safe level.</td></tr>
</tbody>
</table>

In all: **130 chips**, 8 of them GALs and 7 static RAMs. Two GALs have a second job beside their name: LOCKG also makes
the TLB's `MATCH` (section 6), and FAULT2 also raises `STALL` (section 8).

## 4. The control registers

The operating system reads and writes four registers on this card, with two privileged instructions: one copies a
control register to a general register, the other the other way. A user program cannot use either.

| Register | Holds | Written by | Used by |
|---|---|---|---|
| **TLBHI** | a page number, the fetch-or-data bit, an ASID: the "which page" half of a TLB entry | the operating system, or a TLB miss or protection fault (section 7) | `TLBW`, as the new entry's tag and index |
| **TLBLO** | the physical page and V, W, X: the "where to" half | the operating system | `TLBW`, as the new entry's other half |
| **ASID** | the running process's number (the address space ID) | the operating system, at every process switch | the comparators, at every lookup |
| **BADADDR** | the address that last faulted | a fault only | the operating system's handler, which reads it |

Each is a set of 74ABT377 or 74HCT377 registers (the faster 74ABT where the register feeds the TLB in a hurry). TLBHI
has 74HCT157 multiplexers in front because it has two sources: R, when the operating system writes it, or the faulting
access, when a fault loads it. BADADDR's five 74HCT157s choose its page number, bits 31 to 12: the virtual one from
MAR for most faults, or the physical one for a bus error. Its bits 11 to 0 always come from MAR. To read a register,
the instruction gives its number; two 74HCT138 decoders turn that number into the enable of the register's 74HCT541
buffers, which put it on R. MAR is read the same way.

## 5. MAR and the shadow PC

**MAR**, the memory address register, holds the address of the access. Bits 31 to 2 are eight 74F161 counters; bits 1
and 0 are inside GAL MMUCTL. At each commit MAR does one of three things, as the microcode tells it:

- **loads from R**: an address the CPU has worked out, for a load or a store;
- **loads from the shadow PC**: the next instruction's address, for the next fetch (eight 74HCT157 multiplexers choose
  between R and the shadow PC);
- **counts up by 4**: for the one instruction (`LI32`, load a 32-bit constant) whose value is in the word after it.
  Adding one to bits 31 to 2 adds four to the address.

**The shadow PC** is a second set of eight counters, 74HCT161s. It is wired to the same commands as the CPU card's own
PC (program counter): it counts when the PC counts and loads from R when the PC does (a jump), so it always holds the
same value. Why keep a copy here? Every instruction ends by setting MAR to the PC for the next fetch. If the PC had to
travel over R to reach this card, that would tie up R for one microcycle of every instruction. With the copy, loading
MAR from the PC happens entirely on this card.

When the CPU card aborts a cycle, it also switches off the load and count commands on the local link, so neither MAR
nor the shadow PC changes.

## 6. Translation: the TLB

**The address space.** A 32-bit address can reach 4 GiB. The P32W divides that range into an upper and a lower half.

![The 4 GiB address space as two tall bars. In user mode: the lower half, 0x0000_0000 to 0x7FFF_FFFF, translated page
by page through the TLB (teal); the upper half, 0x8000_0000 and above, not allowed, a privilege fault (pink). In
supervisor mode, the physical addresses as they are, not to scale: the memory cards' RAM (up to 64 MiB) and the boot
ROM at the bottom, holding the operating system and the programs' pages; the cards' device registers at the top, from
0xFFFF_8000; nothing in between, where an access is a bus error](images/mmu-card-address-space.svg)

- **In user mode**, every access to the lower half is **translated** through the TLB. An access to the upper half is a
  **privilege fault**: a program may not touch the devices directly.
- **In supervisor mode**, nothing is translated: the address is the physical address. The operating system lives in
  the memory cards' RAM near the bottom of the map, and reaches the devices' registers at the top.

**The TLB** has **128 entries**: 64 for instruction fetches and 64 for data. Each set is **direct-mapped**: a page can
only ever be in one entry, the one chosen by the lowest 6 bits of its page number. An entry holds 51 bits:

![One TLB entry as a coloured strip of 51 bits, bit 50 at the left: X (bit 50), W (49) and V (48) in pink; the PFN,
the physical page, bits 47 to 28, in violet; the ASID, bits 27 to 20, and the VPN, the virtual page number, bits 19 to
0, in teal. A key says the VPN and ASID are what a lookup must match, the PFN becomes address bits 31-12 on the bus, and
V, W, X are read by GAL FAULTB](images/mmu-card-tlb-entry.svg)

The ASID lets the TLB hold pages of several processes at once: the operating system sets the ASID register to the
running process's number at every switch, and an entry only matches if its ASID agrees. The entry's fields are the
**VPN**, the virtual page number it is for; the **ASID**; the **PFN**, the physical frame number, which is the physical
page it maps to; and three bits: **V**, valid (the entry holds a real translation), **W**, writable (stores are
allowed) and **X**, executable (instructions may be fetched from it). The VPN and the ASID together are the entry's
**tag**: what a lookup must match.

The entries live in **seven CY7C199 static RAMs** side by side, eight bits each, 51 of their 56 bits used. The RAMs
need only 7 address bits: the 6-bit index, and one bit that chooses the fetch entries or the data entries.

**A lookup** happens in every microcycle except the one after `TLBW` (below), whether or not the access uses it:

1. The TLB RAMs are addressed by `MAR[17:12]` (the bottom 6 bits of the page number) and by one more bit that is 1 for
   a fetch. They put out one entry.
2. **Four 74F521 comparators** (each says whether two 8-bit numbers are equal) check that the entry's VPN equals MAR's
   whole 20-bit page number and its ASID equals the ASID register. GAL LOCKG, which had room to spare beside the bus
   lock, combines their four answers into one line, **`MATCH`**.
3. Five 74HCT157 multiplexers choose the physical page: the entry's PFN in user mode, or MAR's own page number in
   supervisor mode. Bits 11 to 2, the place inside the page, come from MAR either way. (A sixth 74HCT157 handles bits
   4 to 2 in an interrupt acknowledge, section 11.)

All 20 bits of the page number are compared, the 6 index bits among them. For the entry the index chose, those 6
always agree; the other 14 tell whether the entry holds this page or another page with the same index.

**Filling the TLB** is the operating system's job, not the hardware's. When a translation is missing, the card raises a
**TLB miss** fault. The operating system's handler finds the page in its own tables in memory (its **page tables**),
writes the entry's two halves into TLBHI and TLBLO, and runs the `TLBW` instruction to store the entry. That keeps the
hardware small: no circuit on the card reads page tables. Nothing clears the RAMs at power-on, so their contents are
random until written: the operating system has to write every entry before it runs a user program. Writing an entry
with V = 0 removes it.

**How `TLBW` writes the entry.** The entry is written in the microcycle after `TLBW`, not during it. At `TLBW`'s commit
GAL MMUCTL notes "a write is pending". In the next microcycle the TLB RAMs take their index from TLBHI instead of from
MAR, their outputs turn off, seven 74ACT541s drive the new entry from TLBHI and TLBLO onto the RAMs' data pins, and the
CPU card's write strobe `-WSTB` writes it. Using the TLB for the write in that microcycle costs nothing, because that
microcycle is always the next instruction's fetch in supervisor mode, which needs no translation.

## 7. Checking the access: faults

The access goes ahead only if nothing is wrong. The checks have a fixed order: the first problem found is the one
reported.

| Order | Problem | Cause reported | What happens next |
|---|---|---|---|
| 1 | **misaligned**: a halfword at an odd address, or a word not at a multiple of 4 | MISALIGNED | the operating system reports an error to the program |
| 2 | **user mode reaching the upper half** | PRIVILEGE | the operating system reports an error to the program |
| 3 | **TLB miss**: no entry that is both valid and a match | TLBMISS, with a note of fetch, load or store | the operating system fills the TLB and runs the instruction again |
| 4 | **protection**: a store to a page without W, or a fetch from a page without X | PROTECT | the operating system decides: an error, or it makes the page writable (for example a private copy of a shared page) and runs the instruction again |
| 5 | **bus error**: the bus cycle ran and no card answered | BUSERROR | the operating system reports an error, or learns that a card is missing |

- **GAL FAULTA** looks at the kind of access, its size, MAR's two lowest bits, MAR's top bit and the mode, all from the
  local link and MAR. It finds problems 1 and 2, and says whether the access needs translating.
- **GAL FAULTB** takes FAULTA's answer and adds the TLB's (`MATCH`, V, W, X). It finds problems 3 and 4, and passes on
  problems 1 and 2 ahead of them. It raises **`BUSCYC`**, "run the bus cycle", only if nothing is wrong. So **an access
  that faults never reaches the bus**: a store that faults writes nothing.
- **GAL FAULT2** acts last. It watches the bus for problem 5, a cycle that gets no answer. It is the one that sends
  **`FAULT`** and the cause (`FC3`–`FC0`) to the CPU card over the local link, for all five problems.

**What a fault leaves behind.** At a faulting commit most registers keep their old values, because the CPU card aborts
the cycle. Two registers on this card do the opposite: they record the fault for the operating system.

- **BADADDR** takes the address that faulted (the physical one, for a bus error);
- **TLBHI**, for a TLB miss or a protection fault, takes the faulting page number, whether it was a fetch, and the
  ASID: exactly what the handler needs to build the missing entry.

Nothing else has changed, so the instruction can simply run again once the handler has put things right.

## 8. The bus cycle

When `BUSCYC` is high, the card puts the cycle on the bus:

- **The address**, `A2`–`A31`, through four 74ACT541 buffers: the physical page and the place in the page.
- **The strobe**, from GAL STROBE: a line that tells the cards to act now. `-MRD` (memory read) for a fetch or a load,
  `-MWR` (memory write) for a store, `-IACK` (interrupt acknowledge) for section 11's cycle.
- **The byte enables**, `BE0`–`BE3`, also from GAL STROBE. The 32-bit data bus is four 8-bit **byte lanes**: lane 0 is
  `D0`–`D7`, up to lane 3, `D24`–`D31`. The byte enables say which lanes the cycle uses, worked out from the size and
  MAR's two lowest bits: one lane for a byte, two for a halfword, all four for a word.
- **For a store, the data**, through four 74HCT541s from R. The CPU card has already copied the bytes into every lane
  they might go to, so the data is right whichever lanes the byte enables pick. That is why stores need no steering on
  this card.

**The answer.** The card that owns the address pulls `-ACK` (acknowledge) low before the cycle ends, and for a read it
drives the data. This picture, from the backplane's page, shows a read and then a write:

![One bus cycle: a read, then a write, each one period of CLK, 333 ns. The MMU/data card drives the address and -MRD
(or -MWR and the data) from about 110 ns into the cycle; the card that owns the address pulls -ACK low and, for a
read, drives the data; the master checks -ACK at the end of the cycle](images/backplane-bus-cycle.svg)

**A slow card** also pulls `-WAIT` low before the cycle ends. Then GAL FAULT2 raises **`STALL`** to the CPU card, the
CPU card holds back its commit (`CCLK` skips an edge), and the same microcycle repeats until the card releases
`-WAIT`.

**Inside one microcycle.** This is how a load fits in 333 ns, seen from this card. The times are the design's first
estimates from the datasheets:

![The timing of a load across one microcycle of 333 ns, with a grid line every 42 ns. Rows: CCLK, rising at 0, the
commit; MAR, taking the address from R at 0 and valid at 25 ns; the TLB entry, out at 40 ns; BUSCYC, high at 90 ns once
MATCH is in and nothing faults; A2-A31, the physical address on the bus at 110 ns; -MRD, low at 110 ns; -ACK, low at
about 140 ns as the memory card in slot 3 answers; D0-D31, undriven until then, valid at 200 ns; R, carrying the
address until 0 and the steered data from 220 ns. The strobe, -ACK and the data end a little after the next commit. A
key: a value on the lines, changing, nobody driving the lines, a single line high or
low](images/mmu-card-load-timing.svg)

| Step | Time after the commit |
|---|---|
| MAR valid | 25 ns |
| the TLB entry out of its RAMs | 40 ns |
| the comparison, `MATCH`, and FAULTB's `BUSCYC` | 90 ns |
| the address and strobe on the bus | 110 ns |
| the memory card's `-ACK` | about 140 ns |
| the memory card's data on the bus | about 200 ns |
| the data steered onto R | about 220 ns |
| the CPU card takes R at the next commit | 333 ns |

The strobe cannot go out until the checks are done, since a faulting access must never reach the bus; so everything
that follows waits for the translation and the checks. A store runs the same way up to the strobe: its data goes out
with the address, and the memory card writes it in the second half of the cycle. The project's static timing check
adds up the datasheet delays along every path of the cards as wired; [timing](timing.md) gives its results.

## 9. Load steering

Memory returns each byte on the lane that matches its address: a byte at an address ending in binary `01` arrives in
lane 1, on `D8`–`D15`. But the CPU wants a loaded byte at the **bottom** of the register, bits 7 to 0, with the 24 bits
above it set to all 0s or all 1s (the fill, below). So **GAL STEER** sets up multiplexers between the bus's data and
R:

| R's bits | Come from | Through |
|---|---|---|
| 7–0 | the addressed lane: any lane for a byte, lane 0 or 2 for a halfword, lane 0 for a word | four 74F253 (each two 4-to-1 multiplexers) |
| 15–8 | the lane above the addressed one for a halfword or a word, the fill for a byte, or the interrupt vector from lane 0 in an acknowledge cycle (section 11) | four 74F253 |
| 31–16 | lanes 2 and 3 for a word, or the fill | four 74F257 (each four 2-to-1 multiplexers) |

**The fill** is 0 for an unsigned load (`LBU`, `LHU`). For a signed load it is a copy of the value's top bit, so that
a negative number stays negative in 32 bits. STEER reads that bit back from R itself: bit 7 once the byte is in R's
bits 7 to 0, or bit 15 once the halfword is in R's bits 15 to 0.

![Load steering for LB r1, 9(r2), the byte at 0x0012_3239, in lane 1. The four lanes of the data bus at the top: lane
1, D15-D8, carries F4, the only lane enabled (BE1); the memory card drives the other lanes too, but nothing there is
used. R's four bytes at the bottom: lane 1 drawn down to R's bits 7-0, F4; a dashed red line from F4's bit 7 across to
R's bits 31-8, all FF. R now carries 0xFFFF_FFF4, -12](images/mmu-card-steering.svg)

## 10. A worked example: a signed byte load, end to end

`LB r1, 9(r2)` (load byte, signed) in user mode, with `r2` = `0x0040_1230`, running in process 5 (ASID = 5). The
process's page `0x00401` is mapped to physical page `0x00123` (valid, writable, not executable), and the translation
is in the TLB. The byte there is `0xF4`.

![The load LB r1, 9(r2) in five numbered rows. 1, MAR = 0x0040_1239 as 32 bits: the page number, bits 31-12, 0x00401,
all 20 compared with the VPN; within it the index, bits 17-12, 000001, which selects entry 1 (orange); the place in the
page, bits 11-0, 0x239 (grey), which passes straight through. 2, the TLB's entry 1 in its data half: X = 0, W = 1,
V = 1, PFN 0x00123, ASID 5, VPN 0x00401. 3, the comparison: VPN = MAR's page number and ASID = 5 = the ASID register,
which is drawn as its own box: MATCH. 4, the checks: a byte is aligned; user mode, lower half; valid; a load needs
neither W nor X: no fault, BUSCYC. 5, on the bus: the PFN 0x00123 in bits 31-12 and the place in the page in bits
11-2, with bits 1-0 turned into one byte enable, BE1](images/mmu-card-worked-example.svg)

1. **The microcycle before.** The CPU card's address adder works out `r2` + 9 = `0x0040_1239`, and MAR takes it from R
   at the commit.
2. **The lookup.** The page number is `0x00401`; its bottom 6 bits, `000001`, are the index. It is a load, so a data
   entry is used. Entry 1 comes out: VPN `0x00401`, ASID 5, PFN `0x00123`, V = 1, W = 1, X = 0.
3. **The comparison.** The VPN matches MAR's page number, and the ASID matches the ASID register: `MATCH`.
4. **The checks.** A byte may be at any address, so it is aligned. User mode, lower half: allowed, and translated.
   Valid, and a load needs neither W nor X. Nothing is wrong, so FAULTB raises **`BUSCYC`**.
5. **The bus cycle.** The physical address is the PFN followed by the place in the page: `0x0012_3239`. It goes onto
   `A2`–`A31` with `-MRD`. From MAR's lowest bits, `01`, GAL STROBE enables lane 1 only (`BE1`).
6. **The answer.** The memory card in slot 3, which holds the bottom 16 MiB, answers with `-ACK` and drives all four
   lanes. Lane 1 (`D8`–`D15`) carries `0xF4`; the other lanes are not used.
7. **The steering.** STEER sends lane 1 to R's bits 7–0: `0xF4`. Its top bit is 1, so the fill is 1s, and R's bits
   31–8 are all 1 (the steering picture above).
8. **The commit.** R carries `0xFFFF_FFF4` (−12), and the CPU card writes it into `r1`.

**Had the page not been in the TLB**, FAULTB would have reported TLBMISS (load) in step 4, `BUSCYC` would have stayed
low, and no bus cycle would have run. At the commit, BADADDR would have taken `0x0040_1239`, TLBHI the page `0x00401`
with ASID 5, and the CPU card would have aborted the load and entered its trap. The handler writes the entry, and the
same `LB` runs again and goes through as above.

## 11. Interrupts: the acknowledge cycle

A card that wants the CPU's attention pulls one of the bus's eight interrupt lines, `-IRQ0` to `-IRQ7`, on J2; the CPU
card watches them. When the CPU takes an interrupt, it needs to know which device on that line asked, so its microcode
runs an **acknowledge cycle** through this card:

1. **Two microcycles earlier**, the microcode puts the CPU card's cause value (why the trap happened: here, an
   interrupt and its level) into MAR. The level, 0 to 7, is in bits 2 to 0.
2. **The acknowledge cycle** is a bus cycle like a read, with `-IACK` low instead of `-MRD`. The sixth 74HCT157 of the
   physical address puts MAR's bits 2 to 0, the level, on address lines `A4`–`A2`.
3. **The card that is asking at that level** answers with `-ACK` and puts its **vector** on `D0`–`D7`: a number that
   names the card and the device on it.
4. **The steering** puts the vector into R's bits 15 to 8 and, in the same cycle, turns on MAR's own buffers for R's
   other three bytes. So R carries the cause value back again with the vector placed inside it, and at the commit the
   microcode writes R into the CPU's CAUSE register, where the handler reads it.

If no card answers, that is not a bus error: 10k pull-up resistors on `D0`–`D7` make the vector read `0xFF`, and the
operating system reads each card's status register to find which one asked.

## 12. Sharing the bus: the arbiter and the lock

The disk card can copy data to and from memory by itself (**DMA**, direct memory access), and the debug card can
borrow the bus. Only one card may be **master**, the card running the bus cycles, at a time, so something must choose:
the **arbiter**, GAL ARB on this card.

![The arbiter: slots 0 and 3 to 9 on the left, each with a request line (-BREQ, solid) into U65 GAL ARB and a grant
line (-BGNT, dashed) back. -LOCK comes into ARB from U46 GAL LOCKG above it: while low, no new grant. Slots 1 and 2,
the CPU card and this card, never ask. On the right the priority order: slot 0, the debug card, first; then slot 9, 8,
7, 6, 5, 4, 3](images/mmu-card-arbiter.svg)

- Slot 0 and each slot from 3 to 9 has its own pair of wires: **`-BREQ`** (a request, in) and **`-BGNT`** (a grant,
  out). A 10k pull-up holds an empty slot's request off.
- At each rising edge of `CLK`, if no grant is out and `-LOCK` is high, the arbiter grants the request with the highest
  priority: **slot 0 first**, so the debug card can always get in, **then the highest-numbered slot**.
- The master keeps the bus as long as it holds its request. When it lets go, its grant drops at the next edge.
- While another card has the bus, this card's address buffers, strobes and store data are all off the bus. If the CPU
  wants memory meanwhile, FAULT2 raises `STALL`, and the CPU waits. When no grant is out, this card has the bus and
  runs the CPU's cycles.

**The lock.** The `SWAP` instruction reads a word and writes a new one in its place. Programs use it to take turns:
each swaps a 1 into a shared flag word, and only the one that gets 0 back may go ahead. For that to work, no other
master (the disk card's DMA, or the debug card) may change the word between the read and the write. So `SWAP`'s read
asks for the lock (`LOCKREQ`). GAL LOCKG's output **`LOCKED`** goes high as soon as the locked read begins, straight
from the read's own command lines, and stays high through a flip-flop inside the GAL (`LOCKQ`) until the commit that
ends the write. A 74HC05 (an inverter whose output can only pull low) puts it on the bus as `-LOCK`. While `-LOCK` is
low, the arbiter grants nothing new. A fault ends the lock too.

- **Why from the read's start.** The arbiter decides at the rising edge of `CLK`, and the read's commit is that same
  edge. A lock that only began at the commit would come a moment too late: the arbiter would still see `-LOCK` high
  there and could hand the bus to a waiting card between the read and the write. So `-LOCK` is already low while the
  read runs. A card that asked before the read began still gets the bus at the read's first edge; the read then waits
  for it, and no one else gets in until the write is done.
- **Corrected 2026-12-11 (D164):** this page said the lock was set at the commit that ends the read, and so it was on
  the GAL as first designed. That left exactly the gap above: one edge at which a request made during the read could
  be granted. Found in the equations on 2026-12-08, closed on 2026-12-11 by changing LOCKG's equations alone (no new
  part or wire), and now tested at gate level.

**With no CPU card.** The debug card can run the machine with the CPU card pulled out. It then makes the bus clock
`CLK` itself, so the arbiter still runs. Nothing drives the local link's commands, so a 10k resistor network (RN3, eight
resistors in one package) pulls the ones that matter to 0 V: the four lines that choose what goes on R, the three that
ask for a memory access, and the commit clock. So no register is put on R, no bus cycle starts, and there is no commit.
Without RN3, the floating lines could put two of the card's registers on R at once.

## 13. How the design was checked

Details are in section 3 of [the MMU/data card](mmu-card.md).

- Every GAL's equations were checked against their specification, for every input.
- The fault GALs were checked against the emulator's own translation routine, so the order of the checks is the same.
- The netlist (the list of every part and connection, `generators/card_mmu.py`) passed its electrical checks.
- The card as wired was simulated gate by gate together with the CPU card (`generators/sim_sys.py`), running the test
  programs. The state after every instruction matched the instruction-level emulator's (`p32emu`), and the cycle count
  matched the microcode emulator's (`p32uemu`).
- The disk card's DMA was run through this card's arbiter in the same simulation (`diskdma_test`), with the CPU using
  the bus between its cycles, and a slow card holding `-WAIT` (`disk_test`) (D75).
- The lock was tested the same way (`generators/sim_lock.py`, D164): a borrowing card asks for the bus during a
  `SWAP`'s read, just before it, and during an ordinary load, and the test checks the clock edge at which each is
  granted. The simulation of the whole
  backplane (`generators/sim_backplane.py`, D152) runs every card's netlist together, and its test program ends with a
  DMA.
- The static timing check (`generators/p32timing.py`, D71) timed the card as wired from the datasheets.

## 14. What is not yet confirmed

- **Not built, not ordered.** Every time on this page is a design figure from the datasheets.
- **The silkscreen** is still to be turned so that every label reads upright with the card standing in the machine.
  The board will not be sent to be made until that is done (D150).
- **The lock against a DMA master:** the gap found on 2026-12-08 (the lock set at the very edge at which the arbiter
  decides) is closed since 2026-12-11 (D164, section 12) and tested at gate level. It still needs a real card: the
  new GAL fuse map is not yet in a chip.
- **3 MHz with every part at its slowest** is being checked again (since 2026-12-08). The timing check times only the
  latest-arriving path into each line, and the I/O card's slower reads hid the memory card's. Timed on their own, with
  every part at its datasheet maximum, memory reads miss by about 20 to 30 ns. With typical parts they are in time
  with room to spare.
- Anything that needs a real card on the bench.
