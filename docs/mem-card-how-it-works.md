# Memory card: how it works

The memory card holds the P32W's memory: up to 16 MiB of static RAM, and, on one card in the machine, the 1 MiB boot
ROM that the computer starts from. Up to four memory cards can share the bus. Six jumpers tell each card which part
of memory is its own and how many RAM chips it has.

This page explains the card with pictures, for a reader who knows 74-series logic but has never seen the P32W. The
full theory of operation, with every signal and the design's history, is on
[the memory card: theory of operation](mem-card-theory.md); the card's summary, with its parts count and how it was
checked, is [the memory card](mem-card.md). The netlist (the list of every part and every connection, from which
the schematic and the board are made) is `generators/card_mem.py`.

**How the card stands today.** The card is designed and its board is laid out and checked, but it has not been
ordered or built: Ken is holding it (2026-12-02). Nothing on this page has been measured on a real card. Where the
page gives a time or a current, it is what the card **is designed to** do, from the parts' datasheets and from a
simulation of every gate.

![The memory card standing in the machine, bus connectors at the bottom: eight columns of RAM chips (banks 0 to 7)
and a column of ROM chips, four rows (lanes 0 to 3), the logic chips in a strip above the connectors, the jumpers at
the bottom right](images/mem-card-render-tinted.png)

*The card as it stands in the machine, its bus connectors at the bottom. Each area is outlined in its colour from the
table in section 3.*

## 1. Where the card sits in the machine

The P32W is a 32-bit computer built from ordinary logic chips on large cards (9U, 340 mm deep, the size used in
industrial card racks). The cards stand in a **[backplane](backplane-how-it-works.md)**: a board that lies flat in the frame and carries the same
wires to every card. Those shared wires are the **bus**.

![The ten slots of the backplane with the cards standing in them: debug, CPU, MMU / data, two memory cards, I/O,
disk, video and two free slots; arrows show the MMU / data card driving the address, the memory cards
listening to it and answering](images/mem-card-in-the-machine.svg)

The cards that matter to the memory card are:

- **[The CPU card](cpu-card-how-it-works.md)** (slot 1) runs the program. It also makes the bus clock, `CLK`, for every card.
- **[The MMU / data card](mmu-card-how-it-works.md)** (slot 2) is the CPU's door to the bus. The CPU works with *virtual* addresses, the ones a
  program sees; the MMU (memory management unit) turns each one into a *physical* address, the one that goes out on
  the bus. The MMU / data card then runs the bus cycle: it puts the address on the bus, says whether it is a read or
  a write, and moves the data.
- **The memory cards** (any of slots 3 to 9) only answer. They never start a bus cycle of their own. A card that only
  answers is called a **bus slave**; the card running the cycle is the **bus master**.
- **The other cards** ([I/O](io-card-how-it-works.md), [disk](disk-card-how-it-works.md),
  [video](video-card-how-it-works.md)) share the same bus. The disk card can also become a bus master and read or
  write memory by itself. This is called **DMA** (direct memory access). The memory card answers it exactly as it
  answers the CPU. So can [the debug card](debug-card-how-it-works.md) in slot 0, the machine's built-in test bench.

The slot does not matter to a memory card: the jumpers, not the slot, decide which part of memory it holds. Every
card goes in with its parts facing the front of the frame (toward slot 0).

**The bus connectors.** Each card has three 96-pin connectors (DIN 41612) along its bottom edge, named J1, J2 and J3.
Each has three rows of 32 pins, A, B and C.

| Connector | Carries | What the memory card uses |
|---|---|---|
| **J1** | the bus cycle: the address, the data, the byte enables, the strobes, `-ACK` | almost all of it |
| **J2** | the system's control lines: the clock, reset, interrupts, the bus requests | only `CLK` |
| **J3** | a private link between the CPU card and the MMU / data card | only power |

Every connector has power and ground pins too. A pin is named by its connector, row and number, such as J1 B16. A
pin name is a place on the connector, not a signal: the signal `BE0` is on pin J1 B16.

**Words this page uses.**

- A **bus cycle** is one transfer on the bus: one read or one write. On the P32W it takes one tick of `CLK`, 333 ns
  at the normal 3 MHz.
- A **strobe** is a signal that says "now": `-MRD` (memory read) and `-MWR` (memory write) say a cycle is a read or a
  write; `-WE` (write enable) tells a RAM chip to store.
