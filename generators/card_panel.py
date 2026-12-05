#!/usr/bin/env python3
"""The P32W front panel's interface card (slot 3, the panel's): docs/front-panel-design.md, D156.

The card between the machine and the panel board on its 16-way ribbon (p32panel.py: the chains, the cable).
It is four things:

  * A bus slave in device window 4 (FFFF_C000, fixed: the ROM's console finds it with no free register):
      000-EFF  the console RAM (four CY7C199, one a byte lane; the save area and the console's stack)
      F00      SR, read: the 32 switch-register levers (the 74HCT595s of the switch chain onto the card bus)
      F04      SW, read: bit 0 HALT, 1 REG, 2 PATHS (the levers); bits 8-14 LOAD, EXAM, DEP, CONT, STEP,
               START, BOOT, each 1 while its lever is held. The console program acts on a lever that has
               come on since its last read (its own edge, as the levers are debounced here: section 6)
      F08      LAMPA, write: the ADDRESS lamps in console mode (the 74HCT161 address counter's load)
      F0C      LAMPD, write: the DATA lamps in console mode
      F10      LAMPS, write: bit 0 READ, 1 WRITE, 2 REG, 3 ERROR, 4 KERNEL, 5 USER (the halted program's
               mode, which console mode itself cannot show)
      FF0      the card ID, a byte: 5; FF1 the revision, 0; FF4 the interrupt status word, 0 (no interrupts)
    Words at F00-F10 (a write to SR or SW is taken and ignored); anything else at F00-FFF is not answered
    (a bus error), as p32io.h. The lamp registers are not read back.
  * Two listeners on what the machine is doing, for the lamps while it runs: the bus (the address, data and
    kind of each completed cycle, latched at the end of its clock) and the local link (R and the
    microword's memory and destination fields at each commit, CCLK): the DISPLAY lever's BUS and PATHS.
  * The panel's scan: its own 4 MHz oscillator (the panel works with the CPU's clock stepped or stopped,
    D76), GAL PSCAN's frame (p32panel.py): the lamps out of ten 74HCT165s, the switches into six
    74HCT595s, about 12,200 frames a second. The switches' latch is taken every 256th frame (21 ms): the
    levers are debounced by sampling. HALT up holds -CONREQ low, RESET with HALT up pulls PWROK low, each
    only with a panel on the cable (its PRES bit).
  * A bus master (-BREQ3 / -BGNT3, slot 3's pair) for LOAD ADDR, EXAM and DEP while the machine runs
    (MEM / REG at MEM): GAL PCMD takes the levers, GAL PDMA runs one bus cycle (its own wait state first:
    the read data is latched at the cycle's end), the address counter steps +4
    on a repeated EXAM or DEP, and the lamps then show the counter and the word (MEMVIEW) until CONT or
    console mode. EXAM or DEP at REG lights ERROR: registers need console mode.

-PANELIN (J3 C28) is a pin tied to ground (p32bus.PRESENT): the CPU's HALT enters console mode with the card in.

    python3 card_panel.py [--bom]
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from p32sheets import sheets  # noqa: E402
from p32net import Card, CARDS, check, gal_device, bom, DEV   # noqa: E402
from card_cpu import GB, num                                  # noqa: E402
import p32panel as P                                          # noqa: E402

ID_PANEL = 5
BA = ["BA%d" % i for i in range(2, 8)]                  # the register's word within F00-FFF
BBE = ["BBE%d" % k for k in range(4)]
SW_NET = {n: "SW_" + n for n in P.LEVERS + P.BUTTONS if n}

def word(v):
    return all(v[b] for b in BBE)

def only(v, k):
    return all(bool(v[b]) == (i == k) for i, b in enumerate(BBE))

# ---------------------------------------------------------------- GALs: the bus slave
def gal_psel():
    """Window 4 (A31:A16 all ones by two 74HCT688s, A15:A12 = C; straight from the bus, for -ACK's time:
    the 74HCT541s are the listener's) while the card is not the master itself
    (its own DMA never addresses it): RAMCEN, the RAM's select (offsets 000-EFF, a strobe low); CRD, CWR;
    REGA, offsets F00-FFF."""
    b = GB("PSEL", "panel card: window decode").inp("HI1N", "HI2N", "A12", "A13", "A14", "A15").inp(
        "BA8", "BA9", "BA10", "BA11", "MRDN", "MWRN", "MASTER")
    W = ["HI1N", "HI2N", "A12", "A13", "A14", "A15", "MASTER"]
    H = ["BA8", "BA9", "BA10", "BA11"]
    mine = lambda v: (not v["HI1N"] and not v["HI2N"] and v["A15"] and v["A14"] and not v["A13"]
                      and not v["A12"] and not v["MASTER"])
    regs = lambda v: all(v[h] for h in H)
    b.com("RAMCEN", W + H + ["MRDN", "MWRN"], lambda v: not (mine(v) and not regs(v) and not (v["MRDN"] and v["MWRN"])))
    b.com("CRD", W + ["MRDN"], lambda v: mine(v) and not v["MRDN"])
    b.com("CWR", W + ["MWRN"], lambda v: mine(v) and not v["MWRN"])
    b.com("REGA", W + H, lambda v: mine(v) and regs(v))
    return b.build()

def gal_pram():
    """The RAM: -OE on a read; each lane's -WE in the bus clock's second half (CLK low, the bus's own CLK,
    as the memory card's GAL MWE takes it), rising at the clock's end."""
    b = GB("PRAM", "panel card: RAM strobes").inp("RAMCEN", "CRD", "CWR", *BBE).inp("CLK")
    b.com("RAMOEN", ["RAMCEN", "CRD"], lambda v: not (not v["RAMCEN"] and v["CRD"]))
    for k in range(4):
        b.com("WE%dN" % k, ["RAMCEN", "CWR", BBE[k], "CLK"],
              lambda v, k=k: not (not v["RAMCEN"] and v["CWR"] and v[BBE[k]] and not v["CLK"]))
    return b.build()

ID_OFF, ISR_OFF = 0xF0 >> 2, 0xF4 >> 2                  # FF0 / FF4 as BA7:2
def gal_preg():
    """The registers at F00-FFF: RDSRN, RDSWN (SR, SW onto the card bus), WLA, WLD, WLS (the lamp
    registers written), the ID's two 1 bits (5: CD0, CD2; the rest of the card bus is pulled down, so the
    revision and the interrupt status word read 0), and -ACK's level for the card (the RAM's too)."""
    D = ["REGA", "CRD", "CWR"] + BA + BBE
    b = GB("PREG", "panel card: register selects, -ACK").inp(*D).inp("RAMCEN")
    at = lambda v, o: num(v, BA) == o
    rd = lambda v, o: v["REGA"] and v["CRD"] and word(v) and at(v, o)
    wr = lambda v, o: v["REGA"] and v["CWR"] and word(v) and at(v, o)
    b.com("RDSRN", D, lambda v: not rd(v, 0))
    b.com("RDSWN", D, lambda v: not rd(v, 1))
    b.com("WLA", D, lambda v: wr(v, 2))
    b.com("WLD", D, lambda v: wr(v, 3))
    b.com("WLS", D, lambda v: wr(v, 4))
    oe = " & ".join(["REGA", "CRD", "BBE0", "!BBE1", "!BBE2", "!BBE3"] +
                    [("" if ID_OFF >> i & 1 else "!") + BA[i] for i in range(6)])
    for n in ("CD0", "CD2"):
        b.tri(n, [], lambda v: 1, oe)
    def ack(v):
        if not v["RAMCEN"]:
            return 1
        if not v["REGA"]:
            return 0
        o = num(v, BA)
        return ((v["CRD"] and word(v) and o in (0, 1)) or (v["CWR"] and word(v) and o in (0, 1, 2, 3, 4)) or
                (v["CRD"] and (only(v, 0) or only(v, 1)) and o == ID_OFF) or (v["CRD"] and word(v) and o == ISR_OFF))
    b.com("ACK", D + ["RAMCEN"], ack)
    return b.build()

def gal_pstb():
    """The card bus's transceivers (toward the card but in a read of the window and a DEP: then toward
    the bus), the clocks of the card's registers: low in the bus clock's second half, rising at its end
    (as the memory card's -WE: a write's data is on the bus by then, and a read's; the bus's own CLK):
    the address counter's clock and load (a LAMPA write, a LOAD ADDR from SR, a +4 step), the DATA
    register's clock (a LAMPD write, a DEP's SR, a DMA read's clocks after the first: DRL), the bus
    listener's clock (every clock of a cycle some card acknowledged: the last one, the cycle's end, stays),
    and SR onto the card bus (a
    read of F00, a LOAD ADDR, a DEP's bus cycle)."""
    D = ["CLK", "CRD", "WLA", "WLD", "MASTER", "WR", "LDS", "INC", "DRL", "ACKN", "MRDN", "MWRN", "RDSRN"]
    b = GB("PSTB", "panel card: transceivers, register strobes").inp(*D)
    lo = lambda v: not v["CLK"]
    # (toward the card whenever the card is not driving the bus: a write's data is on CD long before the
    # strobes' mid-cycle edge, with no direction to turn; toward the bus in a read of the window, answered or
    # not, and a DEP; off only while LOAD ADDR puts SR on CD)
    b.com("LENN", ["LDS"], lambda v: v["LDS"])
    b.com("LDIR", ["CRD", "MASTER", "WR"], lambda v: not (v["CRD"] or (v["MASTER"] and v["WR"])))
    b.com("CNTCLK", ["CLK", "WLA", "LDS", "INC"], lambda v: not (lo(v) and (v["WLA"] or v["LDS"] or v["INC"])))
    b.com("CNTLDN", ["WLA", "LDS"], lambda v: not (v["WLA"] or v["LDS"]))
    b.com("DCLK", ["CLK", "WLD", "MASTER", "WR", "DRL"],
          lambda v: not (lo(v) and (v["WLD"] or (v["MASTER"] and v["WR"]) or v["DRL"])))
    b.com("LCLK", ["CLK", "ACKN", "MRDN", "MWRN"],
          lambda v: not (lo(v) and not v["ACKN"] and not (v["MRDN"] and v["MWRN"])))
    b.com("SROEN", ["RDSRN", "LDS", "MASTER", "WR"], lambda v: not (not v["RDSRN"] or v["LDS"] or (v["MASTER"] and v["WR"])))
    return b.build()

# ---------------------------------------------------------------- GALs: the scan
FB = ["FB%d" % i for i in range(7)]                     # the frame's period (two 74HCT161s; FB7 unused)
PHS = ["PH0", "PH1"]
def gal_pscan():
    """The frame (p32panel.py), clocked by the 4 MHz oscillator: four phases a 1 us period (PH), the period
    counted by two 74HCT161s (FB: BEN advances them in phase 3, BCLRN loads 0 after period 81, FEN counts
    the frames). Registered, so glitch-free: SCK high in phases 2-3 of periods 1-80; SWITCH LOAD (LOADN)
    low from period 0's phase 1 to period 1's phase 0; SWITCH LATCH (the 595s' RCLK) in period 49's
    phase 1 of a debounce frame (DEBT: the frame counter at 255); LAMP LATCH in period 81's phase 1."""
    b = GB("PSCAN", "panel card: the scan frame", clock="OSC").inp(*FB).inp("DEBT")
    ph = lambda v: num(v, PHS)
    per = lambda v: num(v, FB)
    b.reg("PH0", PHS, lambda v: (ph(v) + 1) & 1)
    b.reg("PH1", PHS, lambda v: ((ph(v) + 1) >> 1) & 1)
    b.reg("SCK", PHS + FB, lambda v: ph(v) in (1, 2) and per(v) in P.F_SHIFT)
    b.reg("LOADN", FB, lambda v: per(v) != P.F_LOAD)
    b.reg("SLATCH", PHS + FB + ["DEBT"], lambda v: ph(v) == 0 and per(v) == P.F_SWLATCH and v["DEBT"])
    b.reg("LLATCH", PHS + FB, lambda v: ph(v) == 0 and per(v) == P.F_LAMPLATCH)
    b.com("BEN", PHS, lambda v: ph(v) == 3)
    b.com("BCLRN", PHS + FB, lambda v: not (ph(v) == 3 and per(v) == P.F_LAST))
    b.com("FEN", PHS + FB, lambda v: ph(v) == 3 and per(v) == P.F_LAST)
    return b.build()

def gal_psw():
    """The levers (the switch chain's 595 4, debounced by the latch): -CONREQ's drive (HALT up, a panel
    on the cable), PWROK's (RESET, only with HALT up: Ken, 2026-12-03), SW's bits 0-2 onto the card bus;
    and the RUN, HALT and CONSOLE lamps (front-panel-design.md section 4)."""
    b = GB("PSW", "panel card: levers, run / halt / console lamps").inp(
        "SW_HALT", "SW_REG", "SW_PATHS", "SW_PRES", "SW_RESET", "RDSWN", "CONMODEN", "CPUHOLDN")
    halt = lambda v: v["SW_HALT"] and v["SW_PRES"]
    b.com("CONREQ", ["SW_HALT", "SW_PRES"], halt)
    b.com("RSTOD", ["SW_HALT", "SW_PRES", "SW_RESET"], lambda v: halt(v) and v["SW_RESET"])
    for n, src in (("CD0", "SW_HALT"), ("CD1", "SW_REG"), ("CD2", "SW_PATHS")):
        b.tri(n, [src], lambda v, src=src: v[src], "!RDSWN")
    b.com("RUNL", ["CPUHOLDN", "CONMODEN"], lambda v: v["CPUHOLDN"] and v["CONMODEN"])
    b.com("HALTL", ["SW_HALT", "SW_PRES", "CONMODEN"], lambda v: halt(v) or not v["CONMODEN"])
    b.com("CONSL", ["CONMODEN"], lambda v: not v["CONMODEN"])
    return b.build()

def gal_pdisp():
    """Which source drives the lamp bus: the console's registers (console mode, or MEMVIEW: an EXAM, DEP
    or LOAD ADDR while running), else the bus listener (BUS) or the path listener (PATHS); and the KERNEL,
    USER, READ and WRITE lamps (KERNEL and USER from the console's LAMPS in console mode, else SUPER); and the MEM
    lamp: lit while the lamps show the console's registers (console mode, or MEMVIEW) and REG is off, so the
    ADDRESS lamps hold a memory address (Ken, 2026-12-04: "add the MEM lamp")."""
    D = ["CONMODEN", "MEMVIEW", "SW_PATHS"]
    b = GB("PDISP", "panel card: lamp source, mode lamps").inp(*D).inp("SUPERB", "SK", "SU", "SRD", "SWR", "LRD", "LWR", "SREG")
    cons = lambda v: not v["CONMODEN"] or v["MEMVIEW"]
    bus = lambda v: not cons(v) and not v["SW_PATHS"]
    b.com("CONSOEN", ["CONMODEN", "MEMVIEW"], lambda v: not cons(v))
    b.com("LBOEN", D, lambda v: not bus(v))
    b.com("LPOEN", D, lambda v: not (not cons(v) and v["SW_PATHS"]))
    b.com("KERNL", ["CONMODEN", "SK", "SUPERB"], lambda v: v["SK"] if not v["CONMODEN"] else v["SUPERB"])
    b.com("USERL", ["CONMODEN", "SU", "SUPERB"], lambda v: v["SU"] if not v["CONMODEN"] else not v["SUPERB"])
    b.com("READL", D + ["SRD", "LRD"], lambda v: v["SRD"] if cons(v) else (v["LRD"] if bus(v) else 0))
    b.com("WRITEL", D + ["SWR", "LWR"], lambda v: v["SWR"] if cons(v) else (v["LWR"] if bus(v) else 0))
    b.com("MEML", ["CONMODEN", "MEMVIEW", "SREG"], lambda v: cons(v) and not v["SREG"])
    return b.build()

# ---------------------------------------------------------------- GALs: the panel's commands while running
def gal_pstat():
    """The status lamps' register, clocked by CLK: written by the console (LAMPS, CD5:0), or by GAL PCMD
    while running (U: 1 LOAD ADDR clears them, 2 CONT clears them and MEMVIEW, 3 EXAM or DEP at REG:
    ERROR; UPD a DMA cycle done: READ or WRITE, ERROR if no card answered, UACK). MEMVIEW: the lamps show
    the console's registers while running; cleared in console mode."""
    CD = ["CD%d" % i for i in range(6)]
    b = GB("PSTAT", "panel card: status lamps, MEMVIEW", clock="BCLK", reset="BRESN")
    b.inp("WLS", *CD).inp("U0", "U1", "UPD", "UWR", "UACK", "CONMODEN")
    S = ["SRD", "SWR", "SREG", "SERR", "SK", "SU"]
    def nxt(v, k):
        u = num(v, ["U0", "U1"])
        if v["WLS"]:
            return v[CD[k]]
        if k >= 4:
            return v[S[k]]
        if u in (1, 2):
            return 0
        if u == 3:
            return 1 if k == 3 else 0
        if v["UPD"]:
            return [lambda: not v["UWR"], lambda: v["UWR"], lambda: 0, lambda: not v["UACK"]][k]()
        return v[S[k]]
    for k, n in enumerate(S):
        deps = ["WLS", CD[k], n] + ([] if k >= 4 else ["U0", "U1", "UPD"] + (["UWR"] if k < 2 else ["UACK"] if k == 3 else []))
        b.reg(n, deps, lambda v, k=k: nxt(v, k))
    def mv(v):
        if not v["CONMODEN"]:
            return 0
        u = num(v, ["U0", "U1"])
        if u == 2:
            return 0
        if u in (1, 3) or v["UPD"]:
            return 1
        return v["MEMVIEW"]
    b.reg("MEMVIEW", ["CONMODEN", "U0", "U1", "UPD", "MEMVIEW"], mv)
    return b.build()

SL = ["SLOAD", "SEXAM", "SDEP", "SCONT"]
def pcmd(v):
    """The command PCMD takes this clock: None, or 'load', 'exam', 'dep', 'cont', 'regerr'."""
    busy = v["GO"] or v["INC"] or v["LDS"]
    if not v["CONMODEN"] or busy or not v["ARM"] or not any(v[s] for s in SL):
        return None
    if v["SLOAD"]:
        return "load"
    if v["SEXAM"] or v["SDEP"]:
        return "regerr" if v["SREGL"] else ("exam" if v["SEXAM"] else "dep")
    return "cont"

def gal_pcmd():
    """LOAD ADDR, EXAM, DEP and CONT while the machine runs (-CONMODE high), clocked by CLK; the levers
    (debounced, then taken at CLK by a 74HCT574). One command a press: ARM again once every lever is
    down. LOAD: LDS (the counter takes SR); EXAM, DEP at MEM: GO (GAL PDMA's cycle; WR for DEP), after
    INC (+4) when it repeats the last; at REG: ERROR. U and UPD tell GAL PSTAT."""
    D = SL + ["SREGL", "CONMODEN", "DONE"]
    b = GB("PCMD", "panel card: commands while running", clock="BCLK", reset="BRESN").inp(*D)
    ST = ["ARM", "GO", "INC", "LDS"]
    CD_ = D + ST                                        # what the command depends on
    def cmd(v):
        return pcmd(v)
    def u(v):
        return {"load": 1, "cont": 2, "regerr": 3}.get(cmd(v), 0)
    b.com("U0", CD_, lambda v: u(v) & 1)
    b.com("U1", CD_, lambda v: u(v) >> 1)
    b.com("UPD", ["GO", "DONE"], lambda v: v["GO"] and v["DONE"])
    b.reg("ARM", ["CONMODEN", "ARM"] + SL + ["SREGL", "GO", "INC", "LDS"],
          lambda v: v["CONMODEN"] and (not any(v[s] for s in SL) or (v["ARM"] and cmd(v) is None)))
    b.reg("LDS", CD_, lambda v: cmd(v) == "load")
    b.reg("INC", CD_ + ["LASTEX", "LASTDP"],
          lambda v: (cmd(v) == "exam" and v["LASTEX"]) or (cmd(v) == "dep" and v["LASTDP"]))
    b.reg("GO", CD_ + ["LASTEX", "LASTDP"],
          lambda v: (v["GO"] and not v["DONE"]) or v["INC"] or (cmd(v) == "exam" and not v["LASTEX"])
          or (cmd(v) == "dep" and not v["LASTDP"]))
    b.reg("WR", CD_ + ["WR"], lambda v: 1 if cmd(v) == "dep" else 0 if cmd(v) == "exam" else v["WR"])
    def last(v, own):
        c = cmd(v)
        if not v["CONMODEN"]:
            return 0
        if c is None:
            return v[own]
        return 1 if c == {"LASTEX": "exam", "LASTDP": "dep"}[own] else 0
    b.reg("LASTEX", CD_ + ["LASTEX"], lambda v: last(v, "LASTEX"))
    b.reg("LASTDP", CD_ + ["LASTDP"], lambda v: last(v, "LASTDP"))
    return b.build()

def gal_pdma():
    """One bus cycle as master, clocked by CLK (bus.md: mastership): GO asks (-BREQ, slot 3's -BREQ3);
    granted, C1, the cycle's first clock, the card's own -WAIT low (so a read's data is latched in the
    second half of a later clock: DRL); C2 until -WAIT is high at a clock's end; DONE until GO drops.
    ACKD: -ACK at the cycle's end (else a bus error: ERROR; a slave holds it while the strobe is low, so
    the card, two clocks at least, takes it there rather than in the first). MASTER enables the card's drivers on
    the address, the byte enables, the strobes and (DEP) the data."""
    D = ["GO", "WR", "BGNTN", "WAITN", "ACKN"]
    b = GB("PDMA", "panel card: the DMA cycle", clock="BCLK", reset="BRESN").inp(*D)
    S = ["REQ", "C1", "C2", "DONE"]
    idle = lambda v: not any(v[s] for s in S)
    b.reg("REQ", ["GO", "BGNTN"] + S, lambda v: (v["GO"] and idle(v)) or (v["REQ"] and v["BGNTN"]))
    b.reg("C1", ["REQ", "BGNTN"], lambda v: v["REQ"] and not v["BGNTN"])
    b.reg("C2", ["C1", "C2", "WAITN"], lambda v: v["C1"] or (v["C2"] and not v["WAITN"]))
    b.reg("DONE", ["C2", "WAITN", "DONE", "GO"], lambda v: (v["C2"] and v["WAITN"]) or (v["DONE"] and v["GO"]))
    b.reg("ACKD", ["C2", "DONE", "ACKN", "ACKD"],
          lambda v: (not v["ACKN"]) if v["C2"] else (v["ACKD"] if v["DONE"] else 0))
    b.com("BREQN", ["REQ", "C1", "C2"], lambda v: not (v["REQ"] or v["C1"] or v["C2"]))
    b.com("MASTER", ["C1", "C2"], lambda v: v["C1"] or v["C2"])
    b.com("MRDON", ["C1", "C2", "WR"], lambda v: not ((v["C1"] or v["C2"]) and not v["WR"]))
    b.com("MWRON", ["C1", "C2", "WR"], lambda v: not ((v["C1"] or v["C2"]) and v["WR"]))
    b.com("DRL", ["C2", "WR"], lambda v: v["C2"] and not v["WR"])
    return b.build()

def gals():
    return {"PSEL": gal_psel(), "PRAM": gal_pram(), "PREG": gal_preg(), "PSTB": gal_pstb(), "PSCAN": gal_pscan(),
            "PSW": gal_psw(), "PDISP": gal_pdisp(), "PSTAT": gal_pstat(), "PCMD": gal_pcmd(), "PDMA": gal_pdma()}

# ---------------------------------------------------------------- the netlist
def counter_bits(j):
    """The address counter's 74HCT161 j: the four bits it holds (j 7: 30, 31, then 0, 1 for a LAMPA write)."""
    return [30, 31, 0, 1] if j == 7 else [2 + 4 * j + k for k in range(4)]

LAMP_NET = {**{"DATA%d" % k: "LBD%d" % k for k in range(32)}, **{"ADDR%d" % k: "LBA%d" % k for k in range(32)},
            "POWER": "VCC", "RUN": "RUNL", "CONSOLE": "CONSL", "HALT": "HALTL", "KERNEL": "KERNL", "USER": "USERL",
            "READ": "READL", "WRITE": "WRITEL", "MEM": "MEML", "REG": "SREG", "ERROR": "SERR", None: "GND"}
PATH_FIELDS = (["RSRC%d" % i for i in range(4)] + ["RDST%d" % i for i in range(3)] + ["MEM%d" % i for i in range(3)] +
               ["SIZE0", "SIZE1", "PCINC", "MARPC", "MARINC", "LOCKREQ"])     # the ADDRESS lamps 0-15 in PATHS

def build():
    G = gals()
    c = Card("panel-card", "P32W FRONT PANEL INTERFACE")
    role = {}
    groups = {}
    n = [0]
    def U(dev, function, grp, r=None):
        n[0] += 1
        ref = "U%d" % n[0]
        c.part(ref, dev, function)
        groups.setdefault(grp, []).append(ref)
        if r:
            role[r] = ref
        return ref
    def w(ref, pin, net):
        c.net(net, (ref, pin))
    def gal(name, function, grp, netmap=None):
        g = G[name]
        ref = U(gal_device(g), function, grp, name)
        for p, (num_, t) in DEV[c.parts[ref][0]]["pins"].items():
            if t in ("pwr", "gnd"):
                continue
            if p.startswith("NC") and t == "pas":
                c.unused(ref, p)
                continue
            w(ref, p, (netmap or {}).get(p, p))
        return ref
    def gnd_unused(ref, ins, outs):
        for p in ins:
            w(ref, p, "GND")
        c.unused(ref, *outs)
    other = []                                          # passives, by sheet
    def keep(grp, ref):
        groups.setdefault(grp, []).append(ref)
        return ref
    rr, rn, dn = [0], [0], [0]
    def R(value, a, b_, fn, grp):
        rr[0] += 1
        ref = "R%d" % rr[0]
        c.part(ref, "R", fn, value=value)
        w(ref, "1", a); w(ref, "2", b_)
        return keep(grp, ref)
    def RN(fn, rail, nets, grp):
        rn[0] += 1
        ref = "RN%d" % rn[0]
        c.part(ref, "RNET9", fn, value="10k x 8 bussed")
        w(ref, "COM", rail)
        for j, net in enumerate(nets):
            w(ref, "R%d" % (j + 1), net)
        c.unused(ref, *["R%d" % k for k in range(len(nets) + 1, 9)])
        return keep(grp, ref)

    # ---- the bus interface: one load per line (the J3 lines: one 74HCT load each, section 5.2)
    S_BUS = "Bus interface and window decode"
    ins = (["A%d" % i for i in range(2, 32)] + ["BE%d" % k for k in range(4)] +
           ["-MRD", "-MWR", "CLK", "-RES", "-BGNT", "-ACK", "-WAIT", "-CONMODE", "-CPUHOLD", "SUPER"])
    outs = (["BA%d" % i for i in range(2, 32)] + BBE +
            ["MRDN", "MWRN", "BCLK", "BRESN", "BGNTN", "ACKN", "WAITN", "CONMODEN", "CPUHOLDN", "SUPERB"])
    for k in range(0, len(ins), 8):
        x = U("74HCT541", "bus buffer: %s-%s" % (ins[k], ins[min(k + 7, len(ins) - 1)]), S_BUS)
        w(x, "-OE1", "GND"); w(x, "-OE2", "GND")
        for j in range(8):
            if k + j < len(ins):
                w(x, "A%d" % j, ins[k + j]); w(x, "Y%d" % j, outs[k + j])
            else:
                gnd_unused(x, ["A%d" % j], ["Y%d" % j])
    for lo, out in ((16, "HI1N"), (24, "HI2N")):
        x = U("74HCT688", "A%d-A%d all ones" % (lo, lo + 7), S_BUS)
        w(x, "-G", "GND"); w(x, "-P=Q", out)
        for i in range(8):
            w(x, "P%d" % i, "A%d" % (lo + i)); w(x, "Q%d" % i, "VCC")
    gal("PSEL", "window 4 decode", S_BUS)
    gal("PREG", "register selects, ID, -ACK", S_BUS)
    gal("PSTB", "transceivers, register strobes", S_BUS)
    od = U("74HC05", "open drain: -ACK, -WAIT (the DMA cycle's first clock), -CONREQ (HALT), PWROK (RESET)", S_BUS)
    for g, (a, y) in enumerate((("ACK", "-ACK"), ("C1", "-WAIT"), ("CONREQ", "-CONREQ"), ("RSTOD", "PWROK")), 1):
        w(od, "%dA" % g, a); w(od, "%dY" % g, y)
    gnd_unused(od, ["5A", "6A"], ["5Y", "6Y"])
    R("10k", "VCC", "-CONMODE", "-CONMODE pull-up (high with no CPU card)", S_BUS)
    R("10k", "VCC", "-CPUHOLD", "-CPUHOLD pull-up (high with no CPU card)", S_BUS)

    # ---- the card bus CD0-31: the lanes, the RAM, the pull-downs (the ID's zeros)
    S_RAM = "Console RAM and the card bus"
    for k in range(4):
        x = U("74HCT245", "lane %d <-> CD%d-%d" % (k, 8 * k, 8 * k + 7), S_RAM)
        w(x, "DIR", "LDIR"); w(x, "-OE", "LENN")
        for i in range(8):
            w(x, "A%d" % (i + 1), "D%d" % (8 * k + i)); w(x, "B%d" % (i + 1), "CD%d" % (8 * k + i))
    gal("PRAM", "RAM strobes", S_RAM)
    for k in range(4):
        x = U("CY7C199", "console RAM, lane %d (1 K of its 32 K: offsets 000-EFF)" % k, S_RAM, "ram%d" % k)
        for a in range(15):
            w(x, "A%d" % a, "BA%d" % (a + 2) if a < 10 else "GND")
        for i in range(8):
            w(x, "IO%d" % i, "CD%d" % (8 * k + i))
        w(x, "-CE", "RAMCEN"); w(x, "-OE", "RAMOEN"); w(x, "-WE", "WE%dN" % k)
    for k in range(4):
        RN("CD%d-%d pull-downs (the ID's zeros, SW's)" % (8 * k, 8 * k + 7), "GND", ["CD%d" % (8 * k + i) for i in range(8)], S_RAM)

    # ---- the address counter (the ADDRESS lamps in console mode; the DMA's address), the DATA register
    S_CON = "Console registers: ADDRESS counter, DATA"
    for j in range(8):
        x = U("74HCT161", "address counter, bits %s" % ", ".join(map(str, counter_bits(j))), S_CON, "cnt%d" % j)
        w(x, "CLK", "CNTCLK"); w(x, "-LOAD", "CNTLDN"); w(x, "-CLR", "BRESN"); w(x, "ENP", "VCC")
        w(x, "ENT", "VCC" if j == 0 else "CRCO%d" % (j - 1))
        if j < 7:
            w(x, "RCO", "CRCO%d" % j)
        else:
            c.unused(x, "RCO")
        for pin, q, bit in zip("ABCD", ("QA", "QB", "QC", "QD"), counter_bits(j)):
            w(x, pin, "CD%d" % bit); w(x, q, "CA%d" % bit)
    for k in range(4):
        x = U("74HCT541", "the counter onto the lamp bus, ADDRESS %d-%d" % (8 * k, 8 * k + 7), S_CON)
        w(x, "-OE1", "CONSOEN"); w(x, "-OE2", "GND")
        for i in range(8):
            w(x, "A%d" % i, "CA%d" % (8 * k + i)); w(x, "Y%d" % i, "LBA%d" % (8 * k + i))
    for k in range(4):
        x = U("74HCT574", "DATA register, bits %d-%d" % (8 * k, 8 * k + 7), S_CON, "data%d" % k)
        w(x, "CLK", "DCLK"); w(x, "-OE", "CONSOEN")
        for i in range(8):
            w(x, "D%d" % i, "CD%d" % (8 * k + i)); w(x, "Q%d" % i, "LBD%d" % (8 * k + i))

    # ---- the DMA master
    S_DMA = "DMA: EXAM and DEP while running"
    gal("PCMD", "commands while running", S_DMA)
    gal("PDMA", "the DMA cycle", S_DMA, {"BREQN": "-BREQ"})
    gal("PSTAT", "status lamps, MEMVIEW", S_DMA, {"UACK": "ACKD", "UWR": "WR"})
    sy = U("74HCT574", "the levers, taken at CLK: LOAD, EXAM, DEP, CONT, REG", S_DMA, "sync")
    w(sy, "CLK", "BCLK"); w(sy, "-OE", "GND")
    for i, (d, q) in enumerate((("SW_LOAD", "SLOAD"), ("SW_EXAM", "SEXAM"), ("SW_DEP", "SDEP"), ("SW_CONT", "SCONT"),
                                ("SW_REG", "SREGL"))):
        w(sy, "D%d" % i, d); w(sy, "Q%d" % i, q)
    gnd_unused(sy, ["D5", "D6", "D7"], ["Q5", "Q6", "Q7"])
    for k in range(4):
        lines = list(range(2 + 8 * k, min(2 + 8 * k + 8, 32)))
        x = U("74HCT541", "DMA address A%d-A%d" % (lines[0], lines[-1]), S_DMA)
        w(x, "-OE1", "MASTERN"); w(x, "-OE2", "GND")
        for i in range(8):
            if i < len(lines):
                w(x, "A%d" % i, "CA%d" % lines[i]); w(x, "Y%d" % i, "A%d" % lines[i])
            else:
                gnd_unused(x, ["A%d" % i], ["Y%d" % i])
    x = U("74HCT541", "DMA cycle: BE0-3, -MRD, -MWR, -IACK", S_DMA)
    w(x, "-OE1", "MASTERN"); w(x, "-OE2", "GND")
    for i, (a, y) in enumerate((("VCC", "BE0"), ("VCC", "BE1"), ("VCC", "BE2"), ("VCC", "BE3"), ("MRDON", "-MRD"),
                                ("MWRON", "-MWR"), ("VCC", "-IACK"))):
        w(x, "A%d" % i, a); w(x, "Y%d" % i, y)
    gnd_unused(x, ["A7"], ["Y7"])

    # ---- the listeners
    S_LST = "Listeners: the bus and the local link"
    lbin = ["GND", "GND"] + ["BA%d" % i for i in range(2, 32)]
    for k in range(4):
        x = U("74HCT574", "bus listener: address %d-%d" % (8 * k, 8 * k + 7), S_LST)
        w(x, "CLK", "LCLK"); w(x, "-OE", "LBOEN")
        for i in range(8):
            w(x, "D%d" % i, lbin[8 * k + i]); w(x, "Q%d" % i, "LBA%d" % (8 * k + i))
    for k in range(4):
        x = U("74HCT574", "bus listener: data %d-%d" % (8 * k, 8 * k + 7), S_LST)
        w(x, "CLK", "LCLK"); w(x, "-OE", "LBOEN")
        for i in range(8):
            w(x, "D%d" % i, "D%d" % (8 * k + i)); w(x, "Q%d" % i, "LBD%d" % (8 * k + i))
    ff = U("74HCT74", "bus listener: the cycle's kind (READ, WRITE)", S_LST)
    w(ff, "1CLK", "LCLK"); w(ff, "1D", "MRDN"); w(ff, "-1Q", "LRD"); c.unused(ff, "1Q")
    w(ff, "2CLK", "LCLK"); w(ff, "2D", "MWRN"); w(ff, "-2Q", "LWR"); c.unused(ff, "2Q")
    for p in ("-1CLR", "-1PRE", "-2CLR", "-2PRE"):
        w(ff, p, "VCC")
    for k in range(4):
        x = U("74HCT574", "path listener: R %d-%d" % (8 * k, 8 * k + 7), S_LST)
        w(x, "CLK", "PCLK"); w(x, "-OE", "LPOEN")
        for i in range(8):
            w(x, "D%d" % i, "LR%d" % (8 * k + i)); w(x, "Q%d" % i, "LBD%d" % (8 * k + i))
    for k in range(2):
        x = U("74HCT574", "path listener: the microword's fields %d-%d" % (8 * k, 8 * k + 7), S_LST)
        w(x, "CLK", "PCLK"); w(x, "-OE", "LPOEN")
        for i in range(8):
            w(x, "D%d" % i, PATH_FIELDS[8 * k + i]); w(x, "Q%d" % i, "LBA%d" % (8 * k + i))
    for k in (2, 3):
        RN("lamp bus ADDRESS %d-%d pull-downs (PATHS drives 0-15)" % (8 * k, 8 * k + 7), "GND",
           ["LBA%d" % (8 * k + i) for i in range(8)], S_LST)

    # ---- the scan and the chains
    S_SCAN = "The panel's scan: frame, lamp chain, switch chain"
    osc = U("OSC4M", "4 MHz oscillator: the scan (1 MHz SCK)", S_SCAN, "osc")
    w(osc, "EN", "VCC"); w(osc, "OUT", "OSC")
    gal("PSCAN", "the scan frame", S_SCAN)
    for j in range(2):
        x = U("74HCT161", "the frame's period, bits %d-%d" % (4 * j, 4 * j + 3), S_SCAN, "per%d" % j)
        w(x, "CLK", "OSC"); w(x, "-CLR", "VCC"); w(x, "-LOAD", "BCLRN"); w(x, "ENP", "BEN")
        w(x, "ENT", "VCC" if j == 0 else "PRCO0")
        for pin in "ABCD":
            w(x, pin, "GND")
        for i, q in enumerate(("QA", "QB", "QC", "QD")):
            b_ = 4 * j + i
            if b_ < 7:
                w(x, q, "FB%d" % b_)
            else:
                c.unused(x, q)
        if j == 0:
            w(x, "RCO", "PRCO0")
        else:
            c.unused(x, "RCO")
    for j in range(2):
        x = U("74HCT161", "frames, bits %d-%d (DEBT: every 256th, the debounce)" % (4 * j, 4 * j + 3), S_SCAN, "frm%d" % j)
        w(x, "CLK", "OSC"); w(x, "-CLR", "VCC"); w(x, "-LOAD", "VCC"); w(x, "ENP", "FEN")
        w(x, "ENT", "VCC" if j == 0 else "FRCO0")
        for pin in "ABCD":
            w(x, pin, "GND")
        c.unused(x, "QA", "QB", "QC", "QD")
        w(x, "RCO", "FRCO0" if j == 0 else "DEBT")
    for chip in range(10):
        x = U("74HCT165", "lamp chain %d" % chip, S_SCAN, "lamp%d" % chip)
        w(x, "-LD", "LOADN"); w(x, "CLK", "SCK"); w(x, "INH", "GND")
        w(x, "SER", "GND" if chip == 0 else "LCH%d" % (chip - 1))
        w(x, "QH", "LCH%d" % chip if chip < 9 else "LDATA"); c.unused(x, "-QH")
        for letter in P.HGFE:
            w(x, letter, LAMP_NET[P.lamp_card(chip, letter)])
    for j in range(6):
        x = U("74HCT595", "switch chain %d: %s" % (j, "SR %d-%d" % (8 * j, 8 * j + 7) if j < 4 else
                                                    "the levers" if j == 4 else "the buttons"), S_SCAN, "sw%d" % j)
        w(x, "SRCLK", "SCK"); w(x, "RCLK", "SLATCH"); w(x, "-SRCLR", "VCC")
        w(x, "-OE", "SROEN" if j < 4 else "GND")
        w(x, "SER", "SDIN" if j == 0 else "SCH%d" % (j - 1))
        if j < 5:
            w(x, "QH'", "SCH%d" % j)
        else:
            c.unused(x, "QH'")
        for stage in P.STAGES:
            name = P.switch_card(j, stage)
            q = "Q" + stage
            if j < 4:
                w(x, q, "CD%d" % int(name[2:]))
            elif name:
                w(x, q, SW_NET[name])
            else:
                c.unused(x, q)
    gal("PSW", "levers; RUN, HALT, CONSOLE lamps", S_SCAN)
    gal("PDISP", "lamp source; mode, read / write, MEM lamps", S_SCAN)
    x = U("74HCT541", "SW bits 8-15 onto the card bus: the buttons", S_SCAN)
    w(x, "-OE1", "RDSWN"); w(x, "-OE2", "GND")
    for i, name in enumerate(P.BUTTONS):
        w(x, "A%d" % i, SW_NET[name] if name else "GND"); w(x, "Y%d" % i, "CD%d" % (8 + i))

    # ---- the cable (front edge) and the lines' drivers
    S_CAB = "The panel's cable and the front edge"
    drv = U("74HCT244", "the cable's drivers (100 R series); CCLK for the path listener", S_CAB)
    w(drv, "-1G", "GND"); w(drv, "-2G", "GND")
    cab = {}
    for i, (src, name) in enumerate((("SCK", "SCK"), ("LLATCH", "LAMP LATCH"), ("LOADN", "SWITCH LOAD"),
                                     ("LDATA", "LAMP DATA")), 1):
        w(drv, "1A%d" % i, src); w(drv, "1Y%d" % i, "%s_D" % src)
        R("100", "%s_D" % src, "%s_C" % src, "%s series resistor" % name, S_CAB)
        cab[name] = "%s_C" % src
    w(drv, "2A1", "CCLK"); w(drv, "2Y1", "PCLK")
    gnd_unused(drv, ["2A2", "2A3", "2A4"], ["2Y2", "2Y3", "2Y4"])
    inv = U("74HCT14", "SWITCH DATA receiver (inverting: on = 1); MASTER inverted; the HALT LED", S_CAB)
    w(inv, "1A", "SWDATA_C"); w(inv, "1Y", "SDIN")
    w(inv, "2A", "MASTER"); w(inv, "2Y", "MASTERN")
    w(inv, "3A", "HALTL"); w(inv, "3Y", "HALTLED_N")
    gnd_unused(inv, ["4A", "5A", "6A"], ["4Y", "5Y", "6Y"])
    R("10k", "VCC", "SWDATA_C", "SWITCH DATA pull-up (no cable: every switch off)", S_CAB)
    cab["SWITCH DATA"] = "SWDATA_C"
    c.part("J4", "IDC16_RA", "the panel's cable, front edge (16-way, right angle, pointing out)")
    keep(S_CAB, "J4")
    for pin, what in P.CABLE.items():
        if what == "+5V":
            w("J4", str(pin), "VCC")
        elif what == "GND":
            w("J4", str(pin), "GND")
        elif what == "SPARE":
            c.unused("J4", str(pin))
        else:
            w("J4", str(pin), cab[what])
    for i, (led, k) in enumerate((("CONSOLE", "CONMODEN"), ("HALT", "HALTLED_N")), 1):
        c.part("D%d" % i, "LED", "%s LED" % led, value="LED 3mm amber")
        R("1k", "VCC", "%sLED_A" % led, "%s LED resistor" % led, S_CAB)
        w("D%d" % i, "A", "%sLED_A" % led); w("D%d" % i, "K", k)
        keep(S_CAB, "D%d" % i)
    c.finish()
    # the layout (stage 4): the cable's header at the front edge, pointing out (D48); the three lamps in the
    # LED bank at the front edge's top; every label upright with the card standing (D150)
    c.front = ["J4"]
    c.panel = {"J4": ["PANEL"]}
    c.front_rot = {"J4": 270}
    c.front_edge = {"J4": ("crt", 0.0)}
    c.led_label = {"D1": "CONSOLE", "D2": "HALT", "D3": "POWER"}
    c.upright = True
    order = [S_BUS, S_RAM, S_CON, S_DMA, S_LST, S_SCAN, S_CAB]
    c.sheets = sheets(c, [(t, groups[t]) for t in order])
    CARDS[c.name] = c
    return c, G, role

def main():
    c, G, role = build()
    errs = check(c)
    if errs:
        print("\n".join(errs[:60]))
        sys.exit("panel card: %d errors" % len(errs))
    ics = [r for r in c.parts if r.startswith("U")]
    print("panel card OK: %d ICs (%d GALs), %d nets, %d parts" % (len(ics), len(G), len(c.nets), len(c.parts)))
    if "--bom" in sys.argv:
        for (v, pkg), refs in bom(c):
            print("%4d  %-32s %-16s %s" % (len(refs), v, pkg, " ".join(refs[:8]) + (" ..." if len(refs) > 8 else "")))

if __name__ == "__main__":
    main()
