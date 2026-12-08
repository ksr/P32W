# Video card: how it works

The video card gives the P32W a screen, a keyboard and a mouse. It draws a 640 × 480 VGA picture, one bit per dot, with
a graphics chip of the 1980s, Hitachi's **HD63484 ACRTC**, that draws lines, boxes, filled areas and copied blocks by
itself on commands from the CPU. The P32W Unix console is drawn on it. Its two PS/2 sockets take a keyboard and a mouse,
read by a small microcontroller.

This page explains the card as it now stands, **revision 2**, for a reader who knows 74-series logic but has never seen
the P32W. The full design note, with the chip's timing from its manual, the simulations and the layout review, is
[the video card, revision 2](video-card-acrtc.md). (The older pages, [the video card](video-card.md) and
[its theory of operation](video-card-theory.md), describe revision 0, which was replaced before it was built.) The
netlist (the list of every part and connection) is `generators/card_video.py`.

**How the card stands today.** Revision 2 is designed, simulated and laid out, but it has not been ordered or built. Its
silkscreen is still to be turned so that every label reads upright with the card standing in the machine, and the
pre-order check holds it until that is done (D150); a few checks by hand come before an order ([the design
note](video-card-acrtc.md) §8). Nothing on this page has been measured on a real card. Where the page gives a time, it
is what the card **is designed to** do, from the chip's manual and the parts' datasheets. The software is done: both
emulators model this card, and P32W Unix runs on it there.

> **Pictures to come.** The pictures on this page are marked *Picture to come* until the shared drawing style for
> these pages is settled. The text says what each picture will show.

*Picture to come: the board (the KiCad render), standing as it does in the machine with its bus connectors at the
bottom, the VGA socket and the two PS/2 sockets at the top (the front edge), each area tinted in its colour from the
table in section 3.*

## 1. Where the card sits in the machine

The P32W is a 32-bit computer built from ordinary logic chips on large cards (9U, 340 mm deep, the size used in
industrial card racks). The cards stand in a **backplane**, a board lying flat in the frame that carries the same wires,
**the bus**, to every card.

*Picture to come: the backplane from above with its ten slots: slot 0 the debug card, slot 1 the CPU card, slot 2 the
MMU / data card, slots 3 to 9 memory, I/O, disk and video (highlighted). Arrows: the address and strobes from the MMU /
data card into the video card, the data both ways, `-ACK` and `-WAIT` back, the interrupt lines to the CPU card. A
monitor, keyboard and mouse at the video card's front edge. The picture's memory drawn inside the video card, with no
arrow to the bus.*

- **The CPU card** (slot 1) runs the program. When it writes a command to the video card, the **MMU / data card**
  (slot 2) runs the bus cycle for it.
- **The video card** (any of slots 3 to 9) is a **bus slave**: it only answers cycles addressed to its few registers.
  It also pulls an interrupt line when the chip or the keyboard needs attention.
- **The picture is not on the bus.** The picture's memory (the **frame buffer**) belongs to the chip, on the card's own
  wires. The CPU never reads or writes it directly: it asks the chip to.

The slot does not matter: jumpers set the card's addresses and its interrupt levels.

**The connectors.** Each card has three 96-pin connectors (DIN 41612) along its bottom edge: J1 (the bus cycle: address,
data, byte enables, strobes, `-ACK`, `-WAIT`), J2 (the clock, reset, interrupts) and J3 (power only in this slot).

**Words this page uses.**

- A **dot** (a pixel) is one point of the picture. **VGA 640 × 480** is 640 dots across and 480 lines down, 60 pictures a
  second. **One bit a dot**: each dot is on or off.
- The **frame buffer** is the memory holding the picture, one bit per dot. The **dot clock** (25.175 MHz here) is the
  rate at which dots go to the monitor.
- The **ACRTC** (Advanced CRT Controller) is the graphics chip. It makes the monitor's timing, reads the frame buffer to
  the screen, and draws into it on command.
- A **command** is a short list of 16-bit words telling the chip to draw: "a line from here to there", "copy this
  block". A **FIFO** (first in, first out) is a small queue: the chip has one of eight words for commands coming in, and
  one for data going out.
- A **bus cycle** is one read or write on the bus, normally one tick of the bus clock `CLK`: 333 ns at the normal 3 MHz.
  A **wait state** is an extra clock a slow card adds by pulling `-WAIT` low.
