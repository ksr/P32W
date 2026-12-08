# Video card: how it works

The video card lets the P32W use a screen, a keyboard and a mouse. It draws a 640 × 480 VGA picture, one bit per dot,
with a graphics chip of the 1980s, Hitachi's **HD63484 ACRTC**, which draws lines, boxes, filled areas and copied blocks
by itself when the CPU sends it commands. When the card is fitted, P32W Unix's console is drawn on it (the boot monitor
still uses the serial console on the I/O card, section 12). Its two PS/2 sockets take a keyboard and a mouse, read by a
small microcontroller.

This page explains the card as it is now, **revision 2**, for a reader who knows 74-series logic but has never seen
the P32W. The full design note, with the chip's timing from its manual, the simulations and the layout review, is
[the video card, revision 2](video-card-acrtc.md). (The older pages, [the video card](video-card.md) and
[its theory of operation](video-card-theory.md), describe revision 0, which was replaced before it was built.)

**Status today.** Revision 2 is designed, simulated and laid out, but it has not been ordered or built.
It will not be ordered until the printed labels on the board are turned to read upright with the card standing in the
machine (section 14). Nothing on this page has been measured on a real card. Every time given on this page is a **design
figure**, from the chip's manual and the parts' datasheets. The software is finished: the P32W's two emulators model
this card, and P32W Unix runs on it in both.

![The video card standing in the machine, its three connectors J1, J2 and J3 along the bottom. Each part is outlined and
tinted in its area's colour from the table in section 3, and a few carry a label. Violet, the bus side, is the two
left-hand columns, with GAL VWT and the chip select CS marked. Teal, the chip and its memory: the large ACRTC near the
top left of the middle, the address latches and buffers, and the two RAMs in the middle column. Pink, the dot path,
fills the columns either side of the RAMs, with the 25.175 MHz oscillator and the shift registers marked. Yellow, the
font EPROM and its buffer, below the RAMs. Brown, text method A's eight empty sockets, in two columns right of the RAMs,
among pink dot-path chips. Orange, the PS/2 section, a column right of that with the ATmega near the bottom, and the
KEYBOARD and MOUSE sockets at the top edge. Grey, the interrupts, the right-hand column with GAL VINT. White, the ten
jumpers low on the right-hand edge, the RAM jumper at the top edge and the POWER lamp at the top left. The VGA socket is
at the top edge, left of the middle](images/video-card-render-tinted.png)

## 1. Where the card sits in the machine

The P32W is a 32-bit computer built from ordinary logic chips on large cards (9U by 340 mm, the size used in industrial
card racks). The cards stand in a **backplane**, a board lying flat in the frame that carries the same wires,
**the bus**, to every card.

![The ten slots of the backplane with the cards standing in them: debug (slot 0), CPU (1), MMU/data (2), memory (3
and 4), I/O (5), disk (6), video (7, outlined heavily), and two free slots. Below them the bus as three coloured lines,
address, data and control, and a black line, the local link J3, which runs only under slots 0, 1 and 2. The CPU card
drives the control lines and listens for an interrupt, -IRQ4; the MMU/data card drives the address and carries data and
control both ways; the video card listens to the address and carries data and control both
ways](images/video-card-in-the-machine.svg)

- **The CPU card** (slot 1) runs the program. When it writes a command to the video card, the **MMU/data card**
  (slot 2) runs the bus cycle for it.
- **The video card** (any of slots 3 to 9) is a **bus slave**: it only answers cycles addressed to its few registers.
  It also pulls an interrupt line when the chip or the PS/2 section (the keyboard or the mouse) needs attention.
- **The picture is not on the bus.** The picture's memory (the **frame buffer**) belongs to the chip, on the card's own
  wires. The CPU never reads or writes it directly: it asks the chip to.

The slot does not matter: jumpers set the card's addresses and its interrupt levels.

**The connectors.** Each card has three 96-pin connectors (DIN 41612) along its bottom edge: J1 (the bus cycle: address,
data, byte enables, strobes, `-ACK`, `-WAIT`), J2 (the clock, reset, interrupts) and J3. J3 carries power in every slot;
in slots 0 to 2 only it also carries the **local link**, the CPU card's own wires to the MMU/data and debug cards. In
the video card's slots it carries only power.

**Words this page uses.**

- A **dot** (a pixel) is one point of the picture. **VGA 640 × 480** is 640 dots across and 480 lines down, 60 pictures
  a second. **One bit a dot**: each dot is on or off.
- The **frame buffer** is the memory holding the picture, one bit per dot. The **dot clock** (25.175 MHz here) is the
  rate at which dots go to the monitor.
- The **ACRTC** (Advanced CRT Controller) is the graphics chip, called **the chip** on this page. It makes the monitor's
  timing, reads the frame buffer to the screen, and draws into it on command.
- A **command** is a short list of 16-bit words telling the chip to draw: "a line from here to there", "copy this
  block". A **FIFO** (first in, first out) is a small queue: the chip has an eight-word FIFO for incoming commands and
  another for outgoing data.
- A **bus cycle** is one read or write on the bus, normally one period of the bus clock `CLK`, which is 333 ns at the
  usual 3 MHz; `CLK` is high for the first half, and `-CLK`, its inverse, rises in the middle. The **master** (the
  MMU/data card, for the CPU) puts the address and byte enables on the bus and pulls one **strobe**, `-MRD` (a read) or
  `-MWR` (a write). The card that recognises the address pulls `-ACK` to say "this is mine". At the end of the clock the
  master looks at `-WAIT`: if it is high, the cycle ends there, and a read's data is taken from the bus at that edge. A
  **wait state** is an extra clock a slow card adds by holding `-WAIT` low. The [backplane
  page](backplane-how-it-works.md) shows a cycle in full.
- A **byte lane** is one of the four 8-bit parts of the 32-bit data bus: lane 0 is `D0`–`D7`, lane 1 `D8`–`D15`, and so
  on. A **halfword** is 16 bits, lanes 0 and 1.