- A **byte lane** is one of the four 8-bit parts of the 32-bit data bus. Lane 0 is `D0`–`D7`, lane 1 `D8`–`D15`,
  lane 2 `D16`–`D23` and lane 3 `D24`–`D31`.
- A **byte enable** says which lanes a cycle uses. `BE0`–`BE3` are one per lane: one lane for a byte, two for a
  halfword (16 bits), all four for a word (32 bits).
- A **bus error** is what the MMU / data card reports to the CPU when no card answers a cycle. The program, or the
  operating system, then deals with it as an error, as it would a bad address.
- The **monitor** is the small program in the boot ROM. It talks to the console and loads the operating system,
  P32W Unix, from the disk. The operating system's core is the **kernel**.
- A **GAL** is a programmable logic chip (here the ATF22V10C). One GAL replaces a handful of gates, and its logic is
  written as equations in the netlist.

**Conventions.**

- A signal whose name starts with a dash, such as `-ACK`, is **active-low**: it does its job when it is at 0 V.
  "`-ACK` goes low" means "the card answers".
- Numbers in hexadecimal are written `0x0100_0000`; the underscore only groups the digits in fours.
- **MiB** is a mebibyte, 1,048,576 bytes (2²⁰); 16 MiB is 16,777,216 bytes.
- A **jumper** is a small removable link on two pins. **Fitted** means the link is on; **open** means it is off.

## 2. What the card does

The P32W has a 32-bit physical address, but only the bottom 64 MiB of it is for memory. The memory cards divide
those 64 MiB into four **windows** of 16 MiB each, one per card:

![The bottom 64 MiB as four windows of 16 MiB, and window 0 opened up into eight banks of 2 MiB: banks 0 to 3
fitted, banks 4 to 7 not fitted, the boot ROM over the first MiB of bank 0](images/mem-card-map.svg)

| Window | Physical addresses | On window 0's card only |
|---|---|---|
| 0 | `0x0000_0000` to `0x00FF_FFFF` | the boot ROM covers `0x0000_0000` to `0x000F_FFFF` |
| 1 | `0x0100_0000` to `0x01FF_FFFF` | |
| 2 | `0x0200_0000` to `0x02FF_FFFF` | |
| 3 | `0x0300_0000` to `0x03FF_FFFF` | |

Inside its window, a card's RAM is eight **banks** of 2 MiB. A bank is four RAM chips side by side, one for each
byte lane, so that the four chips together give one 32-bit word.

**Fitting the banks.** A card need not be full. The banks are fitted in order from bank 0, so a card holds 2, 4, 6 and
so on up to 16 MiB. The card answers only in the banks it has.

**The boot ROM.** When the P32W starts, the CPU begins at address 0. Something must be there that keeps its contents
with the power off, so window 0's card also carries the boot ROM: four flash chips, one per lane, holding the
monitor. The ROM sits over the first MiB of window 0. The RAM underneath it is still on the card but cannot be
reached. The ROM can only be read: writing to it is a bus error.

**When nothing answers.** An address in a bank that is not fitted, or in a window with no card, gets no answer, and
the MMU / data card reports a bus error. This is not a fault: it is how the kernel finds out how much memory is
fitted. When it starts, it writes and reads back a test pattern in every 2 MiB bank above the first (the first is
always there), and the banks that answer are the memory it uses
([boot](boot.md) §5.2). So nobody has to tell the software what is fitted; a missing bank in the middle is allowed.

## 3. The card at a glance

The colours below are the ones used for the card's areas in every picture on this page, and in the tinted picture of
the board at the top of the page.

