# Backplane: how it works

The backplane is the board every other card plugs into. It has no processor, no memory and almost no chips: it is
sockets and copper. It carries the same wires, **the bus**, to all ten slots, so that any card can talk to any other.
It also holds the few parts that belong to the whole machine rather than to one card: the resistors that hold the
shared lines high, the clock's termination, the power entry, and a chip that holds the machine in reset until the
power is good.

This page explains the backplane with pictures, for a reader who knows 74-series logic but has never seen the P32W.
The full theory of operation, with every net and the design's history and open questions, is
[the backplane: theory of operation](backplane-theory.md). The board's summary and parts list are
[the backplane](backplane.md), and every pin of the bus is listed in [the bus](bus.md). The netlist (the list of
every part and connection) is `generators/card_backplane.py`; the board is drawn and routed by
`generators/p32backplane.py`.

**How the board stands today.** The backplane is designed, laid out, routed and checked, but it has not been ordered
or built: Ken is holding it (2026-12-02). Nothing on this page has been measured on a real board. Where the page gives
a time or a current, it is what the board **is designed to** do, from the parts' datasheets and the board file.

**A change in waiting.** A revision of the backplane is being designed on the branch `design/front-panel`
([decisions](decisions.md), D156): slot 3 would become the front panel's own slot, with the local link run on to it.
Nothing on this page has changed for it yet; this page describes the backplane as it is on the main branch.

![The backplane lying flat, the front (slot 0) at the left: ten slots of three sockets each, and at the back (right)
the pull-ups, the clock termination, the power-good chip and the power bolts, enlarged beside the
board](images/backplane-render-tinted.png)

*The board as it lies in the frame, the front (slot 0) at the left. Each area is outlined in its colour from the table
in section 3; the back field is drawn again, larger, at the right.*

## 1. Where the backplane sits in the machine

The P32W is a 32-bit computer built from ordinary logic chips on large cards (9U, 340 mm deep, the size used in
industrial card racks). The backplane lies flat at the bottom of the frame. Every card stands upright in it, with its
connectors at the bottom, like books on a shelf.

![The machine from the side: the backplane flat at the bottom, ten cards standing in it, slot 0 at the front (left),
the +5 V supply arriving at the back (right)](images/backplane-in-the-machine.svg)

| Slot | Card | What it does in the machine |
|---|---|---|
| 0 | [the debug card](debug-card-how-it-works.md) | lets a Mac watch every signal, or drive the machine itself |
| 1 | [the CPU card](cpu-card-how-it-works.md) | runs the program; makes the bus clock and the reset |
| 2 | [the MMU / data card](mmu-card-how-it-works.md) | the CPU's door to the bus; also decides who may use the bus |
| 3 to 9 | [memory](mem-card-how-it-works.md), [I/O](io-card-how-it-works.md), [disk](disk-card-how-it-works.md), [video](video-card-how-it-works.md) | any of these, in any of these slots |

Seven general slots are enough for a full machine: four memory cards, the I/O card, the disk card and the video card.

The **front** of the backplane is slot 0's end. The **back** is the other end, past slot 9, and holds every part that
is not a socket. Every card goes in with its parts facing the front.

**Words this page uses.**

- A **bus** is a set of wires shared by several cards. On the P32W the bus carries memory cycles, interrupts, the
  clock, reset and power.
- A **bus cycle** is one transfer on the bus: one read or one write. It takes one tick of the clock `CLK`, 333 ns at
  the normal 3 MHz.
- The **bus master** is the card running the cycle: it puts out the address and says read or write. A **slave**
  only answers. Most of the time the master is the MMU / data card, working for the CPU; the disk card and the debug
  card can also become masters.
- A **strobe** is a signal that says "now": `-MRD` (memory read) and `-MWR` (memory write) mark a cycle as a read or
  a write.
- **Pulled up**: a resistor to +5 V holds a line high whenever nothing else pulls it down.
- **Open-drain** (or open-collector) outputs can only pull a line low; they never drive it high. Many cards can share
  one such line, and a pull-up resistor brings it high when none of them is pulling. A normal output, which drives
  both high and low, is called **totem-pole**.
- **Three-state** outputs can drive high, drive low, or let go of the line entirely, so that another card can drive
  it.
- The **local link** is a private set of wires between the CPU card and the MMU / data card, on the third connector.
  It never reaches the other cards.

**Conventions.**

