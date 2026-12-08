# MMU / data card: how it works

The MMU / data card is the CPU's door to memory. Every time the CPU reads an instruction, loads a value or stores
one, it is this card that holds the address, translates it from the address the program uses to the address of a real
memory chip, checks that the program is allowed to make the access, runs the cycle on the bus, and hands the data back
to the CPU with its bytes in the right place. It also decides which card may use the bus when another card asks.

This page explains the card with pictures, for a reader who knows 74-series logic but has never seen the P32W. The
full theory of operation, signal by signal, is [the MMU / data card: theory of operation](mmu-card-theory.md); the
card's summary, with its parts by block and how it was checked, is [the MMU / data card](mmu-card.md). The virtual
memory it implements is described in [the system architecture](isa-system.md). The netlist (the list of every part and
connection) is `generators/card_mmu.py`.

**How the card stands today.** The card is designed, its board is laid out and routed, and it has been checked in
simulation with the CPU card, but it has not been ordered or built. Its silkscreen is still to be turned so that every
label reads upright with the card standing in the machine, and the pre-order check holds it until that is done
(D150). Nothing on this page has been measured on a real card. Where the page gives a time, it is what the card **is
designed to** do, from the parts' datasheets.

> **Pictures to come.** The pictures on this page are marked *Picture to come* until the shared drawing style for
> these pages is settled. The text says what each picture will show.

*Picture to come: the board (the KiCad render), standing as it does in the machine with its bus connectors at the
bottom, each area tinted in its colour from the table in section 3.*

## 1. Where the card sits in the machine

The P32W is a 32-bit computer built from ordinary logic chips on large cards (9U, 340 mm deep, the size used in
industrial card racks). The cards stand in a **backplane**, a board lying flat in the frame that carries the same wires,
**the bus**, to every card.

*Picture to come: the backplane from above with its ten slots: slot 0 the debug card, slot 1 the CPU card, slot 2 the
MMU / data card (highlighted), slots 3 to 9 memory, I/O, disk and video. The local link drawn as a band joining slots
0, 1 and 2 only; the bus drawn past all ten. Arrows: the address and strobes from the MMU / data card to every card,
the data both ways, `-ACK` back from the card that answers; and the request lines from slots 3 to 9 to the arbiter on
this card.*

- **The CPU card** (slot 1) runs the program, but has no connection to the bus's address or data. When it needs
  memory, it asks this card.
- **The MMU / data card** (slot 2) sits between the two worlds. On one side is the **local link** to the CPU card (the
  third connector, J3, wired only between slots 0, 1 and 2). On the other side is the **bus**, on J1 and J2, shared
  with every card.
- **The memory cards and device cards** (slots 3 to 9) answer the cycles this card runs.
- **The debug card** (slot 0) can watch everything, and can borrow the bus.

**The connectors.** Each card has three 96-pin connectors (DIN 41612) along its bottom edge: J1 (the bus cycle: address,
data, byte enables, strobes, `-ACK`, `-WAIT`), J2 (the clock, reset, interrupts, bus requests and grants) and J3 (the
local link in slots 0 to 2). This card uses all three.

**Words this page uses.**

- A **microcycle** is one tick of the CPU's clock: 333 ns at the normal 3 MHz. In each one, the CPU card's microcode
  (its inner program, one step per microcycle) tells this card over the local link what to do: nothing, fetch an
  instruction, load, store, and so on.
- The **commit** is the clock edge at the end of every microcycle at which every register on both cards takes its new
  value. This card has no clock of its own: it uses the CPU card's commit (`CCLK`), its write strobe (`-WSTB`, in the
  middle of the first part of the cycle) and the bus clock (`CLK`).
- **R** is the CPU card's 32-bit result bus. It runs onto the local link as `LR0`–`LR31`. This card takes addresses
  and store data from R, and puts load data on R.
- A **virtual address** is an address as a program sees it. A **physical address** is the address of a real memory
  location on the bus. The **MMU** (memory management unit) turns one into the other.
