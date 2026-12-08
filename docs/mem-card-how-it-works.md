# Memory card: how it works

Each memory card holds up to 16 MiB of static RAM (memory that keeps what is written to it for as long as the power
is on, with no refreshing). One card in the machine also holds the 1 MiB boot ROM, the program the computer starts
from. Up to four memory cards share the bus, for up to 64 MiB in all. Six jumpers on each card set which part of
memory it answers for, how many of its RAM chips are fitted, and whether it carries the ROM.

The card never starts anything. It watches the bus, and when the address on it belongs to this card it answers: for a
read it puts the stored word on the data lines, for a write it stores the word that is on them. Three programmable
logic chips make every decision, and a whole read or write takes one tick of the bus clock.

This page explains the card with pictures, for a reader who has wired a few chips and knows hexadecimal but has never
seen the P32W. For every signal and the design's history, see the full description,
[Memory card: theory of operation](mem-card-theory.md). For a summary, the parts count and how the design was
checked, see [Memory card](mem-card.md). The netlist (the list of every part and every connection, from which the
schematic and the board are made) is produced by the program `generators/card_mem.py`.

**Status of the card (2 December 2026).** The design is finished and the board has been laid out and checked. No
board has been ordered or built: the designer has put the order on hold. Every time on this page is a design figure,
worked out from the parts' datasheets and a gate-by-gate simulation, not a measurement.

![The memory card standing in the machine, bus connectors J1, J2 and J3 at the bottom: eight columns of RAM chips
(banks 0 to 7) and a column of ROM chips, four rows (lanes 0 to 3), the logic chips in a strip above the connectors,
the jumpers at the bottom right, enlarged beside the card](images/mem-card-render-tinted.png)

*The card as it stands in the machine, its bus connectors at the bottom. Each column of big chips is a bank (2 MiB),
each row a byte lane (one of the four bytes of a 32-bit word); both are explained below. The key is at the bottom of
the picture.*

## 1. Where the card sits in the machine

The P32W is a 32-bit computer built from ordinary logic chips on large cards. Each card is 9U by 340 mm: 9U is a
standard card height in industrial card racks, 366.7 mm, and that edge, with the connectors on it, is the bottom of
the card as it stands. The cards stand in a **[backplane](backplane-how-it-works.md)**: a board that lies flat in the
frame and connects every card to the same set of wires. Those shared wires are the **bus**.

![The ten slots of the backplane with the cards standing in them: debug, CPU, MMU/data, two memory cards, I/O,
disk, video and two free slots; arrows show the MMU/data card driving the address, the memory cards listening to it
and answering, and the CPU card driving CLK; a small side view shows the cards standing edge-on, slot 0 at the
front](images/mem-card-in-the-machine.svg)

The cards that matter to the memory card are:

- **[The CPU card](cpu-card-how-it-works.md)** (slot 1) runs the program. It also makes the bus clock, `CLK`, for
  every card.
- **[The MMU/data card](mmu-card-how-it-works.md)** (slot 2) connects the CPU to the bus. The CPU works with
  *virtual* addresses, the ones a program sees; the MMU (memory management unit) turns each one into a *physical*
  address, the one that goes out on the bus. The MMU/data card then runs the bus cycle: it puts the address on the
  bus, says whether it is a read or a write, and moves the data.
- **The memory cards** (any of slots 3 to 9) only answer. They never start a bus cycle of their own. A card that only
  answers is called a **bus slave**; the card running the cycle is the **bus master**.
- **The other cards** ([I/O](io-card-how-it-works.md), [disk](disk-card-how-it-works.md),
  [video](video-card-how-it-works.md)) share the same bus. The disk card can also become a bus master and read or
  write memory on its own, without the CPU. This is called **DMA** (direct memory access). The
  [debug card](debug-card-how-it-works.md) in slot 0, the machine's built-in test bench, can become a bus master in
  the same way. The memory card answers any master exactly as it answers the MMU/data card.

A memory card works the same in any of slots 3 to 9: its jumpers, not its slot, decide which part of memory it holds.
Every card goes in with its parts facing slot 0, which is at the front of the frame.

**One program step, one bus cycle.** Say the CPU wants the instruction at some virtual address. The MMU/data card
turns that address into a physical one and puts it on the bus with the "read" signal. The memory card whose part of
memory that is answers, and puts the word on the data lines; the CPU card takes it at the end of the cycle. That is
one bus cycle, and it takes one tick of the clock. Every instruction fetch, every load and every store is one such
cycle.

