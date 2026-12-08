# A front panel for P32W: design note

**Status:** DECIDED, not yet designed (2026-12-03, D156). No board, no
netlist, nothing changed in the machine. Ken answered every question of
§10 on 2026-12-03, and asked first of all that **the machine works
without the panel card** (§1a).  Ken, 2026-12-03: "Remember no cards are
ordered so bus changes are possible, I do want to create a card to interface
to a classic minicomuter front panel". Asked by the Product Manager:
- the panel is **our own new panel**, a classic lights-and-switches panel
  designed for P32W (not a DEC original, not a PiDP);
- it must **examine registers, show address and data, examine and deposit,
  run, halt and step, load and boot**.

The design has two boards joined by one ribbon cable:
- **the panel interface card**, a P32W card in its own slot, slot P (§5);
- **the panel board**, the lamps and switches, mounted in the rack as a
  3U 19-inch panel.

## 1. The answer in short

- **Registers are reached by a console mode in the microcode, plus a console
  program in the boot ROM.** This is how the LSI-11 and the VAX did it. The
  HALT switch asks the CPU to stop at the next instruction boundary. The
  microcode then saves the PC and r1 in two spare register-file slots and
  enters the boot ROM at address 0, in supervisor mode with interrupts off.
  The console program saves every register to a small RAM on the interface
  card, then serves the panel's switches.
  - EXAMINE and DEPOSIT are ordinary loads and stores, to memory or to the
    saved registers.
  - CONTINUE puts the registers back and runs a new instruction, `CRET`.
  - STEP is CONTINUE with HALT still up: one instruction runs, then the CPU
    is back in console mode.
- **There is no new path into the CPU card's register file and no change to
  the datapath.** The CPU card changes only in GAL equations, a few pins and
  two resistors. The microcode gains a 4-word sequence, an instruction and
  two control registers.
- **The panel shows the bus while the machine runs.** The interface card
  latches the address and data of every completed bus cycle, as a logic
  analyser does, and the lamps show the latest one. In console mode the
  lamps show what the console program puts there.
