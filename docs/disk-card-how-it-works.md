# Disk card: how it works

The disk card connects the P32W to its storage: two CompactFlash cards (the first one is the disk the machine boots
from) and two IDE channels for ordinary hard drives, up to four drives on those. The CPU talks to the drives directly,
a register at a time, and the card also has a **DMA engine** that can copy whole sectors between a drive and memory by
itself while the CPU gets on with something else.

This page explains the card with pictures, for a reader who knows 74-series logic but has never seen the P32W. The
full theory of operation, signal by signal, with its open questions, is
[the disk card: theory of operation](disk-card-theory.md); the card's summary, with its parts by block and its jumpers,
is [the disk card](disk-card.md); its registers as a program sees them are in the
[programmer's guide](programmers-guide.md) §6.4. The netlist (the list of every part and connection) is
`generators/card_disk.py`.

**How the card stands today.** The card is designed, its board is laid out and routed, and it has been checked in
simulation with the CPU, MMU / data, memory and I/O cards, but it has not been ordered or built. Its silkscreen is still
to be turned so that every label reads upright with the card standing in the machine, and the pre-order check holds it
until that is done (D150). Nothing on this page has been measured on a real card. Where the page gives a time, it is
what the card **is designed to** do, from the parts' datasheets and the ATA standard's timings.

> **Pictures to come.** The pictures on this page are marked *Picture to come* until the shared drawing style for
> these pages is settled. The text says what each picture will show.

*Picture to come: the board (the KiCad render), standing as it does in the machine with its bus connectors at the
bottom, the four drive connectors and the DISK lamps at the top (the front edge), each area tinted in its colour from
the table in section 3.*

## 1. Where the card sits in the machine

The P32W is a 32-bit computer built from ordinary logic chips on large cards (9U, 340 mm deep, the size used in
industrial card racks). The cards stand in a **backplane**, a board lying flat in the frame that carries the same wires,
**the bus**, to every card.

*Picture to come: the backplane from above with its ten slots: slot 0 the debug card, slot 1 the CPU card, slot 2 the
MMU / data card, slots 3 to 9 memory, I/O, disk (highlighted) and video. Two sets of arrows. As a slave: the address and
strobes from the MMU / data card into the disk card, the data both ways, `-ACK` and `-WAIT` back. As a master: the disk
card's request to the arbiter on the MMU / data card, the grant back, then the disk card driving the address and
strobes to a memory card. Ribbon cables and the CompactFlash cards leave the front edge.*

- **The CPU card** (slot 1) runs the program. When it reads or writes a register on this card, the **MMU / data card**
  (slot 2) runs the bus cycle for it.
- **The disk card** (any of slots 3 to 9) is usually a **bus slave**: it answers the cycles addressed to its
  registers. While its DMA engine is copying, it is also a **bus master**: it asks the MMU / data card's **arbiter** for
  the bus, and runs its own cycles to a **memory card**.
- **The drives** hang off the card's front edge: CompactFlash cards on adapters, and hard drives on ribbon cables.

The slot does not matter: jumpers set the card's addresses and its interrupt level.

**The connectors.** Each card has three 96-pin connectors (DIN 41612) along its bottom edge: J1 (the bus cycle: address,
data, byte enables, strobes, `-ACK`, `-WAIT`), J2 (the clock, reset, interrupts, and this slot's bus request and grant)
and J3 (power only in this slot).

**Words this page uses.**

- **ATA** (also called IDE) is the interface of ordinary hard drives, and CompactFlash cards speak it too. A drive is
  run through a small set of registers, the **task file**: the sector number, the sector count, a command, the status,
  and a 16-bit **data register** through which a sector's 512 bytes pass, two bytes at a time.
- **PIO** (programmed I/O): the CPU moves each piece of data itself, reading or writing the data register.
- **DMA** (direct memory access): a circuit other than the CPU moves the data between the device and memory.
- A **bus cycle** is one read or write on the bus. It normally takes one tick of the bus clock `CLK`: 333 ns at the
  normal 3 MHz. A **wait state** is an extra clock a slow card adds by pulling `-WAIT` low.
- A **byte lane** is one of the four 8-bit parts of the 32-bit data bus: lane 0 is `D0`–`D7`, up to lane 3, `D24`–`D31`.
  The **byte enables** `BE0`–`BE3` say which lanes a cycle uses.
- An **interrupt** is a device asking the CPU to stop and deal with it, on one of eight **levels**. The **vector** is a
  number the card gives the CPU to say which device asked.
- A **GAL** is a programmable logic chip (here the ATF22V10C); its logic is written as equations in the netlist.
- A **bus error** is what the CPU gets when no card answers a cycle.

**Conventions.**

- A signal whose name starts with a dash, such as `-DIOR`, is **active-low**: it does its job at 0 V.
- Numbers in hexadecimal are written `0xFFFF_EF20`; the underscore only groups the digits. The card's own registers are
  often given by their last four digits: `EF20` means `0xFFFF_EF20`.
- A **jumper** is a small removable link on two pins: **fitted** (on) or **open** (off).

## 2. What the card holds

### 2.1 The four ports

| Port | Connector (at the front edge) | What plugs in | In P32W Unix |
|---|---|---|---|
| 0 | J4, a right-angle 40-pin header | a CompactFlash-to-IDE adapter, its card slot facing out: **the boot disk** | `/dev/disk` |
| 1 | J5, the same | a second CompactFlash card | `/dev/disk1` |
| 2 | J6, a boxed 40-pin IDE header | IDE channel A: a master and a slave drive | `/dev/hda`, `/dev/hdb` |
| 3 | J7, the same | IDE channel B | `/dev/hdc`, `/dev/hdd` |

Each port has an **activity lamp** at the front edge, labelled DISK 0 to DISK 3, lit while a drive on it is busy (the
drive pulls its `-DASP` line). A POWER lamp shows the card has +5 V.

### 2.2 The registers

The card has a **4 KiB window** of addresses near the top of the address space, chosen by jumpers; its registers are in
the window's top 256 bytes. By default it is window 6: registers at `0xFFFF_EF00` to `0xFFFF_EFFF`.

*Picture to come: the 256 bytes as a coloured register map: the four ports' sixteen registers each (in the port colour),
the three DMA registers (in the DMA colour), the ID, revision and interrupt status at the top; each register drawn as a
byte, halfword or word wide; the gaps grey.*

| Address | What | Size |
|---|---|---|
| `EF00`–`EF0F` | port 0's registers | the data register a halfword (or a byte); the rest bytes |
| `EF10`–`EF1F` | port 1's | as port 0 |
| `EF20`–`EF2F` | port 2's | as port 0 |
| `EF30`–`EF3F` | port 3's | as port 0 |
| `EF40`, `EF44`, `EF48` | the DMA engine: DMAADR, DMACNT, DMACTL | words |
| `EFF0`, `EFF1` | the card's ID (2) and revision (1) | bytes |
| `EFF4` | the interrupt status: a bit per source that is asking | word |

**Inside a port's sixteen addresses** are the drive's own registers. The first eight (`+0` to `+7`) are the task file:
the data register at `+0`, then the error and features, the sector count, three bytes of the sector number, the drive
and head (which also picks master or slave), and the status and command at `+7`. The second eight (`+8` to `+15`) are
the control block, of which `+14` is used (the alternate status, and the device control).

**Wrong is a bus error.** Any other address in the window, or the right address at the wrong size, gets no answer, and
the CPU gets a bus error.

## 3. The card at a glance

*Picture to come: the tinted render again, labelled with the area names below.*

The colours below are the ones used for the card's areas in every picture on this page.

<table>
<thead><tr><th></th><th>Area</th><th>Parts</th><th>What it does</th></tr></thead>
<tbody>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#6d28d9;border:2px solid #6d28d9;border-radius:3px"></span></td>
<td><b>Bus interface</b></td><td>2 × 74HCT541, 2 × 74HCT688; GALs DKSEL, DKBE, DKDEC, DKSEQ, DKSTB; 74HC05</td>
<td>Decides whether a cycle is for this card and which register; makes the wait states.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#4b5563;border:2px solid #4b5563;border-radius:3px"></span></td>
<td><b>Card bus</b></td><td>5 × 74HCT245; 2 × 74HCT574 (the read latch); 3 × 74HCT541</td>
<td>The card's own 16-bit data bus, CD0–CD15, joined to the right byte lanes.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#0f766e;border:2px solid #0f766e;border-radius:3px"></span></td>
<td><b>Ports</b></td><td>per port 2 × 74HCT245 and a 74HCT541; GALs DKPORT0, DKPORT1; 74HCT153; J4–J7; pull resistors</td>
<td>Four copies of one circuit, each driving one drive connector.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#9f1239;border:2px solid #9f1239;border-radius:3px"></span></td>
<td><b>Interrupts</b></td><td>74LS145; 74HCT85; GALs DKIRQ, DKVEC</td>
<td>One interrupt level for the whole card; the vector says which source asked.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#1d4ed8;border:2px solid #1d4ed8;border-radius:3px"></span></td>
<td><b>DMA engine</b></td><td>GALs DKDMA, DKDCTL, DKENG, DKEOUT, DKPSEL, DKMWD; 12 × 74F163; 8 × 74HCT574; 74HCT541 and 74HCT540 buffers</td>
<td>Copies sectors between a drive and memory by itself, as a bus master.</td></tr>
<tr><td><span style="display:inline-block;width:1.1em;height:1.1em;background:#c2410c;border:2px solid #c2410c;border-radius:3px"></span></td>
<td><b>Jumpers and lamps</b></td><td>six jumpers, a 10k network; D1–D4 DISK 0–3; the POWER lamp</td>
<td>The window and the interrupt level; the lamps at the front edge.</td></tr>
</tbody>
</table>

In all: **80 chips**, 15 of them GALs; 41 of the chips and 6 of the GALs are the DMA engine. 205 parts.

**How it is laid out.** With the card standing, the bus connectors are at the bottom. Along the front edge at the top
are the four drive connectors and the five lamps. The six jumpers are in a row along one side edge.

## 4. Inside the card: following a register access

*Picture to come: the block diagram. The bus along the bottom. The decode GALs. The card bus CD0–CD15 across the
middle, joined to the bus's lanes by five 74HCT245s, and to each port's cable by that port's two 74HCT245s. The port
sequencer GAL DKSEQ with its three states. The DMA engine to one side, with its own path onto the bus. Three line
colours: address, data, control.*

**Is it for this card? (GAL DKSEL).** Two 74HCT688 comparators check that address bits 31 to 16 are all ones. DKSEL
then checks bit 15 is 1, bits 14 to 12 equal the window jumpers, and bits 11 to 8 are all ones: the top 256 bytes of
the window.

**How wide? (GAL DKBE).** From the byte enables: a byte (one lane, and which), a halfword (lanes 0 and 1), or a word.

**Which register? (GALs DKDEC, DKDMA).** A port register (a byte anywhere in the first 64 addresses, or a halfword at a
port's data register), the ID, the status word, or a DMA register. The wrong size selects nothing.

**The card bus, CD0–CD15.** The drives' data is 16 bits wide. Five 74HCT245 transceivers join the card's 16-bit bus to
the backplane's lanes: for the data register, lane 0 to CD0–7 and lane 1 to CD8–15; for a byte register, its own lane
to CD0–7. Each port's two 74HCT245s join CD0–15 to its cable's DD0–15, turned on only during that port's access.

**Answering (GAL DKSTB).** DKSTB raises `ACK`, and a 74HC05 open-collector gate pulls the shared `-ACK` line low. (Open-
collector: it can only pull the line low; a resistor on the backplane pulls it high when nobody does.)

## 5. A port access takes three clocks

A drive is slow by the P32W's standards. ATA's slowest mode (PIO mode 0), which every drive and CompactFlash card
supports, wants the address steady 70 ns before the read or write strobe, the strobe held 165 ns, and written data kept
30 ns after the strobe ends. So **every port access takes three clocks: two wait states**. GAL DKSEQ steps through them.

*Picture to come: the timing of a port read over three clocks. Rows: `CLK`; the bus's address, byte enables and `-MRD`
(a band); `-ACK`; `-WAIT`; the state S (0, 1, 2); the port's DA2–0 and `-CS0`; `-DIOR`; the drive's data DD0–15; the
read latch's output on CD; the data on D0–D15. A key for a single line, a band, the shading for "not yet valid", and
the middle line for "nobody driving".*

| State | Clock | On the port's cable | On the bus |
|---|---|---|---|
| S = 0 | 1: address | the register's address (DA2–0) and chip select (`-CS0` or `-CS1`) come out | `-ACK` low; `-WAIT` low |
| S = 1 | 2: strobe | `-DIOR` (read) or `-DIOW` (write) low for the whole clock, 333 ns; repeated while the drive holds IORDY low | `-WAIT` low |
| S = 2 | 3: recovery | the strobe is off; a write's data is still held | `-WAIT` released: the cycle ends with this clock |

Three details make it work:

- **The read latch.** A drive takes its data off the cable soon after `-DIOR` ends. But the CPU only takes the data at
  the end of clock 3. So two 74HCT574s take CD0–15 as `-DIOR` rises at the end of clock 2, and drive it back onto CD
  during clock 3. The drive can let go; the latch holds the value for the CPU.
- **IORDY.** A drive that needs longer holds its IORDY line low. A 74HCT153 picks the addressed port's IORDY, and DKSEQ
  stays in the strobe state for another clock while it is low.
- **Empty ports.** 10k pull-downs on each port's DD0–15 make a port with nothing on it read 00 everywhere: its status
  says "not ready", and the driver moves on.

## 6. The jumpers

*Picture to come: the six jumpers in their row as they sit on the card, labelled, with the default settings drawn.*

Each jumper connects its line to ground; when it is open a 10k resistor pulls the line up. So **fitted reads 0 and open
reads 1**.

| Jumpers | What they set | Default |
|---|---|---|
| WIN2, WIN1, WIN0 | the window, 0 to 7: the registers at `0xFFFF_8F00` + window × `0x1000`; also the vector's high digit | 6: WIN0 fitted, the others open |
| L2, L1, L0 | the interrupt level of the whole card | 1: L0 open, the others fitted |

No other card may use the disk card's level.

## 7. Interrupts

The card has **five sources**: the four ports (each drive's INTRQ line, raised when it has finished a command or has
data ready) and the DMA engine (when a transfer is done or failed). They share **one level** for the card.

*Picture to come: the five sources into GAL DKIRQ, then the 74LS145 with the level jumpers onto one `-IRQ` line; below,
the acknowledge path: `-IACK` and A4–A2 into the 74HCT85, then DKVEC putting the vector on lane 0.*

- **Asking.** GAL DKIRQ combines the sources. A **74LS145** (a decoder with open-collector outputs) takes the three level
  jumpers and "anyone asking": when someone asks, the output for that level pulls its `-IRQ` line low; when nobody does,
  the decoder's input is 8 or more, and outputs 8 and 9 are not connected, so no line is pulled.
- **Who is it?** When the CPU takes the level, the MMU / data card runs an **acknowledge cycle**: `-IACK` low and the
  level on address lines A4 to A2. A 74HCT85 compares them with the jumpers; if they match and a source is asking,
  GAL DKVEC puts the **vector** on lane 0: the window × 16 + the lowest asking source (ports 0 to 3, the engine 4). In
  window 6 that is `0x60` to `0x64`.
- **Stopping.** A drive's request goes away when its status register (`+7`) is read; the engine's when DMACTL is written.

**The interrupt status register** (`EFF4`) has bit *p* for port *p* and bit 4 for the engine.

## 8. The DMA engine

The engine copies a sector between a drive and memory without the CPU. It is built in, so the card needs no new board
to use it, and it has been checked in simulation; **P32W Unix does not use it yet**, and reads its disks by PIO.

*Picture to come: the engine's three parts side by side: the port side (doing exactly what a CPU port access does), the
word buffers (two halfwords in, one word out, or the reverse), and the bus side (requesting the bus and running a write
or read cycle to a memory card). Arrows for the direction "drive to memory".*

### 8.1 Its registers

| Register | Read | Write |
|---|---|---|
| **DMAADR** (`EF40`) | the physical address of the next word | the first word's address |
| **DMACNT** (`EF44`) | the words left | the number of words to move, up to 65,535 |
| **DMACTL** (`EF48`) | bit 0 BUSY, 1 DIR, 3–2 the port, 4 IE, 6 DONE, 7 ERR | bit 0 RUN (start), 1 DIR (0: drive to memory; 1: memory to drive), 3–2 the port, 4 IE (interrupt when done); writing clears DONE and ERR |

The address is **physical**: the engine has no MMU, so the kernel must give it a real memory address.

### 8.2 How it moves one word

A sector is moved a 32-bit word at a time. Going from the drive to memory, each word is three steps:

1. **Read the drive's data register:** the low halfword. This is exactly a CPU port access (three clocks), run by the
   engine through the same circuits. The first halfword goes into the **in buffer's** low half (two 74HCT574s).
2. **Read it again:** the high halfword, into the in buffer's high half.
3. **Write the word to memory.** The engine pulls its slot's **`-BREQ`** (bus request). The arbiter on the MMU / data card
   answers with **`-BGNT`** (bus grant). The engine then drives the address (from DMAADR's counters), all four byte
   enables, `-MWR` and the word, for one bus cycle. The memory card answers with `-ACK` as it would for the CPU. Then the
   address counts up, the count counts down, and the engine lets go of the bus.

Going from memory to the drive is the same in reverse: a bus read into the **out buffer**, then two writes of the data
register.

**A worked example: one word, drive to memory.**

*Picture to come: twelve clocks in a row, each a box coloured by who is doing what (the port side, idle, the bus side),
with `-DIOR`, `-BREQ`, `-BGNT` and `-MWR` drawn underneath.*

| Clock | What happens |
|---|---|
| 1–3 | the first read of the drive's data register; the low halfword into the in buffer as `-DIOR` rises |
| 4 | a pause |
| 5–7 | the second read: the high halfword |
| 8 | a pause |
| 9 | `-BREQ` low: the engine asks for the bus |
| 10 | `-BGNT` low: the bus is the engine's; the bus is idle for this clock |
| 11 | the bus cycle: the address, `-MWR` and the word; the memory card answers; the counters advance |
| 12 | `-BREQ` released; the grant drops at the next edge |

So a word takes **12 clocks**, and a 512-byte sector (128 words) about 1,536 clocks: **about 0.5 ms** at 3 MHz. The CPU
only loses the bus for three of the twelve clocks of each word; the rest of the time it runs on.

**Counting down with an up-counter.** The count is held in four 74F163 counters as its **inverse**, counting up. When
the inverse reaches all ones, the count has reached 0, and the counters signal that with their carry output for free.
(The I/O card's timer uses the same trick.)

### 8.3 Sharing the card with the CPU

The CPU may still use the card while the engine runs: read the ID, poll a status register, even use another port. Both
need the card bus CD. If the CPU's access comes while the engine is in a port step, the CPU's access waits (`-WAIT`)
until that step is over; then it runs, and the engine waits for it. The DMA registers sit on the main data bus, not on
CD, so the CPU can read them at any time without waiting.

One case is still open: a CPU port access that the engine's bus grant interrupts can be strobed twice. It is described,
with the other open questions, on [the full page](disk-card-theory.md) §10.

### 8.4 Wired for later: multiword DMA

ATA drives also have a faster DMA of their own (multiword DMA, with DMARQ and `-DMACK` lines). Each port's lines are
wired to a GAL (DKMWD), but nothing uses them yet. Using them would be a matter of reprogramming the socketed GALs, not
of a new board.

## 9. Worked example: reading a halfword from a drive

`LHU r2, 0xFFFFEF20(r0)`: read port 2's data register (IDE channel A), two bytes of a sector.

1. **Clock 1 (S = 0).** The MMU / data card puts `0xFFFF_EF20` on the address lines, enables lanes 0 and 1 (a
   halfword), and pulls `-MRD`. DKSEL: this card. DKBE: a halfword. DKDEC: a port register, the data register. DKSTB
   pulls `-ACK` and turns lanes 0 and 1 toward the bus. Port 2's cable gets DA2–0 = 0 and `-CS0`. DKSEQ pulls `-WAIT`,
   so the CPU waits.
2. **Clock 2 (S = 1).** `-DIOR` is low on port 2. The drive puts two bytes on DD0–15, and port 2's transceivers carry
   them onto CD0–15.
3. **The edge.** `-DIOR` rises; the read latch takes CD0–15. Port 2's transceivers turn off.
4. **Clock 3 (S = 2).** The read latch drives CD0–15; lanes 0 and 1 carry it onto `D0`–`D15` (the drive's first byte
   in bits 7 to 0). `-WAIT` is released.
5. **The end of clock 3** ends the cycle. The MMU / data card puts the halfword at the bottom of R, and the CPU writes
   it to `r2`. Three clocks: 1 µs.

**Port 2's interrupt.** When the drive on port 2 finishes its command, it raises INTRQ2. At the default jumpers (window
6, level 1), the card pulls `-IRQ1`. In the acknowledge cycle for level 1, DKVEC answers with 6 × 16 + 2 = `0x62`, and
the CPU's CAUSE register becomes `0x8000_6201`: bit 31 "an interrupt", bits 15–8 the vector `0x62`, and the low bits
the level, 1. The driver reads port 2's status register, and the request goes away.

## 10. How it was checked

The card has not been built. Its design was checked in these ways (details on
[the theory of operation](disk-card-theory.md) §9):

- every one of the 15 GALs' equations against its specification, for every input;
- the netlist's electrical checks;
- **at gate level, with the CPU, MMU / data, memory and I/O cards**: a test of the ports (the ID, an empty port reading
  00, both drives on IDE channel A, a CompactFlash card written and read back, the interrupt through vector `0x62`)
  matches the emulator in every instruction, every cycle and the written disk image; and a test of the DMA engine
  (sectors moved both ways while the CPU uses the card, the interrupt through `0x64`, a transfer stopped with an error)
  writes the same sector as both emulators.

Not yet covered: the CPU using a live port while the engine runs, and the drive's data timing into the read latch.
