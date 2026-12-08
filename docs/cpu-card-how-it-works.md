# CPU card: how it works

The CPU card is the P32W's processor: the part that reads instructions and carries them out. It holds the 32
registers, the arithmetic, the program counter and the decoding of instructions, all built from ordinary logic chips,
programmable logic (GALs) and memory chips. One thing it does not do is talk to memory: that is the MMU/data card's
job, in the next slot, over a private link between the two cards.

This page explains the card with pictures, for a reader who knows 74-series logic but has never seen the P32W. The
full theory of operation, block by block and signal by signal, is
[the CPU card: theory of operation](cpu-card-theory.md); the card's summary, with its parts by block and how it was
checked, is [the CPU card](cpu-card.md). The datapath it builds is described in [the microarchitecture](microarch.md),
and the instructions it runs in [the instruction set](isa-v0.md). The netlist (the list of every part and connection)
is `generators/card_cpu.py`.

**How the card stands today.** The card is designed, its board is laid out and routed, and its design has been checked
in simulation, but it has not been ordered or built. Nothing on this page has been measured on a real card. Where the
page gives a time, it is what the card **is designed to** do, from the parts' datasheets. What is still open, including
a revision being designed for a front panel card, is listed at the end, in "What is not yet confirmed".

![The CPU card standing in the machine, bus connectors at the bottom and the front edge with its lamps and buttons at
the top. Each chip is tinted in its area's colour from the table in section 3; the areas are spread across the board,
not in blocks](images/cpu-card-render-tinted.png)

## 1. Where the card sits in the machine

The P32W is a 32-bit computer built from ordinary logic chips on large cards (9U, 340 mm deep, the size used in
industrial card racks). The cards stand in a **backplane**, a board lying flat in the frame that carries the same wires,
**the bus**, to every card.

![The ten slots of the backplane with the cards standing in them: debug, CPU (outlined heavily), MMU/data, two
memory cards, I/O, disk, video and two free slots. The local link joins slots 0, 1 and 2 only. The CPU card has only
control arrows to the bus (the clock and reset out, the interrupts in); the MMU/data card drives the address and the
data](images/cpu-card-in-the-machine.svg)

- **The CPU card** (slot 1) runs the program.
- **[The MMU/data card](mmu-card-how-it-works.md)** (slot 2) does everything to do with memory for the CPU: it holds
  the memory address, translates it (the MMU, memory management unit, turns the addresses a program uses into the
  physical addresses of the memory chips), runs the bus cycle (one read or write on the bus, section 10) and sorts the
  bytes of a load into place.
- **The local link** joins the two. It is the third connector, J3, wired only between slots 0, 1 and 2. On it the CPU
  card tells the MMU/data card what each step needs from memory, and the MMU/data card answers with the data, a
  "wait" (`STALL`) or a fault (`FAULT`).
- **The other cards** ([memory](mem-card-how-it-works.md), [I/O](io-card-how-it-works.md),
  [disk](disk-card-how-it-works.md), [video](video-card-how-it-works.md)) are on the bus, which runs through
  [the backplane](backplane-how-it-works.md). The CPU card never drives the bus's address or data
  itself. It does drive three bus lines for everybody: the clock `CLK` (and its opposite `-CLK`) and the reset `-RES`.
  It also listens to the eight interrupt lines, `-IRQ0`–`-IRQ7`.
- **[The debug card](debug-card-how-it-works.md)** (slot 0) can watch the local link, or, with the CPU card pulled out, play the CPU's side of it.

**The connectors.** Each card has three 96-pin connectors (DIN 41612) along its bottom edge: J1 (the bus cycle: address,
data, strobes), J2 (the clock, reset, interrupts and bus requests) and J3 (the local link here; power only in other
slots). The CPU card uses J2 and J3, and J1 only for power.

**Words this page uses.**

- **The chips.** Most are 74-series logic. The letters after "74" name a family of the same functions: 74HCT and
  74ACT are CMOS, 74F (bipolar) and 74ABT (BiCMOS) are faster still, 74LVC runs at 3.3 V. A **GAL** is a small programmable logic
  chip: its logic is a set of equations burned into it, and each GAL on the card is named after its equations (GAL
  CLKGEN makes the clock). A **flash** chip is memory that keeps its contents without power; here it holds tables.
  The **U numbers** in the pictures (U19, U162) are the chips' references, printed beside them on the board.
