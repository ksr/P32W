# Backplane: how it works

*Designed and checked, not yet built (see "What is not yet confirmed" at the end).*

The backplane is the board every other card plugs into. It has no processor, no memory and almost no chips: it is
sockets and copper. It carries the same wires, **the bus**, to all ten slots, so that any card can talk to any other.
It also holds the few parts that belong to the whole machine rather than to one card:

- the resistors that hold the shared lines high;
- the **termination** at the far end of the clock line, which stops the clock's edges bouncing back;
- the point where the power comes in;
- a chip that holds the machine in reset until the power is good.

This page explains the backplane with pictures. It is written both for a hobbyist who knows what a gate, a
flip-flop and a bus are, and for a builder who reads schematics; neither needs to have seen the P32W before. For more:

- every net, the design's history and its open questions are on the page
  [the backplane: theory of operation](backplane-theory.md);
- a summary of the board and its parts list are on the page [the backplane](backplane.md);
- every pin of the bus is listed on the page [the bus](bus.md).

## 1. Where the backplane sits in the machine

The P32W is a 32-bit computer built from ordinary logic chips on large cards. A card is 9U high (366.7 mm, the
length of its connector edge, in the units of industrial card racks) and 340 mm deep, front to back. The backplane
lies flat at the bottom of the machine's frame. Every card stands upright in it, with its connectors at the bottom,
like books on a shelf. (The frame is built to fit: the backplane is wider than a standard 19-inch card rack.)

![The machine from the side: the backplane as a bar at the bottom carrying three coloured lines, address, data and
control, with a black line for the local link under slots 0 to 2 only; ten slots above it, eight with cards and two
free; arrows between each card and the lines it drives or listens to; the +5 V supply arriving at the back
(right)](images/backplane-in-the-machine.svg)

| Slot | Card | What it does in the machine |
|---|---|---|
| 0 | [the debug card](debug-card-how-it-works.md) | test equipment: a Mac, connected to it by USB, can watch every signal on the bus through it, or take over and drive the machine |
| 1 | [the CPU card](cpu-card-how-it-works.md) | runs the program; generates the clock `CLK` and the reset signal `-RES` |
| 2 | [the MMU/data card](mmu-card-how-it-works.md) | performs every read and write the CPU makes on the bus, and decides which card may use the bus |
| 3 to 9 | [memory](mem-card-how-it-works.md), [I/O](io-card-how-it-works.md), [disk](disk-card-how-it-works.md), [video](video-card-how-it-works.md) | any of these cards, in any slot from 3 to 9 |

Seven general slots are enough for a full machine: four memory cards, the I/O card, the disk card and the video card.

**The CPU is spread over two cards.** The CPU card works out what to do; the MMU/data card next to it does the actual
reads and writes on the bus. The CPU card never puts an address on the bus itself: it tells the MMU/data card what it
wants over a private set of wires, **the local link**. **MMU** stands for *memory management unit*: the part that
turns the addresses a program uses into the addresses of real memory, so that each program can have its own.

The **front** of the backplane is the end where slot 0 is. The **back** is the other end, past slot 9, and holds
nearly every part that is not a socket. Every card goes in with its parts facing the front.

**Words this page uses.**

- A **bus** is a set of wires shared by several cards. On the P32W the bus carries reads and writes, interrupts, the
  clock, the reset and power. A **net** is one electrical connection: one wire, with everything joined to it.
- A **bus cycle** is one transfer on the bus: one read or one write. It takes one **clock period** of `CLK`, 333 ns at
  the normal 3 MHz. (Section 3 shows one.)
- The **bus master** is the card running the cycle: it puts out the address and says read or write. The other cards
  only answer. Most of the time the master is the MMU/data card, acting for the CPU; the disk card and the debug card
  can also become masters.
- **DMA** (direct memory access) is a card other than the CPU's own reading or writing memory by itself, as master.
- A **strobe** is a signal that says "now": `-MRD` (memory read) and `-MWR` (memory write) mark a cycle as a read or
  a write.
- The **arbiter** is the circuit, on the MMU/data card, that decides which card may be master.
- An **interrupt** is a signal a device card raises to ask the CPU for attention.
- A **bus error** is what happens when the master runs a cycle and no card answers: the MMU/data card ends the
  cycle and tells the CPU, which stops the instruction and starts the operating system's error handling.