- **PS/2** is the round-socket keyboard and mouse interface of older PCs.
- An **interrupt** is a device asking the CPU to stop and deal with it, on one of eight **levels** (`-IRQ0` to
  `-IRQ7`). In the **acknowledge cycle** that follows, the CPU asks "who is it?" with a third strobe, `-IACK`, and the
  level on A4–A2; the card answers with a **vector**, a number that says which device asked.
- A **GAL** is a small programmable logic chip (here the ATF22V10C); its logic is written as equations, kept in
  the **netlist** (the file that lists every part and connection).
- A **register** here is a chip that takes in its inputs at a clock edge and holds them (the 74HCT574); a
  **flip-flop** holds one bit the same way. A **latch** is different: it follows its inputs while its enable is on, and
  holds them when the enable goes off (the 74ACT573).
- **Open-collector**: an output that can only pull its line low (the 74LS145 and 74HC05 here). A pull-up holds the
  line high when nothing pulls it, so several outputs can share one line.
- A **bus error** is what the CPU gets when no card answers a cycle.

**Conventions.**

- A signal whose name starts with a dash, such as `-WAIT`, is **active-low**: it does its job at 0 V. The chip's own
  pins are named as its manual names them (CS, RS, R/W, DTACK, IRQ); CS, DTACK and IRQ are active-low too.
- Numbers in hexadecimal are written `0xFFFF_DF00`; the underscore only groups the digits. The card's registers are
  also named by their last four digits: `DF00` means `0xFFFF_DF00`.
- A **jumper** is a small removable link on two pins: **fitted** (the logic sees 0) or **open** (the logic sees 1).

## 2. Where the design came from

