# Debug card: how it works

The debug card is the P32W's test bench, built into the machine. It sits in its own slot at the front, connected to
every signal on the backplane, and to a Mac by USB. It has two modes, chosen by a switch. In **LISTEN** it is a logic
analyser: it records every line of the bus, the CPU's private link included, and drives nothing at all. In **DRIVE** it
can take over: borrow the bus to read and write memory while the CPU runs, clock the machine a step at a time, or, with
the CPU cards pulled out, run the bus itself to test one card at a time.

This page explains the card with pictures, for a reader who knows 74-series logic but has never seen the P32W. The
full theory of operation, with every register, every slice and its open questions, is
[the debug card: theory of operation](debug-card-theory.md); the card's summary is [the debug card](debug-card.md).
The netlist (the list of every part and connection) is `generators/card_debug.py`; the Pico's firmware is in
`hardware/debug-card/firmware`, and the Mac's side is `tools/dbgcard.py`.

**How the card stands today.** The card is designed, its board is laid out and routed and passes the pre-order check,
and its firmware is written and run against the card's netlist in simulation, but it has not been ordered or built: Ken
is holding it (2026-12-02). Nothing on this page has been measured on a real card. Where the page gives a time, it is
what the card **is designed to** do, from the parts' datasheets.

> **Pictures to come.** The pictures on this page are marked *Picture to come* until the shared drawing style for
> these pages is settled. The text says what each picture will show.

*Picture to come: the board (the KiCad render), standing as it does in the machine with its bus connectors at the
bottom, the mode switch, the lamps, the two hex digits and the Pico's USB socket at the top (the front edge), each area
tinted in its colour from the table in section 3.*

## 1. Where the card sits in the machine

The P32W is a 32-bit computer built from ordinary logic chips on large cards (9U, 340 mm deep, the size used in
industrial card racks). The cards stand in a **backplane**, a board lying flat in the frame that carries the same wires,
**the bus**, to every card.

*Picture to come: the backplane from above with its ten slots: slot 0 the debug card (highlighted), slot 1 the CPU card,
slot 2 the MMU / data card, slots 3 to 9 memory, I/O, disk and video. The bus drawn past all ten; the local link drawn
joining slots 0, 1 and 2; the request lines from every slot drawn reaching slot 0 as well as slot 2. A USB cable from
the debug card's front edge to a Mac.*

- **Slot 0 is the debug card's own.** It is the front slot, and it is wired to more than any other: the whole bus (J1
  and J2), the **request and grant lines of every other slot** (so it sees what the arbiter sees), a request and grant
  pair of its own, and **the local link** (J3), the private wires between the CPU card and the MMU / data card.
- **The CPU card** (slot 1) runs the program, and makes the clock and the reset for every card.
- **The MMU / data card** (slot 2) runs the CPU's bus cycles, and its **arbiter** decides which card may use the bus.
  Slot 0's request has the highest priority, so the debug card can always get in.
- **The other cards** (slots 3 to 9) are the ones the debug card most often tests.

**The connectors.** Each card has three 96-pin connectors (DIN 41612) along its bottom edge: J1 (the bus cycle: address,
data, byte enables, strobes, `-ACK`, `-WAIT`), J2 (the clock, reset, interrupts, bus requests and grants) and J3 (the
local link, in slots 0 to 2). The debug card uses all three, **167 lines** in all.

**Words this page uses.**

- A **logic analyser** records many digital signals at once, sample after sample, so they can be looked at afterwards.
  A **sample** is the state of every line at one moment. A **trigger** is the condition that says "this is the moment
  to keep".
- A **bus cycle** is one read or write on the bus, normally one tick of the bus clock `CLK`: 333 ns at the normal
  3 MHz. The **bus master** runs it; the **arbiter** decides who is master.
- **DMA** (direct memory access): a card other than the CPU running bus cycles to memory.
- The **local link** is the private set of wires between the CPU card and the MMU / data card, on J3. It carries the
  CPU's result bus (`LR0`–`LR31`) and the parts of each microcode step that say what memory should do.
- **Microcode** is the CPU's inner program, one step (a **microcycle**) per tick of `CLK`.
- **Three-state** outputs can drive a line high or low, or let go of it entirely. **Open-drain** outputs can only pull
  a line low.
- The **Pico 2** is a small Raspberry Pi microcontroller board. On this card it is the **host link**: it talks to the
  Mac over USB and to the card's own registers.
- A **GAL** is a programmable logic chip (here the ATF22V10C); its logic is written as equations in the netlist.

**Conventions.**