- A **page** is a 4 KiB (4,096-byte) block of addresses. Translation works a page at a time: the bottom 12 bits of an
  address (the place inside the page) pass through unchanged, and only the top 20 bits (the page number) are
  translated.
- The **TLB** (translation lookaside buffer) is a small table of recent translations, one page each. The operating
  system fills it.
- A **fault** is an access this card refuses: the CPU stops the instruction and runs the operating system's handler
  instead (a **trap**). A **bus error** is a cycle that no card answered.
- **Supervisor mode** is the operating system's mode; **user mode** is for programs.
- A **byte lane** is one of the four 8-bit parts of the 32-bit data bus: lane 0 is `D0`–`D7`, up to lane 3, `D24`–`D31`.
  The **byte enables** `BE0`–`BE3` say which lanes a cycle uses.
- A **bus master** runs a bus cycle; the **arbiter** decides which card is master.

**Conventions.**

- A signal whose name starts with a dash, such as `-MRD`, is **active-low**: it does its job at 0 V. Inside the card a
  name ending in `N` or `_N` means the same.
- Numbers in hexadecimal are written `0x0040_1238`; the underscore only groups the digits.
- `MAR[17:12]` means bits 17 down to 12 of MAR.

## 2. What the card does in one microcycle

*Picture to come: the block diagram. The local link (J3) on the left, the bus (J1, J2) on the right. Between them, from
top to bottom: MAR and the shadow PC; the TLB with its comparators; the fault GALs; the physical address drivers and
GAL STROBE onto the bus; the load steering from the bus's data back onto R; the control registers; the arbiter. Three
line colours: addresses (MAR, the page number, A2–A31), data (R, D0–D31, the TLB entry), control (MEM, SIZE, the
strobes, FAULT, STALL, the requests and grants).*

In every microcycle that uses memory, the whole path from the address to the data happens inside one microcycle:

1. **The address is ready.** At the commit that starts the cycle, MAR (the memory address register) took the address.
2. **Translate.** The TLB looks up MAR's page.
3. **Check.** Three GALs decide whether the access is allowed. If not, they raise a fault, and no bus cycle runs.
4. **Run the bus cycle.** The physical address, the byte enables and a strobe go onto the bus; for a store, the data
   too. The addressed card answers.
5. **Hand back the data.** For a load, the data is moved to the bottom of R and extended to 32 bits. At the next commit
   the CPU card takes it.

There is no wait at 3 MHz: one memory access per microcycle.

## 3. The card at a glance

*Picture to come: the tinted render again, labelled with the area names below.*

The colours below are the ones used for the card's areas in every picture on this page.

<table>
<thead><tr><th></th><th>Area</th><th>Parts</th><th>What it does</th></tr></thead>
<tbody>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#1d4ed8;border:2px solid #1d4ed8;border-radius:3px"></span></td>
<td><b>MAR and shadow PC</b></td><td>8 × 74F161 and 8 × 74HCT157 (MAR); 8 × 74HCT161 (shadow PC); GAL MMUCTL</td>
<td>Hold the address of this access, and a copy of the CPU's program counter.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#0f766e;border:2px solid #0f766e;border-radius:3px"></span></td>
<td><b>TLB</b></td><td>7 × CY7C199 static RAM; 4 × 74F521 comparators; 2 × 74ACT157, 7 × 74ACT541 (writing it)</td>
<td>128 translations, looked up in every cycle.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#9f1239;border:2px solid #9f1239;border-radius:3px"></span></td>
<td><b>Faults</b></td><td>GALs FAULTA, FAULTB, FAULT2</td>
<td>Decide whether the access is allowed, and report a fault or a bus error with its cause.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#be185d;border:2px solid #be185d;border-radius:3px"></span></td>
<td><b>Bus cycle</b></td><td>6 × 74HCT157 and 4 × 74ACT541 (the physical address); GAL STROBE; 4 × 74HCT541 (the store data)</td>
<td>Put the address, strobes, byte enables and store data on the bus.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#4d7c0f;border:2px solid #4d7c0f;border-radius:3px"></span></td>
<td><b>Load steering</b></td><td>GAL STEER; 8 × 74HCT253, 4 × 74HCT257</td>
<td>Move a loaded byte or halfword to the bottom of R and extend it.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#a16207;border:2px solid #a16207;border-radius:3px"></span></td>
<td><b>Control registers</b></td><td>TLBHI, TLBLO, ASID, BADADDR: 74ABT377 and 74HCT377 registers, 74HCT157 multiplexers</td>
<td>The memory system's registers, which the operating system reads and writes.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#4b5563;border:2px solid #4b5563;border-radius:3px"></span></td>
<td><b>R's sources</b></td><td>3 × 74HCT138; 20 × 74HCT541</td>
<td>Put MAR, BADADDR and the control registers on R when the microcode asks.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#6d28d9;border:2px solid #6d28d9;border-radius:3px"></span></td>
<td><b>Lock and arbiter</b></td><td>GALs LOCKG, ARB; 74HC05</td>
<td>Decide which card may use the bus; keep it for the two halves of a <code>SWAP</code>.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#78716c;border:2px solid #78716c;border-radius:3px"></span></td>
<td><b>Glue and pull-ups</b></td><td>74HCT08, 74HCT00, 74HCT32; 10k networks</td>
<td>Small gates; hold idle lines at a safe level.</td></tr>
</tbody>
</table>

