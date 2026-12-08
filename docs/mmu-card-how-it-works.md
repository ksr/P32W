# MMU/data card: how it works

The MMU/data card is the CPU's door to memory. Every time the CPU reads an instruction, loads a value or stores
one, this card does the work. It holds the address. It translates it from the address the program uses to the address
of a real memory chip. It checks that the program is allowed to make the access. It runs the cycle on the bus, and it
hands the data back to the CPU with its bytes in the right place. It also decides which card may use the bus when
another card asks for it.

This page explains the card with pictures, for a reader who knows 74-series logic but has never seen the P32W. The
full theory of operation, signal by signal, is [the MMU/data card: theory of operation](mmu-card-theory.md); the
card's summary, with its parts by block and how it was checked, is [the MMU/data card](mmu-card.md). The virtual
memory it builds is described in [the system architecture](isa-system.md). The netlist (the list of every part and
connection) is `generators/card_mmu.py`.

**How the card stands today.** The card is designed, its board is laid out and routed, and its design has been checked
in simulation together with the CPU card, but it has not been ordered or built. Nothing on this page has been measured
on a real card. Where the page gives a time, it is what the card **is designed to** do, from the parts' datasheets.
What is still open is listed at the end, in "What is not yet confirmed".

![The MMU/data card standing in the machine, its three bus connectors J1, J2 and J3 along the bottom. Each chip is
tinted in its area's colour from the table in section 3, and the chips named on this page carry a label: MMUCTL, MAR
and the shadow PC (orange), the TLB RAMs and the 74F521 comparators (teal), FAULTA (pink), STROBE and ARB (violet),
STEER (brown), TLBHI (yellow). The areas are spread across the board, not in blocks](images/mmu-card-render-tinted.png)

## 1. Where the card sits in the machine

The P32W is a 32-bit computer built from ordinary logic chips on large cards (9U, 340 mm deep, the size used in
industrial card racks). The cards stand in a **backplane**, a board lying flat in the frame that carries the same wires,
**the bus**, to every card. The backplane is explained on [its own page](backplane-how-it-works.md).

![The ten slots of the backplane with the cards standing in them: debug (slot 0), CPU (1), MMU/data (2, outlined
heavily), memory (3 and 4), I/O (5), disk (6), video (7), and two free slots. Below them the bus as three coloured
lines, address, data and control, past all ten slots, and the local link J3 as a black line under slots 0 to 2 only.
The MMU/data card drives the address, carries the data both ways and drives and hears control; the memory card in slot
3 is drawn as one example of a card that answers](images/mmu-card-in-the-machine.svg)

- **The CPU card** (slot 1, [its page](cpu-card-how-it-works.md)) runs the program. It has no connection to the bus's
  address or data lines: when it needs memory, it asks this card.
- **The MMU/data card** (slot 2) sits between the two. On one side is the **local link** to the CPU card: the third
  connector, J3, wired only between slots 0, 1 and 2. On the other side is the **bus**, on J1 and J2, shared with every
  card.
- **The memory cards** (slots 3 and 4, [their page](mem-card-how-it-works.md)) and the **I/O, disk and video cards**
  answer the cycles this card runs.
- **The debug card** (slot 0) can watch everything, and can borrow the bus.

**The connectors.** Each card has three 96-pin connectors (DIN 41612) along its bottom edge. J1 carries the bus cycle:
the address, the data, the byte enables, the strobes, `-ACK` and `-WAIT`. J2 carries the clock, reset, the interrupts,
and the bus requests and grants. J3 is the local link in slots 0 to 2. This card uses all three.

**Words this page uses.**

- **The chips.** Most are 74-series logic. The letters after "74" name a family of the same functions: 74HC, 74HCT and
  74ACT are CMOS; 74F (bipolar) and 74ABT (BiCMOS) are faster still. A **GAL** is a small programmable logic chip: its
  logic is a set of equations burned into it, and each GAL on the card is named after its job (GAL STROBE makes the
  strobes). A **static RAM** is a memory chip that keeps what is written while it has power, and reads back quickly.
  The **U numbers** in the pictures (U47, U65) are the chips' references, printed beside them on the board.