<table>
<thead><tr><th></th><th>Area</th><th>Parts</th><th>What it does</th></tr></thead>
<tbody>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ccfbf1;border:3px solid #0f766e;border-radius:3px"></span></td>
<td><b>RAM</b></td><td>U12–U43: 32 × AS6C4008 (512K × 8 static RAM, 55 ns)</td>
<td>Eight banks of four chips. Bank <i>b</i>'s chip for lane <i>l</i> is U(12 + 4<i>b</i> + <i>l</i>): bank 0 is U12–U15, bank 7 is U40–U43.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fef08a;border:3px solid #a16207;border-radius:3px"></span></td>
<td><b>Boot ROM</b></td><td>U44–U47: 4 × SST39SF020A (256K × 8 flash, 70 ns)</td>
<td>The monitor, one chip per lane. Fitted on window 0's card only.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ede9fe;border:3px solid #6d28d9;border-radius:3px"></span></td>
<td><b>Decode</b></td><td>U1 GAL MSEL, U2 GAL MBANK, U11 74HCT138, U48 7406</td>
<td>Decides whether a cycle is for this card, picks the bank or the ROM, and answers with <code>-ACK</code>.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fce7f3;border:3px solid #be185d;border-radius:3px"></span></td>
<td><b>Strobes</b></td><td>U3 GAL MWE</td>
<td>Makes each lane's write strobe and the chips' read enable.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#f3f4f6;border:3px solid #4b5563;border-radius:3px"></span></td>
<td><b>Buffers</b></td><td>U4–U6: 3 × 74HCT541; U7–U10: 4 × 74HCT245</td>
<td>Copy the address from the bus to the chips, and pass the data between the bus and the chips.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ffedd5;border:3px solid #c2410c;border-radius:3px"></span></td>
<td><b>Jumpers</b></td><td>JP1–JP6; RN1 (10k × 8)</td>
<td>The card's window, the number of banks fitted, and whether it carries the ROM.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#eedfd0;border:3px solid #78350f;border-radius:3px"></span></td>
<td><b>Power</b></td><td>D1 POWER LED (green) and R1 1k; C1–C48 100 nF; C49 10 µF</td>
<td>Shows the card has +5 V; a bypass capacitor beside every chip.</td></tr>
</tbody>
</table>

**How it is laid out.** With the card standing in the machine, the bus connectors are along the bottom. The decode,
strobe and buffer chips sit in a strip just above them, so the bus signals have only a short way to go. Above that
strip, the memory chips stand in a grid: each **column** is one bank, bank 0 at the left and bank 7 to its right,
with the boot ROM as the last column on the right; each **row** is one byte lane, lane 0 lowest. So the 19 address
lines run straight along the rows past every chip, and each lane's eight data lines run along its own row. The six
jumpers are in the bottom right-hand corner, and the POWER LED is in the top left-hand corner.

## 4. The block diagram

![The block diagram: the bus connectors at the left; the address in blue into GAL MSEL, GAL MBANK, the
74HCT138 and the 74HCT541s; the data in green through the 74HCT245s; control in red: the strobes into GAL MWE, the
chip selects and -ACK](images/mem-card-block-diagram.svg)

The address is drawn in blue, the data in green and control in red, in every picture on this page. The drawing runs
left to right from the bus connectors, which on the card itself are along the bottom edge.

A cycle passes through the card in this order:

1. **Is it for this card?** GAL MSEL looks at the top eight address lines and the two window jumpers.
2. **Where on the card, and will the card answer?** GAL MBANK looks at the next address lines and the bank and ROM
   jumpers. If the address is in the ROM or in a fitted bank, it answers with `-ACK` and turns on the data buffers.
3. **Which chips?** The 74HCT138 turns the bank number into a select line for that bank's four chips (the ROM has a
   select line of its own from MBANK).
4. **Which byte inside the chips?** The address buffers pass the rest of the address to every chip.
5. **Read or write?** GAL MWE tells the chips to put out their data (a read) or to store it (a write), lane by lane.

Sections 5 to 7 take these one at a time.

## 5. Following an address

A physical address has 32 bits, `A31` down to `A0`. The bus carries only `A2`–`A31`: the bottom two bits pick a byte
inside a 32-bit word, and the byte enables do that job instead. The memory card cuts the rest into four fields:

![The 32 address bits of 0x0154_3210 written out, cut into the fields: must be 0, window, bank, word in the
bank, byte](images/mem-card-address-fields.svg)

| Bits | Field | Used by | Meaning |
|---|---|---|---|
| A31–A26 | must be 0 | GAL MSEL | memory is the bottom 64 MiB only |
| A25–A24 | window | GAL MSEL | must match the card's WIN jumpers |
| A23–A21 | bank | GAL MBANK, 74HCT138 | which 2 MiB bank (0–7) |
| A20–A2 | word in the bank | every chip, as MA0–MA18 | which of the bank's 524,288 words |
| A1–A0 | byte in the word | not on the bus | replaced by BE0–BE3 |

**A worked example.** Take a card jumpered for window 1 with four banks fitted, and let the CPU read the word at
physical address `0x0154_3210`.

![The read of 0x0154_3210 in five steps: the window (MSEL), the bank (MBANK), the chips (the 74HCT138), the word
(the 74HCT541s) and the data (MWE and the 74HCT245s)](images/mem-card-address-walk.svg)