In all: **130 chips**, 8 of them GALs; 270 parts.

## 4. MAR and the shadow PC

**MAR**, the memory address register, holds the address of the access. Bits 31 to 2 are eight 74F161 counters; bits 1
and 0 are in GAL MMUCTL. At the commit, as the microword says, MAR:

- **loads from R**: an address the CPU has worked out, for a load or store;
- **loads from the shadow PC**: the next instruction's address, for the next fetch;
- **counts up by 4**: for the one instruction (`LI32`) whose value is in the word after it.

**The shadow PC** is a second set of eight 74HCT161 counters. It loads and counts at exactly the same moments as the CPU
card's own PC, so it always holds the same value. Why keep a copy here? Because every instruction ends by setting MAR
to the PC for the next fetch, and if the PC had to travel over R to get here, that would cost a cycle on every
instruction. With the copy, "MAR ← PC" is a local move.

If the CPU card aborts a cycle (it cancels everything a cycle would change when something goes wrong), it also gates
off these commands on the local link, so neither MAR nor the shadow PC changes.

## 5. Translation: the TLB

**The address space.** A 32-bit address reaches 4 GiB. The P32W divides it in two:

*Picture to come: the 4 GiB address space as a tall bar: the lower half (`0x0000_0000` to `0x7FFF_FFFF`) where user
programs live, translated page by page through the TLB; the upper half (`0x8000_0000` and above) for the operating
system and the device registers, where user mode may not go. Beside it, supervisor mode's view: every address used as
it is, untranslated.*

- **In user mode**, every access to the lower half is **translated** through the TLB. An access to the upper half is a
  **privilege fault**: a program may not touch the operating system or the devices directly.
- **In supervisor mode**, nothing is translated: the virtual address is the physical address.

**The TLB** has **128 entries** in two halves of 64: one for instruction fetches and one for data. Each half is
**direct-mapped**: a page can only ever be in one entry, chosen by the lowest 6 bits of its page number. An entry
holds:

*Picture to come: one TLB entry as a coloured strip of 51 bits: the virtual page number (20 bits), the ASID (8), the
physical page number (20), and the three bits V, W, X.*

| Bits | Field | Meaning |
|---|---|---|
| 0–19 | VPN | the virtual page number this entry is for (its tag) |
| 20–27 | ASID | which process it belongs to (the address space ID) |
| 28–47 | PFN | the physical page it maps to |
| 48 | V | valid: the entry means something |
| 49 | W | writable: stores are allowed |
| 50 | X | executable: instructions may be fetched from it |

The ASID lets the TLB hold pages of several processes at once. The operating system sets the ASID register to the
running process's number at every switch, and an entry only matches if its ASID agrees.

