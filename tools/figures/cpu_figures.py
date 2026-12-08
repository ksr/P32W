"""The figures of docs/cpu-card-how-it-works.md: the P32W CPU card drawn for a hobbyist or a builder who has never
seen the P32W.

    python3 tools/figures/cpu_figures.py          writes docs/images/cpu-card-*.svg and the tinted render

Every fact drawn here is from docs/cpu-card-theory.md, docs/cpu-card.md, docs/microarch.md, docs/isa-v0.md, the
netlist generators/card_cpu.py (GAL CLKGEN's phases, the register-address GALs, the microaddress's bits, the
interrupt wiring), microcode/p32ucode.py (the register numbers) and the board hardware/cpu-card/kicad/cpu-card.kicad_pcb
(the part positions are read from it). The card is not built: the times are the design's.
"""
import math, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cardfig import Figure, name_areas, Timing, AREA, RENDER as RENDER_LINE, ADDR, DATA, CTRL, INK, MUTED, RULE, PAPER  # noqa: E402
from p32machine import in_the_machine  # noqa: E402

# the CPU card's seven areas and their colours (the key of the page's table in section 3). Memory chips keep the
# memory colours of every system: the register RAMs teal, the microcode's flash (ROM) yellow.
name_areas(clock="pink", ucode="yellow", decode="brown", regs="teal", arith="orange", status="violet", glue="grey",
           mark="off")     # (the machine picture marks this card by its heavy outline alone: every colour is an area)

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(REPO, "docs", "images")
PCB = os.path.join(REPO, "hardware", "cpu-card", "kicad", "cpu-card.kicad_pcb")
RENDER = os.path.join(REPO, "hardware", "cpu-card", "kicad", "cpu-card-render-top.png")
LIGHTBLUE = "#dbeafe"


def out(name): return os.path.join(OUT, "cpu-card-" + name)


def stub(f, x, y, label, color, side="left", length=34, arrow="end", size=12, weight="bold"):
    """A short wire into (or out of) a box with the signal's name on it, instead of a long wire across the drawing."""
    if side == "left":
        f.wire([(x - length, y), (x, y)], color, 2, arrow)
        f.text(x - length - 4, y + 4, label, size=size, anchor="end", color=color, weight=weight)
    else:
        f.wire([(x, y), (x + length, y)], color, 2, arrow)
        f.text(x + length + 4, y + 4, label, size=size, color=color, weight=weight)


# ---------------------------------------------------------------------------------------------------------------
def machine():
    links = {1: [(CTRL, "both")],
             2: [(ADDR, "out"), (DATA, "both"), (CTRL, "both")]}
    in_the_machine(out("in-the-machine.svg"), "cpu-card", links,
                   "Where the CPU card sits in the machine",
                   "The CPU card runs the program; the MMU/data card beside it does all its work with memory, "
                   "over the local link.",
                   notes=["On the bus the CPU card drives only the clock (CLK, -CLK) and the reset (-RES), for every "
                          "card, and -FAST with its jumper fitted; it listens to the interrupt lines -IRQ0 to -IRQ7.",
                          "It never drives the bus's address or data: it asks the MMU/data card, over the local "
                          "link, and the MMU/data card runs the bus cycle."], j3=True)