1. **The window.** `A31`–`A26` are all 0, and `A25`–`A24` are `01`: window 1. The card's WIN jumpers say window 1
   (WIN1 fitted, WIN0 open: binary `01`), so GAL MSEL decides the cycle is for this card. Because it is a read
   (`-MRD` is low), it raises its output `CARDRD`.
2. **The bank.** `A23`–`A21` are `010`: bank 2. The card has four banks (0 to 3), so its BANKS jumpers are set to 3
   (binary `011`), and 2 is 3 or below: the bank is fitted. The address is not in window 0, so it cannot be the ROM.
   GAL MBANK raises `ACK`, and the 7406 pulls the bus line `-ACK` low: the card has answered.
3. **The chips.** The 74HCT138 turns bank 2 into its select line `BANK2_N`, and the four chips U20, U21, U22 and U23
   are selected.
4. **The word.** `A20`–`A2` are `0x050C84` as a 19-bit number. The 74HCT541s copy them onto `MA0`–`MA18`, so each
   of the four chips looks at its own byte number `0x50C84`.
5. **The data.** It is a read, so GAL MWE pulls every chip's `-OE` (output enable) low, and each chip puts out its
   byte. The 74HCT245s pass the four bytes onto `D0`–`D31`, one chip per lane. The MMU / data card takes the word
   from there.

Had the same card had only two banks (BANKS set to 1), bank 2 would not be fitted. MBANK would not raise `ACK`,
nothing would answer, and the CPU would get a bus error.

**Why the windows never overlap.** Only one card can have each window, so only one card can answer an address. Two
cards jumpered to the same window would both answer, and both would drive the data bus at once. Set every card to
its own window.

## 6. The jumpers

![The six jumpers JP1 to JP6 in a column at the right-hand edge of the card, set for window 0's card with two banks
and the ROM: WIN0, WIN1, BANKS1 and BANKS2 fitted, BANKS0 and ROMEN open](images/mem-card-jumpers.svg)

Each jumper connects its signal to ground. When it is off, a 10k resistor in RN1 pulls the signal up to +5 V
("pulled up": a resistor holds the line high whenever nothing else pulls it down). So **fitted reads 0 and open reads
1**.

| Jumper | Name | What it sets |
|---|---|---|
| JP1 | WIN0 | the window, bit 0 |
| JP2 | WIN1 | the window, bit 1 |
| JP3 | BANKS0 | the number of banks fitted, minus one: bit 0 |
| JP4 | BANKS1 | bit 1 |
| JP5 | BANKS2 | bit 2 |
| JP6 | ROMEN | open: this card has the boot ROM; fitted on every other card |

The window is a number from 0 to 3 in WIN1, WIN0; the bank count is a number from 0 to 7 in BANKS2, BANKS1, BANKS0,
one less than the number of banks. The "minus one" lets three jumpers count to eight banks, since a card with no
banks would be no use.

![Four example cards with their six jumpers drawn: a black link where a jumper is fitted, bare pins where it is
open](images/mem-card-jumper-examples.svg)

| The card | WIN1 | WIN0 | BANKS2 | BANKS1 | BANKS0 | ROMEN |
|---|---|---|---|---|---|---|
| Window 0, 2 banks (4 MiB), the ROM | fitted | fitted | fitted | fitted | open | open |
| Window 0, 8 banks (16 MiB), the ROM | fitted | fitted | open | open | open | open |
| Window 1, 4 banks (8 MiB) | fitted | open | fitted | open | open | fitted |
| Window 3, 1 bank (2 MiB) | open | open | fitted | fitted | fitted | fitted |

**What every machine needs.** Window 0's card must have the ROM chips fitted with ROMEN open, and at least bank 0:
the monitor keeps its stack at the top of the first 2 MiB, and the kernel is loaded at `0x0010_0000`, just above the
ROM. Because the ROM hides the first MiB, one bank gives only 1 MiB of usable RAM, and two give 3 MiB. Fit at least
two banks: the window system's test session stopped short with one bank when it was tried in the emulator
(2026-11-16).

## 7. Inside the card

### 7.1 Is the cycle for this card? GAL MSEL

MSEL (U1) has one question to answer. It raises `CARDRD` when all of these hold:

- `A31`–`A26` are all 0;
- `A25`–`A24` equal the WIN jumpers;
- `-MRD` is low (a read).