**The bus connectors.** Each card has three 96-pin connectors (DIN 41612) along its bottom edge, named J1, J2 and J3.

| Connector | Carries | What the memory card uses |
|---|---|---|
| **J1** | the bus cycle: the address, the data, the byte enables, the strobes, `-ACK` | almost all of it |
| **J2** | the clock and the other control lines of the whole machine | only `CLK` |
| **J3** | the local link: wires between the CPU card and the MMU/data card, which the debug card can also reach (slots 0, 1 and 2 only) | only its power pins |

Every connector has power and ground pins too. Section 9 lists every bus signal the card uses.

**Words this page uses.**

- A **bus cycle** is one transfer on the bus: one read or one write. On the P32W it takes one period of `CLK`
  (one tick of the clock): 333 ns at the normal 3 MHz.
- A **strobe** is a signal that says "do it now". The bus has two for memory: `-MRD` goes low for a read and `-MWR`
  for a write. On the card, `-WE` (write enable) tells a RAM chip to store.
- A **byte lane** is one of the four 8-bit parts of the 32-bit data bus. Lane 0 is `D0`–`D7`, lane 1 `D8`–`D15`,
  lane 2 `D16`–`D23` and lane 3 `D24`–`D31`. The P32W is little-endian: the byte at the lowest address of a word
  (the address ending in binary `00`) travels in lane 0, the next byte in lane 1, and so on.
- A **byte enable** says which lanes a cycle uses. There is one per lane, `BE0` to `BE3`. A cycle that moves a byte
  turns on one of them; a halfword (16 bits), two; a word (32 bits), all four.
- A **bus error** is what the MMU/data card reports to the CPU when no card answers a cycle. The operating system
  then treats it as it treats any bad address: as an error in the program.
- The **monitor** is the start-up program in the boot ROM. It talks to the console (the terminal the operator types
  on) and loads the operating system, P32W Unix, from the disk. The operating system's core is the **kernel**.
- A **GAL** is a programmable logic chip (here the ATF22V10C). One GAL replaces a handful of gates; its logic is
  written as equations in the netlist, and section 7.1 shows one.

**Conventions.**

- A bus signal whose name starts with a dash, such as `-ACK`, is **active-low**: it means "yes" when it is low
  (0 V). "`-ACK` goes low" means "a card answers".
- Inside the card, a signal whose name ends in `N`, such as `ROMCSN` or `BANK2_N`, is active-low in the same way.
  The memory chips' own pins (`-CE`, `-OE`, `-WE`) keep the dash, as their datasheets write them.
- "Raises" a signal means drives it high.
- Numbers in hexadecimal are written `0x0100_0000`; the underscore only groups the digits in fours.
- **MiB** is a mebibyte, 1,048,576 bytes (2²⁰); 16 MiB is 16,777,216 bytes.
- A **jumper** is a small removable link on two pins. **Fitted** means the link is on; **open** means it is off.
  On this card **a fitted jumper reads 0 and an open one reads 1** (section 5 shows why).

## 2. What the card does

A 32-bit physical address can name 4 GiB, but only the bottom 64 MiB of that range is memory. Above it there is no
memory: the I/O, disk and video cards' registers are at the very top of the range, and an address in between gets no
answer. Those 64 MiB are four **windows** of 16 MiB, one for each memory card:

| Window | Physical addresses | Set by WIN1, WIN0 |
|---|---|---|
| 0 | `0x0000_0000` to `0x00FF_FFFF` | `00` |
| 1 | `0x0100_0000` to `0x01FF_FFFF` | `01` |
| 2 | `0x0200_0000` to `0x02FF_FFFF` | `10` |
| 3 | `0x0300_0000` to `0x03FF_FFFF` | `11` |

Inside its window, a card's RAM is eight **banks** of 2 MiB. A bank is four RAM chips, one for each byte lane;
together they hold one 32-bit word at each address. On the board a bank is a column of four chips.

![The bottom 64 MiB as four windows of 16 MiB, and window 0 enlarged into eight banks of 2 MiB: banks 0 and 1
fitted, banks 2 to 7 not fitted, the boot ROM in the first MiB of bank 0, the RAM from 0x0010_0000](images/mem-card-map.svg)

