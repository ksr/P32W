# Debug card: how it works

The debug card is the P32W's test bench, built into the machine. It stands in its own slot at the front of the
machine, where every signal of the backplane reaches it, and a USB cable joins it to a Mac. A switch at its front edge
gives it two modes. In **LISTEN** it is a logic analyser: it records every line of the bus, and the private link
between the CPU card and the MMU/data card, and it drives nothing at all. In **DRIVE** it can act: borrow the bus to
read and write memory while the CPU runs, or, with the CPU card pulled out, run the bus itself to test one card at a
time. In either mode it can clock the CPU card a step at a time.

This page explains the card with pictures, for a reader who knows 74-series logic but has never seen the P32W. For
every signal, see [the debug card: theory of operation](debug-card-theory.md). For a one-page summary of the card and
its history, see [the debug card](debug-card.md).

**Where the card stands today.** The card is designed, its board is laid out and routed, its silkscreen reads upright
with the card standing in the machine, and it passes the pre-order check. The program in its Pico (its **firmware**)
and the Mac's tool are written, and have been run against a gate-by-gate simulation of the card. But the card has not
been ordered or built: Ken is holding it (since 2026-12-02). Nothing on this page has been measured on a real card:
every time on it is a design figure worked out from the parts' datasheets. What is still open is listed at the end, in
"What is not yet confirmed".

![The debug card standing in the machine, its three connectors J1, J2 and J3 along the bottom. Each part is tinted in
its area's colour from the table in section 4, and a few carry a label. Teal, the capture slices, fill most of the board
in columns: the capture RAMs among them. Pink, the drive registers, are mostly the lower rows of those columns, with a
few elsewhere. Yellow, the trigger, is a column up the right-hand edge with the
trigger RAMs, and GAL DBTRIG near the top left. Violet, the control logic, is mostly the left-hand columns (DBADR,
DBSEQ, DBCAP, the 24 MHz oscillator) and DBDRV and DBCLK at the right, with a few among the slices'
columns. Orange is the Pico at the top; grey, the front edge, is the lamps, the two status digits and the MODE switch
along the top edge. The lamps' 3D models are generic, so their colour in the render is not the parts' (section
15)](images/debug-card-render-tinted.png)

## 1. Where the card sits in the machine

The P32W is a 32-bit computer built from ordinary logic chips on large cards (9U by 340 mm, the size used in industrial
card racks: 366.7 mm along the edge with the bus connectors, and 340 mm from there to the front edge; "9U" is the rack's
height, but standing in this machine a card is a little wider than it is tall). The cards plug into a **backplane**: a
board that lies flat in the frame and carries the same set of wires, **the bus**, to every card. The backplane is
explained on [its own page](backplane-how-it-works.md).

![The ten slots of the backplane with the cards standing in them: debug (slot 0, outlined heavily), CPU (1), MMU/data
(2), memory (3 and 4), I/O (5), disk (6), video (7), and two free slots. Below them the bus as three coloured lines,
address, data and control, and a black line, the local link J3, which runs only under slots 0, 1 and 2. The debug card
carries all four both ways; the CPU and MMU/data cards carry the local link both
ways](images/debug-card-in-the-machine.svg)

- **Slot 0 is the debug card's own.** It is the front slot, and more is wired to it than to any other: the whole bus,
  the **bus request and grant lines of every other slot** (so it sees what the arbiter sees), a request and grant pair
  of its own, and **the local link**.
- **The CPU card** (slot 1, [its page](cpu-card-how-it-works.md)) runs the program, and makes the bus clock and the
  reset for every card.
- **The MMU/data card** (slot 2, [its page](mmu-card-how-it-works.md)) runs every bus cycle the CPU needs. It also
  holds the **arbiter**, which decides which card may use the bus. Slot 0's request comes first, so the debug card can
  always get in.
- **The other cards** (slots 3 to 9: memory, I/O, disk, video) are the ones the debug card most often tests.

**The connectors.** Each card has three 96-pin connectors (DIN 41612) along its bottom edge. **J1** carries the bus
cycle: the address, the data, the byte enables, the strobes and the answer lines `-ACK` and `-WAIT`. **J2** carries the
clock, reset, the interrupt lines, and the bus requests and grants. **J3** carries the local link in slots 0, 1 and 2,
and only power in the other slots. The debug card samples **167 lines** from the three. The Mac connects at the
opposite edge, the **front edge**, at the top of the card as it stands.

**The clock.** The bus clock `CLK`, made by the CPU card, runs at 3 MHz: one period of 333 ns per bus cycle, high for
the first half. The debug card has an oscillator of its own as well, at 24 MHz, for its fast sampling, for making `CLK`
when the CPU card is out, and for clocking the CPU card a step at a time.

**Words this page uses.**

- **The chips.** Most are 74-series logic. The letters after "74" name a family: HCT is the usual one here; ACT and F
  are faster families, used where the card must keep up with its 24 MHz oscillator; LVC runs at 3.3 V and joins the Pico
  to the 5 V card. A **GAL** is a small programmable logic chip (here the ATF22V10C): some gates and a few flip-flops,
  whose logic is written as equations in the netlist (the list of every part and connection).
- A **register** is a group of flip-flops that holds a value; the 74ACT574 and 74HCT574 are register chips that take in
  their inputs on a clock edge and hold them. (Such chips are often called latches, but a **latch**, strictly, is a chip
  whose outputs follow its inputs while it is enabled; on this page only the TIL311 digits have one.) A **buffer** (the
  74HCT541) passes eight signals one way and can be switched off, its outputs then letting go of the wires. A
  **counter** (the 74F161) is a register that adds 1 on a clock edge.
- **Three-state**: an output that can drive its line high or low, or let go of it. **Open-collector**: an output that
  can only pull its line low (the 7406). A resistor (a **pull-up**) holds the line high when nothing pulls it, so
  several cards can share one line.
- A **bus cycle** is one read or write on the bus. It normally takes one clock: the master (usually the MMU/data card)
  puts the address and byte enables on the bus and pulls one **strobe**, `-MRD` (a read) or `-MWR` (a write); the card
  that recognises the address answers by pulling `-ACK` low. At the end of the clock the master looks at `-WAIT`: if it
  is high, the cycle ends there, and a read's data is taken from the bus at that edge. A **wait state** is an extra
  clock that a slow card adds by holding `-WAIT` low. The [backplane page](backplane-how-it-works.md) shows a cycle in
  full. The addresses on the bus are **physical** ones: the MMU/data card has already translated the program's.
- The other lines the card records: `-IACK`, a third strobe, used instead of `-MRD` when the CPU asks the interrupting
  device for its number (its **vector**); `-LOCK`, which keeps the bus for the next cycle too; `-FAST`, which sets the
  machine's clock to 4 MHz instead of 3; and, on the local link, `STALL` (the MMU/data card holding the CPU back),
  `FAULT` (an access refused, or unanswered) and `FC0`–`FC3` (why).
- The **byte enables** `BE0`–`BE3` say which of the four bytes of the 32-bit data bus a cycle uses.
- A **bus master** is a card that runs bus cycles; a **slave** only answers them. A card that wants to be master asks
  the **arbiter** with its **bus request** (`-BREQ`) and waits for the **bus grant** (`-BGNT`). **DMA** (direct memory
  access) is a card other than the CPU running bus cycles to memory in this way.
- **Microcode** is the CPU's inner program: one step, a **microcycle**, per bus clock. Each microcycle is made of
  eight **phases**, eight periods of the CPU card's 24 MHz oscillator.
- The **local link** is the private set of wires between the CPU card and the MMU/data card, on J3. It carries the
  CPU's result bus `LR0`–`LR31` and the parts of each microcycle that tell the MMU/data card what to do with memory.