The entries live in **seven CY7C199 static RAMs** side by side (51 of their 56 bits used). Their address is just 7 bits:
the 6-bit index and which half.

**A lookup** happens in every cycle:

1. `MAR[17:12]` (the bottom 6 bits of the page number) and "is this a fetch?" address the TLB RAMs, which put out one
   entry.
2. **Four 74F521 comparators** (each compares two 8-bit numbers for equality) check that the entry's VPN equals MAR's
   page number and its ASID equals the ASID register. GAL LOCKG combines their answers into **`MATCH`**.
3. Five 74HCT157 multiplexers choose the physical page: the entry's PFN in user mode, or MAR's own page number in
   supervisor mode. Bits 11 to 2, the place inside the page, come from MAR either way.

**Filling the TLB** is the operating system's job, not the hardware's. When a translation is missing, the card raises a
**TLB miss** fault; the operating system's handler finds the page in its own tables, writes it into TLBLO, and runs the
`TLBW` instruction to store the entry. That keeps the hardware small: there is no circuit that reads page tables.

**How `TLBW` writes the entry.** Like the CPU card's registers, the TLB is written late. At `TLBW`'s commit GAL MMUCTL
notes "a write is pending". In the next cycle the TLB RAMs' index switches from MAR to TLBHI's, their outputs turn off,
seven 74ACT541s drive the new entry from TLBHI and TLBLO onto their data pins, and the CPU card's write strobe `-WSTB`
writes it. Borrowing the TLB for that cycle costs nothing: the next cycle is always a fetch in supervisor mode, which
is not translated.

## 6. Checking the access: faults

Three GALs decide, in a fixed order, whether the access goes ahead. The order matters: the first problem found is the
one reported.

| Order | Problem | Cause reported | What happens next |
|---|---|---|---|
| 1 | **misaligned**: a halfword at an odd address, or a word not at a multiple of 4 | MISALIGNED | the operating system reports an error to the program |
| 2 | **user mode reaching the upper half** | PRIVILEGE | likewise |
| 3 | **TLB miss**: no matching, valid entry | TLBMISS (fetch, load or store) | the operating system fills the TLB and runs the instruction again |
| 4 | **protection**: a store to a page without W, or a fetch from a page without X | PROTECT | the operating system decides: an error, or, for a page shared after `fork`, a private copy (copy-on-write) |
| 5 | **bus error**: the bus cycle ran and no card answered | BUSERROR | the operating system reports an error, or the kernel learns a card is missing |

- **GAL FAULTA** looks at the kind of access, its size, MAR's lowest bits, MAR's top bit and the mode. It finds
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

Meanwhile the CPU card aborts the cycle and starts its trap sequence. Because nothing else changed, the instruction can
simply run again once the handler has fixed things.

## 7. The bus cycle

When `BUSCYC` is up, the card puts the cycle on the bus:

- **The address**, `A2`–`A31`, through four 74ACT541 drivers: the physical page and the place in the page.
- **The strobe**, from GAL STROBE: `-MRD` for a fetch or a load, `-MWR` for a store, `-IACK` for an interrupt
  acknowledge (section 9).
- **The byte enables**, `BE0`–`BE3`, also from GAL STROBE, from the size and MAR's two lowest bits: one lane for a byte,
  two for a halfword, all four for a word.
- **For a store, the data**, through four 74HCT541s from R. The CPU card has already copied the bytes into every lane
  they might go to, so the data is right whichever lanes the byte enables pick.

**The answer.** The card at that address pulls `-ACK` low within the first clock. A slow card also pulls `-WAIT`; then
FAULT2 raises **`STALL`**, the CPU card holds back its commit, and the same microcycle repeats until `-WAIT` lets go.

*Picture to come: the timing of a load across one microcycle. Rows: the commit (`CCLK`); MAR; the TLB entry; `MATCH`
and `BUSCYC`; `A2`–`A31` and `-MRD`; `-ACK`; `D0`–`D31`; R. The times of the table below marked. A key for a single line,
a band (several lines), the shading for "not yet valid", and the middle line for "nobody driving".*