**Fitting the banks.** A card need not be full. The banks are fitted in order from bank 0, so a card holds any even
number of MiB from 2 to 16. The card answers only for addresses in the banks it has.

**The boot ROM.** When the P32W starts, the CPU begins at address 0. The memory at address 0 must therefore keep its
contents when the power is off, so window 0's card also carries the boot ROM: four flash chips (ROM chips that can be
rewritten in a programmer), one per lane, holding the monitor. The ROM takes the place of the first MiB of window 0.
The RAM chips for that MiB are still on the card, but that part of them can never be reached. The ROM can only be
read: a write to it gets no answer, and so ends in a bus error.

**When nothing answers.** An address in a bank that is not fitted, or in a window with no card, or above 64 MiB, gets
no answer, and the MMU/data card reports a bus error. This is not a fault: it is how the kernel finds out how much
memory is fitted. When the kernel starts, it writes a test pattern into each 2 MiB bank from 2 MiB up to 64 MiB and
reads it back (the first bank is always there). A bank is used if the write was answered and the pattern came back.
So nobody has to tell the software what is fitted, and the memory need not be one unbroken stretch: a card in
window 0 with two banks and a card in window 1 with four leave a gap between them, and that is fine. The full rule is
in [boot](boot.md), section 5.2.

## 3. The card at a glance

Each area of the card has a colour, used in the picture of the board at the top and in the block diagram below.