- A **byte lane** is one of the four 8-bit parts of the 32-bit data bus: lane 0 is `D0`–`D7`, lane 1 `D8`–`D15`. A
  **halfword** is 16 bits, lanes 0 and 1.
- **PS/2** is the round-socket keyboard and mouse interface of older PCs.
- An **interrupt** is a device asking the CPU to stop and deal with it, on one of eight **levels**. The **vector** is a
  number the card gives the CPU to say which device asked.
- A **GAL** is a programmable logic chip (here the ATF22V10C); its logic is written as equations in the netlist.
- A **bus error** is what the CPU gets when no card answers a cycle.

**Conventions.**

- A signal whose name starts with a dash, such as `-WAIT`, is **active-low**: it does its job at 0 V. The chip's own
  pins are named as its manual names them (CS, RS, R/W, DTACK, IRQ); CS and DTACK are active-low too.
- Numbers in hexadecimal are written `0xFFFF_DF00`; the underscore only groups the digits.
- A **jumper** is a small removable link on two pins: **fitted** (on) or **open** (off).

## 2. Where the design came from

The card is Ken's YACC1 video card design "V3", which was not built for the YACC1. Its **memory side and dot path** (the
chip, its memories, the circuit that turns memory words into dots) are taken **part for part and wire for wire**, 35
chips. Those were simulated gate by gate and timed with the parts' datasheet figures in the YACC1 design, and the margins
belong to those parts wired that way, so they are not changed: no part swapped, no gate moved into a GAL. A check in
`make test` proves the P32W netlist's copy is the same, part for part, pin for pin and net for net.

**The bus side is new**, designed for the P32W's bus: 22 chips that let the P32W talk to the chip, plus the PS/2 section
moved onto the P32W's registers.

## 3. The card at a glance

*Picture to come: the tinted render again, labelled with the area names below.*

The colours below are the ones used for the card's areas in every picture on this page.

<table>
<thead><tr><th></th><th>Area</th><th>Parts</th><th>What it does</th></tr></thead>
<tbody>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#6d28d9;border:2px solid #6d28d9;border-radius:3px"></span></td>
<td><b>Bus side</b></td><td>2 × 74HCT541, 2 × 74HCT688; GALs VSEL, VDEC, VWT; a 74ACT74; 2 × 74HCT245 and 2 × 74HCT541; GAL VRD; 74HC05</td>
<td>Decodes the card's registers; makes the chip's four-clock access; passes the data.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#0f766e;border:2px solid #0f766e;border-radius:3px"></span></td>
<td><b>The chip and its memory</b></td><td>HD63484P8 ACRTC; 2 × 128K × 8 static RAM; 2 × 74ACT573 address latches; buffers</td>
<td>Draws on command, and reads the picture out to the screen.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#be185d;border:2px solid #be185d;border-radius:3px"></span></td>
<td><b>Dot path</b></td><td>25.175 MHz oscillator; 74F163A dot counter; the control logic and delay line; 2 × 74F299 shift registers; the colour register; five resistors; the DE-15</td>
<td>Turns memory words into dots and sends them to the monitor.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#a16207;border:2px solid #a16207;border-radius:3px"></span></td>
<td><b>Font</b></td><td>27C256 font EPROM and its copy</td>
<td>The characters' shapes.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#78716c;border:2px solid #78716c;border-radius:3px"></span></td>
<td><b>Text method A</b></td><td>eight sockets, empty in the first build</td>
<td>A faster character screen laid over the graphics, for later.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#4d7c0f;border:2px solid #4d7c0f;border-radius:3px"></span></td>
<td><b>PS/2</b></td><td>ATmega328P and its crystal; 2 × 74HCT574 (data, command); a 74HCT74 (FULL, BUSY); 2 × mini-DIN-6</td>
<td>Reads the keyboard and the mouse and hands their bytes to the P32W.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#9f1239;border:2px solid #9f1239;border-radius:3px"></span></td>
<td><b>Interrupts</b></td><td>2 × 74LS145; 74F138; GAL VINT</td>
<td>Puts the chip's and the keyboard's requests on their levels; answers with a vector.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#c2410c;border:2px solid #c2410c;border-radius:3px"></span></td>
<td><b>Jumpers</b></td><td>window (3), two levels (3 each), TEXT, the RAM size</td>
<td>Where the card's registers are; which levels it uses; what is fitted.</td></tr>
</tbody>
</table>

In all: **58 chips**, 5 of them GALs; 50 in the first build, with text method A's eight sockets empty.