- **The panel has a slot of its own, slot P** (Ken, 2026-12-03: "It is ok
  to modify bus, have a special slot for panel"). **Slot 3 becomes slot P**
  (Ken: "keep 10 slots, reduce number of general purpose by 1 slot"). It is
  a fourth drop on J3, the CPU's local link, beside slots 0, 1 and 2.
  - Four private lines run there on J3's spare pins: `-CONREQ`, `-CONMODE`,
    `-CPUHOLD` and `-PANELIN`. J2's 19 spare pins stay free.
  - From J3 the panel can also show R, the CPU's internal result bus, every
    microcycle: the PDP-11/70's DATA PATHS display.
  - The backplane keeps its size and 10 positions; J3 reaches one more of
    them. It is held, not bought. With a panel, six general slots remain (4–9);
    without one, slot 3 takes a general card (§1a). The DIN 96
    tester (Y69) is not affected (§5).
- **RESET from the panel pulls `PWROK` low**, the way the debug card's MRES
  does (D136): no new line.
- **The panel has 75 lamps and 42 levers** (MEM added, Ken, 2026-12-04), and is driven over a 16-way
  ribbon by shift registers at 1 MHz.
- **Parts:** about 74 ICs on the interface card (a DMA master too) and about 17 on the panel
  board (§9).

## 1a. Without the panel (Ken, 2026-12-03)

Ken, 2026-12-03: "I do want to be sure system will be able to operate
without panel card installed". With no panel card in slot 3:
- **The CPU card's 10k pull-ups hold `-CONREQ` and `-PANELIN` high.** The
  CPU never enters console mode, and nothing waits for a panel.
- **HALT stops the clock as it does today,** because `-PANELIN` is high
  (§3.3). The monitor's `q`, the kernel's `halt` and the emulators behave
  as now.
- **`-CONMODE` and `-CPUHOLD`** are driven by the CPU card and simply have
  no reader.
- **Nothing answers in device window 4.** The kernel finds cards by their
  ID (architecture §4), so an empty window is skipped as it is today. The
  console program is reached only through console mode, which cannot
  happen.
- **Slot 3 takes a general card** (Ken, 2026-12-03), so the machine keeps
  seven general slots, 3–9, as today. That card must leave J3's signal
  pins unconnected, C28 above all: a card that grounded C28 would read as
  a panel. That is checked on every card's netlist and kept by a test in
  `make test` (§9).
- **The tests:** the gate-level CPU card runs the test programs with the
  four lines left at their pull-ups, and must give the same state and
  cycle count as now.

## 2. Ways to reach the registers

The CPU's registers are 32 words of fast SRAM inside the CPU card (D58).
Only the microcode addresses them, through the register-address muxes from
IR fields or a constant. Nothing on the bus can read them.

| Way | What it takes | Verdict |
|---|---|---|
| **A. The debug card's path** | With a CPU card in, the debug card may only listen, or borrow the bus by DMA (D102). DMA reaches memory, not registers. In LISTEN it sees R on J3, so a register's value shows only when the program happens to move it. Slot 0 is the debug card's anyway. | **No.** It cannot examine on demand, and cannot deposit at all. |
| **B. A hardware port into the register file** | A third address source into the register file's muxes, a 32-bit path out to the bus and in from it, and 37 or more lines. A panel slot (§5) could carry the lines, but the CPU card would still need about 15 more ICs on its busiest part, and the register file's timing (D72) would change. | **No.** It costs too much for what it gives. |
| **C. Microcode console mode and a ROM console program** | GAL equations and microcode on the CPU card, four private lines to the panel slot, and about 1.5 KiB of console code in the boot ROM. Every examine and deposit is an ordinary instruction. | **Decided** (Ken, 2026-12-03). |

## 3. Console mode (way C)

### 3.1 What the CPU does

**Entering.** `-CONREQ` (from the HALT switch) is checked at every
instruction boundary. That is the same place interrupts are checked
(microarch §5), but `-CONREQ` does not depend on IE and comes before any
interrupt. When `-CONREQ` is low and the CPU is not already in console mode,
the next microaddress is a new internal sequence, **CONSOLE**, of 4
microcycles:

| Step | Word | Effect |
|---|---|---|
| 0 | A = PC, ALU PASSA | |
| 1 | R = ALU → register 30 (**CPC**); A = r1, ALU PASSA | the address of the next instruction saved |
| 2 | R = ALU → register 29 (**CR1**) | r1 saved, so the ROM has a free register |
| 3 | R = 0 → PC and MAR; MODE = **CONENTER**; END | into the boot ROM at 0 |

- Registers 29 and 30 are unused today. 28 is the r0 sink and 20–27 are
  the microcode's scratch registers; only T0 is used, by `SWAP`.
- MODE has two free codes, which become **CONENTER** and **CONEXIT**.
- GAL STATUS gains three bits:
  - **CON**, "in console mode";
  - **CS** and **CIE**, copies of S and IE taken at CONENTER.
- CONENTER sets CON, takes the copies, sets S = 1 (supervisor, so the MMU
  does not translate) and IE = 0. PS and PIE are not touched.
- Nothing else in the program's state changes: EPC, CAUSE, BADADDR, VBR,
  IMASK and the TLB stay as they were. A HALT while the kernel is in the
  middle of a trap handler can therefore be CONTINUEd safely.

**WAIT.** A `-CONREQ` ends a WAIT the way a pending interrupt does (GAL
EVENTS' WAITHOLD), so an idle kernel can be halted.

**Leaving: a new privileged instruction, `CRET`** (format N), 2
microcycles:
- PC and MAR ← CPC; r1 ← CR1;
- MODE = **CONEXIT**: S ← CS, IE ← CIE, CON ← 0, and the **CSTEP** flag is
  set.

(As built, no CSTEP flag is needed: console mode is entered only with CON
clear as the cycle began, and CON is still set through `CRET`'s last
word, so `CRET`'s own END never enters it; §6a.) CSTEP stops console mode
from being entered again at the boundary straight after `CRET`. It is cleared at the next END. So with HALT still up, exactly
one instruction runs and then the CPU is back in console mode: that is
**STEP**. This follows the interrupt shadow's rule (D20, "one more
instruction always runs").

- An interrupt pending at that boundary is taken first, so the one
  instruction stepped is the handler's first. The PDP-11 behaves the same
  way. A STEP with interrupts masked is the console program's choice: it
  can clear the saved CIE.

**The two new control registers.** `MFCR` and `MTCR` reach **CPC** and
**CR1** through the CR table, so the console program can read and
deposit the PC and r1. STATUS shows CON, CS and CIE in bits that are spare
today.

### 3.2 What the console program does (boot ROM)

The program lives beside the monitor in the boot ROM.
- **Size:** the monitor is under 2 KiB of the 1 MiB ROM, and the console
  program adds about 1.5 KiB.
- **Telling a console entry from reset:** both start at address 0, so the
  ROM's first words read STATUS. With CON set it is a console entry; with
  CON clear it is a reset. Reset clears CON, as GAL STATUS clears every bit
  at power-up.

1. **Save.** r1 is free (its value is in CR1). The program points r1 at the
   panel card's RAM, at a fixed address (window 4), and stores everything
   there:
   - r2–r15 (r15 is the supervisor SP);
   - by `MFCR`: CR1, CPC, USP, EPC, CAUSE, BADADDR and VBR.

   It never writes the machine's memory. The kernel lives in the low
   megabytes, so a save area there would corrupt what CONTINUE goes back to.
   That is why the RAM is on the panel card (§6).
2. **Guard.** It sets VBR to its own trap handler and its SP to the panel
   card's RAM. An EXAMINE of an address where nothing answers then traps
   to the console, which lights the ERROR lamp, instead of reaching the
   kernel's handler.
3. **Serve the panel.** It reads the switches from the card, acts on each
   press and writes the lamps (§4).
4. **CONTINUE.** It restores VBR, EPC, CAUSE, BADADDR, USP, CPC and CR1
   with `MTCR`, and r2–r15 with loads; the save area's pointer is in r1.
   Then `CRET` reloads r1 from CR1 and starts the program.

The console program runs entirely from ROM. If the machine's RAM is
broken, the console still works, and EXAMINE and DEPOSIT can be used to
find out what is wrong.

### 3.3 The HALT instruction: into console mode (Ken, 2026-12-03)

Today `HALT` latches HALTED on the CPU card and stops the clock until
RESET (cpu-card-theory §16). The monitor's `q` and the kernel's `halt`
end with it, and the emulators end a run on it. There are two options:
- **(a) Keep it.** The panel's HALT lamp lights, and only RESET leaves it.
  The registers after a halt are lost.
- **(b) Make HALT enter console mode** when a panel card is in (`-PANELIN`, §5.1; the
  PDP-11's way). The registers can then be examined after any halt or
  crash. With no panel in, HALT stops the clock as today, by wiring. The emulators keep ending a run on HALT, since they have no
  panel.

**Decided: (b)** (Ken, 2026-12-03: "HALT into console"). Examining the
registers after a program halts is the main thing a panel is for. The cost
is a microcode word and the `-PANELIN` test in GAL PANEL.

## 4. What the panel does

| Control | Kind | What it does |
|---|---|---|
| **SR 31–0** | 32 toggles, in 8 groups of 4 (hexadecimal, alternate colours) | the switch register: an address, a register number or data |
| **HALT / RUN** | toggle, labelled at both ends | HALT holds `-CONREQ` low: the CPU stops at the next instruction and enters console mode |
| **MEM / REG** | toggle, labelled at both ends | whether LOAD ADDR, EXAM and DEP address memory or a register (below) |
| **LOAD ADDR** | momentary | the address (or register number) ← SR |
| **EXAM / DEP** | one spring-return lever, as on DEC panels (Ken, 2026-12-03): lifted EXAM, pressed DEP | EXAM: read the word there and show it; a repeated EXAM steps to the next word (+4) or register (+1). DEP: write SR there; a repeated DEP steps first, as on the PDP-11 |
| **CONT** | momentary | console only: CONTINUE (`CRET`). With HALT up this is STEP |
| **STEP** | momentary | one instruction, then console mode again: CONT with HALT up. STEP needs HALT up; at RUN it is CONT (decided while building, 2026-12-03, to keep the interface card simple) |
| **START** | momentary | CPC ← the loaded address, the saved registers cleared, S = 1, IE = 0; then CONTINUE |
| **BOOT** | momentary | runs the monitor's `b` (boot from CompactFlash), as from the console |
| **DISPLAY BUS / PATHS** | toggle, labelled at both ends | while running: the lamps show the bus cycles (BUS) or R on the local link (PATHS, §5.2) |
| **RESET** | momentary; works only with HALT / RUN at HALT (Ken, 2026-12-03) | pulls `PWROK` low through the interface card: the whole machine resets, as the CPU card's RESET does |

- **Register numbers (MEM / REG at REG):** 0–15 are r0–r15. r15 is the
  program's own: the USP if it was in user mode, the SSP if in supervisor
  mode. After them come 16 PC, 17 STATUS (S, IE, PS, PIE as the program
  had them), 18 EPC, 19 CAUSE, 20 BADADDR, 21 VBR, 22 USP and 23 SSP.
  - Depositing r0 does nothing.
  - Depositing PC sets CPC.
  - Depositing STATUS sets what CONTINUE restores.
- **The lamps:**

| Lamps | Count | Running | In console mode |
|---|---|---|---|
| **ADDRESS 31–0** | 32 | BUS: the latest completed bus cycle's address; PATHS: RDST, MEM and the step | the address or register number being examined |
| **DATA 31–0** | 32 | BUS: that cycle's data (read or written); PATHS: R | the word examined or deposited |
| **POWER** | 1 | +5 V (D76's POWER LED on every card) | the same |
| **RUN** | 1 | the CPU committing (`-CPUHOLD` high) and not in console mode | off |
| **CONSOLE** | 1 | off | `-CONMODE` low |
| **HALT** | 1 | lit while HALT is up and the CPU has not yet stopped | lit |
| **KERNEL / USER** | 2 | the CPU's mode, from `SUPER` on J3 (Ken, 2026-12-03): a busy machine lights both | the halted program's mode |
| **READ / WRITE** | 2 | the kind of cycle shown | the kind of the last examine or deposit |
| **MEM** | 1 | lit while examining memory (MEMVIEW, after LOAD ADDR, EXAM or DEP) | the address lamps hold a memory address: REG off (Ken, 2026-12-04: "add the MEM lamp") |
| **REG** | 1 | off | the address lamps hold a register number |
| **ERROR** | 1 | off | the last examine or deposit found nothing there (BUSERROR) |

That is **75 lamps and 42 levers**. MEM and REG are one or the other whenever the
lamps show the console's registers, so the panel always says what the
ADDRESS lamps hold. RUN goes dark while the kernel idles
in WAIT, which is the classic look.

**While running, the lamps are a sample.** The lamps are refreshed about
12,000 times a second, while the bus completes 3 million cycles a second.
So the lamps show a fresh cycle at each refresh, and a busy loop shows as
a steady glow over the bits it uses.

## 5. The bus: a panel slot (Ken, 2026-12-03)

Ken, 2026-12-03: "It is ok to modify bus, have a special slot for panel".

**Slot P** is slot 3 (§5.3). It carries:
- **J1 and J2** as every slot does: the bus cycle, for the listener and the
  console RAM, and `PWROK` for RESET;
- **J3**, the local link, as a **fourth drop** beside slots 0, 1 and 2.

### 5.1 The private lines, on J3's spare pins

J3 has six spare pins, C25–C30 (B28 and B30 are already `-CPUIN` and
`-MMUIN`, D102). They join slots 0, 1, 2 and now 3. Four of them are used,
two stay spare:

| Pin | Line | Driven by | Read by | Pull-up |
|---|---|---|---|---|
| J3 C25 | **`-CONREQ`** | the panel card (open drain, 7406) | the CPU card: a GAL input, synchronised by a register | 10k on the CPU card |
| J3 C26 | **`-CONMODE`** | the CPU card: GAL STATUS' CON, inverted | the panel card (the CONSOLE lamp) | 10k on the panel card, so it reads high with no CPU card |
| J3 C27 | **`-CPUHOLD`** | the CPU card: the signal behind its RUN LED (HOLD: STALL, WAITHOLD, HALTED, the RUN / STEP switch at STEP) | the panel card (the RUN lamp) | 10k on the panel card |
| J3 C28 | **`-PANELIN`** | the panel card ties it to ground, as `-CPUIN` is tied (D102) | the CPU card: HALT goes to console mode only when a panel is in (§3.3 (b)) | 10k on the CPU card |

What the private lines give over bused J2 pins:
- **Only the CPU card and the panel can drive them.** No other card can
  hold the CPU in console mode by a fault.
- **The CPU card knows by wiring whether a panel is in** (`-PANELIN`).
  Option (b) of §3.3 then needs no test in software.
- **The debug card in slot 0 already samples every J3 line.** If its
  spare inputs reach these pins it can capture the panel's lines too;
  whether they do is to check on its netlist.

### 5.2 What the panel shows from J3

The panel card latches the local link the way the debug card does in
LISTEN, through one 74HCT load per line:
- R (`LR0–31`), and with it RDST and MEM, at each `CCLK`;
- a lamp selector (§4) then gives a third running display, **DATA PATHS**:
  R in every microcycle, what passes between the register file, the ALU,
  MAR and MDR. Classic panels such as the PDP-11/70 had it.

### 5.3 Where slot P goes: slot 3 (Ken, 2026-12-03)

Ken, 2026-12-03: "keep 10 slots, reduce number of general purpose by 1
slot". J3 must stay short (D99, backplane.md §2.2), so slot P belongs
beside slots 0–2. The backplane is 477 × 394.7 mm, with 10 positions
38.1 mm apart. The two ways that were weighed:

| Way | The backplane | The machine |
|---|---|---|
| **(i) An eleventh position**, between slot 2 and slot 3; slots 3–9 move one pitch further back | 38.1 mm wider: about 515 × 394.7 mm. JLCPCB's largest 6-layer board must be checked for this. The cage needs 11 card guides | still 7 general slots: four memory cards, disk, I/O and video all fit |
| **(ii) Slot 3 becomes slot P** | the same size; J3 extended by one pitch | 6 general slots: one memory card fewer (48 MiB), or no video card |

**Decided: (ii).** The backplane keeps its size, and slot 3 is the
panel's. What follows:
- **With a panel, six general slots, 4–9.** Seven cards no longer fit
  at once: four memory cards, disk and I/O (no video); or three memory
  cards (48 MiB), disk, I/O and video. Without a panel, slot 3 is a
  general slot again and all seven fit. The kernel and the address map do not change:
  cards are placed by jumpers, not slots (D52).
- **J3 reaches slot 3:** one pitch (38.1 mm) more of the local link.
- **The radial pair `-BREQ3` / `-BGNT3`** is the panel's DMA request
  (§5.5), or the general card's in slot 3 when there is no panel. The
  arbiter does not change.
- **Slot 3 is the panel's, or a general card's when there is no panel**
  (Ken, 2026-12-03). The backplane's silk marks it `3 / PANEL`. The general
  cards use J3 for power only (bus.md), so in slot 3 they meet the local
  link on pins they leave unconnected. Every card's netlist is checked for
  this, and a test keeps it so (§1a).

### 5.4 What the change costs

- **The backplane is regenerated.** Its size and positions stay; J3's
  tracks run on to slot 3. It is held at JLCPCB (uploaded 2026-12-01, not
  bought), so it would be generated again, routed again and checked again (pcb-check, the timing with its tracks). The order
  files already uploaded would be replaced.
- **J3's fourth load.** R and the J3 control lines carry one more HCT
  input and a longer track to slot P. The timing analysis (D71) must run
  again with the new track lengths. The debug card's third drop passed in
  the same way.
- **`generators/p32bus.py`:** slot P, the four J3 names, the slot table.
- **The DIN 96 shorts tester, Rev 1 (Y69, ordered): not affected in
  hardware.** It tests one connector of a bare board for pins joined to
  each other. On the backplane, the new J3 lines join slots, not pins of
  one connector. The panel card's `-PANELIN` tied to ground is a join to
  ground on that card, like `-CPUIN` on the CPU card, which the tester
  already allows. Testing the panel card's own connectors would need a
  new connector type in the tester's firmware, on one of its spare levers
  (din96-tester.md); its hardware does not change.
- **`PWROK`** (J2 A6): the interface card's RESET pulls it low through an
  open-drain gate, beside the debug card's MRES (D136) and the supervisor
  (D78). It is a new driver on an existing line.
### 5.5 On the bus

- **The panel card is also a plain bus slave,** in device window 4
  (`0xFFFF_C000`), which was free: D101 left the debug card without bus
  registers. Its card ID is **5**: 4 stays the debug card's (D101), and
  1–3 are the I/O, disk and video cards. The window is fixed, not
  jumpered, because the ROM's console program must find the panel's RAM
  before it has a free register to search with.
- **It is also a bus master, for EXAMINE and DEPOSIT while running** (Ken,
  2026-12-03). Slot 3's radial pair `-BREQ3` / `-BGNT3` asks the arbiter
  for the bus, so no arbiter change is needed. With HALT / RUN at RUN and
  MEM / REG at MEM:
  - LOAD ADDR, EXAM and DEP work on memory by DMA, one bus cycle each,
    stolen between the CPU's cycles. The debug card's DMA works the same
    way (GAL DBSEQ, D50).
  - Registers still need console mode: EXAM with REG at RUN lights ERROR.
  - In console mode the console program does EXAMINE and DEPOSIT, as in §3.

## 6. The panel interface card

A 9U × 340 mm card (D49), 6 layers (D77), all through-hole (D21), in slot P
(§5).

| Block | Parts | ICs |
|---|---|---|
| **Bus slave**: window 4 decode, `-ACK`, register selects | 2 GALs (ATF22V10C), D through 4 × 74HCT245 | 6 |
| **Console RAM**: the save area and the console's stack, 4 KiB used | 4 × CY7C199 (or AS7C256C, the debug card's drop-in), one per byte lane | 4 |
| **Bus listener**: the address and data of each completed cycle | 8 × 74HCT574 (A2–A31 with READ and WRITE; D0–31), clocked by a GAL at the end of a cycle with `-ACK` | 9 |
| **Path listener** (§5.2): R, RDST, MEM and the step at `CCLK`, one HCT load per J3 line | 4 × 74HCT574 for R, 1 for RDST, MEM and the step | 5 |
| **Display choice**: lamp bus from the bus listener, the path listener or the console registers | the GAL that clocks the listener, with DISPLAY and `-CONMODE` | — |
| **Console lamp registers**: ADDRESS, DATA, status, written by the console program | 9 × 74HCT574 | 9 |
| **Lamp chain**: 72 bits loaded from a lamp bus, shifted out to the panel | 9 × 74HCT165. The listener's 574s or the console's 574s drive the lamp bus by their 3-state outputs, chosen by `-CONMODE` | 9 |
| **Switch chain**: 48 bits shifted in from the panel, read by the CPU | 6 × 74HCT595 (their 3-state outputs on D when read) | 6 |
| **Scan**: its own 4 MHz oscillator, so the panel keeps working while the clock is stepped (D76); 1 MHz shift clock; a handshake so a read never sees half a scan | oscillator, GAL SCAN, 2 × 74HCT161 | 4 |
| **Cable and lines**: drivers with 100 Ω series resistors, a Schmitt receiver, open drain for `-CONREQ`, `PWROK`, `-ACK` | 74HCT244, 74HCT14, 7406 | 3 |
| **Front edge** (D48) | the cable header (a 16-way shrouded right-angle box header, pointing out), POWER, CONSOLE and HALT LEDs with labels | — |

| **DMA master** (§5.5): EXAMINE and DEPOSIT while running | 8 × 74HCT161 (the address, loaded from SR, +4 on a repeat); 4 × 74HCT541 onto A2–A31; a 74HCT541 for BE0–3 and the strobes; GAL PDMA (request, grant, one cycle, `-WAIT`, BUSERROR); the data out from SR's 595s, in to the DATA lamp registers | 14 |

**About 74 ICs, 6 of them GALs.** (`-PANELIN` is a pin tied to ground, no part.)
- **Current:** about 0.45 A. The RAMs are selected only on a console
  access.
- **HALT:** HALT on the panel reaches `-CONREQ` through the switch chain,
  about 0.1 ms late, which is nothing to a person. The 7406 also needs a
  "panel present" bit from the scan: a missing or unplugged cable reads as
  all switches off, so it cannot hold HALT by mistake.

## 6a. As built (stage 3, 2026-12-04)

The netlists: `generators/card_panel.py` (the interface card),
`generators/card_fpanel.py` (the panel board), `generators/p32panel.py`
(the two chains' order and the cable, which both take). Every GAL is
checked exhaustively against its specification, every netlist
electrically, and `generators/check_panel_chain.py` follows both chains
through the two netlists as wired.

**The interface card: 88 ICs, 10 GALs.**

| Block | Parts |
|---|---|
| Bus buffers | 6 × 74HCT541 (A2–A31, BE0–3, the strobes, CLK, `-RES`, `-BGNT`, `-ACK`, `-WAIT`; J3's `-CONMODE`, `-CPUHOLD`, `SUPER`) |
| Window 4 and the registers | 2 × 74HCT688 (A16–A31 from the bus), GALs PSEL (window), PREG (registers, the ID, `-ACK`), PSTB (transceivers, the registers' clocks), PRAM (the RAM's strobes); a 74HC05 (`-ACK`, `-WAIT`, `-CONREQ`, PWROK) |
| Console RAM and the card bus | 4 × CY7C199 (offsets 000–EFF), 4 × 74HCT245, 4 × 10k pull-down networks |
| Console registers | 8 × 74HCT161 (ADDRESS: a counter, for the DMA's +4), 4 × 74HCT541 onto the lamp bus, 4 × 74HCT574 (DATA) |
| DMA master | GALs PCMD (the levers' commands while running), PDMA (the bus cycle), PSTAT (the status lamps, MEMVIEW); a 74HCT574 taking the levers at CLK; 5 × 74HCT541 (A2–A31, BE, the strobes) |
| Listeners | bus: 8 × 74HCT574 and a 74HCT74 (READ, WRITE); local link: 6 × 74HCT574 (R; RSRC, RDST, MEM, SIZE, PCINC, MARPC, MARINC, LOCKREQ on ADDRESS 0–15) |
| The scan | a 4 MHz oscillator, GAL PSCAN, 4 × 74HCT161 (the frame's period; the frames), 10 × 74HCT165 (the lamps), 6 × 74HCT595 (the levers), GALs PSW (the levers' lines, RUN, HALT and CONSOLE lamps) and PDISP (the lamp bus's source, the mode and READ / WRITE lamps), a 74HCT541 (SW's button bits) |
| The cable | a 74HCT244 (SCK, LAMP LATCH, SWITCH LOAD, LAMP DATA, 100 Ω each; CCLK for the path listener), a 74HCT14 (SWITCH DATA, inverted: on is 1) |

**The registers** (window 4, `0xFFFF_C000`):

| Offset | Register |
|---|---|
| 000–EFF | the console RAM: words, halfwords, bytes |
| F00 | SR, read: the 32 switch-register levers |
| F04 | SW, read: bit 0 HALT, 1 REG, 2 PATHS; bits 8–14 LOAD ADDR, EXAM, DEP, CONT, STEP, START, BOOT, 1 while held |
| F08 / F0C | LAMPA / LAMPD, write: the ADDRESS and DATA lamps in console mode |
| F10 | LAMPS, write: bit 0 READ, 1 WRITE, 2 REG, 3 ERROR, 4 KERNEL, 5 USER |
| FF0, FF1, FF4 | the ID (5), the revision (0), the interrupt status word (0) |

A write to SR or SW is taken and ignored; the lamp registers are not read
back (no `-ACK`, a bus error, in the emulators too).

**Choices made while building:**
- **The levers are debounced on the card.** The scan runs a frame every
  82 µs (12,200 a second), but the switch latch is taken only every 256th
  frame, 21 ms apart: a lever that bounces is read before or after, never
  twice. HALT and RESET reach `-CONREQ` and PWROK from the latch, so only
  with the panel's PRES bit (wired to ground on the panel: no cable, no
  HALT).
- **SW shows the levers held, not presses latched.** The console program
  takes a press as a bit come on since its last read (`V_SW` in the save
  area; on entry it reads SW first, so a STEP still held is not a second
  press). The emulators model a press as held until the console has read
  SW once.
- **KERNEL and USER in console mode** come from LAMPS bits 4 and 5, which
  the console writes from the saved STATUS: console mode itself is always
  in kernel mode. While running they come from `SUPER`.
- **While running, LOAD ADDR, EXAM and DEP** (MEM / REG at MEM) work by
  DMA on slot 3's `-BREQ3` / `-BGNT3`: LOAD ADDR loads the counter from
  SR; a repeated EXAM or DEP steps it by 4 first; the cycle has a wait
  state of its own (the card's `-WAIT` in its first clock), and `-ACK` is
  taken at its end (none: ERROR). The lamps then show the counter and the
  word (MEMVIEW) until CONT, or until console mode. EXAM or DEP at REG
  light ERROR. At RUN the other levers do nothing.
- **For time.** The window's decode takes A12–A31 from the bus directly,
  for `-ACK`'s sake (so those lines have two loads from this card, the
  decode's and the listener's buffer), and `-ACK` goes out by a 74HC05.
  Every register's clock on the card is low in the bus clock's second half
  and rises at its end, as the memory card's `-WE`, from the bus's own CLK
  (GALs PRAM and PSTB). The card bus faces the card except in a read of
  the window or a DEP, so a write's data needs no turn.
- **The bus listener** takes the address, data and kind at the end of each
  clock of a cycle some card acknowledged: the last, the cycle's end,
  stays. The path listener takes R and the microword's fields at each
  `CCLK`.

**The panel board: 18 ICs, 74 lamps, 42 levers** (75 with MEM, §7a). Ten TPIC6B595s (each
lamp a 3 mm LED from +5 V through 680 Ω, an isolated network a TPIC), six
74HCT165s with 10k pull-ups (a lever that is on joins its input to
ground), a 74HCT14 (SCK, LAMP LATCH and SWITCH LOAD each through two
Schmitt gates: a ringing edge must not shift twice), a 74HCT244 (LAMP DATA
in, SWITCH DATA out through 100 Ω), 10k pull-downs on the cable's inputs.
POWER is lit from +5 V, as on every card. The levers' footprints
(1MS1T1B1M2QES, 100SP4T1B1M2QE) are to be drawn with the layout.

**Current:** the interface card with its panel, 1.13 A typical, 2.75 A at
most (docs/power-budget.md); the ten GALs are 0.85 A of the typical.

**Timing** (docs/timing.md) with the card in slot 3: 0 failing paths in
the machine (its worst case unchanged, 40.4 ns, 3.09 MHz) and in a run of
its own DMA cycles (191 ns). Two exceptions, each argued in
`p32timing_config.py`: the address counter's carry (it counts once a
press), and a read of the card (nothing on the card takes its card bus
then).

**At gate level** (`generators/sim_panel.py`, in `make test`): the card
and its panel joined by their cable, the bus around them a script (the
debounce divider shortened): the console's lamps, the levers, SR, SW, the
ID, the RAM, both listeners, and LOAD ADDR, EXAM, EXAM again (+4), DEP and
EXAM at REG by DMA. The CPU card's console logic (GALs CONSOLE and
CONREQ) at gate level: `con_test`, against both emulators.

**The whole console path at gate level** (`generators/sim_console.py`, in
`make test`, about 6 minutes; Ken, 2026-12-05): the CPU card, the MMU /
data card, this card in slot 3 and the panel board on its cable, joined as
the backplane and the ribbon join them; only memory and the boot ROM are
the bus model. The ROM's console is worked from the panel's levers by
`panel.fp` (deposit, START with HALT up, examine, continue, halt, deposit a
register, continue to the program's HALT), the lamps read at the TPIC6B595s.
Compared with p32emu and p32uemu: every instruction outside the console's
idle reads of SW, and every lamp line in console mode. Two things differ,
and why is in the script's text: the idle reads (a lever is a level seen
through the frame latch, not a pulse at an instruction boundary), and a
halt from the panel lands where the latch took HALT (p32emu is given the N
that stops it there). The debounce is shortened as in `sim_panel.py`.

The emulators match the hardware on two points this run found (Ken,
2026-12-06: "Yes, match hardware"), now compared exactly:
- **Power-on with HALT up** enters console mode as the reset sequence ends,
  before the ROM's first instruction: CPC 0, CR1 0, ADDRESS 00000000. The
  emulators take the `-FP` / `-DP` script's lines up to its first wait at
  power-on (the levers as they stand, the debug card's lines as it holds
  them), not at the first instruction boundary, which ran one instruction
  first (CPC 4).
- **The HALT lamp** is lit whenever the machine is in console mode (GAL
  PSW's HALTL, section 4), in the `-FL` line too, not only while the lever
  is up.

**Not yet:** the layouts (stage 4).

## 7. The panel board

**Size.** It is a 3U 19-inch panel (132.5 × 482.6 mm front plate). The
board is **447 × 120 mm** (Ken, 2026-12-03) and is the panel's face (§7,
silkscreen). The width works out as:

| Section | Width |
|---|---|
| 32 SR toggles at 9 mm pitch, with 3 mm more between the groups of four | 309 mm |
| A gap | 8 mm |
| 10 function levers (HALT/RUN, MEM/REG, PATHS/BUS, LOAD ADDR, EXAM/DEP, CONT, STEP, START, BOOT, RESET) at **12 mm** (Ken, 2026-12-03), so their labels run across and read upright | 120 mm |
| Edges, 5 mm each | 10 mm |
| **Total** | **447 mm** |

A standard 19-inch rack's opening is not a limit (Ken, 2026-12-03: "Dont
worry about rack size, i will build custom mounts if required"), so nothing
is squeezed to fit one. The eleven status lamps sit over the function levers
at 10.8 mm (§7a).

```
 ┌────────────────────────────────────────────────────────────────────────────────────┐
 │ P32W  cottageworker.com   POWER RUN CONSOLE HALT KERNEL USER READ WRITE MEM REG ERROR│
 │ DATA     ●●●● ●●●● ●●●● ●●●● ●●●● ●●●● ●●●● ●●●●                                   │
 │ ADDRESS  ●●●● ●●●● ●●●● ●●●● ●●●● ●●●● ●●●● ●●●●                                   │
 │          ┃┃┃┃ ┃┃┃┃ ┃┃┃┃ ┃┃┃┃ ┃┃┃┃ ┃┃┃┃ ┃┃┃┃ ┃┃┃┃    ┃    ┃    ┃ ┃ ┃ ┃ ┃ ┃ ┃ ┃      │
 │          31 ......................................0  HALT REG PATH LD EX CO ST SA BT RS│
 │                                                      RUN  MEM BUS  AD DP NT EP RT OT ET│
 └────────────────────────────────────────────────────────────────────────────────────┘
```

| Part | Count |
|---|---|
| 3 mm LEDs: red for ADDRESS and DATA, green for POWER and RUN, amber for the rest | 75 |
| TPIC6B595N power shift registers (DIP-20, open-drain sinks), one per 8 lamps: 10, six outputs spare | 10 |
| Isolated resistor networks, 8 × 680 Ω (about 5 mA a lamp; 0.37 A with everything lit) | 10 |
| Levers (the PM's parts check, 2026-12-03): 35 on-on Dailywell 1MS1T1B1M2QES on the CPU card's M9040P footprint (the 32 SR levers, HALT/RUN, MEM/REG, PATHS/BUS); 7 spring-return (on)-off-(on) E-Switch 100SP4T1B1M2QE, the same part for every momentary lever (Ken): EXAM/DEP uses both throws, the other six one. Pins 4.70 mm apart as M9040P's; holes 1.85 mm (§7a) | 42 |
| 74HCT165 for the switches | 6 |
| 10k bussed networks: the switches' pull-ups | 6 |
| 74HCT14 receiver, 74HCT244 for the returning data | 2 |
| 16-way shrouded box header at the back; bypass capacitors (0.1-inch lead spacing, the 2026-11-07 rule) and a 47 µF bulk capacitor | — |

**About 18 ICs.** It is all through-hole (D21).

**The cable:** 16-way IDC ribbon, 0.1 inch, up to about 1.5 m. Its
conductors:

| Conductors | Use |
|---|---|
| 3 | +5 V |
| 6 | ground, alternating with the signals |
| 5 | SCK, LAMP LATCH, SWITCH LOAD, LAMP DATA, SWITCH DATA |
| 2 | spare |

The panel takes its power from the machine through the cable, at most
0.5 A over three conductors.

**Silkscreen.** Every lamp and switch is labelled, and each toggle at both
ends (HALT / RUN, MEM / REG; D48). The board carries its name, revision
and `cottageworker.com`.
- **The interface card** stands in the bus like any card, so its text is
  at KiCad angle 270 (the 2026-11-18 rule).
- **The panel board is the panel's face** (Ken, 2026-12-03): black solder
  mask with a white legend, and no metal plate. It does not stand in the
  bus, so its text reads upright as it hangs in the rack, at **KiCad angle
  0**. That is the "connector down" rule's exception for this board.
- **The panel board has 2 layers** (Ken, 2026-12-03), an exception to D77
  for this board only. The interface card has 6.
- **Lamps:** red ADDRESS and DATA, green POWER and RUN, amber for the
  rest, all 3 mm. **Switches:** miniature bat toggles at a 9 mm pitch.
  **SR and lamps in hexadecimal groups of 4**, alternating colours (Ken,
  2026-12-03).

## 7a. As placed (stage 4, 2026-12-04)

**The levers' footprints** (`generators/gen_footprints.py`):
`SW_Toggle_SPDT_M9040P` for the 35 on-on levers (System-5's M9040P pads
and 3D model), and `SW_Toggle_SPDT_E-Switch_100SP` for the 7 momentary
ones: three pins 4.70 mm apart, 1.85 mm holes, from E-Switch's 100 Series
data sheet (2025-11-04, page 8, "M2 SPDT PCB mount"; downloaded with Ken's
OK, kept in private-resources). The data sheet gives no body outline: 13.2
× 7.2 mm is scaled from its drawing, so a real part is to be checked
against the 1:1 print (`hardware/front-panel/kicad/front-panel-levers-1to1.pdf`)
before the board is ordered (Ken, 2026-12-04). Each lever is placed so that
up joins its common to pin 1.

**The panel board** (`generators/p32fpanel_pcb.py`):
- The face (F) carries the lamps and levers; everything else lies on the
  back (B) in three rows between them, each part near what it serves. Its
  solder joints show on the face between the lamps and the levers (Ken:
  "accept"). References and values are on the back's silkscreen (Ken:
  "refs on the back are fine").
- **The MEM lamp** (Ken, 2026-12-04): one of the six spare TPIC drains;
  on the interface card GAL PDISP lights it (`MEML`) while the lamps show
  the console's registers and REG is off. No register bit and no software
  change. The status lamps go to **10.8 mm** so that eleven fit.
- **Four M3 mounting holes** (Ken: "M3 is fine"): 3.2 mm, not plated, at
  each corner 4.5 mm in from both edges; no copper within 3 mm of a
  hole's centre (a 6 mm screw head, and 1 mm more).
- **Reference blocks on the face** (Ken, 2026-12-04: "add 1 through 4"):
  the register numbers for EXAM at REG (§4), under the status lamps; the
  PATHS display's fields (RSRC, RDST, MEM, SIZE, PCINC, MARPC, MARINC,
  LOCK) under ADDRESS 15–0, and DATA = R; the STATUS bits and CAUSE codes
  along the top; the procedures (examine, deposit, start, step, continue,
  what needs HALT) along the bottom; DISPLAY under the PATHS / BUS lever.

**The tester** (Ken, 2026-12-04: "the tester on stripboard"):
`tools/panel-tester/`, an Arduino Nano that runs the interface card's frame
on the ribbon, to test the panel board on its own: lamp walk, rows, all on,
and lever echo. Its tables come from `p32panel.py`; `make test` runs the
sketch against a model of the panel's chains.

## 8. Sharing control with the CPU card and the debug card

Every existing control stays where it is (D76: "keep controls on the
cards"). The panel adds to them and replaces none.

| Control | Where | How it meets the panel |
|---|---|---|
| **RESET** (CPU card button), MRES (debug card), panel RESET | each pulls `PWROK` low or works through it (D136) | any one resets everything; they only add together |
| **RUN / STEP switch, STEP button, INSTR / MICRO** (CPU card, D17) | GAL PANEL's `HOLD` | at STEP, the clock commits only on the CPU card's STEP presses, whatever the panel does. The panel's RUN lamp goes out (`-CPUHOLD`), and CONT or STEP from the panel advance only as those presses allow. Use the panel with this switch at RUN |
| **CLOCK switch and CLOCK STEP** (CPU card, D76), **XCLK** (debug card) | the CPU's oscillator | the panel's own scan clock runs on regardless. Console mode works at any clock speed, even one phase per press, just slowly |
| **HALT instruction** | GAL PANEL's HALTED | §3.3: lamp only (a), or console mode (b) |
| **Debug card DMA** (DRIVE) | the arbiter | it works in console mode too, so a program can be loaded by the debug card while the panel holds the CPU |
| **Debug card capture** (LISTEN) | — | the debug card captures J3 C25–C28 (Ken, 2026-12-03): four of its nine spare capture bits (167 of 176 used) |

## 8a. The debug card as a software panel (Ken, 2026-12-03)

Ken asked whether the debug card can do what the panel does, from the Mac:
"yes, add it to the plan"; and with the panel card in too: "ok, add that
to the plan too".

What it does already: it shows every bus cycle (better than the lamps),
examines and deposits memory by DMA, loads programs, resets the machine
(MRES) and stops or steps the clock (D76). What it adds:
- **It drives `-CONREQ`** (J3 C25) by an open-drain gate and a control bit,
  and `-PANELIN` (C28) when the host wants HALT to enter console mode with
  no panel card in. Either the panel's HALT or the debug card halts the
  machine; it runs again only when both let go.
- **The save area and a command word.** With a panel card in, the console
  program keeps the registers in the card's RAM as now, which the debug
  card reaches by DMA at its bus address. With none, it uses one 4 KiB page
  of the machine's memory, which the kernel leaves out of its free frames.
  The console polls the panel's buttons and a command word in the save
  area each pass, so CONT, STEP, START and BOOT come from either side.
- **`tools/dbgcard.py`** gains EXAMINE and DEPOSIT of registers and memory,
  HALT, STEP, CONT, START and BOOT; the browser's debugger page may draw
  the panel.
- The panel's RESET stays at HALT only; the debug card's MRES works at any
  time, as now.

**As built (stage 2, 2026-12-04):**
- **The save area.** The console saves the registers at `CONPAGE`
  (`0x001F_E000`, the page below the monitor's line buffer's) first in any
  case, since it finds the panel card by reading its ID and an empty window
  traps (which would change EPC, CAUSE, BADADDR, PS and PIE). With the card
  in it copies them to the card's RAM. `CONPAGE + 0xF20` (C_AREA) holds the
  save area in use, so the debug card knows where to look. The kernel never
  hands out `CONPAGE` (`kernel/vm.c`, `CONPAGE` in `p32.h`).
- **The command word and the handshake**, at the save area: `0x88` V_CMD
  (1 CONT, 2 START at V_ADDR `0x80`, 3 BOOT; the console clears it when it
  takes it), `0x8C` V_COUNT (console entries, counted), `0x90` V_STATE (1
  while the console waits with the registers saved, written last; 0 before
  CRET). STEP is CONT with `-CONREQ` held low: the next entry ends it.
- **The debug card (Rev 2)**: register `4F`, a 74HCT74 (bit 0 `-CONREQ`,
  bit 1 `-PANELIN`), through the second interrupt 7406's two spare gates,
  cleared by `CRESN` and in LISTEN; the four lines sampled in slice 10's
  spare bits (171 lines). The firmware's `CON [v]`. Rev 1's files, built
  and held, are not changed: Rev 2's board files come with the layouts.
- **`tools/dbgcard.py panel`** `halt | run | panelin on|off | regs | reg NAME
  [HEX] | step [N] | cont | start ADDR | boot`; memory by its `read` and
  `write`, as before.
- **Tested:** the emulators' `-DP SCRIPT` (the debug card, no panel card)
  beside `-FP`; `softpanel` and `bothpanels` in `make test`, both emulators
  identical; the firmware's `CON` at gate level (`sim_dbgfw.py alone`);
  `tools/test_dbgcard_panel.py`, the Mac's side of the protocol. The CPU
  card's side at gate level: `con_test` (stage 3, §6a).

## 9. What changes, card by card

| Board | Change | State |
|---|---|---|
| **CPU card** (Rev as held) | Inputs: `-CONREQ` into the boundary logic (GAL EVENTS and NEXT: the CONSOLE sequence, before interrupts; a WAIT wake), synchronised in a spare register bit. GAL STATUS: CON, CS, CIE, CSTEP and the MODE codes CONENTER and CONEXIT. Outputs: `-CONMODE` and `-CPUHOLD`. Input `-PANELIN`. Four J3 pins (C25–C28) and two 10k. **To check when built:** pins on those GALs; if one is full, one more GAL (196 ICs) | held, being reworked for D150's silk; a re-route of these few nets |
| **Microcode and ISA** | ISEQ CONSOLE (4 words); `CRET` (privileged, format N; an unused opcode from `p32isa.py`); CRs CPC and CR1 in the CR table; HALT's word into console mode when `-PANELIN` is low | software: `p32isa.py`, the assembler, both emulators, the gate-level sim, `make test` |
| **Boot ROM** | the console program beside the monitor | software |
| **Bus generator** | `p32bus.py`: slot P; J3 C25–C28 named | — |
| **Backplane** | slot 3 becomes slot P (§5.3): J3 to it, its silk PANEL; generated, routed and checked again; size and 10 positions kept | held: the uploaded files replaced |
| **MMU / data, memory, I/O, disk, video** | none | — |
| **Debug card** | captures J3 C25–C28 in four spare capture bits (171 of 176); its netlist, firmware and `tools/dbgcard.py` trace names, and its board re-routed for four nets | held, routed: re-routed and checked again |
| **DIN 96 tester (Y69)** | none | ordered |
| **New: panel interface card** (slot 3) | about 74 ICs, a DMA master | to design |
| **New: panel board** | about 18 ICs, 75 lamps, 42 levers; 447 × 120 mm, 2 layers | to design |
| **Every general card** | none; a test that its J3 signal pins are unconnected, so it may sit in slot 3 (§1a) | test only |

**The emulators.** `p32emu` and `p32uemu` gain the console mode and a
panel model, so the console program is tested in `make test` like the
monitor (a recorded session of presses and lamps). The emulator's
debugger page draws the panel as well: lamps you watch, switches you
click (as built, 2026-12-06: `python3 tools/p32dbg --panel`, below).

**The panel in the debugger (2026-12-06; Ken: "can you update the web
based emulator to include the front panel").** `tools/p32dbg --panel`
fits the card in either emulator (`-FPI`: the card with no script) and
draws its face on the page as `p32fpanel_pcb.py` places it: DATA over
ADDRESS over the 32 SR levers, the eleven status lamps over the ten
function levers. Click a lever, or type SR in hex. The lamps are those of
§4, sampled at each look (ten a second while running): in console mode
the console's; running, the latest bus cycle (BUS) or R and the last
microword's fields (PATHS, p32uemu only: p32emu has no microcycles). The
debug server's `panel` command (`emulator/p32dbg.h`) sets the levers and
reports the lamps; the debugger's `panel` command does the same in
scripts. Not modelled there: EXAM and DEP while running (the card's DMA,
tested at gate level by `sim_panel.py`), RUN dark in WAIT, the debounce.
`make test` runs a recorded panel session in both emulators and the page's
calls (`tools/p32dbg/tests`).

## 10. Ken's answers (2026-12-03)

| Question | Answer |
|---|---|
| Working without the panel | required: §1a |
| How the registers are reached | console mode in the microcode and a ROM console program (§3) |
| HALT | into console mode when a panel is in; as today without one |
| The panel's slot | slot 3; the backplane keeps its 10 positions |
| Slot 3 with no panel | takes a general card (7 general slots) |
| The private lines | J3 C25–C28: `-CONREQ`, `-CONMODE`, `-CPUHOLD`, `-PANELIN` |
| Mounting | a 3U 19-inch rack panel, about 437 × 120 mm, on a 16-way ribbon |
| The panel's face | the PCB itself: black mask, white legend, text at angle 0 as mounted |
| The panel's layers | 2 (an exception to D77); the interface card 6 |
| Grouping | hexadecimal, groups of 4 |
| RESET's guard | works only at HALT |
| Lamps | red ADDRESS and DATA, green POWER and RUN, amber the rest |
| Switches | miniature bat toggles |
| Extras | both: the debug card captures the four lines; DMA EXAMINE and DEPOSIT while running |
| EXAM and DEP | one lever, EXAM up and DEP down, like DEC |
| Momentary levers | one part for all: E-Switch 100SP4T1B1M2QE |
| Mode lamps | two, KERNEL and USER |
| Function lever pitch | 12 mm; the board 447 mm wide |
| The debug card as a software panel | yes, with the panel card in or out (§8a) |

**The plan** (Ken, 2026-12-03: "go ahead and start the build"; the PM's
parts check done the same day), on the branch `design/front-panel`:
1. **The panel's software:** `CRET`, CPC and CR1, the CONSOLE sequence,
   HALT into console mode, both emulators' console mode and panel model
   (`-FP`, `-FL`), the console program (`software/monitor/console.inc`),
   the `panel` test. **Built.**
2. **The software panel (§8a):** the console program's fallback page and
   its command word; the kernel leaving that page alone; the debug card's
   `-CONREQ` and `-PANELIN`, its netlist and firmware; panel commands in
   `tools/dbgcard.py`. **Built** (§8a, as built).
3. **The netlists:** the interface card; the CPU card's, debug card's and
   backplane's changes. **Built** (§6a, as built).
4. **The layouts** of the interface card and the panel board. **Placed**
   (§7a); routing next, after the Backplane's check.