<table>
<thead><tr><th></th><th>Area</th><th>Parts</th><th>What it does</th></tr></thead>
<tbody>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ccfbf1;border:3px solid #0f766e;border-radius:3px"></span></td>
<td><b>RAM</b></td><td>U12–U43: 32 × AS6C4008 (static RAM, 512K × 8: 524,288 bytes each; data out within 55 ns)</td>
<td>Eight banks of four chips. Bank <i>b</i>'s chip for lane <i>n</i> is U(12 + 4<i>b</i> + <i>n</i>): bank 0 is U12–U15, bank 7 is U40–U43.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fef08a;border:3px solid #a16207;border-radius:3px"></span></td>
<td><b>Boot ROM</b></td><td>U44–U47: 4 × SST39SF020A (flash, 256K × 8; data out within 70 ns)</td>
<td>The monitor, one chip per lane. Fitted on window 0's card only.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ede9fe;border:3px solid #6d28d9;border-radius:3px"></span></td>
<td><b>Decode</b></td><td>U1 GAL MSEL; U2 GAL MBANK; U11 74F138 (3-to-8 decoder); U48 7406 (inverter that can only pull low)</td>
<td>MSEL: is the cycle for this card? MBANK: which bank or the ROM, and does the card answer? The 74F138 selects the bank's four chips; the 7406 puts the answer, <code>-ACK</code>, on the bus.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#fce7f3;border:3px solid #be185d;border-radius:3px"></span></td>
<td><b>Strobes</b></td><td>U3 GAL MWE</td>
<td>Makes each lane's write strobe and every chip's output enable.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#f3f4f6;border:3px solid #4b5563;border-radius:3px"></span></td>
<td><b>Buffers</b></td><td>U4–U6: 3 × 74HCT541 (address buffers); U7–U10: 4 × 74ACT245 (data buffers that pass data either way)</td>
<td>Copy the address from the bus to the chips, and pass the data between the bus and the chips.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#ffedd5;border:3px solid #c2410c;border-radius:3px"></span></td>
<td><b>Jumpers</b></td><td>JP1–JP6; RN1 (a resistor network: eight 10k resistors in one package)</td>
<td>The card's window, the number of banks fitted, and whether it carries the ROM.</td></tr>
<tr><td><span style="display:inline-block;width:1.2em;height:1.2em;background:#eedfd0;border:3px solid #78350f;border-radius:3px"></span></td>
<td><b>Power</b></td><td>D1 POWER LED (green) and R1 1k; C1–C48 100 nF; C49 10 µF</td>
<td>The LED shows the card has +5 V. A bypass capacitor (a small capacitor that steadies a chip's supply) stands beside each chip; C49 steadies the whole card's.</td></tr>
</tbody>
</table>

**How it is laid out.** With the card standing in the machine, the bus connectors are along the bottom. The decode,
strobe and buffer chips sit in a strip just above them, so the bus signals have only a short way to go. Above that
strip, the memory chips stand in a grid: each **column** is one bank, bank 0 at the left through bank 7, and the boot
ROM is the ninth column, at the right; each **row** is one byte lane, lane 0 lowest. Laid out this way, the 19
address lines can run straight along the rows, past every chip, and each lane's eight data lines run along its own
row. The six jumpers are in the bottom right-hand corner, and the POWER LED is in the top left-hand corner.

## 4. The block diagram

![The block diagram: the bus connectors at the left; the address in blue into GAL MSEL, GAL MBANK, the
74F138 and the 74HCT541s; the data in green through the 74ACT245s; control in red: the strobes into GAL MWE, the
chip selects and -ACK; crossings drawn as hops](images/mem-card-block-diagram.svg)

In the block diagram and the timing pictures the address is drawn in blue, the data in green and the control signals
in red. In the drawing the bus connectors are at the left and signals flow to the right; on the card itself the
connectors are along the bottom edge. Where two wires cross without joining, one hops over the other; a dot marks a
join.

A cycle passes through the card in this order:

1. **Is it for this card?** GAL MSEL looks at the top eight address lines and the two window jumpers.
2. **Which part of the card, and will the card answer?** GAL MBANK looks at the next address lines and the bank and
   ROM jumpers. For a read of the ROM, or a read or write in a fitted bank, it answers with `-ACK` and turns on the
   data buffers (a write to the ROM gets no answer).
3. **Which chips?** The 74F138 pulls low the select line of the addressed bank, and that bank's four chips are
   selected (the ROM has a select line of its own from MBANK).
4. **Which word inside the chips?** The address buffers pass the rest of the address to every chip.
5. **Read or write?** GAL MWE tells the chips to put out their data (a read) or to store it (a write), lane by lane.

Section 6 follows one address through these five steps; section 7 looks inside each chip.

## 5. The jumpers

![The six jumpers JP1 to JP6 in a column at the right-hand edge of the card, set for window 0's card with two banks
and the ROM: WIN0, WIN1, BANKS1 and BANKS2 fitted, BANKS0 and ROMEN open; and one jumper's circuit: a 10k resistor
from +5 V, the line to the GAL, the jumper to ground](images/mem-card-jumpers.svg)

Each jumper connects its line to ground. When the jumper is open, a 10k resistor in RN1 pulls the line up to +5 V
("pulled up": a resistor holds the line high whenever nothing else pulls it down). So **fitted reads 0 and open reads
1**.

| Jumper | Name | What it sets |
|---|---|---|
| JP1 | WIN0 | the window, bit 0 |
| JP2 | WIN1 | the window, bit 1 |
| JP3 | BANKS0 | the number of the highest bank fitted, bit 0 |
| JP4 | BANKS1 | the number of the highest bank fitted, bit 1 |
| JP5 | BANKS2 | the number of the highest bank fitted, bit 2 |
| JP6 | ROMEN | **open: this card has the boot ROM**; fitted on every other card |

WIN1 and WIN0 together are a two-bit number, the window (0 to 3). BANKS2, BANKS1 and BANKS0 together are a three-bit
number, BANKS: the number of the highest bank fitted (banks are numbered 0 to 7), which is one less than the number
of banks. Counting from 0 lets three jumpers cover one to eight banks; there is no setting for "no banks", because
such a card would be useless.

![Four example cards, each drawn as on the card with JP6 at the top: a black link where a jumper is fitted, bare
pins where it is open, and under each the reading in numbers: window 0 with 2 banks and the ROM (WIN 0, BANKS 1,
ROMEN 1); window 0 with 8 banks and the ROM (WIN 0, BANKS 7, ROMEN 1); window 1 with 4 banks (WIN 1, BANKS 3,
ROMEN 0); window 3 with 1 bank (WIN 3, BANKS 0, ROMEN 0)](images/mem-card-jumper-examples.svg)

**What every machine needs.** Fit at least two banks on window 0's card. That card must have the ROM chips fitted,
ROMEN open, and at least bank 0: the monitor keeps its stack and working space in the first bank, and the kernel is
loaded at `0x0010_0000`, just above the ROM. Because the ROM hides the first MiB, one bank gives only 1 MiB of usable
RAM, and two give 3 MiB. One bank is too little: in the P32W's software emulator (a program that behaves like the
machine, used to test the software before the hardware exists), the test of the window system (the graphical
desktop) stopped with one bank when it tried to start a new program, and ran to the end with two.

