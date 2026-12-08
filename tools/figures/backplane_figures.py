"""The figures of docs/backplane-how-it-works.md: the P32W backplane drawn for a hobbyist or a builder who has never
seen the P32W.

    python3 tools/figures/backplane_figures.py      writes docs/images/backplane-*.svg and the tinted render

Every fact drawn here is from docs/backplane-theory.md, docs/backplane.md, docs/bus.md, the netlist
generators/card_backplane.py and the board hardware/backplane/kicad/backplane.kicad_pcb (part positions read from
it). The clock-edge and power-good pictures are sketches of a shape, not measurements: the board is not built.
"""
import math, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cardfig import Figure, name_areas, AREA, RENDER as RENDER_LINE, ADDR, DATA, CTRL, INK, MUTED, RULE, PAPER  # noqa: E402
from cardfig import Timing  # noqa: E402
from p32machine import in_the_machine, bus_cycle  # noqa: E402

# the backplane's areas (the key of the page's table in section 3). The backplane has no memory, so teal (memory's
# colour on the cards) is free here for power good, kept well apart from power's brown
name_areas(sockets="grey", pullups="violet", clock="pink", pgood="teal", power="brown", holes="off")

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(REPO, "docs", "images")
PCB = os.path.join(REPO, "hardware", "backplane", "kicad", "backplane.kicad_pcb")
RENDER = os.path.join(REPO, "hardware", "backplane", "kicad", "backplane-render-top.png")


def out(name): return os.path.join(OUT, "backplane-" + name)


# ---------------------------------------------------------------------------------------------------------------
def machine():
    full = [(ADDR, "both"), (DATA, "both"), (CTRL, "both")]
    slave = [(ADDR, "in"), (DATA, "both"), (CTRL, "both")]
    links = {0: full, 1: [(CTRL, "both")], 2: [(ADDR, "out"), (DATA, "both"), (CTRL, "both")],
             3: slave, 4: slave, 5: slave, 6: full, 7: slave}
    in_the_machine(out("in-the-machine.svg"), "backplane", links,
                   "Where the backplane sits in the machine",
                   "The backplane lies flat at the bottom of the frame; every card stands in it, connectors down, "
                   "like books on a shelf.",
                   notes=["Slot 0 is the front. Past slot 9, at the back, are the parts no card can hold and the "
                          "bolts where the +5 V supply's cables arrive.",
                          "The debug, MMU/data and disk cards can drive the address (become bus master); the "
                          "others only listen to it and answer."], j3=True)


# ---------------------------------------------------------------------------------------------------------------
SX0, SDX = 90, 96          # slot 0's x, and the slot pitch, in the wiring picture


def wires():
    f = Figure(1180, 760, "The backplane's three kinds of wire: bused lines, a slot's request pair, and the local link")
    f.title_block("Three kinds of wire", "Seen from above: ten slots, each a column of three sockets (J1, J2, J3). "
                                         "Slot 0, the front, is at the left. A dot is a connection to that slot's pin.")
    tops = {"J1": 130, "J2": 300, "J3": 470}
    h = 90
    for s in range(10):
        x = SX0 + s * SDX
        f.text(x + 14, 108, "slot %d" % s, size=12, anchor="middle", weight="bold", color=MUTED)
        for j, y in tops.items():
            f.area(x, y, 28, h, "sockets", rx=3)
    for j, y in tops.items():
        f.text(SX0 - 12, y + h / 2 + 5, j, size=14, anchor="end", weight="bold")
    # a bused line: J1, straight past all ten slots
    yb = tops["J1"] + 40
    f.path("M%g,%g L%g,%g" % (SX0 + 14, yb, SX0 + 9 * SDX + 60, yb), ADDR, 4)
    for s in range(10):
        f.dot(SX0 + s * SDX + 14, yb, ADDR, 5)
    f.area(SX0 + 9 * SDX + 60, yb - 14, 48, 28, "pullups", rx=3)
    f.text(SX0 + 9 * SDX + 84, yb + 5, "10k", size=11, anchor="middle", weight="bold")
    f.text(SX0 + 9 * SDX + 84, yb - 22, "pull-up", size=11, color=AREA["pullups"][0], anchor="middle")
    f.text(SX0 - 6, tops["J1"] + h + 26, "A5, one of the 87 bused lines: one straight track past the same pin in all "
           "ten slots, to its pull-up at the back", size=12, weight="bold", color=ADDR)
    # a request pair: slot 5's, to slots 2 and 0. The request runs from slot 5 towards slots 2 and 0; the grant
    # from slot 2 to slot 5, and on to slot 0, which only watches it
    yq, yg = tops["J2"] + 34, tops["J2"] + 64
    x5, x2, x0 = SX0 + 5 * SDX + 14, SX0 + 2 * SDX + 14, SX0 + 14
    f.wire([(x5, yq), (x0 + 8, yq)], CTRL, 3, arrow="end")
    f.wire([(x2, yg), (x5 - 8, yg)], CTRL, 3, arrow="end", dash="7 4")
    f.wire([(x2, yg), (x0 + 8, yg)], CTRL, 3, arrow="end", dash="7 4")
    for x in (x5, x2):
        f.dot(x, yq, CTRL, 5)
        f.dot(x, yg, CTRL, 5)
    f.dot(x0, yq, CTRL, 5)
    f.dot(x0, yg, CTRL, 5)
    f.text(x5 + 22, yq + 4, "-BREQ5", size=12, color=CTRL, weight="bold")
    f.text(x5 + 22, yg + 4, "-BGNT5", size=12, color=CTRL, weight="bold")
    f.text(SX0 - 6, tops["J2"] + h + 26, "solid: -BREQ5, slot 5's request, to slot 2 (the arbiter) and slot 0 (the "
           "debug card)", size=12, color=CTRL, weight="bold")
    f.text(SX0 - 6, tops["J2"] + h + 44, "dashed: -BGNT5, the grant, from slot 2 back to slot 5; slot 0 sees it too. "
           "Slots 1, 3 and 4 have no dot: the wires only pass them.", size=12, color=CTRL, weight="bold")
    # the local link: J3, slots 0-2 only
    yl = tops["J3"] + 50
    f.path("M%g,%g L%g,%g" % (SX0 + 14, yl, SX0 + 2 * SDX + 14, yl), INK, 5)
    for s in range(3):
        f.dot(SX0 + s * SDX + 14, yl, INK, 6)
    f.text(SX0 - 6, tops["J3"] + h + 26, "the local link: 62 lines between the CPU card (slot 1) and the MMU/data "
           "card (slot 2); the debug card (slot 0) can listen.", size=12, weight="bold")
    f.text(SX0 - 6, tops["J3"] + h + 44, "In slots 3 to 9, J3 carries only power.", size=12)
    f.legend(24, 680, [("wire", ADDR, "a bused line (here an address line)"), ("wire", CTRL, "-BREQ5, the request"),
                       ("wire", INK, "the local link")], size=12)
    f.wire([(640, 676), (666, 676)], CTRL, 3, arrow=None, dash="7 4")
    f.text(672, 680, "-BGNT5, the grant", size=12)
    f.text(24, 716, "Only one line of each kind is drawn. The real board has 87 bused lines and 19 bused spares, a "
                    "request pair for each of slots 3 to 9 and one for slot 0,", size=12, color=MUTED)
    f.text(24, 734, "and the 62 lines of the local link.", size=12, color=MUTED)
    f.save(out("wires.svg"))


