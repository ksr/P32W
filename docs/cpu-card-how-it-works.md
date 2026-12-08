# CPU card: how it works

The CPU card is the P32W's processor: the part that reads instructions and carries them out. It holds the 32
registers, the arithmetic, the program counter and the decoding of instructions, all built from ordinary logic chips,
programmable logic chips and memory chips. The CPU card never reads or writes memory itself. The MMU/data card in the
next slot does that for it, and the two are joined by wires of their own, the **local link**.

This page explains the card with pictures, for a reader who knows 74-series logic but has never seen the P32W. For
more detail:

- the full theory of operation, block by block and signal by signal, is on
  [the CPU card: theory of operation](cpu-card-theory.md);
- a summary of the card, with its parts block by block and how the design was checked, is on
  [the CPU card](cpu-card.md);
- how data moves through the processor is described in [the microarchitecture](microarch.md), and the instructions it
  runs are listed in [the instruction set](isa-v0.md).

**How the card stands today.** The card is designed, its board is laid out and routed, and its design has been checked
in simulation, but it has not been ordered or built. Every time on this page is calculated from the parts' datasheets;
none has been measured. What is still open is listed at the end, in "What is not yet confirmed".

![The CPU card standing in the machine, bus connectors at the bottom and the front edge with its lamps and buttons at
the top. Each chip is tinted in its area's colour from the key below it (the same colours as the table in section 4);
chips of one colour work together but do not sit together](images/cpu-card-render-tinted.png)

## 1. Where the card sits in the machine

**Conventions.** Two things to know before the first signal name:

- A signal whose name starts with a dash, such as `-RES`, is **active-low**: it does its job at 0 V. Inside the card a
  name ending in `_N`, such as `ABORT_N`, means the same. (`-CLK` is the one exception in spirit: it is simply `CLK`
  turned upside down, high when `CLK` is low.)
- Numbers in hexadecimal are written `0x1012_3000`; the underscore only groups the digits. `IR[31:24]` means bits 31
  down to 24 of the IR.

The P32W is a 32-bit computer built from ordinary logic chips on large cards (366.7 mm tall and 340 mm deep, a size
used in industrial card racks, where it is called 9U). The cards stand in a **backplane**: a board that lies flat in
the frame and carries the same set of wires, **the bus**, to every card.

![The ten slots of the backplane with the cards standing in them: debug, CPU (outlined heavily), MMU/data, two
memory cards, I/O, disk, video and two free slots. The local link joins slots 0, 1 and 2 only. The CPU card has only
control arrows to the bus (the clock and reset out, the interrupts in); the MMU/data card drives the address and the
data](images/cpu-card-in-the-machine.svg)

- **The CPU card** (slot 1) runs the program.
- **[The MMU/data card](mmu-card-how-it-works.md)** (slot 2) does all the memory work for the CPU. It holds the memory
  address and translates it: its MMU (memory management unit) turns the addresses a program uses into the real
  addresses of the memory chips. It runs the **bus cycle**, which is one read or one write on the bus. And when a
  program reads one or two bytes, it moves them to the right place in the 32-bit result.
- **The local link** joins the CPU card and the MMU/data card. It uses the third connector, J3, and is wired only
  between slots 0, 1 and 2, so the debug card is on it too. Its signals are in the table below.
- **The other cards** ([memory](mem-card-how-it-works.md), [I/O](io-card-how-it-works.md),
  [disk](disk-card-how-it-works.md), [video](video-card-how-it-works.md)) are on the bus, which runs through
  [the backplane](backplane-how-it-works.md). A program reaches the I/O, disk and video cards the same way as memory:
  through the MMU/data card, at addresses of their own. The CPU card never drives the bus's address or data lines. It
  drives three bus lines that every card uses: the clock `CLK`, the inverted clock `-CLK` and the reset `-RES`. With
  its CLOCK jumper fitted it also pulls a fourth, `-FAST`, low (section 5). It listens to the eight interrupt lines,
  `-IRQ0`–`-IRQ7`.
- **[The debug card](debug-card-how-it-works.md)** (slot 0) can record every bus line and the local link, run bus
  cycles itself, and, with the CPU card removed, take the CPU's place on the local link.
- **Who may use the bus** is decided by the arbiter on the MMU/data card. When another card (the disk card copying to
  memory, say) has the bus, the MMU/data card holds the CPU card back with `STALL` until it is free again.

**The local link.** These are the wires between the CPU card and the MMU/data card:

| Signals | From | What they carry |
|---|---|---|
| `LR0`–`LR31` | either | the CPU card's result bus R (section 2): addresses and store data out, loaded data in |
| `MEM0`–`MEM2`, `SIZE0`, `SIZE1`, `SIGNED` | CPU | what this cycle needs from memory (nothing, fetch, load, store, …), and a load or store's size and sign |
| `RSRC0`–`RSRC3`, `RDST0`–`RDST2`, `CRSEL0`–`CRSEL2` | CPU | who drives R this cycle and who takes it at the commit (the MMU/data card reads both, for its own registers), and which of its control registers |
| `PCINC`, `MARPC`, `MARINC` | CPU | keep the MMU/data card's copy of the PC in step; set its memory address register to the next instruction's address |
| `CCLK`, `-WSTB`, `SUPER`, `TLBW`, `LOCKREQ` | CPU | the commit and write-strobe clocks; the mode; two memory-system commands |
| `STALL` | MMU/data | hold the commit: another card has the bus, or a slow card asked for more time (`-WAIT` on the bus) |
| `FAULT`, `FC0`–`FC3` | MMU/data | the access was refused, or no card answered (a bus error), and why |
| `-CPUIN`, `-MMUIN` | each | "this card is fitted", for the debug card |