- A **logic analyser** records many digital signals at once, sample after sample, so they can be looked at afterwards.
  A **sample** is the state of every line at one moment. The **trigger** is the condition that marks the moment to
  keep.
- The **Pico 2** is a small Raspberry Pi microcontroller board. On this card it is the **host link**: it talks to the
  Mac over USB, and to the card's own registers over the card's **local bus**. Its program is its **firmware**. The
  Mac's side is a program called `dbgcard.py`; the Mac is the **host**.

**Conventions.**

- A signal whose name starts with a dash, such as `-ACK`, is **active-low**: it does its job at 0 V. Inside the card a
  name ending in `N`, such as `CRESN`, means the same.
- Numbers in hexadecimal on the P32W's bus are written `0x0018_0000`; the underscore only groups the digits.
- The card's own registers, on its local bus, are numbered by two hexadecimal digits, `00` to `4E`, and the values
  written to them are hexadecimal too. **`41` ← `40`** means "write `40` to register `41`"; a **read** of `40` means
  reading register `40`.
- A bit's number counts from 0, the lowest. "Bit 2 of `40`" is the value 4 in register `40`.
- `A2`–`A31` are the bus's address lines. The bus has no `A0` or `A1`: the byte enables say which bytes of the word are
  meant.

## 2. The two modes, and what decides what the card may drive

The **MODE switch** at the front edge has two positions, LISTEN and DRIVE, and two lamps show which: LISTEN green,
DRIVE red. The switch ties one wire on the card, the net `DRIVE`, to +5 V (DRIVE) or to ground (LISTEN), and every one
of the card's drivers needs `DRIVE`.

- **LISTEN.** The card records, and drives nothing. This is guaranteed **by wiring, not by software**: with `DRIVE` at
  ground no driver of the card can turn on, so a fault in the firmware cannot disturb a running machine. The one
  exception is the card's own pair of clock lines, `XCLK` and `-XCLKEN` (section 10), which no other card drives.
- **DRIVE.** The card can drive the lines it is allowed to. It records only a **snapshot** of each bus cycle it runs
  itself.

**It never drives against a card that is in its slot, with one exception kept by the firmware.** Three inputs decide
what the card may drive, and none of them is the firmware's. The exception is the result bus `LR0`–`LR31` with the
MMU/data card in and the CPU card out: there the wiring allows the card to drive it, and only the firmware keeps it
off while that card is driving it (below, and section 9):

![How the card decides what it may drive. On the left, three inputs: S1, the MODE switch, giving the net DRIVE (1 at
DRIVE, 0 at LISTEN); the CPU card in slot 1, which ties -CPUIN (J3 B28) to its ground; and the MMU/data card in slot 2,
which ties -MMUIN (J3 B30) to its ground, each pulled up through 10k on the debug card so it reads high when the card is
out. Below them the host's control register CTRL0 with ALONE and a bit for each group. All four go into GAL DBDRV
(violet), which says alone = DRIVE and ALONE and no CPU card, and "the bus is the card's" = alone and no MMU/data card.
On the right, seven pink enables and when each is on: D (slices 0-3) when the bus is the card's and GD, or a DMA cycle
writing; BUS (slices 4-8) when the bus is the card's and GBUS, or a DMA cycle; SYS (slices 9-10) alone and GSYS; GNT
(slice 11) the bus is the card's and GSYS; LR (slices 12-15) alone and GLR, marked: with the MMU/data card in, only
the firmware guards it; J3 (slices 16-18) alone and GJ3; CLK and -CLK alone; -ACK, -WAIT, -LOCK and -IRQ0-7 when DRIVE
and the host's bit, with no ALONE needed; and -BREQ0 and PWROK, DRIVE and a DMA cycle, and DRIVE and MRES. Notes say
every enable needs DRIVE; that the last two rows' lines are pulled by 7406s gated by DRIVE, not by DBDRV; and that the
wiring stops LR only when the CPU card is in, the firmware refusing GLR while the J3 lines it drives tell the MMU/data
card to drive R](images/debug-card-guard.svg)

- **`-CPUIN` and `-MMUIN`.** The CPU card ties a pin of J3, `-CPUIN`, straight to its ground, and the MMU/data card ties
  another, `-MMUIN`. The debug card pulls both up through 10k, so each reads low only while that card is in its slot.
  There is no part to fit and nothing to forget: a card that is in says so by being there.
- **ALONE** is a bit the host sets in the card's control register CTRL0 (section 3). It asks for the card to run the
  bus by itself. GAL DBDRV, which makes every drive enable, grants it in two strengths:
  - **alone** = DRIVE and ALONE and no CPU card in;
  - **the bus is the card's** = alone, and no MMU/data card in either.

| Cards in | What the card may drive with ALONE set |
|---|---|
| neither the CPU nor the MMU/data card | everything: the clock, reset, the requests and grants, the bus cycle, the local link |
| the MMU/data card only | the clock, reset, the other slots' requests, and the CPU's side of the local link (to test the MMU/data card); **not** the data, the bus cycle's lines or the grants, which are that card's. The result bus `LR0`–`LR31` is in this list by wiring; the firmware drives it only while the J3 lines it drives tell the MMU/data card not to (section 9) |
| the CPU card | nothing by ALONE: it may only borrow the bus through the arbiter, like any other card |

**Beside a running CPU** the card's bus cycles always go through the arbiter's grant, and the grant is their protection:
while it is out, the MMU/data card's own drivers are off. The open-collector lines (`-ACK`, `-WAIT`, `-LOCK` and the
interrupt lines) need DRIVE and a bit from the host, but not ALONE: an open-collector output can pull a line low beside
other cards' without a fight, so the card can raise an interrupt in a running machine as a device would.

## 3. The card's registers

The Pico works the card through its **local bus**: eight data lines `XD0`–`XD7`, seven register-number lines
`XA0`–`XA6`, and the strobes `-XWR` and `-XRD`. The local bus stays on the card: the P32W's own programs cannot see the
card at all, which **answers no address on the P32W's bus**. Every register is on the local bus:

![The card's registers on its local bus: the register number in hex on the left, then what a write does and what a
read gives. 00-12: write slice 0-18's drive register (pink); read slice 0-18's sample (teal). 13-15: nothing to write;
read slice 19-21's sample. 40: write CTRL0, ALONE, the group bits, ODACK and ODWAIT; read the status. 41: write CTRL1,
ODLOCK, CLKRUN, SCLKSEL, SETUP, TNOW, LIVE, DMAWR, XCLKEN; read the capture address CA, bits 7-0. 42 and 43: write the
post-trigger count, bits 7-0 and 15-8; read at 42 CA bits 14-8 with bit 7 the wrapped flag. 44 GO, 45 ARM, 46 STEP, 47
CSTEP, 4C CAPCLR: writes only. 48 and 49: the trigger setup address TS, with 49's bit 7 MRES (yellow); 4A and 4B
trigger RAM A and B at TS (yellow). 4D: the status display, two hex digits (grey). 4E: the interrupt lines, bit n pulls
-IRQn low (pink). Violet for the control registers](images/debug-card-regmap.svg)