# ---------------------------------------------------------------------------------------------------------------
def pins():
    f = Figure(1180, 600, "Where power and ground are on each 96-pin socket")
    f.title_block("Power on every connector", "Each socket has three rows of 32 pins, rows A, B and C. Drawn with "
                                              "pin 1 at the left; on the board, row C is on the front side.")
    V5, GND = AREA["brown"], ("#1f2328", "#4b5563")
    named = {("J1", "B", 28): "-ACK", ("J2", "A", 16): "-BREQ", ("J2", "A", 17): "-BGNT", ("J2", "A", 3): "CLK"}

    def kind(conn, row, n):
        if n in (1, 2): return "v"
        if n in (31, 32): return "g"
        if row == "B" and n % 2 == 1: return "g"
        if conn == "J2" and row == "B" and n % 2 == 0: return "v"
        return "s"

    for k, (conn, label) in enumerate([("J1", "J1 and J3"), ("J2", "J2")]):
        y0 = 150 + k * 200
        f.text(24, y0 - 34, label, size=15, weight="bold")
        for n in range(1, 33):
            f.text(80 + (n - 1) * 33 + 14, y0 - 8, str(n), size=10, anchor="middle", color=MUTED)
        for r, row in enumerate("ABC"):
            y = y0 + r * 32
            f.text(60, y + 19, row, size=13, anchor="middle", weight="bold", color=MUTED)
            for n in range(1, 33):
                x = 80 + (n - 1) * 33
                t = kind(conn, row, n)
                hit = (conn, row, n) in named
                if t == "v": f.rect(x, y, 28, 26, stroke=V5[0], fill=V5[1], rx=3, sw=1.6)
                elif t == "g": f.rect(x, y, 28, 26, stroke=GND[0], fill=GND[1], rx=3, sw=1.2)
                else: f.rect(x, y, 28, 26, stroke=CTRL if hit else RULE, fill=PAPER, rx=3, sw=2.5 if hit else 1)
        for (c, row, n), name in named.items():
            if c != conn: continue
            x, y = 80 + (n - 1) * 33 + 14, y0 + "ABC".index(row) * 32
            dy = 22 if n == 17 else 0           # A16 and A17 sit side by side: the second label one line lower
            f.wire([(x, y0 + 3 * 32 + 2), (x, y0 + 3 * 32 + 18 + dy)], CTRL, 1.5, arrow=None)
            f.text(x, y0 + 3 * 32 + 32 + dy, "%s %s%d: %s" % (conn, row, n, name), size=12,
                   anchor="end" if n == 16 else ("start" if n == 17 else "middle"), color=CTRL, weight="bold")
    for i, (fill, stroke, t) in enumerate([(V5[1], V5[0], "+5 V"), (GND[1], GND[0], "ground"),
                                           (PAPER, RULE, "a signal")]):
        x = 80 + i * 150
        f.rect(x, 544, 26, 20, stroke=stroke, fill=fill, rx=3)
        f.text(x + 34, 559, t, size=13)
    f.text(560, 559, "Each card: 32 +5 V pins and 60 ground pins along its edge.", size=13, color=MUTED)
    f.text(24, 588, "Row B's odd pins are all ground: between rows A and C they keep the signals on either side apart.",
           size=12, color=MUTED)
    f.save(out("pins.svg"))