**When the jumpers are wrong.** Because open reads 1, **a card with no jumpers at all is set to window 3, eight banks,
and the ROM**. Fit every jumper the card needs before it goes in. What the wrong settings do:

- **Two cards set to the same window:** both answer every address in it, and both drive the data lines at once (two
  chips forcing the same wire to different levels): wrong data and wasted current. Give every card its own window.
- **ROMEN left open on a card without ROM chips:** the card treats the first MiB of its window as ROM. A read there
  gets an answer but no real data, and a write gets no answer. On window 0's card the machine cannot start. On any
  other card the kernel's memory test finds that the write in its first bank is a bus error, and leaves the whole
  bank (2 MiB) unused.
- **BANKS set higher than the banks fitted:** the card answers for banks that have no chips. The kernel's memory test
  finds that its pattern does not come back from them, and leaves them unused.

## 6. Following an address

A physical address has 32 bits, `A31` down to `A0`. The bus carries only `A2`–`A31`: the bottom two bits would pick
a byte inside a 32-bit word; on this bus the byte enables do that job instead. The memory card splits the bits it
gets into four fields, plus the two that the byte enables replace:

![The 32 address bits of 0x0154_3210 written out under their hex digits, split into the fields: must be 0 (A31-A26),
window (A25-A24), bank (A23-A21), word in the bank (A20-A2), and the byte (A1-A0, not on the bus); with each field's
value, meaning and the part of the card that uses it](images/mem-card-address-fields.svg)

`MA0`–`MA18` are the card's own address lines, a copy of `A2`–`A20` made by the address buffers (section 7.5).

**A worked example.** Take a card jumpered for window 1 with four banks fitted (BANKS = 3) and ROMEN fitted, and
suppose the CPU reads the word at physical address `0x0154_3210`.

![The block diagram again, with the values of the read of 0x0154_3210 written on the lines and the five steps
numbered: A24-A31 = 0x01, window 1; CARDRD high; A20-A23 = 0101, bank 2; ROMCSN high; ACK high and -ACK low; RAMENN
low; BANK2_N low, U20-U23 selected; MA = 0x50C84; RDOEN low; the word on D0-D31 by about 200
ns](images/mem-card-worked-example.svg)

1. **The window.** `A31`–`A26` are all 0, and `A25`–`A24` are `01`: window 1. The card's WIN jumpers say window 1
   (WIN1 fitted, which reads 0; WIN0 open, which reads 1: binary `01`), so GAL MSEL decides the cycle is for this
   card. Because it is a read (`-MRD` is low), it raises its output `CARDRD`.
2. **The bank.** `A23`–`A21` are `010`: bank 2. The card's BANKS jumpers are set to 3 (binary `011`), the number of
   its highest bank. Bank 2 is not above 3, so it is fitted. The card's ROMEN jumper is fitted, so there is no ROM on
   this card and `ROMCSN` stays high. GAL MBANK raises `ACK`, and the 7406 pulls the bus line `-ACK` low: the card
   has answered.
3. **The chips.** The 74F138 pulls bank 2's select line, `BANK2_N`, low, and the four chips U20, U21, U22 and U23
   are selected.
4. **The word.** Read as one 19-bit number, `A20`–`A2` are `0x50C84`. The 74HCT541s copy them onto `MA0`–`MA18`, so
   each of the four chips is pointed at its byte number `0x50C84` (of its 524,288).
5. **The data.** It is a read, so GAL MWE pulls every chip's `-OE` (output enable) low, and each selected chip puts
   out its byte. The four 74ACT245s, one for each lane, pass the four bytes onto `D0`–`D31`. The MMU/data card takes
   the word from there.

If the same card had only two banks (BANKS set to 1), bank 2 would not be fitted. MBANK would not raise `ACK`,
nothing would answer, and the CPU would get a bus error.

## 7. Inside the card

### 7.1 Is the cycle for this card? GAL MSEL

MSEL (U1) has one question to answer. It raises `CARDRD` when all of these hold:

- `A31`–`A26` are all 0;
- `A25`–`A24` equal the WIN jumpers;
- `-MRD` is low (a read).

Written as the GAL's equation, that is:

```
CARDRD = (A31..A26 == 000000) AND (A25..A24 == WIN1,WIN0) AND (-MRD is low)
```

`CARDWR` is made the same way, with `-MWR` (a write) in place of `-MRD`. Nothing else on the card looks at
`A24`–`A31`.

### 7.2 Which part, and will it answer? GAL MBANK

MBANK (U2) first works out two things for its own use; neither comes out on a pin:

- **`ROMR`**, "this is the ROM": ROMEN is open and `A23`–`A20` are all 0 (the first MiB of the window).
- **`FIT`**, "this bank is fitted": the bank number in `A23`–`A21` is not greater than BANKS.

The rule for the ROM is the ROMEN jumper and the address inside the window: MBANK never looks at the window number.
So the ROM appears in the first MiB of whatever window its card is set to, which is why only window 0's card may have
ROMEN open.

From those two, and from MSEL's `CARDRD` and `CARDWR`, it decides:

| The cycle (for this card's window) | `ACK` (the card answers) | What is selected |
|---|---|---|
| a read in the first MiB, on the card with ROMEN open | yes | the ROM chips (`ROMCSN` low) |
| a write in the first MiB, on the card with ROMEN open | **no**: a bus error | nothing |
| any other read or write in a fitted bank | yes | the bank decoder (`RAMENN` low), and so that bank's chips |
| anything in a bank that is not fitted | no: a bus error | nothing |
| an address outside this card's window | no (MSEL did not raise `CARDRD` or `CARDWR`) | nothing |

MBANK also switches the four 74ACT245 data buffers. `XOEN` turns them on only while the card is answering, so a card
that is not answering never touches the data bus. `DIRW` turns them to pass data from the bus to the chips for a
write, and from the chips to the bus for a read. MBANK's last output, `RAMWR`, tells GAL MWE that the cycle is a write
to a fitted bank (section 7.4).

**The answer, `-ACK`.** The bus line `-ACK` is shared by every card. It is **open-collector**: any card can pull it
low, but none drives it high. A 1k resistor on the backplane pulls it up when nobody is pulling it down. (Open-drain
is the same idea in a different kind of transistor; this page uses one name, open-collector.) The memory card pulls
`-ACK` down through a 7406 (U48), an inverter whose output can only pull down. It can pull 40 mA to ground, far more
than the 5 mA that flows through the 1k pull-up. A 7406 is used because it reliably reads a GAL's high output as
high; the more usual 74HC05 needs a higher voltage than a GAL promises.

### 7.3 Which bank? The 74F138

A 74F138 (U11) is a 3-to-8 decoder: three input lines choose which one of eight outputs goes low. Its inputs are
`A21`, `A22` and `A23`, and its outputs `BANK0_N` to `BANK7_N` are the eight banks' chip selects (a **chip select**
tells a chip "this cycle is for you"; a chip not selected ignores everything else). MBANK enables the decoder with
`RAMENN` only when a fitted bank is addressed, so for anything else no RAM chip is selected.

### 7.4 The strobes: GAL MWE

MWE (U3) makes two kinds of signal for the memory chips:

- **A write strobe for each lane**, `WE0N` to `WE3N`, which goes to the chips' `-WE` pins. It is low only when all
  three are true: the cycle is a write to a fitted bank (`RAMWR`), the lane's byte enable is high, and `CLK` is low.
  Each lane has its own write strobe, which goes to all eight chips of that lane (one chip in each bank). Only the
  chip whose bank is selected stores the byte.
- **The read enable**, `RDOEN`, which goes to every chip's `-OE` (output enable) pin. It is low on a read of this card
  (`CARDRD`). Only the selected chips put out data. A read always puts out all four lanes; the MMU/data card takes
  the ones it wants.