- The **kernel** is the heart of the operating system, P32W Unix.
- **Pulled up**: a resistor to +5 V holds a line high whenever nothing else pulls it down. A **resistor network**
  (RN on the board) is several resistors in one package; "10k × 8" is eight resistors of 10 kΩ.
- **Open-drain** (or open-collector) outputs can only pull a line low; they never drive it high. Many cards can share
  one such line, and a pull-up resistor brings it high when none of them is pulling. A normal output, which drives
  both high and low, is called **totem-pole**.
- **Three-state** outputs can drive high, drive low, or let go of the line entirely (turn off), so that another card
  can drive it. The address, data and strobes are driven by three-state outputs.
- **74HCT** is the family of logic chips most of the cards use, made in **CMOS**. A 74HCT input reads high above
  2.0 V and low below 0.8 V; an input left **floating** (connected to nothing that drives it) can sit in between,
  waste power and read either way.
- **Microcode** is the CPU's inner program: one step per clock period, that carries out each instruction.

**Conventions.**

- A signal whose name starts with a dash, such as `-ACK`, is **active-low**: it means "yes" when the wire is at 0 V.
  The one exception to the pattern is `-CLK`: it is simply `CLK` upside down, a second clock wire.
- Numbers in hexadecimal are written `0x0100_0000`; the underscore only groups the digits.
- The sockets are **DIN 41612** connectors, a standard type: 96 pins in three **rows** of 32, rows **A**, **B** and
  **C**, numbered 1 to 32 along the row. A pin is named by its connector, row and number, such as J1 B28.
- Each socket position is named by its slot and connector: S5J1 is slot 5's J1 socket. A pin name is a place on the
  connector, not a signal: the signal `-ACK` is on pin J1 B28.

## 2. What the backplane does

The backplane does five jobs:

1. **It carries the bus** to every slot: the same pin of the same connector is joined in all ten slots.
2. **It carries the request lines**, which are not shared: each slot has its own pair of wires to the arbiter.
3. **It carries the local link** between slots 0, 1 and 2 only.
4. **It carries the parts that must not sit on a card.** If a card held a line's pull-up resistor, the line would
   float whenever that card was removed. So the pull-ups, the clock's termination and the power-good chip are on the
   backplane.
5. **It brings in the power**: +5 V and ground from the supply to every card.

The backplane's wiring is not drawn by hand. One file defines the bus: it says which net every pin in every slot
connects to. The backplane is made from that file, and so are the cards' connectors, so the backplane and the cards
cannot disagree.

## 3. The bus at work: one cycle

Most of what follows (why some lines have stronger pull-ups than others, why only the clock is terminated, how a card
takes over the bus) depends on what happens during one bus cycle. Here is an ordinary read followed by an ordinary
write, as every card sees them on the backplane.

![Two clock periods of CLK, a read then a write: the address and byte enables valid from about 110 ns into each
cycle; -MRD low through the read and -MWR low through the write; the data driven in the read by the card that answers
and in the write by the master; -ACK pulled low by the answering card; -WAIT high throughout; each cycle ending at the
next rising edge of CLK, where the master checks -ACK](images/backplane-bus-cycle.svg)

1. **The cycle starts** when `CLK` rises. `CLK` is high in the first half of the cycle and low in the second.
2. **The master puts out the cycle**, about 110 ns in (the MMU/data card first turns the program's address into a
   memory address): the address on `A2`–`A31`, the byte enables `BE0`–`BE3` (which of the four bytes of the word
   the cycle uses), and either `-MRD` or `-MWR` low. In a write it puts out the data too.
3. **The card that owns the address answers** by pulling `-ACK` low ("I am answering"), as soon as its decoder has
   recognised the address. In a read it then puts its data on `D0`–`D31`.
4. **The cycle ends** at the next rising edge of `CLK`. There the master checks `-ACK`: low means the cycle worked,
   and a read's data is taken; still high means no card answered, a bus error. The master then lets the strobe go.

A slow card can pull **`-WAIT`** low ("give me another clock period"): the cycle then simply runs for another period
of `CLK`, and the master checks `-ACK` at the end of that one.

## 4. The board at a glance