- **Register chips and latches.** A 74ACT574 or 74HCT377 is eight flip-flops in one chip: it takes the value on its
  inputs at a clock edge and holds it. A **latch** on this page is such a chip holding a value for later.
- A **multiplexer** passes one of several inputs to its output, chosen by select lines. A **decoder** turns a number
  into one active output of several: an **enable**, the line that switches one chip's outputs on.
- A **pull-down** resistor holds a line at 0 V whenever nothing drives it.
- A **strobe** is a short pulse that tells a chip to act now: `-WSTB` tells the register RAMs to write.
- The **silkscreen** is the white printing on the board: each chip's reference and type, each control's name.
- **Microcode** is the CPU's inner program. Each machine instruction (`ADD`, a load, a branch) is carried out as a
  short sequence of **microinstructions**, one per clock. Each microinstruction is a 56-bit **microword**: a row of
  bits, each field of which sets one part of the card (which register to read, what the arithmetic unit does, where
  the result goes).
- A **microcycle** is one tick of the CPU's clock, the time one microword is in charge: 333 ns at the normal 3 MHz.
  It is also one bus cycle: the bus clock `CLK` ticks once per microcycle.
- The **sequencer** chooses which microword comes next.
- The **commit** is the one clock edge, at the end of every microcycle, at which everything that holds a value takes its
  new value. Until the commit, nothing on the card has changed.
- A **register** is a 32-bit store for a value. The program sees sixteen, `r0`–`r15`; the card has 32, the rest kept
  for the microcode and the operating system.
- The **PC** (program counter) is the address of the next instruction. The **IR** (instruction register) holds the
  instruction being carried out.
- The **ALU** (arithmetic and logic unit) adds, subtracts, multiplies, divides, shifts and so on. On this card it is a
  small FPGA module, a Tang Nano 20K (an FPGA is a chip whose logic is loaded from a file).
- A **trap** is the CPU stopping what it was doing to run the operating system's handler: for an illegal instruction,
  a fault in memory, a system call. An **interrupt** is the same, started by a device asking for attention.
- **Supervisor mode** is the mode the operating system runs in; **user mode** is for programs. Some instructions are
  allowed only in supervisor mode.
- **Bus** has two meanings on this page: the **backplane's bus** (between cards), and the CPU card's **three internal
  buses** (A, B and R, section 2), which are 32 wires each on the card itself.

**Conventions.**

- A signal whose name starts with a dash, such as `-RES`, is **active-low**: it does its job at 0 V. Inside the card a
  name ending in `_N`, such as `ABORT_N`, means the same.
- Numbers in hexadecimal are written `0x1012_3000`, or `0x10123000`; the underscore only groups the digits.
- `IR[31:24]` means bits 31 down to 24 of the IR.
- Decisions about the design are numbered D1, D2, … in [the decisions log](decisions.md); a number such as D72 on
  this page points to the decision that explains a choice.

## 2. The idea: three buses and one edge

![The block diagram: the sequencer, the control store and the clock along the top; the microword's fields as a red
rail down to the blocks; the registers driving buses A and B, the PC driving A and the immediate unit driving B; the
ALU, the address adder and the comparator reading A and B; the ALU, the address adder, the store data and the status
driving R; R feeding back into the registers, the PC and the IR, and running off the card as the local
link](images/cpu-card-block-diagram.svg)

The card is built around **three 32-bit buses**:

| Bus | Carries | Who can drive it | Who reads it |
|---|---|---|---|
| **A** | the first operand | a register; the PC | the ALU, the address adder, the comparator |
| **B** | the second operand | a register; the immediate unit (a number taken from the instruction) | the ALU, the address adder, the comparator, the store data |
| **R** | the result | the ALU, the address adder, the immediate unit, the store data, the MMU/data card (load data), the status registers | the registers, the PC, the IR, the store data; the MMU/data card |

R is the same 32 wires as the local link's `LR0`–`LR31`: the result bus runs straight off the card to the MMU/data
card. So a value loaded from memory arrives on R as if it were a result, and an address the CPU works out leaves on R.

In every microcycle the microword chooses **one source for each bus**. Decoders turn each choice into a single enable,
so two sources can never drive a bus together. Each bus also has 10k pull-down resistors, so a bus that nobody drives
reads 0, not a floating value.