| Step | About, after the commit |
|---|---|
| MAR valid | 25 ns |
| the TLB entry out of its RAMs | 40 ns |
| the comparison, `MATCH`, and FAULTB's `BUSCYC` | 90 ns |
| the address and strobe on the bus | 110 ns |
| the memory card's data on the bus | about 200 ns |
| the data steered onto R | about 220 ns |
| the CPU card takes R at the next commit | 333 ns |

The fault decision before the strobe is the tightest part. The static timing check ([timing](timing.md)) times every
path of the card as wired against the datasheets, and every path meets 3 MHz at the worst case.

## 8. Load steering

The data comes back from memory in the lanes it was read from. A byte at an address ending in `01` arrives in lane 1,
on `D8`–`D15`. But the CPU wants a loaded byte at the **bottom** of the register, bits 7 to 0, with the bits above
filled in. So **GAL STEER** sets up multiplexers onto R:

| R's bits | Come from | Through |
|---|---|---|
| 7–0 | the addressed lane: any lane for a byte, lane 0 or 2 for a halfword, lane 0 for a word | four 74HCT253 (dual 4-to-1 multiplexers) |
| 15–8 | the next lane for a halfword or a word, or the fill for a byte | four 74HCT253 |
| 31–16 | lanes 2 and 3 for a word, or the fill | four 74HCT257 |

**The fill** is 0 for an unsigned load. For a signed load it is a copy of the value's top bit (bit 7 of a byte, bit 15
of a halfword), so that a negative number stays negative in 32 bits. STEER reads that bit back from R itself.

*Picture to come: the four lanes of the data bus at the top and R's four bytes at the bottom, with the steering drawn for
a signed byte load from an address ending in `01`: lane 1 drawn down to R's byte 0, and R's bit 7 copied across bytes
1, 2 and 3.*

**Example.** `LB r1, 0(r2)` (load byte, signed) with `r2` = `0x0040_1001`, and the byte there `0xF4`:

1. The byte enables select lane 1 only (`BE1`).
2. The memory card puts the word on the bus; lane 1 (`D8`–`D15`) carries `0xF4`.
3. STEER sends lane 1 to R's bits 7–0: `0xF4`. Its top bit is 1, so the fill is 1s.
4. R carries `0xFFFF_FFF4` (−12), and the CPU card writes it into `r1`.

## 9. Interrupts: the acknowledge cycle

When the CPU takes an interrupt, it needs to know which device asked. Its microcode asks this card for an
**acknowledge cycle**: a bus cycle like a read, but with `-IACK` low instead of `-MRD`, and the interrupt level on
address lines `A4`–`A2`. The card driving that level answers with `-ACK` and puts its **vector** (a number naming the
device) on `D0`–`D7`.

The steering puts the vector into R's bits 15 to 8, with MAR's value in the other bytes, and the microcode stores that
into the CAUSE register. If no card answers, that is not a bus error: 10k pull-ups on `D0`–`D7` make the vector read
`0xFF`, and the operating system asks the cards' status registers instead.

## 10. The control registers

The operating system reads and writes four registers on this card through the instructions that move control
registers:

| Register | Holds | Written by |
|---|---|---|
| **TLBHI** | a page number, the fetch-or-data bit, an ASID: the "which page" half of a TLB entry | the operating system, or a TLB fault (section 6) |
| **TLBLO** | the physical page and V, W, X: the "where to" half | the operating system |
| **ASID** | the running process's number | the operating system, at every process switch |
| **BADADDR** | the address that last faulted | a fault |

Each is a set of 74ABT377 or 74HCT377 registers, with 74HCT541 buffers to put it on R when read.

## 11. Sharing the bus: the arbiter and the lock

The disk card can copy data to and from memory by itself (DMA, direct memory access), and the debug card can borrow
the bus. Only one card may be master at a time, so **GAL ARB** on this card is the **arbiter**.

*Picture to come: slots 0 and 3 to 9 each with a request line into GAL ARB and a grant line out of it; the priority
order drawn as a ladder: slot 0, then 9, 8, … 3; the CPU's own access shown entering by the side.*