| Register | Write | Read |
|---|---|---|
| `00`–`12` | slice 0–18's drive register (section 6) | slice 0–18's sample |
| `13`–`15` | nothing | slice 19–21's sample |
| `40` | **CTRL0** | **the status** |
| `41` | **CTRL1** | the capture address CA, bits 7–0 |
| `42`, `43` | the post-trigger count, bits 7–0 and 15–8 | `42`: CA bits 14–8; bit 7: the buffer has wrapped |
| `44` | **GO**: run one bus cycle by DMA | — |
| `45` | **ARM**: start a capture | — |
| `46` | **STEP**: one clock period (alone), or one `XCLK` pulse | — |
| `47` | **CSTEP**: the capture address + 1 | — |
| `48`, `49` | the trigger setup address TS, bits 7–0 and 14–8; `49`'s bit 7 is **MRES**, the machine's reset | as `40`, `41` |
| `4A`, `4B` | trigger RAM A, B at TS | `4A` as `42` |
| `4C` | **CAPCLR**: the capture address = 0 | — |
| `4D` | the status display: two hex digits | — |
| `4E` | the interrupt lines: bit n = 1 pulls `-IRQn` low | — |

GO, ARM, STEP, CSTEP and CAPCLR act by being written; the value written does not matter. Register numbers `16` to `3F`
answer nothing, and `50` to `7F` repeat `40` to `4F`. Register `4F` has no register behind it in this revision: a
write there does nothing. A read decodes only the register number's lowest three bits, so the reads of `48` to `4F`
repeat those of `40` to `47`: `48` and `49` read as `40` and `41`, `4A` as `42`, and `4B` and `4F`, like `43` and
`47`, read nothing. The control registers cannot be read back, so the firmware keeps a
copy of each.

| Bit | CTRL0 (`40`) | CTRL1 (`41`) | The status (read `40`) |
|---|---|---|---|
| 0 | GD: the data's drive registers on | ODLOCK: pull `-LOCK` low | DRIVE: the switch at DRIVE |
| 1 | GBUS: the bus cycle's | CLKRUN: the card's clock runs | `-BGNT0`: 0 while slot 0 is granted |
| 2 | GSYS: reset, the requests, `-FAST`, the grants | SCLKSEL: sample at 12 MHz, not on `CLK` | GO: a DMA cycle not yet done |
| 3 | GLR: the result bus `LR0`–`LR31` | SETUP: the trigger RAMs being written | ACT: a capture running |
| 4 | GJ3: the CPU card's control lines on J3 | TNOW: trigger now | DONE: the capture has finished |
| 5 | ALONE: the card runs the bus | LIVE: the slices show the sample registers, not the RAMs | ARM: armed, not yet running |
| 6 | ODACK: pull `-ACK` low | DMAWR: a DMA cycle is a write | TRIG: the trigger condition, now |
| 7 | ODWAIT: pull `-WAIT` low | XCLKEN: the CPU card on the card's `XCLK` | SNAP: the clock after a DMA cycle |

**At power-on, and whenever the Pico holds its reset line `CRESN` low,** every control register is 0, and so are the
flip-flops behind GO, ARM and STEP, the DMA sequencer, the capture's state and the interrupt register. A pull-down holds
`CRESN` low until the firmware runs. So, whichever way the switch stands, nothing is enabled and nothing can start until
the firmware says so.

## 4. The card at a glance

The picture at the top of the page shows the board with every part tinted in its area's colour. The same colours are
used for the areas in every picture on this page.