The card is based on "V3", a video card Ken designed for his YACC1 computer but never built. Its **memory side and dot
path** (the chip, its memories, the circuit that turns memory words into dots, and text method A's sockets) are taken
**part for part and wire for wire**: 35 chips. Those were simulated gate by gate and timed with the parts' datasheet
figures in the YACC1 design, and the timing margins hold only for those exact parts wired that exact way, so nothing in
that part was changed: no part swapped, no gate moved into a GAL. An automatic check, part of the tests, confirms that
the P32W netlist's copy is the same, part for part, pin for pin and net for net, except for 11 pins where it joins the
bus side, each listed with its reason in the design note: the chip's DACK (pulled high), its data pins D8–D15
(connected, for the 16-bit bus), its DTACK (a pull-up, a test point and a spare GAL input) and the oscillator's pin 1
(tied high).

**The rest is new**, designed for the P32W's bus: 22 chips. Fourteen are the bus side, which lets the P32W talk to the
chip; four are the PS/2 section (the microcontroller, its two byte registers and its flags, kept from the YACC1 design
but with new strobes for the P32W's registers); and four are the interrupts.

## 3. The card at a glance

The colours below are the ones used for the card's areas in every picture on this page.

<table>
<thead><tr><th></th><th>Area</th><th>Parts</th><th>What it does</th></tr></thead>
<tbody>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ede9fe;border:3px solid #6d28d9;border-radius:3px"></span></td>
<td><b>Bus side</b></td><td>U1, U2, U12, U13 74HCT541; U3, U4 74HCT688; GALs U5 VSEL, U6 VDEC, U8 VWT, U14 VRD; U9 74ACT74; U10, U11 74HCT245; U7 74HC05</td>
<td>Recognises the card's register addresses; makes the chip's four-clock access; passes the data, and drives D16–D31 to 0 for a word read (U12, U13).</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ccfbf1;border:3px solid #0f766e;border-radius:3px"></span></td>
<td><b>The chip and its memory</b></td><td>U15 HD63484P8 ACRTC; U28, U29 74ACT573 address latches; U30, U31 128K × 8 static RAMs; U32, U33 74ACT245</td>
<td>Draws on command, and reads the picture out to the screen.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fce7f3;border:3px solid #be185d;border-radius:3px"></span></td>
<td><b>Dot path</b></td><td>U16 25.175 MHz oscillator; U17 74F163A dot counter; U18–U27, U41, U42 the control logic: two 74F74 flip-flops (U18, U26), a 74F21 (U27) and 74ACT gates (U19–U25, U41; U42, a 74ACT86, applies the syncs' polarity); U36–U38 74F299 shift registers; U39, U40 74ACT273 (the colour register); five resistors; J4, the DE-15</td>
<td>Turns memory words into dots and sends them to the monitor.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fef08a;border:3px solid #a16207;border-radius:3px"></span></td>
<td><b>Font</b></td><td>U34 27C256 font EPROM; U35 74HCT244, a buffer that puts the EPROM's byte on the upper 8 bits of the 16-bit memory word</td>
<td>The characters' shapes.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#eedfd0;border:3px solid #78350f;border-radius:3px"></span></td>
<td><b>Text method A</b></td><td>U43–U50: eight sockets, with their own character EPROM, empty in the first build</td>
<td>A faster character screen laid over the graphics, for later.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ffedd5;border:3px solid #c2410c;border-radius:3px"></span></td>
<td><b>PS/2</b></td><td>U51 ATmega328P and its 16 MHz crystal; U52, U53 74HCT574 (the data register, the command register); U54 74HCT74 (FULL, BUSY); J5, J6 mini-DIN-6; J7 its programming header</td>
<td>Reads the keyboard and the mouse and hands their bytes to the P32W.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#f3f4f6;border:3px solid #4b5563;border-radius:3px"></span></td>
<td><b>Interrupts</b></td><td>U55, U56 74LS145; U57 74F138; GAL U58 VINT</td>
<td>Puts the chip's and the PS/2 section's requests on their levels; finds which one asked.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ffffff;border:3px solid #6b7280;border-radius:3px"></span></td>
<td><b>Jumpers</b></td><td>JP1–JP10: window (3), two levels (3 each), TEXT; JP11, the RAM size; D1, the POWER lamp</td>
<td>Where the card's registers are; which levels it uses; what is fitted.</td></tr>
</tbody>
</table>

In all: **58 parts numbered U1 to U58**, 57 chips (5 of them GALs) and the oscillator U16; 50 of them in the first
build, with text method A's eight sockets empty.

![The block diagram, drawn as the card stands. Along the bottom, the bus connectors with their lines: the address and
BE0-BE3 (blue), the data (green), and the strobes, CLK, -CLK, -RES, -ACK, -WAIT, -IRQ0-7 and -IACK (red). The bus side
(violet, bottom left: buffers, the two address comparators, the GALs VSEL, VDEC, VWT and VRD, U9 that makes CS, and U10,
U11) takes A2-A31 and BE0-BE3, the strobes and the clock in, carries D0-D15 both ways, puts zeros on D16-D31 through U12
and U13, and drives -ACK and -WAIT. It drives the chip's CS, RS and R/W, and passes lanes 0 and 1 onto the card's own
data bus HD0-HD15, which runs across the middle and joins the chip and the PS/2 section. The jumpers (white) give the
window to the bus side and the levels to the interrupts (grey, bottom right), which pull -IRQ0-7, take the chip's IRQ
and FULL, and take -IACK and A4-A2 from the bus (their GAL VINT tells VRD which device asked). In the middle, the chip
(teal: screen timing, drawing, memory cycles) joins the frame buffer by its memory bus MAD; the frame buffer sends
16-bit words to show up to the dot path (pink), and the font (yellow: U34, with U35 putting its byte on the word) adds
the characters' shapes; the chip also feeds text method A (brown, empty sockets), and sends HSYNC and VSYNC to the dot
path, which gives it its clock 2CLK. At the top, the front edge: the dot path's R, G, B and syncs to the VGA socket, and
the PS/2 section (orange) to the keyboard and mouse, with the bus side's PS/2 strobes coming up to
it](images/video-card-block-diagram.svg)

**How it is laid out.** With the card standing, the bus connectors are at the bottom, and next to them, in the two
left-hand columns, is the bus side. The memory side, copied unchanged from the YACC1 design, sits close together in the
middle, placed so its fastest wires are short (section 9). Along the front edge at the top are the POWER lamp, the RAM
jumper, the VGA socket (a DE-15, labelled VGA), the two PS/2 sockets (KEYBOARD and MOUSE) and the microcontroller's
programming header. The ten jumpers for the window, the levels and TEXT are in a row low on the right-hand edge, JP1
nearest the bus.

## 4. The registers

The card's registers are in the top 256 bytes of its 4 KiB **window**: for window *n* the registers start at
`0xFFFF_8F00` + *n* × `0x1000` (the window itself starts at `0xFFFF_8000` + *n* × `0x1000`).
The default is window 5: `0xFFFF_DF00`.

![The register page as a grid: a row per 32-bit word, a column per byte lane, lane 3 on the left and lane 0 on the
right. DF00, lanes 0 and 1 (teal): read the chip's status, write its address register. DF04, lanes 0 and 1 (teal): the
register addressed, or the FIFOs. DF08, lane 0 (orange): read card status, write a PS/2 command. DF0C, lane 0 (orange):
read PS/2 data, which clears FULL. Then DF10 to DFEF, nothing: a bus error. DFF0 (grey): lane 0 the ID, 3; lane 1 the
revision, 2. DFF4, all four lanes (grey): the interrupt status, bit 0 PS/2, bit 1 the chip, the rest 0. Notes: the
chip's registers are halfword accesses of four clocks; the card's own registers answer in one clock, but a PS/2 command
takes two; any other address in the page, or a valid address at the wrong size, gets no -ACK, a bus error, and so does a
write to DF0C](images/video-card-register-map.svg)

| Address | Size | Read | Write |
|---|---|---|---|
| `DF00` | halfword | **the chip's status**: FIFOs empty or full, command finished, command error | **the chip's address register**: which of its registers `DF04` reaches |
| `DF04` | halfword | whichever chip register the address register selects (the read FIFO, for example) | whichever chip register the address register selects; normally the **write FIFO**: commands go here |
| `DF08` | byte | **card status**: bit 0 FULL (a PS/2 byte is waiting), 1 SRC (0 keyboard, 1 mouse), 2 BUSY (a command written but not yet read by the ATmega), 3 TEXT (method A fitted), 4 the chip's IRQ | **a PS/2 command** to the microcontroller |
| `DF0C` | byte | **PS/2 data**: reading it clears FULL | (none: a bus error) |
| `DFF0`, `DFF1` | byte | the card's ID (3), revision (2) | |
| `DFF4` | word | interrupt status: bit 0 PS/2, bit 1 the chip; bits 2–31 read 0 | |

The chip's 16-bit data lines are wired straight to lanes 0 and 1 (`D0`–`D15`), so a command word or a chip register is
one halfword access. The chip shows the bus only two registers, its address register and its data port; address line A2
(the chip's RS pin, register select) chooses between them: the bus has no A1 or A0. Every other register of the chip is
reached through the data port, after its number is written to the address register. Any other address in the page, or a
valid address at the wrong size, gets no `-ACK`: a bus error.

**`DFF4` is a whole word.** It is the one register read on all four lanes. Its two bits come up on lane 0; U12 and U13,
two 74HCT541 buffers, drive `D16`–`D31` to 0 during a word read of `DFF4`, so the upper lanes read 0 and not the 1s
the backplane's pull-ups would give.

**The chip's status bits** (bits 7–0 of `DF00`): 0 the write FIFO is empty, 1 the write FIFO has room, 2 the read FIFO
has a word, 3 the read FIFO is full, 4 the light pen (not used), 5 a command has ended, 6 area detect, 7 a command
error. Bits 15–8 are not defined by the chip's manual: software masks them.

## 5. Talking to the chip: four clocks

The chip runs on its own clock, **2CLK** (6.294 MHz, a quarter of the dot clock), which has nothing to do with the
P32W's `CLK`. Its manual says: after its chip select (CS) goes low, the chip may take up to about 358 ns to put out read
data, and up to 428 ns to say "done" on its DTACK pin; and CS should stay low for at least three of the chip's clocks
(477 ns).

There were two ways to meet that: watch DTACK and wait until it comes (this needs flip-flops to carry DTACK from the
chip's clock to the bus clock, and an access would take four or five clocks depending on how the two clocks line up),
or simply **always take long
enough**. The design takes the second: **every access to the chip takes four bus clocks, three of them wait states**,
counted by GAL VWT on `CLK`. DTACK is not used, but it goes to a spare GAL input and a test point in case
bench tests show the chip needs more time.

![A halfword read of DF04 as waveforms over four clocks, 0 to 1333 ns, the clocks labelled 1 to 3 "a wait" and 4. CLK
high in the first half of each clock. The address and -MRD from the MMU/data card, valid from about 110 ns to the end.
-ACK low after the decode, to the end. -WAIT low after the decode until the start of clock 4: three waits. RS and R/W
changing in clock 1, then held from its end until a clock after the cycle. CS, a read: low from the middle of clock 2
until RUN clears it at the end, 833 ns. CS, a write: low from the middle of clock 2 to the middle of clock 4, 667 ns.
HD0-15, the card's data bus: nobody driving until the middle of clock 2, the chip's data valid within 358 ns of CS
falling, then the chip's data to the end. D0-D15 on the bus the same, through the buffers. A dashed line at 1333 ns: the
MMU/data card takes the data. Underneath, faint, the chip's 2CLK at 6.294 MHz, out of step with CLK. Notes: the chip
asks for CS low at least 477 ns and gives its data within 358 ns; at 4 MHz a write's CS is 500 ns, the tightest figure;
CS comes from a flip-flop clocked by -CLK, never from gates; RUN, a register of GAL VWT, clears it as clock 4 ends. A
key explains a band as a value on the lines, grey as changing and not valid yet, a dashed line as nobody driving, and a
square line as a single line high or low](images/video-card-chip-access.svg)

| | Clock 1 | Clock 2 | Clock 3 | Clock 4 |
|---|---|---|---|---|
| `-ACK` | low | low | low | low |
| `-WAIT` | low | low | low | high |
| RS and R/W at the chip | settle | held | held | held, and a clock after |
| CS | high | low from the middle | low | read: low to the end (RUN clears it); write: high from the middle |
| the data buffers (U10, U11) | off | on from the middle | on | on to the end (RUN clears them) |

- **RS and R/W** (which register, read or write) are held in two registers of GAL VWT from the end of clock 1, so they
  are steady half a clock before CS falls and a clock after it rises.
- **CS comes from a flip-flop**, half of U9, a 74ACT74, clocked by `-CLK` (which rises in the middle of each bus clock).
  It is never made directly by the address-decoding gates. That matters: the chip samples CS with its own clock, at any
  moment. A CS made by gates from the address could flicker for a few nanoseconds while an unrelated address settles,
  and the chip might take that flicker as an access. A flip-flop's output changes only at its clock edge. The other half
  of U9 opens the data buffers for the same length of time.
- **RUN ends the access.** RUN is a register of GAL VWT, clocked by `CLK`, high in clocks 2 to 4. It is wired to both
  flip-flops' clear inputs, so when it falls at the `CLK` edge that ends clock 4 it clears CS and the buffers at once,
  without waiting for a `-CLK` edge. That is how a read's CS stays low to the very end: 2.5 clocks.
- **For a write, CS rises half a clock early**: in the middle of clock 4 the flip-flop's input is 1 for a write, so
  `-CLK` takes CS high. The chip takes the data as CS rises, and the bus holds it half a clock more.
- **A read's data** is taken by the MMU/data card at the end of clock 4.

| | The chip asks | At 3 MHz | At 4 MHz |
|---|---|---|---|
| CS low, a read (2.5 clocks) | 477 ns | 833 ns | 625 ns |
| CS low, a write (2 clocks) | 477 ns | 667 ns | **500 ns** |
| RS and R/W steady before CS falls | 50 ns | 167 ns | 125 ns |
| a write's data held after CS rises | 10 ns | 167 ns | 125 ns |
| the whole access | | 1.33 µs | 1.0 µs |

At 4 MHz (the machine's faster clock, set by a jumper on the CPU card) a write's CS is low 500 ns, the tightest
figure, still above the 477 ns asked. The card's own registers (status, PS/2, ID) answer in one clock, with no wait
state, except a PS/2 command, which takes two.

## 6. How the picture is made

![The dot path as blocks. Top row, teal: U15 the ACRTC, giving screen addresses, with drawing in the gaps; U28 and U29,
74ACT573s holding the address VA0-VA15; U30 and U31, the two RAMs of the frame buffer, 128K words; U32 and U33,
74ACT245s that pass the word to the chip when it draws, with an arrow back to the chip: "a drawing cycle: the word goes
to the chip (MAD), and back changed". Below the RAMs, yellow, U34 the font and U35, a character's shape where MA19 is
high. From the RAMs the word read to show, DL0-7 and DH0-7, goes down to the bottom row, pink: U36 and U37, 74F299 shift
registers, loaded once and shifted out a dot a clock by the dot clock from U16, 25.175 MHz, and U17, the 74F163 that
counts the dots and makes the chip's 2CLK (the dot clock / 4); then U38 and U41, the dot delayed to line up, then gated
by colour, with U39 and U40, the colour register (which of R, G, B light; sync polarity), below; then J4, the VGA
socket, R, G, B through 470 ohms, HSYNC and VSYNC through 68 ohms. HSYNC and VSYNC run from the chip to J4, U42 applying
their polarity. Notes: one screen is 640 x 480 dots, one bit a dot, 19,200 words; the RAMs have room for six; in use,
one, and the font's eight pictures below it; 25.175 million dots a second is a word every 16 dots, four of the chip's
cycles](images/video-card-dot-path.svg)

- **The frame buffer** is two 128K × 8 static RAMs side by side: 128K words of 16 bits, room for six screens (one screen
  is 640 × 480 bits, 19,200 words). P32W Unix uses one, with the font's pictures below it (section 7).
- **The chip owns that memory.** In each of its memory cycles it either reads a word to show on the screen or works on
  a drawing command (reading a word, changing it, writing it back). Showing the picture comes first; drawing takes the
  cycles left over.
- **The dot path** takes each 16-bit word the chip reads for the screen and shifts it out a dot at a time, through two
  74F299 shift registers clocked at the dot rate, 25.175 MHz: a new word every 16 dots, that is every four periods of
  the chip's clock 2CLK. A third 74F299 delays the dots by eight dot times, to keep them in step with text method A's.
- **Colour.** One bit a dot means a dot is on or off. A **colour register** (U39 and U40, two 74ACT273s) is loaded
  from the chip's attribute byte once per line, at the start of the horizontal sync pulse. Three of its bits are
  colour-off bits, one each for red, green and blue: together they say which colours an "on" dot lights, eight colours
  for the whole picture at once (P32W Unix leaves all three 0: white). Two more bits hold the sync pulses' polarity,
  which U42, a 74ACT86 (exclusive-OR gates), applies to HSYNC and VSYNC. Resistors make the VGA signal levels for the
  DE-15: 470 ohms in each colour, 68 ohms in each sync.
- **The sync pulses** come from the chip, which times the whole VGA frame.

The fine timing of this path (fractions of a nanosecond in places) is why it is copied exactly and why the board was
laid out around it (section 9).

## 7. Text on the screen

The card has two ways to put text on the screen, and room for both:

- **Method B, in use: the chip draws the characters.** The font's 95 printable characters (`0x20` to `0x7E`) are kept
  as a **picture** in an unused part of the frame buffer, below the screen: 48 lines, three rows of 32 characters. At
  start-up the chip copies the picture from the font EPROM (which it sees in its own memory where address line MA19 is
  high), then makes seven more pictures from it, bold, underlined, inverse and their mixes, in about 0.2 s. The eight
  take 15,360 words: with one screen of 19,200 words they fit easily, and even six screens and the eight pictures
  (130,560 words) would fit in the 131,072. To put a character on the screen, the kernel sends one block-copy command
  (`AGCPY`, five words) that copies its shape from the right picture into place. The console is 80 columns by 25 rows
  of 8 × 16-dot cells, in the middle 400 of the 480 lines; the cursor is the bottom two lines of its cell, drawn in
  exclusive-OR. A scroll is one copy and one clear: about 30 ms for the chip.
- **Method A, for later: a character screen** laid over the graphics, in eight more chips that the first build leaves
  out. Their sockets and wires are on the board; the TEXT jumper tells software they are fitted.

**Why the chip's interrupt matters.** The chip is busy for about 30 ms during a scroll, and its command FIFO holds only
eight words. A kernel that waited would hold every program up. Instead, the kernel queues the command words in memory,
fills the chip's FIFO, and goes on; when the FIFO runs empty, the chip interrupts, and the kernel sends the next eight.
The console then behaves like a serial port's transmitter.

## 8. The keyboard and the mouse

An **ATmega328P** microcontroller reads both PS/2 sockets with firmware from the YACC1 design. It turns keyboard scan
codes into ASCII characters and VT100 escape sequences (an arrow key is `ESC [ A`, and so on), and passes mouse packets
on unchanged; keyboard and mouse bytes share one queue. It never touches the P32W's bus: it talks through two registers
and two flags.

![The PS/2 section. On the left the P32W, through the bus side, reading DF0C and writing DF08; on the right U51, the
ATmega328P at 16 MHz. Between them, above, U52, the data register, a 74HCT574 that holds the byte the ATmega leaves: the
ATmega loads it with its strobe LDDATA and the P32W reads it at DF0C; below it FULL, a flip-flop of U54, set by the
ATmega's load and cleared a clock after DF0C is read. Lower, U53, the command register, which holds a command for the
ATmega: the P32W writes DF08 into it and the ATmega reads it with its strobe -RDCMD; below it BUSY, the other flip-flop
of U54, set when the P32W writes a command and cleared when the ATmega reads it. A note: software reads DF0C only while
FULL is set, and writes DF08 only while BUSY is clear; both flags are in card status, DF08 bits 0 and 2, held by U54, a
74HCT74](images/video-card-ps2.svg)

- **A byte from the keyboard or the mouse.** The ATmega loads it into the **data register** and sets **FULL** (and SRC
  to say which device). The P32W reads `DF0C`, which gives the byte and clears FULL. The ATmega waits for FULL to clear
  before it loads the next.
- **A command to the ATmega** (keyboard lamps, mouse on or off, reset). The P32W writes it to `DF08`; the **command
  register** holds it, and **BUSY** is set. The ATmega reads the register the next time its program loop checks it, and
  that read clears BUSY.
- **The PS/2 strobes come from flip-flops, never straight from the address decoder.** Clearing FULL and loading the
  command register are done by registers in GAL VWT, one clock after the access was decoded. A strobe made straight from
  the address decoder could fire on an address that was only passing by on its way to settling, and lose a byte or take
  a false command.

**How long the ATmega takes** (estimates from its firmware, not measured): the next byte arrives (FULL is set again)
about 50 µs after a byte is read; BUSY clears about 30 µs after a command, longer if the command goes on to a device (3
ms for the keyboard's lamps, about half a second for a reset); and for about 2.1 seconds after a reset the ATmega does
not respond, while it starts and tests the keyboard and the mouse.

**BUSY after a reset.** Nothing resets BUSY: at power-on its flip-flop comes up set or clear by chance. The ATmega's
start-up code reads the command register once, which clears BUSY, and throws the byte away. So for about two seconds
after a reset BUSY may read set, and a command written in that time, even one written while BUSY reads clear, may be
thrown away by that start-up read.

**The rules for software** follow from the flags, whatever the ATmega's real speed turns out to be:

- read `DF0C` only while FULL is set, one byte at a time;
- write `DF08` only while BUSY is clear: a second command written over one the ATmega has not yet read replaces it;
- after a reset the first command may be lost, so send one that does not matter first;
- never let software sit in a loop waiting for the ATmega: BUSY can stay set for two seconds after a reset, and for ever
  with the socket empty.

## 9. Laid out for its timing

The memory side's smallest timing margins are fractions of a nanosecond, and a centimetre of board track costs about
0.07 ns. So the layout was checked with every track's length turned into a delay. In the first layout, one simulation
run in twenty failed: one of text method A's registers got its data 0.7 ns too late. The parts were in the wrong places,
and the chip faced away from its memories. The parts were re-placed to keep the critical connections short: the chip
**turned end for end** (its memory side toward the memories), the dot counter under the chip's clock pin, the oscillator
between the counter and the buffers it times. With the finished board's track lengths every run passes, with at least
half a nanosecond to spare.

**Five chips are turned end for end**: with the card standing, every other chip has pin 1 at its bottom end, nearest the
bus connectors, and these five have it at the top end: U15 the ACRTC, its two address latches U28 and U29, and two of
method A's registers, U46 and U47 (74ACT574s). Each says `PIN 1 >` on the silkscreen. Take care with these five when
fitting sockets and chips.

## 10. Interrupts

The card has **two devices**, each with its own level jumpers and its own vector:

| Device | Asks when | Status bit (`DFF4`) | Default level | Vector |
|---|---|---|---|---|
| 0, PS/2 | a byte is waiting (FULL), with the ATmega's interrupts on | 0 | 4 | window × 16 + 0 |
| 1, the chip | whatever the chip's own settings enable: its write FIFO empty or ready, a command finished, an error | 1 | 4 | window × 16 + 1 |

![Interrupts on the video card. Above, asking: device 0, PS/2 (orange), asks with FULL and the ATmega's interrupts on;
device 1, the chip (teal), with its IRQ pin, for the events software enabled. Each drives the D input of its own
74LS145, U55 and U56, low while asking; each 74LS145 has three level jumpers on its C, B and A inputs, JP6 PL2, JP5 PL1,
JP4 PL0 and JP9 CL2, JP8 CL1, JP7 CL0, drawn at level 4: C open, B and A fitted. Both outputs join on -IRQ4, the line
the jumpers choose; while a device is not asking its D is 1, code 12 at level 4, which pulls no output (at levels 0 and
1 the code is 8 or 9, outputs that are not connected). Below, the acknowledge cycle for level 4 in four steps: (1) U57,
the 74F138: -IACK low and A4-A2 = 4, line 4 of 8 goes low; (2) U58, GAL VINT: which device asks on that level, by its
jumpers; (3) U14, GAL VRD: the vector on HD0-HD7, window x 16 + device; (4) U10, lane 0's buffer: the vector on D0-D7,
-ACK from VDEC. Notes: the keyboard asking at the default jumpers gives the vector 5 x 16 + 0 = 0x50 (the chip 0x51),
and the CPU's CAUSE register becomes 0x8000_5004; if both ask on the same level the card answers for PS/2. At the bottom
the interrupt status register DFF4: bit 0 PS/2, bit 1 the chip; bits 2 to 31 read 0](images/video-card-interrupts.svg)

- **Asking.** A **74LS145** for each device (a decoder with open-collector outputs) pulls the line of its jumpered level
  while the device asks. When it does not, its D input is 1 and the code is 8 or more: codes 10 to 15 pull no output,
  and 8 and 9 (at levels 0 and 1) pull outputs that are not connected, so no line is pulled.
- **Who is it?** When the CPU accepts an interrupt on that level, the MMU/data card runs an **acknowledge cycle**
  (`-IACK` low, the level on A4 to A2). U57, a 74F138, decodes the level, GAL VINT finds which of the card's devices is
  asking on it, and GAL VRD puts the vector on lane 0: with window 5, `0x50` for the PS/2 section or `0x51` for the
  chip. If both ask on the same level, the card answers for device 0 first; the other is still asking when that is done.
- **One card to a level.** No other card may be jumpered to the same level; the card's own two devices may share one,
  as they do by default.

## 11. Worked examples

### 11.1 A key press reaches the console

At the default jumpers (window 5, both devices on level 4), with the kernel running and the chip's "write FIFO empty"
interrupt off while there is nothing to send:

![A key press in six steps, as a strip of boxes: (1) the key: the ATmega makes 0x61, 'a', loads the data register: FULL;
(2) the request: FULL set, U55 pulls -IRQ4 low; (3) acknowledge: -IACK, A4-A2 = 4, the card gives the vector 0x50; (4)
the read: the handler reads DF0C, 0x61, FULL clears and -IRQ4 is let go; (5) the echo: about 20 words, the cursor off,
AGCPY, the cursor back; (6) FIFO empty: words still wait, so the chip asks, vector 0x51, and eight more go. Below, on
the bus: step 3 is an acknowledge cycle of one clock, -IACK low, A4-A2 = 4, the card putting 0x50 on D0-D7 and pulling
-ACK; step 4 a byte read of 0xFFFF_DF0C, one clock, the byte 0x61 on D0-D7 and FULL clearing a clock later; step 5 DF00
= 0, a status read of DF00 and eight halfword writes of DF04, each a four-clock chip access, three clocks of it waits:
ten of them, 40 clocks, 13.3 µs at 3 MHz; step 6 DF00 = CCR and DF04 = the interrupt mask, the chip's "write FIFO empty"
interrupt on while words wait in the kernel, off again when none do](images/video-card-key-press.svg)

1. **The key.** The user presses `A`. The keyboard sends its scan code to the ATmega, which turns it into the ASCII byte
   `0x61` (lower-case a), loads it into the data register with SRC = 0 (the keyboard), and sets FULL.
2. **The request.** FULL, with the ATmega's interrupts on, makes device 0 ask: the D input of U55 goes low, so the
   74LS145 decodes CBA = 100 from its jumpers and pulls output 4, `-IRQ4`, low.
3. **The acknowledge cycle.** At the end of its current instruction the CPU accepts the interrupt on level 4, and the
   MMU/data card runs a cycle with `-IACK` low and A4 to A2 = 4. U57's line 4 goes low. GAL VINT: device 0 is asking and
   its jumpers say level 4. GAL VRD drives 5 × 16 + 0 = `0x50` onto HD0–HD7, the lane 0 buffer passes it to `D0`–`D7`,
   and the card pulls `-ACK`: one clock. The CPU's CAUSE register becomes `0x8000_5004`: bit 31 says "an interrupt",
   bits 15 to 8 hold the vector `0x50`, and the low bits the level, 4.
4. **The read.** The kernel's handler sees vector `0x50`: window 5, device 0, the PS/2 section. It reads `DF0C`, a byte
   (one bus clock): `0x61`. In the clock after that read, GAL VWT clears FULL; device 0 stops asking, U55's code
   becomes 12, which pulls no output, and `-IRQ4` is let go.
5. **The echo.** The console echoes the `a`. The kernel puts about 20 command words in its queue in memory: the cursor
   off (a move and an exclusive-OR fill, six words), a move to the cell (three), the `AGCPY` that copies the `a`'s
   shape into it (five), and the cursor back (six). Then it sends what the chip can take: it writes `DF00` = 0 (the
   chip's address register, pointed at its FIFO), reads the chip's status at `DF00`, and, the write FIFO being empty,
   writes eight words to `DF04`, a halfword at a time. Each of these ten accesses takes four clocks (section 5): 40
   clocks, 13.3 µs at 3 MHz. Words still wait, so it turns the chip's "write FIFO empty" interrupt on: it writes the
   number of the chip's command control register (CCR, which holds its interrupt enables) to `DF00`, and the new mask
   to `DF04`. It writes CCR only when the mask changes, and because the address register now points at CCR, the next
   batch begins again with `DF00` = 0.
6. **The chip's interrupt.** When the chip's FIFO is empty again, the chip (device 1) asks on level 4: the vector is
   `0x51`. The handler sends the next eight words the same way; when none are left it turns the interrupt off again.
   The chip works through the words and draws: the `a` appears in the cursor's cell, and the cursor moves on.

### 11.2 One command word to the chip, clock by clock

One of the echo's writes: the `AGCPY` command word itself, `0xED00` (the four words after it are the source's x and y
and the block's size), written to `DF04` at 3 MHz. The kernel's `DF00` = 0 at the start of the batch pointed the chip's
address register at its write FIFO, so `DF04` reaches the FIFO.

1. **Clock 1, 0 to 333 ns.** About 110 ns into the clock the MMU/data card has `0xFFFF_DF04` on the address lines, the
   byte enables BE0 and BE1 on (a halfword on lanes 0 and 1), the command word on `D0`–`D15` and `-MWR` low. The bus
   side decodes it (A31–A16 all ones, A15 one, A14–A12 the window, A11–A8 all ones, A7–A2 the
   register): this is the chip, at the right size. It
   pulls `-ACK` and `-WAIT` low. RS and R/W are still settling.
2. **The end of clock 1, 333 ns.** `-WAIT` is low, so the cycle goes on. GAL VWT takes A2 (1: `DF04`, the chip's RS = 1)
   and the direction (a write) into its two registers, which now hold until a clock after the cycle.
3. **The middle of clock 2, 500 ns.** `-CLK` rises: U9 sets CS low, and its twin opens the data buffers U10 and U11, so
   the command word now stands on HD0–HD15 at the chip's data pins. RS and R/W have been steady for 167 ns.
4. **Clock 3, 667 to 1000 ns.** Nothing changes: a wait. The chip, on its own 2CLK, sees CS low at one of its edges and
   begins taking the word.
5. **The start of clock 4, 1000 ns.** VWT lets `-WAIT` go high: this is the last clock.
6. **The middle of clock 4, 1167 ns.** `-CLK` rises again, and for a write U9 takes CS high: 667 ns after it fell, well
   over the 477 ns the chip asks. The chip takes the word into its write FIFO as CS rises. The data stays on the bus,
   through the buffers, for another half clock.
7. **The end of clock 4, 1333 ns.** `-WAIT` is high, so the cycle ends; the master lets go of the bus and `-ACK` rises.
   RUN falls at the same edge and closes the buffers. RS and R/W stay put for one more clock.

A read of `DF04` differs only in the direction: CS stays low to the end of clock 4, where RUN clears it; the chip drives
HD0–HD15 within 358 ns of CS falling (by about 860 ns), and the MMU/data card takes the data at 1333 ns: 475 ns after
the latest time the chip's data can arrive.

## 12. Setting the card up

The card has eleven jumpers. In a machine with one card of each kind, the default settings work as they are.

![The jumpers at their defaults, each pair of pins drawn with its cap when fitted. Fitted reads 0, open reads 1. Drawn
with bit 2 on the left, as a binary number is written (on the board JP1 is nearest the bus). The window, JP3 WIN2, JP2
WIN1, JP1 WIN0: open, fitted, open: 101, window 5. PS/2's level, JP6 PL2, JP5 PL1, JP4 PL0: open, fitted, fitted: 100,
level 4. The chip's level, JP9 CL2, JP8 CL1, JP7 CL0: the same, level 4. TEXT, JP10: open, method A not fitted. The RAM
size, JP11, three pins: the cap on 1-2, 128K RAMs (2-3 for 512K). The caption says JP1-JP10 are in a row low on the
right-hand edge as the card stands, JP1 nearest the bus, and JP11 at the front edge. A note: no other card may use the
same window, or the same level; the card's own two devices may share one level](images/video-card-jumpers.svg)

| Jumpers | What they set | Default | Reads |
|---|---|---|---|
| JP1–JP3 (WIN0–WIN2) | the window: the registers at `0xFFFF_8F00` + window × `0x1000` | window 5: JP2 fitted, JP1 and JP3 open | `0xFFFF_DF00` |
| JP4–JP6 (PL0–PL2) | the PS/2 section's interrupt level | level 4: JP4, JP5 fitted, JP6 open | vector window × 16 + 0 |
| JP7–JP9 (CL0–CL2) | the chip's interrupt level | level 4: JP7, JP8 fitted, JP9 open | vector window × 16 + 1 |
| JP10 (TEXT) | whether text method A's eight chips are fitted | open: not fitted | card status bit 3 = 0 |
| JP11 (RAM) | the RAMs' size: pin 30 is a second chip enable on a 128K part, an address line on a 512K one | 1-2: 128K | |

1. **Program the parts** that hold a program, once, before they go in their sockets, with a TL866II+ or T48 programmer
   and `minipro` (the commands are in `hardware/gal/README.md`): the five GALs (VSEL, VDEC, VWT, VRD, VINT) from their
   fuse files, each into the socket that has its name printed beside it; and the font EPROM, U34, a 27C256, from the
   font image. The ATmega's firmware is loaded in place later (step 7), over its serial header, and for that the ATmega
   must already hold the Optiboot bootloader. The card has no header for an ISP programmer, so a blank ATmega328P must
   get its bootloader before it goes in its socket: buy one sold with it, or load it in another board; the P32W's files
   do not cover how (section 14).
2. **Fit the chips**, taking care with the five turned end for end (section 9): U15, U28, U29, U46, U47, each marked
   `PIN 1 >`. Leave text method A's eight sockets, U43 to U50, empty, and JP10 open.
3. **Check the jumpers** against the table. Change the window only if another card already uses window 5, and a level
   only if another card is jumpered to level 4; the defaults are what P32W Unix expects, so if you change one, change
   the kernel's setting to match and rebuild it (section 13 says where).
4. **Switch the machine off**, and put the card in any free slot from 3 to 9, its front edge (with the sockets) at the
   top.
5. **Plug in** a VGA monitor at VGA, a PS/2 keyboard at KEYBOARD and, if wanted, a PS/2 mouse at MOUSE.
6. **Switch on.** The POWER lamp lights. The card is powered by the machine.
7. **Load the ATmega's firmware**, once, with the machine on: it is the YACC1 design's PS/2 firmware, loaded through the
   six-pin programming header J7 at the front edge with a USB-to-serial (FTDI) cable and the bootloader. J7's power pin
   is not connected, so the cable never powers the card. The header's DTR pin resets the ATmega, as the Arduino tools
   expect.
8. **Check the card.** After a reset the ATmega needs about 2.1 s to start and to test the keyboard and the mouse. In
   the boot monitor, which runs on the I/O card's serial console (UART 0), `d FFFFDFF4 4` reads the interrupt status
   word: it reads 0, or 1 (bit 0 set) if the keyboard is already asking. A bus error there means the card is not
   answering at window 5: check the window jumpers and the slot.
9. **Boot P32W Unix**: with the card fitted, its console (`/dev/tty4`) is the monitor and the keyboard; the kernel's
   own messages go to both the screen and the serial console.

## 13. How it was checked, and where its files are

The card has not been built. Details of every check are in [the design note](video-card-acrtc.md), sections 4.7 to 4.9.

- **The files.** The netlist is `generators/card_video.py`; the five GALs' fuse files are in `hardware/gal/video/`;
  the board is in `hardware/video-card/kicad/`. The YACC1 design's netlist, which the kept part is checked against, is
  copied in `hardware/video-card/yacc1-v3/`. `python3 generators/gen_font.py --acrtc` writes the font image
  `video/font-acrtc.bin`. The emulators' model of the card is `emulator/p32acrtc.h`. The kernel's setting for the window
  is `VIDREG`, and for the level `IRQ_PS2`, both in `kernel/p32.h`.
- **The kept part against the YACC1 design**: the netlist's 35 kept chips proved equal to the YACC1 design's, part for
  part, pin for pin and net for net, except for the 11 pins, each listed with its reason, where it joins the bus side
  (section 2).
- **The memory side and dot path**: the YACC1 design's own simulation, unchanged, run on the P32W netlist's copy at its
  eight timing corners (every part fast or slow): all pass. With the routed board's track lengths as delays
  (`generators/sim_video_timing.py`), all pass, the smallest margin half a nanosecond.
- **The bus side against the chip's timing**: a write and a read of the chip simulated at every 4 ns of the chip's clock
  against the bus clock, at 3 and 4 MHz, with the parts slow and fast: 480 runs, all pass.
- **The bus side as wired**, at gate level (`generators/sim_video.py`): every register, 12 bus errors, the PS/2
  handshake, both interrupts and their vectors, the jumpers; 22 planted wiring faults, each caught.
- **The card in a machine**, at gate level with the CPU, MMU/data, memory and I/O cards: a test program runs with the
  same trace and the same cycles as the emulator, at 3 and 4 MHz.
- All of these run in `make test`. Every GAL's equations were checked against their specification for every input, and
  the fuse files through their fuse maps.
- **Decisions**: the card on the ACRTC, from the YACC1 design, D103; its six choices (the four-clock access, text method
  A's sockets, DTACK unused) D104; the software D105; the netlist and the picture kept off the bus D106; the simulation
  and timing D107; the layout and its track-length timing D108; the ATmega's timing D109; the order held until the
  labels are upright, D150; the window and levels D52; the vectors D57.

## 14. What is not yet confirmed

- **Not built, not ordered.** It will not be ordered until its printed labels are turned to read upright with the card
  standing (D150), and it must pass the pre-order check after that.
- **Bench test of the chip** (on a breadboard, before ordering if possible): that it works on a 16-bit bus as its
  manual says, and its DTACK against the manual's 428 ns. If it needs longer, the wait can follow DTACK with a new
  fuse file for GAL VWT, not a new board.
- **The chip's real delays** where its manual gives none, and its supply current (the manual's table says "to be
  determined").
- **The ATmega firmware's real times**: how long FULL is clear after a read, BUSY after a command, the two seconds from
  a reset. The tests wait for the flags, so different figures do not break them.
- **The data buffers going off as a read ends**: up to about 115 ns into the next cycle at worst case, as on the I/O
  card. The timing checks look at set-up times, not at this.
- **The footprints** against the parts in hand: the HD63484's 64 pins in rows 0.9 inch (22.86 mm) apart, the DE-15 and
  the mini-DIN sockets.
- **The parts in DIP and in stock**: the AS6C1008 RAMs, the AT27C256R-70, the 74F163A, 74F299, 74F74, 74F21 and the
  74ACT types. Any substitute part must be put through the timing check again.
- **The five GALs' fuse files against GALasm**, as the other cards' were; they are checked through the fuse map.
- **The supply currents** of the card's new parts (the RAMs, the EPROMs, the 74F parts, the ATmega), which the power
  budget gives as estimates, against their datasheets.
- **If the board is re-routed**, the track-length timing check must be run again: it is of this one board file.
- **The ATmega's bootloader.** The card has no ISP header, and the P32W's files do not say how a blank ATmega328P gets
  the Optiboot bootloader that section 12 needs: one sold with it, or one loaded in another board.
- **Text method A** has no character image yet; its sockets stay empty.