`CARDWR` is the same with `-MWR` (a write). Nothing else on the card looks at `A24`–`A31`.

### 7.2 Where, and will it answer? GAL MBANK

MBANK (U2) works out two things first, which the GAL uses inside itself:

- **`ROMR`**, "this is the ROM": ROMEN is open and `A23`–`A20` are all 0 (the first MiB of the window).
- **`FIT`**, "this bank is fitted": the bank number in `A23`–`A21` is equal to BANKS or below.

From those, and `CARDRD` and `CARDWR` from MSEL:

| The cycle | `ACK` (the card answers) | What is selected |
|---|---|---|
| a read of the ROM's first MiB | yes | the ROM chips (`ROMCSN` low) |
| a write to the ROM's first MiB | **no**: a bus error | nothing |
| a read or write of a fitted bank | yes | the bank decoder (`RAMENN` low), and so that bank's chips |
| anything in a bank that is not fitted | no: a bus error | nothing |
| a cycle for another card | no | nothing |

A name ending in `N` marks an active-low signal inside the card, as the dash does on the bus: `ROMCSN` low selects
the ROM chips.

MBANK also drives the four 74HCT245 data transceivers (a **transceiver** passes data in either direction, and can be
turned off). `XOEN` turns them on exactly when the card answers, so a card that is not answering never touches the
data bus. `DIRW` points them toward the chips for a write and toward the bus for a read. And it tells GAL MWE, with
`RAMWR`, that the cycle is a write to a fitted bank (section 7.4).

**The answer, `-ACK`.** The bus line `-ACK` is shared by every card. It is **open-drain**: any card can pull it low,
but none drives it high. A 1k resistor on the backplane pulls it up when nobody is pulling it down. The memory card
pulls it down through a 7406 (U48), an open-collector inverter that can sink 40 mA, plenty for the line's pull-up
and its wiring. The 7406 was chosen because its input reliably reads a GAL's high output as high.

### 7.3 Which bank? The 74HCT138

A 74HCT138 (U11) is a 3-to-8 decoder: three input lines choose which one of eight outputs goes low. Its inputs are
`A21`, `A22` and `A23`, and its outputs `BANK0_N` to `BANK7_N` are the eight banks' chip selects (a **chip select**
tells a chip "this cycle is for you"; a chip not selected ignores everything else). MBANK enables the decoder with
`RAMENN` only when a fitted bank is addressed, so for anything else no RAM chip is selected.

### 7.4 The strobes: GAL MWE

MWE (U3) makes:

- **`-WE` for each lane** (`WE0N` to `WE3N`): low when the cycle is a write to a fitted bank, the lane's byte enable
  is on, and `CLK` is low. Each lane has its own `-WE`, shared by the eight chips of that lane, one in each bank. Only
  the selected bank's chip in that lane stores the byte.
- **`-OE`** for every chip (`RDOEN`): low on a read of this card. Only the selected chips put out data.

**Why `-WE` waits for `CLK` low.** `CLK` is high in the first half of a bus cycle and low in the second. In the first
half the address and data are still arriving and settling. If `-WE` went low at once, a RAM chip might store a
byte at an address that was still changing. By waiting until `CLK` falls, half way through the cycle, MWE makes sure
the address and data have been steady for half a cycle before any chip stores anything.

### 7.5 The address buffers and the data transceivers

- **Three 74HCT541s** (U4–U6) copy `A2`–`A20` from the bus onto the card's own address lines `MA0`–`MA18`. A
  **buffer** like this repeats its inputs with fresh drive. Because of it, each address line on the bus feeds one or
  two chip inputs on this card (a buffer, and for `A20`–`A23` a GAL or the decoder), not the 36 memory chips. With
  four memory cards and the other cards on the bus, that keeps the load on each line small. The RAM chips use all 19 lines (2¹⁹ = 524,288 words of four bytes: 2 MiB per bank). The ROM chips
  use the lower 18 (262,144 words: 1 MiB).
- **Four 74HCT245s** (U7–U10), one per byte lane, connect the bus's `D0`–`D31` to the card's `MD0`–`MD31`. They are
  on only while the card answers.

### 7.6 The memory chips