<table>
<thead><tr><th>Colour</th><th>Area</th><th>Parts</th><th>What it does</th></tr></thead>
<tbody>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ccfbf1;border:3px solid #0f766e;border-radius:3px"></span></td>
<td><b>The capture slices</b></td><td>22 × 74ACT574 sample registers; 22 × CY7C199 capture RAMs (32K × 8); 22 × 74HCT541 (one in each slice; the slices' three capture chips are U18–U20, U22–U24, … U100–U102)</td>
<td>Record all 167 lines, sample after sample, in a ring of 32,768 samples; give them to the Pico.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fce7f3;border:3px solid #be185d;border-radius:3px"></span></td>
<td><b>The drive registers</b></td><td>19 × 74HCT574 (U21, U25, … U93: one in each of slices 0–18); U139, U141, U142 7406; U140 74HCT273 (the interrupt register)</td>
<td>Hold the values the card puts on the lines in DRIVE; pull the open-collector lines.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fef08a;border:3px solid #a16207;border-radius:3px"></span></td>
<td><b>The trigger</b></td><td>U120 GAL DBTRIG; U129, U131 CY7C199 (the trigger RAMs); U121–U128 8 × 74HCT157; U130, U132 74HCT541; U133, U134 74HCT08</td>
<td>Says which addresses start a capture: up to eight patterns, each a word, a mask or a range.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ede9fe;border:3px solid #6d28d9;border-radius:3px"></span></td>
<td><b>The control logic</b></td><td>GALs U2 DBADR, U103 DBCAP, U135 DBSEQ, U136 DBDRV, U137 DBCLK; U3–U6 74HCT154, U7–U9 74HCT138 (the decoders); U10–U15 6 × 74HCT273 (the control registers); U16 74HCT74, U17 74ACT74; U104 the 24 MHz oscillator; U105 74ACT157, U106 74ACT00, U107 74HCT32, U108 74ACT04, U138 74HCT08; U109–U116 8 × 74F161 (the capture address and the post-trigger count); U117–U119 74HCT541 (the status and CA read-back)</td>
<td>Decodes the local bus; holds the controls; makes every drive enable; runs the capture, the one-cycle DMA sequencer and the card's clock.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ffedd5;border:3px solid #c2410c;border-radius:3px"></span></td>
<td><b>The host link</b></td><td>A1 Raspberry Pi Pico 2; U1 74LVC245; D1 1N5817</td>
<td>USB to the Mac; the card's local bus at 5 V from the Pico's 3.3 V pins.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#f3f4f6;border:3px solid #4b5563;border-radius:3px"></span></td>
<td><b>The front edge</b></td><td>S1 the MODE switch; D2 DRIVE (red), D3 LISTEN (green), D4 POWER (green); U143, U144 TIL311 hex digits</td>
<td>The mode, the lamps, and a two-digit status the firmware shows.</td></tr>
</tbody>
</table>

In all: **144 numbered chips** (U1 to U144), 6 of them GALs, plus the Pico; 308 parts with the resistors, capacitors,
lamps, switch and connectors. Only the CPU card is bigger.

**How it is laid out.** With the card standing, the bus connectors are at the bottom. The front edge, at the top,
carries what a person needs: the three lamps, the two status digits, the Pico with its USB socket facing out, and the
MODE switch, whose lever stands just past the edge. Slot 0 is the front slot, so all of these are always in view. The
slices fill most of the board in columns, the drive registers in the lower rows near the connectors.

## 5. Inside the card

![The block diagram, drawn as the card stands. Along the bottom, the bus connectors J1, J2 and J3 with their lines: the
address and BE0-BE3 (blue), the data D0-D31 (green), the strobes, -ACK, -WAIT, CLK, -RES, -IRQ0-7 and every -BREQ and
-BGNT (red), and the local link LR0-31 with the CPU card's control lines, FAULT, STALL, -CPUIN and -MMUIN (black): 167
lines sampled. Every line goes up into the 22 slices (teal, at the right), each a 74ACT574 sample register, a CY7C199
RAM and a 74HCT541 to the local bus, with a 74HCT574 drive register in slices 0-18 (pink, inside). A2-A31 and the
strobes -MRD, -MWR and -IACK go to the trigger (yellow, in the middle), which sends TRIG to the slices' capture control.
The control logic (violet, at the left), joined to the bus both ways, takes CLK, -CLK and -BGNT0 in and gives CLK and
-CLK (alone), XCLK and -XCLKEN out; it sends the sample clock, the write, the capture address and the drive enables to
the slices, SETUP to the trigger, and the open-collector controls to U139, U141 and U142, the 7406s (pink), which pull
-ACK, -WAIT, -LOCK, -IRQ0-7, -BREQ0 and PWROK. Across the middle runs the card's local bus (XD0-7, XA0-6, -XWR, -XRD),
in the host link's orange, joining the control logic, the trigger's setup, the slices, the host link above (the Pico and
a 74LVC245, orange, with its USB to the front edge) and the status digits (grey, the front edge, at the top
left)](images/debug-card-block-diagram.svg)

Two paths cross the card. **Up** from the bus: every one of the 167 lines goes into a slice's sample register, and the
capture logic decides when the sample registers take a sample and when the RAMs store it. **Across**, on the local bus:
the Pico writes the controls and the drive registers, reads the samples back, and fills the trigger RAMs. In DRIVE a
third path runs **down**: the drive registers onto the bus, each group switched on by GAL DBDRV as section 2 describes.

The card has five GALs of control, each with one job:

- **DBADR** decodes the local bus's register number and strobes into the decoders' enables.
- **DBDRV** makes every drive enable, from `DRIVE`, ALONE, the group bits, `-CPUIN` and `-MMUIN` (section 2).
- **DBCAP**, clocked by the sample clock, runs the capture: armed, running, counting after the trigger, done
  (section 7).
- **DBSEQ**, clocked by `CLK`, runs one bus cycle by DMA per GO (section 8).
- **DBCLK**, clocked by the 24 MHz oscillator, makes `CLK` when the card is alone, `XCLK` for the CPU card, and the
  12 MHz sample clock (sections 9 and 10).

A sixth, **DBTRIG**, makes the trigger (section 7).

## 6. The slices: 167 lines in 22 pieces

The card cuts its 167 lines into **22 slices of up to eight** (slices 8, 10 and 21 are not full). The register number of
a slice's drive register and of its sample is the slice's number in hex. Every slice is the same little circuit:

![Above, one slice, slice 0 drawn (D0-D7): eight lines in to U18, a 74ACT574 sample register that takes the lines at
each sample; the slice's own 8-bit bus from it to U19, a CY7C199 capture RAM (32K x 8, one sample an address) addressed
by CA14-0, the capture address shared by all the slices; then U20, a 74HCT541, onto the local bus XD0-7 for the Pico to
read. Below, U21, a 74HCT574 drive register (slices 0-18 only), loaded from XD0-7 and driving the same eight lines while
its group is enabled. Below that, all 22 slices in a row as tall teal columns, each numbered and labelled with its
lines, and at its foot its drive group in pink: 0-3 D (D0-31); 4-8 BUS (A2-31, BE0-3, -MRD, -MWR, -IACK); 9-10 SYS
(-RES, -BREQ3-10, CLK, -CLK, -FAST); 11 GNT (-BGNT3-10); 12-15 LR (LR0-31); 16-18 J3 (the CPU card's control lines);
19-21 none, no drive register, though 7406s of their own pull some of their lines (PWROK, -LOCK, -IRQ0-7, -BREQ0,
-BGNT0, -ACK, -WAIT, FAULT, FC0-3, STALL, -CPUIN, -MMUIN)](images/debug-card-slices.svg)

- a **sample register** (74ACT574) takes the eight lines at each edge of the sample clock;
- a **capture RAM** (CY7C199, 32K × 8) beside it on the slice's own 8-bit bus stores one sample at each address;
- a **buffer** (74HCT541) lets the Pico read the slice's bus;
- in slices 0 to 18, a **drive register** (74HCT574), written by the Pico, can put a value onto the same eight lines in
  DRIVE.

**Who drives a slice's bus.** The sample register and the RAM share it. While a capture runs, the sample register drives
it and the RAM stores what it shows. Afterwards the RAM drives it, showing the sample at the capture address, and the
Pico reads the stored samples through the buffer. With LIVE set the sample register drives it at all times, so the Pico
reads the lines as they were at the last sample.

| Slice | Its lines, bit 0 first | Drive group |
|---|---|---|
| 0–3 | `D0`–`D7`, `D8`–`D15`, `D16`–`D23`, `D24`–`D31` | D |
| 4–6 | `A2`–`A9`, `A10`–`A17`, `A18`–`A25` | BUS |
| 7 | `A26`–`A31`, `BE0`, `BE1` | BUS |
| 8 | `BE2`, `BE3`, `-MRD`, `-MWR`, `-IACK` | BUS |
| 9 | `-RES`, `-BREQ3`–`-BREQ9` | SYS |
| 10 | `-BREQ10`, `CLK`, `-CLK`, `-FAST` | SYS (not `CLK`, `-CLK`) |
| 11 | `-BGNT3`–`-BGNT10` | GNT (the SYS bit, with its own enable) |
| 12–15 | `LR0`–`LR31` | LR |
| 16 | `RSRC0`–`RSRC3`, `RDST0`–`RDST2`, `MEM0` | J3 |
| 17 | `MEM1`, `MEM2`, `SIZE0`, `SIZE1`, `SIGNED`, `SUPER`, `TLBW`, `CRSEL0` | J3 |
| 18 | `CRSEL1`, `CRSEL2`, `-WSTB`, `LOCKREQ`, `PCINC`, `MARPC`, `MARINC`, `CCLK` | J3 |
| 19 | `PWROK`, `-LOCK`, `-IRQ0`–`-IRQ5` | — |
| 20 | `-IRQ6`, `-IRQ7`, `-BREQ0`, `-BGNT0`, `-ACK`, `-WAIT`, `FAULT`, `FC0` | — |
| 21 | `FC1`–`FC3`, `STALL`, `-CPUIN`, `-MMUIN` | — |

A line's bit is its place in its row: in slice 8 `-IACK` is bit 4, and in slice 20 `-ACK` is bit 4. Slices 19 to 21
have no drive register. The lines in them that the card can pull (`-ACK`, `-WAIT`, `-LOCK`, `-BREQ0`, `-IRQ0`–`-IRQ7`,
`PWROK`) have open-collector 7406s of their own, and `CLK` and `-CLK` come from GAL DBCLK, not from slice 10's
register.

## 7. LISTEN: recording the machine

**When to sample.** The sample clock is one of two, chosen by SCLKSEL in CTRL1:

- **`CLK`** (SCLKSEL = 0): one sample per bus clock, at `CLK`'s rising edge, the moment a bus cycle (and a microcycle)
  ends. The samples then read like a trace of the bus, a cycle a line. 32,768 samples are about **11 ms** of the machine
  at 3 MHz.
- **12 MHz** (SCLKSEL = 1), the card's oscillator halved: four samples per microcycle, taken whatever the machine's
  clock is doing, like an ordinary logic analyser's. 32,768 are about **2.7 ms**. This is for looking at timing and
  glitches.

**Where samples go.** The 22 capture RAMs share one address, the **capture address** CA, made by four 74F161 counters.
Each address holds one sample of all 167 lines. A sample is taken at the sample clock's rising edge and written in the
half period that follows, and CA moves on by one after each write. CA has 15 bits for the RAMs, so it goes round a
**ring** of 32,768 addresses; a 16th bit, read as bit 7 of register `42`, says that it has gone round at least once.

![The capture as a ring of 32,768 addresses (CA14-0), the write position going round clockwise. A yellow arc, the n
samples after the trigger, runs from a red mark, the trigger's sample, to a second red mark, the stop: CA. The rest of
the ring, teal, holds the samples kept from before the trigger. Beside it four steps: 1, ARM: every sample edge the
sample registers take all 167 lines and the RAMs write them at CA, which steps by one; at 32,768 it goes back to 0, the
oldest is overwritten, and bit 7 of register 42 says the ring has wrapped. 2, the trigger: a bus cycle at an address a
pattern matches; from that edge the post-trigger counter counts. 3, n samples later, DONE: the capture stops; CA points
one past the last sample written, and the trigger's sample is at CA - n - 1. 4, reading back, oldest first: from CA
round to CA - 1 if the ring wrapped, from 0 if not](images/debug-card-ring.svg)

**A capture, step by step.** GAL DBCAP runs it, clocked by the sample clock:

1. **ARM** (a write to `45`) sets the ARM flag (status bit 5), and the post-trigger counter loads the count the host
   wrote to `42` and `43`.
2. At the next sample edge, if the switch is at LISTEN, the capture **runs** (status bit 3, ACT). From then on every
   sample is written at CA, and CA steps on, round and round the ring, overwriting the oldest.
3. At the sample edge that finds the trigger, the **post-trigger counter** starts counting, one per sample.
4. When it has counted n samples, the capture is **done** (status bit 4, DONE). The sample of that last edge is still
   written, so CA points one past the last sample.

So with a post-trigger count of n, the trigger's own sample is at **CA − n − 1**, the n samples after it follow it, and
everything before it in the ring is what came before the trigger. The count is written as **65,536 − n**: the counter
counts up to `FFFF` and stops there. `FFFF` keeps one sample after the trigger; `FF00` keeps 256. A count bigger than
the ring overwrites the trigger's own sample. Moving the switch to DRIVE abandons a capture: it never reaches DONE.

**The trigger is a lookup, not a comparator.** A comparator would test the address against one value. The card instead
splits the address into two halves, and each half addresses a small RAM:

![The trigger. At the top, the address of the bus cycle in two halves, A31 to A17 and A16 to A2, 15 bits each. The high
half addresses RAM B (U131), the low half RAM A (U129), both CY7C199 32K x 8, in which bit i belongs to pattern i. In
the example, B's bit 0 is 1 at 000C, A's bit 0 is 1 at 0000. Their eight bits each go to U133 and U134, two 74HCT08s,
which make M0-M7, bit i of A AND bit i of B. GAL DBTRIG (U120) takes M0-M7, -MRD, -MWR and -IACK (a bus cycle), TNOW
(trigger now, from the host) and SETUP (no trigger while being set up), and makes TRIG = TNOW, or a bus cycle that any M
matches; TRIG goes to GAL DBCAP. Below, a note: while SETUP is 1, eight 74HCT157s switch the RAMs' address inputs from
the bus to the host's setup address TS, and the host writes each RAM's byte at every
address](images/debug-card-trigger.svg)

- **RAM A** is addressed by `A16`–`A2`, **RAM B** by `A31`–`A17`. Each holds a byte at each of its 32,768 addresses,
  and **bit i of each byte belongs to pattern i**: there are eight patterns, 0 to 7.
- Pattern i **matches** a bus cycle when bit i of RAM A's byte (at the cycle's low half) and bit i of RAM B's byte (at
  its high half) are both 1. Two 74HCT08s AND the RAMs' bits together into `M0`–`M7`.