**One commit edge.** Every microcycle works the same way: the microword sets up the sources and the functions, values
flow through the buses and the logic, and at the end, **on one clock edge (the commit)**, every destination takes its
new value at once. That single edge is what makes the card easy to reason about. A cycle that goes wrong can be
cancelled before the commit, and then nothing has changed at all (section 7).

## 3. The card at a glance

The picture at the top of the page shows the board with every chip tinted in its area's colour. The areas are not
blocks of the board: an area's chips are spread across it, among the others.
The colours below are the ones used for the card's areas in every picture on this page.

<table>
<thead><tr><th></th><th>Area</th><th>Parts</th><th>What it does</th></tr></thead>
<tbody>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fce7f3;border:3px solid #be185d;border-radius:3px"></span></td>
<td><b>Clock and front panel</b></td><td>24 MHz and 32 MHz oscillators; GALs CKSEL, CLKGEN, PANEL; 74HCT14; the buttons, switches and lamps at the front edge; the CLOCK jumper</td>
<td>Makes the eight phases of each microcycle and the bus clock; reset; holds the clock for stepping, HALT and WAIT. Reset, run, step and the clock's speed from the front panel.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fef08a;border:3px solid #a16207;border-radius:3px"></span></td>
<td><b>Microcode</b></td><td>7 × SST39SF010A flash and 7 × 74ACT574 (the control store); 74HCT574, 4 × 74F153, GALs NEXT, COND, EVENTS, 74HCT138 (the sequencer)</td>
<td>Holds the 56-bit microwords, and chooses the next one each cycle.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#eedfd0;border:3px solid #78350f;border-radius:3px"></span></td>
<td><b>Instruction decode</b></td><td>4 × 74ABT377 IR; 2 × SST39SF010A decode tables; 4 × 74HCT4002; GAL DECODE</td>
<td>Holds the instruction; checks it is legal and allowed in this mode.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ccfbf1;border:3px solid #0f766e;border-radius:3px"></span></td>
<td><b>Registers</b></td><td>8 × CY7C199 static RAM in two copies, their write latches, address multiplexers and output buffers; GALs REGA, REGB, REGW</td>
<td>The 32 registers: two read at once, one written, every cycle.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ffedd5;border:3px solid #c2410c;border-radius:3px"></span></td>
<td><b>Arithmetic</b></td><td>the ALU: Tang Nano 20K module, 13 × 74LVC574 latches, 74LVC244, LD1117 3.3 V regulator; the PC: 8 × 74HCT161; GALs IMM0–IMM5; the address adder: 8 × 74F283, GALs IDX0–IDX3 and its buffers; the comparator: GALs CMP0–CMP7, CMPH, CMPF</td>
<td>The sums: the ALU (in an FPGA, behind latches), the program counter, numbers from the instruction, load and store addresses, and comparing A with B for branches.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ede9fe;border:3px solid #6d28d9;border-radius:3px"></span></td>
<td><b>Status and interrupts</b></td><td>GALs STATUS, IMASK, ANYP; 74ACT574 synchroniser; 74HCT148; the cause latch and buffers</td>
<td>Supervisor or user mode; which interrupts are allowed; what caused a trap.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#f3f4f6;border:3px solid #4b5563;border-radius:3px"></span></td>
<td><b>R glue and store data</b></td><td>decoders for R's sources and destinations, GALs RDEC and ABDEC, the zero-fill buffers, the gates on the local link; 4 × 74HCT377 MDR and the multiplexers that copy its bytes</td>
<td>Picks who drives R and who takes it; cancels a cycle's effects when it is aborted. Holds the value a store writes, its bytes copied into every lane they may go to.</td></tr>
</tbody>
</table>

In all: **195 chips**, 35 of them GALs, 9 flash chips, 8 static RAMs and the ALU module; 429 parts.

## 4. The clock: eight phases

A 24 MHz oscillator drives **GAL CLKGEN**, which counts it in eights. So each microcycle is **eight phases** of
41.7 ns: 333 ns, 3 MHz. Every clock signal on the card is an output of CLKGEN, made on the same oscillator edge, so
none of them can glitch.