- A signal whose name starts with a dash, such as `-ACK`, is **active-low**: it does its job when it is at 0 V.
- Numbers in hexadecimal are written `0x0100_0000`; the underscore only groups the digits.
- Each socket position is named by its slot and connector: S5J1 is slot 5's J1 socket. A pin is named by its
  connector, row and number, such as J1 B28. A pin name is a place on the connector, not a signal: the signal `-ACK`
  is on pin J1 B28.

## 2. What the backplane does

The backplane does five jobs:

1. **It carries the bus** to every slot: the same pin of the same connector is joined in all ten slots.
2. **It carries the request lines**, which are not shared: each slot has its own pair of wires to the arbiter, the
   circuit (on the MMU / data card) that decides which card may use the bus.
3. **It carries the local link** between slots 0, 1 and 2 only.
4. **It holds the parts no card can hold**: if a card held a line's pull-up resistor, the line would float with that
   card pulled out. So the pull-ups, the clock's termination and the power-good chip are on the backplane.
5. **It brings in the power**: +5 V and ground from the supply to every card.

The backplane's wiring is not drawn by hand. The file that defines the bus, `generators/p32bus.py`, gives the net of
every pin in every slot, and the backplane's netlist is made from it. The cards take their pins from the same file,
so the backplane and the cards cannot disagree.

## 3. The board at a glance

The colours below are the ones used for the board's areas in every picture on this page, and in the tinted picture of
the board at the top of the page.

