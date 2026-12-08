# Disk card: how it works

The disk card connects the P32W to its storage. It has four **ports**: two for CompactFlash cards (the first one is the
disk the machine starts from) and two IDE channels for ordinary hard drives, two drives on each. The CPU works the
drives itself, one register at a time. The card also has a **DMA engine** that can copy whole sectors between a drive
and memory on its own while the CPU gets on with something else.

This page explains the card with pictures, for a reader who knows 74-series logic but has never seen the P32W. For a
description of every signal, see [the disk card: theory of operation](disk-card-theory.md). For a one-page summary of
the card, its parts and jumpers, see [the disk card](disk-card.md). How a program uses the registers is in the
[programmer's guide](programmers-guide.md), section 6.4; its table of the interrupt status word is out of date (it has
no bit 4, the DMA engine's), so where the two differ, this page and the theory page are right.

**Where the card stands today.** The card is designed, its board is laid out and routed, and its design has been
checked in simulation together with the CPU, MMU/data, memory and I/O cards, but it has not been ordered or built.
Nothing on this page has been measured on a real card: every timing figure on it is worked out from the parts'
datasheets and the ATA standard. What is still open is listed at the end, in "What is not yet confirmed".

![The disk card as it stands in the machine, its three connectors along the bottom: J1 and J2 carry the bus, J3 only
power. Each part is tinted by its area; the colours are explained in the table in section 3, and the legend under the
picture repeats them. Mostly violet at the left (the bus and decode), brown beside it (the card bus), teal along the
top (the ports, their connectors and lamps), orange over most of the middle and right (the DMA engine), grey for the
interrupts and yellow for the jumpers up the right-hand edge. A few parts carry a label. The board's silkscreen text
still reads sideways in this render](images/disk-card-render-tinted.png)

## 1. Where the card sits in the machine

The P32W is a 32-bit computer built from ordinary logic chips on large cards (9U, that is 366.7 mm tall, and 340 mm
deep: the size used in industrial card racks). The cards plug into a **backplane**: a board that lies flat in the frame
and carries the same set of wires, **the bus**, to every card. The backplane is explained on
[its own page](backplane-how-it-works.md).

![The ten slots of the backplane with the cards standing in them: debug (slot 0), CPU (1), MMU/data (2), memory (3 and
4), I/O (5), disk (6, outlined heavily), video (7), and two free slots. Below them the bus as three coloured lines,
address, data and control, and under them a black line, J3, the local link, which joins slots 0, 1 and 2 only (the
disk card does not use it). The MMU/data card drives the address and carries data and control both ways; the memory
card in slot 3 receives the address and carries data and control both ways; the disk card carries all three both ways,
because it can also run cycles of its own; the CPU card drives the clock and reset (an arrow out) and receives the
interrupt line -IRQ1 (an arrow in)](images/disk-card-in-the-machine.svg)

- **The CPU card** (slot 1, [its page](cpu-card-how-it-works.md)) runs the program. It listens to the eight interrupt
  lines; the disk card uses one of them, `-IRQ1` at the default jumpers.
- **The MMU/data card** (slot 2, [its page](mmu-card-how-it-works.md)) runs every bus cycle the CPU needs: when the
  program reads or writes one of this card's registers, the MMU/data card puts the address on the bus and pulls a
  **strobe** (a short pulse on a control line that tells the other side when to act). It also holds the **arbiter**,
  which decides which card may use the bus when a card other than the CPU wants it.
- **The disk card** (any of slots 3 to 9; slot 6 in the picture) is usually a **slave**: a card that only answers the
  cycles addressed to it, here to its registers. While its DMA engine copies, it is also a **master**, a card that runs
  bus cycles: it asks the arbiter for the bus and then runs its own cycles to a memory card, driving the address and
  strobes itself.
- **The memory cards** ([their page](mem-card-how-it-works.md)) answer the engine's cycles just as they answer the
  CPU's.

The slot does not matter: jumpers on the card set its addresses and its interrupt level.

**The connectors.** Each card has three 96-pin connectors (DIN 41612) along its bottom edge. J1 carries the bus cycle:
the address, the data, the byte enables, the strobes and the answer lines `-ACK` and `-WAIT`. J2 carries the clock,
reset, the interrupt lines, and this slot's own bus request and grant lines, `-BREQ` and `-BGNT`. J3 brings only power
in slots 3 to 9. The drives connect at the opposite edge, the **front edge**, at the top of the card as it stands.

**The clock.** The card runs on the bus clock `CLK`, made by the CPU card: one period per bus cycle, 333 ns at the
normal 3 MHz, high for the first half. The card has no clock of its own. (A jumper on the CPU card can run the
machine at 4 MHz, 250 ns a clock. On the drives' side the card would work the same way, because a clock would still be
longer than the drives need; but the card's bus side, like the rest of the machine, has been timed only at 3 MHz, and
even that is being checked again: see "What is not yet confirmed".)

**Words this page uses.**

- **The chips.** Most are 74-series logic. The letters after "74" name a family: HCT is the usual one here; F is a
  faster family, used where a long chain of chips must settle within one clock; LS is an older family, used here for one
  chip, the 74LS145, because it has open-collector outputs. A **GAL** is a small programmable logic chip (here the
  ATF22V10C): some gates and a few flip-flops, whose logic is written as equations in the netlist (the list of every
  part and connection).
- A **register** is a group of flip-flops that holds a value; a device's registers are the values a program reads and
  writes to control it. The 74HCT574 is a register chip that takes in its inputs on a clock edge and holds them.
  (Such chips are often called latches, but a **latch**, strictly, is a chip whose outputs follow its inputs while it
  is enabled, such as the 74HCT573; this card has none.)
- A **buffer** passes signals one way and can be switched off (its outputs then let go of the wires); a
  **transceiver** (the 74HCT245) is a buffer that can point either way. A **counter** (the 74F163) is a register that
  adds 1 on a clock edge when told to.
- A drive's strobes are `-DIOR` ("put your data out now") and `-DIOW` ("take the data now").
- **Open-collector**: an output that can only pull its line low. A resistor (a **pull-up**) holds the line high when no
  output pulls it, so several cards can share one line. A **pull-down** resistor holds a line low in the same way.
- **Memory-mapped**: the card's registers sit at addresses, like memory. A program reads a register with a load
  instruction and writes it with a store. A register is a **byte** (8 bits), a **halfword** (16 bits) or a **word**
  (32 bits).
- A **bus cycle** is one read or write on the bus. It normally takes one clock. A **wait state** is an extra clock that
  a slow card adds by pulling `-WAIT` low.
- A **byte lane** is one of the four 8-bit parts of the 32-bit data bus: lane 0 is `D0`–`D7`, up to lane 3, `D24`–`D31`.
  The **byte enables** `BE0`–`BE3` say which lanes a cycle uses: one for a byte, lanes 0 and 1 for a halfword, all four
  for a word.
- **ATA** (also called IDE) is the interface of ordinary hard drives; CompactFlash cards speak it too. A drive is worked
  through a small set of registers of its own, the **task file**: the sector's number, how many sectors, a command, the
  drive's status, and a 16-bit **data register** through which a sector's 512 bytes pass, two bytes at a time. A drive's
  **sector number** here is its **LBA** (logical block address): sectors numbered 0, 1, 2, ... from the start of the
  drive.
- An IDE cable can carry two drives, the **master** and the **slave**; a bit in the task file says which one a command
  is for.
- **PIO** (programmed I/O): the CPU moves each piece of data itself, reading or writing the data register. **DMA**
  (direct memory access): a circuit other than the CPU moves the data between the device and memory.
- A card other than the CPU and MMU/data cards that wants to become a bus master asks the arbiter with its slot's
  **bus request** line and waits for its **bus grant** line.
- An **interrupt** is a device asking the CPU to stop and deal with it. The **level** is which of the eight interrupt
  lines it uses. Level 0 has the highest priority: when several levels ask at once, the lowest number is served first.
  The **vector** is a number the card gives the CPU to say which device asked.
- A **bus error** is what the CPU gets when no card answers a cycle: the program is stopped at the instruction that
  caused it.

**Conventions.**

- A signal whose name starts with a dash, such as `-ACK`, is **active-low**: it does its job at 0 V. Inside the card a
  name ending in `N`, such as `ANYN`, means the same.
- Numbers in hexadecimal are written `0xFFFF_EF00`; the underscore only groups the digits. For this card's own
  registers the page often gives just the last four digits: `EF00` means `0xFFFF_EF00`, at the default jumpers.
- A **jumper** is a small removable link on two pins: **fitted** (on) or **open** (off). On this card **fitted reads 0
  and open reads 1** (section 7).
- `A2`–`A31` are the bus's address lines. The bus has no `A0` or `A1`: the byte enables say which bytes of the word
  are meant.
- A drive's own lines keep their ATA names: `DD0`–`DD15` its data, `DA2`–`DA0` its register number, `-CS0` and `-CS1`
  its two chip selects. The card's own 16-bit data bus inside is `CD0`–`CD15`.

## 2. The card's registers

The card has a **4 KiB window** of addresses near the top of the address space, chosen by jumpers; its registers are
the window's top 256 bytes. At the default jumpers it is window 6, and the registers are `0xFFFF_EF00` to
`0xFFFF_EFFF`.

![The top 256 bytes of window 6 as a grid: a row per 32-bit word, a column per byte lane, lane 3 on the left and lane 0
on the right. The first four rows are port 0's sixteen registers, teal: EF00 holds, from lane 0, the data register's
low byte, the error / features register, the sector count and LBA 7-0; EF04 holds LBA 15-8, LBA 23-16, the drive /
head register and the status / command register; EF08 and EF0C are the control block, of which only EF0E, the
alternate status / device control, is one ATA uses; the other seven are drawn dashed, "not used by ATA". A dashed
outline round lanes 0 and 1 of EF00 marks the 16-bit data register. Below, one bar each for ports 0 to 3 at EF00, EF10,
EF20 and EF30, "16 bytes, as above". Then the three DMA registers, orange, a word each: DMAADR at EF40, DMACNT at EF44,
DMACTL at EF48. A grey band: EF4C to EFEF, nothing answers. Then grey: EFF0 holds the ID (2) in lane 0 and the
revision (1) in lane 1; EFF4 is the interrupt status word](images/disk-card-register-map.svg)

| Address | What | Size |
|---|---|---|
| `EF00`–`EF0F` | port 0's registers: the boot CompactFlash card | the data register: a halfword (or a byte); all others: a byte only |
| `EF10`–`EF1F` | port 1's: the second CompactFlash card | as port 0 |
| `EF20`–`EF2F` | port 2's: IDE channel A | as port 0 |
| `EF30`–`EF3F` | port 3's: IDE channel B | as port 0 |
| `EF40`, `EF44`, `EF48` | the DMA engine: DMAADR, DMACNT, DMACTL (section 9) | a word |
| `EFF0`, `EFF1` | the card's ID (2) and revision (1) | a byte |
| `EFF4` | the interrupt status: a bit per source that is asking (section 8) | a word |

**Inside a port's sixteen addresses** are the drive's own registers; the card passes each access straight to the drive.
The first eight (`+0` to `+7`) are the task file: the data register at `+0`, then the error register (read) or
features (write), the sector count, the three bytes of the LBA, the drive / head register (whose bit 4 picks master or
slave), and the status (read) or command (write) at `+7`. The second eight (`+8` to `+15`) are the **control block**,
of which ATA uses only `+14`: the **alternate status** (the status, read without acknowledging an interrupt) and the
**device control** (write: a software reset, and a bit that turns the drive's interrupt off). Offset bit 3 picks the
drive's `-CS0` (the task file) or `-CS1` (the control block); offset bits 2 to 0 become `DA2`–`DA0`.

**The data register and the byte beside it.** The data register at `+0` is 16 bits wide, so a halfword at `+0` covers
`+0` and `+1` together, lanes 0 and 1. A byte at `+1` is not part of it: it is the error register (read) or features
(write), a separate register in the drive. The card tells the two apart by the size of the access. A byte read at `+0`
does reach the data register, but ATA moves its data 16 bits per strobe: the drive hands over two bytes and steps on,
and the card passes only the low one, so the high byte is lost. Sector data is therefore always read and written as
halfwords.

**A wrong access is a bus error.** Any other address in the window, or the right address at the wrong size (a word at
a port, a byte at a DMA register), gets no answer, and the CPU gets a bus error. A write to the ID, the revision or the
status word is answered and does nothing. Below the registers, the window's lower 3.75 KiB is not used: nothing
answers there.

**Where the other cards sit.** Each device card has a window and a level of its own, set by its jumpers. At the
defaults:

| Card | Window | Its registers | Interrupt level |
|---|---|---|---|
| video | 5 | `0xFFFF_DF00` | 4 |
| disk (this card) | 6 | `0xFFFF_EF00` | 1 |
| I/O | 7 | `0xFFFF_FF00` | one per device: the timer 0, the serial ports 2 and 3, the clock 5, USB 6, the network 7 |

## 3. The card at a glance

The picture at the top of the page shows the board with every part tinted in its area's colour. The pictures that show
the card's areas (the block diagram, the DMA engine, the interrupts, the registers) use the same colours.

<table>
<thead><tr><th>Colour</th><th>Area</th><th>Parts</th><th>What it does</th></tr></thead>
<tbody>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ede9fe;border:3px solid #6d28d9;border-radius:3px"></span></td>
<td><b>The bus and decode</b></td><td>U1, U2 74HCT541; U3, U4 74HCT688; U5–U9 GALs DKSEL, DKBE, DKDEC, DKSEQ, DKSTB; U10 74HC05</td>
<td>Decides whether a cycle is for this card and which register it means; steps a port access through its three clocks; pulls -ACK to answer.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#eedfd0;border:3px solid #78350f;border-radius:3px"></span></td>
<td><b>The card bus</b></td><td>U11–U15 5 × 74HCT245 (the lanes); U16–U18 3 × 74HCT541 (zeros); U19, U20 2 × 74HCT574 (the read register)</td>
<td>The card's own 16-bit data bus, CD0–CD15, joined to the right byte lanes; holds a drive's data until the cycle ends.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ccfbf1;border:3px solid #0f766e;border-radius:3px"></span></td>
<td><b>The ports</b></td><td>U21, U22 GALs DKPORT0, DKPORT1; U23 74HCT153; for each port two 74HCT245 and a 74HCT541 (U24–U35); J4, J5 right-angle 40-pin headers; J6, J7 boxed IDE headers; D1–D4 the DISK lamps; RN1–RN8 the data lines' 10k pull-downs; for each port a 1k pull-up on IORDY, a 10k pull-down on INTRQ, a 5.6k pull-down on DMARQ and a 470 Ω resistor for its lamp</td>
<td>Four copies of one circuit, each driving one drive connector, with its activity lamp.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#f3f4f6;border:3px solid #4b5563;border-radius:3px"></span></td>
<td><b>Interrupts</b></td><td>U36, U37 GALs DKIRQ, DKVEC; U38 74LS145; U39 74HCT85</td>
<td>One interrupt level for the whole card; the vector says which of five sources asked; the ID, revision and status.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ffedd5;border:3px solid #c2410c;border-radius:3px"></span></td>
<td><b>The DMA engine</b></td><td>U40–U45 GALs DKDMA, DKDCTL, DKENG, DKEOUT, DKPSEL, DKMWD; U46–U53 8 × 74F163 (the address); U65–U68 4 × 74F163 (the count); U72–U79 8 × 74HCT574 (the word buffers); 11 × 74HCT541 and 4 × 74HCT540 (U54–U64, U69–U71, U80: the bus drivers and the read-back)</td>
<td>Copies sectors between a drive and memory by itself, as a bus master.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fef08a;border:3px solid #a16207;border-radius:3px"></span></td>
<td><b>Jumpers and POWER</b></td><td>JP1–JP6; RN9 the jumpers' 10k pull-ups; D5 the POWER lamp and its resistor</td>
<td>The window and the interrupt level; a lamp that shows the card has +5 V.</td></tr>
</tbody>
</table>

In all: **80 numbered chips** (U1 to U80), 15 of them GALs; 41 of the chips, 6 of them GALs, are the DMA engine.
Counting the resistors, capacitors, jumpers, lamps and connectors, the card has 205 parts.

**How it is laid out.** With the card standing, the bus connectors are at the bottom. Along the front edge at the top
are the four drive connectors and the five lamps (DISK 0 to DISK 3, and POWER). The six jumpers are in a row up the
right-hand edge, JP1 nearest the bus.

## 4. Inside the card: following a cycle

![The block diagram, drawn as the card stands. The bus along the bottom as three coloured lines: the address and byte
enables (blue), the data D0-D31 (green), the strobes and the other control lines (red). Across the middle, the card bus
CD0-CD15, a thick green line. At the top, the front edge with the drive connectors; under it the four ports, teal,
each joined to its connector by its cable's lines (DD0-DD15, DA2-0, -CS0, -CS1, -DIOR, -DIOW) and to the card bus by
green two-way arrows; port control (U21-U23) steers them, a red line from it to each port's chip selects and strobes.
Bottom left, the decode and the sequencer (violet), which take the address, byte enables and strobes from the bus and
give back -ACK and -WAIT; a red line from them to port control carries the port's number, its register and the step S,
another to the lane transceivers says which lanes, and a third takes -IACK and A4-A2 up to the interrupts. Between the
card bus and the bus: the read register, and the lane transceivers (brown) with a two-way arrow to the bus; beside them
the 74HCT541s that put zeros on the upper lanes, U16 on D8-D15 and U17, U18 on D16-D31. At the left the interrupts
(grey), which put the ID, status or vector on the card bus and pull one -IRQ line. At the right the DMA engine
(orange): halfwords to and from the card bus; a red line to the sequencer, the engine's port step (EACC), and one to
port control, which port (DKPSEL); and its own lines to the bus: the address as a master (blue), words and its
registers (green), -BREQ out, -BGNT in, -MRD and -MWR (red)](images/disk-card-block-diagram.svg)

A register access from the CPU passes through the card like this.

**Is it for this card? (GAL DKSEL).** Two 74HCT541 buffers take some of the bus's lines onto the card, so that each of
those bus lines sees only one chip input on this card. Two 74HCT688 comparators check that address bits 31 to 16 are all
ones. DKSEL then checks that bit 15 is 1, bits 14 to 12 equal the three window jumpers, and bits 11 to 8 are all ones:
the top 256 bytes of the window.

**How wide? (GAL DKBE).** It reads the byte enables to tell a byte (exactly one lane; it notes which), a halfword
(lanes 0 and 1) or a word (all four).

**Which register? (GAL DKDEC, and DKDMA for the engine's three).** A port register (a byte anywhere in the first 64
addresses, or a halfword at a port's `+0`, the data register), the ID or revision byte, the status word, or a DMA
register. The wrong size selects nothing, so nothing answers.

**The card bus, CD0–CD15.** A drive's data is 16 bits wide, so the card has a 16-bit bus of its own between the
backplane and the ports. Five 74HCT245 transceivers join it to the backplane's lanes: for the data register, lane 0 to
CD0–7 and lane 1 to CD8–15; for a byte register, its own lane to CD0–7. (Five, not four: lane 1 has one for a halfword,
onto CD8–15, and one for a byte, onto CD0–7.) Each port's two 74HCT245s join CD0–15 to its cable's DD0–15, switched on
only during that port's access. For a word read of a register narrower than a word,
74HCT541s put zeros on the lanes above it, so the word's unused bits read 0: U16 on lane 1 (D8–D15) for the status word
and DMACTL, which are 8 bits wide; U17 and U18 on lanes 2 and 3 (D16–D31) for those two and for DMACNT, which is 16 bits
wide and fills lanes 0 and 1 itself.

**Answering (GAL DKSTB).** DKSTB sets its own `ACK` output high, and a 74HC05 open-collector inverter turns that into
the shared `-ACK` line pulled low. DKSTB
also turns the right lane transceivers on, pointing toward the bus for a read and toward the card for a write.

## 5. A port access takes three clocks

*Changed 2026-12-08 (D161): a **CPU read** of a port now takes four clocks: the read register goes onto CD in a
fourth clock, a whole clock after it took the drive's data. A write and the DMA engine's accesses keep the three
clocks described here.*

**An ordinary bus cycle first.** On the P32W a bus cycle normally takes one clock. The MMU/data card puts the address
and byte enables on the bus and pulls `-MRD` (a read) or `-MWR` (a write); the card that recognises the address pulls
`-ACK` to say "this is mine". At the end of the clock the MMU/data card looks at `-WAIT`. If `-WAIT` is high, the cycle
ends there: for a read it takes the data from the bus at that edge. If the answering card holds `-WAIT` low, the cycle
is stretched by one more clock, with everything left as it is, and the MMU/data card looks again at the end of that
clock. The [backplane page](backplane-how-it-works.md) shows a cycle in full.

A drive is slow by the P32W's standards. ATA's slowest timing (**PIO mode 0**), which every drive and CompactFlash card
supports, wants the register's address steady 70 ns before the strobe starts, the strobe held 165 ns, and written data
kept 30 ns after the strobe ends. One clock is 333 ns, so the card simply gives each of these a whole clock: **every
port access takes three clocks: two wait states.** GAL DKSEQ steps through them, keeping its place in a two-bit number,
the state S.

![The timing of a read of port 2's data register over three clocks, in six half clocks of 167 ns: 0 to 1000 ns. Above
the rows, clock 1 is S = 0, the address; clock 2 is S = 1, the strobe; clock 3 is S = 2, the recovery. Rows: CLK; the
address and byte enables, valid about 110 ns into clock 1; -MRD, low from then to the end; -ACK and -WAIT, low after the
decode; -WAIT goes high at the start of clock 3; the port's DA2-0 and -CS0, valid after the decode, register 0 on port
2's cable; -DIOR, low for the whole of clock 2, 333 ns; DD0-15, the drive's two bytes, valid partway through clock 2
until just after -DIOR rises; CD0-15, from the drive, then from the read register, until the end; D0-D15, lanes 0 and 1,
CD passed through: changing until CD is valid, then valid to the end. A dashed mark where -DIOR rises: the read register
takes CD. Under the picture a time scale and a key: a band is a value on the lines, a shaded band is changing and not
yet valid, a dashed line is nobody driving the lines, a single line is high or low](images/disk-card-port-timing.svg)

| State | Clock | On the port's cable | On the bus |
|---|---|---|---|
| S = 0 | 1: address | the register's number (`DA2`–`DA0`) and chip select (`-CS0` or `-CS1`) come out | `-ACK` low; `-WAIT` low |
| S = 1 | 2: strobe | `-DIOR` (read) or `-DIOW` (write) low for the whole clock, 333 ns; held for another clock while the drive holds IORDY low | `-WAIT` low |
| S = 2 | 3: recovery | the strobe is off; a write's data is still on the cable | `-WAIT` released: the cycle ends with this clock |

The MMU/data card looks at `-WAIT` at the end of every clock: if it is low, the cycle is stretched by another clock; if
it is high, the cycle ends. So it takes a read's data at the end of clock 3. Three details make this work:

- **The read register.** A drive may take its data off the cable soon after `-DIOR` ends, but the MMU/data card takes
  the data only at the end of clock 3. So two 74HCT574s take CD0–15 as `-DIOR` rises at the end of clock 2, and drive
  that value back onto CD during clock 3, while the port's transceivers are off. The drive can let go; the register
  holds the value for the CPU. The register's clock comes straight from DKSEQ, while the signals that turn the port's
  transceivers off and take the drive's own `-DIOR` high each pass one or two more chips first; so the data on CD should
  still be there just after the register's clock edge. That is by the order of the chips, not by a worked figure (the
  datasheets give no shortest delays), and it has not been tested: see "What is not yet confirmed".
- **IORDY.** A drive that needs longer holds its IORDY line low. A 74HCT153 picks the addressed port's IORDY, and DKSEQ
  stays in S = 1 for another clock while it is low. (A 1k pull-up holds IORDY high on a port with no drive.)
- **A write's data.** For a write, the port's transceivers point toward the drive and stay on for all three clocks, so
  the data is on DD0–15 a clock before `-DIOW` falls and a clock after it rises: far more than the 70 ns and 30 ns
  mode 0 asks for.

## 6. The ports

| Port | Connector (at the front edge) | What plugs in | In P32W Unix |
|---|---|---|---|
| 0 | J4, a right-angle 40-pin header | a CompactFlash-to-IDE adapter, its card slot facing out: **the boot disk** | `/dev/disk` |
| 1 | J5, the same | a second CompactFlash card on an adapter | `/dev/disk1` |
| 2 | J6, a boxed 40-pin IDE header | IDE channel A, by ribbon cable: a master and a slave drive | `/dev/hda`, `/dev/hdb` |
| 3 | J7, the same | IDE channel B | `/dev/hdc`, `/dev/hdd` |

The four ports are one circuit, four times. Each has two 74HCT245s between CD0–15 and its cable's DD0–15, and a
74HCT541 that drives its cable's register number, chip selects, strobes and `-RESET` (the bus's reset, so the drives
are reset with the machine). GALs DKPORT0 and DKPORT1 (two ports each) give each port its own chip selects and strobes,
so only the addressed port sees anything happen.

- **An empty port reads 0.** 10k pull-downs on each port's DD0–15 make a port with nothing on it read `00` from every
  register: the disk driver (the part of P32W Unix that works the drives) sees "not ready" in the status and moves on.
  INTRQ is pulled down too, so an empty port never asks for an interrupt.
- **The lamps.** Each port has an activity lamp at the front edge, labelled DISK 0 to DISK 3, lit while a drive on it
  is busy (the drive pulls its `-DASP` line).
- **No power on the cable.** The 40-pin headers carry only signals and ground; pin 20 is not connected. A CompactFlash
  adapter and each hard drive need their own power lead.
- **Master and slave.** The card ties each cable's CSEL line to ground. A drive set to "cable select" therefore always
  becomes the master; two such drives on one cable would clash, so set one to master and one to slave with the drives'
  own jumpers.

## 7. The jumpers

![The six jumpers at their defaults, in two yellow groups, each drawn with bit 2 on the left as a number is written.
The window: JP3 (WIN2) and JP2 (WIN1) open, reading 1, and JP1 (WIN0) fitted, reading 0: 110, window 6. The interrupt
level: JP6 (L2) and JP5 (L1) fitted, reading 0, and JP4 (L0) open, reading 1: 001, level 1. No other card may use this
card's level. A key: a black block is a fitted jumper, two yellow pins an open
one](images/disk-card-jumpers.svg)

Each jumper connects its line to ground; when it is open, a 10k resistor network (RN9) pulls the line up. So **fitted
reads 0 and open reads 1.** On the card the six run up the right-hand edge as it stands, JP1 nearest the bus, each
labelled with its name.

| Jumpers | What they set | Default |
|---|---|---|
| JP3, JP2, JP1 (WIN2, WIN1, WIN0) | the window, 0 to 7: the registers at `0xFFFF_8F00` + window × `0x1000`; also the vector's high digit | 6: WIN0 fitted, the others open |
| JP6, JP5, JP4 (L2, L1, L0) | the interrupt level of the whole card | 1: L0 open, the others fitted |

How to set the card up and plug it in is in section 11.

## 8. Interrupts

The card has **five sources**: the four ports (each drive's INTRQ line, raised when it has finished a command or has
data ready) and the DMA engine (when a transfer is done or has failed). All five share the card's **one interrupt
level**.

![Interrupts in three parts. At the top, asking: the five sources, port 0 to port 3 (teal, INTRQ0 to INTRQ3) and the
engine (orange, DMAIRQ), into U36, GAL DKIRQ, "anyone asking?"; its output ANYN goes to input D of U38, a 74LS145, a
4-to-10 decoder with open-collector outputs; jumpers JP6 (L2), JP5 (L1) and JP4 (L0) drive its inputs C, B and A, at the
default L2 and L1 fitted and L0 open. Outputs 0 to 7 are -IRQ0 to -IRQ7, -IRQ1 drawn heavier; outputs 8 and 9 are not
connected. Beside it: asking, D = 0 and the code CBA = 1 pulls -IRQ1 low; nobody asking, D = 1 and the code is 9, wired
to nothing. In the middle, the acknowledge cycle for level 1 as four numbered boxes: (1) U39, a 74HCT85, compares -IACK
low and A4-A2 = 1 with the jumpers: they match, EQ; (2) U36 DKIRQ: EQ and a source asking: VHIT, the card answers; (3)
U37, GAL DKVEC: the window x 16 + the lowest asking source; (4) lane 0's 74HCT245 puts the vector on D0-D7, and DKSTB
pulls -ACK. Port 2 asking at the default jumpers gives 6 x 16 + 2 = 0x62, and the CPU's CAUSE register becomes
0x8000_6201. At the bottom, the interrupt status register EFF4: bit 4 the engine, bits 3 to 0 ports 3 to 0; bits 5 to 31
read 0](images/disk-card-interrupts.svg)

- **Asking.** GAL DKIRQ combines the five sources into one line, `ANYN`, low when any of them asks. A **74LS145** (a
  decoder with open-collector outputs) takes `ANYN` as its top input D and the three level jumpers as C, B and A. When a
  source asks, D is 0, the input is the level, 0 to 7, and that output pulls its `-IRQ` line low. When nobody asks, D
  is 1 and the input is 8 or more; outputs 8 and 9 are not connected, so no line is pulled. One chip does both the
  "anyone?" and the choice of level.
- **Who is it?** When the CPU decides to serve this level, the MMU/data card runs an **acknowledge cycle**: `-IACK` low
  and the level on address lines `A4` to `A2`. A 74HCT85 (a 4-bit comparator) compares them with the level jumpers. If
  they match and a source is asking, DKIRQ says so (`VHIT`), and GAL DKVEC puts the **vector** on CD0–7, which lane 0
  carries to the bus: the window × 16 + the lowest asking source (ports 0 to 3 are sources 0 to 3; the engine is source
  4). In window 6 that is `0x60` to `0x64`. If no source is asking any more, the card does not answer.
- **Stopping.** A drive's request goes away when the program reads its status register (`+7`; the alternate status at
  `+14` does not count). The engine's goes away when the program writes DMACTL.