![The backplane lying flat, the front (slot 0) at the left, with J1, J2 and J3 labelled at the left: ten slots of
three sockets each; at the back (right) the pull-ups, the clock termination, the power-good chip and the power
bolts, outlined in colour and shown again, enlarged and labelled, beside the board](images/backplane-render-tinted.png)

*The board as it lies in the frame. The colours, given again in the table below, are: violet the pull-ups, pink the
clock termination, teal the power-good chip, brown the power parts. The back of the board is shown again, enlarged,
on the right.*

These colours mark the board's areas in this picture, and the same areas wherever they appear in the other pictures
(the pull-up in the wiring and pull-up pictures, the termination in the clock picture). The sockets and mounting holes
are left untinted.

<table>
<thead><tr><th></th><th>Area</th><th>Parts</th><th>What it does</th></tr></thead>
<tbody>
<tr><td></td>
<td><b>Sockets</b></td><td>S0J1 to S9J3: 30 DIN 41612 sockets of 96 pins</td>
<td>Three sockets per slot, one for each of a card's connectors J1, J2 and J3.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ede9fe;border:3px solid #6d28d9;border-radius:3px"></span></td>
<td><b>Pull-ups</b></td><td>RN1 to RN12 (resistor networks); R2–R4, R6, R9–R11</td>
<td>Hold the shared lines high when no card drives them (section 6).</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fce7f3;border:3px solid #be185d;border-radius:3px"></span></td>
<td><b>Clock termination</b></td><td>R7 and C1 on <code>CLK</code>; R8 and C2 on <code>-CLK</code></td>
<td>Stops the clock's edges bouncing back from the end of the line (section 7).</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ccfbf1;border:3px solid #0f766e;border-radius:3px"></span></td>
<td><b>Power good</b></td><td>U1 TL7705A, with R5 (<code>PWROK</code>'s own pull-up) and C45–C47</td>
<td>Holds <code>PWROK</code> low until +5 V has been good for about 130 ms (section 8).</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#eedfd0;border:3px solid #78350f;border-radius:3px"></span></td>
<td><b>Power</b></td><td>P1–P4 (two pairs of bolts); C43, C44 (1000 µF); C3–C42 (a 100 nF beside each socket and one 10 µF per slot); D1 and R1</td>
<td>The supply's thick wires bolt on at the back. The capacitors steady the supply at every slot. The LED D1, at the front edge, shows that the power is on.</td></tr>
<tr><td></td>
<td><b>Mounting holes</b></td><td>H1–H18: M3 holes, plated, connected to ground</td>
<td>Where the board bolts to the frame's rails.</td></tr>
</tbody>
</table>

**How it is laid out.** The board is 477 mm long and about 395 mm wide. The ten slots run from left (slot 0, the
front) to right, 1.5 inches (38.1 mm) apart. Each slot is a column of three sockets: J1 at the top of the picture,
then J2, then J3. Past slot 9, at the back, is an area holding the other parts: the pull-ups, the termination, the
TL7705A and the power bolts. The only parts at the front are the +5V LED and its resistor, where they can be seen.

The board extends 14 mm beyond each end of the sockets' columns, along the top and bottom edges of the picture. The
frame's rails bolt to those two strips, and most of the mounting holes are in them.

## 5. Three kinds of wire

![The ten slots seen from above, each a column of three sockets: an address line running straight past all ten slots
on J1 to its pull-up, with a dot at every slot; slot 5's request pair on J2, the request running to slots 2 and 0
and the grant from slot 2 to slots 5 and 0; the local link on J3 joining slots 0, 1 and 2
only](images/backplane-wires.svg)

### 5.1 The bused lines: the same pin in every slot

Most of the backplane's wiring is bused lines. Each one is a single straight track that passes the same pin in all ten
slots.

- **J1 carries the bus cycle** (70 lines): the data `D0`–`D31`, the address `A2`–`A31`, the byte enables
  `BE0`–`BE3`, the strobes `-MRD` and `-MWR`, and the two reply lines `-ACK` and `-WAIT`. `A0` and `A1` are not on
  the bus: an address on the bus picks a 4-byte word, and the byte enables pick the bytes within it, so they do that
  job instead.
- **J2 carries the system's control lines** (17 lines; who drives each is in section 6):
  - the clock `CLK` and its inverse `-CLK`; the reset `-RES` and the power-good line `PWROK`;
  - the eight interrupt lines `-IRQ0`–`-IRQ7`, and `-IACK`, the strobe of the cycle in which the CPU asks which card
    interrupted;
  - `-LOCK`, which keeps the bus for one more cycle;
  - `-FAST`, low when the 4 MHz clock is selected;
  - `XCLK` and `-XCLKEN`: a clock the debug card can give the CPU card in place of its own, to run the machine slowly
    or one step at a time.
- **J2 also has 19 spare pins**, bused like the rest, so that a signal added later does not need a new backplane.

### 5.2 The request lines: a pair of wires per slot

A card that wants to become bus master must ask, and must wait for permission. If every card shared one request line,
the arbiter could not tell who was asking. So every card uses **the same two pins**, J2 A16 and A17, but on the
backplane those pins are **a different pair of wires in every slot**:

- **`-BREQn`**, the request, from slot *n*'s pin J2 A16;
- **`-BGNTn`**, the grant, back to slot *n*'s pin J2 A17.

Each pair runs from its slot to a pair of pins reserved for it in **slot 2**, where the arbiter is, and in
**slot 0**, so the debug card sees every request just as the arbiter does. In the picture, the wires pass slots 1,
3 and 4 without a dot: they pass by, and are not connected there. The debug card's own pair, `-BREQ0` and `-BGNT0`,
leaves slot 0's pins J2 A16 and A17 like the others' and goes to slot 2.

Neither wire of a pair has a resistor on the backplane. Each request is held high by a 10k on the MMU/data card,
beside the arbiter; each grant is driven high or low at all times by the arbiter itself. With the MMU/data card out,
nothing holds either (section 6).

### 5.3 The local link: slots 0, 1 and 2 only

The third connector, J3, joins only the first three slots. In slots 1 and 2 it is the local link between the CPU card
and the MMU/data card: 62 lines. They carry the 32-bit **result bus** (the values the CPU card computes, such as an
address or the data to store), and the bits of each microcode step that tell the MMU/data card what to do on the bus.
In slot 0 the debug card can listen to the link or, with the CPU card out, act as the CPU. In slots 3 to 9, J3
carries only power.

Keeping the link off the bus means that the bus carries only plain reads and writes. Any card designed as a master
can run them, any number of memory cards can answer, and no card needs to understand the CPU's microcode. Today the
masters are the MMU/data, disk and debug cards.

## 6. The pull-ups

When no card drives a line, it must not float. The backplane's rule is simple: **every bus line that no card drives
with a totem-pole output gets a pull-up resistor here, and no other line does.** The program that generates the
backplane reads every card's netlist (its list of parts and connections), and stops with an error if any line lacks
a pull-up it needs, or has one it should not have.

![Four cards on one -ACK wire, each with a switch to ground (its open-drain output), one of them closed and pulling
the line low; a 1k resistor to +5 V at the back; beside them, the line rising from 0 to 5 V after the last card lets
go, through 680 ohms, 1k and 10k, each reaching 2.0 V at a marked dot: about 70 ns, 100 ns and 1 microsecond](images/backplane-pulled-up.svg)

**How fast a pulled-up line rises.** An open-drain line has no driver to pull it high: only the resistor, charging the
line's capacitance. Each of these lines has about 200 pF of capacitance, from ten sockets, the cards' inputs and 37
to 40 cm of track. A resistor R charging a capacitance C takes a time of about R × C, and the line passes 2.0 V,
where a 74HCT input reads high, after about half of that:

- 680 Ω: about 70 ns;
- 1k: about 100 ns;
- 10k: about 1 µs, three whole clock periods.

The resistor values differ because the lines do different jobs:

| Lines | Value | Why that value |
|---|---|---|
| `-WAIT` | 680 Ω | It is released halfway through a cycle and must be high before the cycle ends, so it must rise fastest of all. |
| `-ACK`, `-LOCK` | 1k | They have a whole clock period to rise. |
| `-MRD`, `-MWR`, `-IACK` | 1k | A strobe must go high before the address and data lines start to drift (section 9). |
| `-IRQ0`–`-IRQ7` | 2.2k | An interrupt line stays at one level for many clock periods. |
| `PWROK`, `-FAST` | 10k | Levels that change rarely. |
| `D0`–`D31`, `A2`–`A31`, `BE0`–`BE3` | 10k | Only to stop the inputs floating between cycles. |

The 10k networks RN2–RN12 hold 88 resistors; 66 of them are used, for the data, address and byte-enable lines, and the
other 22 are left unconnected. The 19 spare lines have no pull-ups.

**Who drives each control line.** The pull-up tells you how a line is driven, so here are J2's lines with their
drivers and their listeners (the bus page has every pin):

| Line | Driven by | Read by |
|---|---|---|
| `CLK`, `-CLK` | the CPU card (totem-pole); with no CPU card, the debug card | every card |
| `-RES` | the CPU card (totem-pole); with no CPU card, the debug card | every card |
| `PWROK` | U1 on the backplane, and the debug card (both open-drain) | the CPU card |
| `-IRQ0`–`-IRQ7` | the device cards, I/O, disk and video (open-drain); the debug card can too | the CPU card |
| `-IACK` | the MMU/data card, or the debug card (three-state) | the device cards |
| `-LOCK` | the MMU/data card, or the debug card (open-drain) | the arbiter |
| `-FAST` | the CPU card's CLOCK jumper: fitted, it ties the line to ground | the CPU card, and the I/O card's timer |
| `XCLK`, `-XCLKEN` | the debug card (totem-pole) | the CPU card |

**`-LOCK`** is for the CPU's `SWAP` instruction, which reads a word and writes it back as one step: while `-LOCK` is
low the arbiter gives the bus to no one else, so no other master can come between the read and the write.
(Corrected 2026-12-11, D164: as first designed, `-LOCK` went low only at the read's last clock edge, the edge at which
the arbiter decides, so one request could still slip in there. It now goes low as the read begins.)

**The lines with no pull-up** are those that one card drives totem-pole: `CLK`, `-CLK` and `-RES` from the CPU card,
`XCLK` and `-XCLKEN` from the debug card. What holds them when that card is out:

- **No debug card:** the CPU card has its own resistors on `XCLK` (pulled low) and `-XCLKEN` (pulled high), so it
  keeps its own clock.
- **No CPU card:** the debug card, working alone, makes `CLK`, `-CLK` and `-RES` itself (section 10.1). Nothing else
  holds them: they float while the debug card is not driving them (in LISTEN, while its processor starts up, and
  until the Mac switches that group on). This is listed under "What is not yet
  confirmed".

The request lines' pull-ups (10k, for `-BREQ0` and `-BREQ3`–`-BREQ9`) are on the MMU/data card, beside the arbiter,
not here. The grants have none anywhere: the arbiter drives every one of them high or low at all times.

- **No MMU/data card:** nothing holds the requests or the grants. The debug card, working alone, drives
  `-BREQ3`–`-BREQ9` and the grants `-BGNT3`–`-BGNT9` itself, but only once the Mac has switched those groups on;
  until then they float. A floating grant is read by the disk card, the one card in slots 3 to 9 that can be a
  master.

The local link's lines on J3 have no pull-ups either: they run only between the CPU card and the MMU/data card, which
drive them.

## 7. The clock

`CLK` and `-CLK` come from the CPU card in slot 1, near one end of the board. One period of `CLK` is one bus cycle:
333 ns at 3 MHz, or 250 ns at 4 MHz with the CPU card's CLOCK jumper fitted. `CLK` is high in the first half of the
cycle and low in the second. Every card works from it. `-CLK` is the same clock upside down, sent on its own wire
from the same chip: cards that act at the middle of a cycle use its rising edge (the CPU card samples the interrupt
lines there, for example).

![The CLK track from slot 0 past all ten slots, driven by the CPU card in slot 1, ending past slot 9 at R7 and C1 to
ground; below it, a sketch of a clock edge ringing without the termination, its ringing dipping back below 2.0 V and
marked as a second edge, and a clean edge with it](images/backplane-clock.svg)

**The termination.** A fast edge travelling along a long track bounces back from an open end, and the reflection can
make a card see two edges where there was only one. So at the far end, past slot 9, each clock line has **100 Ω in
series with 150 pF to ground**. For the brief moment of an edge a capacitor passes current freely, so while an edge
passes, the 100 Ω absorbs its energy. Once the line has settled, the capacitor is charged and no current flows, so the
termination draws no current from the CPU card's driver once the line is steady. These values are a starting point,
to be adjusted with an oscilloscope when the board is built.

The other lines are not terminated. Most of them are read at a clock edge, by which time they have settled. The
strobes are the exception: a card watches them as levels (the memory card writes while `-MWR` is low in the second
half of a cycle), so how cleanly their edges arrive is one of the things to check on the bench.

## 8. Power and reset

### 8.1 The supply

The machine runs from **one +5 V supply**, a switching supply; 40 A is recommended. A full machine, with four memory
cards, is expected to draw about 17 A in normal use, and 30 A if every part drew its datasheet maximum
([power budget](power-budget.md)); 30 A is therefore the bare minimum, with nothing in hand. The supply is switched on
and off at the mains: the backplane has no power switch. The disk drives' +12 V does not go through the backplane; it
comes from the supply's own 12 V output, or a second supply.

The power comes in at the back on **two pairs of M4 bolts**: P1 (+5 V) and P2 (ground) between the J1 and J2 rows,
and P3 (+5 V) and P4 (ground) between the J2 and J3 rows. Each takes a ring lug on thick wire (10 AWG, about 5 mm²),
and each pair carries about half the current. Inside the board, two whole copper layers, one ground and one +5 V,
carry it to every socket's power pins. A 1000 µF capacitor stands beside each pair of bolts; each socket has a 100 nF
beside it, and each slot one 10 µF.

### 8.2 Power on every connector

Every socket carries power in the same pattern:

![The three rows of 32 pins of a socket, J1 and J3 above and J2 below, numbered 1 to 32, with the +5 V, ground and
signal pins coloured; four signal pins marked as examples: J1 B28 -ACK, J2 A3 CLK, J2 A16 -BREQ and J2 A17
-BGNT](images/backplane-pins.svg)

- pins 1 and 2 of every row: +5 V;
- pins 31 and 32 of every row: ground;
- row B's odd pins 3 to 29: ground, between rows A and C, which keeps the signals on either side apart;
- on J2, row B's even pins 4 to 30: +5 V as well.

So each card has 32 +5 V pins and 60 ground pins, spread along its whole edge.

### 8.3 Power good: the TL7705A

When the supply is switched on, +5 V rises over a few milliseconds. Chips that power up before the supply is steady
can begin in an unpredictable state. So **U1, a TL7705A supply supervisor**, watches +5 V and drives the bus line
`PWROK`:

- `PWROK` stays low while +5 V is below **4.55 V**;
- once +5 V is above 4.55 V, `PWROK` stays low for about **130 ms** more (set by C46, 10 µF), then goes high;
- if +5 V ever dips below 4.55 V, `PWROK` goes low again at once.

![+5 V rising at switch-on and PWROK going high about 130 ms after +5 V passes 4.55 V; a dip below 4.55 V sends
PWROK low at once, and it goes high again 130 ms after the supply recovers](images/backplane-power-good.svg)

The CPU card pulls `-RES` low whenever `PWROK` is low or its RESET button is pressed, so every card is held in reset
until the power is good ([boot](boot.md) §1). `PWROK` is open-collector with a 10k pull-up, so the debug card can
also pull it low, to hold the whole machine in reset from the Mac.

## 9. A worked example: the disk card takes the bus

Here is the backplane at work when the disk card, in slot 5, wants to copy a sector into memory without the CPU's
help (DMA).

![Five panels: the disk card in slot 5 pulls -BREQ5 low; the arbiter on the MMU/data card in slot 2 pulls -BGNT5 low
at a rising edge of CLK; after that edge nobody drives J1; from the next rising edge the disk card drives it and a
memory card in slot 3 answers on -ACK; both lines high again and the MMU/data card drives the bus
again](images/backplane-dma.svg)

1. **The request** (at any time). The disk card pulls its pin J2 A16 low. On the backplane that pin is the net
   `-BREQ5`, which runs to slot 2 (and slot 0) and nowhere else.
2. **The grant** (at a rising edge of `CLK`). The arbiter on the MMU/data card looks at all the requests at each
   rising edge of `CLK`. When no grant is active and `-LOCK` is high, it grants the highest-priority request: slot 0
   first, then the highest-numbered slot. It pulls `-BGNT5` low, which the backplane carries back to slot 5's pin
   J2 A17.
3. **The hand-over** (just after that edge). The MMU/data card turns off its address, byte-enable, data and strobe
   drivers. Until the next rising edge nobody drives those lines: the 1k pull-ups take the strobes high in about
   100 ns, so no memory card sees a stray write, while the address and data drift only slowly on their 10k
   (section 9.1).
4. **The disk card is master** (from the next rising edge). It drives the address, the byte enables, `-MWR` and the
   data on J1. These lines are bused, so every card sees them, but only the memory card that owns that address
   answers. It pulls `-ACK` low (open-drain, against the backplane's 1k pull-up).
5. **Giving the bus back.** When it is done, the disk card turns off its drivers and releases `-BREQ5`. At the next
   rising edge the arbiter releases `-BGNT5`, which goes high, and the MMU/data card takes the bus back for the CPU.

For the general cards, the slot matters only in step 2: if two ask at the same clock edge, the one in the
higher-numbered slot wins. (The debug, CPU and MMU/data cards each have their own slot, 0, 1 and 2.)

### 9.1 Why the strobes have 1k, not 10k

Step 3 is the moment that makes the bus safe or unsafe when one master hands over to another. **A master lets go of
its strobe while it is still low**: it does not first drive the strobe high, it simply turns its drivers off. That is
how a cycle ends on this bus:

- on the MMU/data card, the strobe chip's outputs turn off as soon as a grant is given;
- on the debug card, the strobe is a bit in a register whose outputs are turned on for exactly the one clock period
  of its cycle.

In both cases turning the drivers off *is* the end of the cycle, so there is no separate moment in which to drive the
strobe high first. From then on, only the pull-up brings it high.

![The clock period after a master lets go, with the second half of each clock period shaded: -MWR rising through 1k
past 2.0 V in about 100 ns, before the first shaded half; -MWR on 10k still below 2.0 V for about 1 microsecond,
through three shaded halves; an address line that was low drifting up only a few tenths of a volt in the first 100
ns](images/backplane-handover.svg)

With only 10k, `-MWR` would take about 1 µs to rise. Meanwhile the memory card, which writes whenever `-MWR` is low in
the second half of a clock period, would write again, using an address and data that no card was driving any longer.
At first it would rewrite the same word; once an address line had drifted across a threshold, it would write to a
different one. With 1k the strobe is high in about 0.1 µs, before the next second half begins, while the 10k address
and data lines have moved only a few tenths of a volt: the strobe always ends first.

This is worked out from the netlists and the parts' datasheets; the simulations of the cards cannot show it, because
they treat a pull-up as instant.

## 10. An empty slot

Any of slots 3 to 9 may be left empty. An empty socket is still connected to every bused line, and does no harm:

- **No answer.** An address that the missing card would answer gets no `-ACK`; the 1k holds it high, and the MMU/data
  card ends the cycle and reports a bus error, so a missing card never hangs the machine. This is how the kernel
  finds out which cards are fitted: at start-up it reads from each card's addresses and sees which ones answer.
- **No wait** (`-WAIT` held high by its 680 Ω) and **no interrupt** (`-IRQ` lines held high by RN1).
- **No request.** The MMU/data card's own 10k holds the slot's `-BREQ` high, so the slot is never granted.

### 10.1 The three special slots

Slots 0, 1 and 2 each belong to one card.

- **Slot 0 empty** (no debug card) is the normal machine. The CPU card's own resistors hold `XCLK` low and `-XCLKEN`
  high, so the CPU card keeps its own clock.
- **Slot 1 empty** (no CPU card) is for testing. The debug card can then run the machine on its own: set by the Mac
  to drive "alone", it makes `CLK`, `-CLK` and `-RES` itself, and runs bus cycles so that a memory, I/O, disk or video
  card can be tested without a CPU. `-FAST` reads high (the backplane's 10k), the 3 MHz setting.
- **Slot 2 empty** (no MMU/data card) is only for the debug card working entirely on its own. Without the MMU/data
  card there is no arbiter: the debug card drives the grants itself, once the Mac has switched them on, and until
  then nothing holds them (section 6).

The debug card cannot drive against a card that is fitted: the CPU card and the MMU/data card each tell it, by a line
on J3 tied to ground, that they are there.

## 11. Inside the board

![A cross-section of the six copper layers: F.Cu row A's tracks, In1 the ground plane, In2 row B's tracks, In3 the
request lines' short links, In4 the +5 V plane, B.Cu row C's tracks; a socket pin passing through all six in a
plated hole, joined to its track on F.Cu and clear of both planes](images/backplane-layers.svg)

The board has **six copper layers** and is 1.6 mm thick. Each row of a socket's pins has its bused tracks on its own
layer:

| Layer | What is on it |
|---|---|
| F.Cu (top) | row A's tracks |
| In1 | the ground plane |
| In2 | row B's tracks |
| In3 | short tracks that take each request line from its long run to its own pins, and a few short links at the back |
| In4 | the +5 V plane |
| B.Cu (bottom) | row C's tracks (and the request lines' long runs) |

**A socket pin through six layers.** Each socket pin goes through the board in a plated hole: a hole whose wall is
lined with copper, joining every layer it touches. The pin's track joins it on its own layer. Each solid plane has a
clear ring cut around the hole, so the pin touches neither ground nor +5 V; the ground and +5 V pins are the ones
whose holes are joined to their plane.

**The tracks.** On the board the sockets stand in columns, so the pins with the same number, such as every slot's
J1 B28, lie in a line across the board. A short track leads from each pin into the gap beside it, and one straight
track runs along that gap past all ten slots to its pull-up at the back.

A solid plane lies between any two layers of long bus tracks, so a signal on one long track does not disturb the track
above or below it. Tracks on the same layer lie side by side, each with a plane close beneath it, which helps too.

The board was laid out and routed by a program written for this board, not by an autorouter.

## 12. How it was checked

The backplane has not been built. Its design was checked in these ways (details in
[the theory of operation](backplane-theory.md) §10):

- **Against the bus definition and every card**: every pin of every socket in every slot is checked against the bus
  file; every card's netlist is tried in every slot it may use, and every pin the card uses is checked to be wired.
  The pull-up rule is checked against every card's drivers.
- **The board file itself**: KiCad's design-rule check finds no violations and nothing unconnected, and a program
  checks that each socket's pins sit where the cards put theirs.
- **A simulation that uses the finished board's wiring.** It reads the board file pad by pad, plugs in gate-level
  models of all the cards (four memory cards among them) in different slot orders, and runs a test program that ends
  with a DMA by the disk card. A second test plants over a hundred faults in the board's wiring and checks that each
  one is caught.

## 13. What is not yet confirmed

- **Not built.** The board is designed, laid out, routed and checked, but has not been ordered: the order is on hold
  (since 2026-12-02). Every time and current on this page is a design figure, from the parts' datasheets and the
  board file; nothing has been measured.
- **To be settled on the bench:** the clock termination's values (100 Ω and 150 pF), how cleanly the strobes' edges
  arrive, and which way round the sockets go. The socket's contacts go straight through, so the board alone works
  either way round, but its shell is keyed: the way the socket is soldered decides which way round a card fits. The
  board prints "a1" beside the hole wired as pin A1, and each socket is to be soldered with its pin A1 in that hole.
  This is to be checked with a real card connector and socket before the board is ordered
  ([the backplane](backplane.md) §4).
- **Lines that can float with no CPU card or no MMU/data card.** `CLK`, `-CLK` and `-RES` have no pull-up anywhere;
  the requests' pull-ups and the grants' driver are both on the MMU/data card. With those cards out, these lines are
  driven only by the debug card set to drive alone, and then only the groups the Mac has switched on. At other times
  they float on every card fitted: while the debug card is in LISTEN, while its own processor (a Pico) is starting
  up, and before the Mac switches a group on. Whether to accept these gaps or to add resistors that hold the lines
  (for example `-RES` low, so that every card stays in reset) is a design question with Ken; nothing is changed
  until he answers.
- **A grant during a stretched cycle.** The arbiter can grant at any clock edge with no grant active; what becomes of
  a CPU cycle stretched by `-WAIT` when a grant falls on one of its edges is still to be settled, on the MMU/data
  card.
- **`XCLK` is not terminated**, though it is a clock (up to 12 MHz) running the length of the board.
- **A planned change.** A revision of the backplane is being designed, in which slot 3 would become the front panel's
  own slot, with the local link extended to it ([decisions](decisions.md), D156). This page does not cover that
  change.
- **The frame** that holds the backplane and the cards is not described in the repository.