# ---------------------------------------------------------------------------------------------------------------
def block_diagram():
    f = Figure(1320, 870, "Block diagram of the P32W CPU card: three buses A, B and R, the microcode and the clock")
    f.title_block("The CPU card: block diagram",
                  "Three 32-bit buses on the card: A and B carry the two operands, R the result. The microcode "
                  "chooses who drives each one, every cycle.")

    # ---- top row: sequencer, control store, clock ----
    f.chip(250, 96, 220, 84, "ucode", "the sequencer", "U19-U27", "chooses the next microword", size=14)
    f.chip(560, 96, 300, 84, "ucode", "the control store", "U5-U18: 7 flash + 7 x 74ACT574",
           "the 56-bit microword", size=14)
    f.wire([(470, 138), (560, 138)], ADDR, 3)
    f.text(515, 130, "microaddress", size=11, anchor="middle", color=ADDR, weight="bold")
    f.chip(910, 96, 250, 84, "clock", "clock, reset, panel", "U1-U4, U194, U195", "eight phases a microcycle",
           size=14)
    f.wire([(1110, 180), (1110, 212)], CTRL, 2.5)
    f.text(1102, 206, "CCLK: the commit edge, to every register", size=12, anchor="end", color=CTRL,
           weight="bold")
    f.wire([(1160, 130), (1180, 130)], CTRL, 2.5)
    f.lines(1186, 126, ["CLK, -CLK, -RES:", "to the bus"], size=11, color=CTRL, weight="bold")

    # the microword's fields: one rail, a drop to each block above the buses
    f.wire([(710, 180), (710, 238)], CTRL, 4, arrow=None)
    f.wire([(80, 238), (1000, 238)], CTRL, 4, arrow=None)
    f.text(724, 258, "the microword's fields, to every block: who drives A, B and R, what the ALU does, ...",
           size=12, color=CTRL, weight="bold")
    f.wire([(400, 238), (400, 182)], CTRL, 2.5)
    f.text(408, 222, "SEQ, COND", size=11, color=CTRL, weight="bold")
    for x in (120, 300, 450):
        f.wire([(x, 238), (x, 266)], CTRL, 2.5)

    # ---- the sources of A and B ----
    f.chip(40, 270, 170, 170, "regs", "the registers", "U39-U76", None, size=14)
    f.lines(125, 404, ["copy A drives A,", "copy B drives B"], size=12, anchor="middle", color=MUTED, italic=True)
    f.chip(240, 270, 120, 70, "arith", "the PC", "U77-U88", "and its buffers", size=13)
    f.chip(390, 270, 140, 70, "arith", "immediate unit", "U89-U94", None, size=13)

    # the buses
    YA, YB, YR = 400, 440, 690
    f.wire([(210, YA), (1240, YA)], DATA, 5, arrow=None)
    f.wire([(210, YB), (1240, YB)], DATA, 5, arrow=None)
    f.text(1248, YA + 5, "A", size=18, weight="bold", color=DATA)
    f.text(1248, YB + 5, "B", size=18, weight="bold", color=DATA)
    f.dot(210, YA, DATA, 5)
    f.dot(210, YB, DATA, 5)
    f.wire([(270, 340), (270, YA)], DATA, 3)
    f.text(276, 372, "PC", size=11, color=DATA, weight="bold")
    f.wire([(460, 340), (460, YB)], DATA, 3)
    f.text(466, 372, "a number from", size=11, color=DATA, weight="bold")
    f.text(466, 386, "the instruction", size=11, color=DATA, weight="bold")

    # ---- the users of A and B ----
    users = [(560, "the ALU", "U148-U163", "Tang Nano 20K", True),
             (730, "address adder", "U95-U116", "A + offset", True),
             (900, "comparator", "U117-U126", "A vs B, 40 ns", False)]
    for x, name, refs, role, to_r in users:
        f.chip(x, 500, 150, 100, "arith", name, refs, role, size=14)
        f.dot(x + 45, YA, DATA, 4.5)
        f.dot(x + 105, YB, DATA, 4.5)
        f.wire([(x + 45, YA), (x + 45, 500)], DATA, 2.5)
        f.wire([(x + 105, YB), (x + 105, 500)], DATA, 2.5)
        if to_r:
            f.wire([(x + 75, 600), (x + 75, YR)], DATA, 3)
    f.wire([(1050, 540), (1070, 540)], CTRL, 2.5)
    f.lines(1076, 536, ["equal, less than:", "to the sequencer"], size=11, color=CTRL, weight="bold")

    f.chip(1090, 590, 150, 60, "glue", "store data", "U127-U147", None, size=13)
    f.dot(1225, YB, DATA, 4.5)
    f.wire([(1225, YB), (1225, 588)], DATA, 2.5)
    f.wire([(1130, 652), (1130, YR - 2)], DATA, 3, arrow="both")

    # ---- R and what it feeds ----
    f.wire([(40, YR), (1240, YR)], DATA, 6, arrow=None)
    f.wire([(1236, YR), (1300, YR)], DATA, 6, arrow="both")
    f.text(30, YR + 6, "R", size=18, weight="bold", color=DATA, anchor="end")
    f.wire([(120, YR), (120, 440)], DATA, 3)
    f.text(126, 520, "the result,", size=11, color=DATA, weight="bold")
    f.text(126, 534, "written late", size=11, color=DATA, weight="bold")
    f.wire([(340, YR), (340, 342)], DATA, 3)
    f.text(346, 480, "jump: PC", size=11, color=DATA, weight="bold")
    f.text(1300, YR + 22, "LR0-LR31: the local link (J3),", size=12, anchor="end", color=DATA, weight="bold")
    f.text(1300, YR + 40, "to and from the MMU/data card", size=12, anchor="end", color=DATA)

    # ---- below R: the glue, the IR, the status ----
    f.chip(40, 730, 230, 56, "glue", "R's decoders, zero fill", "U180-U193", None, size=13)
    f.wire([(70, 728), (70, YR + 2)], DATA, 3)
    f.chip(330, 730, 150, 56, "decode", "the IR", "U28-U38", None, size=13)
    f.wire([(420, YR), (420, 728)], DATA, 3)
    f.wire([(360, 730), (360, 714), (190, 714), (190, 442)], ADDR, 2.5)
    f.text(198, 600, "register", size=11, color=ADDR, weight="bold")
    f.text(198, 614, "fields A, B, C", size=11, color=ADDR, weight="bold")
    stub(f, 480, 766, "opcode: to the sequencer", ADDR, side="right", length=20, size=11)
    stub(f, 250, 124, "opcode", ADDR, side="left", length=24, size=11)
    stub(f, 250, 156, "condition", CTRL, side="left", length=24, size=11)
    f.chip(800, 730, 170, 56, "status", "status, interrupts", "U164-U179", None, size=13)
    f.wire([(885, 728), (885, YR + 2)], DATA, 3, arrow="both")
    stub(f, 970, 758, "-IRQ0 to -IRQ7, from the bus", CTRL, side="right", length=26, arrow="start", size=11)

    f.legend(24, 818, [("wire", DATA, "data (A, B, R)"), ("wire", ADDR, "addresses (registers, microcode)"),
                       ("wire", CTRL, "control")], size=12)
    f.legend(24, 848, [("ucode", "microcode"), ("clock", "clock and front panel"),
                       ("regs", "registers"), ("arith", "arithmetic"), ("decode", "instruction decode"),
                       ("status", "status and interrupts"), ("glue", "R glue and store data")], size=12)
    f.save(out("block-diagram.svg"))


# ---------------------------------------------------------------------------------------------------------------
def held_edge_key(f, x, y):
    f.wire([(x + 20, y + 9), (x + 20, y - 11)], CTRL, 2, dash="3 3")
    f.text(x + 34, y + 5, "an edge that is left out when the clock is held", size=12)