![One microcycle as eight phases of the 24 MHz oscillator: CLK high in phases 0-3; CCLK rising as phase 0 starts
(the commit, left out when the clock is held) and high in phases 0-3; WPH high in phases 0-2; -WSTB low in phase 1;
the register RAMs writing in phases 0-2 and reading A and B in phases 3-7](images/cpu-card-clock.svg)

| Phase | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| `CLK`, the bus clock | high | high | high | high | low | low | low | low |
| the commit, `CCLK` | **rises** | | | | falls | | | |
| the registers | write window | **write** | write window | read | read | read | read | read |

- **The commit** (`CCLK` rising) is at the start of phase 0. It ends one microcycle and starts the next.
- **The bus clock** `CLK` is high in phases 0–3. The CPU card sends it to every card on the bus.
- **The registers are written in phases 0–2 and read in phases 3–7** (section 6).

**Holding the clock.** If the commit edge is left out, the microcycle simply runs again with the same microword, and
nothing has changed. CLKGEN leaves it out when the MMU/data card raises `STALL` (another card has the bus, or a slow
card asked for more time), and when GAL PANEL raises `HOLD` (the front panel is stepping, the machine has halted, or a
WAIT instruction is waiting for an interrupt). Running the same word twice is harmless: it computes the same thing
again.

**The faster clock.** With the CLOCK jumper (JP1) fitted, a 32 MHz oscillator takes the 24 MHz one's place: the same
eight phases, a 4 MHz microcycle (250 ns). The jumper also pulls the bus line `-FAST` low, so the I/O card's timer
still ticks at 1 MHz. 3 MHz is promised with every part at its datasheet's slowest; 4 MHz is expected at the parts'
typical speeds, with about 20% in hand, and is to be tried on the bench. Move the jumper only with the power off.

## 5. The microcode and the sequencer

### 5.1 The control store

The microwords live in **seven flash chips** (SST39SF010A), one byte of the 56-bit microword in each. Their outputs go
into **seven 74ACT574 registers, the pipeline register**, which take the word at the commit. So the word in charge of a
cycle is the one the flash chips looked up during the cycle before.

The microword's fields, grouped:

| Group | Fields | What they choose |
|---|---|---|
| the buses | `ASRC`, `BSRC`, `RSRC`, `RDST` | who drives A, B and R; who takes R at the commit |
| the registers | `RSA`, `RSB`, `RSW`, `RCONST` | which register each port uses: a field of the instruction, the stack pointer, or a fixed register |
| the arithmetic | `ALUGO`, `ALU`, `IMM`, `AOFF` | start the ALU and its function; the immediate unit's mode; the address adder's offset |
| memory | `MEM`, `LOCK`, `MARPC`, `PCINC`, `MARINC`, `MDRB` | the memory cycle (fetch, load, store, …), sent over the local link; counting the PC and the memory address |
| what next | `SEQ`, `COND`, `RAISE`, `MODE` | the next step, end of instruction, or trap; the condition to test; the trap cause; mode changes |

### 5.2 The microaddress: how an instruction finds its microcode

The flash chips are addressed by a **14-bit microaddress**:

![The 14 microaddress bits for ADD's step 2 with the condition false: bit 13 USEQ = 0, bits 12-5 the opcode 0x10,
bits 4-1 the step 2, bit 0 the condition 0; as one number, 0x0204](images/cpu-card-microaddress.svg)