- **GAL DBTRIG** makes `TRIG`: never while the RAMs are being set up; otherwise when the host asks with TNOW, or when a
  bus cycle runs (`-MRD`, `-MWR` or `-IACK` low) at an address that any pattern matches. Reads and writes trigger alike.

So a pattern is any set of low halves with any set of high halves. One word is a single 1 in each RAM. A **mask**, an
address with some bits that do not matter, is a 1 at every value those bits can take. A **range** within one 128 KiB
block (one high half) is a run of 1s in RAM A. All of these cost nothing more than different contents in the RAMs.

**Setting the trigger up.** With SETUP (CTRL1 bit 3) set, eight 74HCT157s switch both RAMs' address inputs from the
bus to the host's **setup address** TS (registers `48` and `49`); two 74HCT541s put the local bus's data on the RAMs'
data pins; and a write to `4A` or `4B` writes RAM A's or RAM B's byte at TS. Nothing clears the RAMs, and at power-on
they hold anything, so the firmware writes both of them whole, all 65,536 bytes, before the first armed capture.

**Reading it back.** After DONE, registers `41` and `42` give the final CA. The host writes CAPCLR (`4C`) to bring CA
back to 0, and steps it on with CSTEP (`47`): at each address it reads the slices it wants, `00` to `15`, then writes
CSTEP to move on. Once the ring has wrapped, starting at the final CA gives the samples oldest first. The Mac's tool
turns them into a trace a bus cycle a line, or a file for a waveform viewer such as GTKWave.

## 8. DRIVE beside a running CPU: one bus cycle by DMA

The most common use beside a running machine: read or write memory or a device, while the CPU runs or is halted. The
card does it **one bus cycle at a time**, by DMA, through the arbiter, exactly as a disk card's DMA engine would.

1. The Pico writes the cycle into the drive registers of slices 0 to 8: the data, the address, the byte enables and
   which strobe, `-MRD` (a read) or `-MWR` (a write). For a write it sets DMAWR (CTRL1 bit 6), which lets the data's
   drive registers on.
2. The Pico writes **GO** (`44`). The GO flag, status bit 2, is set.
3. **GAL DBSEQ**, clocked by `CLK`, asks for the bus on `-BREQ0`, waits for the grant `-BGNT0`, runs exactly one bus
   cycle (longer if a slow card holds it with `-WAIT`), and lets the bus go.
4. At the cycle's end the sample registers take every line, and in the half clock after it the capture RAMs store them
   at CA: a **snapshot** of the cycle as it ended. So a read's data, and whether a card answered with `-ACK`, are kept.
   CA then moves on by one, so a run of DMA cycles leaves its snapshots at consecutive addresses.
5. GO clears. The Pico, which has been reading the status until bit 2 is 0, reads the snapshot.

![A DMA write as waveforms over six clocks, 0 to 2000 ns, with the CPU, MMU/data and memory cards in and the switch at
DRIVE. CLK at the top, its rising edges numbered 1 to 5. GO (status bit 2) rises when the host writes it, before edge 1,
and falls at edge 4. -BREQ0 falls at edge 1 (the card asks) and rises at edge 4. -BGNT0 falls just after edge 2 (the
arbiter grants) and rises just after edge 5. A, BE, -MWR: the MMU/data card's until edge 2, nobody's from edge 2 to edge
3, the debug card's from edge 3 to edge 4 (changing just after edge 3), nobody's until edge 5, then the MMU/data card's
again. D0-D31: nobody's except from edge 3 to edge 4, the word from the card. -ACK low from a little after edge 3 until
just after edge 4: the memory card. SNAP high from edge 4 to edge 5: the sample registers took the lines at edge 4. A
key explains a band as a value on the lines, grey as changing and not valid yet, a dashed line as nobody driving, and a
square line as a single line high or low](images/debug-card-dma-timing.svg)

| `CLK` edge | What happens |
|---|---|
| before 1 | the host writes GO: status bit 2 is 1 |
| 1 | DBSEQ asks: `-BREQ0` goes low |
| 2 | the arbiter, finding the bus free, grants slot 0: `-BGNT0` goes low (status bit 1). While the grant is out the MMU/data card's drivers are off |
| 3 | the cycle: DBSEQ turns on the drive registers of the address, the byte enables and the strobe, and, for a write, the data. The memory card answers with `-ACK` |
| 4 | the cycle ends (a card holding `-WAIT` low would hold it here): the memory card takes the write, and the sample registers take every line. SNAP: GO clears, `-BREQ0` is let go, the drivers turn off |
| 5 | SNAP ends; the arbiter takes back `-BGNT0` and the MMU/data card has the bus again |