def clock():
    f = Figure(1180, 640, "The eight phases of one microcycle and the clocks GAL CLKGEN makes from them")
    f.title_block("One microcycle: eight phases, 333 ns at 3 MHz",
                  "GAL CLKGEN counts the 24 MHz oscillator in eights; every clock on the card is one of its outputs.")
    t = Timing(f, 24, 136, 106, row_h=64, name_w=210)
    t.steps(8, ["phase %d" % i for i in range(8)], 120, 520)
    f.text(t.X(-0.25), 112, "(last", size=11, anchor="middle", color=MUTED)
    f.text(t.X(-0.25), 124, "cycle)", size=11, anchor="middle", color=MUTED)
    f.text(t.X(4), 90, "each phase 41.7 ns: one tick of the 24 MHz oscillator", size=12, anchor="middle",
           color=MUTED)
    t.signal("24 MHz", [(i / 2, i / 2 + 0.5, 1 - i % 2) for i in range(-1, 16)], CTRL)
    t.signal("CLK", [(-0.5, 0, 0), (0, 4, 1), (4, 8, 0)], CTRL, note=("the bus clock: high in phases 0-3", 4.1))
    y, hi, lo = t.signal("CCLK", [(-0.5, 0, 0), (0, 4, 1), (4, 8, 0)], CTRL,
                         note=("the commit: its rising edge, as phase 0 starts", 0.1))
    f.wire([(t.X(0) - 10, lo), (t.X(0) - 10, hi)], CTRL, 2, dash="3 3")
    t.signal("WPH", [(-0.5, 0, 0), (0, 3, 1), (3, 8, 0)], CTRL, note=("the registers' write window", 3.1))
    t.signal("-WSTB", [(-0.5, 1, 1), (1, 2, 0), (2, 8, 1)], CTRL, note=("the write itself", 2.1))
    y, hi, lo = t.signal("register RAMs", [(0, 3, "bus"), (3, 8, "bus")], INK, label_color=AREA["regs"][0])
    f.text(t.X(1.5), (hi + lo) / 2 + 4, "write", size=12, anchor="middle", weight="bold")
    f.text(t.X(5.5), (hi + lo) / 2 + 4, "read: A and B", size=12, anchor="middle", weight="bold")
    f.text(24, 556, "When STALL or HOLD is raised, CCLK's rising edge is left out: the same microword runs again and "
                    "nothing has changed.", size=13)
    t.key(24, 592)
    held_edge_key(f, 24, 620)
    f.save(out("clock.svg"))


# ---------------------------------------------------------------------------------------------------------------
def bit_strip(f, x, y, bits, cw, fields, values, top_label=True, ch=44):
    """bits: the high bit; fields: [(hi, lo, kind_or_colours, label)]; values: {bit: 0/1}."""
    for hi, lo, kind, label in fields:
        s, fill = (AREA[kind] if isinstance(kind, str) else kind)
        x0 = x + (bits - hi) * cw
        w = (hi - lo + 1) * cw
        f.rect(x0, y, w, ch, stroke=s, fill=fill, sw=2.5, rx=4)
        for b in range(lo, hi + 1):
            bx = x + (bits - b) * cw
            if b != lo:
                f.path("M%g,%g L%g,%g" % (bx + cw, y + 6, bx + cw, y + ch - 6), s, 0.8)
            f.text(bx + cw / 2, y + ch / 2 + 7, str(values.get(b, 0)), size=18, anchor="middle", mono=True,
                   weight="bold")
            if top_label:
                f.text(bx + cw / 2, y - 8, str(b), size=11, anchor="middle", color=MUTED)


def microaddress():
    f = Figure(1100, 470, "The 14-bit microaddress: sequence bit, opcode, step and condition")
    f.title_block("The microaddress: 14 bits",
                  "The flash chips of the control store are addressed by these 14 bits. Shown: ADD's step 2, "
                  "condition false.")
    ua = (0 << 13) | (0x10 << 5) | (2 << 1) | 0
    vals = {b: ua >> b & 1 for b in range(14)}
    cw, x, y = 62, 120, 140
    fields = [(13, 13, "ucode", "USEQ"), (12, 5, "decode", "opcode"), (4, 1, "ucode", "step"),
              (0, 0, "arith", "condition")]
    bit_strip(f, x, y, 13, cw, fields, vals)
    f.text(x - 14, y + 30, "bit", size=12, anchor="end", color=MUTED)
    notes = [
        (13, 13, "USEQ", ["0: an instruction", "1: RESET, TRAP", "or INTR"]),
        (12, 5, "the opcode: 0x10 = ADD", ["the instruction's top byte, from the IR;",
                                            "in FETCH, straight off R"]),
        (4, 1, "the step: 2", ["0 to 15; step 0 is", "FETCH for every opcode"]),
        (0, 0, "condition", ["from GAL COND:", "the comparator,", "a fault, ..."]),
    ]
    for hi, lo, head, rows in notes:
        x0 = x + (13 - hi) * cw
        x1 = x + (14 - lo) * cw
        cx = (x0 + x1) / 2
        f.path("M%g,%g L%g,%g L%g,%g L%g,%g" % (x0 + 3, y + 54, x0 + 3, y + 62, x1 - 3, y + 62, x1 - 3, y + 54),
               MUTED, 1.5)
        f.text(cx, y + 86, head, size=14, anchor="middle", weight="bold")
        f.lines(cx, y + 106, rows, size=12, anchor="middle", color=MUTED)
    f.text(24, 340, "Read as one number, 0 00010000 0010 0 is 0x0204: ADD owns the microwords 0x0200 to 0x021F, its 16 steps "
                    "with two microwords each,", size=13)
    f.text(24, 360, "one for a false condition and one for a true one. A step that tests nothing has the same microword in "
                    "both.", size=13)
    f.legend(24, 420, [("decode", "the instruction's opcode (or an internal sequence's number)"), ("ucode", "from the sequencer"),
                       ("arith", "from the comparator and other tests (through GAL COND)")], size=13)
    f.save(out("microaddress.svg"))