- A **register** chip, such as a 74ABT377, is eight flip-flops in one package: it takes the value on its inputs at a
  clock edge and holds it. A **counter** (74F161, 74HCT161) is a register that can also add one at a clock edge.
- A **multiplexer** passes one of several inputs to its output, chosen by select lines. A **decoder** (74HCT138) turns a
  number into one active output of several, each output an **enable**: the line that switches one chip's outputs on.
- A **buffer** (74HCT541, 74ACT541) passes eight lines through when its enable is on, and lets go of them
  (**tri-states** them) when it is off, so that another chip can drive the same wires.
- A **comparator** (74F521) compares two 8-bit numbers and says whether they are equal.
- A **pull-up** (or **pull-down**) resistor holds a line at 5 V (or 0 V) whenever nothing drives it.
- A **strobe** is a line that tells a card to act now: `-MRD` (memory read) and `-MWR` (memory write) are the bus's.
- A **microcycle** is one tick of the CPU's clock: 333 ns at the normal 3 MHz. In each one, the CPU card's **microcode**
  (its inner program, one step per microcycle) tells this card over the local link what to do: nothing, fetch an
  instruction, load, store, and so on. A microcycle is also one bus cycle: the bus clock `CLK` ticks once per
  microcycle.
- The **commit** is the clock edge at the end of every microcycle at which every register on both cards takes its new
  value. This card has no clock of its own. It uses the CPU card's commit clock (`CCLK`), its write strobe (`-WSTB`,
  part way through the cycle) and the bus clock (`CLK`).
- **R** is the CPU card's 32-bit result bus. It runs onto the local link as `LR0`–`LR31`. This card takes addresses
  and store data from R, and puts load data on R.
- A **virtual address** is an address as a program sees it. A **physical address** is the address of a real memory
  location on the bus. The **MMU** (memory management unit) turns one into the other.
- A **page** is a 4 KiB (4,096-byte) block of addresses. Translation works a page at a time: the bottom 12 bits of an
  address (the place inside the page) pass through unchanged, and only the top 20 bits (the **page number**) are
  translated.
- The **TLB** (translation lookaside buffer) is a small table of translations, one page each, on this card. The
  operating system fills it.
- A **fault** is an access this card refuses. The CPU then cancels the instruction's effects (it **aborts** the cycle)
  and runs the operating system's handler instead: a **trap**. A **bus error** is a cycle that no card answered.
- **Supervisor mode** is the operating system's mode; **user mode** is for programs.
- A **byte lane** is one of the four 8-bit parts of the 32-bit data bus: lane 0 is `D0`–`D7`, up to lane 3, `D24`–`D31`.
  The **byte enables** `BE0`–`BE3` say which lanes a cycle uses.
- A **bus master** is the card running the bus cycles. The **arbiter** decides which card is master.

**Conventions.**

- A signal whose name starts with a dash, such as `-MRD`, is **active-low**: it does its job at 0 V. Inside the card a
  name ending in `N` or `_N` means the same.
- Numbers in hexadecimal are written `0x0040_1238`; the underscore only groups the digits.
- `MAR[17:12]` means bits 17 down to 12 of MAR.
- `A2`–`A31` are the bus's address lines. There are no `A0` and `A1`: the byte enables take their place.
- Design decisions are numbered D1, D2, … in [the decisions log](decisions.md). This page names them only in its last
  section.

## 2. What the card does in one microcycle

![The block diagram. The local link J3 on the left, with R running down it; the bus J1 and J2 on the right. Across the
top, MEM, SIZE and the commit from the CPU card to MAR and to the fault GALs, and FAULT, its cause and STALL back. MAR
and the shadow PC (orange) give the page number and index to the TLB (teal). The TLB gives MATCH, V, W and X to the
faults (pink), and the physical page to the bus cycle (violet). The faults give BUSCYC to the bus cycle. The bus cycle
drives A2-A31, the strobes and byte enables, and the store data from R. The bus's D0-D31 comes back through the load
steering (brown) onto R. The control registers (yellow) and R's sources (grey) sit on R. The arbiter and lock (violet)
exchange the requests, grants and -LOCK with the bus, and turn the bus cycle's drivers off while a grant is
out](images/mmu-card-block-diagram.svg)