![The 32 RAM chips as they stand on the card, bank 2's column and lane 0's row marked: BANK2_N goes to the four chips
of the column, MD0-MD7 and WE0N to the eight chips of the row, MA0-MA18 and RDOEN to every chip; U20, where they
cross, is the one chip that takes part in lane 0 of a cycle in bank 2; and U20's pins](images/mem-card-one-bank.svg)

**Why the write strobe waits for `CLK` low.** `CLK` is high in the first half of a bus cycle and low in the second.
The address, the byte enables, the strobe and the data reach the bus together, about 110 ns into the cycle (section
8), and the card's decoding follows them. If `-WE` went low at the very start of the cycle, a RAM chip might store a
byte at an address that was still changing. By waiting until `CLK` falls, halfway through the cycle at 167 ns, MWE
makes sure the address and data have been steady for about 60 ns before `-WE` goes low, and they stay steady for the
whole second half, until the chip stores the byte as `-WE` rises at the end of the cycle.

### 7.5 The address buffers and the data buffers

- **Three 74HCT541s** (U4–U6) copy `A2`–`A20` from the bus onto the card's own address lines `MA0`–`MA18`. A
  **buffer** copies each input to an output that is strong enough to feed many chips. Every chip input connected to a
  wire makes that wire a little slower and harder to drive; thanks to the buffers, each address line on the bus is
  connected to one or two chip inputs on this card, not to all 36 memory chips. (`A2`–`A19` feed a buffer only;
  `A20` a buffer and MBANK; `A21`–`A23` MBANK and the 74F138; `A24`–`A31` MSEL only.)
- The RAM chips use all 19 lines: 2¹⁹ = 524,288 addresses, and four chips of one byte each at every address make
  2 MiB per bank. The ROM chips use the lower 18: 262,144 addresses, 1 MiB.
- **Four 74ACT245s** (U7–U10), one per byte lane, connect the bus's `D0`–`D31` to the card's own data lines
  `MD0`–`MD31`. They are switched on only while the card is answering.

### 7.6 The memory chips

Each RAM chip has 19 address pins (on `MA0`–`MA18`), eight data pins (on its lane's eight `MD` lines), and three
control pins: `-CE` (chip enable, the chip-select pin) from its bank's select line, `-OE` from `RDOEN`, and `-WE` from
its lane's write strobe. The ROM chips are wired the same way, except that `-CE` is `ROMCSN` and `-WE` is tied to
+5 V, so the ROM cannot be changed while it is in the machine. To change the monitor, the four chips are taken out
and written in a separate chip programmer.

## 8. A read and a write, in time

One bus cycle is one period of `CLK`: 333 ns at 3 MHz. Each picture below has a key along the bottom. A band stands
for a group of lines carrying a value. A grey band means the lines are still changing. A dashed line means nobody is
driving them. The ticks along the bottom are the times the text gives.

![A read cycle: CLK; the address, byte enables and -MRD valid from about 110 ns; -ACK and the chips' -OE low at
about 140 ns after about 30 ns of decoding; the data on D0-D31 by about 200 ns; at the rising edge of CLK that ends
the cycle, at 333 ns, the MMU/data card checks -ACK and the CPU card takes the data](images/mem-card-read-cycle.svg)

**A read** (the CPU loading data, or fetching an instruction):

1. The MMU/data card needs about 110 ns to turn the virtual address into a physical one. Then the address, the byte
   enables and `-MRD` reach the bus together.
2. MSEL and MBANK decode the address in about 30 ns (two GAL delays). `-ACK` goes low, `-OE` goes low and the
   74ACT245s turn on toward the bus; through the 74F138 the bank's four chips are selected (or, through `ROMCSN`,
   the ROM).
3. The RAM chips put out their data within 55 ns of being selected with a steady address (the ROM within 70 ns). It
   passes through the 74ACT245s and is on `D0`–`D31` by about 200 ns into the cycle.
4. At the rising edge of `CLK` that ends the cycle, at 333 ns, two things happen. The MMU/data card looks at `-ACK`:
   if it is still high, no card answered and the cycle is a bus error. And the CPU card takes the data, which the
   MMU/data card has passed on to it.

While the address settles, for a few nanoseconds around 110 ns, a card's decoding can follow lines that are still
changing, and `-ACK` or a chip select may flicker. Nothing is stored in a read, and nobody looks at `-ACK` until the
end of the cycle, so this does no harm; in a write, the strobe that stores waits for the second half (section 7.4).

![A write cycle: CLK; the address, byte enables, -MWR and the data valid from about 110 ns; -ACK low after decoding;
each enabled lane's -WE low in CLK's second half, about 60 ns after the address is valid, rising with CLK at 333 ns,
when the RAM stores the data and the MMU/data card checks -ACK](images/mem-card-write-cycle.svg)

**A write** (the CPU storing data):

1. As in a read, the address, the byte enables and `-MWR` reach the bus at about 110 ns, and with them the data: the
   MMU/data card puts the CPU's value on `D0`–`D31`. For a byte or a halfword, the CPU card has already repeated the
   value in every lane, so the right bytes are there in whichever lanes the byte enables select. (A byte at an
   address ending in binary `01`, for example, travels in lane 1, with `BE1` high.)
2. `-ACK` goes low as it does for a read. The 74ACT245s are turned to pass data from the bus to the chips.
3. When `CLK` falls, halfway through the cycle, MWE pulls `-WE` low for each enabled lane.
4. At the rising edge of `CLK` that ends the cycle, `-WE` goes high again and the RAM chips store the data; the
   MMU/data card looks at `-ACK` as in a read. The bus keeps the address and the data steady until just after this
   edge.

**No waiting.** A slow card can stretch a bus cycle by pulling another line, `-WAIT`, low. The memory card
is designed not to need it: at 3 MHz, with parts of typical speed, the 55 ns RAM has time to spare, and the card has
no `-WAIT` driver at all. Whether a read is in time with every part as slow as its datasheet allows is being checked
again (section 11).

## 9. The bus signals the card uses

| Signal | Connector | Direction | What it does on this card |
|---|---|---|---|
| `A2`–`A31` | J1 | in | the address: `A24`–`A31` to MSEL; `A20`–`A23` to MBANK; `A21`–`A23` also to the 74F138; `A2`–`A20` through the 74HCT541s to the chips |
| `D0`–`D31` | J1 | both | the data, through the 74ACT245s |
| `BE0`–`BE3` | J1 | in | which lanes a write stores (a read always puts out all four lanes; the MMU/data card takes the ones it wants) |
| `-MRD`, `-MWR` | J1 | in | a read or a write |
| `-ACK` | J1 | out (open-collector) | "this card answers", through the 7406 |
| `CLK` | J2 | in | the bus clock; the card makes `-WE` only while `CLK` is low |
| +5 V, ground | J1, J2, J3 | in | on every connector |

## 10. How it was checked

The design was checked in three ways (details on [Memory card](mem-card.md), section 4):

- every output of the three GALs was checked against its specification for every combination of inputs;
- the netlist passed its electrical checks (every input driven, no two outputs fighting);
- the card was simulated gate by gate together with the CPU and MMU/data cards (`generators/sim_sys.py --mem`). The
  simulated CPU read the monitor out of four simulated ROM chips and used 32 simulated RAM chips; a write to the ROM
  gave a bus error; and the test programs ran with every instruction's result the same as in the P32W's two software
  emulators (programs that behave like the machine). The project's standard test run, `make test`, includes one of
  these programs.

## 11. What is not yet confirmed

- **Nothing has been measured.** The card has not been built; every time on this page is a design figure.
- **Hold times.** The timing check does not look at how long a signal stays steady after a clock edge (the hold
  time), because the datasheets of most of these chips give no minimum delays. The write depends on the address and
  data staying steady just past the edge that ends the cycle; the design expects it, and only a built card can show
  it.
- **3 MHz with every part at its slowest** is being checked again (since 2026-12-08). The timing program reported
  every path in time, but it times only the latest-arriving path into each line, and the I/O card's slower reads hid
  this card's. Timed on their own, with every part at its datasheet maximum, a read from this card reaches the bus's
  data lines about 70 ns before the cycle ends, where the MMU/data card and the CPU card need about 97 ns. With typical
  parts the read is in time with room to spare.
- **4 MHz.** The CPU card has a jumper for 4 MHz (a 250 ns cycle). At the parts' typical speeds the design is
  expected to work there, and a simulation of the CPU, MMU/data, memory and I/O cards at 4 MHz ran its test program
  correctly; but with every part at its slowest the design is promised only at 3 MHz. Whether a given machine runs at
  4 MHz will be known only on the bench.
  *Corrected 2026-12-08 (D157): the timing pass now times every path; with every part at its slowest, 182 endpoints fail at 3 MHz, up to 88 ns late (memory reads, mostly the fetch), and the fastest such clock is 2.37 MHz. With typical parts 3 MHz passes; 4 MHz does not (16.5 ns short). Ken chose faster parts on the read path (D162): with them 3 MHz passes at worst case again, with 3% in hand, and 4 MHz with typical parts, with 14% in hand.*