# ---------------------------------------------------------------------------------------------------------------
def clock():
    f = Figure(1180, 600, "The clock line and its termination at the far end, and a clock edge with and without it")
    f.title_block("The clock line and its termination", "CLK runs from the CPU card in slot 1 to every slot and on "
                                                         "past slot 9 to the back; -CLK runs beside it and ends the "
                                                         "same way.")
    y = 150
    for s in range(10):
        x = 80 + s * 84
        cpu = s == 1
        f.rect(x, y - 30, 26 if not cpu else 26, 60, stroke=CTRL if cpu else MUTED, fill="#f3f4f6", rx=3,
               sw=3 if cpu else 1.5)
        f.text(x + 13, y - 38, str(s), size=12, anchor="middle", color=MUTED, weight="bold")
        f.dot(x + 13, y, CTRL, 5)
    f.text(60, y - 38, "slot", size=12, anchor="end", color=MUTED)
    f.text(80 + 84 + 13, y + 52, "the CPU card (slot 1)", size=12, anchor="middle", color=CTRL, weight="bold")
    f.text(80 + 84 + 13, y + 68, "drives CLK", size=12, anchor="middle", color=CTRL)
    f.path("M%g,%g L%g,%g" % (80 + 13, y, 950, y), CTRL, 4)
    f.text(380, y + 52, "CLK: one straight track past every slot", size=13, color=CTRL, weight="bold")
    # the termination
    f.area(910, y - 50, 220, 160, "clock")
    f.path("M%g,%g L%g,%g" % (900, y, 950, y), CTRL, 4)
    f.rect(950, y - 9, 44, 18, stroke=INK, fill=PAPER, rx=2)
    f.text(972, y - 16, "R7 100 Ω", size=12, anchor="middle", weight="bold")
    f.path("M994,%g L1030,%g L1030,%g" % (y, y, y + 22), INK, 2)
    f.path("M1016,%g L1044,%g M1016,%g L1044,%g" % (y + 22, y + 22, y + 30, y + 30), INK, 3)
    f.text(1052, y + 30, "C1 150 pF", size=12, weight="bold")
    f.path("M1030,%g L1030,%g M1018,%g L1042,%g M1022,%g L1038,%g M1026,%g L1034,%g" % (
        y + 30, y + 50, y + 50, y + 50, y + 55, y + 55, y + 60, y + 60), INK, 2)
    f.text(1052, y + 60, "ground", size=11, color=MUTED)
    f.text(1020, y + 92, "past slot 9, at the back", size=11, anchor="middle", color=AREA["clock"][0])
    # two edges, as sketches
    def edge(x0, y0, ring, title, colour):
        f.text(x0, y0 - 10, title, size=14, weight="bold", color=colour)
        hi, lo = y0 + 30, y0 + 120
        v2 = y0 + 75                                  # the 2.0 V line
        pts = [(x0, lo), (x0 + 60, lo), (x0 + 72, hi)]
        if ring:
            amp, x = 62, x0 + 72
            for i in range(8):
                x += 18
                pts.append((x, hi + (amp if i % 2 == 0 else -amp * 0.7)))
                amp *= 0.68
        pts.append((x0 + 440, hi))
        f.wire(pts, colour, 2.5, arrow=None)
        f.path("M%g,%g L%g,%g" % (x0, v2, x0 + 440, v2), MUTED, 1, dash="4 4")
        f.text(x0 + 444, v2 + 4, "2.0 V", size=11, color=MUTED)
        if ring:
            xd = x0 + 90
            f.circle(xd, hi + 62, 11, stroke=CTRL, fill="none", sw=2)
            f.lines(xd + 18, lo + 18, ["below 2.0 V again:", "read as a second edge"], size=12, color=CTRL,
                    weight="bold", gap=15)
    edge(60, 300, True, "without the termination: the edge rings", MUTED)
    edge(640, 300, False, "with the termination: one clean edge", CTRL)
    f.text(60, 494, "When the ringing dips back below 2.0 V, a card's 74HCT input can see a second edge where there "
                    "was only one.", size=12)
    f.text(60, 514, "For the brief moment of an edge, C1 passes current freely and R7 absorbs the edge; once the line "
                    "is steady, C1 is charged and no current flows.", size=12)
    f.text(60, 544, "Sketches of the shape, not measurements: the values 100 Ω and 150 pF are to be adjusted with an "
                    "oscilloscope when the board is built.", size=12, color=MUTED, italic=True)
    f.legend(60, 576, [("wire", MUTED, "a clock edge with no termination"), ("wire", CTRL, "the terminated clock"),
                       ("clock", "the termination (R7, C1; R8, C2 for -CLK)")], size=12)
    f.save(out("clock.svg"))


# ---------------------------------------------------------------------------------------------------------------
def power_good():
    f = Figure(1180, 540, "+5 V rising at switch-on and PWROK following it, with a dip")
    f.title_block("Power good: the TL7705A holds PWROK low until +5 V is good",
                  "Time runs left to right, not to scale: the rise takes a few ms, the delay about 130 ms.")
    x0, x1 = 170, 1130
    # +5 V
    yv0, yv5 = 250, 110
    def V(v): return yv0 - (yv0 - yv5) * v / 5.0
    f.text(24, V(2.5) + 5, "+5 V", size=15, weight="bold", color=AREA["brown"][0])
    f.path("M%g,%g L%g,%g" % (x0, V(0), x1, V(0)), RULE, 1)
    f.path("M%g,%g L%g,%g" % (x0, V(4.55), x1, V(4.55)), MUTED, 1.5, dash="6 4")
    f.text(x0 - 8, V(4.55) + 4, "4.55 V", size=12, anchor="end", color=MUTED, weight="bold")
    f.text(x0 - 8, V(0) + 4, "0 V", size=12, anchor="end", color=MUTED)
    xa, xb = 240, 330                     # the rise
    xd0, xd1, xd2, xd3 = 700, 730, 760, 790    # the dip
    pts = [(x0, V(0)), (xa, V(0)), (xb - 20, V(4.8)), (xb, V(5.0)), (xd0, V(5.0)), (xd1, V(4.2)), (xd2, V(4.2)),
           (xd3, V(5.0)), (x1, V(5.0))]
    f.wire(pts, AREA["brown"][0], 3, arrow=None)
    xt = xa + (xb - 20 - xa) * 4.55 / 4.8      # where it crosses 4.55 V
    # PWROK
    yh, yl = 330, 400
    f.text(24, (yh + yl) / 2 + 5, "PWROK", size=15, weight="bold", color=CTRL)
    f.text(x0 - 8, yh + 4, "high", size=12, anchor="end", color=MUTED)
    f.text(x0 - 8, yl + 4, "low", size=12, anchor="end", color=MUTED)
    delay = 300                           # 130 ms, drawn the same width both times (not to scale)
    xg = xt + delay
    xdown = xd1 - 12                      # where +5 V crosses 4.55 V on the way down
    xr = xd3 - 12                         # ... and back up
    xup = xr + delay
    f.wire([(x0, yl), (xg, yl), (xg, yh), (xdown, yh), (xdown, yl), (xup, yl), (xup, yh), (x1, yh)], CTRL, 3, arrow=None)
    for x in (xt, xg, xr, xup):
        f.path("M%g,%g L%g,%g" % (x, V(5.0) - 10, x, yl + 10), MUTED, 1, dash="3 3")
    for a, b in ((xt, xg), (xr, xup)):
        f.wire([(a, yl + 26), (b, yl + 26)], INK, 1.5, arrow="both")
        f.text((a + b) / 2, yl + 44, "about 130 ms", size=12, anchor="middle", weight="bold")
    f.text((xt + xg) / 2, yl + 60, "(set by C46, 10 uF)".replace("uF", "µF"), size=12, anchor="middle",
           color=MUTED)
    f.text(xd1 + 15, V(5.0) - 16, "a dip below 4.55 V", size=12, anchor="middle")
    f.text(xdown - 6, yl + 22, "goes low at once", size=12, anchor="end", color=CTRL, weight="bold")
    f.text(24, 500, "While PWROK is low, the CPU card holds -RES low: every card stays in reset. PWROK is "
                    "open-collector, so the debug card can also pull it low.", size=13, weight="bold")
    f.legend(24, 528, [("wire", AREA["brown"][0], "+5 V"), ("wire", CTRL, "PWROK"),
                       ("wire", MUTED, "the 4.55 V threshold (dashed)")], size=12)
    f.save(out("power-good.svg"))