| Bits | 13 | 12–5 | 4–1 | 0 |
|---|---|---|---|---|
| Meaning | an instruction (0) or an internal sequence (1) | the opcode (the instruction's top byte) | the step, 0 to 15 | the condition |

So every opcode owns **16 steps**, and every step has **two words**: one used when the condition is false, one when it
is true. A step that tests nothing has the same word in both. Step 0 of every opcode is the same word, **FETCH**, which
reads the next instruction. The internal sequences are RESET, TRAP and INTR (an interrupt).

### 5.3 Choosing the next word

During each cycle, the sequencer works out the next microaddress, and the microaddress register takes it at the commit,
with everything else:

| This cycle | Next |
|---|---|
| reset | the RESET sequence, step 0 |
| a trap is being entered | the TRAP sequence, step 0 |
| an interrupt is being taken | the INTR sequence, step 0 |
| the word says NEXT | the same instruction, the next step |
| the word says END | step 0, FETCH |

**The opcode comes from one of three places** (four 74F153 multiplexers): normally the IR; the internal sequence's
number for RESET, TRAP and INTR; and, **in the FETCH cycle, straight off R**. During FETCH the new instruction arrives
from memory on R and is only taken into the IR at the commit. If the sequencer waited for the IR, every instruction
would cost one more cycle. Instead it reads the opcode off R while it is still arriving, so step 1 can follow FETCH at
once.

**The condition** (GAL COND) is bit 0 of the microaddress. It can be the comparison of A and B (equal, less than, less
than unsigned), a fact about a control-register number, or a fault flag. In the cycle that compares, it is the
comparator's live output, so the very next word already knows the answer.

## 6. The registers

The program's sixteen registers, and the microcode's own, are **32 physical registers**:

![The 32 register addresses as a column: r0 to r15 for the program, EPC, CAUSE, BADADDR and VBR, the scratch
registers T0 to T7, the sink at 28, two unused, and r15 for supervisor mode at 31. Arrows: a write to r0 goes to 28;
in supervisor mode r15 is address 31](images/cpu-card-registers.svg)

| Address | Register |
|---|---|
| 0 | `r0`: set to 0 at reset, never written again, so it always reads 0 |
| 1–14 | `r1`–`r14` |
| 15 | `r15` in user mode: the user's stack pointer |
| 16–19 | EPC, CAUSE, BADADDR, VBR: control registers the trap handler uses |
| 20–27 | T0–T7: the microcode's scratch registers |
| 28 | the sink: a write to `r0` lands here instead |
| 31 | `r15` in supervisor mode: the operating system's stack pointer |

**Two read ports from one-port RAM.** Most instructions read two registers at once (`ADD r1, r2, r3` reads `r2` and
`r3`). A static RAM chip can only do one thing at a time. So the card has **two copies** of the register file, each
four CY7C199 chips (32K × 8, 15 ns; only 32 addresses used). Copy A drives bus A and copy B drives bus B. Every write
goes to both copies, so they always hold the same values.

**The late write.** A result is ready on R at the end of its cycle, but the register is written in the **first three
phases of the next cycle**:

1. At the commit, latches take R, the register's address and "write this cycle".
2. In phases 0–2 the register RAMs' address lines switch to the write address, and the latched value drives their
   data pins.
3. In phase 1, in the middle of that window, `-WSTB` strobes the write.
4. In phases 3–7 the address lines switch back to the read addresses, and the RAMs drive A and B.

![Two microcycles of eight phases each. In the first, ADD's last step, R carries r2 + r3. At the commit the write
latch takes it; in the second cycle's phases 0-2 the RAMs are at r1's address and -WSTB writes it in phase 1; from
phase 3 a read of r1 gets the new value](images/cpu-card-late-write.svg)

The reason for this arrangement: the write is finished before the next cycle's reads start. An instruction can use
the register the one before it has just written with no special path to bypass the register file. The cost is that the
reads begin only at phase 3, 125 ns into the cycle, and that is the main limit on the clock speed.

**Which register.** Each port takes its register number from a field of the instruction, or from the microword. A GAL
for each port (REGA, REGB, REGW) then applies three rules: register 15 in supervisor mode becomes 31 (each mode has
its own stack pointer); a write to register 0 goes to 28, the sink (so `r0` stays 0 without any special gating); and
the microcode can name a fixed register directly (EPC, a scratch register).

## 7. Decoding an instruction, and cancelling a cycle

Every P32W instruction is 32 bits, and its fields never move: the opcode in bits 31–24, then 4-bit register fields A,
B and C, or an immediate number.

![The instruction ADD r1, r2, r3 = 0x1012_3000 as 32 bits: the opcode 0x10 in bits 31-24, A = 1, B = 2 and C = 3 in
the next three groups of four, and twelve bits that must be zero](images/cpu-card-instruction.svg)

At FETCH's commit the instruction goes into the **IR** (four 74ABT377s). Then two small tables in flash look it up:

- **The opcode table**, addressed by the opcode, says whether the opcode exists, whether it is allowed only in
  supervisor mode, which bits must be zero, and, for a load or store, its size (byte, halfword, word) and whether it
  is signed. The size and sign go to the MMU/data card on the local link.
- **The control-register table**, for the instructions that read or write a control register, says whether the number
  is a real one and where it is kept.

In step 1, **GAL DECODE** raises a **decode trap** if the opcode does not exist, if a bit that must be zero is not
(four 74HCT4002 NOR gates check seven groups of bits for zero), or if a supervisor-only instruction is run in user
mode.

**Cancelling a cycle (the abort).** A decode trap, a fault reported by the MMU/data card, or reset **aborts** the
cycle. GAL EVENTS lowers `ABORT_N`, and that disables the decoder that chooses R's destination and gates off the memory
controls on the local link. So at the commit nothing the cycle would have changed changes: no register, no PC, no
memory address. The sequencer goes to the TRAP sequence instead, and the cause is latched. Because the instruction has
changed nothing, the operating system can fix the problem (bring a page into memory, say) and run the same instruction
again.

## 8. The arithmetic

### 8.1 The ALU module

The ALU is an FPGA on a **Tang Nano 20K** module. The FPGA runs at 3.3 V, so it sits behind 74LVC latches, which are
happy with the card's 5 V signals.

1. At the commit of a word with `ALUGO`, eight 74LVC574s take A and B, and one more takes the 5-bit function and
   flips a line called **GO**.
2. The FPGA sees GO change. It reads the two operands, 16 bits at a time, computes, and writes the result into four
   result latches.
3. A later word puts the result on R (`RSRC = ALU`).

The slowest operation, a division, takes about 167 ns: well inside the next 333 ns cycle. The FPGA's side of this
exchange is still to be written; the card's side is designed and simulated. Do not plug a USB cable into the module
while the card is powered, until it is confirmed that the module's 5 V is isolated from its USB socket.

### 8.2 The address adder

A load or store needs an address: a register plus an offset from the instruction. Rather than use the ALU, which would
take an extra cycle, the card has its own **address adder**: eight 74F283 4-bit adders add bus A to the offset in the
same cycle the register is read. The offset can be the instruction's 16-bit number (sign-extended: its top bit copied
upward, so it can be negative), an 8-bit one, or a second register scaled by 1, 2, 4 or 8. The sum goes onto R and,
usually, to the MMU/data card's memory address register at the commit.