# ---------------------------------------------------------------------------------------------------------------
def registers():
    rows = 32
    rh, y0, x0, w = 19, 110, 150, 210
    f = Figure(1040, y0 + rows * rh + 110, "The 32 physical registers of the CPU card and what each holds")
    f.title_block("32 registers: what each address holds",
                  "The program sees r0 to r15; the rest are kept for the trap handler and the microcode.")
    names = {0: "r0 (always 0)", 15: "r15: the user's stack pointer", 16: "EPC", 17: "CAUSE", 18: "BADADDR",
             19: "VBR", 28: "the sink", 29: "not used", 30: "not used", 31: "r15: the operating system's stack pointer"}
    for i in range(1, 15):
        names[i] = "r%d" % i
    for i in range(20, 28):
        names[i] = "T%d" % (i - 20)
    teal_s, teal_f = AREA["regs"]
    kinds = {}
    for i in range(32):
        if i <= 15:
            kinds[i] = (teal_s, teal_f, None)
        elif i <= 19 or i == 31:
            kinds[i] = (teal_s, PAPER, None)
        elif i <= 28:
            kinds[i] = ("#9ca3af", "#f3f4f6", None)
        else:
            kinds[i] = ("#9ca3af", PAPER, "4 3")
    for i in range(32):
        s, fill, dash = kinds[i]
        y = y0 + i * rh
        f.rect(x0, y, w, rh - 2, stroke=s, fill=fill, sw=1.5, rx=3, dash=dash)
        f.text(x0 - 10, y + 13, str(i), size=12, anchor="end", mono=True, color=MUTED)
        f.text(x0 + 8, y + 13, names[i], size=12, weight="bold" if i in (0, 15, 31) else "normal")
    f.text(x0 - 10, y0 - 10, "address", size=12, anchor="end", color=MUTED)

    def brace(a, b, text, sub):
        ya, yb = y0 + a * rh, y0 + (b + 1) * rh - 2
        x = x0 + w + 14
        f.path("M%g,%g L%g,%g L%g,%g L%g,%g" % (x, ya, x + 8, ya, x + 8, yb, x, yb), MUTED, 1.5)
        f.text(x + 18, (ya + yb) / 2 + 1, text, size=13, weight="bold")
        f.text(x + 18, (ya + yb) / 2 + 17, sub, size=12, color=MUTED)
    brace(0, 15, "the program's registers, r0 to r15", "what instructions name in their A, B and C fields")
    brace(16, 19, "the control registers", "the trap handler reads and writes them")
    brace(20, 27, "the microcode's scratch registers", "never seen by a program")

    # the two rules of GAL REGW / REGA / REGB
    ax = x0 + w + 400
    y15, y31, y0r, y28 = (y0 + n * rh + 8 for n in (15, 31, 0, 28))
    f.wire([(x0 + w + 4, y0r), (ax, y0r), (ax, y28), (x0 + w + 4, y28)], CTRL, 2.2)
    f.text(ax + 10, (y0r + y28) / 2 - 40, "a write to r0", size=13, weight="bold", color=CTRL)
    f.text(ax + 10, (y0r + y28) / 2 - 22, "goes to 28, the sink:", size=13, color=CTRL)
    f.text(ax + 10, (y0r + y28) / 2 - 4, "so r0 stays 0", size=13, color=CTRL)
    f.text(ax + 10, (y0r + y28) / 2 + 14, "(GAL REGW)", size=12, color=MUTED)
    bx = ax - 70
    f.wire([(x0 + w + 4, y15 + 2), (bx, y15 + 2), (bx, y31), (x0 + w + 4, y31)], ADDR, 2.2)
    f.text(bx - 8, y28 + 20, "in supervisor mode, r15 is address 31:", size=13, anchor="end", color=ADDR,
           weight="bold")
    f.text(bx - 8, y28 + 38, "each mode has its own stack pointer", size=13, anchor="end", color=ADDR)
    yl = y0 + rows * rh + 40
    f.legend(24, yl, [("wire", ADDR, "which address a port uses (GALs REGA, REGB, REGW)"),
                      ("wire", CTRL, "the write port only")], size=12)
    f.text(24, yl + 36, "Both copies of the register file (A and B) hold all 32; every write goes to both.", size=12,
           color=MUTED)
    f.save(out("registers.svg"))