From GO to done is three or four clocks, about 1 to 1.3 µs at 3 MHz: three clocks from edge 1, and GO may come at any
time in the clock before it. Another card's request or a held `-LOCK` can delay the grant. The CPU waits only if it
wants the bus while the grant is out; otherwise it runs on. The design expects a few hundred kilobytes a second over
USB, enough to load a kernel in well under a second (not measured).

**The other lines it can pull beside a running CPU.** With the switch at DRIVE, and with no ALONE needed:

- **the interrupt lines**: register `4E` has a bit for each of `-IRQ0`–`-IRQ7`, and a 1 pulls that line low through a
  7406, as a device would. It is the way to test the CPU card's interrupt logic, or an interrupt handler, without the
  device. The register is held clear whenever the switch is at LISTEN, so moving the switch lets every line go at once;
  back at DRIVE they stay let go until `4E` is written again.
- **`-ACK`, `-WAIT` and `-LOCK`**, from ODACK, ODWAIT (CTRL0 bits 6, 7) and ODLOCK (CTRL1 bit 0): to answer a cycle, to
  hold one, or to keep the bus.
- **the machine's reset**: MRES, bit 7 of `49`, pulls `PWROK`, the power supply's "power good" line, low. The CPU card
  then holds its reset (`-RES`) low from its next clock edge, as it does while the power supply is coming up. This
  lets the host hold the machine in reset with nobody at the RESET button, to switch the CPU card's clock (section 10)
  or to restart a program it has loaded. It is not for loading a program: `-RES` also holds the arbiter, so no DMA
  cycle is granted meanwhile, and the firmware refuses one.

## 9. DRIVE alone: testing one card

With the CPU card and the MMU/data card pulled out, nothing else makes the clock or the reset or runs the bus. With
ALONE set, the debug card does all three:

- **GAL DBCLK** makes `CLK` and `-CLK` from the card's 24 MHz oscillator: divided by eight, 3 MHz, high in the first
  four of its eight phases, as the CPU card makes it. With CLKRUN (CTRL1 bit 1) it runs; without it, each **STEP**
  (`46`) gives one whole clock period and stops with `CLK` high. (The first STEP after power-on only brings DBCLK's
  counter to its stopping place, with no rising edge; the firmware gives one first.)
- **The bus cycle needs no grant**: the card is the only master, and the group bits put the drive registers on the bus
  directly. GO, too, runs its cycle with no request.
- The SYS group drives **`-RES`**, the other slots' requests **`-BREQ3`–`-BREQ10`**, **`-FAST`**, and, with the
  MMU/data card out, the grants **`-BGNT3`–`-BGNT10`**. So a disk card's DMA engine, say, can be handed the bus and
  watched.
- So a **memory, I/O, disk or video card can be tested by itself**, a register at a time, every line it answers with
  recorded.
- With **only the MMU/data card** in, the card plays the CPU's side of the local link: it sets the J3 control lines for
  one microcycle, gives the clock, and reads back what the MMU/data card answers (its result on `LR0`–`LR31`, `FAULT`,
  `STALL`). A TLB, a fault or a byte-steering case can be checked a microcycle at a time. Here one guard is the
  firmware's, not the wiring's: the MMU/data card can drive the result bus too, and the firmware refuses to drive
  `LR0`–`LR31` while the J3 lines it is driving tell that card to drive them. With the CPU card out nothing else drives
  J3, so the firmware drives it idle as soon as ALONE is set.

## 10. Clocking the machine a phase at a time

In either mode the card can become the CPU card's clock. XCLKEN (CTRL1 bit 7) pulls the bus line `-XCLKEN` low, and
the CPU card's clock selector then takes the card's `XCLK` as its oscillator instead of its own:

![Stepping the machine on XCLK, eight STEPs in a row. XCLK: one short pulse in each STEP, high for one period of the
card's oscillator. The CPU card's phase: 0 before the first pulse, then 1, 2, 3 ... 7, 0, each changing at a pulse's
rising edge. CLK: high in phases 0-3, falling at the pulse that starts phase 4 and rising at the pulse that starts phase
0. Below: eight STEPs are one microcycle, one bus clock, and nothing moves between them; with CLKRUN as well XCLK runs
at 12 MHz and the machine at 1.5 MHz; the time between STEPs is the host's, milliseconds or hours. A key shows a band as
a value on the lines and a square line as a single line](images/debug-card-xclk.svg)

- **One STEP** (`46`) is one `XCLK` pulse, high for one oscillator period: one edge for the CPU card, so **one of its
  eight phases**, with nothing moving between steps. Eight STEPs are one microcycle, one bus clock.
- **With CLKRUN** as well, `XCLK` runs at 12 MHz, half the card's oscillator, and the machine at 1.5 MHz, half speed.
- **XCLKEN must only change while the machine is held in reset.** The CPU card's clock selector is a plain switch, and
  a change in the middle of a phase can cut that phase short. Hold the CPU card's RESET button, or, at DRIVE, set MRES
  (section 8). With no firmware running, `CRESN` clears XCLKEN, so the CPU card keeps its own oscillator.

`XCLK` and `-XCLKEN` are the card's own two lines, the only ones it drives at LISTEN: no other card drives them, so
nothing can fight. So at LISTEN the host can step a program and record it. A capture sampling on `CLK` takes one sample
per eight STEPs. Or LIVE with the 12 MHz sample clock lets the sample registers follow the lines, so between STEPs the
slices show the lines as they stand.

## 11. The host link and the front edge

- **The Pico 2** runs at 3.3 V. A 74LVC245 joins its eight data pins to the card's 5 V local bus, and a Pico pin sets
  the 245's direction. Seven more pins give the register number, two the strobes. One more is `CRESN`, the card's
  reset: a pull-down holds it low until the firmware runs, and the firmware drives it low before anything else.
- **The card's 5 V.** With the machine off the Pico still runs from USB, and a pin driven high would feed the card's
  unpowered chips through their inputs. So two 10k resistors halve the card's +5 V onto one of the Pico's analog
  inputs. The firmware reads it before every command, and every 10 ms while it waits for one, and counts the card as
  powered above 4.0 V. If the machine is off it drives nothing and says so; if the machine goes off under it, it lets
  go of the local bus, and resets the card at the first command after the power is back.
- The Pico draws its power from the backplane's 5 V through a Schottky diode (D1), or from the USB cable, so it runs
  from either.