**What the CPU does with it.** The CPU serves an interrupt only while interrupts are turned on, and the lowest-numbered
level that is asking first. It saves the address of the instruction it was about to run in its EPC register, has the
MMU/data card run the acknowledge cycle, and puts the vector it gets back into its CAUSE register. It then switches to
supervisor mode and jumps to the interrupt handler, whose address is in its VBR register; the handler reads CAUSE to
see which device asked. The [CPU card's page](cpu-card-how-it-works.md) explains this in full.

**The interrupt status register** (`EFF4`) has bit *p* set while port *p* asks, and bit 4 while the engine asks; bits 5
to 31 read 0. A program that takes the interrupt can read it to see every source that is asking, not only the lowest.

## 9. The DMA engine

The engine copies a sector between a drive and memory without the CPU. It is part of this card and has been checked in
simulation. **P32W Unix does not use it yet**: it moves its sectors by PIO.

![The DMA engine moving data from a drive to memory. Along the top, left to right: the drive (teal, the port DMACTL
picks: its data register) sends DD to the port side (teal, the circuits the CPU uses, three clocks a halfword); the port
side puts each halfword on CD, the first into the in buffer's low half, the second into its high half (orange, 2 x
74HCT574 each); the two halves go as D0-D31 to the bus side (orange: -BREQ, -BGNT, one write cycle with the address,
BE0-3 and -MWR), which sends the word down to a memory card that answers with -ACK; -ACK goes on to the sequence. Along
the bottom, four orange boxes: DMAADR, 8 x 74F163, A31-A2, counting up a word at a time, whose address goes up to the
bus side, onto A2-A31 in the bus cycle; DMACNT, 4 x 74F163, the count inverted, counting up; DMACTL, GAL DKDCTL: RUN,
DIR, the port, IE, DONE, ERR; the sequence, GAL DKENG, which step, PH = 0, 1, 2. Below: after each word the address
counts up by one word and the words left go down by one; at a count of 0 the engine stops, sets DONE and, if IE is 1,
asks for an interrupt; a bus cycle that no card answers stops it with ERR, and DMAADR then holds the failing
address](images/disk-card-dma-engine.svg)