**The connectors.** Each card has three 96-pin connectors (DIN 41612) along its bottom edge: J1 (the bus cycle:
address, data, strobes), J2 (the clock, reset, interrupts, and the requests and grants of the arbiter) and J3 (the
local link in slots 0 to 2; only power in the other slots). The CPU card uses J2 and J3. From J1 it takes only power.

**Words this page uses.** Other terms are explained where they first appear.

- **The chips.** Most are 74-series logic. The letters after "74" name the family: the same logic functions made in a
  different way. 74HCT and 74ACT are the everyday families here; 74F and 74ABT are faster and are used where time is
  short; 74LVC works at 3.3 V. A **GAL** is a small programmable logic chip: its logic is a set of equations burned
  into it, and each GAL on the card is named after its job (GAL CLKGEN makes the clock). The **U numbers** in the
  pictures (U19, U162) are the chips' references, printed beside them on the board.
- **Microcode** is the CPU's inner program. Each machine instruction (`ADD`, a load, a branch) is carried out as a
  short sequence of steps. Each step is one **microword**: a row of 56 bits, divided into groups called **fields**;
  each field controls one part of the card (which register to read, what the arithmetic does, where the result goes).
- A **microcycle** is the time during which one microword controls the card: 333 ns at the normal 3 MHz. The bus
  clock `CLK` ticks once per microcycle, so a bus cycle normally fits in one microcycle.
- The **commit** is the clock edge that ends every microcycle. At that edge, and only then, every destination the
  microword named takes its new value. Until the commit, nothing the microword asked for has happened. (One thing
  finishes later on purpose: a register's new value is kept in holding registers at the commit and written into the
  register RAMs early in the next cycle, section 8.)
- A **register** on this page is one of the card's 32 stores for a 32-bit value. The program sees sixteen, `r0`–`r15`;
  the other sixteen are for the microcode and the operating system. A few other places that hold a value are named
  registers too (the instruction register, the pipeline register, the memory address register); each is always named
  in full. A **holding register** is a chip that holds a value until it is needed: a 74ACT574, say, which is eight
  flip-flops that take their inputs at a clock edge. (Such chips are often called latches, but a latch, strictly, is a
  chip whose outputs follow its inputs while it is enabled, such as the 74ACT573; this card has none.)
- **Bus** has two meanings on this page: the **backplane's bus** (between cards), and the CPU card's **three internal
  buses**, A, B and R (section 2), which are 32 wires each on the card itself. **Word** means 32 bits of data; a step
  of microcode is always a **microword**.

## 2. The idea: three buses and one edge

The picture below is a map of the card. Each box has its own section later.

![The block diagram: the sequencer, the control store and the clock along the top; the microword's fields as a red
rail to every block, and SEQ and COND back to the sequencer; the registers driving buses A and B, the PC driving A and
the immediate unit driving B; the ALU, the address adder and the comparator reading A and B; the ALU, the address
adder, the store data, the status and the zero-fill buffers driving R; R feeding back into the registers, the PC, the
IR, the store data and the status, and running off the card as the local link](images/cpu-card-block-diagram.svg)

The card is built around **three 32-bit buses**:

| Bus | Carries | Who can drive it | Who reads it |
|---|---|---|---|
| **A** | the first operand | a register; the PC | the ALU, the address adder, the comparator |
| **B** | the second operand | a register; the immediate unit (a number taken from the instruction) | the ALU, the address adder, the comparator, the store data |
| **R** | the result | the ALU, the address adder, the store data, the status registers, the zero-fill and LUI buffers, the MMU/data card (loaded data) | the registers, the PC, the IR, the store data, the status; the MMU/data card |

R is the same 32 wires as the local link's `LR0`–`LR31`: the result bus runs straight off the card to the MMU/data
card. So a value loaded from memory arrives on R as if it were a result, and an address that the CPU has calculated
leaves the card on R.