# ---------------------------------------------------------------------------------------------------------------
def dma():
    f = Figure(1300, 590, "The disk card in slot 5 takes the bus, in five steps")
    f.title_block("A worked example: the disk card takes the bus",
                  "Slot 2 holds the MMU/data card, with the arbiter on it; slot 5 the disk card. A thick red arrow "
                  "is a line pulled low; a thin red line is one left high.")
    steps = [
        ("The request", 0, 1, "slot2", ["the disk card pulls", "-BREQ5 low"], "any time"),
        ("The grant", 0, 0, "slot2", ["the arbiter pulls", "-BGNT5 low"], "at a rising edge of CLK"),
        ("The hand-over", 0, 0, None, ["nobody drives J1:", "the strobes rise", "fast (1k), the rest", "drift (10k)"],
         "after that edge"),
        ("Disk is master", 0, 0, "slot5", ["the disk card drives", "J1; the memory card", "answers on -ACK"],
         "from the next rising edge"),
        ("Giving it back", 1, 1, "slot2", ["-BREQ5 and -BGNT5", "high; the MMU/data", "card drives again"],
         "the edge after -BREQ5 rises"),
    ]
    pw, gap, x0, y0 = 242, 12, 24, 88
    for i, (title, req, gnt, master, words, when) in enumerate(steps):
        x = x0 + i * (pw + gap)
        f.rect(x, y0, pw, 428, stroke=RULE, fill=PAPER, rx=8)
        f.badge(x + 22, y0 + 24, i + 1, INK)
        f.text(x + 42, y0 + 30, title, size=15, weight="bold")
        # the two cards (and, in step 4, the memory card that answers)
        f.area(x + 12, y0 + 56, 78, 60, "off")
        f.text(x + 51, y0 + 80, "slot 2", size=12, anchor="middle", weight="bold")
        f.text(x + 51, y0 + 96, "MMU/data", size=11, anchor="middle", color=MUTED)
        f.text(x + 51, y0 + 109, "+ arbiter", size=11, anchor="middle", color=MUTED)
        f.area(x + pw - 82, y0 + 56, 70, 60, "off")
        f.text(x + pw - 47, y0 + 82, "slot 5", size=12, anchor="middle", weight="bold")
        f.text(x + pw - 47, y0 + 98, "disk", size=11, anchor="middle", color=MUTED)
        # the request pair
        for k, (name, low, frm) in enumerate([("-BREQ5", not req, "r"), ("-BGNT5", not gnt, "l")]):
            yy = y0 + 150 + k * 36
            a, b = (x + pw - 82, x + 90) if frm == "r" else (x + 90, x + pw - 82)
            f.wire([(a, yy), (b, yy)], CTRL, 4 if low else 1.5, arrow="end" if low else None)
            f.text(x + pw / 2, yy - 10, name + (" low" if low else " high"), size=11, anchor="middle", color=CTRL,
                   weight="bold" if low else "normal")
        # the bus: address, data, and the strobes and -ACK
        yb = y0 + 226
        dash = None if master else "6 4"
        for k, c in enumerate((ADDR, DATA, CTRL)):
            f.path("M%g,%g L%g,%g" % (x + 12, yb + 8 * k, x + pw - 12, yb + 8 * k), c, 3, dash=dash)
        if master:
            mx = x + 51 if master == "slot2" else x + pw - 47
            f.wire([(mx, y0 + 116), (mx, yb - 4)], ADDR, 2.5)
        if i == 3:                       # the memory card that answers, below the bus: -ACK up to the line
            f.area(x + pw / 2 - 40, yb + 36, 80, 40, "off")
            f.text(x + pw / 2, yb + 52, "slot 3", size=11, anchor="middle", weight="bold")
            f.text(x + pw / 2, yb + 67, "memory", size=11, anchor="middle", color=MUTED)
            f.wire([(x + pw / 2, yb + 36), (x + pw / 2, yb + 20)], CTRL, 2.5)
            f.text(x + pw / 2 + 46, yb + 60, "-ACK", size=11, color=CTRL, weight="bold")
        f.lines(x + 14, y0 + 326, words, size=13, gap=18)
        f.text(x + 14, y0 + 412, "when: " + when, size=12, color=CTRL, weight="bold")
        if i < 4:
            f.wire([(x + pw + 1, y0 + 170), (x + pw + gap - 1, y0 + 170)], INK, 2)
    f.legend(24, 548, [("wire", ADDR, "address (J1)"), ("wire", DATA, "data"),
                       ("wire", CTRL, "control: the strobes and -ACK; the request pair")], size=12)
    f.wire([(640, 544), (666, 544)], MUTED, 3, arrow=None, dash="6 4")
    f.text(672, 548, "dashed: nobody drives these lines", size=12)
    f.text(24, 576, "Among slots 3 to 9 the slot matters only in step 2: when two cards ask at the same clock edge, "
                    "slot 0 wins, then the highest-numbered slot.", size=12, color=MUTED)
    f.save(out("dma.svg"))