- A signal whose name starts with a dash, such as `-BREQ0`, is **active-low**: it does its job at 0 V.
- Numbers in hexadecimal are written `0x0018_0000`; the underscore only groups the digits. The card's own register
  addresses, on its local bus, are written as two hex digits: `40`, `4C`.

## 2. The two modes

The **MODE switch** at the front edge has two positions, LISTEN and DRIVE, and two lamps show which: LISTEN green,
DRIVE red.

*Picture to come: the card in two halves side by side. LISTEN: every line drawn as an arrow into the card's sample
latches, and every driver drawn greyed out with a padlock. DRIVE: the drive registers' arrows out onto the bus, grouped
by colour (the bus cycle, the system lines, the local link), and the capture showing only a snapshot of each cycle.*

- **LISTEN.** The card records, and drives nothing. This is guaranteed **by wiring, not by software**: the switch's
  LISTEN position holds every driver's enable off, so a bug in the firmware cannot disturb a running machine.
- **DRIVE.** The card can drive the lines it is allowed to, and records a **snapshot** of each bus cycle it runs.

**It never drives against a card that is in.** The CPU card ties a line on J3, `-CPUIN`, to its ground, and the MMU /
data card ties another, `-MMUIN`. The debug card pulls both up through 10k, so each reads low only while that card is in
its slot. GAL DBDRV, which makes every drive enable, reads them:

| Cards in | What the debug card may drive "alone" |
|---|---|
| neither | everything: the clock, reset, the requests and grants, the bus cycle, the local link |
| the MMU / data card only | the clock, reset, the other slots' requests, and the CPU's side of the local link (to test the MMU / data card); **not** the bus cycle's lines or the grants, which are that card's |
| the CPU card | nothing alone: it may only borrow the bus through the arbiter, like any other card |

Running a cycle beside a running CPU always goes through the arbiter's grant, and that is its protection.

## 3. The card at a glance

*Picture to come: the tinted render again, labelled with the area names below.*

The colours below are the ones used for the card's areas in every picture on this page.

<table>
<thead><tr><th></th><th>Area</th><th>Parts</th><th>What it does</th></tr></thead>
<tbody>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#0f766e;border:2px solid #0f766e;border-radius:3px"></span></td>
<td><b>Capture slices</b></td><td>22 × 74ACT574 sample latches; 22 × CY7C199 capture RAMs (32K × 8); 22 × 74HCT541</td>
<td>Record all 167 lines, sample after sample, in a circular buffer.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#be185d;border:2px solid #be185d;border-radius:3px"></span></td>
<td><b>Drive registers</b></td><td>19 × 74HCT574; 3 × 7406 (open-drain lines); the interrupt register</td>
<td>Hold the values the card puts on the lines in DRIVE.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#a16207;border:2px solid #a16207;border-radius:3px"></span></td>
<td><b>Trigger</b></td><td>two trigger RAMs</td>
<td>Say which addresses start a capture: any mask or range, at no extra logic.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#6d28d9;border:2px solid #6d28d9;border-radius:3px"></span></td>
<td><b>Control</b></td><td>GALs DBDRV, DBCAP, DBSEQ, DBCLK, DBTRIG, DBADR; the address counter; the control and status registers</td>
<td>The modes and enables, the capture, the one-cycle DMA sequencer, the clock.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#1d4ed8;border:2px solid #1d4ed8;border-radius:3px"></span></td>
<td><b>Host link</b></td><td>Raspberry Pi Pico 2; 74LVC245; the card's local bus</td>
<td>USB to the Mac; reads and writes the card's registers.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#c2410c;border:2px solid #c2410c;border-radius:3px"></span></td>
<td><b>Front panel</b></td><td>MODE switch S1; LISTEN, DRIVE and POWER lamps; two TIL311 hex digits</td>
<td>The mode, and a two-digit status the firmware shows.</td></tr>
</tbody>
</table>

In all: **144 chips**, 6 of them GALs, plus the Pico; 308 parts. It is the largest card after the CPU card, and the one
that makes every other card testable.

**How it is laid out.** With the card standing, the bus connectors are at the bottom. The front edge, at the top,
carries what a person needs: the MODE switch (its lever standing just past the edge), the lamps, the two hex digits
showing the firmware's status, and the Pico with its USB socket facing out. Slot 0 is the front slot, with its parts
facing the front, so all of these are always in view.

## 4. The slices: 167 lines in 22 pieces

The card cuts its 167 lines into **22 slices of eight**. Each slice is the same little circuit:

*Picture to come: one slice: eight lines in; a 74ACT574 sample latch; a CY7C199 RAM on the same eight wires; a 74HCT541
onto the card's local bus for the Pico to read; and, for slices 0 to 18, a 74HCT574 drive register back out onto the
eight lines. Then all 22 slices in a row, each labelled with what it carries and coloured by group.*

- a **sample latch** (74ACT574) that takes the eight lines at each sample;
- a **capture RAM** (CY7C199) that stores the samples, one per address;
- a **buffer** (74HCT541) that lets the Pico read the slice;
- for slices 0 to 18, a **drive register** (74HCT574) that can put values onto the same eight lines in DRIVE.

| Slices | What they carry | Drive group |
|---|---|---|
| 0–3 | the data, `D0`–`D31` | D |
| 4–8 | the address `A2`–`A31`, the byte enables, `-MRD`, `-MWR`, `-IACK` | BUS |
| 9–11 | reset, the bus requests and grants of slots 3 to 10, `CLK`, `-CLK`, `-FAST` | SYS (the grants their own) |
| 12–15 | the local link's result bus, `LR0`–`LR31` | LR |
| 16–18 | the local link's control lines from the CPU card | J3 |
| 19–21 | `PWROK`, `-LOCK`, the interrupts, slot 0's request and grant, `-ACK`, `-WAIT`, the MMU / data card's fault lines and `STALL`, `-CPUIN`, `-MMUIN` | listened to only |

The lines in slices 19 to 21 are only listened to; the ones the card can pull (`-ACK`, `-WAIT`, `-LOCK`, `-IRQ0`–`-IRQ7`,
`-BREQ0`) have open-drain drivers of their own (7406s), and `CLK` and `-CLK` come from GAL DBCLK.

## 5. LISTEN: recording the machine

**When to sample.** Normally once per bus cycle, at the rising edge of `CLK`: the state at the end of each cycle (and
each microcycle, which is the same edge). Those samples read like the emulators' traces. For a closer look there is a
faster mode: the card's own oscillator halved, 12 MHz, four samples per microcycle, to see glitches and timing.

**Where samples go.** An address counter steps the 22 RAMs together: each address holds one sample of all 167 lines.
The buffer is **circular**: it keeps running, overwriting the oldest samples, until the trigger; then it runs on for a
chosen number of samples and stops. So the capture can hold what happened before the trigger as well as after. A bit
tells the host whether the buffer has gone all the way round.

*Picture to come: the 32,768 sample addresses as a ring, the write position going round; the trigger marked, with the
samples kept before it and the chosen count after it, and the stop point.*

**The trigger is a lookup, not a comparator.** The address on the bus is split into two halves, and each half addresses
a small **trigger RAM**. The Mac fills those RAMs beforehand: a 1 stored at a value means "this half matches". The
capture triggers when both halves match. So a single address, a mask, or any range costs nothing more than different
contents in the RAMs, and there are **8 independent patterns**.

**Reading it back.** After the capture the Pico reads the RAMs, slice by slice and address by address, over the card's
local bus, and sends them to the Mac. A Mac tool turns them into a trace in the emulator's own format for the bus, or a
file for a waveform viewer.

## 6. DRIVE: borrowing the bus

The most common use beside a running machine: read or write memory or a device, while the CPU is halted or even
running. The card does it **one bus cycle at a time**, as DMA, through the arbiter.

1. The Pico writes the cycle into the drive registers: the address, the byte enables, read or write, and the data.
2. The Pico says **GO**.
3. **GAL DBSEQ**, clocked by `CLK`, asks for the bus on `-BREQ0`, waits for the grant `-BGNT0`, runs exactly one bus
   cycle (holding it while a slow card pulls `-WAIT`), and lets the bus go.
4. At the cycle's end the sample latches take every line, and the next clock writes them into the capture RAMs as a
   **snapshot**. So a read's data, and whether a card answered (`-ACK`), are kept.
5. The Pico reads the result.

At USB speed that is a few hundred kilobytes a second: a kernel loads in well under a second.

### A worked example: writing a word by DMA

The machine is running, the switch is at DRIVE, and the host writes the word `0x5A5A_1234` to the physical address
`0x0018_0000` (in the first memory card's first bank).

*Picture to come: the five `CLK` edges below as waveforms: `CLK`, `-BREQ0`, `-BGNT0`, the card's address and `-MWR` (a
band), `D` (a band), `-ACK`, and the snapshot write. A key for a single line, a band, the shading for "not yet valid",
and the middle line for "nobody driving".*

**Setting it up**, on the card's local bus:

- Slices 0–3 get the data, low byte first: `34 12 5A 5A`.
- Slices 4–7 get the address bits `A2` and up, and the first two byte enables: the word address `0x0018_0000` shifted
  right by two is `0x0006_0000`, so the bytes are `00 00 06`, and slice 7 is `C0` (`A26`–`A31` all 0, `BE0` and `BE1` on).
- Slice 8 gets `17`: `BE2` and `BE3` on, `-MRD` high, `-MWR` low (a write), `-IACK` high.
- The host writes **GO**.

**On the bus:**

| `CLK` edge | What happens |
|---|---|
| 1 | DBSEQ asks: `-BREQ0` goes low |
| 2 | the arbiter, finding the bus free, grants: `-BGNT0` goes low. The MMU / data card's drivers go off while the grant is out |
| 3 | the cycle: the card drives the address, the byte enables, `-MWR` and the data. The memory card pulls `-ACK` and, in the second half of the clock, writes |
| 4 | the cycle ends. The sample latches take every line. GO clears, `-BREQ0` is released, the drivers go off |
| 5 | the arbiter drops `-BGNT0`; the MMU / data card has the bus back |

From GO to done is three or four clocks, about 1 to 1.3 µs. The CPU is held (`STALL`) only if it wants the bus in those
clocks; otherwise it runs on. Reading the word back is the same with `-MRD` low instead; the snapshot then holds the word
in slices 0–3 and `-ACK` in slice 20.

## 7. DRIVE alone: testing one card

With the CPU card and the MMU / data card pulled out, nothing else makes the clock or the reset. Then the debug card
does:

- **GAL DBCLK** makes `CLK` and `-CLK` from the card's oscillator, or one edge per command, and the card drives `-RES`.
- The cycle sequencer needs no grant: the card is the only master.
- So a **memory, I/O, disk or video card can be tested by itself**, a register at a time, every line it answers with
  recorded.
- With **only the MMU / data card** in, the card plays the CPU's side of the local link: it sets the J3 lines for one
  microcycle, pulses the commit and the write strobe as the CPU card would, and reads back what the MMU / data card
  answers (the result, `FAULT`, its cause, `STALL`). Any TLB, fault or byte-steering case can be checked a microcycle
  at a time.
- It can also play the other slots' bus requests, to test the arbiter.

## 8. Clocking the machine a phase at a time

In either mode, the card can become the CPU card's clock. Setting a bit in the card's control register pulls the bus
line `-XCLKEN` low, and the CPU card then takes the card's `XCLK` as its oscillator:

- **12 MHz** from GAL DBCLK, a machine running at 1.5 MHz; or
- **one edge per STEP command**, which is one of the CPU's eight phases per press, with nothing moving between.

With LISTEN recording at each `CLK`, the Mac can step a program a phase or a bus cycle at a time and read back every
cycle. `XCLK` and `-XCLKEN` are the card's own two lines, the only ones it drives in LISTEN; nothing else drives them.

In DRIVE, the card can also hold the whole machine in reset from the Mac, by pulling the power-good line `PWROK` low.

## 9. The host link

*Picture to come: the Pico at the front edge with its USB socket; a 74LVC245 between its 3.3 V pins and the card's 5 V
local bus; the local bus running to the slices' buffers and drive registers and to the control and status registers.*

- **The Pico 2** runs at 3.3 V, and a 74LVC245 joins it to the card's 5 V **local bus**: eight data lines, seven address
  lines and read and write strobes. Every slice, the control and status registers, the trigger RAMs and the address
  counter are registers on that bus.
- Before it drives anything, the firmware checks the machine is powered: two resistors halve the card's +5 V onto one of
  the Pico's analog inputs.
- **The status display**, two TIL311 hexadecimal digits at the front edge, shows a byte the firmware writes.
- The card **answers no bus address**: it is a tester only, and P32W software cannot see it.

## 10. How it was checked

The card has not been built. Its design was checked in these ways (details on
[the theory of operation](debug-card-theory.md) §14):

- every GAL's equations against its specification, for every input;
- the netlist's electrical checks;
- **at gate level, as wired**: a capture in LISTEN while a program runs; DMA writes and reads beside a running CPU; the
  card alone with a memory card;
- **the firmware itself**, run against the card's gate-level netlist in `make test`, through every function the card
  has, playing the CPU to an MMU / data card alone among them.

Before an order, by hand: which end of the MODE switch is LISTEN (with a meter on the part), that the hex digits stand
upright with the front edge up, and the board files in the fab's own viewer.