In every microcycle the microword chooses **one source for each bus**. Decoders turn each choice into a single
**enable** (a line that switches one chip's outputs on), so two sources can never drive a bus together. Each bus also
has 10k **pull-down** resistors, which hold a line at 0 V whenever nothing drives it, so a bus that nobody drives
reads 0 instead of some random value.

**One commit edge.** Every microcycle works the same way: the microword sets up the sources and the functions, values
flow through the buses and the logic, and at the end, **on one clock edge (the commit)**, every destination the
microword named takes its new value. That single edge is what makes the card easy to reason about. A cycle that goes
wrong can be cancelled before the commit, and then nothing has changed at all (section 9).

## 3. One instruction, start to finish

**The instruction's layout.** Every P32W instruction is 32 bits, and every field is always in the same place: the
**opcode** (which instruction it is) in bits 31–24, then three 4-bit register numbers, **field A**, **field B** and
**field C**, or an immediate number (a number written in the instruction itself).

![The instruction ADD r1, r2, r3 = 0x1012_3000 as 32 bits: the opcode 0x10 in bits 31-24, field A = 1, field B = 2
and field C = 3 in the next three groups of four, and twelve bits that must be zero](images/cpu-card-instruction.svg)

The letters are easy to mix up, so this page always writes "field A" for the instruction's field and "bus A" for the
bus. For an instruction such as `ADD r1, r2, r3`, field A names the destination (`r1`), and fields B and C the two
sources: field B's register goes onto **bus A**, field C's onto **bus B**.

**`ADD r1, r2, r3`** takes three microcycles, one microword each:

1. **FETCH.** The MMU/data card reads the instruction from memory; it arrives on R. At the commit the IR (the
   instruction register) takes it, and the PC (the program counter, the address of the next instruction) counts on
   by 4.
2. **Step 1.** The register named by field B (`r2`) goes onto bus A, and the one named by field C (`r3`) onto bus B.
   At the commit the ALU (the arithmetic unit) takes them and starts to add.
3. **Step 2, the last.** The ALU's sum goes onto R, and the write is set up for the register named by field A (`r1`).
   At the commit the sum is kept for `r1`, and the next microword is the next instruction's FETCH.

Section 12 follows this instruction, a load and a branch cycle by cycle, with the details the sections between need.

## 4. The card at a glance

The picture at the top of the page shows the board with every chip tinted in its area's colour. An area is a group of
chips that work together, not a region of the board: its chips are scattered among those of the other areas. The
colours below are the areas' colours in the render, the block diagram and the other pictures of the card's parts.
(Pictures of signals use a second set of colours for kinds of line: blue for addresses, green for data, red for
control.)

<table>
<thead><tr><th>Colour</th><th>Area</th><th>What it does</th></tr></thead>
<tbody>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fce7f3;border:3px solid #be185d;border-radius:3px"></span></td>
<td><b>Clock and front panel</b></td>
<td>Makes the card's clock signals, the bus clock and the reset. Stops the clock for single-stepping, after a HALT and during a WAIT. Reads the buttons and switches at the front edge.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fef08a;border:3px solid #a16207;border-radius:3px"></span></td>
<td><b>Microcode</b></td>
<td>Holds the 56-bit microwords, and chooses the next one each cycle.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#eedfd0;border:3px solid #78350f;border-radius:3px"></span></td>
<td><b>Instruction decode</b></td>
<td>Holds the instruction; checks that it exists and is allowed in this mode.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ccfbf1;border:3px solid #0f766e;border-radius:3px"></span></td>
<td><b>Registers</b></td>
<td>The 32 registers. In every cycle two can be read and one written.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ffedd5;border:3px solid #c2410c;border-radius:3px"></span></td>
<td><b>Arithmetic</b></td>
<td>All the calculating: the ALU, the program counter, the numbers taken from the instruction, the addresses for loads and stores, and the comparison of bus A with bus B for branches.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ede9fe;border:3px solid #6d28d9;border-radius:3px"></span></td>
<td><b>Status and interrupts</b></td>
<td>Supervisor or user mode; which interrupts may interrupt; what caused a trap.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#f3f4f6;border:3px solid #4b5563;border-radius:3px"></span></td>
<td><b>R glue and store data</b></td>
<td>Picks who drives R and who takes it; cancels a cycle's effects when it is aborted. Holds the value that a store writes to memory.</td></tr>
</tbody>
</table>

In all the card has 429 parts, of which 195 have a U number: 35 GALs, 9 flash chips, 8 static RAMs, the two clock
oscillators, the ALU module with its 3.3 V regulator, and ordinary logic chips. The parts of each area, chip by chip,
are listed on [the CPU card](cpu-card.md).

## 5. The clock: eight phases

A 24 MHz oscillator drives **GAL CLKGEN**, which divides it by eight. So each microcycle has **eight phases** of
41.7 ns each; together they last 333 ns, which is 3 MHz. Every clock signal on the card comes out of CLKGEN and
changes only on an edge of the oscillator, so they all stay in step and none can produce a stray short pulse.

![One microcycle as eight phases of the 24 MHz oscillator: CLK high in phases 0-3; CCLK rising as phase 0 starts
(the commit, left out when the clock is held) and high in phases 0-3; WPH, the registers' write window, high in phases
0-2; -WSTB low in phase 1; the register RAMs writing in phases 0-2 and reading for buses A and B in phases
3-7](images/cpu-card-clock.svg)

| Phase | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| `CLK`, the bus clock | high | high | high | high | low | low | low | low |
| the commit, `CCLK` | **rises** | | | | | | | |
| the registers (`WPH`, the write window, is high in 0–2) | write window | **write** | write window | read | read | read | read | read |

- **The commit** (`CCLK` rising) is at the start of phase 0. It ends one microcycle and starts the next.
- **The bus clock** `CLK` is high in phases 0–3. The CPU card sends it, and `-CLK`, to every card on the bus. `CLK`
  keeps running even while the commit is held.
- **The registers are written in phases 0–2 and read in phases 3–7** (section 8).

**Holding the clock.** If CLKGEN leaves the commit edge out, nothing takes a new value, and the next microcycle is a
repeat of this one with the same microword. CLKGEN leaves it out when the MMU/data card raises `STALL` (another card
has the bus, or a slow card asked for more time), and when **GAL PANEL**, which handles reset and the front-edge
controls, raises `HOLD`: the front edge's STEP switch is set, the machine has halted, or a WAIT instruction is waiting
for an interrupt (section 11). Running the same microword twice is harmless: it computes the same thing again.

**The faster clock.** With the CLOCK jumper (JP1, at the bottom of the card beside J3) fitted, **GAL CKSEL** (which
chooses the clock source) takes a 32 MHz oscillator instead of the 24 MHz one. There are still eight phases, but a
microcycle now lasts 250 ns (4 MHz). The jumper also pulls the bus line `-FAST` low; the I/O card reads it, so that its
timer still ticks at 1 MHz. With parts of typical speed the design has room to spare at 3 MHz, and should work at
4 MHz with about 20% to spare; whether it meets 3 MHz with every part as slow as its datasheet allows is being checked
again (section 15). Move the jumper only with the power off.

*Corrected 2026-12-08 (D157): the timing pass now times every path; with every part at its slowest, 182 endpoints fail at 3 MHz, up to 88 ns late (memory reads, mostly the fetch), and the fastest such clock is 2.37 MHz. With typical parts 3 MHz passes; 4 MHz does not (16.5 ns short). Ken chose faster parts on the read path (D162): with them 3 MHz passes at worst case again, with 3% in hand, and 4 MHz with typical parts, with 14% in hand.*

## 6. The microcode and the sequencer

### 6.1 The control store

The microwords live in the **control store**: **seven flash chips** (SST39SF010A; flash is memory that keeps its
contents without power), one byte of the 56-bit microword in each. Their outputs go into seven 74ACT574 chips,
which together are called the **pipeline register**. It takes the microword at the commit. So the microword in
control of a cycle is the one the flash chips looked up during the cycle before.

The microword's fields fall into five groups:

| Group | What they choose |
|---|---|
| the buses | who drives bus A, bus B and R; who takes R at the commit |
| the registers | which register each RAM port uses: one named by a field of the instruction, the stack pointer, or a fixed register |
| the arithmetic | whether the ALU starts (the field `ALUGO`) and what it does; what the immediate unit makes; the address adder's offset |
| memory | the memory cycle for the MMU/data card (fetch, load, store, …); stepping the PC (`PCINC`); loading the memory address register from the PC (`MARPC`) |
| what next | the next step, the end of the instruction (`SEQ`), or a trap; the condition to test (`COND`); mode changes |

The full list of fields is on [the CPU card: theory of operation](cpu-card-theory.md).

### 6.2 The microaddress: how an instruction finds its microcode

The flash chips are addressed by a **14-bit microaddress**:

![The 14 microaddress bits for ADD's step 2 with the condition false: bit 13 USEQ = 0 (an instruction, not an internal
sequence), bits 12-5 the opcode 0x10, bits 4-1 the step 2, bit 0 the condition 0; as one number,
0x0204](images/cpu-card-microaddress.svg)