In every microcycle that uses memory, the whole path from the address to the data happens inside that one microcycle:

1. **The address is ready.** At the commit that starts the cycle, MAR (the memory address register) took the address.
2. **Translate.** The TLB looks up MAR's page.
3. **Check.** Three GALs decide whether the access is allowed. If it is not, they raise a fault, and no bus cycle runs.
4. **Run the bus cycle.** The physical address, the byte enables and a strobe go onto the bus; for a store, the data
   too. The card that owns the address answers.
5. **Hand back the data.** For a load, the data is moved to the bottom of R and extended to 32 bits. At the next commit
   the CPU card takes it.

At 3 MHz no wait is needed: one memory access per microcycle.

## 3. The card at a glance

The picture at the top of the page shows the board with every chip tinted in its area's colour. The areas are not
blocks of the board: an area's chips are spread across it, among the others. The colours below are the ones used for
the card's areas in every picture on this page.

<table>
<thead><tr><th></th><th>Area</th><th>Parts</th><th>What it does</th></tr></thead>
<tbody>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ffedd5;border:3px solid #c2410c;border-radius:3px"></span></td>
<td><b>MAR and the shadow PC</b></td><td>U1 GAL MMUCTL; U2–U9 8 × 74HCT157; U10–U17 8 × 74F161 (MAR); U18–U25 8 × 74HCT161 (the shadow PC)</td>
<td>Hold the address of this access, and a copy of the CPU's program counter.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ccfbf1;border:3px solid #0f766e;border-radius:3px"></span></td>
<td><b>The TLB</b></td><td>U26, U27 2 × 74ACT157 (the index); U28–U41 7 × CY7C199 static RAM and 7 × 74ACT541 (writing it); U42–U45 4 × 74F521 comparators</td>
<td>128 translations, one looked up in every cycle.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fce7f3;border:3px solid #be185d;border-radius:3px"></span></td>
<td><b>The faults</b></td><td>U47–U49 GALs FAULTA, FAULTB, FAULT2</td>
<td>Decide whether the access is allowed; report a fault or a bus error with its cause; hold the CPU while it must wait.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ede9fe;border:3px solid #6d28d9;border-radius:3px"></span></td>
<td><b>The bus</b></td><td>U50–U55 6 × 74HCT157 and U56–U59 4 × 74ACT541 (the physical address); U60 GAL STROBE; U61–U64 4 × 74HCT541 (the store data); U46 GAL LOCKG, U65 GAL ARB, U66 74HC05 (the lock and the arbiter); the request pull-ups</td>
<td>Put the address, strobes, byte enables and store data on the bus; decide which card may use the bus.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#eedfd0;border:3px solid #78350f;border-radius:3px"></span></td>
<td><b>Load steering</b></td><td>U115 GAL STEER; U116–U123 8 × 74HCT253; U124–U127 4 × 74HCT257</td>
<td>Move a loaded byte or halfword to the bottom of R and extend it to 32 bits.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fef08a;border:3px solid #a16207;border-radius:3px"></span></td>
<td><b>Control registers</b></td><td>TLBHI: U67–U74 8 × 74HCT157, U75–U78 4 × 74ABT377; TLBLO: U79–U81 3 × 74ABT377; ASID: U82 74HCT377; BADADDR: U83–U87 5 × 74HCT157, U88–U91 4 × 74HCT377; U92 74HCT138 (which register a write goes to)</td>
<td>The memory system's registers, which the operating system reads and writes.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#f3f4f6;border:3px solid #4b5563;border-radius:3px"></span></td>
<td><b>R's sources and glue</b></td><td>U93, U94 2 × 74HCT138; U95–U114 20 × 74HCT541; U128–U130 74ACT08, 74HCT00, 74HCT32; the data and J3 pull-up and pull-down networks</td>
<td>Put MAR and the control registers on R when the microcode asks; small gates; hold idle lines at a safe level.</td></tr>
</tbody>
</table>