# ---------------------------------------------------------------------------------------------------------------
def late_write():
    f = Figure(1240, 690, "The late write: a result on R is written into the register file in the next cycle's "
                          "phases 0 to 2")
    f.title_block("The late write: two microcycles",
                  "ADD r1, r2, r3 puts its result on R late in its last cycle. The register is written in the first "
                  "three phases of the next.")
    t = Timing(f, 24, 150, 62, row_h=56, name_w=170)
    t.steps(16, [str(i % 8) for i in range(16)], 134, 526)
    f.text(t.X(4), 102, "cycle 1: ADD's last step (END)", size=14, anchor="middle", weight="bold")
    f.text(t.X(12), 102, "cycle 2: the next FETCH", size=14, anchor="middle", weight="bold")
    f.text(t.X(0) - 8, 126, "phase", size=12, anchor="end", color=MUTED)
    f.path("M%g,%g L%g,%g" % (t.X(8), 90, t.X(8), 536), CTRL, 2.5)
    f.text(t.X(8) + 6, 548, "the commit", size=12, color=CTRL, weight="bold")
    t.signal("CCLK", [(0, 4, 1), (4, 8, 0), (8, 12, 1), (12, 16, 0)], CTRL)
    y, hi, lo = t.signal("R", [(0, 4, "x"), (4, 8, "bus"), (8, 13.3, "x"), (13.3, 16, "bus")], DATA)
    f.text(t.X(6), (hi + lo) / 2 + 4, "r2 + r3", size=12, anchor="middle", weight="bold")
    f.text(t.X(14.65), (hi + lo) / 2 + 4, "next instruction", size=11, anchor="middle", color=MUTED)
    y, hi, lo = t.signal("write registers", [(0, 8, "bus"), (8, 16, "bus")], AREA["regs"][0])
    f.text(t.X(4), (hi + lo) / 2 + 4, "from step 1: nothing to write", size=12, anchor="middle", color=MUTED)
    f.text(t.X(12), (hi + lo) / 2 + 4, "r1's new value, the address 1, \"write\"", size=12, anchor="middle",
           weight="bold")
    t.signal("-WE", [(0, 9, 1), (9, 10, 0), (10, 16, 1)], CTRL, note=("only when the write registers say \"write\"", 10.1))
    y, hi, lo = t.signal("RAM address", [(0, 3, "bus"), (3, 8, "bus"), (8, 11, "bus"), (11, 16, "bus")],
                         AREA["regs"][0])
    f.text(t.X(1.5), (hi + lo) / 2 + 4, "(no write)", size=11, anchor="middle", color=MUTED)
    f.text(t.X(5.5), (hi + lo) / 2 + 4, "read: not used", size=12, anchor="middle", color=MUTED)
    f.text(t.X(9.5), (hi + lo) / 2 + 4, "write r1", size=12, anchor="middle", weight="bold")
    f.text(t.X(13.5), (hi + lo) / 2 + 4, "read: not used", size=12, anchor="middle", color=MUTED)
    t.signal("-WSTB", [(0, 1, 1), (1, 2, 0), (2, 9, 1), (9, 10, 0), (10, 16, 1)], CTRL,
             note=("every cycle", 2.1))
    # the value's path: R into the write registers at the commit, then into the RAM at -WE
    yR, yL, yW = 150 + 56 + 22, 150 + 2 * 56 + 22, 150 + 3 * 56 + 22
    f.wire([(t.X(7.6), yR + 14), (t.X(8.3), yL - 6)], DATA, 2.5)
    f.wire([(t.X(9.5), yL + 18), (t.X(9.5), yW - 12)], DATA, 2.5)
    f.text(24, 578, "R is ready only late in its cycle, while the RAMs are reading. So at the commit the write registers keep it, with "
                    "the register's number and \"write\", and the RAMs write it", size=13)
    f.text(24, 598, "in the next cycle's phases 0-2, before that cycle's reads. -WSTB pulses every cycle; -WE, the "
                    "RAMs' write, only after a commit that kept \"write\".", size=13)
    t.key(24, 634)
    f.legend(24, 662, [("wire", DATA, "the value's path: into the write registers at the commit, into the RAMs at -WE")],
             size=12)
    f.save(out("late-write.svg"))


# ---------------------------------------------------------------------------------------------------------------
def instruction():
    word = 0x1012_3000
    f = Figure(1240, 350, "The instruction ADD r1, r2, r3 = 0x1012_3000 as 32 bits")
    f.title_block("One instruction: ADD r1, r2, r3 = 0x1012_3000",
                  "Every instruction is 32 bits, and its fields never move.")
    cw, x, y = 36, 40, 120
    vals = {b: word >> b & 1 for b in range(32)}
    fields = [(31, 24, "decode", "opcode"), (23, 20, "regs", "A"), (19, 16, "regs", "B"), (15, 12, "regs", "C"),
              (11, 0, ("#9ca3af", "#f3f4f6"), "must be 0")]
    bit_strip(f, x, y, 31, cw, fields, vals)
    notes = [(31, 24, "opcode 0x10: ADD", ["looked up in the opcode table;", "addresses the microcode"]),
             (23, 20, "A = 1: r1", ["where the result goes"]),
             (19, 16, "B = 2: r2", ["the first operand"]),
             (15, 12, "C = 3: r3", ["the second operand"]),
             (11, 0, "twelve bits that must be 0", ["checked by four 74HCT4002s;", "if not: a decode trap"])]
    for hi, lo, head, rows in notes:
        x0 = x + (31 - hi) * cw
        x1 = x + (32 - lo) * cw
        cx = (x0 + x1) / 2
        f.path("M%g,%g L%g,%g L%g,%g L%g,%g" % (x0 + 3, y + 54, x0 + 3, y + 62, x1 - 3, y + 62, x1 - 3, y + 54),
               MUTED, 1.5)
        f.text(cx, y + 86, head, size=14, anchor="middle", weight="bold")
        f.lines(cx, y + 106, rows, size=12, anchor="middle", color=MUTED)
    for i, h in enumerate("10123000"):
        f.text(x + (i * 4 + 2) * cw, y + 166, h, size=16, anchor="middle", mono=True, weight="bold", color=MUTED)
    f.text(x - 10, y + 166, "hex", size=12, anchor="end", color=MUTED)
    f.legend(40, 326, [("decode", "decoded: the opcode"), ("regs", "a register number")], size=13)
    f.save(out("instruction.svg"))