So every opcode owns **16 steps**, and every step has **two microwords**: one used when the condition is false, one
when it is true. A step that tests nothing has the same microword in both. Step 0 of every opcode is the same
microword, **FETCH**, which reads the next instruction. When bit 13 (`USEQ`) is 1, the "opcode" bits name one of the
card's **internal sequences** instead: RESET, TRAP and INTR (an interrupt).

### 6.3 Choosing the next microword

The sequencer's output goes straight to the flash chips' address lines. During each cycle:

1. The sequencer works out the next microaddress from the current step, the opcode and the condition.
2. The flash chips look up that microword (55 ns).
3. At the commit, the pipeline register takes it, and it controls the next cycle.

A decision made in a cycle (a branch's comparison, say) therefore picks the very next microword, with no cycle lost.
The sequencer is **GAL NEXT** with a small **microaddress register** (a 74HCT574) that remembers only the current step
and which sequence is running, so that NEXT can count on to the next step.

| This cycle | The next microword |
|---|---|
| reset | the RESET sequence, step 0 |
| a trap is being entered | the TRAP sequence, step 0 |
| an interrupt is being taken | the INTR sequence, step 0 |
| the microword's `SEQ` field says NEXT | the same instruction, the next step |
| the microword's `SEQ` field says END | step 0, FETCH |

The rows are in order of priority: reset first.

**The opcode bits of the microaddress come from one of three places**, chosen by four 74F153 multiplexers (a
multiplexer passes one of several inputs to its output): normally the IR; the internal sequence's number for RESET,
TRAP and INTR; and, **in the FETCH cycle, straight off R**. During FETCH the new instruction arrives from memory on R,
and the IR takes it only at the commit. If the sequencer waited for the IR, every instruction would cost one more
cycle. Instead it reads the opcode off R as it arrives, so step 1 can follow FETCH at once.

**The condition** (GAL COND) is bit 0 of the microaddress. It can be the comparison of bus A with bus B (equal, less
than, less than unsigned), whether a control register of the number named exists, or whether the MMU/data card raised
a fault. In the cycle that compares, it is the comparator's live output, so the answer chooses the very next
microword.

**What the RESET sequence does.** It writes 0 into register 0 and sets the PC and the memory address to 0, in
supervisor mode with interrupts off. The first instruction is then fetched from address `0x0000_0000`, which is the
boot ROM on the memory card in slot 3 (the [boot page](boot.md) follows the rest of the way to a running system).

## 7. Decoding an instruction

At FETCH's commit the instruction goes into the **IR** (four 74ABT377 chips). Then it is looked up in two small
tables held in flash chips:

- **The opcode table**, addressed by the opcode, says whether the opcode exists, whether it is allowed only in
  supervisor mode, which bits must be zero, and, for a load or store, its size (byte, halfword, word) and whether it is
  **signed** (whether a loaded byte or halfword is extended as a negative number). The size and sign go to the MMU/data
  card on the local link.
- **The control-register table**, for the instructions that read or write a control register, says whether a control
  register of that number exists, and which physical register holds it.

In step 1, **GAL DECODE** raises a **decode trap** if the opcode does not exist, if a bit that must be zero is not, or
if a supervisor-only instruction is run in user mode. The bits are checked by four 74HCT4002 chips: eight 4-input NOR
gates, seven of them used, each checking one group of two to four of the bits 0–23 for zero. Step 1 of the
instruction runs in the same cycle as the check; if the check fails, the cycle is aborted (section 9), so the step
does no harm.

## 8. The registers

The card has **32 physical registers**: the program's sixteen and sixteen more for the microcode and the operating
system.

![The 32 register addresses as a column: r0 to r15 for the program, EPC, CAUSE, BADADDR and VBR, the scratch
registers T0 to T7, the sink at 28, 29 and 30 unused, and r15 for supervisor mode at 31. Arrows: an instruction's
write to r0 goes to 28; in supervisor mode r15 is address 31](images/cpu-card-registers.svg)

| Address | Register |
|---|---|
| 0 | `r0`: always reads 0 |
| 1–14 | `r1`–`r14` |
| 15 | `r15` in user mode: the user's stack pointer |
| 16 | EPC (exception PC): where a trap or interrupt happened, to return to |
| 17 | CAUSE: why the trap happened, or the interrupting device's number |
| 18 | BADADDR (bad address): the address that caused a memory fault |
| 19 | VBR (vector base register): the address of the operating system's handler |
| 20–27 | T0–T7: the microcode's scratch registers |
| 28 | the sink: an instruction's write to `r0` lands here instead, and nothing reads it |
| 29–30 | not used |
| 31 | `r15` in supervisor mode: the operating system's stack pointer |

**Two read ports from one-port RAM.** Most instructions read two registers at once (`ADD r1, r2, r3` reads `r2` and
`r3`). A static RAM chip can be read at only one address at a time. So the card keeps the 32 registers in **two
copies**, each made of four CY7C199 RAM chips (each chip has 32,768 locations of 8 bits; the card uses 32 of them).
Copy A drives bus A and copy B drives bus B. Every write goes to both copies, so they always hold the same values.
Each copy has a **port**: the address it is read at.

**The late write.** A result is ready on R only late in its cycle, while the RAMs are busy being read for buses A and
B. There is no time left to write it in that cycle. So it is written in the **first three phases of the next cycle**,
before that cycle's reads:

1. At the commit, the **write registers** (holding registers) take three things: the value on R, the number of the
   register it is for, and a bit that says "write this cycle".
2. In phases 0–2 the RAMs' address lines switch to the write address, and the held value drives their data pins.
3. In phase 1 the write strobe `-WSTB` pulses. It pulses in every cycle; the RAMs' write enable `-WE` follows it only
   when the held bit says "write".
4. In phases 3–7 the address lines switch back to the read addresses, and the RAMs drive bus A and bus B.

![Two microcycles of eight phases each. In the first, ADD's last step, R carries r2 + r3 from about phase 4; the write
register holds step 1's "nothing to write", so -WE stays high although -WSTB pulses. At the commit the write register
takes r1's new value; in the second cycle, the next FETCH, the RAMs are at r1's address in phases 0-2 and -WE writes it
in phase 1. The next instruction arrives on R only in phase 5 of that cycle](images/cpu-card-late-write.svg)

Because the write is finished before the next cycle's reads start, an instruction can read a register that the
instruction before it has just written, and no extra wiring is needed to pass the new value round the RAMs. The cost
is that the reads begin only at phase 3, 125 ns into the cycle, and that is the main limit on the clock speed.

**Which register.** Each port takes its register number from a field of the instruction, or from the microword. A GAL
for each port (REGA, REGB, REGW) then applies three rules:

- register 15 in supervisor mode becomes 31, so each mode has its own stack pointer;
- an instruction's write to register 0 goes to 28, the sink, so `r0` stays 0 and no extra logic is needed to block
  the write;
- the microcode can name a register directly by its number (EPC, a scratch register), and that name passes the rules
  unchanged. This is how the RESET sequence writes the 0 into register 0 in the first place.

## 9. Cancelling a cycle: the abort

A decode trap, a fault reported by the MMU/data card, or reset **aborts** the cycle. **GAL EVENTS**, which watches for
everything that interrupts the normal flow, lowers `ABORT_N`. That switches off the decoder that chooses R's
destination, and blocks the memory commands on the local link. So at the commit nothing takes a new value: no register,
not the PC, not the memory address. The sequencer goes to the TRAP sequence instead, and the reason is kept in the
**cause register** (a holding register; it is copied into CAUSE later). Because the instruction has changed nothing, the
operating system can put the problem right (bring a missing page of memory in from the disk, say) and run the same
instruction again.

## 10. The arithmetic

### 10.1 The ALU module

The ALU is an **FPGA** (a chip whose logic is loaded from a file) on a **Tang Nano 20K** module. The FPGA runs at 3.3 V,
so it sits behind 74LVC574 holding registers, whose inputs can safely take the card's 5 V signals; the 3.3 V results
they pass back are high enough for the card's 74HCT and 74ACT inputs.

1. At the commit of a microword with `ALUGO`, eight 74LVC574s take bus A and bus B, and one more takes the 5-bit
   function and changes the level of a line called **GO**.
2. The FPGA sees GO change. It reads the two operands, computes, and writes the result into four result registers.
3. A later microword puts the result on R.

The slowest operation, a division, is allowed about 167 ns, half of the next cycle. The program inside the FPGA is
still to be written (section 15).

### 10.2 The address adder

A load or store needs an address: a register plus an offset from the instruction. Rather than use the ALU, which would
take an extra cycle, the card has its own **address adder**: eight 74F283 4-bit adders add the offset to bus A in the
same cycle in which the register is read. The offset can be the instruction's 16-bit number (sign-extended: its top
bit copied upward, so it can be negative), an 8-bit one, or the register on bus B multiplied by 1, 2, 4 or 8 (four
GALs, IDX0–IDX3, shift it). The sum goes onto R, and at the commit the MMU/data card usually takes it as the memory
address.