Each RAM chip has 19 address pins (on `MA0`–`MA18`), eight data pins (on its lane's eight `MD` lines), and three
control pins: `-CE` from its bank's select, `-OE` from MWE's read enable, `-WE` from its lane's write strobe. The ROM
chips are wired the same way, except that `-CE` is `ROMCSN` and `-WE` is tied to +5 V, so a ROM chip can never be
written on the card. The ROM is programmed in a programmer, off the card.

## 8. A read and a write, in time

One bus cycle is one period of `CLK`: 333 ns at 3 MHz. `CLK` is high for the first half and low for the second.

Each picture below has a key along its bottom: a band is a value on a group of lines, a grey band is lines that are
changing and not yet valid, and a dashed middle line is lines that nobody drives.

![A read cycle: CLK; the address and byte enables valid by about 110 ns; -MRD low; -ACK and the chips' -OE low after
about 30 ns of decoding; the data on D0-D31 by about 200 ns, taken at the rising edge of CLK](images/mem-card-read-cycle.svg)

**A read** (the CPU loading data, or fetching an instruction):

1. From the start of the cycle, the MMU / data card puts the address, the byte enables and `-MRD` on the bus. Turning
   the virtual address into a physical one takes most of the first ≈ 110 ns.
2. MSEL and MBANK decode the address in about 30 ns (two GAL delays). `-ACK` goes low, a bank (or the ROM) is
   selected, `-OE` goes low and the 74HCT245s turn on toward the bus.
3. The RAM chips have their data out within 55 ns (the ROM within 70 ns). It crosses the 74HCT245s and is on `D0`–`D31`
   about 200 ns into the cycle.
4. The MMU / data card passes the data on to the CPU card, which takes it on the rising edge of `CLK` that ends the
   cycle, at 333 ns.

![A write cycle: CLK; the address and byte enables; -MWR low; the data from the start of the cycle; -ACK low after
decoding; each enabled lane's -WE low in CLK's second half, rising with CLK, when the RAM stores the
data](images/mem-card-write-cycle.svg)

**A write** (the CPU storing data):

1. From the start of the cycle the address, the byte enables, `-MWR` and the data are on the bus. For a byte or a
   halfword, the CPU card has already copied the data into every lane, so it is right whichever lanes the byte
   enables pick.
2. `-ACK` goes low as for a read; the 74HCT245s point toward the chips.
3. When `CLK` falls half way through, MWE pulls `-WE` low for each enabled lane.
4. `-WE` goes high again with `CLK`'s rising edge at the end of the cycle, and the RAM chips store the data at that
   moment. The bus keeps the data steady until just after the edge.

**No waiting.** A slow card can stretch a bus cycle by pulling another line, `-WAIT`. The memory card never needs it:
at 3 MHz the 55 ns RAM has more than 100 ns to spare, and the card has no `-WAIT` driver at all.

The CPU card can also run at 4 MHz (a jumper on that card; a 250 ns cycle). The design promises 3 MHz with every part
at its datasheet's slowest; 4 MHz is expected at the parts' typical speeds, and a simulation of the CPU, MMU / data,
memory and I/O cards at 4 MHz ran its test program correctly ([decisions](decisions.md), D74). Whether a given
machine runs at 4 MHz will be known only on the bench.

## 9. The bus signals the card uses

| Signal | Direction | What it does on this card |
|---|---|---|
| `A2`–`A31` | in | the address: `A24`–`A31` to MSEL, `A20`–`A23` to MBANK, `A21`–`A23` to the 74HCT138, `A2`–`A20` through the 74HCT541s to the chips |
| `D0`–`D31` | both | the data, through the 74HCT245s |
| `BE0`–`BE3` | in | which lanes a write stores (a read always puts out all four lanes; the MMU / data card takes the ones it wants) |
| `-MRD`, `-MWR` | in | a read or a write |
| `CLK` | in | the bus clock; `-WE` only while it is low |
| `-ACK` | out (open-drain) | "this card answers", through the 7406 |
| +5 V, ground | in | on every connector |

## 10. How it was checked

The card has not been built. Its design was checked in three ways (details on [the memory card](mem-card.md) §4):

- every output of the three GALs was checked against its specification for every combination of inputs;
- the netlist passed its electrical checks (every input driven, no two outputs fighting);
- the card was simulated gate by gate together with the CPU and MMU / data cards (`generators/sim_sys.py --mem`):
  the monitor was read out of its four ROM chips, the RAM was 32 simulated RAM chips, a write to the ROM gave a bus
  error, and the test programs ran with every instruction's result matching the two emulators. `make test` runs one
  of these programs.