**How it is laid out.** With the card standing, the bus connectors are at the bottom. Next to them is the bus side.
Further out, toward the front edge, the kept memory side sits close together, placed so its fastest wires are short
(section 9). Along the front edge at the top are the POWER lamp, the VGA socket (a DE-15, labelled VGA), the two PS/2
sockets (KEYBOARD and MOUSE) and the microcontroller's programming header. The ten jumpers for the window, the levels
and TEXT are in a row along one side edge.

## 4. The registers

The card's registers are in the top 256 bytes of its 4 KiB window: window *n* at `0xFFFF_8F00` + *n* × `0x1000`. The
default is window 5: `0xFFFF_DF00`.

*Picture to come: the register page as a coloured map: the chip's two registers, the card status and PS/2 data, the
ID and interrupt status at the top, each drawn as a byte, halfword or word wide, in its area colour; the gaps grey.*

| Address | Size | Read | Write |
|---|---|---|---|
| `DF00` | halfword | **the chip's status**: FIFOs empty or full, command finished, command error | **the chip's address register**: which of its registers `DF04` reaches |
| `DF04` | halfword | the register addressed, or the chip's read FIFO | the register addressed, or the chip's **write FIFO**: commands go here |
| `DF08` | byte | **card status**: bit 0 FULL (a PS/2 byte is waiting), 1 SRC (0 keyboard, 1 mouse), 2 BUSY (a command not yet taken), 3 TEXT (method A fitted), 4 the chip's IRQ | **a PS/2 command** to the microcontroller |
| `DF0C` | byte | **PS/2 data**: reading it clears FULL | (none: a bus error) |
| `DFF0`, `DFF1` | byte | the card's ID (3), revision (2) | |
| `DFF4` | word | interrupt status: bit 0 PS/2, bit 1 the chip | |

The chip's 16-bit data lines are wired straight to lanes 0 and 1 (`D0`–`D15`), so a command word or a chip register is
one halfword access. Any other address, or a wrong size, gets no answer: a bus error.

## 5. Talking to the chip: four clocks

The chip runs on its own clock (6.294 MHz, a quarter of the dot clock), which has nothing to do with the P32W's `CLK`.
Its manual says: after its chip select (CS) goes low, the chip may take up to about 358 ns to put out read data, and up
to 428 ns to say "done" on its DTACK pin; and CS should stay low for at least three of the chip's clocks (477 ns).

There were two ways to meet that: watch DTACK and wait until it comes (passing it from the chip's clock to the bus's
through flip-flops, so an access is four or five clocks as the two clocks happen to fall), or simply **always take long
enough**. The design takes the second: **every access to the chip takes four bus clocks, three of them wait states**,
counted by GAL VWT on `CLK`. DTACK is wired to a spare GAL input and a test point, unused, in case the bench shows the
chip needing more.

*Picture to come: the four-clock access as waveforms, a read and a write. Rows: `CLK`; the bus's address and strobe (a
band); `-ACK`; `-WAIT`; RS and R/W at the chip; CS; the data buffers' window; the chip's data. The chip's own clock drawn
faintly underneath, to show it is not in step. A key for a single line, a band, the shading for "not yet valid", and
the middle line for "nobody driving".*

| | Clock 1 | Clock 2 | Clock 3 | Clock 4 |
|---|---|---|---|---|
| `-ACK` | low | low | low | low |
| `-WAIT` | low | low | low | high |
| RS and R/W at the chip | settle | held | held | held, and a clock after |
| CS | high | low from the middle | low | read: low to the end; write: high from the middle |

- **RS and R/W** (which register, read or write) are held in two registers of GAL VWT from the end of clock 1, so they
  are steady half a clock before CS falls and a clock after it rises.
- **CS is a flip-flop**, half a 74ACT74, clocked by `-CLK` (which rises in the middle of each bus clock). It is never a
  decode. That matters: the chip samples CS with its own clock, at any moment. A CS made by gates from the address could
  flicker for a few nanoseconds while an unrelated address settles, and the chip might take that flicker as an access.
  A flip-flop's output changes only at its clock edge.
- **A write ends half a clock early**: the chip takes the data as CS rises, and the bus holds it half a clock more.
- **A read's data** is taken by the MMU / data card at the end of clock 4.

At 3 MHz an access is 1.33 µs, and CS is low 833 ns for a read and 667 ns for a write. At 4 MHz a write's CS is low
500 ns, the tightest figure, still above the 477 ns asked. The card's own registers (status, PS/2, ID) answer in one
clock, except a PS/2 command, which takes two.