### 10.3 The comparator

Branches compare two registers. Waiting for the ALU would take a cycle, so ten GALs compare bus A with bus B directly:
eight GALs (CMP0–CMP7) compare four bits each, and two more (CMPH, CMPF) combine their answers. They give **equal**,
**less than** (signed) and **less than unsigned** in about 40 ns, and GAL COND puts the answer into bit 0 of the
microaddress.

### 10.4 The immediate unit and the PC

- **The immediate unit**, six GALs (IMM0–IMM5), puts numbers from the instruction on bus B: a 16-bit number
  sign-extended or zero-extended, shifted up 16 bits, or turned into a branch or jump distance (times 4, since
  instructions are 4 bytes); or the constants 4 and 0, which the microcode uses for its own sums. For `LUI` (load the
  upper half) and to fill the unused bytes of a short value with zeros, buffers in the R glue drive R directly.
- **The PC** is eight 74HCT161 counters holding bits 31–2 (instructions sit at multiples of 4, so bits 1 and 0 are
  always 0), with four 74HCT541 buffers that put it on bus A. It counts up by 4 at the commit when the microword says
  `PCINC`, and loads from R for a jump or branch. The MMU/data card keeps its own copy of the PC, the **shadow PC**,
  which counts and loads in step with it. So when an instruction ends, a microword with `MARPC` tells the MMU/data card
  to set its memory address register from the shadow PC: the next instruction's address is already on that card, and
  no cycle is spent sending it.