### 8.3 The comparator

Branches compare two registers. Waiting for the ALU would take a cycle, so ten GALs (CMP0–CMP7, CMPH, CMPF) compare A
and B directly, a group of four bits per GAL and then the groups together. They give **equal**, **less than** (signed)
and **less than unsigned** in about 40 ns, and GAL COND sends the answer to the microaddress.

### 8.4 The immediate unit and the PC

- **The immediate unit**, six GALs (IMM0–IMM5), puts numbers from the instruction on bus B: a 16-bit number
  sign-extended or zero-extended, shifted up 16 bits, or turned into a branch or jump distance (times 4, since
  instructions are 4 bytes); or the constants 4 and 0.
- **The PC** is eight 74HCT161 counters holding bits 31–2 (instructions sit at multiples of 4, so bits 1 and 0 are
  always 0). It counts up by 4 at the commit when the word says `PCINC`, and loads from R for a jump or branch. The
  MMU/data card keeps a copy of it (the shadow PC), which counts with it, so the next fetch's address is there with no
  extra cycle.

### 8.5 The store data

A store writes one, two or four bytes, which can land in any of the bus's four byte lanes (the four 8-bit parts of the
data bus). The **MDR** (memory data register, four 74HCT377s) holds the value, and multiplexers put it on R with its
bytes **copied** into every lane it might go to: a byte into all four lanes, a halfword into both halves. The MMU/data
card's byte enables then pick the lanes that are actually written. So the CPU card never needs to know the address's
lowest bits.

## 9. Status, traps and interrupts

**GAL STATUS** holds the mode: **S** (supervisor), **IE** (interrupts enabled), and their previous values PS and PIE.
Entering a trap saves S and IE in PS and PIE, then sets supervisor mode with interrupts off. The `RTE` instruction
(return from exception) puts them back. Reset starts in supervisor mode with interrupts off.

**The interrupt path:**

![The interrupt path in four steps: the eight -IRQ lines into the 74ACT574 synchroniser (sampled as -CLK rises), GAL
IMASK and its OR gates (is the level allowed?), the 74HCT148 priority encoder (the lowest level wins), and GAL EVENTS,
which at the end of an instruction with interrupts enabled sends the sequencer to INTR instead of
FETCH](images/cpu-card-interrupts.svg)

