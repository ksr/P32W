# I/O card: how it works

The I/O card is how the P32W talks to the outside world and keeps time. It holds four serial ports (one of them the
console), an interval timer that ticks the operating system's clock, a battery-backed real-time clock, two USB ports
for memory sticks, an 8-bit input port and an 8-bit output port, and a small network computer (a Raspberry Pi Pico 2 W
with a wired Ethernet module) that the P32W talks to through a mailbox. Each device can interrupt the CPU, on a level
chosen by jumpers.

This page explains the card with pictures, for a reader who knows 74-series logic but has never seen the P32W. The
full theory of operation, signal by signal, with its open questions, is
[the I/O card: theory of operation](io-card-theory.md); the card's summary, with its parts and jumpers, is
[the I/O card](io-card.md). How a program uses each device is in the [programmer's guide](programmers-guide.md) §6.
The netlist (the list of every part and connection) is `generators/card_io.py`.

**How the card stands today.** The card is designed, its board is laid out and routed, and it has been checked in
simulation with the CPU, MMU / data and memory cards, but it has not been ordered or built. Its silkscreen is still to
be turned so that every label reads upright with the card standing in the machine, and the pre-order check holds it
until that is done (D150). Nothing on this page has been measured on a real card. Where the page gives a time, it is
what the card **is designed to** do, from the parts' datasheets.

> **Pictures to come.** The pictures on this page are marked *Picture to come* until the shared drawing style for
> these pages is settled. The text says what each picture will show.

*Picture to come: the board (the KiCad render), standing as it does in the machine with its bus connectors at the
bottom, the DB9 plugs, USB sockets and network socket at the top (the front edge), each area tinted in its colour from
the table in section 3.*

## 1. Where the card sits in the machine

The P32W is a 32-bit computer built from ordinary logic chips on large cards (9U, 340 mm deep, the size used in
industrial card racks). The cards stand in a **backplane**, a board lying flat in the frame that carries the same wires,
**the bus**, to every card.

*Picture to come: the backplane from above with its ten slots: slot 0 the debug card, slot 1 the CPU card, slot 2 the
MMU / data card, slots 3 to 9 memory, I/O (highlighted), disk and video. Arrows: the address and strobes from the MMU /
data card to every card; the data both ways; `-ACK` and `-WAIT` back from the I/O card; the interrupt lines from the
I/O card to the CPU card. Cables leave the I/O card's front edge.*

- **The CPU card** (slot 1) runs the program. When it reads or writes a device register, the **MMU / data card**
  (slot 2) runs the bus cycle for it.
- **The I/O card** (any of slots 3 to 9) is a **bus slave**: it never starts a cycle, it only answers the ones addressed
  to it. It also pulls the **interrupt lines** `-IRQ0`–`-IRQ7` when a device needs attention.
- **The other cards** (memory, disk, video) share the same bus.

The slot does not matter: jumpers set the card's addresses and its interrupt levels.

**The connectors.** Each card has three 96-pin connectors (DIN 41612) along its bottom edge: J1 (the bus cycle: address,
data, byte enables, strobes, `-ACK`, `-WAIT`), J2 (the clock, reset, interrupts) and J3 (power only in this slot). The
cables to the outside world plug into the opposite edge, the **front edge**, at the top of the card as it stands.

**Words this page uses.**

- **Memory-mapped**: the devices' registers sit at addresses, like memory. A program reads a register with a load and
  writes it with a store. Each register is a **byte** (8 bits) or a **word** (32 bits).
- A **bus cycle** is one read or write on the bus. It normally takes one tick of the bus clock `CLK`: 333 ns at the
  normal 3 MHz.
- A **wait state** is an extra clock a slow card adds to a cycle by pulling `-WAIT` low.
- A **byte lane** is one of the four 8-bit parts of the 32-bit data bus: lane 0 is `D0`–`D7`, up to lane 3, `D24`–`D31`.
  The **byte enables** `BE0`–`BE3` say which lanes a cycle uses: one for a byte, all four for a word.
- A **UART** (universal asynchronous receiver-transmitter) turns bytes into a serial stream of bits and back. **RS-232**
  is the old standard for serial cables, with signals at about ±9 V.
- An **interrupt** is a device asking the CPU to stop and deal with it. The **level** is which of the eight interrupt
  lines it uses; level 0 is the most urgent. The **vector** is a number the card gives the CPU to say which device
  asked.
- A **GAL** is a programmable logic chip (here the ATF22V10C); its logic is written as equations in the netlist.
- A **bus error** is what the CPU gets when no card answers a cycle.

**Conventions.**

- A signal whose name starts with a dash, such as `-ACK`, is **active-low**: it does its job at 0 V. Inside the card a
  name ending in `N`, such as `U0N`, means the same.
- Numbers in hexadecimal are written `0xFFFF_FF00`; the underscore only groups the digits. Inside the card's own
  registers, the page often gives just the last four digits: `FF00` means `0xFFFF_FF00`.
- A **jumper** is a small removable link on two pins: **fitted** (on) or **open** (off).

## 2. The card's registers

The P32W's devices live at the very top of the address space. Each device card has a **4 KiB window** there, chosen by
three jumpers: window *n* starts at `0xFFFF_8000` + *n* × `0x1000`. The I/O card's registers are in the **top 256
bytes** of its window. Its jumpers are open by default, which is window 7: `0xFFFF_F000` to `0xFFFF_FFFF`, registers
from `0xFFFF_FF00`.

*Picture to come: the top 256 bytes of window 7 as a coloured register map, `FF00` at the top: each device's registers
as a block in the device's area colour, its width drawn as a byte or a word, with the gaps (which answer nothing) left
grey.*

| Address | Device | Size | Interrupt level (default) |
|---|---|---|---|
| `FF00`–`FF07` | UART 0, the console | bytes | 2 |
| `FF08`–`FF0F` | UART 1 | bytes | 3 |
| `FF10`, `FF14`, `FF18` | the timer: TCOUNT, TRELOAD, TCTRL | words | 0 |
| `FF20`, `FF21` | the input port, the output port | bytes | none |
| `FF30`–`FF37`, `FF38`–`FF3F` | UARTs 2 and 3 | bytes | 2, 3 |
| `FF40`, `FF41` | the real-time clock: register number, register | bytes | 5 |
| `FF50`, `FF51` | USB 0: data; command and status | bytes | 6 |
| `FF52`, `FF53` | the network mailbox: data; status and control | bytes | 7 |
| `FF54`, `FF55` | USB 1 | bytes | 6 |
| `FFF0`, `FFF1` | the card's ID (1) and revision (0) | bytes | |
| `FFF4` | the interrupt status: a bit per device that is asking | word | |

Every device card has the ID, revision and interrupt status registers at `FFF0`–`FFF4` of its window, so the kernel can
find out what is in each window by reading them.

**Wrong is a bus error.** A byte register answers only a byte access, and a word register only a word access. Any
other address in the window, or the right address at the wrong size, gets no answer, and the CPU gets a bus error.
This makes a program's mistake show at once instead of quietly reading nonsense.

## 3. The card at a glance

*Picture to come: the tinted render again, labelled with the area names below.*

The colours below are the ones used for the card's areas in every picture on this page.

<table>
<thead><tr><th></th><th>Area</th><th>Parts</th><th>What it does</th></tr></thead>
<tbody>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#6d28d9;border:2px solid #6d28d9;border-radius:3px"></span></td>
<td><b>Bus interface and decode</b></td><td>74HCT541 buffers, 2 × 74HCT688, 4 × 74HCT245; GALs IOSEL, IOBE, IODEC1, IODEC2, IOSTB, NSTB</td>
<td>Decides whether a cycle is for this card and which register; makes the strobes and the wait state.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#0f766e;border:2px solid #0f766e;border-radius:3px"></span></td>
<td><b>Serial ports</b></td><td>4 × TL16C550 UART; 1.8432 MHz oscillator; 4 × MAX232A; 4 × DB9 (J4–J7)</td>
<td>Four RS-232 ports, wired like a PC's COM ports. UART 0 is the console.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#be185d;border:2px solid #be185d;border-radius:3px"></span></td>
<td><b>Timer</b></td><td>8 × 74F163 counters; 4 × 74HCT374; 12 × 74HCT540; GALs TIMDEC, TIMCTL</td>
<td>A 32-bit counter ticking at 1 MHz; interrupts when it reaches 0, and reloads.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#a16207;border:2px solid #a16207;border-radius:3px"></span></td>
<td><b>Real-time clock</b></td><td>DS12C887</td>
<td>The date and time, kept by its own battery with the power off.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#1d4ed8;border:2px solid #1d4ed8;border-radius:3px"></span></td>
<td><b>USB</b></td><td>2 × CH376S modules in sockets (J10, J11)</td>
<td>Two USB-A sockets for memory sticks; each module handles the USB and the files itself.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#4d7c0f;border:2px solid #4d7c0f;border-radius:3px"></span></td>
<td><b>Network</b></td><td>Raspberry Pi Pico 2 W (A1); WIZ850io (A2); 74HCT574 × 2, 74HCT244, 74LVC244, CD74HC4050; GAL MBOX; LD1117 3.3 V regulator</td>
<td>A small computer that runs the network, and the mailbox through which the P32W talks to it.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#c2410c;border:2px solid #c2410c;border-radius:3px"></span></td>
<td><b>Ports</b></td><td>74HCT541, 74HCT574, 74HCT541; J8, J9 (10-pin headers)</td>
<td>Eight inputs and eight outputs for anything you like to connect.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#9f1239;border:2px solid #9f1239;border-radius:3px"></span></td>
<td><b>Interrupts</b></td><td>9 × 74LS145; 74F138; GALs IVA–IVE, IOPRI, IOVEC; 74HCT14 × 2; 74HC05</td>
<td>Puts each device's request on its jumpered level, and answers the CPU's "who is it?" with a vector.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#78716c;border:2px solid #78716c;border-radius:3px"></span></td>
<td><b>Jumpers</b></td><td>JP1–JP30; RN3–RN6 (10k)</td>
<td>The window, and each device's interrupt level.</td></tr>
</tbody>
</table>

In all: **86 chips**, 16 of them GALs, plus the Pico and the WIZ850io module; 255 parts.

**How it is laid out.** With the card standing, the bus connectors are at the bottom. The connectors for cables (the
four DB9 serial plugs, the two USB-A sockets, the network's RJ45 on the WIZ850io, and the two port headers J8 and J9)
are along the front edge at the top, facing out so a cable plugs straight in; the Pico sits there too. The thirty
jumpers are in a row along one side edge.

## 4. Inside the card: following a cycle

*Picture to come: the block diagram. The bus along the bottom. Address and strobes into the decode GALs; the decode's
select lines fanning out to every device. The card's own **byte bus** (`ID0`–`ID7`) running past every byte device,
joined to the bus's four lanes by four 74HCT245s; the timer and the status register sitting on the full 32-bit data bus.
Three line colours: address, data, control. Each device block in its area colour.*

**Is it for this card? (GAL IOSEL).** Two 74HCT688 comparators check that address bits 31 to 16 are all ones. GAL IOSEL
then checks bit 15 is 1, bits 14 to 12 equal the window jumpers, and bits 11 to 8 are all ones (`F`): the top 256 bytes
of the window. With `-MRD` low it raises `CRD` (a read of this card), with `-MWR` low `CWR` (a write).

**What size? (GAL IOBE).** From the byte enables, `BYTE` means exactly one lane is enabled and `WORD` means all four.
For a byte, it also says which lane.

**Which register? (GALs IODEC1, IODEC2).** These turn the low address bits into one select line per register or
device: a select for each UART, each USB module, the clock, the ports, the timer's three registers and so on. Every
select needs the right size, so a wrong size selects nothing, and nothing answers.

**The byte bus.** All the byte devices (the UARTs, the clock, the USB modules, the ports, the mailbox) share one 8-bit
bus on the card, `ID0`–`ID7`. Four 74HCT245 transceivers, one per lane, join it to the backplane's data bus; GAL IOSTB
turns on only the lane the access uses. So a byte at an address ending in `01` travels on lane 1, `D8`–`D15`, and
reaches the byte bus all the same. The word registers (the timer, the interrupt status) sit on all 32 data lines
directly.

**Answering (GAL IOSTB).** When a register is selected, IOSTB raises `ACK`, and a 74HC05 open-collector gate pulls the
shared bus line `-ACK` low: "this card answers". (Open-collector: it can only pull the line low; a resistor on the
backplane pulls it high when nobody does.)

## 5. A byte access takes two clocks

The UARTs, the clock chip and the USB modules are ordinary peripheral chips with their own read strobe (`-RD`) and write
strobe (`-WR`). They need their strobe held for a while, and their data a while after. One 333 ns bus cycle is not
enough for all of that, so **every byte register adds one wait state**: the access takes two clocks, 667 ns at 3 MHz.

*Picture to come: the timing of a byte read and a byte write over two clocks. Rows: `CLK`; the address, byte enable and
`-MRD` or `-MWR` (a band); `-ACK`; `-WAIT`; `W1` (the second-clock flag); `-RD` or `-WR`; the data. A key for a single
line, a band, the shading for "not yet valid", and the middle line for "nobody driving".*

| | Clock 1, first half | Clock 1, second half | Clock 2, first half | Clock 2, second half |
|---|---|---|---|---|
| `-ACK` | low | low | low | low |
| `-WAIT` | low | low | high | high |
| `-RD` (a read) | high | low | low | low |
| `-WR` (a write) | high | low | low | high |

1. **Clock 1.** The decode selects the register. IOSTB pulls `-ACK` and `-WAIT` low at once. Half way through the clock
   (when `CLK` falls) it pulls `-RD` or `-WR` low.
2. **The end of clock 1.** The MMU / data card sees `-WAIT` low, so it holds everything on the bus for another clock,
   and holds the CPU back with `STALL`. GAL IOSTB sets `W1`, "this is the second clock", and lets `-WAIT` go.
3. **Clock 2.** `-WAIT` is high. For a write, `-WR` goes high half way through, so the chip takes the data with half a
   clock still to spare before it changes. For a read, `-RD` stays low to the end, so the data is still there when the
   MMU / data card takes it.
4. **The end of clock 2** ends the cycle.

The word registers (the timer, the interrupt status) and the interrupt acknowledge cycle need no wait: one clock.

## 6. The serial ports

Four **TL16C550 UARTs** (the same family as a PC's serial ports). Each has eight byte registers at its eight addresses:
the data, the line status, the divisor for the speed, and so on ([programmer's guide](programmers-guide.md) §6.1).

- **The speed.** One 1.8432 MHz oscillator drives all four. A UART's speed is 1.8432 MHz / (16 × the divisor): a divisor
  of 12 gives 9600 baud, the console's speed.
- **The cable.** A MAX232A for each UART turns its 5 V signals into RS-232's, with charge-pump capacitors making the
  higher voltages from +5 V. Each port is a **DB9 plug** on the front edge, wired like a PC's COM port: pin 2 receive,
  3 transmit, 5 ground, 7 RTS and 8 CTS (the handshake pair).
- **The interrupt.** A UART asks for attention when a byte has arrived or it is ready for the next one to send.

## 7. The interval timer

The timer is how the operating system keeps time and shares the CPU among programs: it interrupts 50 times a second,
and each interrupt is a chance to switch to another program.

*Picture to come: the timer's counter as a bar running down from TRELOAD to 0, ticking once a microsecond; at 0 it sets
PEND (the interrupt) and jumps back to TRELOAD. Below, the three registers TCOUNT, TRELOAD and TCTRL with their bits.*

| Register | What it is |
|---|---|
| **TCOUNT** (`FF10`) | the count. It counts down by 1 every microsecond while the timer is on. |
| **TRELOAD** (`FF14`) | the value TCOUNT starts again from when it reaches 0. |
| **TCTRL** (`FF18`) | bit 0 **EN**, the timer is on; bit 1 **PEND**, it has reached 0 (the interrupt). Writing 1 to bit 1 clears PEND. |

The kernel sets TRELOAD and TCOUNT to 20,000 and TCTRL to 1: an interrupt every 20,000 µs, 50 a second.

**How it is built.**

- **The counter** is eight 74F163 4-bit counters in a chain: 32 bits. They actually hold the **inverse** of TCOUNT and
  count **up**. Counting the inverse up is the same as counting TCOUNT down, and "TCOUNT has reached 0" becomes "the
  counter is all ones", which the counters signal for free with their carry output (`ALLONES`). Fast 74F parts are used
  so the carry ripples through all eight in time.
- **The reload register** is four 74HCT374s holding the inverse of TRELOAD.
- **Inverting buffers** (74HCT540s) between the data bus and the counters invert each value once on the way in and once
  on the way out, so a program always sees the true values.
- **GAL TIMCTL** runs it on `CLK`. A **prescaler** counts every three clocks to make a 1 µs tick from the 3 MHz clock
  (every four at 4 MHz, when the bus line `-FAST` is low, so the tick is 1 µs either way). At a tick with the counter
  all ones, TIMCTL reloads it and sets **PEND**. Reset clears EN and PEND.

## 8. The real-time clock

A **DS12C887** keeps the date and time, with a battery inside it that lasts for years with the power off. It also has
a little battery-backed RAM. It is reached through two byte registers: write the number of the clock's register you want
to `FF40`, then read or write it at `FF41`.

**Taking the register number cleanly.** The DS12C887 latches the register number on the falling edge of its AS
(address strobe) input. GAL NSTB raises AS in the second half of the access's second clock, and lets it fall with
`CLK` at the end of the cycle, while the data is still steady. (A first design raised it earlier, and a brief glitch in
the decode let AS fall too soon and latch a wrong number: D65.)

## 9. The USB ports

Two **CH376S modules**, each in a 16-pin socket, with its USB-A socket at the front edge. A CH376S handles the USB
stick and its FAT file system itself: the P32W sends it commands ("open this file", "read 64 bytes") and data through
two byte registers, data at the even address and command or status at the odd one. Each asks for attention on its
`INT#` pin.

The modules run at 5 V, and their interrupt pull-ups go to +5 V. The card cannot reset a module (its reset pin is not
on the module's header), so the driver sends the module's own reset command first.

## 10. The network: a computer in a mailbox

Networking is a lot of software, so the P32W hands it to a small computer: a **Raspberry Pi Pico 2 W** (A1), wired to a
**WIZ850io** module (A2), which is a W5500 Ethernet chip with its RJ45 socket. The Pico runs its own firmware and talks
to the WIZ850io over SPI. The P32W and the Pico talk through a **mailbox**: two one-byte latches and a few flags.

*Picture to come: the mailbox. The P32W on the left, the Pico on the right. Between them the request latch (P32W to
Pico) and the reply latch (Pico to P32W), each a box with an arrow, and the flags TXE and RXF drawn as two small lamps.
The level shifters at the Pico's side, marked 5 V and 3.3 V.*

| Register | Read | Write |
|---|---|---|
| **NDATA** (`FF52`) | the Pico's reply byte | a request byte for the Pico |
| **NSTAT / NCTRL** (`FF53`) | bit 0 **RXF** (a reply byte is waiting), 1 **TXE** (the request latch is empty), 2 **ATTN** (the Pico wants attention), 3 **IEN** (interrupts on), 7 **READY** (the Pico's firmware is running) | bit 3 IEN; bit 7 RESET (resets the Pico) |

**Sending a byte to the Pico.** The P32W writes NDATA: the byte goes into the **request latch** (a 74HCT574), and GAL
MBOX clears TXE. The Pico sees TXE low, reads the latch (pulling its `-PRD` line low to put the latch on its pins), and
MBOX sets TXE again: the latch is free for the next byte.

**A reply.** The Pico writes a byte into the **reply latch**, and MBOX sets RXF. The P32W reads NDATA and MBOX clears
RXF.

**The step that makes it work across two clocks.** The Pico's strobes are not in step with the P32W's clock. GAL MBOX
passes each through two registers clocked by `CLK`, and acts on the **leading edge** only: the first register set and
the second not yet. So each strobe acts exactly once, however long the Pico holds it, and never half-way through one of
the P32W's clock ticks.

The Pico runs at 3.3 V. A 74LVC244 and a CD74HC4050 shift the levels between it and the 5 V card. Until the Pico's
firmware is running, resistors hold its lines quiet and READY reads 0.

## 11. The ports

- **The input port** (`FF20`): a 74HCT541 reads eight inputs from the 10-pin header J8. Each input has a 10k pull-up, so
  an unconnected pin reads 1.
- **The output port** (`FF21`): a 74HCT574 drives eight outputs on the header J9, always on. Reading `FF21` gives back
  what was written.
- On both headers, pins 1 to 8 are bits 0 to 7, pin 9 is +5 V and pin 10 is ground.

## 12. The jumpers

*Picture to come: the thirty jumpers in their row as they sit on the card, labelled, grouped into the window (three)
and the nine devices' levels (three each), with the default settings drawn.*

Each jumper connects its line to ground; when it is open a 10k resistor pulls the line up. So **fitted reads 0 and open
reads 1**.

| Jumpers | What they set | Default |
|---|---|---|
| JP1–JP3 | the window, 0 to 7 (`WIN0`–`WIN2`) | all open: window 7 |
| JP4–JP30 | three per device, its interrupt level 0 to 7: the timer, UARTs 0 to 3, the clock, USB 0, USB 1, the network | 0, 2, 3, 2, 3, 5, 6, 6, 7 |

Several devices on this card may share a level; the vector still tells them apart. But **no other card may use a level
this card uses**: when the CPU asks "who is on this level?", both cards would answer at once.

## 13. Interrupts

*Picture to come: the nine devices on the left, each with its request going into a 74LS145 together with its three
level jumpers; the 74LS145s' outputs joined onto the eight `-IRQ` lines; on the right the CPU card. Below, the
acknowledge path: `-IACK` and A4–A2 into the 74F138, the GALs IVA–IVE, IOPRI and IOVEC, and the vector out onto lane 0.*

**Asking.** Each device has a **74LS145**, a decoder with open-collector outputs. Its three level jumpers go on three
inputs, and the device's request on the fourth (the top bit). When the device asks, the decoder's input is its level,
0 to 7, and the output for that level pulls its `-IRQ` line low. When it does not ask, the input is 8 plus the level,
and outputs 8 and 9 are not connected, so no line is pulled. One chip, no other gates: that is the trick. Because the
outputs are open-collector, devices on one level can share the line.

**Who is it? The acknowledge cycle.** When the CPU takes level *n*, the MMU / data card runs an **acknowledge cycle**:
a bus cycle like a read, with `-IACK` low instead of `-MRD` and the level on address lines A4 to A2.

1. A 74F138 decodes A4 to A2 into one line for that level.
2. GALs IVA to IVE each look at two devices: "is it asking, and on this level?"
3. GAL IOPRI picks the lowest-numbered device that is, by its status bit number.
4. GAL IOVEC puts the **vector**, the window × 16 + that number, on lane 0, and IOSTB answers with `-ACK`.

The vector goes into the CPU's CAUSE register, so the operating system knows which device to serve without asking each
one. If none of this card's devices is asking on that level, the card stays silent.

**The interrupt status register** (`FFF4`) has a bit per device: 0 the timer, 1 to 4 the UARTs, 5 the clock, 6 and 7 the
USB modules, 8 the network. Each bit is the very request that drives the device's level, so reading it shows who is
asking and changes nothing.

## 14. Worked examples

### 14.1 Reading the console's line status

`LBU r10, 0xFFFFFF05(r0)`: read UART 0's line status register (LSR, register 5), at `0xFFFF_FF05`.

1. **Clock 1.** The MMU / data card puts `0xFFFF_FF05` on the address lines, enables lane 1 only (the address ends in
   `01`), and pulls `-MRD` low. GAL IOSEL: a read of this card. IOBE: a byte, in lane 1. IODEC1: UART 0. The UART's own
   register number comes from address bit 2 and the lane (1, 0, 1: register 5). IOSTB pulls `-ACK` and `-WAIT` low and
   turns lane 1's transceiver toward the bus; half way through, `-RD` falls, and the LSR byte crosses the byte bus to
   `D8`–`D15`.
2. **The end of clock 1.** `-WAIT` is low, so the cycle is held and the CPU waits.
3. **The end of clock 2** ends the cycle. The MMU / data card moves lane 1 to the bottom of the register, zero-extended,
   and the CPU writes it to `r10`. Two clocks: 667 ns.

### 14.2 The timer's interrupt

At the default jumpers (window 7, the timer on level 0):

*Picture to come: the four steps as a strip, from the counter reaching all ones to `-IRQ0` going low, the acknowledge
cycle with the vector `0x70` on lane 0, and the handler's write clearing PEND.*

1. The timer is on, and a tick takes TCOUNT to 0 (the counter all ones). At the next edge GAL TIMCTL reloads it and
   sets PEND. The timer's 74LS145 pulls `-IRQ0` low, and bit 0 of `FFF4` reads 1.
2. The CPU card samples `-IRQ0`. At the end of the current instruction, with interrupts enabled, it starts its interrupt
   sequence.
3. The acknowledge cycle, with A4 to A2 = 0: the 74F138's level-0 line; GAL IVA: the timer is asking on level 0; IOPRI:
   device 0; IOVEC drives 7 × 16 + 0 = `0x70`; IOSTB answers. The CPU's CAUSE register becomes `0x8000_7000`: bit 31
   says "an interrupt", bits 15–8 hold the vector `0x70`.
4. The handler writes 3 to TCTRL (EN stays on, and the 1 in bit 1 clears PEND). The 74LS145 lets `-IRQ0` go.

## 15. How it was checked

The card has not been built. Its design was checked in these ways (details on
[the theory of operation](io-card-theory.md) §16):

- every GAL's equations against its specification, for every input, and their programming files through the fuse map;
- the netlist's electrical checks;
- **the card as wired, together with the gate-level CPU, MMU / data and memory cards**, runs a test of the whole card
  (the timer, its interrupt and vector, the clock, both USB controllers, five bus errors) with every instruction and
  every cycle matching the emulator: 302 instructions, 1,178 cycles. Only the insides of the UARTs, the clock chip, the
  USB modules and the Pico's firmware are models. A second test runs a request and a reply through the mailbox.

What is still to be checked: the set-up and hold times around the UARTs' and the clock chip's strobes, against their
datasheets, and the open questions on the full page.