In all: **130 chips**, 8 of them GALs and 7 static RAMs.

## 4. MAR and the shadow PC

**MAR**, the memory address register, holds the address of the access. Bits 31 to 2 are eight 74F161 counters; bits 1
and 0 are inside GAL MMUCTL. At the commit, as the microcode says, MAR:

- **loads from R**: an address the CPU has worked out, for a load or a store;
- **loads from the shadow PC**: the next instruction's address, for the next fetch (eight 74HCT157 multiplexers choose
  between R and the shadow PC);
- **counts up by 4**: for the one instruction (`LI32`) whose value is in the word after it.

**The shadow PC** is a second set of eight counters, 74HCT161s. It loads and counts at exactly the same moments as the
CPU card's own PC (program counter), so it always holds the same value. Why keep a copy here? Every instruction ends by
setting MAR to the PC for the next fetch. If the PC had to travel over R to reach this card, that would take R for a
cycle in every instruction. With the copy, "MAR ← PC" is a move inside this card.

When the CPU card aborts a cycle, it also switches off these commands on the local link, so neither MAR nor the shadow
PC changes.

## 5. Translation: the TLB

**The address space.** A 32-bit address reaches 4 GiB. The P32W divides it in two halves.

![The 4 GiB address space as two tall bars. In user mode: the lower half, 0x0000_0000 to 0x7FFF_FFFF, translated page
by page through the TLB (teal); the upper half, 0x8000_0000 and above, not allowed, a privilege fault (pink). In
supervisor mode: one bar, not translated, with the operating system and the cards' device registers in the upper half
and the programs' pages, in physical memory, in the lower half](images/mmu-card-address-space.svg)

- **In user mode**, every access to the lower half is **translated** through the TLB. An access to the upper half is a
  **privilege fault**: a program may not touch the operating system or the devices directly.
- **In supervisor mode**, nothing is translated: the virtual address is the physical address.

**The TLB** has **128 entries** in two halves of 64: one half for instruction fetches and one for data. Each half is
**direct-mapped**: a page can only ever be in one entry, the one chosen by the lowest 6 bits of its page number. An
entry holds 51 bits:

![One TLB entry as a coloured strip of 51 bits, bit 50 at the left: X (bit 50), W (49) and V (48) in pink; the PFN,
the physical page, bits 47 to 28, in violet; the ASID, bits 27 to 20, and the VPN, the virtual page number, bits 19 to
0, in teal. A key says the VPN and ASID are the tag the comparators check, the PFN becomes address bits 31-12 on the
bus, and V, W, X are read by GAL FAULTB](images/mmu-card-tlb-entry.svg)

| Bits | Field | Meaning |
|---|---|---|
| 0–19 | VPN | the virtual page number this entry is for (its **tag**: what a lookup must match) |
| 20–27 | ASID | which process it belongs to (the address space ID) |
| 28–47 | PFN | the physical page it maps to |
| 48 | V | valid: the entry means something |
| 49 | W | writable: stores are allowed |
| 50 | X | executable: instructions may be fetched from it |

The ASID lets the TLB hold pages of several processes at once. The operating system sets the **ASID register** to the
running process's number at every switch, and an entry only matches if its ASID agrees.

The entries live in **seven CY7C199 static RAMs** side by side, eight bits each, 51 of their 56 bits used. The RAMs'
address is just 7 bits: the 6-bit index and which half.

**A lookup** happens in every cycle:

1. `MAR[17:12]` (the bottom 6 bits of the page number) and "is this a fetch?" address the TLB RAMs, which put out one
   entry.
2. **Four 74F521 comparators** check that the entry's VPN equals MAR's whole 20-bit page number and its ASID equals the
   ASID register. GAL LOCKG combines their four answers into one line, **`MATCH`**.
3. Five 74HCT157 multiplexers choose the physical page: the entry's PFN in user mode, or MAR's own page number in
   supervisor mode. Bits 11 to 2, the place inside the page, come from MAR either way.

All 20 bits of the page number are compared, the 6 index bits among them. For the entry the index chose, those 6
always agree; the other 14 tell whether the entry holds this page or another page with the same index.

**Filling the TLB** is the operating system's job, not the hardware's. When a translation is missing, the card raises a
**TLB miss** fault. The operating system's handler finds the page in its own tables, writes the entry's two halves
into the registers TLBHI and TLBLO (section 10), and runs the `TLBW` instruction to store the entry. That keeps the
hardware small: no circuit on the card reads page tables.

**How `TLBW` writes the entry.** The TLB is written one cycle late, like the CPU card's registers. At `TLBW`'s commit
GAL MMUCTL notes "a write is pending". In the next cycle the TLB RAMs' index switches from MAR to TLBHI's, the RAMs'
outputs turn off, seven 74ACT541s drive the new entry from TLBHI and TLBLO onto the RAMs' data pins, and the CPU card's
write strobe `-WSTB` writes it. Borrowing the TLB for that cycle costs nothing: the next cycle is always a fetch in
supervisor mode, and supervisor mode is not translated.

## 6. Checking the access: faults

Three GALs decide, in a fixed order, whether the access goes ahead. The order matters: the first problem found is the
one reported.

| Order | Problem | Cause reported | What happens next |
|---|---|---|---|
| 1 | **misaligned**: a halfword at an odd address, or a word not at a multiple of 4 | MISALIGNED | the operating system reports an error to the program |
| 2 | **user mode reaching the upper half** | PRIVILEGE | likewise |
| 3 | **TLB miss**: no matching, valid entry | TLBMISS (fetch, load or store) | the operating system fills the TLB and runs the instruction again |
| 4 | **protection**: a store to a page without W, or a fetch from a page without X | PROTECT | the operating system decides: an error, or, for a page shared after `fork`, a private copy (copy-on-write) |
| 5 | **bus error**: the bus cycle ran and no card answered | BUSERROR | the operating system reports an error, or learns that a card is missing |

- **GAL FAULTA** looks at the kind of access, its size, MAR's two lowest bits, MAR's top bit and the mode. It finds
  problems 1 and 2, and says whether the access is to be translated.
- **GAL FAULTB** adds the TLB's answer (`MATCH`, V, W, X) and finds problems 3 and 4. Only if nothing is wrong does it
  raise **`BUSCYC`**: "run the bus cycle". So **an access that faults never reaches the bus**: a store that faults
  writes nothing.
- **GAL FAULT2** watches the bus. If the cycle gets no `-ACK`, that is problem 5. It sends **`FAULT`** and the cause
  (`FC3`–`FC0`) to the CPU card over the local link.

**What a fault leaves behind.** At the commit, two registers take a record for the operating system:

- **BADADDR** takes the address that faulted (the physical one, for a bus error);
- **TLBHI**, for a TLB miss or a protection fault, takes the faulting page number, whether it was a fetch, and the
  ASID: exactly what the handler needs to build the missing entry.

Meanwhile the CPU card aborts the cycle and starts its trap. Nothing else has changed, so the instruction can simply run
again once the handler has put things right.

## 7. The bus cycle

When `BUSCYC` is up, the card puts the cycle on the bus:

- **The address**, `A2`–`A31`, through four 74ACT541 buffers: the physical page and the place in the page.
- **The strobe**, from GAL STROBE: `-MRD` for a fetch or a load, `-MWR` for a store, `-IACK` for an interrupt
  acknowledge (section 9).
- **The byte enables**, `BE0`–`BE3`, also from GAL STROBE, worked out from the size and MAR's two lowest bits: one lane
  for a byte, two for a halfword, all four for a word.
- **For a store, the data**, through four 74HCT541s from R. The CPU card has already copied the bytes into every lane
  they might go to, so the data is right whichever lanes the byte enables pick.

**The answer.** The card that owns the address pulls `-ACK` low before the cycle ends, and for a read it drives the
data. The bus's own picture of a read and a write is on [the backplane's page](backplane-how-it-works.md):