## 6. How the picture is made

*Picture to come: the dot path. The chip's memory cycle: the chip puts an address on its memory bus, the two RAMs put
out a 16-bit word, the two 74F299 shift registers take it and shift it out a dot at a time at 25.175 MHz; the colour
register's bits gate the dot onto the red, green and blue lines through resistors to the DE-15; the chip's HSYNC and
VSYNC go to the DE-15 too. Above it, the chip's drawing cycles sharing the same memory.*

- **The frame buffer** is two 128K × 8 static RAMs side by side: 128K words of 16 bits, room for six screens (one screen
  is 640 × 480 bits, 19,200 words).
- **The chip owns that memory.** In each of its memory cycles it either reads words to show on the screen or works on
  a drawing command. Showing the picture comes first; drawing takes the cycles left over.
- **The dot path** takes each 16-bit word the chip reads for the screen and shifts it out a dot at a time, through two
  74F299 shift registers clocked at the dot rate, 25.175 MHz.
- **Colour.** One bit a dot means a dot is on or off. A **colour register**, made from the chip's attribute byte, says
  which of red, green and blue an "on" dot lights: eight colours, for the whole picture at once. It also sets the sync
  pulses' polarity. Resistors make the VGA signal levels for the DE-15.
- **The sync pulses** come from the chip, which times the whole VGA frame.

The fine timing of this path (fractions of a nanosecond in places) is why it is copied exactly and why the board was
laid out around it (section 9).

## 7. Text on the screen

There are two ways, and the card has room for both:

- **Method B, in use: the chip draws the characters.** The font's 256 character shapes are drawn into an unused part
  of the frame buffer, below the screen. To put a character on the screen, the kernel sends one block-copy command
  (`AGCPY`, five words) that copies its shape into place. The console is 80 columns by 25 rows of 8 × 16-dot cells,
  in the middle 400 of the 480 lines. Bold, underline and inverse are made by the chip at start-up as seven more copies
  of the font, in about 0.2 s. A scroll is one copy and one clear: about 30 ms for the chip.
- **Method A, for later: a character screen** laid over the graphics, in eight more chips that the first build leaves
  out. Their sockets and wires are on the board; the TEXT jumper tells software they are fitted.

**Why the chip's interrupt matters.** The chip is busy for about 30 ms during a scroll, and its command FIFO holds only
eight words. A kernel that waited would hold every program up. Instead, the kernel queues the command words in memory,
fills the chip's FIFO, and goes on; when the FIFO runs empty, the chip interrupts, and the kernel sends the next eight.
The console then behaves like a serial port's transmitter.

## 8. The keyboard and the mouse

An **ATmega328P** microcontroller reads both PS/2 sockets with firmware from the YACC1 design. It turns keyboard scan
codes into ASCII characters and VT100 escape sequences (an arrow key is `ESC [ A`, and so on), and passes mouse packets
as they come, in one queue for both. It never touches the P32W's bus: it talks through two latches and two flags.

*Picture to come: the ATmega on the right, the P32W's bus on the left, and between them the data latch (ATmega to
P32W) with the FULL flag, and the command latch (P32W to ATmega) with the BUSY flag, each flag drawn as a lamp.*

- **A byte from the keyboard or the mouse.** The ATmega loads it into the **data latch** and sets **FULL** (and SRC to
  say which device). The P32W reads `DF0C`, which gives the byte and clears FULL. The ATmega waits for FULL to clear
  before it loads the next.
- **A command to the ATmega** (keyboard lamps, mouse on or off, reset). The P32W writes it to `DF08`; the **command
  latch** takes it and sets **BUSY**. The ATmega reads the latch when it comes round its loop, and clears BUSY.
- **The strobes are registers, never decodes.** Clearing FULL and loading the command latch are done by registers in
  GAL VWT, one clock after the access was decoded. A strobe made straight from the decode could fire on an address that
  was only passing by on its way to settling, and lose a byte or take a false command.

**The rules for software** follow from that, whatever the ATmega's real speed turns out to be: read `DF0C` only while
FULL is set, write `DF08` only while BUSY is clear, and never stop the machine waiting for the ATmega (after a reset it
can be busy for about two seconds).

## 9. Laid out for its timing

