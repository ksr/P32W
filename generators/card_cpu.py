#!/usr/bin/env python3
"""The P32W CPU card (slot 1): docs/cpu-card.md, D56, D58, D59.

The three-bus datapath of docs/microarch.md in 5 V through-hole logic,
designed for this card from the microcode's semantics (microcode/p32ucode.py,
emulator/p32uemu.c). Every GAL is defined here with a behavioural spec and
verified exhaustively (p32gal.py); the whole card runs the real control
store in the gate-level simulator against the reference emulators
(generators/sim_cpu.py).

The cycle (docs/cpu-card.md, "The cycle"): a 24 MHz oscillator, eight
phases a microcycle (3 MHz; 32 MHz and 4 MHz with the clock jumper, D74). At phase 0's start CCLK rises (unless the
cycle is held): the pipeline register takes the next microword and every
destination takes R -- the ONE commit edge. The next microaddress is worked
out during the cycle from that cycle's own signals (the comparison of A and
B, a fault, the opcode arriving on R), so it is ready at the edge. The
register file is written LATE: R and the write address are latched at the
commit and written in phases 0-2 of the next cycle (the write strobe in
phase 1), before that cycle's reads (phases 3-7) -- a write and a read of the
same register in consecutive cycles need no bypass.

    python3 card_cpu.py            # build, check (GALs exhaustively, the netlist electrically), BOM
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "microcode"))
from p32sheets import sheets  # noqa: E402
from p32net import Card, CARDS, check, gal_device, bom, DEV     # noqa: E402
from p32gal import Gal, sop, spec, minimize, eval_sop, TERMS    # noqa: E402
import p32ucode as UC                                           # noqa: E402

E = UC                                                          # the microword's codes
SEQ, MODE, COND, IMM, ASRC, BSRC, RSRC, RDST = E.SEQ, E.MODE, E.COND, E.IMM, E.ASRC, E.BSRC, E.RSRC, E.RDST
HWCR, ISEQ = E.HWCR, E.ISEQ

# ---------------------------------------------------------------- the microword's nets
# Fields the local link carries are named as their J3 lines (bus.md); the
# others u<FIELD><bit> (u<FIELD> for one bit).
J3_FIELDS = {"RSRC": "RSRC", "MEM": "MEM"}

def fnet(name, i=0):
    width = dict(UC.FIELDS)[name]
    if name in J3_FIELDS:
        return "%s%d" % (J3_FIELDS[name], i)
    if name == "LOCK":
        return "LOCKREQ"
    return "u%s" % name if width == 1 else "u%s%d" % (name, i)

def bitnet(k):
    """The net of microword bit k."""
    for name, width in UC.FIELDS:
        if UC.SHIFT[name] <= k < UC.SHIFT[name] + width:
            return fnet(name, k - UC.SHIFT[name])
    return None

def num(v, names):
    """The number the named bits spell (an absent bit -- one an output does not depend on -- is 0)."""
    return sum((1 if v.get(n) else 0) << i for i, n in enumerate(names))

# ---------------------------------------------------------------- GALs
OUT_PINS = sorted(TERMS, key=lambda p: (-TERMS[p], p))           # the pins with the most terms first

class GB:
    """A GAL from specs: outputs get the pins with the terms they need,
    inputs the rest; equations from minimize() unless given. pins: outputs
    held at the pins they had (a GAL whose card is laid out), the others as
    before."""
    def __init__(self, name, function, clock=None, reset=None, pins=None):
        self.name, self.function, self.clock, self.reset = name, function, clock, reset
        self.pins = pins or {}
        self.ins, self.outs = [], []

    def inp(self, *names):
        self.ins += [n for n in names if n not in self.ins]
        return self

    def _eq(self, deps, f, eq, invert=False):
        s = spec(deps, f)
        if eq is not None:
            return sop(eq) if isinstance(eq, str) else eq, s
        g = (lambda v: None if f(v) is None else not f(v)) if invert else f
        return minimize(spec(deps, g)), s

    def reg(self, name, deps, f, reset_high=False, eq=None):
        e, s = self._eq(deps, f, eq, invert=reset_high)
        self.outs.append(("reg", name, e, s, reset_high))
        return self

    def com(self, name, deps, f, eq=None, inverted=False):
        """inverted: an active-low output of a wide decode, written as its
        active-high sum (the 22V10's polarity fuse): the equation, minimized
        or given, is for the pin's complement; f is still the pin's level."""
        e, s = self._eq(deps, f, eq, invert=inverted)
        self.outs.append(("com", name, e, s, inverted))
        return self

    def tri(self, name, deps, f, oe, eq=None):
        e, s = self._eq(deps, f, eq)
        self.outs.append(("tri", name, e, s, oe))
        return self

    def build(self):
        assert len(self.outs) <= 10, (self.name, len(self.outs))
        g = Gal(self.name, self.function, clock=self.clock, reset=self.reset)
        outs = sorted(self.outs, key=lambda o: -len(o[2]))
        pins = list(OUT_PINS)
        used = []
        for kind, name, eq, s, extra in outs:
            pin = self.pins.get(name) or next(p for p in pins if p not in self.pins.values())
            pins.remove(pin)
            used.append(pin)
            if kind == "reg":
                g.reg(name, pin, eq, s, reset_high=extra)
            elif kind == "com":
                g.com(name, pin, eq, s, inverted=bool(extra))
            else:                                       # extra: the output enable, one product term
                oe = sop(extra)
                g.tri(name, pin, eq, s, oe, spec(sorted({nm for t in oe for nm, _ in t}),
                                                 lambda v, oe=oe: eval_sop(oe, v)))
        free = ([] if self.clock else [1]) + list(range(2, 12)) + [13] + sorted(pins)
        ins = [n for n in self.ins if n != self.clock]
        if self.reset and self.reset not in ins:
            ins.append(self.reset)
        assert len(ins) <= len(free), (self.name, "too many inputs", len(ins), len(free))
        for n, pin in zip(ins, free):
            g.inp(n, pin)
        errs = g.check()
        if errs:
            raise SystemExit("GAL %s:\n  %s" % (self.name, "\n  ".join(errs[:20])))
        return g

PH = ["P0", "P1", "P2"]
def phase(v):
    return num(v, PH)

def gal_clkgen():
    """The clock: an 8-phase counter on the 24 MHz oscillator; CLK (the bus's
    clock, high in phases 0-3), CCLK (the commit clock: a rising edge at
    phase 0 unless STALL or HOLD), ACLK (CCLK in an ALUGO word that commits:
    the ALU's operand and function latches), WPH (phases 0-2: the register
    file at its write address) and -WSTB (phase 1: the write strobe). Every
    output is a register on the same oscillator edge: no clock glitches.
    A 22V10 clears its registers at power-up: CLKN, WPHN and WSTBN are made
    as their complements (reset_high), so that power-up is CLK and -CLK
    apart, WPH and WPH_N apart and -WSTB high, the register file not written
    and its latches not driving against it, with the CLOCK switch at STEP
    until the first press (docs/backlog.md, 2026-11-25). The pins are held
    where the laid-out card has them."""
    b = GB("CLKGEN", "clock: phases, CLK, CCLK, ACLK, WPH, -WSTB", clock="OSC",
           pins={"P0": 23, "P1": 22, "P2": 18, "CLK": 19, "CLKN": 17, "CCLK": 20, "ACLK": 16,
                 "WPH": 14, "WPHN": 21, "WSTBN": 15})
    b.inp("STALL", "HOLD", "ALUGOK", "LOADING")
    b.reg("P0", PH, lambda v: not v["P0"])
    b.reg("P1", PH, lambda v: v["P1"] ^ v["P0"])
    b.reg("P2", PH, lambda v: v["P2"] ^ (v["P1"] & v["P0"]))
    b.reg("CLK", PH, lambda v: phase(v) in (7, 0, 1, 2))
    b.reg("CLKN", PH, lambda v: phase(v) not in (7, 0, 1, 2), reset_high=True)
    b.reg("CCLK", PH + ["STALL", "HOLD", "LOADING", "CCLK"],
          lambda v: (phase(v) == 7 and not v["STALL"] and not v["HOLD"] and not v["LOADING"])
          or (phase(v) in (0, 1, 2) and v["CCLK"]))
    b.reg("ACLK", PH + ["STALL", "HOLD", "LOADING", "ALUGOK", "ACLK"],
          lambda v: (phase(v) == 7 and not v["STALL"] and not v["HOLD"] and not v["LOADING"] and v["ALUGOK"])
          or (phase(v) in (0, 1, 2) and v["ACLK"]))
    b.reg("WPH", PH, lambda v: phase(v) in (7, 0, 1))
    b.reg("WPHN", PH, lambda v: phase(v) not in (7, 0, 1), reset_high=True)
    b.reg("WSTBN", PH, lambda v: phase(v) != 0, reset_high=True)
    return b.build()

def gal_cksel():
    """The CPU card's oscillator OSC (D74, D76): the debug card's XCLK while
    it asks (-XCLKEN low); else, with the CLOCK switch at STEP, the CLOCK
    STEP button (one edge a press: one of the eight phases); else the 32
    MHz oscillator with the speed jumper fitted (-FAST low), the 24 MHz one
    without. A combinational mux (the -7 grade): change the source only with
    the machine held in RESET -- a change mid-cycle could cut a phase short."""
    S = ["XCLKENN", "STEPSW", "FASTN"]
    b = GB("CKSEL", "the clock source").inp("OSC24", "OSC32", "MSTEP", "XCLK", *S)
    def osc(v):
        if not v["XCLKENN"]:
            return v["XCLK"]
        if v["STEPSW"]:
            return v["MSTEP"]
        return v["OSC24"] if v["FASTN"] else v["OSC32"]
    b.com("OSC", ["OSC24", "OSC32", "MSTEP", "XCLK"] + S, osc)
    return b.build()

def gal_panel():
    """Reset, run / step and halt (the front panel). Commits happen at the
    oscillator edge that ends phase 7 when neither STALL nor HOLD. STEP
    (debounced) allows one commit (MICRO) or commits up to the next
    instruction boundary (INSTR); HALT stops the clock until reset."""
    b = GB("PANEL", "reset, run / step, halt", clock="OSC")
    b.inp(*PH).inp("STALL", "STEPBTN", "RUNSW", "MODESW", "NBOUND", "RESBTN", "PWROK", "HALTMODE", "WAITHOLD", "LDBUSY")
    def commit(v):
        return phase(v) == 7 and not v["STALL"] and not v["HOLD"]
    b.reg("RESET", ["RESBTN", "PWROK", "LDBUSY"], lambda v: v["RESBTN"] or not v["PWROK"] or v["LDBUSY"])
    b.reg("STEPS", ["STEPBTN"], lambda v: v["STEPBTN"])
    b.reg("STEPQ", ["RESET", "STEPBTN", "STEPS", "STEPQ", "STALL", "HOLD", "MODESW", "NBOUND"] + PH,
          lambda v: not v["RESET"] and ((v["STEPBTN"] and not v["STEPS"]) or
                                        (v["STEPQ"] and not (commit(v) and (not v["MODESW"] or v["NBOUND"])))))
    b.reg("HALTED", ["RESET", "HALTED", "STALL", "HOLD", "HALTMODE"] + PH,
          lambda v: not v["RESET"] and (v["HALTED"] or (commit(v) and v["HALTMODE"])))
    b.com("HOLD", ["RESET", "HALTED", "WAITHOLD", "RUNSW", "STEPQ"],
          lambda v: not v["RESET"] and (v["HALTED"] or v["WAITHOLD"] or (not v["RUNSW"] and not v["STEPQ"])))
    b.com("RESN", ["RESET"], lambda v: not v["RESET"])
    b.com("RUNLEDN", ["HOLD"], lambda v: v["HOLD"])
    b.com("HALTLEDN", ["HALTED"], lambda v: not v["HALTED"])
    return b.build()

LDADDR = ["LDA8", "LDA9", "LDA10", "LDA11", "LDA12"] + ["LDA%d" % i for i in range(8)] + ["LDA13"]
RESET_TICKS = 8 * 7     # oscillator periods from a reset's source let go to -RES high, the load preloaded (sims)
LOAD_WORDS = 1 << 14                                    # the microaddress: 14 bits (NCOND, NSTEP, NOP, NUSEQ)

def gal_loader():
    """The control store's loader (milestone 4, explore/5mhz): the store is
    seven CY7C199 (15 ns) in place of the flash's 55 ns, filled from the
    seven flash chips at every reset. A reset (the RESET button, or PWROK
    low: power-on, the supervisor, the debug card's reset) clears the
    count and makes BUSY, which holds RESET (PANEL). Once the reset's
    source has gone, LOADING rises at phase 4: the count (four 74HCT161,
    LDCLK) is the address -- the flash's directly, the SRAMs' through the
    opcode mux's fourth input (NEXT: OPS = 3 in reset) and two 74ACT157 --,
    the flash drives the microword lines (UW) and -SWE writes the SRAMs in
    phases 6-7; the count steps at phase 1. Every loader signal changes at
    one phase only (the timing: LOADING and the clear at phase 4, the
    count at 1, -SWE at 6 and 0), at least three phases from the edges
    that take it; the count's carry chain starts from VCC, so it hangs on
    the count alone. CCLK does not rise while
    LOADING (CLKGEN): the pipeline register keeps the reset word it took
    before. At 16384 (DONE) the count stops, LOADING falls, and for four
    more microcycles the machine is held in reset with the store read
    again, so the pipeline register takes the reset word from the SRAMs;
    then BUSY falls. 16384 microcycles: 3.3 ms at 5 MHz."""
    b = GB("LOADER", "control-store loader: count, -SWE, LOADING, BUSY", clock="OSC")
    b.inp(*PH).inp("RESBTN", "PWROK", "DONE")
    src = lambda v: v["RESBTN"] or not v["PWROK"]
    nxt = lambda v: (phase(v) + 1) & 7                  # (the phase the register's new value is seen in)
    post = lambda v: v["BUSY"] and v["DONE"] and not v["LOADING"] and nxt(v) == 0
    D = ["RESBTN", "PWROK"]
    b.reg("LDCLRN", D + PH + ["LDCLRN"], lambda v: (not src(v)) if nxt(v) == 4 else v["LDCLRN"])
    b.reg("LDCLK", PH, lambda v: nxt(v) in (1, 2, 3, 4))
    b.reg("LOADING", D + PH + ["BUSY", "DONE", "LOADING"],
          lambda v: (v["BUSY"] and not src(v) and not v["DONE"]) if nxt(v) == 4 else v["LOADING"])
    b.com("LOADN", ["LOADING"], lambda v: not v["LOADING"])
    b.reg("SWEN", PH + ["LOADING"], lambda v: not (v["LOADING"] and nxt(v) in (6, 7)),
          reset_high=True)                              # (high from power-up: no write before the first edge)
    PD = D + PH + ["BUSY", "DONE", "LOADING"]
    b.reg("LP0", PD + ["LP0"], lambda v: not src(v) and (v["LP0"] ^ post(v)))
    b.reg("LP1", PD + ["LP0", "LP1"], lambda v: not src(v) and (v["LP1"] ^ (v["LP0"] and post(v))))
    b.reg("BUSY", PD + ["LP0", "LP1"], lambda v: src(v) or (v["BUSY"] and not (post(v) and v["LP0"] and v["LP1"])),
          reset_high=True)                              # (busy from power-up: the store is loaded however PWROK comes)
    return b.build()

STEPS4 = ["STEP0", "STEP1", "STEP2", "STEP3"]
def nextstate(v):
    """(NUSEQ, NSTEP, NISEQ, OPS, NBOUND) for the next microaddress; None = don't care.
    OPS: the opcode mux -- 0 IR[31:24], 1 R[31:24] (the instruction being fetched), 2 the sequence id,
    3 the control-store loader's count (milestone 4): in reset, while it counts and once it has stopped
    at 16384, whose low 8 bits are 0, the reset sequence's id (ISEQ RESET = 0)."""
    if v["RESET"]:
        return 1, 0, ISEQ["RESET"], 3, 0
    if v["GOTRAP"]:
        return 1, 0, ISEQ["TRAP"], 2, 0
    if v["GOINTR"]:
        return 1, 0, ISEQ["INTR"], 2, 0
    seq = num(v, ["SEQ0", "SEQ1"])
    if seq == SEQ["TRAP"]:
        return None                                     # (EVENTS raises GOTRAP with it)
    if seq == SEQ["NEXT"]:
        step = num(v, STEPS4)
        if v["USEQ"]:
            return 1, (step + 1) & 15, num(v, ["ISEQ0", "ISEQ1"]), 2, 0
        return 0, (step + 1) & 15, None, 1 if step == 0 else 0, 0
    return 0, 0, None, 0, 1                             # END: the next fetch (step 0's word is FETCH for any opcode)

def gal_next():
    """The sequencer: the next microaddress's sequence, step and opcode
    source, from the current one (the microaddress register) and this
    cycle's events."""
    deps = ["USEQ"] + STEPS4 + ["ISEQ0", "ISEQ1", "SEQ0", "SEQ1", "RESET", "GOTRAP", "GOINTR"]
    b = GB("NEXT", "sequencer: the next microaddress").inp(*deps)
    def part(sel):
        def f(v):
            r = nextstate(v)
            return None if r is None else sel(r)
        return f
    def bit(x, i):
        return None if x is None else (x >> i) & 1
    b.com("NUSEQ", deps, part(lambda r: r[0]))
    for i in range(4):
        b.com("NSTEP%d" % i, deps, part(lambda r, i=i: bit(r[1], i)))
    for i in range(2):
        b.com("NISEQ%d" % i, deps, part(lambda r, i=i: bit(r[2], i)))
        b.com("OPS%d" % i, deps, part(lambda r, i=i: bit(r[3], i)))
    b.com("NBOUND", deps, part(lambda r: r[4]))
    return b.build()

CONDS = ["C0", "C1", "C2"]
def gal_cond():
    """The condition for the next microaddress's bit 0, as the microcode
    means it: on the state AFTER this cycle's edge. A word that latches the
    ALU's operands (ALUGO) is tested on the live comparison of A and B; a
    later word on the flags latched then. FFLT / MMUFLT: the trap being
    entered came from a fault in a fetch / from the MMU / data card. FIRSTN
    is FIRST_N | FC2 (an OR gate): a bus error decided a cycle later is no
    fault in this cycle's fetch, so EPC = PC - 4, the access that faulted.
    (No pin was free for FC2 here; FIRSTN serves FFLT alone.)"""
    b = GB("COND", "the condition; compare flags; fault flags", clock="CCLK", reset="RESN")
    b.inp("CMPEQ", "CMPLT", "CMPLTU", "ALUGOK", *CONDS).inp("CRILL", "CRHW", "FAULT", "FIRSTN", "GOTRAP",
                                                        "GOINTR", "SEQNEXT")
    live = {COND["EQ"]: ("CMPEQ", "EQF"), COND["LT"]: ("CMPLT", "LTF"), COND["LTU"]: ("CMPLTU", "LTUF")}
    def ncond(v):
        if not v["SEQNEXT"]:
            return 0
        c = num(v, CONDS)
        if c in live:
            a, f = live[c]
            return v[a] if v["ALUGOK"] else v[f]
        return {COND["ZERO"]: 0, COND["CRILL"]: v["CRILL"], COND["CRHW"]: v["CRHW"],
                COND["FFAULT"]: v["FFLT"], COND["MMUF"]: v["MMUFLT"]}[c]
    def lit(c):
        return " & ".join(("" if c >> i & 1 else "!") + "C%d" % i for i in range(3))
    terms = []
    for c, (a, f) in live.items():
        terms += ["SEQNEXT & %s & ALUGOK & %s" % (lit(c), a), "SEQNEXT & %s & !ALUGOK & %s" % (lit(c), f)]
    for c, x in ((COND["CRILL"], "CRILL"), (COND["CRHW"], "CRHW"), (COND["FFAULT"], "FFLT"), (COND["MMUF"], "MMUFLT")):
        terms.append("SEQNEXT & %s & %s" % (lit(c), x))
    b.com("NCOND", ["SEQNEXT", "ALUGOK", "CMPEQ", "CMPLT", "CMPLTU", "EQF", "LTF", "LTUF", "CRILL", "CRHW",
                    "FFLT", "MMUFLT"] + CONDS, ncond, eq=" | ".join(terms))
    for a, f in live.values():
        b.reg(f, ["ALUGOK", a, f], lambda v, a=a, f=f: v[a] if v["ALUGOK"] else v[f])
    b.reg("FFLT", ["GOTRAP", "FAULT", "FIRSTN", "FFLT"],
          lambda v: (v["FAULT"] and not v["FIRSTN"]) if v["GOTRAP"] else v["FFLT"])
    b.reg("MMUFLT", ["GOTRAP", "GOINTR", "FAULT", "MMUFLT"],
          lambda v: v["FAULT"] if v["GOTRAP"] else (0 if v["GOINTR"] else v["MMUFLT"]))
    return b.build()

ZG = ["Z10", "Z42", "Z85", "Z119", "Z1512", "Z1916", "Z2320"]   # IR bit groups that are all 0
ZBITS = {"Z10": range(0, 2), "Z42": range(2, 5), "Z85": range(5, 9), "Z119": range(9, 12),
         "Z1512": range(12, 16), "Z1916": range(16, 20), "Z2320": range(20, 24)}
ZCLASS = {c: m for m, c in UC.ZCLASS.items()}                   # class -> must-be-zero mask
def class_groups(c):
    m = ZCLASS[c]
    gs = [g for g, bits in ZBITS.items() if any(m >> b & 1 for b in bits)]
    assert all(all(m >> b & 1 for b in ZBITS[g]) for g in gs), "a mask splits a zero group"
    return gs

def gal_decode():
    """The decode trap (D18), in step 1 of an instruction: an illegal opcode
    or a must-be-zero field that is not, ILLEGAL; a privileged opcode in user
    mode, PRIVILEGE. VA, VB: the must-be-zero check, split for terms."""
    ZC = ["ZC0", "ZC1", "ZC2"]
    b = GB("DECODE", "decode trap: illegal / privileged").inp(*ZG).inp(*ZC).inp("LEGAL", "PRIV", "SUPER", "FIRST1N")
    def viol(v, classes):
        c = num(v, ZC)
        return c in classes and not all(v[g] for g in class_groups(c))
    def lit(c):
        return " & ".join(("" if c >> i & 1 else "!") + "ZC%d" % i for i in range(3))
    A_, B_ = (1, 2, 3, 7), (4, 5, 6)
    b.com("VA", ZG + ZC, lambda v: viol(v, A_),
          eq=" | ".join("%s & !%s" % (lit(c), g) for c in A_ for g in class_groups(c)))
    nz16 = ["Z10", "Z42", "Z85", "Z119", "Z1512"]
    assert set(class_groups(6)) == set(nz16) and set(class_groups(4)) == set(nz16) | {"Z2320"} \
        and set(class_groups(5)) == set(ZG)
    b.com("NZ16", nz16, lambda v: not all(v[g] for g in nz16), eq=" | ".join("!" + g for g in nz16))
    b.com("VB", ["NZ16", "Z1916", "Z2320"] + ZC,
          lambda v: num(v, ZC) in B_ and (v["NZ16"] or (num(v, ZC) in (4, 5) and not v["Z2320"])
                                           or (num(v, ZC) == 5 and not v["Z1916"])),
          eq="%s & NZ16 | %s & NZ16 | %s & NZ16 | %s & !Z2320 | %s & !Z2320 | %s & !Z1916"
             % (lit(4), lit(5), lit(6), lit(4), lit(5), lit(5)))
    ill = lambda v: not v["LEGAL"] or v["VA"] or v["VB"]
    b.com("DECTRAP", ["FIRST1N", "LEGAL", "VA", "VB", "PRIV", "SUPER"],
          lambda v: not v["FIRST1N"] and (ill(v) or (v["PRIV"] and not v["SUPER"])))
    b.com("DCODE0", ["LEGAL", "VA", "VB"], ill)
    b.com("DCODE1", ["LEGAL", "VA", "VB", "PRIV", "SUPER"], lambda v: not ill(v) and v["PRIV"] and not v["SUPER"])
    return b.build()

def gal_events():
    """This cycle's events: an abort (reset, a decode trap, a fault: the
    cycle's effects suppressed), trap entry, interrupt entry (at an END, IE
    and a pending enabled line as the cycle began, not at trap entry's end,
    D20), the commit of an ALUGO, WAIT holding, HALT, and the cause latch's
    load and source (0 RAISE, 1 the fault cause, 2 the decode cause, 3 the
    interrupt level). A bus error decided a cycle later (FAULT with FC2,
    milestone 2) takes the fault cause ahead of a decode trap: the cycle it
    aborts may be the step after a fetch that had no -ACK."""
    M = ["MODE0", "MODE1", "MODE2"]
    deps = ["RESET", "DECTRAP", "FAULT", "FC2", "SEQ0", "SEQ1"] + M + ["ALUGO", "IE", "ANYPN"]
    b = GB("EVENTS", "abort, trap / interrupt entry, cause select").inp(*deps)
    def ab(v):
        return v["RESET"] or v["DECTRAP"] or v["FAULT"]
    def seq(v):
        return num(v, ["SEQ0", "SEQ1"])
    def gotrap(v):
        return not v["RESET"] and (v["DECTRAP"] or v["FAULT"] or seq(v) == SEQ["TRAP"])
    def gointr(v):
        return (not ab(v) and seq(v) in (SEQ["END"], 3) and v["IE"] and not v["ANYPN"]
                and num(v, M) != MODE["TRAPENTER"])
    def csel(v):
        return 1 if v["FAULT"] and v["FC2"] else 2 if v["DECTRAP"] else 1 if v["FAULT"] else 3 if gointr(v) else 0
    b.com("ABORTN", deps, lambda v: not ab(v))
    b.com("GOTRAP", deps, gotrap)
    b.com("GOINTR", deps, gointr)
    b.com("SEQNEXT", deps, lambda v: not ab(v) and seq(v) == SEQ["NEXT"])
    b.com("ALUGOK", deps, lambda v: v["ALUGO"] and not ab(v))
    b.com("WAITHOLD", deps, lambda v: not ab(v) and num(v, M) == MODE["WAIT"] and v["ANYPN"])
    b.com("HALTMODE", deps, lambda v: not ab(v) and num(v, M) == MODE["HALT"])
    b.com("CSEL0", deps, lambda v: csel(v) & 1)
    b.com("CSEL1", deps, lambda v: csel(v) >> 1)
    b.com("CLOADN", deps, lambda v: not (gotrap(v) or gointr(v)))
    return b.build()

CRA = ["CRA0", "CRA1", "CRA2"]
def gal_status():
    """STATUS (S, IE, PS, PIE: bits 0-3): written by MTCR (a hardware CR,
    CRSEL = STATUS), then trap entry (PS = S, PIE = IE, S = 1, IE = 0) or RTE
    (S = PS, IE = PIE) at the edge; S resets to 1. And TLBW for the MMU /
    data card."""
    M = ["MODE0", "MODE1", "MODE2"]
    b = GB("STATUS", "STATUS register; TLBW", clock="CCLK", reset="RESN")
    b.inp(*M).inp("ABORTN", "CRHWWN", *CRA).inp("LR0", "LR1", "LR2", "LR3")
    # helper outputs (fed back inside): the write, trap entry, RTE
    b.com("WRST", ["CRHWWN"] + CRA, lambda v: not v["CRHWWN"] and num(v, CRA) == HWCR["STATUS"])
    b.com("TE", M + ["ABORTN"], lambda v: v["ABORTN"] and num(v, M) == MODE["TRAPENTER"])
    b.com("RT", M + ["ABORTN"], lambda v: v["ABORTN"] and num(v, M) == MODE["RTE"])
    def nxt(v, k):
        cur = lambda i, n: v["LR%d" % i] if v["WRST"] else v[n]
        if v["TE"] and v["RT"]:
            return None
        if k == 0:
            return 1 if v["TE"] else cur(2, "PS") if v["RT"] else cur(0, "SUPER")
        if k == 1:
            return 0 if v["TE"] else cur(3, "PIE") if v["RT"] else cur(1, "IE")
        if k == 2:
            return cur(0, "SUPER") if v["TE"] else cur(2, "PS")
        return cur(1, "IE") if v["TE"] else cur(3, "PIE")
    H = ["WRST", "TE", "RT"]
    b.reg("SUPER", H + ["LR0", "LR2", "SUPER", "PS"], lambda v: nxt(v, 0), reset_high=True)
    b.reg("IE", H + ["LR1", "LR3", "IE", "PIE"], lambda v: nxt(v, 1))
    b.reg("PS", H + ["LR0", "LR2", "SUPER", "PS"], lambda v: nxt(v, 2))
    b.reg("PIE", H + ["LR1", "LR3", "IE", "PIE"], lambda v: nxt(v, 3))
    b.com("TLBW", M + ["ABORTN"], lambda v: v["ABORTN"] and num(v, M) == MODE["TLBW"])
    return b.build()

def gal_imask():
    """IMASK, held inverted (IMN: 1 = disabled; reset: all disabled): the
    pending logic ORs it with the synchronised -IRQ lines, an inverting
    buffer reads it back."""
    b = GB("IMASK", "IMASK register (inverted)", clock="CCLK", reset="RESN")
    b.inp("CRHWWN", *CRA).inp(*["LR%d" % i for i in range(8)])
    for i in range(8):
        b.reg("IMN%d" % i, ["CRHWWN"] + CRA + ["LR%d" % i, "IMN%d" % i],
              lambda v, i=i: (not v["LR%d" % i]) if (not v["CRHWWN"] and num(v, CRA) == HWCR["IMASK"])
              else v["IMN%d" % i], reset_high=True)
    return b.build()

def gal_regaddr(port):
    """One register-file port's 5-bit address: the IR field the 4:1 mux
    picked (F, with SP = 15) through the r15 bank rule (15 in supervisor
    mode is 31, the other SP), or the microword's constant (RSEL 4), or the
    CR table's address (RSEL 5). The write port sends r0 to the sink, 28."""
    F = ["F0", "F1", "F2", "F3"]
    K = ["K%d" % i for i in range(5)]
    CR = ["CR%d" % i for i in range(5)]
    b = GB("REG" + port, "register address, port %s" % port).inp(*F).inp(*K).inp(*CR).inp("RSEL2", "RSEL0", "SUPER")
    write = port == "W"
    def addr(v):
        if v["RSEL2"]:
            return num(v, CR) if v["RSEL0"] else num(v, K)
        f = num(v, F)
        if write and f == 0:
            return E.R_SINK
        return 31 if (f == 15 and v.get("SUPER")) else f      # (bits 0-3 are the same either way)
    sink = " | !RSEL2 & !F0 & !F1 & !F2 & !F3"
    for i in range(5):
        if i < 4:
            eq = "RSEL2 & RSEL0 & CR%d | RSEL2 & !RSEL0 & K%d | !RSEL2 & F%d" % (i, i, i)
            deps = ["RSEL2", "RSEL0", "CR%d" % i, "K%d" % i] + (F if write else ["F%d" % i])
        else:
            eq = "RSEL2 & RSEL0 & CR4 | RSEL2 & !RSEL0 & K4 | !RSEL2 & F0 & F1 & F2 & F3 & SUPER"
            deps = ["RSEL2", "RSEL0", "CR4", "K4", "SUPER"] + F
        if write and (E.R_SINK >> i) & 1:
            eq += sink
        b.com("O%d" % i, deps, lambda v, i=i: addr(v) >> i & 1, eq=eq)
    return b.build()

def gal_rdec():
    """R's sources on this card besides the ones a 74HCT138 decodes: LUI's
    upper half, the zero fill of each byte (for an immediate, CAUSE and the
    CPU's hardware CRs) and which hardware CR this card drives."""
    IM = ["IMM0", "IMM1", "IMM2"]
    deps = ["IMMN", "CRHWRN", "CAUSEN"] + IM + CRA
    b = GB("RDEC", "R source enables: LUI, zero fill, CPU CRs").inp(*deps)
    def cpucr(v, which=None):
        c = num(v, CRA)
        return not v["CRHWRN"] and (c in (HWCR["STATUS"], HWCR["IPEND"], HWCR["IMASK"]) if which is None else c == which)
    lui = lambda v: not v["IMMN"] and num(v, IM) == IMM["LUI"]
    nonlui = lambda v: not v["IMMN"] and num(v, IM) != IMM["LUI"]
    b.com("RLUIN", deps, lambda v: not lui(v))
    b.com("Z1N", deps, lambda v: not (not v["IMMN"] or not v["CAUSEN"] or cpucr(v)))
    b.com("Z2N", deps, lambda v: not (nonlui(v) or not v["CAUSEN"] or cpucr(v)))
    b.com("Z3N", deps, lambda v: not (nonlui(v) or cpucr(v)))
    b.com("RSTATN", deps, lambda v: not cpucr(v, HWCR["STATUS"]))
    b.com("RIPENDN", deps, lambda v: not cpucr(v, HWCR["IPEND"]))
    b.com("RIMASKN", deps, lambda v: not cpucr(v, HWCR["IMASK"]))
    return b.build()

def gal_abdec():
    """A's and B's sources (the register file only outside the write
    phases), the store data's lane selects, and the sign bits inverted for
    the signed comparison."""
    deps = ["ASRC0", "ASRC1", "BSRC0", "BSRC1", "WPH"]
    b = GB("ABDEC", "A / B source enables; size decode").inp(*deps).inp("SIZE0", "SIZE1")
    a = lambda v: num(v, ["ASRC0", "ASRC1"])
    bs = lambda v: num(v, ["BSRC0", "BSRC1"])
    b.com("AREGN", deps, lambda v: not (a(v) == ASRC["REG"] and not v["WPH"]))
    b.com("APCN", deps, lambda v: not (a(v) == ASRC["PC"]))
    b.com("BREGN", deps, lambda v: not (bs(v) == BSRC["REG"] and not v["WPH"]))
    b.com("BIMM", deps, lambda v: bs(v) == BSRC["IMM"])
    b.com("BYTE", ["SIZE0", "SIZE1"], lambda v: not v["SIZE0"] and not v["SIZE1"])
    b.com("NOTWORD", ["SIZE1"], lambda v: not v["SIZE1"])
    return b.build()

def imm_value(mode, ir):
    """The immediate unit onto B, as p32uemu's imm_unit()."""
    i16 = ir & 0xFFFF
    s16 = i16 - 0x10000 if i16 & 0x8000 else i16
    return {IMM["SEXT16"]: s16, IMM["ZEXT16"]: i16, IMM["LUI"]: i16 << 16, IMM["BR"]: s16 << 2,
            IMM["J"]: ((ir & 0xFFFFFF) - (0x1000000 if ir & 0x800000 else 0)) << 2, IMM["FOUR"]: 4,
            IMM["ZERO"]: 0, IMM["INC8"]: (ir & 0xFF) - (0x100 if ir & 0x80 else 0)}[mode] & 0xFFFFFFFF

def imm_sources(k):
    """The IR bits B bit k can come from (in any mode)."""
    src = set()
    for mode in IMM.values():
        for bit in range(24):
            if imm_value(mode, 1 << bit) >> k & 1 != imm_value(mode, 0) >> k & 1:
                src.add(bit)
    return sorted(src)

IMM_GROUPS = [range(0, 8), range(8, 16), range(16, 20), range(20, 24), range(24, 28), range(28, 32)]
def gal_imm(n):
    bits = IMM_GROUPS[n]
    IM = ["IMM0", "IMM1", "IMM2"]
    srcs = sorted({s for k in bits for s in imm_sources(k)})
    b = GB("IMM%d" % n, "immediate unit onto B, bits %d-%d" % (bits[0], bits[-1])).inp(*IM).inp(*["IR%d" % s for s in srcs])
    b.inp("BIMM")
    for k in bits:
        deps = IM + ["IR%d" % s for s in imm_sources(k)]
        b.tri("B%d" % k, deps, lambda v, k=k, ss=imm_sources(k): imm_value(num(v, IM), sum(v["IR%d" % s] << s for s in ss)) >> k & 1,
              "BIMM")
    return b.build()

def gal_idx(n):
    """The address adder's index: B shifted left by IR[1:0] (scale 1-8, D59), bits 8n-8n+7."""
    bits = range(8 * n, 8 * n + 8)
    srcs = [i for i in range(8 * n - 3, 8 * n + 8) if i >= 0]
    b = GB("IDX%d" % n, "the index, B << IR[1:0], bits %d-%d" % (bits[0], bits[-1])).inp("IR0", "IR1")
    b.inp(*["BB%d" % i for i in srcs]).inp("IDX")
    for k in bits:
        deps = ["IR0", "IR1"] + ["BB%d" % i for i in range(max(0, k - 3), k + 1)]
        b.tri("O%d" % k, deps, lambda v, k=k: (k - num(v, ["IR0", "IR1"]) >= 0) and v["BB%d" % (k - num(v, ["IR0", "IR1"]))],
              "IDX")
    return b.build()

# The comparator in GALs (D72): the 74HCT85 tree took 150 ns at worst
# case, three levels; no faster '85 is made in DIP. Each nibble's GT and LT
# straight from its eight bits (one level), then one GAL for EQ, LTU, LT.
NIB_A = ["A0", "A1", "A2", "A3"]
NIB_B = ["B0", "B1", "B2", "B3"]

def _nib(v, xs):
    return num(v, xs)

def gal_cmpn(k):
    """A nibble of A against B's (bits 4k..4k+3): GT, LT."""
    b = GB("CMP%d" % k, "compare bits %d-%d" % (4 * k, 4 * k + 3)).inp(*NIB_A).inp(*NIB_B)
    d = NIB_A + NIB_B
    b.com("GT", d, lambda v: _nib(v, NIB_A) > _nib(v, NIB_B))
    b.com("LT", d, lambda v: _nib(v, NIB_A) < _nib(v, NIB_B))
    return b.build()

def gal_cmp7():
    """Bits 28-31: GT, LT unsigned, GTS, LTS signed (bit 31 the sign: the
    low three bits' compare, G3 / L3, then the top bit's)."""
    b = GB("CMP7", "compare bits 28-31, unsigned and signed").inp(*NIB_A).inp(*NIB_B)
    d = NIB_A + NIB_B
    lo = lambda v, xs: num(v, xs[:3])
    b.com("GT", d, lambda v: _nib(v, NIB_A) > _nib(v, NIB_B))
    b.com("LT", d, lambda v: _nib(v, NIB_A) < _nib(v, NIB_B))
    b.com("G3", d[:3] + d[4:7], lambda v: lo(v, NIB_A) > lo(v, NIB_B))
    b.com("L3", d[:3] + d[4:7], lambda v: lo(v, NIB_A) < lo(v, NIB_B))
    b.com("GTS", ["A3", "B3", "G3"], lambda v: (not v["A3"] and v["B3"]) or (v["A3"] == v["B3"] and v["G3"]))
    b.com("LTS", ["A3", "B3", "L3"], lambda v: (v["A3"] and not v["B3"]) or (v["A3"] == v["B3"] and v["L3"]))
    return b.build()

CGT = ["GT%d" % k for k in range(8)]
CLT = ["LT%d" % k for k in range(8)]

def _cascade(v, g, l):
    """LT of nibbles g / l (high first): the highest unequal one's."""
    for gk, lk in zip(reversed(g), reversed(l)):
        if v[gk] and v[lk]:
            return None                             # (a nibble is never both)
        if v[lk]:
            return True
        if v[gk]:
            return False
    return False

def _gt(v, g, l):
    r = _cascade(v, l, g)                           # (GT is LT with the roles swapped)
    return r

def gal_cmph():
    """Bits 16-31 from their nibbles: GTHI, LTHI unsigned; GTHIS, LTHIS signed."""
    b = GB("CMPH", "compare bits 16-31").inp(*CGT[4:]).inp(*CLT[4:]).inp("GTS7", "LTS7")
    u = CGT[4:] + CLT[4:]
    sg = CGT[4:7] + ["GTS7"] + CLT[4:7] + ["LTS7"]
    b.com("GTHI", u, lambda v: _gt(v, CGT[4:], CLT[4:]))
    b.com("LTHI", u, lambda v: _cascade(v, CGT[4:], CLT[4:]))
    b.com("GTHIS", sg, lambda v: _gt(v, CGT[4:7] + ["GTS7"], CLT[4:7] + ["LTS7"]))
    b.com("LTHIS", sg, lambda v: _cascade(v, CGT[4:7] + ["GTS7"], CLT[4:7] + ["LTS7"]))
    return b.build()

def gal_cmpf():
    """Bits 0-15 from their nibbles (GTLO, LTLO, fed back), then EQ, LTU and
    LT (signed: the high half's signed compare)."""
    b = GB("CMPF", "compare: EQ, LTU, LT").inp(*CGT[:4]).inp(*CLT[:4]).inp("GTHI", "LTHI", "GTHIS", "LTHIS")
    lo = CGT[:4] + CLT[:4]
    b.com("GTLO", lo, lambda v: _gt(v, CGT[:4], CLT[:4]))
    b.com("LTLO", lo, lambda v: _cascade(v, CGT[:4], CLT[:4]))
    two = lambda v, g, l: _cascade(v, ["GTLO", g], ["LTLO", l])
    b.com("EQ", ["GTLO", "LTLO", "GTHI", "LTHI"], lambda v: not (v["GTLO"] or v["LTLO"] or v["GTHI"] or v["LTHI"]))
    b.com("LTU", ["GTLO", "LTLO", "GTHI", "LTHI"], lambda v: two(v, "GTHI", "LTHI"))
    b.com("LTS", ["GTLO", "LTLO", "GTHIS", "LTHIS"], lambda v: two(v, "GTHIS", "LTHIS"))
    return b.build()

def gal_anyp():
    """Any interrupt pending (PIn low: level n requested and not masked)."""
    P = ["P%d" % k for k in range(8)]
    b = GB("ANYP", "any interrupt pending").inp(*P)
    b.com("ANYPN", P, lambda v: all(v[x] for x in P))
    return b.build()

def gals():
    return {"CLKGEN": gal_clkgen(), "PANEL": gal_panel(), "NEXT": gal_next(), "COND": gal_cond(),
            "DECODE": gal_decode(), "EVENTS": gal_events(), "STATUS": gal_status(), "IMASK": gal_imask(),
            "REGA": gal_regaddr("A"), "REGB": gal_regaddr("B"), "REGW": gal_regaddr("W"), "RDEC": gal_rdec(),
            "ABDEC": gal_abdec(), **{"IMM%d" % n: gal_imm(n) for n in range(6)},
            **{"IDX%d" % n: gal_idx(n) for n in range(4)},
            **{"CMP%d" % k: gal_cmpn(k) for k in range(7)}, "CMP7": gal_cmp7(), "CMPH": gal_cmph(), "CMPF": gal_cmpf(),
            "ANYP": gal_anyp(), "CKSEL": gal_cksel(), "LOADER": gal_loader()}

# ---------------------------------------------------------------- the netlist
def build():
    G = gals()
    c = Card("cpu-card", "P32W CPU CARD")
    role = {}                                           # role -> ref (for the simulation)
    n = [0]
    def U(dev, function, r=None):
        n[0] += 1
        ref = "U%d" % n[0]
        c.part(ref, dev, function)
        if r:
            role[r] = ref
        return ref
    def w(ref, pin, net):
        c.net(net, (ref, pin))
    def gal(name, function, netmap, r=None):
        g = G[name]
        ref = U(gal_device(g), function, r or name)
        dev = c.parts[ref][0]
        from p32net import DEV
        for p, (num_, t) in DEV[dev]["pins"].items():
            if t in ("pwr", "gnd"):
                continue
            if p.startswith("NC") and t == "pas":
                c.unused(ref, p)
                continue
            w(ref, p, netmap.get(p, p))
        return ref
    LR = lambda i: "LR%d" % i
    AB = lambda i: "AB%d" % i
    BB = lambda i: "BB%d" % i
    IR = lambda i: "IR%d" % i

    # ---- clock and control
    osc = U("OSC24M", "24 MHz oscillator (3 MHz microcycle)", "osc")
    w(osc, "EN", "VCC"); w(osc, "OUT", "OSC24")                 # (OSC: the clock jumper's choice, below)
    gal("CLKGEN", "clock: 8 phases, CLK, CCLK, ACLK, WPH, -WSTB",
        {"P0": "PH0", "P1": "PH1", "P2": "PH2", "CLKN": "-CLK", "WPHN": "WPH_N", "WSTBN": "-WSTB"})
    gal("PANEL", "reset, run / step, halt",
        {"P0": "PH0", "P1": "PH1", "P2": "PH2", "RESN": "-RES", "RUNLEDN": "RUNLED_N", "HALTLEDN": "HALTLED_N"})
    inv = U("74HCT14", "debounce RESET / STEP / CLOCK STEP; the ALU's GO toggle", "inv")
    w(inv, "1A", "RESBTN_RAW"); w(inv, "1Y", "RESBTN")
    w(inv, "2A", "STEPBTN_RAW"); w(inv, "2Y", "STEPBTN")
    w(inv, "3A", "GO"); w(inv, "3Y", "GONEXT")
    w(inv, "4A", "CSTEPBTN_RAW"); w(inv, "4Y", "MSTEP")         # (CLOCK STEP: one rising edge a press, D76)
    for k in (5, 6):
        w(inv, "%dA" % k, "GND"); c.unused(inv, "%dY" % k)

    # ---- control store: 7 flash chips (since milestone 4 the image the loader copies into the SRAMs, below),
    # the pipeline register, the microaddress register. The flash is addressed by the loader's count, bit for
    # bit as the SRAMs are while it counts (LDADDR), and drives the microword lines only while LOADING.
    for k in range(UC.WORD_BYTES):
        f = U("SST39SF010A", "control-store image, microword bits %d-%d (copied to the SRAMs at reset)"
              % (8 * k, 8 * k + 7), "ucode%d" % k)
        for a in range(17):
            w(f, "A%d" % a, LDADDR[a] if a < len(LDADDR) else "GND")
        w(f, "-CE", "LOADING_N"); w(f, "-OE", "LOADING_N"); w(f, "-WE", "VCC"); c.unused(f, "NC1", "NC30")
        p = U("74ACT574", "pipeline register, microword bits %d-%d" % (8 * k, 8 * k + 7), "pipe%d" % k)
        w(p, "CLK", "CCLK"); w(p, "-OE", "GND")
        for j in range(8):
            w(f, "DQ%d" % j, "UW%d" % (8 * k + j)); w(p, "D%d" % j, "UW%d" % (8 * k + j))
            bn = bitnet(8 * k + j)
            if bn:
                w(p, "Q%d" % j, bn)
            else:
                c.unused(p, "Q%d" % j)
    ua = U("74HCT574", "microaddress register: sequence, step, internal sequence id", "uaddr")
    w(ua, "CLK", "CCLK"); w(ua, "-OE", "GND")
    for j, (d, q) in enumerate([("NUSEQ", "USEQ")] + [("NSTEP%d" % i, "STEP%d" % i) for i in range(4)] +
                               [("NISEQ0", "ISEQ0"), ("NISEQ1", "ISEQ1"), ("GND", None)]):
        w(ua, "D%d" % j, d)
        if q:
            w(ua, "Q%d" % j, q)
        else:
            c.unused(ua, "Q%d" % j)
    gal("NEXT", "sequencer: the next microaddress", {"SEQ0": fnet("SEQ", 0), "SEQ1": fnet("SEQ", 1)})
    for m in range(4):
        x = U("74F153", "opcode mux, microaddress bits %d-%d" % (5 + 2 * m, 6 + 2 * m))
        w(x, "S0", "OPS0"); w(x, "S1", "OPS1"); w(x, "-1E", "GND"); w(x, "-2E", "GND")
        for h in (1, 2):
            bit = 2 * m + h - 1
            w(x, "%dI0" % h, IR(24 + bit)); w(x, "%dI1" % h, LR(24 + bit))
            w(x, "%dI2" % h, "NISEQ%d" % bit if bit < 2 else "GND"); w(x, "%dI3" % h, "LDA%d" % bit)
            w(x, "%dY" % h, "NOP%d" % bit)
    gal("COND", "the condition; compare and fault flags",
        {"C0": fnet("COND", 0), "C1": fnet("COND", 1), "C2": fnet("COND", 2), "FIRSTN": "FIRSTF_N", "RESN": "-RES"})
    gal("EVENTS", "abort, trap / interrupt entry, cause select",
        {"SEQ0": fnet("SEQ", 0), "SEQ1": fnet("SEQ", 1), "MODE0": fnet("MODE", 0), "MODE1": fnet("MODE", 1),
         "MODE2": fnet("MODE", 2), "ALUGO": fnet("ALUGO"), "ANYPN": "ANYP_N", "ABORTN": "ABORT_N",
         "CLOADN": "CLOAD_N"})
    fs = U("74HCT138", "step decode: FIRST (fetch), FIRST1 (step 1)", "first")
    w(fs, "A", "STEP0"); w(fs, "B", "STEP1"); w(fs, "C", "STEP2"); w(fs, "G1", "VCC")
    w(fs, "-G2A", "USEQ"); w(fs, "-G2B", "STEP3"); w(fs, "Y0", "FIRST_N"); w(fs, "Y1", "FIRST1_N")
    c.unused(fs, *["Y%d" % i for i in range(2, 8)])

    # ---- instruction unit: IR, the decode tables, the must-be-zero check
    for k in range(4):
        x = U("74ABT377", "IR bits %d-%d" % (8 * k, 8 * k + 7), "ir%d" % k)
        w(x, "CLK", "CCLK"); w(x, "-E", "IR_N")
        for j in range(8):
            w(x, "D%d" % j, LR(8 * k + j)); w(x, "Q%d" % j, IR(8 * k + j))
    dop = U("SST39SF010A", "opcode decode table: legal, privileged, zero class, size, signed", "decop")
    dcr = U("SST39SF010A", "control-register decode table: illegal, hardware, address", "deccr")
    for a in range(17):
        w(dop, "A%d" % a, IR(24 + a) if a < 8 else "GND")
        w(dcr, "A%d" % a, IR(16 + a) if a < 4 else "GND")
    for x in (dop, dcr):
        w(x, "-CE", "GND"); w(x, "-OE", "GND"); w(x, "-WE", "VCC"); c.unused(x, "NC1", "NC30")
    for j, nm in enumerate(["LEGAL", "PRIV", "ZC0", "ZC1", "ZC2", "SIZE0", "SIZE1", "SIGNED"]):
        w(dop, "DQ%d" % j, nm)
    for j, nm in enumerate(["CRILL", "CRHW", "CRSEL0", "CRSEL1", "CRSEL2", "CRA3", "CRA4"]):
        w(dcr, "DQ%d" % j, nm)
    c.unused(dcr, "DQ7")
    groups = list(ZBITS.items()) + [("ZSPARE", [])]
    for k in range(4):
        x = U("74HCT4002", "must-be-zero detectors")
        for h, (gname, bits) in enumerate(groups[2 * k:2 * k + 2], 1):
            ins = [IR(b) for b in bits] + ["GND"] * (4 - len(bits))
            for p, net in zip("ABCD", ins):
                w(x, "%d%s" % (h, p), net)
            if bits:
                w(x, "%dY" % h, gname)
            else:
                c.unused(x, "%dY" % h)
        c.unused(x, "NC6", "NC8")
    CRMAP = {"CRA0": "CRSEL0", "CRA1": "CRSEL1", "CRA2": "CRSEL2"}
    gal("DECODE", "decode trap", {"FIRST1N": "FIRST1_N"})

    # ---- register addresses and the register file (two copies, D58)
    for port, gname in (("A", "REGA"), ("B", "REGB"), ("W", "REGW")):
        sel = {"A": "RSA", "B": "RSB", "W": "RSW"}[port]
        for m in range(2):
            x = U("74HCT153", "register port %s: the IR field (A, B, C, SP), bits %d-%d" % (port, 2 * m, 2 * m + 1))
            w(x, "S0", fnet(sel, 0)); w(x, "S1", fnet(sel, 1)); w(x, "-1E", "GND"); w(x, "-2E", "GND")
            for h in (1, 2):
                bit = 2 * m + h - 1
                w(x, "%dI0" % h, IR(20 + bit)); w(x, "%dI1" % h, IR(16 + bit)); w(x, "%dI2" % h, IR(12 + bit))
                w(x, "%dI3" % h, "VCC"); w(x, "%dY" % h, "F%s%d" % (port, bit))
        nm = {"F%d" % i: "F%s%d" % (port, i) for i in range(4)}
        nm.update({"K%d" % i: fnet("RCONST", i) for i in range(5)})
        nm.update({"CR%d" % i: (["CRSEL0", "CRSEL1", "CRSEL2", "CRA3", "CRA4"][i]) for i in range(5)})
        nm.update({"RSEL2": fnet(sel, 2), "RSEL0": fnet(sel, 0)})
        nm.update({"O%d" % i: "R%s%d" % (port, i) for i in range(5)})
        gal(gname, "register address, port %s" % port, nm)
    wl = U("74HCT574", "the late write: its address and enable, latched at the commit", "wlatch")
    w(wl, "CLK", "CCLK"); w(wl, "-OE", "GND")
    for j in range(8):
        d = "RW%d" % j if j < 5 else "REG_N" if j == 5 else "GND"
        w(wl, "D%d" % j, d)
        if j < 6:
            w(wl, "Q%d" % j, "RWL%d" % j if j < 5 else "WEL_N")
        else:
            c.unused(wl, "Q%d" % j)
    for cp in ("A", "B"):
        for m in range(2):
            x = U("74ACT157", "register copy %s: read / write address" % cp)
            w(x, "S", "WPH"); w(x, "-E", "GND")
            for ch in range(1, 5):
                bit = 4 * m + ch - 1
                if bit < 5:
                    w(x, "%dA" % ch, "R%s%d" % (cp, bit)); w(x, "%dB" % ch, "RWL%d" % bit); w(x, "%dY" % ch, "SA%s%d" % (cp, bit))
                else:
                    w(x, "%dA" % ch, "GND"); w(x, "%dB" % ch, "GND"); c.unused(x, "%dY" % ch)
        bus = AB if cp == "A" else BB
        for k in range(4):
            s = U("CY7C199", "register file copy %s, bits %d-%d" % (cp, 8 * k, 8 * k + 7), "rf%s%d" % (cp, k))
            for a in range(15):
                w(s, "A%d" % a, "SA%s%d" % (cp, a) if a < 5 else "GND")
            w(s, "-CE", "GND"); w(s, "-OE", "WPH"); w(s, "-WE", "RFWE_N")
            d = U("74ACT574", "register copy %s: the write data, bits %d-%d" % (cp, 8 * k, 8 * k + 7))
            w(d, "CLK", "CCLK"); w(d, "-OE", "WPH_N")
            r = U("74ACT541", "register copy %s onto %s, bits %d-%d" % (cp, cp, 8 * k, 8 * k + 7))
            w(r, "-OE1", "AREG_N" if cp == "A" else "BREG_N"); w(r, "-OE2", "GND")
            for j in range(8):
                b = 8 * k + j
                w(s, "IO%d" % j, "RF%s%d" % (cp, b)); w(d, "D%d" % j, LR(b)); w(d, "Q%d" % j, "RF%s%d" % (cp, b))
                w(r, "A%d" % j, "RF%s%d" % (cp, b)); w(r, "Y%d" % j, bus(b))

    # ---- PC (bits 31:2) and onto A
    for k in range(8):
        x = U("74F161", "PC bits %d-%d" % (4 * k + 2, 4 * k + 5), "pc%d" % k)
        w(x, "CLK", "CCLK"); w(x, "-CLR", "VCC"); w(x, "-LOAD", "LOADPC_N"); w(x, "ENP", "PCINC")
        w(x, "ENT", "VCC" if k == 0 else "PCC%d" % k)          # (the synchronous cascade: the carry chain
                                                               # settles from the count, PCINC only enables: D71)
        if k < 7:
            w(x, "RCO", "PCC%d" % (k + 1))
        else:
            c.unused(x, "RCO")
        for j, (d, q) in enumerate((("A", "QA"), ("B", "QB"), ("C", "QC"), ("D", "QD"))):
            b = 4 * k + 2 + j
            if b < 32:
                w(x, d, LR(b)); w(x, q, "PC%d" % b)
            else:
                w(x, d, "GND"); c.unused(x, q)
    for k in range(4):
        x = U("74HCT541", "PC onto A, bits %d-%d" % (8 * k, 8 * k + 7))
        w(x, "-OE1", "APC_N"); w(x, "-OE2", "GND")
        for j in range(8):
            b = 8 * k + j
            w(x, "A%d" % j, "PC%d" % b if b >= 2 else "GND"); w(x, "Y%d" % j, AB(b))

    # ---- the immediate unit (onto B)
    for nimm in range(6):
        nm = {"IMM%d" % i: fnet("IMM", i) for i in range(3)}
        nm.update({"B%d" % k: BB(k) for k in IMM_GROUPS[nimm]})
        gal("IMM%d" % nimm, "immediate unit onto B, bits %d-%d" % (IMM_GROUPS[nimm][0], IMM_GROUPS[nimm][-1]), nm)

    # ---- the address adder (D59): A + offset onto R
    def adder_select(b0):
        """A 74F257 of the carry-select (milestone 5): bits b0..b0+3 onto R, with no carry in (A) or one (B), by AGC4."""
        x = U("74F257", "address adder onto R, bits %d-%d: the carry-select" % (b0, b0 + 3))
        w(x, "S", "AGC4"); w(x, "-OE", "RAGU_N")
        for ch in range(1, 5):
            b = b0 + ch - 1
            w(x, "%dA" % ch, "AGS%d" % b); w(x, "%dB" % ch, "AGT%d" % b); w(x, "%dY" % ch, LR(b))
    for m in range(4):
        x = U("74HCT257", "address offset from IR, bits %d-%d" % (4 * m, 4 * m + 3))
        w(x, "S", fnet("AOFF", 0)); w(x, "-OE", fnet("AOFF", 1))
        for ch in range(1, 5):
            b = 4 * m + ch - 1
            w(x, "%dA" % ch, IR(b)); w(x, "%dB" % ch, IR(b + 8) if b < 8 else IR(15)); w(x, "%dY" % ch, "OFS%d" % b)
    for m in range(2):
        x = U("74HCT541", "address offset sign, bits %d-%d" % (16 + 8 * m, 23 + 8 * m))
        w(x, "-OE1", fnet("AOFF", 1)); w(x, "-OE2", "GND")
        for j in range(8):
            w(x, "A%d" % j, IR(15)); w(x, "Y%d" % j, "OFS%d" % (16 + 8 * m + j))
    for nidx in range(4):
        nm = {"IDX": fnet("AOFF", 1)}
        nm.update({"O%d" % k: "OFS%d" % k for k in range(8 * nidx, 8 * nidx + 8)})
        gal("IDX%d" % nidx, "the index, B << IR[1:0], bits %d-%d" % (8 * nidx, 8 * nidx + 7), nm)
    # (explore/5mhz, milestone 5: bits 16-31 a carry-select; these four add them with no carry in, AGS*, four more
    # (at the card's end) with a carry in, AGT*, and four 74F257s choose by AGC4, the carry out of bit 15, onto R)
    for k in range(8):
        x = U("74F283", "address adder bits %d-%d%s" % (4 * k, 4 * k + 3, ", no carry in" if k >= 4 else ""))
        w(x, "C0", "GND" if k in (0, 4) else "AGC%d" % k)
        if k < 7:
            w(x, "C4", "AGC%d" % (k + 1))
        else:
            c.unused(x, "C4")
        for j in range(4):
            b = 4 * k + j
            w(x, "A%d" % (j + 1), AB(b)); w(x, "B%d" % (j + 1), "OFS%d" % b); w(x, "S%d" % (j + 1), "AGS%d" % b)
    for k in range(4):
        if k >= 2:                              # (U115, U116: two of the carry-select's 74F257s, bits 16-23)
            adder_select(4 * k + 8)
            continue
        x = U("74ACT541", "address adder onto R, bits %d-%d" % (8 * k, 8 * k + 7))
        w(x, "-OE1", "RAGU_N"); w(x, "-OE2", "GND")
        for j in range(8):
            w(x, "A%d" % j, "AGS%d" % (8 * k + j)); w(x, "Y%d" % j, LR(8 * k + j))

    # ---- the comparator (D58; in GALs, D72): A vs B
    for k in range(7):
        gal("CMP%d" % k, "compare bits %d-%d" % (4 * k, 4 * k + 3),
            {**{"A%d" % j: AB(4 * k + j) for j in range(4)}, **{"B%d" % j: BB(4 * k + j) for j in range(4)},
             "GT": "CGT%d" % k, "LT": "CLT%d" % k})
    gal("CMP7", "compare bits 28-31, unsigned and signed",
        {**{"A%d" % j: AB(28 + j) for j in range(4)}, **{"B%d" % j: BB(28 + j) for j in range(4)},
         "GT": "CGT7", "LT": "CLT7", "GTS": "CGTS7", "LTS": "CLTS7", "G3": "CG3", "L3": "CL3"})
    gal("CMPH", "compare bits 16-31",
        {**{"GT%d" % k: "CGT%d" % k for k in range(4, 8)}, **{"LT%d" % k: "CLT%d" % k for k in range(4, 8)},
         "GTS7": "CGTS7", "LTS7": "CLTS7", "GTHI": "CGTHI", "LTHI": "CLTHI", "GTHIS": "CGTHIS", "LTHIS": "CLTHIS"})
    gal("CMPF", "compare: EQ, LTU, LT",
        {**{"GT%d" % k: "CGT%d" % k for k in range(4)}, **{"LT%d" % k: "CLT%d" % k for k in range(4)},
         "GTHI": "CGTHI", "LTHI": "CLTHI", "GTHIS": "CGTHIS", "LTHIS": "CLTHIS",
         "GTLO": "CGTLO", "LTLO": "CLTLO", "EQ": "CMPEQ", "LTU": "CMPLTU", "LTS": "CMPLT"})

    # ---- MDR (the store data) and its lanes onto R
    for m in range(8):
        x = U("74ACT157", "MDR input: R or B, bits %d-%d" % (4 * m, 4 * m + 3))     # (74ACT: milestone 5)
        w(x, "S", "MDR_N"); w(x, "-E", "GND")
        for ch in range(1, 5):
            b = 4 * m + ch - 1
            w(x, "%dA" % ch, LR(b)); w(x, "%dB" % ch, BB(b)); w(x, "%dY" % ch, "MDRIN%d" % b)
    for k in range(4):
        x = U("74HCT377", "MDR bits %d-%d" % (8 * k, 8 * k + 7), "mdr%d" % k)
        w(x, "CLK", "CCLK"); w(x, "-E", "MDRLD_N")
        for j in range(8):
            w(x, "D%d" % j, "MDRIN%d" % (8 * k + j)); w(x, "Q%d" % j, "MDR%d" % (8 * k + j))
    x = U("74HCT541", "store data lane 0 onto R")
    w(x, "-OE1", "RMDRS_N"); w(x, "-OE2", "GND")
    for j in range(8):
        w(x, "A%d" % j, "MDR%d" % j); w(x, "Y%d" % j, LR(j))
    for lane, sel in ((1, "BYTE"), (2, "NOTWORD")):
        for m in range(2):
            x = U("74HCT257", "store data lane %d onto R (replicated)" % lane)
            w(x, "S", sel); w(x, "-OE", "RMDRS_N")
            for ch in range(1, 5):
                j = 4 * m + ch - 1
                w(x, "%dA" % ch, "MDR%d" % (8 * lane + j)); w(x, "%dB" % ch, "MDR%d" % j); w(x, "%dY" % ch, LR(8 * lane + j))
    for m in range(4):
        x = U("74HCT253", "store data lane 3 onto R (replicated)")
        w(x, "S0", "SIZE0"); w(x, "S1", "SIZE1"); w(x, "-1OE", "RMDRS_N"); w(x, "-2OE", "RMDRS_N")
        for h in (1, 2):
            j = 2 * m + h - 1
            w(x, "%dI0" % h, "MDR%d" % j); w(x, "%dI1" % h, "MDR%d" % (8 + j)); w(x, "%dI2" % h, "MDR%d" % (24 + j))
            w(x, "%dI3" % h, "GND"); w(x, "%dY" % h, LR(24 + j))

    # ---- the ALU module (D21): operand and function latches, the FPGA, result latches
    for opnd, bus, sels in (("A", AB, ("SELAL_N", "SELAH_N")), ("B", BB, ("SELBL_N", "SELBH_N"))):
        for k in range(4):
            x = U("74LVC574", "ALU operand %s bits %d-%d" % (opnd, 8 * k, 8 * k + 7))
            w(x, "CLK", "ACLK"); w(x, "-OE", sels[k // 2])
            for j in range(8):
                b = 8 * k + j
                w(x, "D%d" % j, bus(b)); w(x, "Q%d" % j, "FD%d" % (b % 16))
    fl = U("74LVC574", "ALU function and GO toggle", "alufn")
    w(fl, "CLK", "ACLK"); w(fl, "-OE", "GND")
    for j in range(8):
        w(fl, "D%d" % j, fnet("ALU", j) if j < 5 else "GONEXT" if j == 5 else "GND")
        if j < 6:
            w(fl, "Q%d" % j, "ALUF%d" % j if j < 5 else "GO")
        else:
            c.unused(fl, "Q%d" % j)
    for k in range(4):
        x = U("74LVC574", "ALU result bits %d-%d onto R" % (8 * k, 8 * k + 7))
        w(x, "CLK", "CKLO" if k < 2 else "CKHI"); w(x, "-OE", "RALU_N")
        for j in range(8):
            b = 8 * k + j
            w(x, "D%d" % j, "FD%d" % (b % 16)); w(x, "Q%d" % j, LR(b))
    lv = U("74LVC244", "5 V -> 3.3 V: the ALU's reset")
    w(lv, "-1G", "GND"); w(lv, "-2G", "GND"); w(lv, "1A1", "-RES"); w(lv, "1Y1", "NANO_RES_N")
    for h, i in [(1, 2), (1, 3), (1, 4)] + [(2, i) for i in range(1, 5)]:
        w(lv, "%dA%d" % (h, i), "GND"); c.unused(lv, "%dY%d" % (h, i))
    nano = U("TANG_NANO_20K", "the ALU: Sipeed Tang Nano 20K (D21)", "nano")
    for i in range(16):
        w(nano, "FD%d" % i, "FD%d" % i)
    for i in range(5):
        w(nano, "ALUF%d" % i, "ALUF%d" % i)
    for p in ("GO", "SELAL_N", "SELAH_N", "SELBL_N", "SELBH_N", "CKLO", "CKHI"):
        w(nano, p, p)
    w(nano, "RES_N", "NANO_RES_N")
    c.unused(nano, "3V3", "3V3B", *[n for n in DEV["TANG_NANO_20K"]["pins"] if n.startswith("IO")])   # (spare FPGA pins)
    reg = U("LD1117V33", "3.3 V for the ALU's latches", "ld1117")
    w(reg, "IN", "VCC"); w(reg, "OUT", "+3V3")
    c.part("C901", "C10U", "3.3 V output"); w("C901", "+", "+3V3"); w("C901", "-", "GND")

    # ---- STATUS, IMASK, interrupts, the cause latch
    gal("STATUS", "STATUS register; TLBW",
        {"MODE0": fnet("MODE", 0), "MODE1": fnet("MODE", 1), "MODE2": fnet("MODE", 2), "ABORTN": "ABORT_N",
         "CRHWWN": "CRHWW_N", "RESN": "-RES", **CRMAP})
    gal("IMASK", "IMASK register (inverted)", {"CRHWWN": "CRHWW_N", "RESN": "-RES", **CRMAP,
                                               **{"IMN%d" % i: "IMN%d" % i for i in range(8)}})
    sy = U("74ACT574", "-IRQ0-7 synchronised (at -CLK rising)", "irqsync")
    w(sy, "CLK", "-CLK"); w(sy, "-OE", "GND")
    for j in range(8):
        w(sy, "D%d" % j, "-IRQ%d" % j); w(sy, "Q%d" % j, "IRQS_N%d" % j)
    ors = [U("74ACT32", "pending = IPEND & IMASK; the register file's -WE; FC2's") for _ in range(3)]
    gates = [(o, g) for o in ors for g in range(1, 5)]
    for nn in range(8):
        o, g = gates[nn]
        w(o, "%dA" % g, "IRQS_N%d" % nn); w(o, "%dB" % g, "IMN%d" % nn); w(o, "%dY" % g, "PI%d" % (7 - nn))
    # (milestone 2: FC2, a bus error decided at the commit, cancels the faulting cycle's late register write,
    # and is no fault in a fetch for COND's FFLT: the faulting access was the cycle before)
    o, g = gates[9]
    w(o, "%dA" % g, "WEL_N"); w(o, "%dB" % g, "FC2"); w(o, "%dY" % g, "WELF_N")
    o, g = gates[8]
    w(o, "%dA" % g, "-WSTB"); w(o, "%dB" % g, "WELF_N"); w(o, "%dY" % g, "RFWE_N")
    o, g = gates[10]
    w(o, "%dA" % g, "FIRST_N"); w(o, "%dB" % g, "FC2"); w(o, "%dY" % g, "FIRSTF_N")
    for o, g in gates[11:]:
        w(o, "%dA" % g, "GND"); w(o, "%dB" % g, "GND"); c.unused(o, "%dY" % g)
    pe = U("74HCT148", "interrupt priority: the lowest pending level (its number on -A2..0)", "prio")
    for k in range(8):
        w(pe, "-I%d" % k, "PI%d" % k)
    w(pe, "-EI", "GND"); c.unused(pe, "-GS", "-EO")
    # (whether any level is pending: in a GAL, 10 ns against the 148's GS,
    # 49: on the path into the next microaddress, D72)
    gal("ANYP", "any interrupt pending", {**{"P%d" % k: "PI%d" % k for k in range(8)}, "ANYPN": "ANYP_N"})
    for k in range(3):
        w(pe, "-A%d" % k, "IRQN%d" % k)
    for m in range(2):
        x = U("74HCT153", "cause mux: RAISE, fault cause, decode cause, interrupt level, bits %d-%d" % (2 * m, 2 * m + 1))
        w(x, "S0", "CSEL0"); w(x, "S1", "CSEL1"); w(x, "-1E", "GND"); w(x, "-2E", "GND")
        for h in (1, 2):
            b = 2 * m + h - 1
            w(x, "%dI0" % h, fnet("RAISE", b)); w(x, "%dI1" % h, "FC%d" % b)
            w(x, "%dI2" % h, "DCODE%d" % b if b < 2 else "GND"); w(x, "%dI3" % h, "IRQN%d" % b if b < 3 else "GND")
            w(x, "%dY" % h, "CIN%d" % b)
    cl = U("74HCT377", "the cause latch: cause 3:0, IRQ (bit 31)", "cause")
    w(cl, "CLK", "CCLK"); w(cl, "-E", "CLOAD_N")
    for j in range(8):
        w(cl, "D%d" % j, "CIN%d" % j if j < 4 else "GOINTR" if j == 4 else "GND")
        if j < 5:
            w(cl, "Q%d" % j, "CQ%d" % j if j < 4 else "CQIRQ")
        else:
            c.unused(cl, "Q%d" % j)
    for fn, ins, outs in (("CAUSE onto R, bits 0-7", ["CQ0", "CQ1", "CQ2", "CQ3"] + ["GND"] * 4, range(0, 8)),
                          ("CAUSE onto R, bits 24-31", ["GND"] * 7 + ["CQIRQ"], range(24, 32)),
                          ("STATUS onto R, bits 0-7", ["SUPER", "IE", "PS", "PIE"] + ["GND"] * 4, range(0, 8))):
        x = U("74HCT541", fn)
        w(x, "-OE1", "RCAUSE_N" if fn.startswith("CAUSE") else "RSTAT_N"); w(x, "-OE2", "GND")
        for j, (a, b) in enumerate(zip(ins, outs)):
            w(x, "A%d" % j, a); w(x, "Y%d" % j, LR(b))
    for fn, src, en in (("IPEND onto R (inverting the -IRQ lines)", "IRQS_N", "RIPEND_N"),
                        ("IMASK onto R (inverting IMN)", "IMN", "RIMASK_N")):
        x = U("74HCT540", fn)
        w(x, "-OE1", en); w(x, "-OE2", "GND")
        for j in range(8):
            w(x, "A%d" % j, "%s%d" % (src, j)); w(x, "Y%d" % j, LR(j))

    # ---- R's other sources: decode, zero fill, LUI
    ra = U("74HCT138", "R source decode, RSRC 0-7", "rsrc0")
    w(ra, "A", "RSRC0"); w(ra, "B", "RSRC1"); w(ra, "C", "RSRC2"); w(ra, "G1", "VCC"); w(ra, "-G2A", "RSRC3"); w(ra, "-G2B", "GND")
    for k, net in ((RSRC["ALU"], "RALU_N"), (RSRC["IMM"], "IMM_N"), (RSRC["MDRS"], "RMDRS_N"), (RSRC["CAUSE"], "RCAUSE_N")):
        w(ra, "Y%d" % k, net)
    c.unused(ra, *["Y%d" % k for k in range(8) if k not in (RSRC["ALU"], RSRC["IMM"], RSRC["MDRS"], RSRC["CAUSE"])])
    rb = U("74HCT138", "R source decode, RSRC 8-15", "rsrc1")
    w(rb, "A", "RSRC0"); w(rb, "B", "RSRC1"); w(rb, "C", "RSRC2"); w(rb, "G1", "RSRC3"); w(rb, "-G2A", "GND"); w(rb, "-G2B", "GND")
    w(rb, "Y%d" % (RSRC["CRHW"] - 8), "CRHWR_N"); w(rb, "Y%d" % (RSRC["AGU"] - 8), "RAGU_N")
    c.unused(rb, *["Y%d" % k for k in range(8) if k not in (RSRC["CRHW"] - 8, RSRC["AGU"] - 8)])
    gal("RDEC", "R source enables: LUI, zero fill, CPU CRs",
        {"IMMN": "IMM_N", "CRHWRN": "CRHWR_N", "CAUSEN": "RCAUSE_N", "IMM0": fnet("IMM", 0), "IMM1": fnet("IMM", 1),
         "IMM2": fnet("IMM", 2), "RLUIN": "RLUI_N", "Z1N": "Z1_N", "Z2N": "Z2_N", "Z3N": "Z3_N", "RSTATN": "RSTAT_N",
         "RIPENDN": "RIPEND_N", "RIMASKN": "RIMASK_N", **CRMAP})
    for k, en in enumerate(("IMM_N", "Z1_N", "Z2_N", "Z3_N")):
        x = U("74HCT541", "zero fill onto R, bits %d-%d" % (8 * k, 8 * k + 7))
        w(x, "-OE1", en); w(x, "-OE2", "GND")
        for j in range(8):
            w(x, "A%d" % j, "GND"); w(x, "Y%d" % j, LR(8 * k + j))
    for k in range(2):
        x = U("74HCT541", "LUI onto R, bits %d-%d" % (16 + 8 * k, 23 + 8 * k))
        w(x, "-OE1", "RLUI_N"); w(x, "-OE2", "GND")
        for j in range(8):
            w(x, "A%d" % j, IR(8 * k + j)); w(x, "Y%d" % j, LR(16 + 8 * k + j))
    gal("ABDEC", "A / B source enables; size decode",
        {"ASRC0": fnet("ASRC", 0), "ASRC1": fnet("ASRC", 1), "BSRC0": fnet("BSRC", 0), "BSRC1": fnet("BSRC", 1),
         "AREGN": "AREG_N", "APCN": "APC_N", "BREGN": "BREG_N"})

    # ---- R's destinations, gated by the abort; the local link's gated lines
    rd = U("74F138", "R destination decode (none while the cycle aborts)", "rdst")
    w(rd, "A", fnet("RDST", 0)); w(rd, "B", fnet("RDST", 1)); w(rd, "C", fnet("RDST", 2))
    w(rd, "G1", "ABORT_N"); w(rd, "-G2A", "GND"); w(rd, "-G2B", "GND")
    for k, net in ((RDST["REG"], "REG_N"), (RDST["PC"], "PC_N"), (RDST["PCMAR"], "PCMAR_N"), (RDST["IR"], "IR_N"),
                   (RDST["MDR"], "MDR_N"), (RDST["CRHW"], "CRHWW_N")):
        w(rd, "Y%d" % k, net)
    c.unused(rd, "Y%d" % RDST["NONE"], "Y%d" % RDST["MAR"])
    ands = [U("74ACT08", "the local link's gated lines; PC load; MDR load") for _ in range(2)]
    agates = [(a, g) for a in ands for g in range(1, 5)]
    for (a, g), (x, y, out) in zip(agates, [(fnet("RDST", 0), "ABORT_N", "RDST0"), (fnet("RDST", 1), "ABORT_N", "RDST1"),
                                            (fnet("RDST", 2), "ABORT_N", "RDST2"), (fnet("PCINC"), "ABORT_N", "PCINC"),
                                            (fnet("MARPC"), "ABORT_N", "MARPC"), (fnet("MARINC"), "ABORT_N", "MARINC"),
                                            ("PC_N", "PCMAR_N", "LOADPC_N"), ("MDRBX_N", "MDR_N", "MDRLD_N")]):
        w(a, "%dA" % g, x); w(a, "%dB" % g, y); w(a, "%dY" % g, out)
    na = U("74HCT00", "MDR from B, gated by the abort")
    w(na, "1A", fnet("MDRB")); w(na, "1B", "ABORT_N"); w(na, "1Y", "MDRBX_N")
    for g in (2, 3, 4):
        w(na, "%dA" % g, "GND"); w(na, "%dB" % g, "GND"); c.unused(na, "%dY" % g)

    # ---- pull-downs on the three buses (nothing drives them in some cycles)
    for bus in ("LR", "AB", "BB"):
        for k in range(4):
            ref = "RN%d" % (len([r for r in c.parts if r.startswith("RN")]) + 1)
            c.part(ref, "RNET9", "%s%d-%d pull-down" % (bus, 8 * k, 8 * k + 7), value="10k x 8 bussed")
            w(ref, "COM", "GND")
            for j in range(8):
                w(ref, "R%d" % (j + 1), "%s%d" % (bus, 8 * k + j))

    # ---- the front panel (front edge, labelled: D48, D55)
    rn = [0]
    def R(value, a, b, fn):
        rn[0] += 1
        ref = "R%d" % rn[0]
        c.part(ref, "R", fn, value=value)
        w(ref, "1", a); w(ref, "2", b)
    for i, (btn, raw) in enumerate((("RESET", "RESBTN_RAW"), ("STEP", "STEPBTN_RAW")), 1):
        c.part("S%d" % i, "SW_PUSH", "%s button" % btn)
        w("S%d" % i, "1", "GND"); w("S%d" % i, "2", raw)
        R("10k", "VCC", raw, "%s pull-up" % btn)
        c.part("C9%02d" % (i + 1), "C100N", "%s debounce" % btn)
        w("C9%02d" % (i + 1), "1", raw); w("C9%02d" % (i + 1), "2", "GND")
    c.part("S3", "SW_DIP2", "RUN / STEP (1), INSTR / MICRO (2)")
    w("S3", "1", "RUNSW"); w("S3", "4", "GND"); w("S3", "2", "MODESW"); w("S3", "3", "GND")
    R("10k", "VCC", "RUNSW", "RUN / STEP pull-up (open = RUN)")
    R("10k", "VCC", "MODESW", "INSTR / MICRO pull-up (open = INSTR)")
    for i, (led, k) in enumerate((("RUN", "RUNLED_N"), ("HALT", "HALTLED_N")), 1):
        c.part("D%d" % i, "LED", "%s LED" % led)
        R("470", "VCC", "%sLED_A" % led, "%s LED resistor" % led)
        w("D%d" % i, "A", "%sLED_A" % led); w("D%d" % i, "K", k)

    # ---- the clock jumper (D74): fitted, -FAST low, a 32 MHz oscillator (a
    # 4 MHz microcycle) in place of the 24; the bus line tells the I/O card's
    # timer to divide by 4. Moved only with the power off: the change could
    # glitch the clock. Its pull-up is the backplane's.
    osc32 = U("OSC32M", "32 MHz oscillator (4 MHz microcycle, D74), in a socket", "osc32")
    w(osc32, "EN", "VCC"); w(osc32, "OUT", "OSC32")
    # the clock source (D76): GAL CKSEL (the -7 grade) picks OSC from the two
    # oscillators, the CLOCK STEP button or the debug card's XCLK
    ck = gal("CKSEL", "the clock source: 24 / 32 MHz, CLOCK STEP, the debug card's XCLK (D76)",
             {"OSC": "OSC", "FASTN": "-FAST", "XCLKENN": "-XCLKEN"}, "cksel")
    c.part("JP1", "JUMPER2", "CLOCK jumper: open 3 MHz, fitted 4 MHz (-FAST)")
    w("JP1", "1", "-FAST"); w("JP1", "2", "GND")
    # the front edge (D76): the CLOCK switch (RUN / STEP, labelled at each end)
    # and the CLOCK STEP button, debounced as STEP and RESET are (10 ms here)
    c.part("S4", "SW_SPDT_RA", "CLOCK switch, front edge: RUN / STEP (labelled at each end)")
    w("S4", "1", "GND"); w("S4", "2", "STEPSW"); w("S4", "3", "VCC")
    c.part("S5", "SW_PUSH", "CLOCK STEP button, front edge")
    w("S5", "1", "GND"); w("S5", "2", "CSTEPBTN_RAW")
    R("100k", "VCC", "CSTEPBTN_RAW", "CLOCK STEP pull-up (with C904: 10 ms)")
    c.part("C904", "C100N", "CLOCK STEP debounce")
    w("C904", "1", "CSTEPBTN_RAW"); w("C904", "2", "GND")
    # the debug card's lines when no debug card is fitted: XCLK low, -XCLKEN high
    R("10k", "XCLK", "GND", "XCLK pull-down (no debug card)")
    R("10k", "VCC", "-XCLKEN", "-XCLKEN pull-up (no debug card)")
    # the base's page bits to the MMU / data card on J3 (D166, explore/5mhz): A 17:12 as an address is formed (the
    # base register, or the PC in a jump), by which the MMU / data card looks the TLB up as MAR loads. Always on: A
    # has pull-downs, so with nothing on A the bits are 0, a guess like any other (checked at the access).
    x = U("74ACT541", "the base's page bits onto J3, BASE12-BASE17 (D166)", "base")
    w(x, "-OE1", "GND"); w(x, "-OE2", "GND")
    for j in range(8):
        if j < 6:
            w(x, "A%d" % j, AB(12 + j)); w(x, "Y%d" % j, "BASE%d" % (12 + j))
        else:
            w(x, "A%d" % j, "GND"); c.unused(x, "Y%d" % j)

    # ---- milestone 4 (explore/5mhz): the control store in SRAM, loaded from the flash at reset (gal_loader)
    # the store's address, SA0-SA13: NCOND, NSTEP0-3 and NUSEQ through two 74ACT157 (the count while
    # LOADING), NOP0-7 from the opcode mux (whose fourth input is the count, NEXT's OPS = 3 in reset)
    sa = {0: "NCOND", 1: "NSTEP0", 2: "NSTEP1", 3: "NSTEP2", 4: "NSTEP3", 13: "NUSEQ"}
    for k in range(UC.WORD_BYTES):
        x = U("CY7C199", "control store, microword bits %d-%d (15 ns, loaded at reset)" % (8 * k, 8 * k + 7),
              "cs%d" % k)
        for a in range(15):
            w(x, "A%d" % a, "SA%d" % a if a in sa else "NOP%d" % (a - 5) if 5 <= a <= 12 else "GND")
        w(x, "-CE", "GND"); w(x, "-OE", "LOADING"); w(x, "-WE", "-SWE")
        for j in range(8):
            w(x, "IO%d" % j, "UW%d" % (8 * k + j))
    for m in range(4):
        x = U("74HCT161", "control-store loader: the count, bits %d-%d" % (4 * m, 4 * m + 3), "ldc%d" % m)
        w(x, "CLK", "LDCLK"); w(x, "-CLR", "LDCLR_N"); w(x, "-LOAD", "VCC"); w(x, "ENP", "LOADING")
        w(x, "ENT", "VCC" if m == 0 else "LDRCO%d" % (m - 1))
        for j, (i, q) in enumerate(zip("ABCD", ("QA", "QB", "QC", "QD"))):
            w(x, i, "GND")
            bit = 4 * m + j
            if bit < 14:
                w(x, q, "LDA%d" % bit)
            elif bit == 14:
                w(x, q, "LDDONE")
            else:
                c.unused(x, q)
        if m < 3:
            w(x, "RCO", "LDRCO%d" % m)
        else:
            c.unused(x, "RCO")
    gal("LOADER", "control-store loader: the count's clock and clear, -SWE, LOADING, BUSY",
        {"P0": "PH0", "P1": "PH1", "P2": "PH2", "BUSY": "LDBUSY", "DONE": "LDDONE", "LDCLRN": "LDCLR_N",
         "SWEN": "-SWE", "LOADN": "LOADING_N"}, "loader")
    for m in range(2):
        x = U("74ACT157", "control-store address: the sequencer's bits or the loader's count (%s)"
              % ("NCOND, NSTEP0-2" if m == 0 else "NSTEP3, NUSEQ"), "csmux%d" % m)
        w(x, "S", "LOADING"); w(x, "-E", "GND")
        for h in range(4):
            a = [0, 1, 2, 3, 4, 13, None, None][4 * m + h]
            if a is None:
                w(x, "%dA" % (h + 1), "GND"); w(x, "%dB" % (h + 1), "GND"); c.unused(x, "%dY" % (h + 1))
                continue
            w(x, "%dA" % (h + 1), sa[a]); w(x, "%dB" % (h + 1), LDADDR[a]); w(x, "%dY" % (h + 1), "SA%d" % a)
    # explore/5mhz, milestone 5: the address adder's carry-select, bits 16-31 added with a carry in (AGT*), and the
    # last two of its 74F257s (bits 24-31; the first two are U115, U116)
    for k in range(4, 8):
        x = U("74F283", "address adder bits %d-%d, a carry in" % (4 * k, 4 * k + 3))
        w(x, "C0", "VCC" if k == 4 else "AGD%d" % k)
        if k < 7:
            w(x, "C4", "AGD%d" % (k + 1))
        else:
            c.unused(x, "C4")
        for j in range(4):
            b = 4 * k + j
            w(x, "A%d" % (j + 1), AB(b)); w(x, "B%d" % (j + 1), "OFS%d" % b); w(x, "S%d" % (j + 1), "AGT%d" % b)
    adder_select(24)
    adder_select(28)
    c.finish()
    # the front panel (D48, D55, D76; D80 lists it): the buttons, the switches
    # and the LEDs (in the bank) down the front edge, each labelled; the DIP
    # switch's levers across the edge, each position at its end (open: RUN,
    # INSTR; closed: STEP, MICRO)
    c.front = ["S1", "S2", "S3", "S4", "S5", "U162"]              # (U162, the ALU: its USB-C at the edge)
    c.panel = {"S1": ["RESET"], "S2": ["STEP"], "S3": [("STEP", "RUN"), ("MICRO", "INSTR")],
               "S4": ["CLOCK", "RUN / STEP"], "S5": ["CLOCK STEP"]}
    c.front_rot = {"U162": 270}
    c.edge_row = ["JP1"]                                         # (the CLOCK jumper at the edge, labelled: D74)
    c.front_edge = {"S4": ("crt", 0.25), "U162": ("crt", 0.5)}  # (S4's tab pads overhang its outline: 0.5 mm from the edge)
    us = lambda a, b: ["U%d" % i for i in range(a, b + 1)]
    # the schematic's sheets (generators/p32sheets.py): a sheet a function
    c.sheets = sheets(c, [
        ("Clock and the front panel", [["U1", "U194", "U195", "U2", "U3", "U4"],
                                      ["S1", "R1", "C902", "S2", "R2", "C903", "S3", "R3", "R4"],
                                      ["S4", "S5", "R7", "C904", "R8", "R9", "JP1", "D1", "R5", "D2", "R6"]]),
        ("Control store and the pipeline register", [["U5", "U7", "U9", "U11", "U13", "U15", "U17"],
                                                    us(197, 203), ["U6", "U8", "U10", "U12", "U14", "U16", "U18"]]),
        ("The control store's loader", [us(204, 207), ["U208"], us(209, 210)]),
        ("Sequencer", [["U19", "U20"], us(21, 24), us(25, 27)]),
        ("Instruction register and decode", [us(28, 31), us(32, 38)]),
        ("Register addresses", [us(39, 41), us(42, 44), us(45, 48)]),
        ("Register file, copy A", [["U49", "U50"], us(51, 62)]),
        ("Register file, copy B", [["U63", "U64"], us(65, 76)]),
        ("PC", [us(77, 84), us(85, 88), ["U196"]]),
        ("Immediate unit and address offset", [us(89, 94), us(95, 100)]),
        ("Index and the address adder", [us(101, 104), us(105, 112), us(113, 116)]),
        ("The address adder's carry-select", [us(211, 214), us(215, 216)]),
        ("Compare", us(117, 126)),
        ("MDR and store data", [us(127, 134), us(135, 138), us(139, 147)]),
        ("The ALU: Tang Nano 20K and its latches", [["U162", "U163", "C901", "U161"], us(148, 156), us(157, 160)]),
        ("Status, interrupts and the cause", [us(164, 171), us(172, 179)]),
        ("R source and destination decode, zero fill, LUI", [us(180, 193), ["RN%d" % i for i in range(1, 13)]]),
    ])
    CARDS[c.name] = c
    return c, G, role

def preload_store(sim, role, net=lambda n: n, prefix=""):
    """For the gate-level simulations: the control store's SRAMs hold at
    once what the loader copies into them from the flash (the images in
    sim.rom), and whenever LOADING rises the count jumps to 16384, DONE, so
    a reset takes its few microcycles, not 16384 (the loader then runs its
    end as built: LOADING falls, four microcycles of reset with the store
    read, BUSY falls). The flash and the SRAMs are addressed bit for bit
    alike (LDADDR), so SRAM address a holds flash byte a. sim_cpu.py --load
    runs the loader itself and checks the SRAMs against this."""
    role = {k: prefix + v for k, v in role.items()}
    for k in range(UC.WORD_BYTES):
        img = sim.rom.get(role["ucode%d" % k], b"")                 # (no image: an erased flash, nothing to copy)
        sim.state[role["cs%d" % k]] = {"mem": {a: [img[a] >> i & 1 for i in range(8)]
                                                for a in range(min(LOAD_WORDS, len(img)))}}
    cnt = [role["ldc%d" % m] for m in range(4)]
    loading, done = net("LOADING"), net("LDDONE")
    def jump():
        if sim.val.get(loading) == 1 and sim.val.get(done) == 0:
            for m, ref in enumerate(cnt):
                sim.state[ref] = {"q": (LOAD_WORDS >> 4 * m) & 15}
            sim._poke.update(cnt)
    sim.hooks.append(jump)

def store_matches(sim, role):
    """After a real load: every SRAM cell the microcode uses as the flash has it."""
    bad = []
    for k in range(UC.WORD_BYTES):
        img = sim.rom[role["ucode%d" % k]]
        mem = sim.state.get(role["cs%d" % k], {}).get("mem", {})
        for a in range(min(LOAD_WORDS, len(img))):
            got = mem.get(a)
            if got is None or sum((b or 0) << i for i, b in enumerate(got)) != img[a] or None in got:
                bad.append((k, a))
    return bad

def main():
    c, G, role = build()
    errs = check(c)
    ics = [r for r in c.parts if r.startswith("U")]
    if errs:
        print("\n".join(errs[:60]))
        sys.exit("cpu card: %d errors" % len(errs))
    print("cpu card OK: %d ICs (%d GALs), %d nets, %d parts" % (len(ics), len(G), len(c.nets), len(c.parts)))
    if "--bom" in sys.argv:
        for (v, pkg), refs in bom(c):
            print("%4d  %-32s %-16s %s" % (len(refs), v, pkg, " ".join(refs[:8]) + (" ..." if len(refs) > 8 else "")))

if __name__ == "__main__":
    main()