### 10.5 The store data

A store writes one, two or four bytes, which can land in any of the bus's four **byte lanes** (the four 8-bit parts
of the data bus). The **MDR** (memory data register, four 74HCT377 chips) holds the value, and multiplexers put
it on R with its bytes **repeated**: a single byte appears in all four lanes, a 16-bit halfword in both halves. The
MMU/data card's **byte enables** (one bus line per lane, saying which lanes a cycle uses) then pick the lanes that are
actually written. So the CPU card never needs to know the address's lowest bits.

## 11. Status, traps and interrupts

**GAL STATUS** holds four bits: **S** (1 in supervisor mode), **IE** (1 when interrupts are enabled), and **PS** and
**PIE**, the values S and IE had before the last trap. Entering a trap copies S and IE into PS and PIE, then sets
supervisor mode with interrupts off. The `RTE` instruction (return from exception, the processor's name for a trap or
interrupt) puts them back. Reset starts in supervisor mode with interrupts off.

A **trap** is the CPU stopping what it was doing to run the operating system's **handler**, its routine for that
event: for example because of an illegal instruction, a memory access that cannot be completed, or a program asking the
operating system for a service (a **system call**). An **interrupt** is the same, started by a device asking for
attention.

**The interrupt path:**

![The interrupt path in four steps: the eight -IRQ lines into the 74ACT574 synchroniser (sampled as -CLK rises), GAL
IMASK and its OR gates (is the level allowed?), the 74HCT148 priority encoder (the lowest level wins), and GAL EVENTS
(with GAL ANYP, which says whether any allowed request is waiting), which at the end of an instruction with interrupts
enabled sends the sequencer to INTR instead of FETCH](images/cpu-card-interrupts.svg)