### 9.1 Its registers

| Register | Read | Write |
|---|---|---|
| **DMAADR** (`EF40`) | the address of the next word | the first word's address (bits 1 and 0 are ignored) |
| **DMACNT** (`EF44`) | the words left (bits 15 to 0) | the number of words to move, 0 to 65,535 (in practice 128, one sector: see below) |
| **DMACTL** (`EF48`) | bit 0 BUSY, 1 DIR, 3–2 the port, 4 IE, 5 MODE, 6 DONE, 7 ERR | bit 0 RUN (start), 1 DIR (0: drive to memory; 1: memory to drive), 3–2 the port, 4 IE (ask for an interrupt when done), 5 MODE (reserved: write 0); any write clears DONE and ERR |

BUSY reads 1 while the engine runs and has words left. RUN clears itself when the count reaches 0 (then DONE sets) or
when a bus cycle of the engine's gets no answer (then ERR sets). Writing RUN = 0 stops the engine after the word in
hand.

The address is **physical**: the engine has no MMU, so the program that sets it up must give it a real memory address,
not a virtual one. The DMA registers sit on the main data bus, not on CD, so the CPU can read them at any time, even
while the engine is using a port.

### 9.2 How it moves one word

A sector is moved a 32-bit word at a time. Going from the drive to memory (DIR = 0), each word is three steps, which GAL
DKENG counts in `PH`:

1. **PH = 0: read the drive's data register.** This is exactly a CPU port access, three clocks, run by the engine
   through the same circuits (DKSEQ, the port's chips). The low halfword goes into the **in buffer's** low half, two
   74HCT574s, as `-DIOR` rises.
2. **PH = 1: read it again.** The high halfword goes into the in buffer's high half.
3. **PH = 2: write the word to memory.** The engine pulls its slot's **`-BREQ`**. The arbiter on the MMU/data card
   answers with **`-BGNT`** at a clock edge. The engine then drives the address (from DMAADR's counters), all four byte
   enables, `-MWR` and the word, for one bus cycle. The memory card answers with `-ACK`, as it would for the CPU. At the
   end of that cycle the address moves on by one word and the number of words left drops by one; then the engine lets
   go of `-BREQ`.

Going from memory to the drive (DIR = 1) is the same in reverse: first the bus read, into the **out buffer** (four more
74HCT574s), then two writes of the data register. Either way the first halfword is bits 15 to 0 of the word in memory,
the same order a program gets when it copies with halfword loads and stores (`lhu` and `sh`).

![One word, drive to memory (DIR = 0), as twelve numbered clock boxes in a row: 1 to 3 the first read (teal), 4 a pause
(white), 5 to 7 the second read (teal), 8 a pause, 9 ask, 10 grant, 11 write, 12 let go (orange, the bus side). Under
them four lines: -DIOR low in clock 2 (the low half) and in clock 6; -BREQ low from clock 9 to the end of clock 11, the
engine asking; -BGNT low from clock 10 to the end of clock 12, the arbiter granting; -MWR low in clock 11, the write.
Below: a sector of 512 bytes is 128 words: 1,536 clocks, about 0.5 ms at 3 MHz; while -BGNT is high the bus is free for
the CPU. A key: a single line is high or low; teal a port step, white a pause, orange the bus
side](images/disk-card-dma-word.svg)

| Clock | What happens |
|---|---|
| 1–3 | the first read of the drive's data register: the low halfword into the in buffer as `-DIOR` rises |
| 4 | a pause while PH steps to 1 |
| 5–7 | the second read: the high halfword |
| 8 | a pause while PH steps to 2 |
| 9 | `-BREQ` low: the engine asks for the bus |
| 10 | `-BGNT` low: the bus is the engine's; nothing happens on it in this clock |
| 11 | the bus cycle: the address, `-MWR` and the word; the memory card answers; the counters step at its end |
| 12 | `-BREQ` high; the arbiter takes the grant back at the next edge |

So a word takes **12 clocks**, and a 512-byte sector (128 words) 1,536 clocks: **about 0.5 ms** at 3 MHz. The bus is
the engine's for only three of each word's twelve clocks (10 to 12, while `-BGNT` is low); for the other nine the CPU
uses it as usual. A CPU bus cycle that is due in one of those three clocks has to wait for the bus. Usually that is
all that happens, but one case goes wrong, a CPU port access already under way when the grant comes: see section 9.3.

**Counting down with an up-counter.** The 74F163 can only count up. So DMACNT is held as its **inverse**: writing 128
loads the counters, through two 74HCT540 inverting buffers, with 65,535 − 128, and each word counts them up by one.
When they reach all ones the count has reached 0, and the counters' own carry output says so with no extra gates.
Reading DMACNT inverts it back through two more 74HCT540s. The address counters are 74F163s too, eight of them for
bits 31 to 2: they are F-family parts because their carry chain must settle within one clock.

**Why 16 bits.** The engine does not watch the drive's DRQ line, which says when the drive has a sector ready; it moves
as many words as it is told, at its own pace. So the driver starts it once per sector, after the drive says it is
ready, and the count is never more than 128. DMACNT's 16 bits are far more than that needs.

### 9.3 Sharing the card with the CPU

The CPU may use the card while the engine runs: read the ID, read the status word, use another port, or take an
interrupt. All of those need the card bus CD. If such an access comes while the engine is in a port step, it waits
(`-WAIT`) until that step is over; then it runs, and the engine waits for it before its next step. The DMA registers
are on the main data bus, not CD, and never wait.

One case does not yet work: a CPU port access that is held up by the engine can be interrupted by the engine's bus
grant and restarted from the beginning, so the drive sees it twice. It is in "What is not yet confirmed", at the end.

### 9.4 Wired for later: the drives' own DMA

ATA drives also have a faster DMA of their own, "multiword DMA", with request and acknowledge lines on the cable
(DMARQ, `-DMACK`). Each port's two lines are wired to GAL DKMWD, and DMACTL has a MODE bit for it, but nothing uses
them yet: `-DMACK` is never driven low. Using them would mean reprogramming four of the socketed GALs, not a new board.

## 10. Worked examples

### 10.1 Reading a halfword from a drive

`LHU r2, 0xFFFFEF20(r0)` loads a halfword from port 2's data register (the master drive on IDE channel A): two bytes
of a sector.
The timing picture in section 5 is this read.

1. **Clock 1 (S = 0).** The MMU/data card puts `0xFFFF_EF20` on `A2`–`A31`, sets `BE0` and `BE1` (a halfword, lanes 0
   and 1), and pulls `-MRD`. On the card: the 74HCT688s see A31 to A16 all ones; DKSEL sees A15 = 1, A14 to A12 = 110
   (window 6) and A11 to A8 all ones: **this card**. DKBE: a halfword. DKDEC sees offset `0x20`: port 2, register 0,
   which is the data register, where a halfword is allowed. DKSTB pulls `-ACK` through the 74HC05 and turns on lane 0's
   and lane 1's halfword transceivers, pointing toward the bus. Port control gives port 2's cable `DA2`–`DA0` = 0 and
   `-CS0` low (offset bit 3 is 0: the task file); the other three ports see nothing. DKSEQ pulls `-WAIT`. At the end of
   the clock the MMU/data card sees `-WAIT` low and stretches the cycle by another clock.
2. **Clock 2 (S = 1).** DKSEQ pulls `-DIOR`, and port 2's 74HCT541 drives it onto the cable. Port 2's two transceivers
   turn on, pointing toward the card. The drive puts the next two bytes of the sector on `DD0`–`DD15`, and the
   transceivers carry them onto CD0–15; the lane transceivers carry CD on to `D0`–`D15`. The drive's IORDY stays high,
   so at the end of the clock DKSEQ goes on to S = 2. `-WAIT` is still low: the MMU/data card stretches the cycle again.
3. **The edge between clocks 2 and 3.** `-DIOR` rises; the read register takes CD0–15. Port 2's transceivers turn off,
   and the drive's own `-DIOR` rises, both a chip or two after the register's clock, so CD is still valid as the
   register takes it (section 5). The drive steps on to its next two bytes.
4. **Clock 3 (S = 2).** The read register drives CD0–15 with the value it took; lanes 0 and 1 still carry it onto
   `D0`–`D15` (the drive's first byte in bits 7 to 0, its second in bits 15 to 8). `-WAIT` is released.
5. **The end of clock 3.** The MMU/data card sees `-WAIT` high and takes the halfword from `D0`–`D15`; the CPU writes it
   to `r2` (`LHU` fills the top 16 bits with 0). The MMU/data card takes away `-MRD` and the address, the card lets go
   of `-ACK`, and DKSEQ returns to S = 0. Three clocks: 1 µs.

A sector is 256 of these reads.

### 10.2 Port 2's interrupt

At the default jumpers (window 6, level 1). The drive on port 2 has been given a command, and the interrupt is turned
on (bit 1 of its device control register, the "interrupt disable" bit, is 0).

1. **The drive finishes** its command and raises INTRQ, the card's INTRQ2.
2. **Asking.** DKIRQ sees a source asking and pulls `ANYN` low, so the 74LS145's input D is 0. Its C, B and A are the
   level jumpers: L2 and L1 fitted (0), L0 open (1), the code 001. Output 1 pulls **`-IRQ1`** low.
3. **The CPU serves level 1**, when no level with higher priority (a lower number) is waiting and interrupts are on, and
   the MMU/data card runs an acknowledge cycle: `-IACK` low and 1 on `A4`–`A2`.
4. **The match.** The 74HCT85 compares `A4`–`A2` (001) with the jumpers (001): equal, `EQ`. With a source asking,
   DKIRQ gives `VHIT`.
5. **The vector.** DKVEC puts the window × 16 + the lowest asking source on CD0–7: 6 × 16 + 2 = **`0x62`** (if port 0
   were asking as well, it would give `0x60`, and port 2 would be reported in the next acknowledge cycle). DKSTB pulls
   `-ACK` and turns on lane 0 toward the bus. If the engine had the card bus at that moment, this cycle would wait for
   its step to end (section 9.3).
6. **The CPU** takes the vector; its CAUSE register becomes **`0x8000_6201`**: bit 31 "an interrupt", bits 15 to 8 the
   vector `0x62`, and the low bits the level, 1.
7. **The driver** reads port 2's status register, `EF27`. Reading it tells the drive the interrupt has been seen: the
   drive drops INTRQ, `ANYN` goes high, the 74LS145's input becomes 9, and `-IRQ1` is let go.

### 10.3 One sector by DMA, from a drive to memory

The driver wants sector 1000 of the master drive on port 2 in memory at the physical address `0x0010_0000`. The
engine moves the data, but it does not watch the drive: the driver gives the command and waits for the drive to have
the sector ready, then starts the engine.

1. **The command.** By PIO, the driver writes the task file at `EF20`: the sector count `EF22` = 1, the LBA `EF23`,
   `EF24`, `EF25` = `0xE8`, `0x03`, `0x00` (1000 is `0x3E8`), the drive / head `EF26` = `0xE0` (the LBA mode, the
   master, LBA bits 27 to 24 = 0), and the command `EF27` = `0x20`, READ SECTORS. The drive's lamp, DISK 2, lights.
2. **Waiting for the sector.** The driver reads the alternate status, `EF2E`, until the drive is no longer busy and
   says it has data ready (DRQ, bit 3). (Reading `EF2E` does not acknowledge the drive's interrupt.)
3. **The engine's registers.** `EF40` (DMAADR) = `0x0010_0000`; `EF44` (DMACNT) = 128, the words in a sector; `EF48`
   (DMACTL) = `0x19`: RUN (bit 0) 1, DIR (bit 1) 0, the port (bits 3–2) 2, IE (bit 4) 1. The write to DMACTL takes
   effect at the end of its bus cycle, and clears DONE and ERR from any earlier transfer.
4. **The engine runs.** 128 words of 12 clocks each, as in the table above: 1,536 clocks, about 0.5 ms. Each word's bus
   cycle writes to `0x0010_0000`, `0x0010_0004`, ... In the meantime the CPU runs the next program; its bus cycles go
   ahead as usual in nine clocks out of every twelve.
5. **Done.** After the 128th word the count reaches 0: RUN clears itself, DONE sets, and with IE set the engine asks
   for an interrupt (source 4). The card pulls `-IRQ1`; in the acknowledge cycle DKVEC answers `0x64`, and CAUSE
   becomes `0x8000_6401`. The interrupt status `EFF4` reads `0x10` (bit 4).
6. **The driver** reads DMACTL: `0x58` (BUSY 0, DIR 0, the port 2, IE 1, DONE 1, ERR 0), DMAADR `0x0010_0200` (the
   next word after the sector), DMACNT 0. It writes DMACTL = 0, which clears DONE and the request, then reads the
   drive's status at `EF27`, which acknowledges the drive's own interrupt.

If a memory address were wrong and no card answered, the engine would stop with ERR set (DMACTL bit 7); DMAADR would
hold the failing address and DMACNT the number of words not moved. For a 1 KiB block, two sectors, the
driver does this twice: the engine is started once per sector.

## 11. Setting the card up

The jumpers are explained in section 7.

1. **Leave the window at 6.** P32W Unix and the boot ROM have the disk card's addresses built in (`0xFFFF_EF00` for
   port 0); in any other window the machine cannot find its boot disk. No other card may use window 6.
2. **Leave the level at 1**, unless another card in the machine is jumpered to level 1; then pick a level no card uses.
   (P32W Unix today polls the drives, reading their status over and over, and does not wait for the interrupt, so the
   level matters only to programs that use it.)
3. **Switch the machine off** and plug the card into any free slot from 3 to 9, bus connectors down.
4. **The boot disk.** Plug a CompactFlash-to-IDE adapter onto J4, its card slot facing out over the front edge, give it
   its power lead, and put the CompactFlash card holding P32W Unix in it. A second card and adapter can go on J5.
5. **Hard drives.** Plug a 40-way IDE ribbon cable into J6 (channel A) or J7 (channel B); the boxed headers are keyed,
   so it goes in one way only. Set the drives' own jumpers to master and slave (not cable select: section 6), and give
   each drive its power lead.
6. **Switch on.** The POWER lamp lights. Each DISK lamp flickers as its drive is used; a lamp that stays lit marks a
   drive that is busy or stuck.
7. **Check from the console** (optional). A program that reads `EFF0` should get 2 (the disk card's ID), and `EFF1`
   should give 1 (the revision).

## 12. How the design was checked

Details are in section 9 of [the disk card: theory of operation](disk-card-theory.md).

- Every GAL's equations were checked against their specification, for every input (`python3 generators/card_disk.py`).
- The netlist (`generators/card_disk.py`) passed its electrical checks: every pin connected or declared unused, every
  input driven, at most one ordinary output on each line, the connector pins as in the bus's description.
- The card as wired was simulated gate by gate together with the gate-level CPU, MMU/data, memory and I/O cards
  (`generators/sim_sys.py --mem --io --disk`). Only the drives themselves are a simplified model. The test program
  `disk_test` reads the ID and revision, an empty port reading 00, IDE channel A's master and slave, writes a
  CompactFlash card by PIO and reads it back, reads the status word, and takes port 2's interrupt through vector `0x62`.
  Every instruction's result, the number of cycles and the written disk image match the microcode emulator (`p32uemu
  -C`).
- A second program, `diskdma_test`, works the DMA engine: its registers; a sector read from port 2 in two transfers
  while the CPU reads the ID, the status word, the empty port 3 and DMACTL; a sector written to a CompactFlash card by
  DMA and read back; the interrupt through `0x64`; and a transfer stopped with ERR. It checks itself, passes on both
  emulators (`p32emu` and `p32uemu -C`) as well, and writes the same sector in the gate-level simulation and on both
  emulators. `make test` runs both programs.
- The DMA engine is decision D75; the window and level defaults D52; the 16-bit data register D26; the CompactFlash
  adapter on a header D66.

Not covered by these tests: the CPU using a live port while the engine runs, and the drive's data timing into the read
register.

## 13. What is not yet confirmed

- **Not built, not ordered.** Every timing figure on this page is a design figure from the datasheets and the ATA
  standard.
- **The silkscreen** is still to be turned so that every label reads upright with the card standing in the machine.
  The board will not be sent to be made until that is done (D150).
- **A CPU port access restarted.** The arbiter can grant the bus at any clock edge, even in the middle of a cycle held
  by `-WAIT`. A CPU port access that waited behind the engine can have its strobe in the clock where the engine asks
  for the bus; the grant then takes the cycle off the bus, and the MMU/data card runs it again from the start: the drive
  sees two strobes. For a data register read that loses two bytes of the sector; a write would be written twice. The
  gate-level tests show it happening; the emulators, which move a word at once, do not. How to prevent it is open.
- **11 clocks a word, or 12.** The DMA decision (D75), the card's summary page and the microcode emulator give about
  11; the equations and the gate-level runs give 12, the figure on this page.
- **Every acknowledge waits for the engine,** not only one for the disk card's own level: while a port step runs,
  another card's acknowledge cycle waits too. Whether that is intended is open.
- **A bus error from drive to memory** comes after the word's two halfwords have left the drive, so they are lost; the
  emulators check memory first and read nothing. The test's bus error is in the other direction, where they agree.
- **Before the board is made:** CD0–15 has no pull resistors, so it floats between accesses; and a drive's IORDY
  reaches DKSEQ without first passing a flip-flop clocked by CLK.
- **3 MHz with every part at its slowest** is being checked again (since 2026-12-08). The timing check looked only at
  the slowest path into each signal, and that hid a problem: timed on their own, the memory cards' reads are about 20
  to 30 ns too slow if every part is at its datasheet worst case. For this card that matters when the engine reads
  from memory (DIR = 1, memory to the drive): those reads are ordinary memory-card reads, so the same margin applies.
  The engine's own part of a bus cycle needs 261.5 ns of the 333 ns clock at worst case, 144 ns with typical parts
  (D75). With typical parts the machine meets its timing with room to spare.
  *Corrected 2026-12-08 (D157): the timing pass now times every path; with every part at its slowest, 182 endpoints fail at 3 MHz, up to 88 ns late (memory reads, mostly the fetch), and the fastest such clock is 2.37 MHz. With typical parts 3 MHz passes; 4 MHz does not (16.5 ns short). Ken chose faster parts on the read path (D162): with them 3 MHz passes at worst case again, with 3% in hand, and 4 MHz with typical parts, with 14% in hand.*
- **The read register's hold.** The register's clock comes first and the transceivers and the drive let go after it
  (section 5), but no worked figure shows by how much, and no test covers it.
  *Changed 2026-12-08 (D161): a CPU read of a port now takes four clocks, the register's outputs going onto CD in
  the fourth, a whole clock after its clock, so its own old byte can never reach its inputs in time to be taken
  again; `sim_sys.py --holds` checks that at gate level. Section 5's three clocks and its picture are a write's and
  the DMA engine's; a CPU read has one clock more. The drive's own hold (as above) is unchanged.*
- **Some documents are out of date** about this card: the netlist's opening note, the emulator's header, the
  programmer's guide's table of the status word (no bit 4), and parts of the card's summary page. They are listed in
  section 10 of the theory page.
- Anything that needs a real card on the bench: real drives and CompactFlash cards at speed, and the DMA engine moving
  data while the machine runs.