# ---------------------------------------------------------------------------------------------------------------
def layers():
    f = Figure(1100, 560, "The six copper layers of the backplane, top to bottom, with one socket pin through them")
    f.title_block("Inside the board: six copper layers", "A cross-section, not to scale. The board is 1.6 mm thick.")
    rows = [("F.Cu (top)", "row A's tracks", "track"), ("In1", "the ground plane", "gnd"),
            ("In2", "row B's tracks", "track"), ("In3", "the request lines' short links to their pins", "track"),
            ("In4", "the +5 V plane", "v5"), ("B.Cu (bottom)", "row C's tracks", "track")]
    px = 290                               # the socket pin: a plated hole through every layer
    y = 130
    ys = {}
    for name, what, k in rows:
        ys[name] = y
        if k == "track":
            f.rect(200, y, 360, 14, stroke=RULE, fill=PAPER, rx=0, sw=1)
            for t in ((5,) if name == "In3" else (0, 4, 6, 8)):
                f.rect(212 + t * 38, y + 2, 22, 10, stroke=INK, fill=INK, rx=1, sw=0.8)
        elif k == "gnd":
            f.rect(200, y, 360, 14, stroke="#4b5563", fill="#9ca3af", rx=0, sw=1)
            f.rect(px - 22, y - 1, 44, 16, stroke=PAPER, fill=PAPER, rx=0, sw=0)
        else:
            f.rect(200, y, 360, 14, stroke=AREA["brown"][0], fill=AREA["brown"][0], rx=0, sw=1)
            f.rect(px - 22, y - 1, 44, 16, stroke=PAPER, fill=PAPER, rx=0, sw=0)
        f.text(186, y + 12, name, size=14, anchor="end", weight="bold")
        f.text(580, y + 12, what, size=13, weight="bold" if k != "track" else "normal",
               color=AREA["brown"][0] if k == "v5" else INK)
        y += 14
        if name != "B.Cu (bottom)":
            f.rect(200, y, 360, 46, stroke="#d6d3d1", fill="#f5f5f4", rx=0, sw=0.5)
            y += 46
    # the pin: a plated barrel, joined to one track on F.Cu (a row A pin), clear of the planes
    top, bot = ys["F.Cu (top)"] - 30, y + 10
    f.rect(px - 9, top, 18, bot - top, stroke="#a16207", fill="#fde68a", rx=2, sw=2)
    f.rect(px - 16, ys["F.Cu (top)"], 32, 14, stroke=INK, fill=INK, rx=1, sw=1)
    f.path("M%g,%g L%g,%g" % (px + 16, ys["F.Cu (top)"] + 7, 342, ys["F.Cu (top)"] + 7), INK, 6)
    f.text(px + 16, top + 12, "a socket pin (row A), through the board", size=12, weight="bold", color="#a16207")
    f.lines(24, y + 46, ["The pin goes through all six layers in a plated hole. It joins its own track on one layer (here "
                         "F.Cu, for a row A pin); each solid plane",
                         "has a clear ring cut round the hole, so the pin does not touch ground or +5 V. Only a few of "
                         "the tracks on each layer are drawn."], size=13, gap=18)
    f.lines(24, y + 100, ["A whole plane lies between any two layers of long bus tracks, so a signal on one long track "
                          "does not disturb the track above or below it."], size=13, gap=18)
    f.legend(24, y + 140, [("wire", INK, "copper tracks"), ("wire", "#9ca3af", "ground plane"),
                           ("wire", AREA["brown"][0], "+5 V plane"), ("wire", "#d6d3d1", "insulating board")], size=12)
    f.h = y + 160
    f.save(out("layers.svg"))