![The front edge as the card stands, to scale from the board: the left-hand 130 mm of the edge. From the left: three
round lamps, DRIVE (D2, red), LISTEN (D3, green) and POWER (D4, green); two TIL311 hex digits, U143 the high digit and
U144 the low digit; A1, the Pico 2, a long orange board standing back from the edge with its USB socket at the edge,
facing out; and S1, the MODE switch, its lever standing about 4 mm past the edge, DRIVE printed at the left end of its
travel and LISTEN at the right. A 10 mm scale bar. A note says the DRIVE lamp is red, LISTEN and POWER green, and which
end of S1's travel is LISTEN is to be checked on the part with a meter](images/debug-card-front-edge.svg)

**The status display.** Two TIL311 digits show a byte written to `4D`. A TIL311 holds its own latch, decoder and LED
drivers, so the digits keep the last byte written; until the firmware first writes them they show whatever they woke up
with. While the Mac has not written its own byte, the firmware shows its state:

| High digit: what the card is doing | Low digit: what the last command ran into |
|---|---|
| 0 idle | 0 nothing |
| 1 armed | 1 no answer from the card |
| 2 capturing | 2 a time-out |
| 3 a capture done | 3 no `-ACK` |
| 4 alone | 4 refused |
| 5 the CPU card on `XCLK` | 5 a mistyped command |

**The lamps.** DRIVE (red) and LISTEN (green) are lit by a 7406 from the switch's net, so they show the mode the card
is really in, whichever end of the switch is which. POWER (green) shows the card has +5 V, as on every card.

## 12. Setting the card up

The card has no jumpers. Setting it up is loading the firmware once, putting the card in slot 0, and checking that the
Mac can talk to it.

1. **Load the firmware into the Pico**, once, before the card is first used (how to build the file `dbgcard.uf2` is
   in section 14). Hold the Pico's BOOTSEL button while plugging its USB socket into the Mac: it shows as a disk named
   `RP2350`. Copy `dbgcard.uf2` onto it. The Pico restarts as a USB serial port, `/dev/cu.usbmodem…`.
2. **Switch the machine off** and put the card in **slot 0**, the front slot, its front edge (lamps, digits, switch)
   at the top.
3. **Set the switch to LISTEN** for the first power-on, so that nothing can be driven. Go by the lamps rather than the
   lever: which end of the switch's travel is LISTEN is still to be checked on the part (section 15).
4. **Plug the USB cable** from the Pico into the Mac. The Pico runs from USB; the firmware finds the card's 5 V off and
   drives nothing.
5. **Switch the machine on.** POWER and the green LISTEN lamp light. Once the firmware has written the digits they
   show `00`: idle, nothing wrong.
6. **On the Mac**, in the P32W folder, ask for the card's state: `python3 tools/dbgcard.py status`. It finds the
   Pico's port by itself (or give it with `-p`), and prints the status register decoded, CTRL0, CTRL1, the capture
   address and which cards are in. With the CPU and MMU/data cards in, both should show as in. A card that is in but
   reads as out (a broken pin, say) would let the card drive against it, so look at its connector before using DRIVE.
7. **For DRIVE**, move the switch: the red DRIVE lamp lights and status bit 0 reads 1. To let go of every line at once,
   at any time, move it back to LISTEN.

## 13. Worked examples

### 13.1 Writing a word by DMA, and reading it back

The machine is running with the CPU, MMU/data and memory cards in, the switch at DRIVE, and the host writes the word
`0x5A5A_1234` to the physical address `0x0018_0000` (in the first memory card). From the Mac it is one command,
`python3 tools/dbgcard.py write 180000 5A5A1234` (the tool's numbers are hexadecimal). Here is what happens on the
card's local bus, step by step.

**Setting it up.** CTRL0 is `00`: ALONE is clear, so the card will ask the arbiter.

1. `41` ← `40`: DMAWR (bit 6) set, so the cycle drives the data; the sample clock is `CLK` and LIVE is off.
2. The data, slices 0–3, lowest byte first: `00` ← `34`, `01` ← `12`, `02` ← `5A`, `03` ← `5A`.
3. The address. The bus has no `A0` or `A1`, so slices 4 to 7 take the address from `A2` up: `0x0018_0000` shifted
   right by two is `0x0006_0000`. Slice 4 holds `A2`–`A9`, the lowest byte of that, `00`; slice 5, `A10`–`A17`, `00`;
   slice 6, `A18`–`A25`, `06`. Slice 7 holds `A26`–`A31` in bits 0 to 5, all 0 here, and `BE0` and `BE1` in bits 6 and
   7, both 1 for a word: `C0`. So `04` ← `00`, `05` ← `00`, `06` ← `06`, `07` ← `C0`.
4. Slice 8: `BE2` (bit 0) and `BE3` (bit 1) both 1; `-MRD` (bit 2) 1, not a read; `-MWR` (bit 3) 0, a write; `-IACK`
   (bit 4) 1. That is `0001 0111` in binary: `08` ← `17`.
5. `44`: GO. Status bit 2 goes to 1.
6. Read `40` until bit 2 is 0. On the bus, four of the edges of section 8 have run: request, grant, the cycle, the
   snapshot. The arbiter takes the grant back at the next clock edge, before the Pico can start another cycle.

**Reading it back.** The same, a read:

1. `41` ← `00`: DMAWR clear, so the data's drive registers stay off and the memory card drives the data.
2. `4C` (CAPCLR): CA = 0, so the snapshot lands at address 0.
3. Slices 4 to 7 as before; slice 8 now has `-MRD` 0 and `-MWR` 1: `0001 1011`, `08` ← `1B`.
4. `44` (GO); read `40` until bit 2 is 0. The snapshot was written at CA = 0, and CA moved on to 1.
5. `4C` again: CA back to 0, so the slices show the snapshot.
6. Read `00` to `03`: `34 12 5A 5A`, the word, lowest byte first. Read `14`, slice 20: bit 4 is `-ACK`, 0, so the
   memory card answered. (A 1 there would mean nobody answered: a wrong address.)

From the Mac, `python3 tools/dbgcard.py read 180000` prints the word. `load` and `save` move whole files this way, a
word a cycle.

### 13.2 Recording the bus around one address

The switch at LISTEN, the machine running. We want to see what happens around the moment a program touches the word
`0x0018_0000`: the trigger is any bus cycle, read or write, at that word, and we keep 256 samples after it, one a bus
clock. From the Mac: `python3 tools/dbgcard.py capture -t 180000 -n 100 --trace trace.txt` (`-n 100` is 256 in
hexadecimal). On the card's local bus:

**The trigger, pattern 0.** The address's two halves: `0x0018_0000` shifted right by two is `0x0006_0000`. Its low 15
bits, `A16`–`A2`, are `0000`; the rest, `A31`–`A17`, are `0x0006_0000` shifted right by 15, `000C`. So pattern 0
matches when RAM A's bit 0 is 1 at `0000` and RAM B's bit 0 is 1 at `000C`.

1. `41` ← `08`: SETUP. The trigger is off, and the RAMs' addresses come from TS.
2. For every setup address t from `0000` to `7FFF`: `48` ← t's low byte, `49` ← its high bits, `4A` ← RAM A's byte,
   `4B` ← RAM B's byte. Here RAM A's byte is `01` at t = `0000` and `00` everywhere else; RAM B's is `01` at t = `000C`
   and `00` everywhere else. (That is 32,768 addresses, every byte of both RAMs: they hold anything at power-on. The
   firmware writes `49` only when the high bits change, 128 times in all, so the whole fill is 3 × 32,768 + 128 =
   98,432 writes.)
3. `41` ← `00`: SETUP off, the sample clock `CLK` (`04` would choose 12 MHz).
4. The count: 65,536 − 256 = 65,280 = `FF00`, so `42` ← `00`, `43` ← `FF`.
5. `4C` (CA = 0); `45` (ARM).
6. Read `40` until bit 4, DONE, is 1. If no cycle triggers it, `41` ← `10` (TNOW) forces the trigger by hand; the n
   samples after it are still taken, then DONE. Then `41` ← `00`.

**Reading it back.** Read `41` and `42`: the final CA, and bit 7 of `42`, whether the ring wrapped. The trigger's own
sample is at CA − 257 (CA − n − 1 with n = 256). If the ring wrapped, the oldest sample is at CA itself; if not, at 0.
Write CAPCLR, CSTEP up to the oldest, and for each address read `00` to `15` and write `47` (CSTEP). Each sample gives
the 22 slices' bytes: slices 4 to 8 the cycle's address and strobes, slices 0 to 3 its data, slice 20 whether it was
answered. The tool does all of this, oldest first, and writes a trace a bus cycle a line, or with `--vcd` a file for a
waveform viewer.

**What to expect.** At 3 MHz, 256 samples after the trigger are about 85 µs of the program. The samples before the
trigger reach back as far as the ring holds: 32,768 − 257 = 32,511 samples, about 11 ms, if the capture ran that long
before the trigger.

### 13.3 Stepping the CPU a phase at a time

The CPU card in, the switch either way (but a capture, step 5, runs only at LISTEN). We put the CPU card on the debug
card's clock, step it through one microcycle, run it at half speed, and give it back its own oscillator.

1. **Hold the machine in reset.** Hold the CPU card's RESET button; or, with the switch at DRIVE,
   `python3 tools/dbgcard.py reset --hold`, which sets MRES (bit 7 of `49`) and pulls `PWROK` low.
2. **Switch the clock**: `41` ← `80`, XCLKEN (from the Mac, `python3 tools/dbgcard.py raw "XCLK ON"`, which refuses
   unless `-RES` is low). The CPU card's clock stops: `XCLK` stands low.
3. **Let go of the reset** (release the button, or `reset --release`). The CPU card's reset is a register clocked by
   its own clock, so `-RES` rises only at the next `XCLK` pulse.
4. **One phase**: `46` (STEP), from the Mac `python3 tools/dbgcard.py step`. One pulse of `XCLK`, one of the CPU's
   eight phases; nothing moves until the next STEP. `step 8` gives eight: one microcycle, one bus clock.
5. **To watch it**: `41` ← `A4` (XCLKEN, LIVE and SCLKSEL, the 12 MHz sample clock): the sample registers follow the
   lines, so between STEPs a read of any slice shows its lines as they stand. Or, with the switch at LISTEN, arm a
   capture as in 13.2, keeping XCLKEN set in every write of `41`: then each eight STEPs give one sample. (At DRIVE a
   capture does not start: section 7.)
6. **Run at half speed**: `41` ← `82` (XCLKEN and CLKRUN): `XCLK` runs at 12 MHz, the machine at 1.5 MHz. `41` ← `80`
   stops it again.
7. **Give the CPU card its oscillator back**: hold the reset as in step 1, then `41` ← `00` (`raw "XCLK OFF"`), then
   let go.

## 14. How the design was checked, and where its files are

The card has not been built. Details of every check are in section 14 of
[the debug card: theory of operation](debug-card-theory.md).

- **The files.** The netlist is `generators/card_debug.py`; the six GALs' fuse files are in `hardware/gal/debug/`; the
  board is in `hardware/debug-card/kicad/`. The Pico's firmware is `hardware/debug-card/firmware/`, and its README
  lists every command. The Mac's tool is `tools/dbgcard.py`.
- **Building the firmware**, with the Raspberry Pi Pico SDK 2.x, its compiler and `cmake`: in
  `hardware/debug-card/firmware`, with `PICO_SDK_PATH` set to the SDK,
  `cmake -S . -B build && cmake --build build` makes `build/dbgcard.uf2`.
- Every GAL's equations were checked against their specification, for every input, and the six fuse files through
  their fuse maps (`p32jed.py`). The netlist passed its electrical checks: every pin connected or declared unused.
- **The card as wired, gate by gate** (`generators/sim_debug.py`, in `make test`, with the Pico played by a script of
  local-bus operations):
  - *listen*: the card beside the CPU, MMU/data and memory cards while they run `hello`, one sample a `CLK`; read back
    after HALT, the samples hold every bus cycle from the capture's start to HALT as the bus carried it (768 samples,
    355 cycles), and `-CPUIN` and `-MMUIN` low in every one;
  - *dma*: one DMA write beside a CPU polling the word (`dma_test`), which halts with `5A5A1234`; then a DMA read of the
    word, whose snapshot holds its address, `-MRD` and `-ACK` low, and the data: the example of section 13.1;
  - *alone*: the debug and memory cards: a word written and read back on the card's own clock; the status display; the
    reset clearing GO, ARM and STEP; the interrupt lines pulled in DRIVE and none in LISTEN; the grants and `-FAST`;
    and the guard of section 2: with `-MMUIN` or `-CPUIN` held low, the enables they forbid stay off;
  - *xclk*: the debug and CPU cards: ten STEPs advance the CPU's phase by exactly ten; CLKRUN a phase per two
    oscillator periods.
- **The firmware itself** (`generators/sim_dbgfw.py`, in `make test`): its own `core.c`, compiled for the Mac, against
  the same netlist, with the Mac's tool: memory written and read alone and by DMA beside a running CPU (words, bytes,
  halfwords, blocks, a read held by `-WAIT`, a file loaded and saved); captures with trigger patterns and ranges, the
  12 MHz mode and the ring's wrap; the CPU card stepped on `XCLK`; the local bus's strobe limits; the machine held in
  reset by MRES; the CPU card's side of J3 played to an MMU/data card alone, with the firmware's guard tried for all
  128 settings of RSRC and CRSEL; and the machine switched off and on with no command between.