The memory side's smallest timing margins are fractions of a nanosecond, and a centimetre of board track costs about
0.07 ns. So the layout was checked with every track's length turned into a delay. The first layout failed one run in
twenty: one latch got its data 0.7 ns too late. The parts were in the wrong places, and the chip faced away from its
memories. The board was placed again for the nets that matter: the chip **turned end for end** (its memory side toward
the memories), the dot counter under the chip's clock pin, the oscillator between the counter and the buffers it
times. With the routed board's tracks, every run passes, the smallest margin half a nanosecond.

**Five chips are turned end for end** (pin 1 at the right, where every other chip's is at the left): the ACRTC, its two
address latches and two of method A's latches. Each says `PIN 1 >` on the silkscreen. Mind them when fitting the
sockets.

## 10. Interrupts

The card has **two devices**, each with its own level jumpers and its own vector:

| Device | Asks when | Status bit (`DFF4`) | Default level | Vector |
|---|---|---|---|---|
| 0, PS/2 | a byte is waiting (FULL), with the ATmega's interrupts on | 0 | 4 | window × 16 + 0 |
| 1, the chip | whatever the chip's own settings enable: its write FIFO empty or ready, a command finished, an error | 1 | 4 | window × 16 + 1 |

*Picture to come: the two requests into their 74LS145s with their level jumpers, onto the `-IRQ` lines; below, the
acknowledge path: `-IACK` and A4–A2 into the 74F138, GAL VINT, GAL VRD putting the vector on lane 0.*

- **Asking.** A **74LS145** for each device (a decoder with open-collector outputs) pulls the line of its jumpered level
  while the device asks, and no line when it does not.
- **Who is it?** When the CPU takes the level, the MMU / data card runs an **acknowledge cycle** (`-IACK` low, the level
  on A4 to A2). A 74F138 decodes the level, GAL VINT finds which of the card's devices is asking on it, and GAL VRD puts
  the vector on lane 0: with window 5, `0x50` for the keyboard or `0x51` for the chip.

## 11. A worked example: a key press reaches the console

At the default jumpers (window 5, both devices on level 4), with the kernel running:

*Picture to come: the steps below as a strip: the key, the ATmega, the data latch and FULL, `-IRQ4`, the acknowledge
cycle with the vector `0x50` on lane 0, the CPU reading `DF0C`, then the echo going to the chip as an
`AGCPY` command through the write FIFO.*

1. **The key.** The user presses `A`. The keyboard sends its scan code to the ATmega, which turns it into the ASCII byte
   `0x61` (lower-case a), loads it into the data latch, and sets FULL.
2. **The request.** FULL, with the ATmega's interrupts on, makes device 0 ask. Its 74LS145 pulls `-IRQ4` low.
3. **The acknowledge cycle.** At the end of its current instruction the CPU takes level 4. The card answers the
   acknowledge cycle with the vector 5 × 16 + 0 = `0x50`, and the CPU's CAUSE register holds it.
4. **The read.** The kernel's handler reads `DF0C` (one bus clock): the byte `0x61`. Reading it clears FULL, and the
   request goes away.
5. **The echo.** The console echoes the `a`. The kernel puts an `AGCPY` command (five words) in its queue, and writes it
   to `DF04`, the chip's write FIFO, a halfword at a time; each write is a four-clock access. The chip copies the `a`
   shape from below the screen into the cursor's cell.
6. **The chip's interrupt.** When the chip's FIFO is empty again, the chip (device 1) asks on level 4, and the kernel
   sends whatever is waiting next, or turns the request off.

## 12. How it was checked

The card has not been built. Its design was checked in these ways (details in [the design
note](video-card-acrtc.md) §4.7–4.9):

- **The memory side and dot path**: the YACC1 design's own simulation, unchanged, run on the P32W netlist's copy at its
  eight timing corners: all pass. With the routed board's track lengths as delays, all pass.
- **The bus side against the chip's timing**: a write and a read of the chip simulated at every 4 ns of the chip's clock
  against the bus clock, at 3 and 4 MHz, with the parts slow and fast: 480 runs, all pass.
- **The bus side as wired**, at gate level: every register, 12 bus errors, the PS/2 handshake, both interrupts and
  their vectors, the jumpers; 22 planted wiring faults, each caught.
- **The card in a machine**, at gate level with the CPU, MMU / data, memory and I/O cards: a test program runs with the
  same trace and the same cycles as the emulator, at 3 and 4 MHz.

Still for the bench: the chip's real delays where its manual gives none, the ATmega firmware's real timings, and the
chip held against its 64-pin footprint, whose rows are 0.9 inches apart.