# ---------------------------------------------------------------------------------------------------------------
def pulled_up():
    """A shared open-drain line (-ACK): any card may pull it low; one resistor at the back brings it high. Beside it,
    how fast the line rises through 680 ohms, 1k and 10k into about 200 pF (backplane-theory §5: 2.0 V at 0.51 RC)."""
    f = Figure(1240, 560, "A shared open-drain line with one pull-up, and how fast it rises for three resistor values")
    f.title_block("A pulled-up line: -ACK", "Any card can pull the line low; none drives it high. One resistor at "
                                            "the back pulls it up when every card has let go.")
    yl = 150                                     # the -ACK wire, across the top
    xs = [60, 190, 320, 450]
    names = ["memory", "memory", "I/O", "disk"]
    f.path("M%g,%g L%g,%g" % (xs[0] + 76, yl, 620, yl), CTRL, 4)
    f.text(xs[0] + 76, yl - 14, "-ACK: one wire past every slot", size=13, color=CTRL, weight="bold")
    for i, (x, n) in enumerate(zip(xs, names)):
        f.area(x, 180, 100, 130, "off")
        f.text(x + 8, 202, n, size=13, weight="bold")
        on = i == 1
        sx = x + 76
        f.dot(sx, yl, CTRL, 5)
        f.path("M%g,%g L%g,%g" % (sx, yl, sx, 226), CTRL if on else INK, 3 if on else 1.5)
        f.dot(sx, 226, INK, 3)
        # the switch (an open-drain output): closed on the card that is answering
        if on:
            f.path("M%g,%g L%g,%g" % (sx, 226, sx, 256), CTRL, 3)
        else:
            f.path("M%g,%g L%g,%g" % (sx, 256, sx + 18, 232), INK, 2)
        f.dot(sx, 256, INK, 3)
        f.path("M%g,%g L%g,%g" % (sx, 256, sx, 276), INK, 2)
        f.path("M%g,%g L%g,%g M%g,%g L%g,%g M%g,%g L%g,%g" % (sx - 12, 276, sx + 12, 276, sx - 7, 282, sx + 7, 282,
                                                           sx - 3, 288, sx + 3, 288), INK, 2)
        f.text(x + 50, 332, "pulling low" if on else "let go", size=12, anchor="middle",
               color=CTRL if on else MUTED, weight="bold" if on else "normal")
    # the pull-up at the back: from -ACK up to +5 V
    rx = 640
    f.area(rx - 54, 66, 128, 190, "pullups")
    f.path("M%g,%g L%g,%g L%g,%g" % (620, yl, rx + 10, yl, rx + 10, 140), CTRL, 4)
    f.rect(rx, 100, 20, 40, stroke=INK, fill=PAPER, rx=2)
    f.path("M%g,%g L%g,%g M%g,%g L%g,%g" % (rx + 10, 100, rx + 10, 88, rx - 4, 88, rx + 24, 88), INK, 2)
    f.text(rx + 10, 80, "+5 V", size=12, anchor="middle", weight="bold", color=AREA["brown"][0])
    f.text(rx + 28, 124, "R2 1k", size=12, weight="bold")
    f.lines(rx + 10, 200, ["the pull-up,", "at the back"], size=11, anchor="middle", color=AREA["pullups"][0],
            gap=14)
    f.lines(60, 370, ["The card that owns the address closes its switch (an open-drain output): -ACK goes low.",
                      "When every switch is open, only the resistor pulls the line up, charging its",
                      "capacitance of about 200 pF. A resistor R charging a capacitance C takes a time of",
                      "about R × C; the line passes 2.0 V, where a 74HCT input reads high, after half of that."],
            size=13, gap=19)
    # the rise curves
    gx, gy, gw, gh = 760, 110, 440, 300
    tmax = 1200.0
    T = lambda t: gx + gw * t / tmax
    V = lambda v: gy + gh - gh * v / 5.0
    f.path("M%g,%g L%g,%g L%g,%g" % (gx, gy, gx, gy + gh, gx + gw, gy + gh), INK, 1.5)
    f.path("M%g,%g L%g,%g" % (gx, V(2.0), gx + gw, V(2.0)), MUTED, 1, dash="4 4")
    f.text(gx - 6, V(2.0) + 4, "2.0 V", size=11, anchor="end", color=MUTED)
    f.text(gx - 6, V(5.0) + 4, "5 V", size=11, anchor="end", color=MUTED)
    f.text(gx - 6, V(0) + 4, "0 V", size=11, anchor="end", color=MUTED)
    for t in (0, 333, 667, 1000):
        f.path("M%g,%g L%g,%g" % (T(t), gy + gh, T(t), gy + gh + 6), INK, 1.2)
        f.text(T(t), gy + gh + 20, "%d ns" % t, size=11, anchor="middle")
    f.text(gx + gw / 2, gy + gh + 40, "time after the last card lets go (one clock period is 333 ns)", size=12,
           anchor="middle", color=MUTED)
    for r, label, sw in ((680, "680 Ω (-WAIT): 70 ns", 3), (1000, "1k (-ACK, strobes): 100 ns", 3),
                         (10000, "10k (address, data): 1 µs", 3)):
        rc = r * 200e-12 * 1e9
        pts = [(T(t), V(5 * (1 - math.exp(-t / rc)))) for t in range(0, int(tmax) + 1, 10)]
        f.wire(pts, CTRL if r < 10000 else MUTED, sw if r == 1000 else 2, arrow=None)
        tc = 0.51 * rc
        f.dot(T(tc), V(2.0), INK, 4)
    f.text(T(30), V(4.4), "680 Ω", size=12, weight="bold", color=CTRL)
    f.text(T(270), V(3.2), "1k", size=12, weight="bold", color=CTRL)
    f.text(T(1010), V(2.6), "10k", size=12, weight="bold", color=MUTED)
    f.lines(gx, gy + gh + 74, ["Each dot: the line reaches 2.0 V. 680 Ω: about 70 ns; 1k: about 100 ns;",
                               "10k: about 1 µs, three whole clock periods."], size=12, gap=16)
    f.text(24, 520, "Design figures: about 200 pF of line (ten sockets, the cards' inputs and 37 to 40 cm of track); "
                    "the board is not built yet.", size=12, color=MUTED, italic=True)
    f.legend(24, 546, [("pullups", "the pull-ups at the back"), ("wire", CTRL, "-ACK, and the faster rises"),
                       ("wire", MUTED, "the 10k rise")], size=12)
    f.save(out("pulled-up.svg"))