- Each slot from 3 to 9, and slot 0, has its own pair of wires: **`-BREQ`** (a request in) and **`-BGNT`** (a grant
  out). A 10k pull-up holds an empty slot's request off.
- At each rising edge of `CLK`, if no grant is out and the bus is not locked, the arbiter grants the most urgent
  request: **slot 0 first**, so the debug card can always get in, **then the highest-numbered slot**.
- The master keeps the bus as long as it holds its request. When it lets go, its grant drops at the next edge.
- While another card has the bus, this card's address drivers, strobes and store data are all off the bus. If the CPU
  wants memory meanwhile, FAULT2 raises `STALL`, and the CPU waits.

**The lock.** The `SWAP` instruction reads a word and writes a new one in its place, and no other master may come
between the read and the write (that is what makes it safe for two processes sharing a lock in memory). GAL LOCKG
holds **`LOCKED`** from the read's commit to the write's, and a 74HC05 puts it on the bus as `-LOCK`. While `-LOCK` is
low, the arbiter grants nothing.

## 12. A worked example: a load, end to end

`LW r1, 8(r2)` in user mode, with `r2` = `0x0040_1230`, running in process 5 (ASID = 5), whose page `0x00401` is mapped to
physical page `0x00123` (writable, not executable) and is in the TLB.

*Picture to come: the address `0x0040_1238` as a coloured strip (page number `0x00401`, index bits `000001`, place in
page `0x238`), followed through the TLB entry, the comparators, the fault GALs and out onto the bus as `0x0012_3238`,
each step in its area colour.*

1. **The commit before.** The CPU card's address adder works out `r2` + 8 = `0x0040_1238`, and MAR takes it from R.
2. **The lookup.** The page number is `0x00401`; its bottom 6 bits, `000001`, are the index. It is a load, so the data
   half of the TLB is used. Entry 1 comes out: VPN `0x00401`, ASID 5, PFN `0x00123`, V = 1, W = 1, X = 0.
3. **The comparison.** The VPN matches MAR's page number and the ASID matches the ASID register: `MATCH`.
4. **The checks.** A word at an address ending in `00`: aligned. User mode, lower half: allowed, translated. Valid, and
   a load needs neither W nor X. No fault: **`BUSCYC`**.
5. **The bus cycle.** The physical address is the PFN with the place in the page: `0x0012_3238`. It goes onto
   `A2`–`A31` with `-MRD` and all four byte enables.
6. **The answer.** The memory card holding window 0 (the bottom 16 MiB) answers with `-ACK`, and its RAM chips put the
   word on `D0`–`D31`.
7. **The steering.** A word: all four lanes pass straight through to R.
8. **The commit.** The CPU card takes R for `r1`.

**Had the page not been in the TLB**, FAULTB would have reported TLBMISS (load) in step 4, `BUSCYC` would have stayed
low and no bus cycle would have run. At the commit, BADADDR would have taken `0x0040_1238` and TLBHI the page `0x00401`
with ASID 5, and the CPU card would have aborted the load and entered its trap.

## 13. With no CPU card

The debug card can run the machine with the CPU card pulled out. Then nothing drives the local link's commands, so a
10k network (RN3) pulls the important ones to 0: no register is put on R, no bus cycle starts, and there is no commit.

## 14. How it was checked

The card has not been built. Its design was checked in these ways (details on [the MMU / data card](mmu-card.md)):

- every GAL's equations against its specification, for every input; the fault GALs against the emulator's own
  translation routine, so the order of the checks is proved the same;
- the netlist's electrical checks;
- **the card as wired, together with the gate-level CPU card**, runs the test programs, with the state after every
  instruction identical to the instruction-level emulator's and the cycle count identical to the microcode emulator's;
- the static timing check above;
- **the arbiter with a real DMA master**: the card's summary lists the arbiter, the lock and `STALL` as not exercised
  by its own simulation. The later simulation of the whole backplane (`generators/sim_backplane.py`, D152) runs every
  card's netlist together, and its test program ends with a DMA by the disk card through this card's arbiter.