![One bus cycle: a read, then a write, each one period of CLK, 333 ns. The MMU/data card drives the address and -MRD
(or -MWR and the data) from about 110 ns into the cycle; the card that owns the address pulls -ACK low and, for a
read, drives the data; the master checks -ACK at the end of the cycle](images/backplane-bus-cycle.svg)

**A slow card** also pulls `-WAIT` low. Then GAL FAULT2 raises **`STALL`** to the CPU card, the CPU card holds back
its commit, and the same microcycle repeats until `-WAIT` lets go.

**Inside one microcycle.** This is how a load fits in 333 ns, seen from this card:

![The timing of a load across one microcycle of 333 ns. Rows: CCLK, rising at 0, the commit; MAR, valid at 25 ns;
the TLB entry, out at 40 ns; BUSCYC, high at 90 ns once MATCH is in and nothing faults; A2-A31, the physical address on
the bus at 110 ns; -MRD, low at 110 ns; -ACK, low at about 140 ns as the memory card in slot 3 answers; D0-D31,
undriven until then, valid at 200 ns; R, steered at 220 ns. A key: a value on the lines, changing, nobody driving the
lines, a single line high or low](images/mmu-card-load-timing.svg)

| Step | About, after the commit |
|---|---|
| MAR valid | 25 ns |
| the TLB entry out of its RAMs | 40 ns |
| the comparison, `MATCH`, and FAULTB's `BUSCYC` | 90 ns |
| the address and strobe on the bus | 110 ns |
| the memory card's data on the bus | about 200 ns |
| the data steered onto R | about 220 ns |
| the CPU card takes R at the next commit | 333 ns |