1. A **74ACT574** samples `-IRQ0`–`-IRQ7` at the middle of each microcycle (when `-CLK` rises). A device's request can
   arrive at any time; sampling it on a clock edge means the rest of the card never sees it half-changed.
2. **GAL IMASK** holds a bit per level saying whether that level is allowed. OR gates combine it with each sampled line.
3. A **74HCT148 priority encoder** gives the number of the most urgent request: the **lowest-numbered** level wins, so
   level 0, the timer, comes first.
4. At the end of an instruction (an END word), with interrupts enabled and a request pending, GAL EVENTS sends the
   sequencer to the INTR sequence instead of FETCH.

**The INTR sequence** saves the PC in EPC, and runs an **acknowledge cycle**: the MMU/data card asks the bus which
card is interrupting, and that card answers with a number, its **vector**, which goes into the CAUSE register. Then the
PC is loaded from VBR (the address of the operating system's handler) and supervisor mode starts. **The TRAP sequence**
is the same, without the acknowledge cycle; the **cause latch** holds the reason (a fault, a decode trap, a system call)
for CAUSE.

## 10. A worked example: three instructions

Each row is one 333 ns microcycle; "at the commit" is the edge that ends it.

![The three instructions as rows of cycle boxes with the commits between them. ADD: FETCH, step 1 (the ALU starts),
step 2 (the result latched for r1), then r1 written in the next FETCH. LW: FETCH, step 1 (the address adder), step 2
(the MMU/data card loads), then r1 written. BEQ: FETCH, step 1 (the comparator), step 2 true (the ALU adds the PC and
the distance), step 3 (the target into the PC)](images/cpu-card-worked-example.svg)

**`ADD r1, r2, r3`** (`0x1012_3000`; 3 cycles, 1 µs):

| Cycle | Word | What happens | At the commit |
|---|---|---|---|
| 1 | FETCH | The MMU/data card reads the next instruction from memory; it arrives on R. The sequencer takes the opcode, `0x10`, straight off R. | IR ← the instruction; PC + 4 |
| 2 | step 1 | A = `r2` (field B), B = `r3` (field C). The ALU is told: ADD. GAL DECODE checks the instruction is legal. | the ALU latches A, B and ADD, and starts |
| 3 | step 2, END | R = the ALU's result. The write port is set to `r1` (field A). The next fetch's address is set from the PC. | the result and `r1` latched for the late write; next: FETCH |
| (4) | the next FETCH | in phases 0–2, `r1` is written | |

**`LW r1, 8(r2)`**, load the word at `r2` + 8 into `r1` (3 cycles):

| Cycle | Word | What happens | At the commit |
|---|---|---|---|
| 1 | FETCH | as above | IR, PC |
| 2 | step 1 | A = `r2`; the address adder adds 8; the sum goes on R | the memory address (on the MMU/data card) ← `r2` + 8 |
| 3 | step 2, END | The local link says LOAD, word. The MMU/data card translates the address, runs the bus cycle, and puts the word on R. The write port is set to `r1`. | `r1` latched for the late write |

In cycle 3 the MMU/data card runs a bus cycle like the read in this picture (the same one is drawn on
[the backplane's page](backplane-how-it-works.md), section 3). The CPU card sees none of it: it gets the word on R
before the commit, or a `STALL` that holds the commit while a slow card asks for more time or another card has the bus.

![One bus cycle: a read, then a write, each one period of CLK, 333 ns. The MMU/data card drives the address and
-MRD (or -MWR and the data) from about 110 ns into the cycle; the card that owns the address pulls -ACK low and, for
a read, drives the data; the master checks -ACK at the end of the cycle](images/backplane-bus-cycle.svg)

If the load **faults** (its page is not in memory, say), the MMU/data card raises `FAULT` in cycle 3. The abort
cancels the write to `r1`, the cause is latched, and the next word is the TRAP sequence. The saved PC points at this
same load, so it runs again once the operating system has dealt with the fault.

**`BEQ r1, r2, label`**, branch if `r1` equals `r2` (4 cycles taken, 3 not taken):

| Cycle | Word | What happens | At the commit |
|---|---|---|---|
| 1 | FETCH | as above | IR, PC |
| 2 | step 1 | A = `r1`, B = `r2`; the comparator's "equal" goes straight to microaddress bit 0 | the next word is step 2's "true" or "false" word |
| 3 | step 2, true | A = the PC, B = the branch distance; the ALU adds them | the ALU starts |
| 4 | step 3, END | R = the ALU's result, the target | PC ← the target, and the next fetch's address |

Not taken, step 2's "false" word simply ends the instruction: three cycles.

## 11. The front panel

The front edge of the card (the edge farthest from the bus connectors) has the controls, each labelled on the
silkscreen:

![The front edge drawn to scale, from the left: the RUN, HALT and POWER lamps (D1-D3), the RESET and STEP buttons
(S1, S2), the two-lever switch S3 (RUN / STEP, INSTR / MICRO), the CLOCK switch S4, the CLOCK STEP button S5, and the
ALU module U162 with its USB socket at the edge](images/cpu-card-front-panel.svg)

| Control | What it does |
|---|---|
| **RESET** button | resets the whole machine (`-RES` on the bus); so does the power-good line `PWROK` at power-on |
| **RUN / STEP** switch | RUN: the machine runs. STEP: the clock is held except when STEP is pressed |
| **STEP** button | one microcycle, or one whole instruction, per press |
| **INSTR / MICRO** switch | what one STEP press does |
| **CLOCK** switch (RUN / STEP) and **CLOCK STEP** button | stop the oscillator itself and advance it one phase (one eighth of a microcycle) per press |
| **RUN** lamp | lit while the clock is committing |
| **HALT** lamp | lit after a HALT instruction, until reset |
| **POWER** lamp | the card has +5 V |

The buttons are debounced by a resistor and capacitor into a 74HCT14 Schmitt-trigger inverter, so one press is one
clean edge. Everything on the card is static: it waits as long as it is left between steps.

## 12. How fast, and why

At 3 MHz each cycle has 333 ns. The tightest path through the card is the branch's:

| Step | About |
|---|---|
| the register reads start (phase 3) | 125 ns |
| A and B are on their buses | 165 ns |
| the comparison, the condition, the flash chips (55 ns), and the pipeline register's set-up | 315 ns |

The static timing check ([timing](timing.md)) times every path of the card as wired against the datasheets: every path
meets 3 MHz at the worst case, and about 4.9 MHz at typical delays. 5 MHz would need the reads to start earlier and
faster parts on the condition path.

## 13. How it was checked

The card has not been built. Its design was checked in these ways (details in section 4 of
[the CPU card](cpu-card.md)):

- every GAL's equations against its specification, for every input;
- the netlist's electrical checks (every pin connected, no two outputs driving one line);
- **the card as wired runs programs** (`generators/sim_cpu.py`): every chip simulated, the real GAL equations and the
  real microcode in its flash chips, with the memory side modelled. It is compared with the project's two
  **emulators**, programs that imitate the P32W on an ordinary computer: `p32emu` one instruction at a time, and
  `p32uemu` one microword at a time, by running the real microcode. All 17 test programs run with the state after
  every instruction identical to `p32emu`'s, and the cycle count identical to `p32uemu`'s. The repository's test
  command (`make test`), run after every change, includes five of them;
- the timing check above.

## 14. What is not yet confirmed

- **Not built, not ordered.** Every time on this page is a design figure from the datasheets.
- **The silkscreen** is still to be turned so that every label reads upright with the card standing in the machine
  (D150). Until then the pre-order check (the test every board must pass before it is sent to be made) holds the card.
- **The ALU's FPGA side** (the program inside the Tang Nano that answers GO) is still to be written; the card's side
  is designed and simulated.
- **The ALU module's USB socket:** do not plug a cable into it while the card is powered, until it is confirmed that
  the module's 5 V is isolated from its USB socket.
- **4 MHz** (the CLOCK jumper) is expected at the parts' typical speeds and is to be tried on the bench.
- **A revision in waiting** (D156). A revision of the card is being designed on the branch `design/front-panel`, for a
  front panel card in slot 3: two more GALs (CONSOLE and CONREQ) give the microcode a console mode, so that after a
  HALT the panel can examine the registers. With no panel card fitted the card works as before. This page describes
  the card as it is on the main branch.
- Anything that needs a real card on the bench.