def handover():
    """-MWR let go while low (the master's drivers turned off): through 1k it is above 2.0 V in about 100 ns, before
    the next second half of the clock; through 10k it would stay low for about 1 us. Beside it an address line left low,
    drifting up through its 10k. RC curves into 200 pF, as backplane-theory §5 works them."""
    f = Figure(1240, 640, "A write strobe let go while low, rising through 1k and through 10k, against the clock")
    f.title_block("Why the strobes have 1k: a strobe let go while it is still low",
                  "The master turns its drivers off at the edge that ends its cycle, with -MWR still low. Nobody "
                  "drives the lines until the next master: from the next rising edge at the earliest.")
    t = Timing(f, 24, 120, 290, row_h=60, name_w=170)
    tmax = 3.4                                   # in clock periods of 333 ns
    X = lambda ns: t.X(ns / 333.0)
    for k in range(4):
        # shade every second half: where the memory card writes if -MWR is low
        f.rect(X(333 * k + 167), 104, X(333 * k + 333) - X(333 * k + 167), 430, stroke="none", fill="#fee2e2", rx=0,
               sw=0) if 333 * k + 167 < tmax * 333 else None
    t.steps(3, ["the first clock period after", "the second", "the third"], 104, 534)
    t.signal("CLK", [(-0.15, 0, 0), (0, 0.5, 1), (0.5, 1, 0), (1, 1.5, 1), (1.5, 2, 0), (2, 2.5, 1), (2.5, 3, 0),
                     (3, tmax, 1)], CTRL)
    t.signal("drivers", [(-0.15, 0, "bus"), (0, tmax, "z")], INK, label_color=INK,
             note=("the old master lets go: no card drives the strobe, the address or the data", 0.02))
    # the analogue rows
    def analog(name, rows, colour, labels):
        y = t.y0 + t.row * t.rh
        hi, lo = y + 4, y + t.rh * 2 - 22
        Vy = lambda v: lo - (lo - hi) * v / 5.0
        f.text(t.x0, (hi + lo) / 2 + 5, name, size=14, color=colour, weight="bold", mono=True)
        f.path("M%g,%g L%g,%g" % (t.X(-0.15), Vy(2.0), t.X(tmax), Vy(2.0)), MUTED, 1, dash="4 4")
        f.text(t.X(tmax) + 6, Vy(2.0) + 4, "2.0 V", size=11, color=MUTED)
        for r, start, c, sw in rows:
            rc = r * 200e-12 * 1e9
            pts = [(t.X(-0.15), Vy(start)), (t.X(0), Vy(start))]
            pts += [(X(ns), Vy(5 - (5 - start) * math.exp(-ns / rc))) for ns in range(0, int(tmax * 333) + 1, 8)]
            f.wire(pts, c, sw, arrow=None)
            if start < 2.0:
                tc = -rc * math.log((5 - 2.0) / (5 - start))
                if tc < tmax * 333:
                    f.dot(X(tc), Vy(2.0), INK, 4)
        for (tx, v, s_, c) in labels:
            f.text(X(tx), Vy(v), s_, size=12, color=c, weight="bold")
        t.row += 2
    analog("-MWR", [(1000, 0.1, CTRL, 3), (10000, 0.1, MUTED, 2.2)], CTRL,
           [(110, 4.2, "with 1k: high in about 100 ns", CTRL),
            (420, -0.55, "with 10k: still low for about 1 µs", MUTED)])
    analog("A5", [(10000, 0.1, ADDR, 2.2)], ADDR,
           [(130, -0.55, "an address line that was low, on its 10k: a few tenths of a volt by 100 ns", ADDR)])
    f.text(X(167) + 4, 552, "shaded: the second half of each clock period, when the memory card writes if -MWR is "
                            "low", size=12, color=CTRL, weight="bold")
    f.lines(24, 578, ["With 1k the strobe ends before the next second half begins, while the address has hardly "
                      "moved. With 10k the memory card would write again, to an address no card is driving."],
            size=12, gap=16, color=MUTED)
    # the key: only the shapes this picture uses
    e, kx, ky = 6, 24, 618
    f.path("M%g,%g L%g,%g L%g,%g L%g,%g L%g,%g L%g,%g Z" % (kx, ky, kx + e, ky - 9, kx + 40 - e, ky - 9, kx + 40, ky,
                                                     kx + 40 - e, ky + 9, kx + e, ky + 9), INK, 1.8)
    f.text(kx + 48, ky + 5, "a card driving the lines", size=12)
    f.path("M%g,%g L%g,%g" % (kx + 240, ky, kx + 280, ky), MUTED, 1.6, dash="5 4")
    f.text(kx + 288, ky + 5, "nobody drives the lines", size=12)
    f.path("M%g,%g L%g,%g" % (kx + 480, ky, kx + 520, ky), MUTED, 1, dash="4 4")
    f.text(kx + 528, ky + 5, "2.0 V, where a 74HCT input starts to read high", size=12)
    f.save(out("handover.svg"))


# ---------------------------------------------------------------------------------------------------------------
GROUPS = {          # the tinted groups; the sockets and mounting holes are left untinted (an outline on them could
                    # not be seen), and the page's table says so
    "pullups": ["RN%d" % i for i in range(1, 13)] + ["R2", "R3", "R4", "R6", "R9", "R10", "R11"],
    "clock": ["R7", "C1", "R8", "C2"],
    "pgood": ["U1", "R5", "C45", "C46", "C47"],
    "power": ["P1", "P2", "P3", "P4", "C43", "C44", "D1", "R1"] + ["C%d" % i for i in range(3, 43)],
}
# a tag for each group of parts: (text, the part it points at, where the tag stands in board mm or None for just below
# the part). In the crowded corner round U1 each tag stands clear, with a leader line to its part.
TAG = [("D1 +5V LED, R1", "D1", None), ("RN2-RN12", "RN4", None), ("R2, R3, R9, R10", "R2", None),
       ("P1 +5V", "P1", None), ("P2 GND", "P2", None), ("P3 +5V", "P3", None), ("P4 GND", "P4", None),
       ("C43", "C43", None), ("C44", "C44", None),
       ("R6, R11", "R6", (433, 180)), ("RN1", "RN1", (392.7, 190)), ("R4", "R4", (424, 208)),
       ("R5", "R5", (444, 208)), ("U1 TL7705A, C45-C47", "U1", (404, 247)), ("R8, C2", "R8", (428, 236)),
       ("R7, C1", "R7", (452, 236))]
INSET = (390.0, 22.0, 462.0, 280.0)     # the back of the board, board mm: drawn again, larger, beside the board
SOCKET_ROWS = {"J1": (17.6, 110.4), "J2": (151.0, 243.7), "J3": (284.3, 377.1)}     # board mm, from the sockets' pads


