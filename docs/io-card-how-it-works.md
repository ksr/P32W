# I/O card: how it works

The I/O card is how the P32W talks to the outside world and keeps time. It holds four serial ports (one of them the
console), an interval timer that gives the operating system its regular tick, a battery-backed real-time clock (the
**RTC**), two USB ports
for memory sticks, an 8-bit input port and an 8-bit output port, and a small network computer (a Raspberry Pi Pico 2 W
with a wired Ethernet module) that the P32W talks to through a mailbox. Nine of these (all but the two ports) can ask
the CPU for attention (an interrupt), each on a level chosen by jumpers.

This page explains the card with pictures, for a reader who knows 74-series logic but has never seen the P32W. For a
description of every signal, see [the I/O card: theory of operation](io-card-theory.md). For a one-page summary of the
card, its parts and jumpers, see [the I/O card](io-card.md). How a program uses each device is in the [programmer's
guide](programmers-guide.md), section 6 (its list of the interrupt status bits leaves out the RTC's bit 5: see "What is
not yet confirmed").

**Where the card stands today.** The card is designed, its board is laid out and routed, and its design has been
checked in simulation together with the CPU, MMU/data and memory cards, but it has not been ordered or built. Nothing
on this page has been measured on a real card: every timing figure on it is worked out from the parts'
datasheets. What is still open is listed at the end, in "What is not yet confirmed".

![The I/O card as it stands in the machine, its three connectors along the bottom: J1 and J2 carry the bus, J3 only
power. Each part is tinted by its area; the colours are explained in the table in section 3, and the legend under the
picture repeats them. Violet down the left and along the bottom (the bus and decode), pink at the upper left (the
timer), teal across the top (the serial ports), yellow (the RTC), orange at the top right (USB and the network, with the
Pico), brown (the ports) and grey (interrupts, status and the jumpers up the right-hand edge). A few parts carry a
label. The USB modules and the WIZ850io are not drawn, only their sockets and outline. The board's silkscreen text
still reads sideways in this render](images/io-card-render-tinted.png)

## 1. Where the card sits in the machine

The P32W is a 32-bit computer built from ordinary logic chips on large cards (9U, that is 366.7 mm tall, and 340 mm
deep: the size used in industrial card racks). The cards plug into a **backplane**: a board that lies flat in the frame
and carries the same set of wires, **the bus**, to every card. The backplane is explained on
[its own page](backplane-how-it-works.md).

![The ten slots of the backplane with the cards standing in them: debug (slot 0), CPU (1), MMU/data (2), memory (3 and
4), I/O (5, outlined heavily), disk (6), video (7), and two free slots. Below them the bus as three coloured lines,
address, data and control, and under them a black line, J3, the local link, which joins slots 0, 1 and 2 only (the
I/O card does not use it). The MMU/data card drives the address and carries data and control both ways; the I/O card
receives the address and carries data and control both ways; the CPU card drives the clock and reset (an arrow out)
and receives the interrupt lines -IRQ0 to -IRQ7 (an arrow in)](images/io-card-in-the-machine.svg)

- **The CPU card** (slot 1, [its page](cpu-card-how-it-works.md)) runs the program. It makes the clock and the reset,
  and listens to the eight interrupt lines.
- **The MMU/data card** (slot 2, [its page](mmu-card-how-it-works.md)) is the **bus master**, the card that runs bus
  cycles: it runs every one the CPU needs. (MMU stands for memory management unit: it turns a user program's
  addresses into memory addresses. This card's registers are reached only by the operating system, in supervisor
  mode, where addresses pass through unchanged.) When the program reads or writes
  one of this card's registers, the MMU/data card puts the address on the bus and pulls a **strobe** line low, a signal
  that says when to act: `-MRD` for a read, `-MWR` for a write, or `-IACK` for an interrupt acknowledge (section 12).
- **The I/O card** (any of slots 3 to 9; slot 5 in the picture) is a **slave**: it never starts a bus cycle, it only
  answers the ones addressed to it. It also pulls an interrupt line low when one of its devices needs attention.
- **The memory cards** ([their page](mem-card-how-it-works.md)) and the disk and video cards share the same bus.

The slot does not matter: jumpers on the card set its addresses and its interrupt levels.

**The connectors.** Each card has three 96-pin connectors (DIN 41612) along its bottom edge. J1 carries the signals of a
bus cycle: the address, the data, the byte enables, the strobes `-MRD` and `-MWR`, and the answer lines `-ACK` and
`-WAIT`. J2 carries the clock, reset, `-IACK` and the interrupt lines. J3 brings only power in slots 3 to 9. The cables
to the outside world plug into the opposite edge, the **front edge**, at the top of the card as it stands.

**The clock.** The card runs on the bus clock `CLK`, made by the CPU card. One clock period is one bus cycle: 333 ns at
the normal 3 MHz, with `CLK` high for the first half. (A jumper on the CPU card can run the machine at 4 MHz, 250 ns; it
also pulls the bus line `-FAST` low, and this card's timer reads that line so that it still counts microseconds.) The
serial ports run from their own 1.8432 MHz oscillator, and the RTC and the Pico have crystals of their own. On this page
"a clock" on its own means one period of `CLK`.

**Words this page uses.**

- **The chips.** Most are 74-series logic. The letters after "74" name a family: HCT is the usual one here; F is a
  faster family, used where a long chain of chips must settle within one clock; LS is an older family, used here for one
  chip, the 74LS145, because it has ten open-collector outputs. A **GAL** is a small programmable logic chip (here the
  ATF22V10C): some gates and a few flip-flops, whose logic is written as equations in the netlist (the list of every
  part and connection).
- A **register** is a group of flip-flops that holds a value; a device's registers are the values a program reads and
  writes to control it. A **flag** is a one-bit register, set to say that something has happened.
- The 74HCT574 and 74HCT374 are registers that take in a byte on a clock edge and hold it. (They are often called
  latches, but a **latch**, strictly, is a chip whose outputs follow its inputs while it is enabled, such as the
  74HCT573; on this page the word is used only for the clock chip's own way of taking in a register number.)
- A **buffer** passes signals one way and can be switched off (its outputs then let go of the wires); a
  **transceiver** (the 74HCT245) is a buffer that can point either way.
- A **decoder** turns a number on a few inputs into one active output out of many. A **select** is a line that tells one
  chip "this access is for you".
- A peripheral chip's own strobes are `-RD`, "put your data out while I am low", and `-WR`, "here is the data"; the
  chip takes the data as `-WR` goes high again.
- **Open-collector** (or open-drain): an output that can only pull its line low. A resistor (a **pull-up**) holds the
  line high when no output pulls it, so several cards can share one line.
- **Memory-mapped**: the devices' registers sit at addresses, like memory. A program reads a register with a load
  instruction and writes it with a store. Each register is a **byte** (8 bits) or a **word** (32 bits).
- A **bus cycle** is one read or write on the bus. It normally takes one clock. A **wait state** is an extra clock that
  a slow card adds by pulling `-WAIT` low.
- A **byte lane** is one of the four 8-bit parts of the 32-bit data bus: lane 0 is `D0`–`D7`, up to lane 3, `D24`–`D31`.
  The **byte enables** `BE0`–`BE3` say which lanes a cycle uses: one for a byte, all four for a word.
- A **UART** (universal asynchronous receiver-transmitter) turns bytes into a serial stream of bits and back. **RS-232**
  is the old standard for serial cables, with signals at about ±9 V. **Baud** is the number of bits a second.
- An **interrupt** is a device asking the CPU to stop and deal with it. The **level** is which of the eight interrupt
  lines it uses. Level 0 has the highest priority: when several levels ask at once, the lowest number is served first.
  The **vector** is a number the card gives the CPU to say which device asked.
- A **bus error** is what the CPU gets when no card answers a read or a write: the CPU stops the program at the
  instruction that made the access. (An acknowledge cycle that no card answers is different: it reads `0xFF`, not a
  bus error; section 12.)

**Conventions.**

- A signal whose name starts with a dash, such as `-ACK`, is **active-low**: it does its job at 0 V. Inside the card a
  name ending in `N`, such as `U0N`, means the same.
- Numbers in hexadecimal are written `0xFFFF_FF00`; the underscore only groups the digits. For this card's own
  registers the page often gives just the last four digits: `FF00` means `0xFFFF_FF00`, at the default jumpers.
- A **jumper** is a small removable link on two pins: **fitted** (on) or **open** (off). On this card **fitted reads 0
  and open reads 1** (section 13).
- `A2`–`A31` are the bus's address lines. The bus has no `A0` or `A1`: the byte enables say which bytes of the word
  are meant.

## 2. The card's registers

The P32W's devices live at the very top of the address space, from `0xFFFF_8000` up. Each device card has a **4 KiB
window** there, chosen by three jumpers on the card: window *n* starts at `0xFFFF_8000` + *n* × `0x1000`. The I/O
card's registers are in the **top 256 bytes** of its window. Its window jumpers are open by default, which is window 7:
`0xFFFF_F000` to `0xFFFF_FFFF`, with the registers from `0xFFFF_FF00`.

![The top 256 bytes of window 7 as a grid: a row per 32-bit word, a column per byte lane, lane 3 on the left and lane 0
on the right. FF00 to FF0F and FF30 to FF3F: the four UARTs' eight byte registers each (data, IER, IIR/FCR, LCR in the
first word; MCR, LSR, MSR, SCR in the second), teal. FF10, FF14, FF18: the timer's three word registers TCOUNT, TRELOAD
and TCTRL across all four lanes, pink. FF20 and FF21: the input and output ports, brown. FF40, FF41: the RTC's register
number and register, yellow. FF50 to FF55: USB 0's data and command / status, the network's NDATA and NSTAT, USB 1's
data and command / status, orange. FFF0, FFF1: the card's ID and revision, and FFF4, the interrupt status word, grey.
The gaps, and every unused byte, give no answer, so an access there causes a bus error](images/io-card-register-map.svg)

| Address | Device | Size | Interrupt level (default) |
|---|---|---|---|
| `FF00`–`FF07` | UART 0, the console | bytes | 2 |
| `FF08`–`FF0F` | UART 1 | bytes | 3 |
| `FF10`, `FF14`, `FF18` | the timer: TCOUNT, TRELOAD, TCTRL | words | 0 |
| `FF20`, `FF21` | the input port, the output port | bytes | none |
| `FF30`–`FF37`, `FF38`–`FF3F` | UARTs 2 and 3 | bytes | 2, 3 |
| `FF40`, `FF41` | the RTC: `FF40` register number, `FF41` the register | bytes | 5 (provisional: see "What is not yet confirmed") |
| `FF50`, `FF51` | USB 0: `FF50` data, `FF51` command (write) / status (read) | bytes | 6 |
| `FF52`, `FF53` | the network mailbox: `FF52` NDATA, `FF53` NSTAT (read) / NCTRL (write) | bytes | 7 |
| `FF54`, `FF55` | USB 1: as USB 0 | bytes | 6 |
| `FFF0`, `FFF1` | the card's ID (1) and revision (0) | bytes | |
| `FFF4` | the interrupt status: a bit per device that is asking | word | |

Every device card has an ID, a revision and an interrupt status register at `FFF0`, `FFF1` and `FFF4` of its window, so
a program can find out what is in each window by reading them.

**The wrong size is a bus error.** A byte register answers only a byte access, and a word register only a word access.
Any other address in the window, or the right address at the wrong size, gets no answer, and the CPU gets a bus error.
So a program's mistake shows at once, instead of quietly reading nonsense. A write to a register that can only be read
(the ID, the revision, the interrupt status, the input port) is answered and ignored.

**Where the other cards sit.** Each device card has a window and levels of its own, set by its jumpers. At the
defaults:

| Card | Window | Its registers | Interrupt level |
|---|---|---|---|
| video | 5 | `0xFFFF_DF00` | 4 |
| disk | 6 | `0xFFFF_EF00` | 1 |
| I/O (this card) | 7 | `0xFFFF_FF00` | one per device, as in the table above |

## 3. The card at a glance

The picture at the top of the page shows the board with every part tinted in its area's colour. The pictures that show
the card's areas (the block diagram, the registers, the jumpers, the mailbox, the timer, the interrupts) use the same
colours.

<table>
<thead><tr><th>Colour</th><th>Area</th><th>Parts</th><th>What it does</th></tr></thead>
<tbody>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ede9fe;border:3px solid #6d28d9;border-radius:3px"></span></td>
<td><b>The bus and decode</b></td><td>U1, U2 74HCT541; U3, U4 74HCT688; U5–U9 GALs IOSEL, IOBE, IODEC1, IODEC2, IOSTB; U10–U13 4 × 74HCT245; U59 GAL NSTB; U86 74HC05</td>
<td>Decides whether a cycle is for this card and which register it means; joins the bus's four lanes to the card's byte bus; makes the strobes, the wait state and the answer.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ccfbf1;border:3px solid #0f766e;border-radius:3px"></span></td>
<td><b>The serial ports</b></td><td>U14 1.8432 MHz oscillator; U15, U17, U19, U21 4 × TL16C550 UART; U16, U18, U20, U22 4 × MAX232A; J4–J7 4 × DE-9</td>
<td>Four RS-232 ports, wired like a PC's COM ports. UART 0 is the console.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fce7f3;border:3px solid #be185d;border-radius:3px"></span></td>
<td><b>The timer</b></td><td>U23, U24 GALs TIMDEC, TIMCTL; U25–U32 8 × 74F163; U33, U37, U41, U45 4 × 74HCT374; 12 × 74HCT540 (the rest of U34–U48)</td>
<td>A 32-bit count down, once a microsecond; it asks for an interrupt when it reaches 0, and starts again.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fef08a;border:3px solid #a16207;border-radius:3px"></span></td>
<td><b>The real-time clock (RTC)</b></td><td>U58 DS12C887</td>
<td>The date and time, kept by its own battery with the power off.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ffedd5;border:3px solid #c2410c;border-radius:3px"></span></td>
<td><b>USB and the network</b></td><td>J10, J11 sockets for 2 × CH376S modules; U60 GAL MBOX; U62, U64 2 × 74HCT574; U63 74LVC244; U65 74HCT244; U66 CD74HC4050; U61 LD1117 3.3 V regulator; A1 Pico 2 W; A2 WIZ850io</td>
<td>Two USB sockets for memory sticks, and the small computer that runs the network, with the mailbox through which the P32W talks to it.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#eedfd0;border:3px solid #78350f;border-radius:3px"></span></td>
<td><b>The ports</b></td><td>U55 74HCT541; U56 74HCT574; U57 74HCT541; J8, J9 10-pin headers; RN2</td>
<td>Eight inputs and eight outputs for anything you like to connect.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#f3f4f6;border:3px solid #4b5563;border-radius:3px"></span></td>
<td><b>Interrupts, status and jumpers</b></td><td>U49–U54 74HCT541 and 74HCT125 (the status bus); U67, U68 74HCT14; U69–U77 9 × 74LS145; U78 74F138; U79–U85 GALs IVA–IVE, IOPRI, IOVEC; JP1–JP30; RN1, RN3–RN6</td>
<td>Puts each device's request on its jumpered level; answers the CPU's "who is it?" with a vector; reads out the timer's control and the interrupt status; and carries the thirty jumpers.</td></tr>
</tbody>
</table>

The card has **86 numbered parts**, U1 to U86 (the chips, the serial ports' oscillator and the 3.3 V regulator; 16 of
them are GALs), plus the Pico and the WIZ850io module. Counting the resistors, capacitors, jumpers and connectors, it
has 255 parts in all.

**How it is laid out.** With the card standing, the bus connectors are at the bottom. The connectors for cables (the
four DE-9 serial plugs, the two USB sockets, the network's RJ45 on the WIZ850io, and the two port headers J8 and J9) are
along the front edge at the top, facing out so that a cable plugs straight in; the Pico sits there too. The thirty
jumpers are in a row up the right-hand edge.

## 4. Inside the card: following a cycle

![The block diagram, drawn as the card stands. The bus along the bottom as three coloured lines. On the left, the decode
and the strobes (violet: the buffers, two 74HCT688s and the GALs IOSEL, IOBE, IODEC1, IODEC2, IOSTB and NSTB), fed by
the address, the byte enables and the strobes, and driving -ACK and -WAIT back onto the bus. A red line from the decode,
"a select for each register; -RD, -WR", runs up the left and across to every device. Across the middle, the card's byte
bus ID0-ID7 (green), with the UARTs (teal), the RTC (yellow), the USB modules and the mailbox (orange) and the ports
(brown) above it, each joined to it both ways, and each but the RTC joined to the front edge at the top. The lane
transceivers (violet, four 74HCT245s) join the byte bus to the bus's data lines; the decode tells them which lane. On
the right, the timer (pink) is joined to the data lines D0-D31 both ways, not through the byte bus, and passes EN and
PEND to the status bus (grey), which drives D0-D31. A dashed red line collects each device's request into the interrupts
block (grey: nine 74LS145s, a 74F138 and the GALs IVA-IVE, IOPRI and IOVEC), which drives -IRQ0 to -IRQ7 onto the bus
and puts the vector on the byte bus](images/io-card-block-diagram.svg)

When the MMU/data card runs a cycle, five GALs decide in turn whether it is for this card and what it means. (The
block diagram's decode box also lists NSTB, a sixth GAL: it makes the strobes of the mailbox, the output port and the
RTC, section 8.)

**Is it for this card? (GAL IOSEL).** Two 74HCT688 comparators (each compares eight inputs with eight others and says
"equal") check that address bits 31 to 16 are all ones. GAL IOSEL then checks that bit 15 is 1, that bits 14 to 12
equal the window jumpers, and that bits 11 to 8 are all ones (`F`): the top 256 bytes of the window. If `-MRD` is
low it raises `CRD` (a read of this card); if `-MWR` is low, it raises `CWR` (a write).

**What size? (GAL IOBE).** From the byte enables it makes two signals: `BYTE` when exactly one lane is enabled, `WORD`
when all four are.
For a byte, it also gives the lane's number: the byte's place in its word.

**Which register? (GALs IODEC1, IODEC2).** From address bits 7 to 2 and the lane, they make one select line per
register, or per device for the UARTs, the USB modules and the RTC, whose own register number comes from the address and
the lane: one for each UART, each USB module, the RTC, the ports, the timer's three registers and so on. Every select
also needs the right size, so a wrong size selects nothing, and nothing answers.

**The byte bus.** All the byte devices (the UARTs, the RTC, the USB modules, the ports, the mailbox) share one 8-bit
bus on the card, `ID0`–`ID7`. Four 74HCT245 transceivers, one per lane, join it to the backplane's data lines; GAL
IOSTB turns on only the lane the access uses, pointing onto the card for a write and onto the bus for a read. So a
byte whose address has `01` as its two lowest bits (such as `FF01` or `FF05`) travels on lane 1, `D8`–`D15`, and still
reaches the byte bus. The word registers (the timer and the interrupt status) do not use the byte bus: they reach all
32 data lines through their own buffers.

**Answering (GAL IOSTB).** When a register is selected, IOSTB sets its own `ACK` output high, and a 74HC05
open-collector inverter turns that into the shared bus line `-ACK` pulled low: "this card answers". For a byte register
it also pulls `-WAIT` (section 5).

## 5. A byte access takes two clocks

The UARTs, the RTC and the USB modules are ordinary peripheral chips with their own read strobe (`-RD`) and write strobe
(`-WR`). They need the strobe held low for a minimum time, and a write's data held steady for a short time after the
strobe ends. One 333 ns bus cycle is not enough for all of that, so **every byte register adds one wait state**: the
access takes two clocks, 667 ns at 3 MHz. A read of the word registers (the timer, the interrupt status) and the
acknowledge cycle (section 12) need no wait: one clock. A **write** to a word register takes two clocks too (D163), so
that the timer's reload register can take the new value as the first clock ends and still have it held a whole clock.

![The timing of a byte read and a byte write over two clocks, in four half clocks of 167 ns: 0, 167, 333, 500, 667 ns.
CLK high in each clock's first half. The address and byte enables arrive on the bus at about 110 ns, with -MRD or -MWR.
-ACK and -WAIT go low a little later, after the decode. -WAIT goes high again just after the edge that ends clock 1, as
W1 sets; W1 stays set through clock 2. -RD goes low at the middle of clock 1 and stays low to the end of the cycle; the
read's data comes out of the device a little after -RD falls and stays steady to the end. -WR goes low at the middle of
clock 1 and high at the middle of clock 2, a whole clock; the write's data is valid on the bus from about 140 ns to the
end of the cycle. A key at the bottom shows a value on the lines, not yet valid, nobody driving, and a single
line](images/io-card-byte-timing.svg)

| | Clock 1, first half | Clock 1, second half | Clock 2, first half | Clock 2, second half |
|---|---|---|---|---|
| `-ACK` | low, after the decode | low | low | low |
| `-WAIT` | low, after the decode | low | high | high |
| `W1` | 0 | 0 | 1 | 1 |
| `-RD` (a read) | high | low | low | low |
| `-WR` (a write) | high | low | low | high |

1. **Clock 1.** The MMU/data card puts the address on the bus and pulls `-MRD` or `-MWR` (about 110 ns into the cycle).
   The decode selects the register, and IOSTB pulls `-ACK` and `-WAIT` low. When `CLK` falls, half way through the
   clock, IOSTB pulls `-RD` or `-WR` low.
2. **The end of clock 1.** The MMU/data card sees `-WAIT` low at the rising edge of `CLK`, so it stretches the cycle by
   one more clock, keeping the same address, strobe and data on the bus. It also holds the CPU back, so that the CPU
   waits for the result. At the same edge GAL IOSTB sets **`W1`**, a flip-flop meaning "this is the second clock"; with
   `W1` set, IOSTB lets `-WAIT` go high.
3. **Clock 2.** `-WAIT` is high, so this clock is the last. For a write, `-WR` goes high half way through: the chip
   takes the data on that rising edge of `-WR`, with half a clock still to go before the data changes. For a read, `-RD`
   stays low to the end, so the byte is still on the bus when the MMU/data card takes it.
4. **The end of clock 2** ends the cycle: the MMU/data card takes a read's data at that edge and lets go of the bus, the
   strobe goes high, and `W1` clears.

How can one flip-flop count the clocks? At each rising edge of `CLK`, `W1` becomes 1 if a byte access is under way and
`W1` is 0; otherwise it becomes 0. A byte access lasts exactly two clocks, so `W1` is 0 in its first clock and 1 in its
second. Every other cycle leaves it at 0.

## 6. The serial ports

The card has four **TL16C550 UARTs**, from the same family as a PC's serial ports. Each has eight byte registers at
eight addresses: the data, the interrupt enable (IER), the interrupt identification and FIFO control (IIR, FCR), the
line control (LCR), the modem control (MCR), the line status (LSR), the modem status (MSR) and a scratch register (SCR).
The programmer's guide gives their bits ([section 6.1](programmers-guide.md)). The UART's own register number, 0 to 7,
comes from address bit 2 and the byte's lane: `FF05` is in the word at `FF04` (address bit 2 is 1, which counts 4) on
lane 1 (which counts 1): register 4 + 1 = 5, the LSR.

- **The speed.** One 1.8432 MHz oscillator drives all four. A UART's speed is 1.8432 MHz / (16 × the divisor): a divisor
  of 12 gives 9600 baud, the console's speed.
- **The cable.** A MAX232A for each UART turns its 5 V signals into RS-232's, making the higher voltages from +5 V with
  its own charge pump (four 100 nF capacitors each). Each port is a **DE-9 plug** on the front edge, wired like a PC's
  COM port: pin 2 receive, 3 transmit, 5 ground, 7 RTS and 8 CTS (the handshake pair: "request to send", "clear to
  send").
- **The interrupt.** A UART asks for attention when a byte has arrived, or when it is ready for the next byte to send,
  if those interrupts are switched on in its IER.
- **Reset.** The bus's reset resets all four UARTs.

## 7. The interval timer

The timer is how the operating system keeps time and shares the CPU among programs: it interrupts 50 times a second,
and each interrupt is a chance to switch to another program.

![A graph of TCOUNT against time: a sawtooth that starts at 20,000, falls by 1 every microsecond to 0, jumps back to
20,000 ("reloaded from TRELOAD") and falls again. At each 0, at 20, 40 and 60 ms, a red arrow marks "PEND sets". Below,
four pink boxes: TCOUNT (FF10), eight 74F163s holding the count, inverted; TRELOAD (FF14), four 74HCT374s holding the
start value, inverted, with an arrow "reload" into TCOUNT; TCTRL (FF18), GAL TIMCTL, bit 0 EN, bit 1 PEND; and twelve
74HCT540s that invert on the way in and out](images/io-card-timer.svg)

| Register | What it is |
|---|---|
| **TCOUNT** (`FF10`) | the count. It counts down by 1 every microsecond while the timer is on. |
| **TRELOAD** (`FF14`) | the value TCOUNT starts again from when it reaches 0. |
| **TCTRL** (`FF18`) | bit 0 **EN**, the timer is on; bit 1 **PEND**, it has reached 0 (the interrupt request). Writing a 1 into bit 1 clears PEND. |

The operating system sets TRELOAD and TCOUNT to 20,000 and TCTRL to 1: an interrupt every 20,000 µs, 50 a second.

**How it is built.**

- **The counter** is eight 74F163 4-bit counters in a chain: 32 bits. They hold the **inverse** of TCOUNT (every bit
  flipped) and count **up**. Counting the inverse up is the same as counting TCOUNT down: when TCOUNT goes from 5 to 4,
  its inverse goes from `…FFFA` to `…FFFB`. And "TCOUNT has reached 0" becomes "the counter is all ones", which the
  counters already signal on their carry output (`ALLONES`), with no extra logic. Fast 74F parts are used so that the
  carry ripples through all eight within one clock.
- **The reload register** is four 74HCT374s holding the inverse of TRELOAD.
- **Inverting buffers** (74HCT540s) between the data lines and the counters invert each value once on the way in and
  once on the way out, so a program always sees the true values. GAL TIMDEC switches them on for each read and write.
- **GAL TIMCTL** controls the timer, clocked by `CLK`. A **prescaler** (a small counter inside the GAL) counts three
  clocks to make a 1 µs tick from the 3 MHz clock (four at 4 MHz, when `-FAST` is low, so the tick is 1 µs either way);
  at each tick the counters count once. As soon as the counter is all ones, at the next rising edge of `CLK`, TIMCTL
  reloads it from the reload register and sets **PEND**. So TCOUNT reads 0 for one clock only. Reset clears EN and PEND,
  but not TCOUNT or TRELOAD.

## 8. The real-time clock (RTC)

A **DS12C887** keeps the date and time, with a battery inside it that lasts for years with the power off. It also has
a little battery-backed memory. It is reached through two byte registers: write the number of the RTC's own
register you want to `FF40`, then read or write that register at `FF41`.

**Latching the register number.** The DS12C887 uses the same eight pins for its register number and its data, so it
needs to be told which is which: it takes the register number on the falling edge of its **AS** (address strobe) input.
When the program writes `FF40`, GAL NSTB raises AS when `CLK` falls in the middle of the access's first clock, and
drops it when `CLK` rises at the end of that clock (D161, 2026-12-08). The access goes on for a second clock, so the
number stays on the byte bus for a whole clock (333 ns) after AS falls: far more than the chip's hold time, by
construction rather than by a race between chip delays. (Until D161, AS fell at the end of the second clock, the same
edge at which the MMU/data card ends the cycle and lets go of the bus; whether the number stayed long enough then was
a race between two chains of chip delays that no datasheet figure could settle.) Reading `FF40` gives `0xFF`.

## 9. The USB ports

Two **CH376S modules**, each plugged into a 16-pin header, with the module's USB-A socket at the front edge. A CH376S
handles the USB stick and its FAT file system (the disk format PCs use on memory sticks) itself: the P32W sends it
commands ("open this file", "read 64 bytes") and data through two byte registers, data at the even address and command
or status at the odd one. Each module asks for attention on its `INT#` pin.

The modules run at 5 V. The card cannot reset a module (its reset pin is not on the module's header), so the
operating system's driver resets each module with the module's own reset command when it starts.

## 10. The network: a computer in a mailbox

Networking needs a lot of software, so the P32W hands it to a small computer: a **Raspberry Pi Pico 2 W** (A1), wired to
a **WIZ850io** module (A2), which is a W5500 Ethernet chip with its RJ45 socket. The Pico runs its own program (its
firmware) and talks to the WIZ850io over SPI (a simple four-wire serial link). The P32W and the Pico talk through a
**mailbox**: two one-byte registers and a few flags.

![The mailbox. On the left the card's byte bus. Along the top, the request path: the request register U62 (a 74HCT574,
written by a write of NDATA), then U63, a 74LVC244 at 3.3 V that drives the Pico's data pins PD0-PD7 (GP0-GP7) while the
Pico holds -PRD low; a red line from the Pico, -PRD (GP8), turns U63 on. Below it, the reply path: from PD0-PD7 into the
reply register U64 (a 74HCT574), read onto the byte bus by a read of NDATA; a red line from the Pico, PWR (GP9), clocks
it. On the right, the Pico (A1) and, below it, the WIZ850io (A2), joined by SPI. At the bottom, GAL MBOX holds the flags
TXE, RXF and IEN and makes the RESET pulse, clocked by CLK; TXE and RXF go to the Pico (GP10, GP11) through U66, a
CD74HC4050 at 3.3 V; the Pico's -PRD and PWR come back into MBOX, synchronised, the leading edge only; READY and ATTN
(GP12, GP13) come back to U65, a 74HCT244 that puts NSTAT on the byte bus, together with RXF, TXE and IEN from MBOX. A
dashed line divides the 5 V side, the P32W's, from the 3.3 V side: U63, U66 and the Pico](images/io-card-mailbox.svg)

| Register | Read | Write |
|---|---|---|
| **NDATA** (`FF52`) | the Pico's reply byte | a request byte for the Pico |
| **NSTAT / NCTRL** (`FF53`) | NSTAT: bit 0 **RXF** (a reply byte is waiting), 1 **TXE** (the request register is empty), 2 **ATTN** (the Pico wants attention), 3 **IEN** (interrupts on), 7 **READY** (the Pico's firmware is running) | NCTRL: bit 3 IEN; bit 7 RESET (resets the Pico) |

**Sending a byte to the Pico.**

1. The P32W checks that TXE is 1, then writes the byte to NDATA. The byte goes into the request register, and GAL MBOX
   clears TXE: the register is full.
2. The Pico sees TXE go to 0 on its GP10 pin. It pulls `-PRD` low; that turns on U63, which puts the register's byte on
   the Pico's data pins, and the Pico reads it.
3. When `-PRD` goes low, MBOX sets TXE again: the register is free for the next byte. The Pico may still be holding
   `-PRD` low at that moment, so in principle the P32W could write the next byte while the Pico is still reading the
   last one. In practice it cannot be that quick: TXE rises only one to two clocks (333 to 667 ns) after `-PRD` falls,
   because of the synchroniser below, and the P32W then has to read NSTAT, test the bit and run a store before the
   register changes, several more clocks. The Pico reads its pins within a few tens of nanoseconds of pulling `-PRD`
   low, so its firmware must simply take the byte at once, before doing anything else, and then let `-PRD` go. The
   firmware is not written yet; this is a rule for it.

**A reply.**

1. The Pico puts a byte on its data pins and raises `PWR`, which clocks it into the reply register; MBOX sets RXF.
2. The P32W sees RXF = 1 and reads NDATA; the read clears RXF.

**ATTN and the interrupt.** The Pico raises ATTN when it wants the P32W's attention. If IEN is 1, MBOX passes that on as
the network's interrupt request.

**Crossing between two unrelated clocks.** The Pico's strobes are not in step with the P32W's clock: `-PRD` or
`PWR` may change at any moment, even just as `CLK` rises. If a flip-flop sees its input change at the very moment of
its clock edge, it may take a while to decide between 0 and 1. So GAL MBOX passes each strobe through two flip-flops
clocked by `CLK`, one after the other (a **synchroniser**): the second sees only what the first has already settled on.
MBOX then acts only on the **leading edge**, that is, when the first flip-flop has changed and the second has not
yet. That is true for exactly
one clock, so each strobe acts exactly once, however long the Pico holds it.

The Pico runs at 3.3 V, the card at 5 V. U63 (a 74LVC244, which runs at 3.3 V and accepts 5 V inputs) and U66 (a
CD74HC4050 buffer at 3.3 V) bring the card's signals down to 3.3 V for the Pico; the Pico's 3.3 V outputs go straight
into 74HCT parts, which read anything above 2 V as a 1. Until the Pico's firmware is running, resistors hold its lines
inactive and READY reads 0. A RESET (NCTRL bit 7, or the bus's reset) holds the Pico's RUN pin low for about 15 µs,
which restarts it.

## 11. The ports

- **The input port** (`FF20`): a 74HCT541 reads eight inputs from the 10-pin header J8. Each input has a 10k pull-up, so
  an unconnected pin reads 1.
- **The output port** (`FF21`): a 74HCT574 drives the eight outputs on header J9; its outputs are always enabled.
  Reading `FF21` gives back what was written, through the second 74HCT541.
- On both headers, pins 1 to 8 are bits 0 to 7, pin 9 is +5 V and pin 10 is ground.

## 12. Interrupts

![Interrupts in three parts. At the top, asking: the timer's PEND passes through a 74HCT14 inverter into input D of
U69, a 74LS145 decoder with open-collector outputs; its inputs C, B and A come from the jumpers JP6, JP5 and JP4, all
fitted (0). Outputs 0 to 7 drive -IRQ0 to -IRQ7; outputs 8 and 9 are not connected. Asking, D = 0, so the code is 0 and
output 0 pulls -IRQ0 low; not asking, D = 1, the code is 8, wired to nothing; and a device on level 5, not asking,
gives 13, for which the 74LS145 pulls no output at all. In the middle, the acknowledge cycle for
level n in five steps: (1) the 74F138 decodes -IACK and A4-A2 = n into one line; (2) GALs IVA-IVE, two devices each:
asking, on level n?; (3) GAL IOPRI: the lowest such device number; (4) GAL IOVEC: window x 16 + the device, onto the
byte bus; (5) lane 0's 245 and IOSTB: the vector on D0-D7 and -ACK. At the bottom, the interrupt status register FFF4:
bit 0 the timer, bits 1 to 4 UARTs 0 to 3, bit 5 the RTC, bits 6 and 7 USB 0 and 1, bit 8 the
network](images/io-card-interrupts.svg)

**Asking.** Each device has a **74LS145**, a decoder from a 4-bit number (inputs D, C, B, A) to ten outputs, of which
the one numbered by the inputs goes low. Its outputs are open-collector. The device's three level jumpers go on inputs
C, B and A, and the device's request, active low, on D (a 74HCT14 inverts the requests that are active high).

- When the device asks, D is 0, so the number on the inputs is its level, 0 to 7, and the output for that level pulls
  its `-IRQ` line low.
- When it does not ask, D is 1, so the number is 8 plus the level: 8 to 15. Outputs 8 and 9 are not connected, and for
  10 to 15 the 74LS145 pulls none of its outputs low, so no line is pulled.

One chip per device, with only an inverter where the request is active high: that is the trick. Because the outputs are
open-collector, devices on one level can share its line. The CPU serves the lowest-numbered level that is asking, if the
program has that level enabled.

**Who is it? The acknowledge cycle.** When the CPU decides to serve an interrupt on level *n*, the MMU/data card runs an
**acknowledge cycle**: a bus cycle like a read, but with `-IACK` low instead of `-MRD`, and the level on address lines
A4 to A2.

1. A 74F138 decoder turns A4 to A2 into one line for that level.
2. GALs IVA to IVE each look at two devices: "is it asking, and do its level jumpers say level *n*?"
3. GAL IOPRI picks, among the devices asking on level *n*, the one with the lowest number (its bit number in the
   interrupt status register).
4. GAL IOVEC puts the **vector**, the window × 16 + that number, on the byte bus; IOSTB turns lane 0's transceiver
   toward the bus and answers with `-ACK`. No wait state: one clock.

The vector goes into the CPU's CAUSE register (bits 15 to 8), so the operating system knows which device to serve
without asking each one. If none of this card's devices is asking on that level, the card stays silent. If no card
answers, the vector reads `0xFF` (an acknowledge cycle with no answer is not a bus error), and the operating system
reads each card's interrupt status instead.

**What the CPU does with it.** The CPU serves an interrupt only while interrupts are turned on and that level is
enabled, and the lowest-numbered asking level first. It saves the address of the instruction it was about to run in
its EPC register, has the MMU/data card run the acknowledge cycle, and puts the vector into its CAUSE register. It then
switches to supervisor mode and jumps to the interrupt handler, whose address is in its VBR register; the handler reads
CAUSE to see which device asked. The [CPU card's page](cpu-card-how-it-works.md) explains this in full.

**The interrupt status register** (`FFF4`) has a bit per device: 0 the timer, 1 to 4 the UARTs, 5 the RTC (provisional),
6 and 7 the USB modules, 8 the network. Each bit is the same request signal that pulls the device's interrupt line, so
reading it shows who is asking and changes nothing. Bits 9 to 31 read 0.

## 13. The jumpers

![The thirty jumpers at their defaults, laid on their side, in ten groups of three, each in the colour of the area it
serves: the window (JP1-JP3, violet), all open, 1 1 1, window 7; then the interrupt level of each device: the timer
(JP4-JP6, pink) all fitted, level 0; UART 0 (JP7-JP9, teal) level 2; UART 1 (JP10-JP12) level 3; UART 2 (JP13-JP15)
level 2; UART 3 (JP16-JP18) level 3; the RTC (JP19-JP21, yellow) level 5; USB 0 (JP22-JP24, orange) level 6; USB 1
(JP25-JP27) level 6; the network (JP28-JP30) level 7. Each group is drawn with bit 2 on the left, as a number is
written; under each jumper its number, its bit and its value, 0 for fitted, 1 for open](images/io-card-jumpers.svg)

Each jumper connects its line to ground; when it is open a 10k resistor pulls the line up to 5 V. So **fitted reads 0
and open reads 1**. On the card the jumpers run up the right-hand edge as it stands, JP1 nearest the bus. (In the
picture each group takes the colour of the device it serves; on the board all thirty are in the grey area.)

| Jumpers | What they set | Default |
|---|---|---|
| JP1–JP3 | the window, 0 to 7: JP1 is bit 0, JP3 bit 2 | all open: window 7 |
| JP4–JP30 | three per device, its interrupt level 0 to 7, in this order: the timer, UARTs 0 to 3, the RTC, USB 0, USB 1, the network. The first of each three is bit 0. | levels 0, 2, 3, 2, 3, 5, 6, 6, 7 |

Several devices on this card may share a level; the vector still tells them apart (section 12). But **no other card may
use a level this card's jumpers give to any of its devices**, even a device that is idle: when the CPU asks "who is on
this level?", both cards could answer at once.

How to set the card up and plug it in is in section 15.

## 14. Worked examples

### 14.1 Reading the console's line status

A program that wants to send a character to the console first reads UART 0's line status register (LSR, register 5) to
see whether the UART is ready: `LBU r10, 0xFFFFFF05(r0)`, a load of one byte, unsigned, from `0xFFFF_FF05` into
register r10 (r0 always reads 0, so the address is just the constant; the assembler writes it without the underscore).

1. **Clock 1, the address.** The MMU/data card puts `0xFFFF_FF05` on the address lines (A31 to A2 give the word
   `0xFFFF_FF04`), enables lane 1 only (`BE1`: the address's two lowest bits are `01`), and pulls `-MRD` low, about 110
   ns into the cycle.
2. **Clock 1, the decode.** The 74HCT688s see bits 31 to 16 all ones. GAL IOSEL: bit 15 is 1, bits 14 to 12 are 7 (the
   window jumpers, all open), bits 11 to 8 are F: `CRD`, a read of this card. GAL IOBE: one byte enable, so `BYTE`, in
   lane 1. GAL IODEC1: address bits 7 to 3 are 0 and the access is a byte, so `U0N`: UART 0. The UART's own register
   number is address bit 2 (1) and the lane (01): 101, register 5.
3. **Clock 1, the answer.** GAL IOSTB pulls `-ACK` and `-WAIT` low and turns lane 1's 74HCT245 toward the bus. When
   `CLK` falls, half way through, `-RD` falls, and the UART drives its LSR onto the byte bus; the 245 passes it to
   `D8`–`D15`.
4. **The end of clock 1.** `-WAIT` is low, so the MMU/data card stretches the cycle by one more clock and holds the CPU.
   `W1` sets and `-WAIT` goes high.
5. **The end of clock 2.** The LSR byte has been steady on `D8`–`D15` for most of the clock. The MMU/data card takes it,
   moves it from lane 1 to the bottom of the 32-bit value and fills bits 31 to 8 with 0s (an unsigned load), and the CPU
   writes it to r10. `-MRD` and `-RD` go high, `-ACK` is released and `W1` clears. Two clocks: 667 ns at 3 MHz.

The program then tests bit 5 of r10, "transmitter ready", and if it is 1 writes the character to `FF00`.

### 14.2 The timer's interrupt

At the default jumpers: window 7, the timer on level 0.

![The timer's interrupt as four boxes and three waveforms. (1) The count reaches 0: the counters are all ones; at the
next clock GAL TIMCTL reloads them and sets PEND. (2) -IRQ0 goes low: the timer's 74LS145 pulls it; FFF4 bit 0 reads 1;
the CPU finishes its instruction. (3) The acknowledge: A4-A2 = 0; the card puts 0x70 on lane 0 and answers; CAUSE =
0x8000_7000. (4) The handler writes 3 to TCTRL: EN stays on, PEND clears and the 74LS145 lets -IRQ0 go. Below, PEND
high from step 1 to step 4; -IRQ0 low over the same time; -IACK low for one bus cycle in step 3. Not to
scale](images/io-card-timer-interrupt.svg)

1. **The count reaches 0.** The timer is on, and a tick takes TCOUNT to 0: the counters are all ones, and `ALLONES` is
   high. At the next rising edge of `CLK`, GAL TIMCTL reloads the counters from TRELOAD (20,000 again) and sets PEND.
2. **The request.** PEND, inverted by the 74HCT14, puts 0 on input D of the timer's 74LS145. Its C, B, A are 0 (all
   three jumpers fitted), so output 0 pulls `-IRQ0` low. Bit 0 of `FFF4` now reads 1. The CPU card sees `-IRQ0`. At the
   end of the instruction it is running, if interrupts are enabled and level 0 is enabled, it starts its interrupt
   sequence.
3. **The acknowledge cycle.** The MMU/data card runs a cycle with `-IACK` low and A4 to A2 = 0. The 74F138's level-0
   line goes low. GAL IVA: the timer is asking and its jumpers say level 0. GAL IOPRI: device 0. GAL IOVEC drives
   7 × 16 + 0 = `0x70` onto the byte bus; IOSTB turns lane 0 toward the bus and pulls `-ACK`. One clock. The CPU's CAUSE
   register becomes `0x8000_7000`: bit 31 says "an interrupt", bits 15 to 8 hold the vector `0x70`.
4. **The handler.** The operating system sees vector `0x70`: window 7, device 0, the timer. It counts the tick and
   writes 3 to TCTRL: the 1 in bit 0 keeps the timer on, and the 1 in bit 1 clears PEND at the end of that cycle. The
   74LS145's input D goes to 1, and `-IRQ0` goes high. Meanwhile the timer is already counting down from 20,000 again.

## 15. Setting the card up

The jumpers are explained in section 13.

1. Leave the window jumpers JP1–JP3 open (window 7): the operating system expects this card at window
   7. A different window needs no other change on the card, but the software would have to change with
   it, and no other device card may use that window.
2. Choose each device's level, 0 to 7, none of them used by another card, and fit the jumpers for the bits that are 0.
   The defaults are the levels the operating system expects.
3. Put the card in any free slot from 3 to 9, with the power off.
4. Connect the cables at the front edge: a serial terminal on the console port (J4, UART 0) at 9600 baud, and anything
   else you use.

## 16. How the design was checked

Details are in section 16 of [the I/O card: theory of operation](io-card-theory.md).

- Every GAL's equations were checked against their specification, for every input, and their programming files
  (`hardware/gal/io`) were checked too, by reading back the fuse map (the bit pattern the GAL is programmed with).
- The netlist (`generators/card_io.py`) passed its electrical checks.
- The card as wired was simulated gate by gate together with the gate-level CPU, MMU/data and memory cards
  (`generators/sim_sys.py --mem --io`). Only the insides of the UARTs, the RTC, the USB modules and the Pico's firmware
  are models, behind the card's pins. The test program `iocard_test` exercises the timer (its registers, counting,
  reaching 0, reloading, PEND, `FFF4` bit 0 and the vectored interrupt `0x70` on level 0), the RTC's registers and
  memory, both USB modules, five bus errors and a write to the ID that is ignored. Every instruction's result and every
  cycle matched the microcode emulator (`p32uemu -C`): 302 instructions, 1,192 cycles at 3 MHz; with `-FAST` low (4
  MHz), 1,252 cycles. (More cycles at the faster clock because the test waits for the timer, which counts microseconds:
  a microsecond is four clocks at 4 MHz, three at 3 MHz.) A second program, `mbox_test`, sends a request through the
  mailbox and reads the Pico's reply. `make test` runs both.
- The static timing check (`generators/p32timing.py`, D71) timed the card as wired from the datasheets, taking into
  account that byte registers have two clocks (D72).

## 17. What is not yet confirmed

- **Not built, not ordered.** Every timing figure on this page is a design figure from the datasheets.
- **The silkscreen** (the printed labels) is still to be turned so that every label reads upright with the card standing
  in the machine. The board will not be sent to be made until that is done (D150).
- **The strobes' set-up and hold times** around the UARTs' and the RTC's `-RD`, `-WR` and AS have still to be
  checked against their datasheets. *Changed 2026-12-08 (D161): AS now falls at the end of the access's first
  clock, so the register number is held a whole clock after it (section 8); the rest stands.*
- **3 MHz with every part at its slowest** is being checked again (since 2026-12-08). This card's paths were checked
  and are in time. The check missed some memory-card paths, which with every part at its worst are 20 to 30 ns too
  slow; with typical parts the machine meets its timing with room to spare.
  *Corrected 2026-12-08 (D157): the timing pass now times every path; with every part at its slowest, 182 endpoints fail at 3 MHz, up to 88 ns late (memory reads, mostly the fetch), and the fastest such clock is 2.37 MHz. With typical parts 3 MHz passes; 4 MHz does not (16.5 ns short). Ken chose faster parts on the read path (D162): with them 3 MHz passes at worst case again, with 3% in hand, and 4 MHz with typical parts, with 14% in hand.*
- **The RTC's interrupt.** The card gives the RTC status bit 5, a level (5) and a vector (window × 16 + 5),
  but the programmer's guide's list of `FFF4` bits leaves bit 5 out, the emulators have no bit 5 and answer level 5
  with `0xFF`, and the simulation does not model the RTC's request. Whether the RTC is meant to interrupt is an open
  question (see the theory page); until it is settled, its level 5 and bit 5 on this page are provisional.
- **The RTC's register number.** An earlier design raised AS sooner, and a brief glitch in the decode made it fall
  early, so the chip latched a wrong number. The timing in section 8 is the fix (D65); it has been checked only in
  simulation.
- Anything that needs a real card on the bench: the serial ports at speed, the USB modules with real sticks, the Pico's
  firmware with a real network.