The decision before the strobe, "is this access allowed?", is the tightest part. The project's static timing check
([timing](timing.md)) times every path of the card as wired, from the datasheets, and every path meets 3 MHz at the
worst case.

## 8. Load steering

The data comes back from memory in the lanes it was read from. A byte at an address ending in `01` arrives in lane 1,
on `D8`–`D15`. But the CPU wants a loaded byte at the **bottom** of the register, bits 7 to 0, with the bits above
filled in. So **GAL STEER** sets up multiplexers between the bus's data and R:

| R's bits | Come from | Through |
|---|---|---|
| 7–0 | the addressed lane: any lane for a byte, lane 0 or 2 for a halfword, lane 0 for a word | four 74HCT253 (each two 4-to-1 multiplexers) |
| 15–8 | the next lane for a halfword or a word, or the fill for a byte | four 74HCT253 |
| 31–16 | lanes 2 and 3 for a word, or the fill | four 74HCT257 (each four 2-to-1 multiplexers) |

**The fill** is 0 for an unsigned load. For a signed load it is a copy of the value's top bit (bit 7 of a byte, bit 15
of a halfword), so that a negative number stays negative in 32 bits. STEER reads that bit back from R itself, once the
low byte is on R.

![Load steering for LB r1, 0(r2) from an address ending in 01. The four lanes of the data bus at the top: lane 1,
D15-D8, carries F4, read because BE1 is the only byte enable; the other lanes carry nothing that matters. R's four
bytes at the bottom: lane 1 drawn down to R's bits 7-0, F4; a dashed red line from F4's top bit across to R's other
three bytes, all FF. R now carries 0xFFFF_FFF4, -12](images/mmu-card-steering.svg)

**Example.** `LB r1, 0(r2)` (load byte, signed) in supervisor mode, with `r2` = `0x0040_1001`, and the byte there
`0xF4`:

1. **The commit before.** The CPU card works out `r2` + 0 = `0x0040_1001`, and MAR takes it from R.
2. **The checks.** A byte may be at any address: aligned. Supervisor mode: the address is used as it is, no TLB. No
   fault: `BUSCYC`.
3. **The bus cycle.** GAL STROBE drives `-MRD`, and from MAR's lowest bits `01` it enables lane 1 only (`BE1`).
4. **The answer.** The memory card in slot 3 (it holds the bottom 16 MiB) answers with `-ACK` and puts the word on the
   bus. Lane 1 (`D8`–`D15`) carries `0xF4`; the other lanes are not read.