1. A **74ACT574** samples `-IRQ0`–`-IRQ7` at the middle of each microcycle (when `-CLK` rises). A device's request can
   arrive at any time; sampling it on a clock edge means the rest of the card never sees it half-changed.
2. **GAL IMASK** holds a bit for each **level** (each of the eight lines), which the operating system sets: may this
   level interrupt? A gate for each level passes the request on only if its bit allows it. **GAL ANYP** says whether
   any request is still waiting after that.
3. A **74HCT148 priority encoder** gives the number of the most urgent request: the **lowest-numbered** level wins, so
   level 0, the timer, comes first.
4. At the end of an instruction (an END microword), with interrupts enabled and a request waiting, GAL EVENTS sends the
   sequencer to the INTR sequence instead of FETCH.

**The INTR sequence** saves the PC in EPC, and runs an **acknowledge cycle**. The level's number goes into the cause
register; the sequence passes it to the MMU/data card, which puts it on the bus and asks which card is interrupting at
that level. That card answers with a number, its **vector**, which goes into the CAUSE register. Then the PC is loaded
from VBR, the address of the operating system's one interrupt and trap handler, which reads CAUSE to see what happened,
and supervisor mode starts. **The TRAP sequence** is the same, without the acknowledge cycle: the cause register holds
the reason (a fault, a decode trap, a system call) until the sequence copies it into CAUSE.

**How a WAIT ends.** The `WAIT` instruction is a single END microword that holds the clock while no allowed interrupt
is waiting. When a request arrives, GAL EVENTS stops holding it; the END microword commits, and since it ends an
instruction, the interrupt is taken at once. (With interrupts disabled, the next instruction simply runs.)

## 12. A worked example: three instructions

In the tables each row is one microcycle of 333 ns, if nothing has to wait. The last column says what happens at the
commit that ends it.

![The three instructions as rows of cycle boxes with the commits between them. ADD: FETCH, step 1 (the ALU starts),
step 2 (the result held for r1), then r1 written in the next FETCH. LW: FETCH, step 1 (the address adder), step 2
(the MMU/data card loads), then r1 written. BEQ: FETCH, step 1 (the comparator), step 2 true (the ALU adds the PC and
the distance), step 3 (the target into the PC)](images/cpu-card-worked-example.svg)

**`ADD r1, r2, r3`** (`0x1012_3000`; 3 cycles, 1 µs):

| Cycle | Microword | What happens | At the commit |
|---|---|---|---|
| 1 | FETCH | The MMU/data card reads the next instruction from memory; it arrives on R. The sequencer takes the opcode, `0x10`, straight off R. | IR ← the instruction; PC ← PC + 4 |
| 2 | step 1 | Bus A = `r2` (field B), bus B = `r3` (field C). The microword tells the ALU to add. GAL DECODE checks the instruction. | the ALU's holding registers take bus A, bus B and ADD, and it starts |
| 3 | step 2, END | R = the ALU's result. The write port is set to `r1` (field A). `MARPC`: the MMU/data card's memory address register takes the shadow PC, the next instruction's address. | the result and `r1` held for the late write; next: FETCH |
| (4) | the next FETCH | In phases 0–2, `r1` is written. | |

**`LW r1, 8(r2)`**, load the word at `r2` + 8 into `r1` (3 cycles):

| Cycle | Microword | What happens | At the commit |
|---|---|---|---|
| 1 | FETCH | as for ADD | IR ← the instruction; PC ← PC + 4 |
| 2 | step 1 | Bus A = `r2`; the address adder adds 8; the sum goes on R | the memory address register (on the MMU/data card) ← `r2` + 8 |
| 3 | step 2, END | The local link says LOAD, word. The MMU/data card translates the address, runs the bus cycle, and puts the word on R, about 220 ns into the cycle. The write port is set to `r1`. | `r1` held for the late write |