# ---------------------------------------------------------------------------------------------------------------
def interrupts():
    f = Figure(1300, 456, "The interrupt path: from the eight -IRQ lines to the INTR sequence")
    f.title_block("An interrupt, from the bus to the microcode",
                  "The request is sampled on a clock edge first, so the rest of the card never sees it half-changed.")
    y, h = 130, 110
    boxes = [
        (170, 200, "status", "U166", "74ACT574", "the synchroniser"),
        (430, 200, "status", "U165 GAL IMASK", "+ OR gates", "is the level allowed?"),
        (690, 200, "status", "U170", "74HCT148", "the priority encoder"),
        (950, 220, "ucode", "U26 GAL EVENTS", "(and U171 ANYP)", "now, or later?"),
    ]
    for x, w, kind, ref, part, role in boxes:
        f.chip(x, y, w, h, kind, ref, part, role, size=14)
    # the eight lines in, from the bus
    for k in range(8):
        yy = y + 14 + k * 11.5
        f.wire([(40, yy), (170, yy)], CTRL, 1.6, arrow=None)
    f.text(30, y - 10, "-IRQ0 to -IRQ7", size=13, weight="bold", color=CTRL)
    f.text(30, y + h + 22, "from the device cards,", size=12, color=MUTED)
    f.text(30, y + h + 38, "on the bus (J2)", size=12, color=MUTED)
    for xa, xb in ((370, 430), (630, 690)):
        for k in range(8):
            f.wire([(xa, y + 18 + k * 10), (xb, y + 18 + k * 10)], CTRL, 1.4, arrow=None)
        f.text((xa + xb) / 2, y + 108, "8 lines", size=11, anchor="middle", color=MUTED)
    f.wire([(890, y + 55), (950, y + 55)], CTRL, 2.5)
    f.text(920, y + 45, "level", size=11, anchor="middle", color=CTRL, weight="bold")
    f.wire([(1170, y + 55), (1260, y + 55)], CTRL, 2.5)
    f.lines(1176, y + 80, ["INTR, not", "FETCH"], size=12, color=CTRL, weight="bold")
    whens = [
        (270, ["when: -CLK rises,", "in the middle of", "every microcycle"]),
        (530, ["IMASK holds a bit per", "level; the operating", "system sets it"]),
        (790, ["the lowest-numbered", "level wins: level 0,", "the timer, first"]),
        (1060, ["at the end of an", "instruction (END), with", "interrupts enabled (IE)"]),
    ]
    for i, (cx, rows) in enumerate(whens, 1):
        f.badge(cx, y + h + 34, i, AREA["status"][0] if i < 4 else AREA["ucode"][0])
        f.lines(cx, y + h + 70, rows, size=13, anchor="middle")
    f.text(24, 400, "Then the INTR sequence saves the PC in EPC, asks the bus which card is interrupting (the acknowledge "
                    "cycle), and starts the handler at VBR.", size=13)
    f.legend(24, 436, [("status", "status and interrupts"), ("ucode", "microcode"), ("wire", CTRL, "control lines")],
             size=12)
    f.save(out("interrupts.svg"))


# ---------------------------------------------------------------------------------------------------------------
def worked_example():
    f = Figure(1300, 560, "Three instructions as rows of microcycles, each cycle coloured by the part of the card "
                          "doing the work")
    f.title_block("Three instructions, cycle by cycle",
                  "Each box is one 333 ns microcycle; the red ticks are the commit edges between them.")
    x0, cw, ch, gap = 250, 236, 76, 14
    mmu = ("#6b7280", PAPER)
    rows = [
        ("ADD r1, r2, r3", "3 cycles, 1 \u00b5s", [
            ("mmu", "FETCH", ["the MMU/data card", "reads the instruction"]),
            ("arith", "step 1", ["bus A = r2, bus B = r3;", "the ALU starts: ADD"]),
            ("arith", "step 2, END", ["R = the ALU's result,", "held for r1"]),
            ("regs", "(next FETCH)", ["phases 0-2:", "r1 is written"])]),
        ("LW r1, 8(r2)", "3 cycles", [
            ("mmu", "FETCH", ["as above"]),
            ("arith", "step 1", ["address adder: r2 + 8,", "the memory address"]),
            ("mmu", "step 2, END", ["the MMU/data card", "loads; R into r1"]),
            ("regs", "(next FETCH)", ["phases 0-2:", "r1 is written"])]),
        ("BEQ r1, r2, label", "4 cycles taken, 3 not", [
            ("mmu", "FETCH", ["as above"]),
            ("arith", "step 1", ["comparator: r1 = r2?", "into microaddress bit 0"]),
            ("arith", "step 2, true", ["the ALU adds the PC", "and the distance"]),
            ("arith", "step 3, END", ["R = the target:", "into the PC"])]),
    ]
    for r, (name, cost, cyc) in enumerate(rows):
        y = 110 + r * (ch + 54)
        f.text(24, y + 32, name, size=15, weight="bold", mono=True)
        f.text(24, y + 54, cost, size=12, color=MUTED)
        for i, (kind, head, text) in enumerate(cyc):
            x = x0 + i * (cw + gap)
            dash = None
            if kind == "mmu":
                f.rect(x, y, cw, ch, stroke=mmu[0], fill=mmu[1], sw=1.5, dash="6 4")
            else:
                f.area(x, y, cw, ch, kind, dash=dash)
            f.text(x + 10, y + 20, head, size=13, weight="bold")
            f.lines(x + 10, y + 42, text, size=12, gap=16)
            if i:
                xc = x - gap / 2
                f.path("M%g,%g L%g,%g" % (xc, y - 8, xc, y + ch + 8), CTRL, 3)
    yb = 110 + 2 * (ch + 54)
    f.text(x0 + 2 * (cw + gap) + 10, yb + ch + 22, "not taken: step 2's \"false\" microword ends the instruction",
           size=12, color=MUTED, italic=True)
    f.legend(24, 532, [("wire", CTRL, "a commit"), ("arith", "the arithmetic"), ("regs", "the registers"),
                       ("off", "the MMU/data card, over the local link (dashed)")], size=13)
    f.save(out("worked-example.svg"))