5. **The steering.** STEER sends lane 1 to R's bits 7–0: `0xF4`. Its top bit is 1, so the fill is 1s, and R's bits
   31–8 are all 1.
6. **The commit.** R carries `0xFFFF_FFF4` (−12), and the CPU card writes it into `r1`.

## 9. Interrupts: the acknowledge cycle

When the CPU takes an interrupt, it needs to know which device asked. Its microcode asks this card for an
**acknowledge cycle**: a bus cycle like a read, but with `-IACK` low instead of `-MRD`, and the interrupt level on
address lines `A4`–`A2` (a sixth 74HCT157 puts it there). The card driving that level answers with `-ACK` and puts its
**vector** (a number naming the device) on `D0`–`D7`.

The steering puts the vector into R's bits 15 to 8, with MAR's value in the other bytes, and the microcode stores that
into the CPU's CAUSE register. If no card answers, that is not a bus error: 10k pull-ups on `D0`–`D7` make the vector
read `0xFF`, and the operating system asks the cards' status registers instead.

## 10. The control registers

The operating system reads and writes four registers on this card, with the instructions that move control registers:

| Register | Holds | Written by |
|---|---|---|
| **TLBHI** | a page number, the fetch-or-data bit, an ASID: the "which page" half of a TLB entry | the operating system, or a TLB fault (section 6) |
| **TLBLO** | the physical page and V, W, X: the "where to" half | the operating system |
| **ASID** | the running process's number | the operating system, at every process switch |
| **BADADDR** | the address that last faulted | a fault |

Each is a set of 74ABT377 or 74HCT377 registers. TLBHI and BADADDR have 74HCT157 multiplexers in front, because each
has two sources: R when the operating system writes it, the fault when a fault does. To read one, the operating system
names it; two 74HCT138 decoders turn that name into the enable of its 74HCT541 buffers, which put it on R. MAR is read
the same way.

## 11. Sharing the bus: the arbiter and the lock

The disk card can copy data to and from memory by itself (**DMA**, direct memory access), and the debug card can
borrow the bus. Only one card may be master at a time, so **GAL ARB** on this card is the **arbiter**.

![The arbiter: slots 0 and 3 to 9 on the left, each with a request line (-BREQ, solid) into U65 GAL ARB and a grant
line (-BGNT, dashed) back. -LOCK enters ARB from above: while low, no new grant. On the right the priority order: slot
0, the debug card, first; then slot 9, 8, 7, 6, 5, 4, 3](images/mmu-card-arbiter.svg)

- Slot 0 and each slot from 3 to 9 has its own pair of wires: **`-BREQ`** (a request, in) and **`-BGNT`** (a grant,
  out). A 10k pull-up holds an empty slot's request off.
- At each rising edge of `CLK`, if no grant is out and the bus is not locked, the arbiter grants the most urgent
  request: **slot 0 first**, so the debug card can always get in, **then the highest-numbered slot**.
- The master keeps the bus as long as it holds its request. When it lets go, its grant drops at the next edge.
- While another card has the bus, this card's address buffers, strobes and store data are all off the bus. If the CPU
  wants memory meanwhile, FAULT2 raises `STALL`, and the CPU waits. With no grant out, the bus is this card's, for the
  CPU.

**The lock.** The `SWAP` instruction reads a word and writes a new one in its place, and no other master may come
between the read and the write. (That is what makes it safe for two processes that share a lock in memory: each
swaps, and only one can see the lock free.) GAL LOCKG holds **`LOCKED`** from the read's commit to the write's, and a
74HC05 puts it on the bus as `-LOCK`. While `-LOCK` is low, the arbiter grants nothing.

## 12. A worked example: a load, end to end

`LW r1, 8(r2)` (load word) in user mode, with `r2` = `0x0040_1230`, running in process 5 (ASID = 5). The process's
page `0x00401` is mapped to physical page `0x00123` (valid, writable, not executable), and the translation is in the
TLB.