In cycle 3 the MMU/data card runs a bus cycle; the bus's side of it is drawn on
[the backplane's page](backplane-how-it-works.md), section 3. The CPU card sees none of it. Either the word arrives on
R before the commit, or `STALL` holds the commit off, because a slow card has asked for more time or because another
card is using the bus.

If the load **faults** (its page is not in memory, say), the MMU/data card raises `FAULT` in cycle 3. The abort cancels
the write to `r1`, the cause is held in the cause register, and the next microword is the TRAP sequence. The saved PC
points at this same load, so it runs again once the operating system has dealt with the fault.

**`BEQ r1, r2, label`**, branch if `r1` equals `r2` (4 cycles if the branch is taken, 3 if it is not):

| Cycle | Microword | What happens | At the commit |
|---|---|---|---|
| 1 | FETCH | as for ADD | IR ← the instruction; PC ← PC + 4 |
| 2 | step 1 | Bus A = `r1` (field A), bus B = `r2` (field B); the comparator's "equal" goes straight into microaddress bit 0 | the next microword is step 2's "true" or "false" microword |
| 3 | step 2, true | Bus A = the PC, bus B = the branch distance; the ALU adds them | the ALU starts |
| 4 | step 3, END | R = the ALU's result, the target | the PC, the shadow PC and the memory address register ← the target |

If the branch is not taken, step 2's "false" microword ends the instruction after three cycles: it is an END with
`MARPC`, like ADD's last step.

## 13. The controls at the front edge

The front edge of the card (the edge farthest from the bus connectors, at the top when the card stands in the
machine) has the controls, each labelled on the board's printing. There are two ways to step the machine: a whole
microcycle or instruction at a time (the STEP button, with the RUN / STEP lever of S3), or one eighth of a microcycle
at a time (the CLOCK STEP button, with the CLOCK switch).

![The front edge drawn to scale, from the left: the RUN, HALT and POWER lamps (D1-D3), the RESET and STEP buttons
(S1, S2), the two-lever switch S3 (RUN / STEP, INSTR / MICRO), the CLOCK switch S4, the CLOCK STEP button S5, and the
ALU module U162 with its USB socket at the edge](images/cpu-card-front-panel.svg)

| Control | What it does |
|---|---|
| **RESET** button (S1) | resets the whole machine (`-RES` on the bus); so does the backplane's power-good line `PWROK` at power-on |
| **RUN / STEP** lever of S3 | RUN: the machine runs. STEP: the machine stands still and advances only when the STEP button is pressed |
| **STEP** button (S2) | one microcycle, or one whole instruction, per press |
| **INSTR / MICRO** lever of S3 | what one STEP press does: a whole instruction, or one microcycle |
| **CLOCK** switch (S4, RUN / STEP) and **CLOCK STEP** button (S5) | stop the oscillator itself and advance it one phase (one eighth of a microcycle) per press |
| **RUN** lamp (D1) | lit while the machine is running |
| **HALT** lamp (D2) | lit after a HALT instruction, until reset |
| **POWER** lamp (D3) | the card has +5 V |

The buttons are debounced by a resistor and capacitor into a 74HCT14 Schmitt-trigger inverter, so one press is one
clean edge. Nothing on the card needs a running clock to keep its contents, so the card can stand between steps for
as long as you like. The clock's speed is not set here: it is the CLOCK jumper's (section 5).

## 14. How fast, and why

At 3 MHz each cycle has 333 ns. The path with the least time to spare is the one a branch uses:

| Step | Time from the start of the cycle, about |
|---|---|
| the register reads start (phase 3) | 125 ns |
| bus A and bus B carry the two registers | 165 ns |
| the comparison and GAL COND, then the flash chips' 55 ns, then the time the pipeline register needs its inputs steady before the commit | 315 ns |

A program adds up the datasheet delays along every path of the card as it is wired ([timing](timing.md)). With
typical parts, every path is fast enough for about 4.9 MHz. With every part at its slowest, 3 MHz is no longer shown:
see the last section. For 5 MHz the
register reads would have to start earlier, and the condition path would need faster parts.

## 15. What is not yet confirmed

**How the design was checked** (details on [the CPU card](cpu-card.md)): every GAL's equations against their
specification, for every input; the netlist's electrical checks (every pin connected, no two outputs driving one
line); and the timing check above. A simulation of the whole card, chip by chip as wired (`generators/sim_cpu.py`),
runs real programs with the real GAL equations and the real microcode. The MMU/data card and the memory are not
simulated chip by chip there: a model stands in for them. The results are compared with the project's two
**emulators**, programs that imitate the P32W on an ordinary computer: `p32emu` runs one instruction at a time, and
`p32uemu` one microword at a time, using the real microcode. All 17 test programs give the same registers and memory
after every instruction as `p32emu`, and take exactly as many cycles as `p32uemu`. Five of them run again after every
change to the design.

- **Not built, not ordered.** Every time on this page is a design figure from the datasheets.
- **The board's printing** (its **silkscreen**: each chip's reference and type, each control's name) is still to be
  turned so that every label reads upright with the card standing in the machine. Until then the card cannot be
  ordered: it does not pass the pre-order check, the test every board must pass before it is sent to be made (D150).
- **The ALU's FPGA side** (the program inside the Tang Nano that answers GO) is still to be written; the card's side
  is designed and simulated, and 167 ns for a division is the time allowed it, not a result.
- **The ALU module's USB socket:** until it has been confirmed that the module's 5 V is isolated from its USB socket,
  never plug a USB cable into the module while the card is powered.
- **3 MHz with every part at its slowest** is being checked again (since 2026-12-08). The timing program reported
  every path in time, but it times only the latest-arriving path into each line, and a slower card's path hid the
  memory card's faster one. Timed on their own, some paths miss with every part at its datasheet maximum. The example
  is the instruction fetch: the instruction comes from memory onto R, through the opcode multiplexers and the flash
  chips into the pipeline register, and arrives about 27 ns after the pipeline register needs it. With typical parts it
  has about 98 ns to spare.
- **4 MHz** (the CLOCK jumper) is expected at the parts' typical speeds and is to be tried on a real card.
- **A revision is being designed** (D156, recorded on the branch where it is being designed). It adds two GALs
  (CONSOLE and CONREQ) so that the card can work with a future front panel card, in slot 3 (today a general slot):
  after a HALT, the panel could read the registers. With no panel card fitted, the card works as before. This page
  describes the card without that revision.
- Decision numbers such as D150 point to [the decisions log](decisions.md), where each choice is recorded with its
  reason.