def pad_boxes():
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


def tinted_render():
    """The KiCad render, lying flat as in the frame (slot 0, the front, at the left), each area outlined; beside it
    the back of the board again, larger, with its parts tagged; J1, J2 and J3 named at the left."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(RENDER).convert("RGBA")
    # board mm -> pixels: the board's green spans x 30-2369, y 29-1966 for 477 x 394.7 mm
    def P(bx, by): return 30 + 4.9036 * bx, 29 + 4.9075 * by
    boxes = pad_boxes()
    over = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    hexrgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
    onboard = lambda h: tuple(round(c * 165 / 255 + g * (255 - 165) / 255) for c, g in zip(hexrgb(h), (39, 70, 50)))   # a tint as it looks on the board
    rects = {}
    for kind, refs in GROUPS.items():
        line = RENDER_LINE[kind]
        for ref in refs:
            x0, y0, x1, y1 = boxes[ref]
            (l, t), (r_, b) = P(x0 - 1.0, y0 - 1.0), P(x1 + 1.0, y1 + 1.0)
            d.rounded_rectangle([l, t, r_, b], 5, fill=hexrgb(line) + (165,), outline=hexrgb(line) + (255,), width=4)
            rects[ref] = (l, t, r_, b, line)
    im = Image.alpha_composite(im, over)
    # the inset: the back of the board, cropped and enlarged
    (ix0, iy0), (ix1, iy1) = P(INSET[0], INSET[1]), P(INSET[2], INSET[3])
    k = 1.5
    inset = im.crop((int(ix0), int(iy0), int(ix1), int(iy1)))
    inset = inset.resize((int(inset.width * k), int(inset.height * k)), Image.LANCZOS)
    lm, gap = 170, 60                       # a margin at the left for J1, J2 and J3
    sheet = Image.new("RGBA", (lm + im.width + gap + inset.width + 24, max(im.height, inset.height + 130) + 70),
                      (255, 255, 255, 255))
    sheet.paste(im, (lm, 0))
    ox, oy = lm + im.width + gap, 130
    sheet.paste(inset, (ox, oy))
    d = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 30)
    big = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 44)
    huge = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 64)
    ink = (31, 35, 40, 255)
    # leader lines from the back corner of the board to the inset (no frame on the board: it would cover its lettering)
    d.line([(lm + ix1, iy0), (ox, oy)], fill=(87, 96, 106, 255), width=3)
    d.line([(lm + ix1, iy1), (ox, oy + inset.height)], fill=(87, 96, 106, 255), width=3)
    d.rectangle([ox, oy, ox + inset.width, oy + inset.height], outline=ink, width=4)
    d.text((ox, 14), "the back of", font=big, fill=ink)
    d.text((ox, 64), "the board, enlarged", font=big, fill=ink)
    # J1, J2, J3 at the left; front and back under the board
    for j, (ya, yb) in SOCKET_ROWS.items():
        y = (P(0, ya)[1] + P(0, yb)[1]) / 2
        d.text((lm - 24 - d.textlength(j, font=huge), y - 34), j, font=huge, fill=ink)
    d.text((lm, im.height + 10), "the front: slot 0", font=big, fill=ink)
    w = d.textlength("the back, past slot 9", font=big)
    d.text((lm + im.width - w, im.height + 10), "the back, past slot 9", font=big, fill=ink)

    def tag(text, cx, by, line):
        w = d.textlength(text, font=font)
        box = [cx - w / 2 - 7, by + 4, cx + w / 2 + 7, by + 44]
        d.rounded_rectangle(box, 6, fill=(255, 255, 255, 245), outline=hexrgb(line) + (255,), width=4)
        d.text((cx - w / 2, by + 6), text, font=font, fill=ink)

    to_inset = lambda px, py: (ox + (px - ix0) * k, oy + (py - iy0) * k)
    for text, ref, at in TAG:
        l, t, r_, b, line = rects[ref]
        if ref == "D1":
            tag(text, lm + (l + r_) / 2 + 60, b, line)
            continue
        if at is None:
            cx, by = to_inset((l + r_) / 2, b)
        else:
            cx, cy = to_inset(*P(*at))
            px, py = to_inset((l + r_) / 2, (t + b) / 2)
            by = cy - 24
            d.line([(px, py), (cx, cy)], fill=hexrgb(line) + (255,), width=3)
        tag(text, cx, by, line)
    legend = [("pullups", "pull-ups"), ("clock", "clock termination"), ("pgood", "power good"),
              ("power", "power: bolts, capacitors, LED")]
    cols, lh = 2, 64
    rows = (len(legend) + cols - 1) // cols
    full = Image.new("RGBA", (sheet.width, sheet.height + 30 + lh * rows), (255, 255, 255, 255))
    full.paste(sheet, (0, 0))
    d = ImageDraw.Draw(full)
    lf = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 46)
    for i, (kk, t) in enumerate(legend):
        x = lm + (i % cols) * (full.width - lm) / cols
        y = sheet.height + 20 + (i // cols) * lh
        d.rounded_rectangle([x, y, x + 52, y + 44], 6, fill=onboard(RENDER_LINE[kk]), outline=hexrgb(RENDER_LINE[kk]), width=5)
        d.text((x + 68, y), t, font=lf, fill=ink)
    full = full.convert("RGB")
    full.thumbnail((1800, 1400))
    clean = Image.new("RGB", full.size)                 # a fresh image: no text chunks or other metadata
    clean.putdata(list(full.getdata()))
    clean.save(out("render-tinted.png"), optimize=True)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    machine()
    wires()
    pins()
    pulled_up()
    handover()
    clock()
    power_good()
    dma()
    layers()
    bus_cycle(out("bus-cycle.svg"))
    tinted_render()