<table>
<thead><tr><th></th><th>Area</th><th>Parts</th><th>What it does</th></tr></thead>
<tbody>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#f3f4f6;border:3px solid #4b5563;border-radius:3px"></span></td>
<td><b>Sockets</b></td><td>S0J1 to S9J3: 30 × DIN 41612, 96 pins (3 rows of 32)</td>
<td>Three sockets per slot, mating each card's J1, J2 and J3.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ede9fe;border:3px solid #6d28d9;border-radius:3px"></span></td>
<td><b>Pull-ups</b></td><td>RN1 (2.2k × 8); RN2–RN12 (10k × 8); R2–R4, R6, R9–R11</td>
<td>Hold the shared lines high when nobody drives them.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fce7f3;border:3px solid #be185d;border-radius:3px"></span></td>
<td><b>Clock termination</b></td><td>R7, C1 on <code>CLK</code>; R8, C2 on <code>-CLK</code> (100 Ω and 150 pF each)</td>
<td>Stops the clock's edges bouncing back from the end of the line.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ffedd5;border:3px solid #c2410c;border-radius:3px"></span></td>
<td><b>Power good</b></td><td>U1 TL7705A; R5 10k (<code>PWROK</code>'s pull-up); C45 100 nF, C46 10 µF, C47 100 nF</td>
<td>Holds <code>PWROK</code> low until +5 V has been good for about 130 ms.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#eedfd0;border:3px solid #78350f;border-radius:3px"></span></td>
<td><b>Power</b></td><td>P1–P4: two pairs of M4 bolts; C43, C44 1000 µF; C3–C42 (100 nF beside each socket, 10 µF a slot); D1 +5V LED and R1 1k</td>
<td>The supply's thick wires bolt on at the back; the capacitors steady the supply at every slot; the LED, at the front edge, shows the power is on.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ffffff;border:3px solid #6b7280;border-radius:3px"></span></td>
<td><b>Mounting holes</b></td><td>H1–H18: M3, plated, on ground</td>
<td>Bolt the board to the frame's rails.</td></tr>
</tbody>
</table>

**How it is laid out.** The board is 477 mm long and 394.7 mm wide. The ten slots run from left (slot 0, the front)
to right, 1.5 inches (38.1 mm) apart. Each slot is a column of three sockets: J1, then J2, then J3. Past slot 9, at
the back, is a field with all the other parts: the pull-ups, the termination, the TL7705A and the power bolts. The
only parts at the front are the +5V LED and its resistor, where they can be seen.

The board is 14 mm longer than the cards' connector edge at each end. The frame's rails bolt to those two strips,
and most of the mounting holes are in them.

## 4. Three kinds of wire

![The ten slots seen from above, each a column of three sockets: an address line running straight past all ten slots
on J1 to its pull-up; slot 5's request pair on J2 joining slots 5, 2 and 0; the local link on J3 joining slots 0, 1
and 2 only](images/backplane-wires.svg)

### 4.1 The bused lines: the same pin in every slot

Most of the backplane is bused lines. Each one is a single straight track that passes the same pin in all ten slots.

- **J1 carries the bus cycle** (70 lines): the data `D0`–`D31`, the address `A2`–`A31`, the byte enables
  `BE0`–`BE3` (which of the four bytes a cycle uses), the strobes `-MRD` and `-MWR`, and the two answer lines
  `-ACK` ("I am answering") and `-WAIT` ("give me another clock"). `A0` and `A1` are not on the bus: the byte enables
  do their job.
- **J2 carries the system's control lines** (17 lines): the clock `CLK` and its opposite `-CLK`; the reset `-RES` and
  the power-good line `PWROK`; the eight interrupt lines `-IRQ0`–`-IRQ7`; `-IACK` (the interrupt acknowledge strobe);
  `-LOCK` (keep the bus for one more cycle); `-FAST` (the 4 MHz clock is selected); and `XCLK`, `-XCLKEN` (the debug
  card's clock for the CPU).
- **J2 also has 19 spare pins**, bused like the rest, so that a later signal needs no new backplane.

### 4.2 The request lines: a pair of wires per slot

A card that wants to become bus master must ask, and it must be told yes. If every card shared one request line, the
arbiter could not tell who was asking. So each slot from 3 to 9 has its own pair:

- **`-BREQn`**, the request, from slot *n*'s pin J2 A16;
- **`-BGNTn`**, the grant, back to slot *n*'s pin J2 A17.

Each pair runs from its slot to its own pins in **slot 2**, where the arbiter is, and in **slot 0**, so the debug card
sees every request just as the arbiter does. The debug card has a pair of its own, `-BREQ0` and `-BGNT0`, to slot 2.
(The bus definition also has a slot 10 and a pair for it; this backplane has no slot 10, so that pair joins only slots
0 and 2.)

### 4.3 The local link: slots 0, 1 and 2 only

The third connector, J3, joins only the first three slots. In slots 1 and 2 it is the local link between the CPU card
and the MMU / data card: 62 lines, including the 32-bit result bus and the parts of each microcode step that say what
memory should do (**microcode** is the CPU's inner program, one step per clock, that carries out each instruction). In
slot 0 the debug card can listen to the link, or, with the CPU card out, play the CPU's side of it. In slots 3 to 9,
J3 carries only power.

Keeping the link off the bus means that the bus carries only plain memory cycles. Any card can be a master, any number
of memory cards can answer, and no card needs to understand the CPU's microcode.

### 4.4 Power on every connector

Every socket carries power in the same pattern:

![The three rows of 32 pins of a socket, J1 and J3 above and J2 below, with the +5 V, ground and signal pins
coloured](images/backplane-pins.svg)

- pins 1 and 2 of every row: +5 V;
- pins 31 and 32 of every row: ground;
- row B's odd pins 3 to 29: ground, a guard between rows A and C;
- on J2, row B's even pins 4 to 30: +5 V as well.

So each card has 32 +5 V pins and 60 ground pins, spread along its whole edge.

## 5. The pull-ups

When no card drives a line, it must not float: a floating CMOS input can sit half way and waste power or read
randomly. The backplane's rule is simple: **every bus line that no card drives with a totem-pole output gets a pull-up
resistor here, and no other line does.** The generator reads every card's netlist and fails if a line breaks the rule
either way.

The resistor values differ because the lines do different jobs:

| Lines | Value | Why that value |
|---|---|---|
| `-WAIT` | 680 Ω | It is let go half way through a cycle and must be high before the cycle ends: the fastest of all. |
| `-ACK`, `-LOCK` | 1k | They have a whole clock to rise. |
| `-MRD`, `-MWR`, `-IACK` | 1k | A strobe must end before the lines it goes with drift (below). |
| `-IRQ0`–`-IRQ7` | 2.2k | Interrupts are levels that stay put for many clocks. |
| `PWROK`, `-FAST` | 10k | Slow, steady levels. |
| `D0`–`D31`, `A2`–`A31`, `BE0`–`BE3` | 10k | Only to stop the inputs floating between cycles. |

**How fast a pulled-up line rises.** An open-drain line has no driver to pull it high: only the resistor, charging the
line's capacitance. Each of these lines is about 200 pF: ten sockets, the cards' inputs and about 40 cm of track. A
74HCT input reads high above 2.0 V, which the line reaches in about half of R × C. For 680 Ω that is about 70 ns; for
1k about 100 ns; for 10k about 1 µs, three whole clocks.

**Why the strobes have 1k, not 10k.** This is the step that makes the bus safe when one master hands over to another.
A master lets go of its strobe **while it is still low**: it turns its drivers off rather than first driving the
strobe high. With only 10k, `-MWR` would take about 1 µs to rise. Meanwhile the memory card, which writes whenever
`-MWR` is low in the second half of a clock, would write again, with an address and data nobody was driving any more.
It might be the same word again, or, once a line had drifted, a different one. With 1k the strobe is high in about
0.1 µs, while the 10k address and data lines have moved only a few tenths of a volt: the strobe always ends first.
(The gate-level simulations treat a pull-up as instant, so they could not show this; the reasoning is from the
netlists and the datasheets.)

**The lines with no pull-up** are those a card always drives: `CLK`, `-CLK` and `-RES` (from the CPU card), `XCLK` and
`-XCLKEN` (from the debug card). The request lines' pull-ups are on the MMU / data card, beside the arbiter, not here.
J3 has none.

## 6. The clock

`CLK` and `-CLK` come from the CPU card in slot 1, near one end of the board. One period of `CLK` is one bus cycle:
333 ns at 3 MHz, or 250 ns at 4 MHz with the CPU card's clock jumper. `CLK` is high in the first half of the cycle
and low in the second. Every card works from it.

![The CLK track from the CPU card in slot 1 straight past slot 9 to R7 and C1 at the back; below it, a sketch of a
clock edge ringing without the termination and clean with it](images/backplane-clock.svg)

**The termination.** A fast edge travelling along a long track bounces back from an open end, and the reflection can
make a card see two edges where there was one. So at the far end, past slot 9, each clock line has **100 Ω in series
with 150 pF to ground**. While an edge passes, the capacitor looks like a short and the 100 Ω soaks up the edge's
energy; once the line has settled, the capacitor is charged and no current flows, so the termination is no steady load
on the CPU card's driver. These values are a starting point, to be settled with a scope on the bench.

The other lines are not terminated: they change while the clock is steady and are only read at its edges, by which
time they have settled.

## 7. Power and reset

### 7.1 The supply

The machine runs from **one +5 V supply**, a switching supply of at least 30 A; 40 A is recommended. A full machine,
with four memory cards, is expected to draw about 17 A typically and about 30 A at the parts' datasheet worst case
([power budget](power-budget.md)). The supply is switched on its mains side: the backplane has no power switch. The
disk drives' +12 V does not go through the backplane; it comes from the supply's own 12 V output, or a second supply.

The power comes in at the back on **two pairs of M4 bolts**: P1 (+5 V) and P2 (ground) between the J1 and J2 rows,
and P3 (+5 V) and P4 (ground) between the J2 and J3 rows. Each takes a ring lug on thick (10 AWG) wire, and each pair
carries about half the current. Inside the board, two whole copper layers, one ground and one +5 V, carry it to every
socket's power pins. A 1000 µF capacitor stands beside each pair of bolts, and every slot has a 10 µF and a 100 nF
beside each socket.

### 7.2 Power good: the TL7705A

When the supply is switched on, +5 V rises over a few milliseconds. Chips started before it is steady can start in a
muddle. So **U1, a TL7705A supply supervisor**, watches +5 V and drives the bus line `PWROK`:

- `PWROK` stays low while +5 V is below **4.55 V**;
- once +5 V is above 4.55 V, `PWROK` stays low for about **130 ms** more (set by C46, 10 µF), then goes high;
- if +5 V ever dips below 4.55 V, `PWROK` goes low again at once.

![+5 V rising at switch-on and PWROK going high about 130 ms after +5 V passes 4.55 V; a dip below 4.55 V pulls
PWROK low at once, and it goes high again 130 ms after the supply recovers](images/backplane-power-good.svg)

The CPU card turns "not `PWROK`, or the RESET button" into the bus reset `-RES`, so every card is held in reset until
the power is good ([boot](boot.md) §1). `PWROK` is open-collector with a 10k pull-up, so the debug card can also pull
it low, to hold the whole machine in reset from the Mac.

## 8. A worked example: the disk card takes the bus

Here is the backplane at work when the disk card, in slot 5, wants to copy a sector into memory by itself (DMA, direct
memory access).

![Five panels: the disk card in slot 5 pulls -BREQ5 low; the arbiter in slot 2 pulls -BGNT5 low; for an instant
nobody drives the bus; the disk card drives it; both lines go high and the MMU / data card drives the bus
again](images/backplane-dma.svg)

1. **The request.** The disk card pulls its pin J2 A16 low. On the backplane that pin is the net `-BREQ5`, which runs
   to slot 2 (and slot 0) and nowhere else.
2. **The grant.** The arbiter on the MMU / data card looks at all the requests at each rising edge of `CLK`. When no
   grant is out and `-LOCK` is high (no card is in the middle of a locked pair of cycles), it grants the highest
   priority request: slot 0 first, then the highest-numbered slot. It pulls `-BGNT5` low, which the backplane carries
   back to slot 5's pin J2 A17.
3. **The hand-over.** The MMU / data card's address, byte-enable, data and strobe drivers let go of the bus. For an
   instant nobody drives those lines. The 10k pull-ups hold the address and data; the 1k pull-ups take the strobes
   high quickly, so no memory card sees a stray write (section 5).
4. **The disk card is master from the next clock.** It drives the address, the byte enables, `-MWR` and the data on
   J1. These lines are bused, so every card sees them, but only the memory card whose window holds the address answers.
   It pulls `-ACK` low (open-drain, through the backplane's 1k).
5. **Giving the bus back.** When it is done, the disk card lets go of the bus and releases `-BREQ5`, and the arbiter
   drops `-BGNT5`. The MMU / data card takes the bus back for the CPU.

The slot matters only in step 2: among slots 3 to 9, the card in the higher slot wins when two ask at the same edge. Nothing else about a card
depends on the slot it is in.

## 9. An empty slot

Nothing need be fitted in any slot from 3 to 9. An empty socket stays on every bused line and harms nothing:

- **No answer.** An address that the missing card would answer gets no `-ACK`; the 1k holds it high, and the MMU /
  data card makes the cycle a **bus error**, so a missing card never hangs the machine. The kernel finds out which
  cards are fitted this way.
- **No wait** (`-WAIT` held high by its 680 Ω) and **no interrupt** (`-IRQ` lines held high by RN1).
- **No request.** The MMU / data card's own 10k holds the slot's `-BREQ` high, so the slot is never granted.

Three slots are special. With **slot 0** empty, the CPU card keeps its own clock. With **slot 1** empty (the debug
card alone), the debug card makes the clock itself, and `-FAST` reads high: the 3 MHz setting. **Slot 2** must hold
the MMU / data card for anything but the debug card working alone: without it, nothing drives the grants.

## 10. Inside the board

![A cross-section of the six copper layers: F.Cu column a's tracks, In1 the ground plane, In2 column b's tracks, In3
short links, In4 the +5 V plane, B.Cu column c's tracks](images/backplane-layers.svg)

The board has **six copper layers**, 1.6 mm thick. Each socket has three columns of pins, a, b and c, and each
column's bused tracks run on their own layer:

| Layer | What is on it |
|---|---|
| F.Cu (top) | column a's tracks |
| In1 | the ground plane |
| In2 | column b's tracks |
| In3 | the request lines' short climbs to their pins, and a few short links |
| In4 | the +5 V plane |
| B.Cu (bottom) | column c's tracks |

So a solid plane lies between any two layers of long bus tracks. That keeps two parallel lines, 37 cm long, from
coupling into each other.

Each pin drops a short stub into the channel between its row and the next, and one straight track runs the length of
the channel past all ten slots, to its pull-up in the field at the back. The board was laid out and routed by its own
program, not by an autorouter, and KiCad's design-rule check finds no violations and nothing unconnected.

**Which way round the sockets go.** The socket is 96 contacts straight through, so electrically it would work either
way round; but its shell is keyed, so it decides which way a card can be pushed in. The board prints "a1" beside the
hole wired as pin a1 in every socket, and each socket is soldered with its own a1 there. Turned the other way, a card
would go in with every signal on the wrong pin and +5 V and ground swapped. This is to be checked with a real card
connector and socket before the board is ordered ([the backplane](backplane.md) §4).

## 11. How it was checked

The backplane has not been built. Its design was checked in these ways (details on
[the theory of operation](backplane-theory.md) §10):

- **Against the bus definition and every card**: every pin of every socket in every slot is checked against the bus
  file, and every card's netlist is plugged into every slot it may use, each pin the card uses checked to be wired
  there. The pull-up rule is checked against every card's drivers.
- **The board file itself**: KiCad's design-rule check (no violations, nothing unconnected), and a program that checks
  each socket's pins sit where the cards put theirs.
- **A program run on the board's own wiring**: `generators/sim_backplane.py` reads the finished board file pad by pad,
  plugs in the gate-level models of all the cards (four memory cards among them) in different slot orders, and runs a
  test program that ends with a DMA by the disk card, checked instruction by instruction against the emulator up to
  the DMA; the debug card's part is then run by hand. A second
  part plants over a hundred faults in the board's wiring and checks that each one is caught.

What is still to be settled on the bench: the clock termination's values, and which way round the sockets go.