- **From power-up**: the card's registers and RAMs started at 1 and at random instead of 0, alone and on the
  backplane's own netlist (`sim_backplane.py`).
- **Timing**: the timing pass times the card alone in its 12 MHz mode: every path meets the oscillator's 41.7 ns, at
  41.0 ns worst case (22.6 ns typical). The capture RAMs' write has 15.7 ns in hand for its data at the worst case.
- **Decisions**: the card and slot 0 are D50 and D64; the 12 MHz mode D73; `XCLK` D76; the status display and the
  mode switch at the edge D100; the write timing, the power-on state, the ring's wrap bit and the interrupt register
  D101; the guard `-CPUIN` / `-MMUIN` D102; the 7406s D128; the firmware D135; the 5 V sense and MRES D136; the
  upright silkscreen D150; the firmware's 5 V watch D151; the power-up runs D153.

Not covered by these tests: the trigger RAMs written whole (98,432 local-bus writes): the tests take the simulator's
RAMs, which start at 0, and set only the bytes they need.

## 15. What is not yet confirmed

- **Not built, not ordered.** Ken is holding the card (since 2026-12-02). Every time on this page is a design figure
  from the datasheets.
- **Which end of S1 is LISTEN.** The silkscreen puts LISTEN at the end of the lever's travel next to the switch's
  grounded pin, taking the usual slide switch; the maker's drawing could not be fetched. To be checked on the part with
  a meter before the board is ordered. The lamps show the true mode either way.
- **The lamps' colours** (DRIVE red, LISTEN green) are only in the parts' descriptions; the parts list says "LED 3mm",
  and the render's generic lamp models are all one colour.
- **The status digits** are to be checked upright with the front edge up, and the board files in the fab's own viewer,
  before the order.
- **The capture's last write is not cleared by the reset.** After power-on, or a capture whose sample clock stopped
  high (the machine stepped on `XCLK`), the RAMs' write can be left pending and CA does not count meanwhile. The
  firmware works round it by running the 12 MHz sample clock for a moment; no change to the card is proposed.
- **The trigger RAMs written whole** have not been exercised (section 14).
- **The 12 MHz mode** meets the 24 MHz oscillator's 41.7 ns period with 0.7 ns to spare at worst case: a thin margin,
  from the datasheets.
- **3 MHz with every part at its slowest** is being checked again (since 2026-12-08). The timing check times only the
  latest-arriving path into each line, and that hid the memory cards' reads, which, timed on their own, miss by about
  20 to 30 ns with every part at its datasheet maximum. With typical parts the machine is in time with room to spare.
- **A Rev 2 is being designed** (D156, on the branch `design/front-panel`, not merged). It adds register `4F` (a
  74HCT74 driving `-CONREQ` and `-PANELIN` through the 7406's two spare gates) and samples the four front-panel lines in
  slice 10's spare bits, so that the card can act as a software front panel. Rev 1's files are unchanged, and this page
  describes Rev 1.
- Anything that needs a real card on the bench: the USB speed, the capture at 12 MHz on real lines, and the card's
  drivers on a full backplane.