# ---------------------------------------------------------------------------------------------------------------
def pad_boxes():
    """Each footprint's pads as board coordinates (mm): {ref: (xmin, ymin, xmax, ymax)}."""
    s = open(PCB, encoding="utf-8").read()
    res = {}
    for blk in s.split("\n\t(footprint ")[1:]:
        ref = re.search(r'\(property "Reference" "([^"]+)"', blk).group(1)
        at = re.search(r'\n\t\t\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)', blk)
        x, y, r = float(at.group(1)), float(at.group(2)), math.radians(float(at.group(3) or 0))
        pts = []
        for m in re.finditer(r'\(pad "[^"]*" \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+)[^)]*\)\s*\(size ([\d.]+) ([\d.]+)\)', blk):
            px, py, w, h = map(float, m.groups())
            ax, ay = x + px * math.cos(r) + py * math.sin(r), y - px * math.sin(r) + py * math.cos(r)
            pts += [(ax - w / 2, ay - h / 2), (ax + w / 2, ay + h / 2)]
        if pts:
            res[ref] = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
    return res


def front_panel():
    """The front edge as it is on the board: the parts' positions along it read from the board file."""
    boxes = pad_boxes()
    f = Figure(1300, 400, "The CPU card's front edge: its lamps, buttons and switches, each labelled")
    f.title_block("The front edge, with the card standing in the machine",
                  "The controls in the order they sit along the top edge of the card, drawn to scale; the bus "
                  "connectors are at the far (bottom) edge.")
    k, x0, ytop = 7.0, 60, 112         # px per mm along the edge; board y 0 at the left
    X = lambda by: x0 + by * k
    f.rect(x0 - 10, ytop, X(158) - x0 + 10, 180, stroke=MUTED, fill="#f3f4f6", rx=0)
    f.path("M%g,%g L%g,%g" % (x0 - 10, ytop, X(158), ytop), INK, 3)
    f.text(X(158) + 10, ytop + 6, "the top (front) edge", size=12, color=MUTED)
    f.text(X(158) - 10, ytop + 170, "the card goes on below: 340 mm in all, down to the bus connectors",
           size=12, anchor="end", color=MUTED, italic=True)
    s, fill = AREA["clock"]
    parts = [("D1", "RUN", "lamp"), ("D2", "HALT", "lamp"), ("D3", "POWER", "lamp"), ("S1", "RESET", "button"),
             ("S2", "STEP", "button"), ("S3", "RUN / STEP\nINSTR / MICRO", "dip"), ("S4", "CLOCK\nRUN / STEP", "slide"),
             ("S5", "CLOCK STEP", "button")]
    for i, (ref, label, kind) in enumerate(parts):
        bx0, by0, bx1, by1 = boxes[ref]
        cx = X((by0 + by1) / 2)
        if kind == "lamp":
            f.circle(cx, ytop + 30, 11, stroke=s, fill=fill, sw=2.5)
        elif kind == "button":
            f.rect(cx - 16, ytop + 14, 32, 32, stroke=s, fill=fill, sw=2.5, rx=4)
            f.circle(cx, ytop + 30, 8, stroke=s, fill=PAPER, sw=2)
        elif kind == "dip":
            f.rect(cx - 22, ytop + 8, 44, 44, stroke=s, fill=fill, sw=2.5, rx=4)
            for j in (-1, 1):
                f.rect(cx + j * 9 - 6, ytop + 14, 12, 32, stroke=s, fill=PAPER, sw=1.5, rx=2)
        else:
            f.rect(cx - 26, ytop + 2, 52, 24, stroke=s, fill=fill, sw=2.5, rx=3)
            f.rect(cx - 8, ytop - 10, 16, 14, stroke=s, fill=PAPER, sw=2, rx=2)
        f.text(cx, ytop + 74, ref, size=12, anchor="middle", color=MUTED)
        ly = ytop + (102 if i % 2 == 0 else 136)
        f.path("M%g,%g L%g,%g" % (cx, ytop + 80, cx, ly - 14), RULE, 1)
        f.lines(cx, ly, label.split("\n"), size=13, anchor="middle", weight="bold", gap=16)
    # the ALU module's USB socket at the edge
    bx0, by0, bx1, by1 = boxes["U162"]
    xa, xb = X(by0), X(by1)
    f.area(xa, ytop + 4, xb - xa, 74, "arith", rx=3)
    f.lines((xa + xb) / 2, ytop + 26, [("U162: the ALU module", {"weight": "bold"}), "its USB socket is at",
                                       "the edge (see 8.1)"], size=12, anchor="middle", gap=17)
    f.text(24, 330, "S3 has two levers: RUN / STEP and INSTR / MICRO, each position labelled at its end. S4 sets the "
                    "oscillator itself running or stepped.", size=13)
    f.text(24, 352, "The CLOCK jumper JP1 (3 or 4 MHz) is not at this edge: it is at the bottom of the card, beside "
                    "J3.", size=13)
    f.legend(24, 386, [("clock", "the front edge's controls (the clock and front panel area)"), ("arith", "the ALU")],
             size=13)
    f.save(out("front-panel.svg"))