![The load LW r1, 8(r2) in five numbered rows. 1, MAR = 0x0040_1238 as 32 bits: the page number, bits 31-12, 0x00401,
all 20 compared with the VPN; within it the index, bits 17-12, 000001 = entry 1 (orange); the place in the page, bits
11-0, 0x238 (grey), which passes straight through. 2, the TLB's entry 1 in its data half: X = 0, W = 1, V = 1, PFN
0x00123, ASID 5, VPN 0x00401. 3, VPN = MAR's page number and ASID = 5 = the ASID register: MATCH. 4, aligned; user
mode, lower half; valid; a load needs neither W nor X: no fault, BUSCYC. 5, on the bus: the PFN 0x00123 in bits 31-12
and the place in the page in bits 11-0, 0x0012_3238](images/mmu-card-worked-example.svg)

1. **The commit before.** The CPU card's address adder works out `r2` + 8 = `0x0040_1238`, and MAR takes it from R.
2. **The lookup.** The page number is `0x00401`; its bottom 6 bits, `000001`, are the index. It is a load, so the data
   half of the TLB is used. Entry 1 comes out: VPN `0x00401`, ASID 5, PFN `0x00123`, V = 1, W = 1, X = 0.
3. **The comparison.** The VPN matches MAR's page number, and the ASID matches the ASID register: `MATCH`.
4. **The checks.** A word at an address ending in `00`: aligned. User mode, lower half: allowed, and translated. Valid,
   and a load needs neither W nor X. No fault: **`BUSCYC`**.
5. **The bus cycle.** The physical address is the PFN followed by the place in the page: `0x0012_3238`. It goes onto
   `A2`–`A31` with `-MRD` and all four byte enables.
6. **The answer.** The memory card in slot 3, which holds the bottom 16 MiB, answers with `-ACK`, and its RAM chips put
   the word on `D0`–`D31`.
7. **The steering.** A word: all four lanes pass straight through to R.
8. **The commit.** The CPU card takes R for `r1`.

**Had the page not been in the TLB**, FAULTB would have reported TLBMISS (load) in step 4, `BUSCYC` would have stayed
low, and no bus cycle would have run. At the commit, BADADDR would have taken `0x0040_1238`, TLBHI the page `0x00401`
with ASID 5, and the CPU card would have aborted the load and entered its trap. The handler writes the entry, and the
same `LW` runs again and goes through as above.

## 13. With no CPU card

The debug card can run the machine with the CPU card pulled out. Then nothing drives the local link's commands, so a
10k network (RN3) pulls the ones that matter to 0: the four lines that choose what goes on R, the three that ask for a
memory access, and the commit clock. So no register is put on R, no bus cycle starts, and there is no commit. Without
it, the floating lines could put two of the card's registers on R at once.

## 14. What is not yet confirmed

**How the design was checked** (details in section 3 of [the MMU/data card](mmu-card.md)): every GAL's equations
against their specification, for every input, and the fault GALs against the emulator's own translation routine, so
the order of the checks is the same; the netlist's electrical checks; the card as wired together with the gate-level
CPU card (`generators/sim_sys.py`), running the test programs with the state after every instruction identical to the
instruction emulator's (`p32emu`) and the cycle count identical to the microcode emulator's (`p32uemu`); and the static
timing check.

- **Not built, not ordered.** Every time on this page is a design figure from the datasheets.
- **The silkscreen** is still to be turned so that every label reads upright with the card standing in the machine.
  Until then the pre-order check (the test every board must pass before it is sent to be made) holds the card (D150).
- **The arbiter, the lock and `STALL`.** The card's summary first listed these as not exercised. Since D75 the
  gate-level machine has run the disk card's DMA through this card's arbiter (`diskdma_test`), with the CPU using the
  bus between its cycles, and a slow card holding `-WAIT` (`disk_test`). The simulation of the whole backplane
  (`generators/sim_backplane.py`, D152) runs every card's netlist together, and its test program ends with a DMA. The
  lock against a DMA master is still tested only on the microcode emulator, not at gate level.
- Anything that needs a real card on the bench.