GROUPS = {
    "clock": ["U1", "U2", "U3", "U4", "U194", "U195", "S1", "S2", "S3", "S4", "S5", "D1", "D2", "D3", "JP1"]
             + ["R%d" % i for i in range(1, 11)] + ["C902", "C903", "C904"],
    "ucode": ["U%d" % i for i in range(5, 28)],
    "decode": ["U%d" % i for i in range(28, 39)],
    "regs": ["U%d" % i for i in range(39, 77)],
    "arith": ["U%d" % i for i in list(range(77, 127)) + list(range(148, 164))] + ["C901"],
    "status": ["U%d" % i for i in range(164, 180)],
    "glue": ["U%d" % i for i in list(range(127, 148)) + list(range(180, 194))] + ["RN%d" % i for i in range(1, 13)],
}
TAG = {"U1": "24 MHz", "U28": "IR", "U2": "CLKGEN", "U20": "NEXT", "U38": "DECODE", "U162": "ALU", "U164": "STATUS",
       "U182": "RDEC", "S1": "RESET", "U17": "flash", "U51": "RAM"}


def tinted_render():
    """The KiCad render turned to stand connector down, each part tinted in its area's colour."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(RENDER).convert("RGBA")
    W, H = im.size
    # board mm -> pixels of the render as drawn (bus at the left): the board's green spans x 77-2249, y 28-2371
    # for 340 x 366.7 mm (6.389 px/mm). The picture is then turned a quarter turn counter-clockwise:
    # drawn (x, y) -> (y, W - x).
    def P(bx, by):
        x, y = 77 + 6.389 * bx, 28 + 6.389 * by
        return y, W - 1 - x
    im = im.rotate(90, expand=True)
    boxes = pad_boxes()
    over = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 30)
    hexrgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
    onboard = lambda h: tuple(round(c * 165 / 255 + g * (255 - 165) / 255) for c, g in zip(hexrgb(h), (39, 70, 50)))   # a tint as it looks on the board
    tags = []
    for kind, refs in GROUPS.items():
        line = RENDER_LINE[kind]
        for ref in refs:
            x0, y0, x1, y1 = boxes[ref]
            (ax, ay), (bx, by) = P(x0 - 0.8, y0 - 0.8), P(x1 + 0.8, y1 + 0.8)
            l, r_, t, b = min(ax, bx), max(ax, bx), min(ay, by), max(ay, by)
            d.rounded_rectangle([l, t, r_, b], 6, fill=hexrgb(line) + (165,), outline=hexrgb(line) + (255,), width=4)
            if ref in TAG:
                tags.append(((l + r_) / 2, t, TAG[ref], line))
    im = Image.alpha_composite(im, over)
    d = ImageDraw.Draw(im)
    for cx, ty, text, line in tags:
        w = d.textlength(text, font=font)
        box = [cx - w / 2 - 7, ty - 40, cx + w / 2 + 7, ty - 4]
        d.rounded_rectangle(box, 5, fill=(255, 255, 255, 240), outline=hexrgb(line) + (255,), width=4)
        d.text((cx - w / 2, ty - 38), text, font=font, fill=(31, 35, 40, 255))
    legend = [("clock", "clock and front panel"), ("ucode", "microcode"), ("decode", "instruction decode"),
              ("regs", "registers"), ("arith", "arithmetic"), ("status", "status and interrupts"),
              ("glue", "R glue and store data")]
    lf = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 40)
    cols, lh = 4, 66
    rows = (len(legend) + cols - 1) // cols
    top = 90
    full = Image.new("RGBA", (im.width + 40, im.height + top + 40 + lh * rows), (255, 255, 255, 255))
    full.paste(im, (20, top))
    d = ImageDraw.Draw(full)
    d.text((24, 22), "The front edge, with its lamps and buttons, is at the top; the bus connectors J1, J2, J3 along "
                     "the bottom.", font=lf, fill=(87, 96, 106, 255))
    for i, (k, t) in enumerate(legend):
        x = 30 + (i % cols) * (full.width - 30) / cols
        y = top + im.height + 30 + (i // cols) * lh
        d.rounded_rectangle([x, y, x + 46, y + 40], 6, fill=onboard(RENDER_LINE[k]), outline=hexrgb(RENDER_LINE[k]), width=5)
        d.text((x + 60, y - 1), t, font=lf, fill=(31, 35, 40, 255))
    full = full.convert("RGB")
    full.thumbnail((1400, 1600))
    clean = Image.new("RGB", full.size)                 # a fresh image: no text chunks or other metadata
    clean.putdata(list(full.getdata()))
    clean.save(out("render-tinted.png"), optimize=True)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    machine()
    block_diagram()
    clock()
    microaddress()
    registers()
    late_write()
    instruction()
    interrupts()
    worked_example()
    front_panel()
    tinted_render()
