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
from p32machine import in_the_machine  # noqa: E402

# the backplane's areas (the key of the page's table in section 3); teal and yellow stay memory's and ROM's
name_areas(sockets="grey", pullups="violet", clock="pink", pgood="orange", power="brown", holes="off")

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(REPO, "docs", "images")
PCB = os.path.join(REPO, "hardware", "backplane", "kicad", "backplane.kicad_pcb")
RENDER = os.path.join(REPO, "hardware", "backplane", "kicad", "backplane-render-top.png")


def out(name): return os.path.join(OUT, "backplane-" + name)


# ---------------------------------------------------------------------------------------------------------------
def machine():
    full = [(ADDR, "both"), (DATA, "both"), (CTRL, "both")]
    slave = [(ADDR, "in"), (DATA, "both"), (CTRL, "both")]
    links = {0: full, 1: [(CTRL, "out")], 2: [(ADDR, "out"), (DATA, "both"), (CTRL, "both")],
             3: slave, 4: slave, 5: slave, 6: full, 7: slave}
    in_the_machine(out("in-the-machine.svg"), "backplane", links,
                   "Where the backplane sits in the machine",
                   "The backplane lies flat at the bottom of the frame; every card stands in it, connectors down, "
                   "like books on a shelf.",
                   notes=["Slot 0 is the front. Past slot 9, at the back, are the parts no card can hold and the "
                          "bolts where the +5 V supply's cables arrive.",
                          "The debug, MMU / data and disk cards can drive the address (become bus master); the "
                          "others only listen to it and answer."])


# ---------------------------------------------------------------------------------------------------------------
SX0, SDX = 90, 96          # slot 0's x, and the slot pitch, in the wiring picture


def wires():
    f = Figure(1180, 720, "The backplane's three kinds of wire: bused lines, a slot's request pair, and the local link")
    f.title_block("Three kinds of wire", "Seen from above: ten slots, each a column of three sockets (J1, J2, J3). "
                                         "Slot 0, the front, is at the left.")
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
    f.path("M%g,%g L%g,%g" % (SX0 - 6, yb, SX0 + 9 * SDX + 60, yb), ADDR, 4)
    for s in range(10):
        f.dot(SX0 + s * SDX + 14, yb, ADDR, 5)
    f.area(SX0 + 9 * SDX + 60, yb - 14, 48, 28, "pullups", rx=3)
    f.text(SX0 + 9 * SDX + 84, yb + 5, "10k", size=11, anchor="middle", weight="bold")
    f.text(SX0 + 9 * SDX + 84, yb - 22, "pull-up", size=11, color=AREA["pullups"][0], anchor="middle")
    f.text(SX0 - 6, tops["J1"] + h + 26, "A5, one of the 87 bused lines: one straight track past the same pin in all "
           "ten slots, to its pull-up at the back", size=12, weight="bold", color=ADDR)
    # a request pair: slot 5's, to slots 2 and 0
    yq, yg = tops["J2"] + 36, tops["J2"] + 62
    x5, x2, x0 = SX0 + 5 * SDX + 14, SX0 + 2 * SDX + 14, SX0 + 14
    f.wire([(x5, yq), (x0, yq)], CTRL, 3, arrow=None)
    f.wire([(x2, yg), (x5, yg)], CTRL, 3, arrow=None, dash="7 4")
    for x in (x5, x2, x0):
        f.dot(x, yq, CTRL, 5)
    for x in (x5, x2):
        f.dot(x, yg, CTRL, 5)
    f.text(SX0 - 6, tops["J2"] + h + 26, "solid: -BREQ5, slot 5's request, to slot 2 (the arbiter) and slot 0 (the "
           "debug card)", size=12, color=CTRL, weight="bold")
    f.text(SX0 - 6, tops["J2"] + h + 44, "dashed: -BGNT5, the grant, from slot 2 back to slot 5, seen in slot 0 too",
           size=12, color=CTRL, weight="bold")
    f.wire([(x0, yg), (x2, yg)], CTRL, 3, arrow=None, dash="7 4")
    f.dot(x0, yg, CTRL, 5)
    # the local link: J3, slots 0-2 only
    yl = tops["J3"] + 50
    f.path("M%g,%g L%g,%g" % (SX0 + 14, yl, SX0 + 2 * SDX + 14, yl), INK, 5)
    for s in range(3):
        f.dot(SX0 + s * SDX + 14, yl, INK, 6)
    f.text(SX0 - 6, tops["J3"] + h + 26, "the local link: 62 lines between the CPU card (slot 1) and the MMU / data "
           "card (slot 2); the debug card (slot 0) can listen.", size=12, weight="bold")
    f.text(SX0 - 6, tops["J3"] + h + 44, "In slots 3 to 9, J3 carries only power.", size=12)
    f.legend(24, 656, [("wire", ADDR, "a bused line (here an address line)"), ("wire", CTRL, "a request pair"),
                       ("wire", INK, "the local link")], size=12)
    f.text(24, 690, "Drawn: one line of each kind. The real board has 87 bused lines plus 19 bused spares, a request "
                    "pair for each slot 3 to 9 and one for slot 0, and the 62-line link.", size=12, color=MUTED)
    f.save(out("wires.svg"))


# ---------------------------------------------------------------------------------------------------------------
def pins():
    f = Figure(1180, 520, "Where power and ground are on each 96-pin socket")
    f.title_block("Power on every connector", "Each socket has three rows of 32 pins, A, B and C. Pin 1 is at the "
                                              "left.")
    V5, GND = AREA["brown"], ("#1f2328", "#4b5563")

    def kind(conn, row, n):
        if n in (1, 2): return "v"
        if n in (31, 32): return "g"
        if row == "B" and n % 2 == 1: return "g"
        if conn == "J2" and row == "B" and n % 2 == 0: return "v"
        return "s"

    for k, (conn, label) in enumerate([("J1", "J1 and J3"), ("J2", "J2")]):
        y0 = 140 + k * 170
        f.text(24, y0 - 28, label, size=15, weight="bold")
        for r, row in enumerate("ABC"):
            y = y0 + r * 32
            f.text(60, y + 19, row, size=13, anchor="middle", weight="bold", color=MUTED)
            for n in range(1, 33):
                x = 80 + (n - 1) * 33
                t = kind(conn, row, n)
                if t == "v": f.rect(x, y, 28, 26, stroke=V5[0], fill=V5[1], rx=3, sw=1.6)
                elif t == "g": f.rect(x, y, 28, 26, stroke=GND[0], fill=GND[1], rx=3, sw=1.2)
                else: f.rect(x, y, 28, 26, stroke=RULE, fill=PAPER, rx=3, sw=1)
                if r == 0 and k == 0:
                    f.text(x + 14, y0 - 6, str(n), size=10, anchor="middle", color=MUTED)
    for i, (fill, stroke, t) in enumerate([(V5[1], V5[0], "+5 V"), (GND[1], GND[0], "ground"),
                                           (PAPER, RULE, "a signal")]):
        x = 80 + i * 150
        f.rect(x, 474, 26, 20, stroke=stroke, fill=fill, rx=3)
        f.text(x + 34, 489, t, size=13)
    f.text(560, 489, "Each card: 32 +5 V pins and 60 ground pins along its edge.", size=13, color=MUTED)
    f.save(out("pins.svg"))


# ---------------------------------------------------------------------------------------------------------------
def clock():
    f = Figure(1180, 560, "The clock line and its termination at the far end, and a clock edge with and without it")
    f.title_block("The clock line and its termination", "CLK runs from the CPU card in slot 1 to the back of the "
                                                         "board, past slot 9; -CLK runs beside it the same way.")
    y = 140
    for s in range(10):
        x = 80 + s * 84
        f.rect(x, y - 30, 26, 60, stroke=MUTED, fill="#f3f4f6", rx=3)
        f.text(x + 13, y - 38, str(s), size=12, anchor="middle", color=MUTED, weight="bold")
    f.text(60, y - 38, "slot", size=12, anchor="end", color=MUTED)
    f.chip(76, y + 46, 120, 42, "off", "CPU card", None, None, size=12)
    f.wire([(80 + 84 + 13, y + 46), (80 + 84 + 13, y)], CTRL, 3)
    f.path("M%g,%g L%g,%g" % (80 + 84 + 13, y, 920, y), CTRL, 4)
    f.text(320, y + 56, "CLK: one straight track past every slot", size=13, color=CTRL, weight="bold")
    # the termination
    f.area(910, y - 50, 220, 160, "clock")
    f.path("M920,%g L950,%g" % (y, y), CTRL, 3)
    f.rect(950, y - 9, 44, 18, stroke=INK, fill=PAPER, rx=2)
    f.text(972, y - 16, "R7 100 Ω", size=12, anchor="middle", weight="bold")
    f.path("M994,%g L1030,%g L1030,%g" % (y, y, y + 22), INK, 2)
    f.path("M1016,%g L1044,%g M1016,%g L1044,%g" % (y + 22, y + 22, y + 30, y + 30), INK, 3)
    f.text(1052, y + 30, "C1 150 pF", size=12, weight="bold")
    f.path("M1030,%g L1030,%g M1018,%g L1042,%g M1022,%g L1038,%g M1026,%g L1034,%g" % (
        y + 30, y + 50, y + 50, y + 50, y + 55, y + 55, y + 60, y + 60), INK, 2)
    f.text(1020, y + 86, "past slot 9, at the back", size=11, anchor="middle", color=AREA["clock"][0])
    # two edges, as sketches
    def edge(x0, y0, ring, title, colour):
        f.text(x0, y0 - 10, title, size=14, weight="bold", color=colour)
        hi, lo = y0 + 30, y0 + 120
        pts = [(x0, lo), (x0 + 60, lo), (x0 + 72, hi)]
        if ring:
            amp, x = 34, x0 + 72
            for i in range(8):
                x += 18
                pts.append((x, hi + (amp if i % 2 == 0 else -amp * 0.8)))
                amp *= 0.72
        pts.append((x0 + 440, hi))
        f.wire(pts, colour, 2.5, arrow=None)
        f.path("M%g,%g L%g,%g" % (x0, y0 + 75, x0 + 440, y0 + 75), MUTED, 1, dash="4 4")
        f.text(x0 + 444, y0 + 79, "2.0 V", size=11, color=MUTED)
    edge(60, 300, True, "without the termination: the edge rings", MUTED)
    edge(640, 300, False, "with it: one clean edge", CTRL)
    f.text(60, 470, "When the ringing dips back below 2.0 V, a card's 74HCT input can see a second edge where there "
                    "was one.", size=12)
    f.text(60, 490, "While an edge passes, C1 looks like a short and R7 soaks up the edge; once the line is steady, no "
                    "current flows.", size=12)
    f.text(60, 520, "Sketches of the shape, not measurements: the values 100 Ω and 150 pF are to be settled with a scope "
                    "on the bench.", size=12, color=MUTED, italic=True)
    f.legend(60, 546, [("wire", MUTED, "an edge with no termination"), ("wire", CTRL, "the terminated clock"),
                       ("clock", "the termination (R7, C1; R8, C2 for -CLK)")], size=12)
    f.save(out("clock.svg"))


# ---------------------------------------------------------------------------------------------------------------
def power_good():
    f = Figure(1180, 520, "+5 V rising at switch-on and PWROK following it, with a dip")
    f.title_block("Power good: the TL7705A holds PWROK low until +5 V is good",
                  "Time runs left to right, not to scale: the rise takes a few ms, the delay about 130 ms.")
    x0, x1 = 170, 1130
    # +5 V
    yv0, yv5 = 250, 110
    def V(v): return yv0 - (yv0 - yv5) * v / 5.0
    f.text(24, V(2.5) + 5, "+5 V", size=15, weight="bold", color=AREA["brown"][0])
    f.path("M%g,%g L%g,%g" % (x0, V(0), x1, V(0)), RULE, 1)
    f.path("M%g,%g L%g,%g" % (x0, V(4.55), x1, V(4.55)), AREA["pgood"][0], 1.5, dash="6 4")
    f.text(x0 - 8, V(4.55) + 4, "4.55 V", size=12, anchor="end", color=AREA["pgood"][0], weight="bold")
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
    f.text((xt + xg) / 2, yl + 60, "(set by C46, 10 µF)", size=11, anchor="middle", color=MUTED)
    f.text(xd1 + 15, V(5.0) - 16, "a dip below 4.55 V", size=12, anchor="middle")
    f.text(xdown - 4, yh - 10, "low at once", size=12, anchor="end", color=CTRL)
    f.text(24, 486, "While PWROK is low, the CPU card holds -RES low: every card stays in reset. PWROK is open-collector, "
                    "so the debug card can also pull it low.", size=12, color=MUTED)
    f.legend(24, 510, [("wire", AREA["brown"][0], "+5 V"), ("wire", CTRL, "PWROK"),
                       ("wire", AREA["pgood"][0], "the 4.55 V threshold")], size=12)
    f.save(out("power-good.svg"))


# ---------------------------------------------------------------------------------------------------------------
def dma():
    f = Figure(1200, 470, "The disk card in slot 5 takes the bus, in five steps")
    f.title_block("A worked example: the disk card takes the bus",
                  "Slot 2 holds the arbiter (on the MMU / data card); slot 5 the disk card. A thick red line is low, "
                  "a thin one high.")
    steps = [
        ("The request", 0, 1, "slot2", ["the disk card pulls", "-BREQ5 low"]),
        ("The grant", 0, 0, "slot2", ["the arbiter pulls", "-BGNT5 low"]),
        ("The hand-over", 0, 0, None, ["nobody drives the bus;", "the pull-ups hold it"]),
        ("Disk is master", 0, 0, "slot5", ["the disk card drives", "J1; a memory card", "answers on -ACK"]),
        ("Giving it back", 1, 1, "slot2", ["-BREQ5 and -BGNT5", "high; the MMU / data", "card drives again"]),
    ]
    pw, gap, x0, y0 = 222, 12, 24, 80
    for i, (title, req, gnt, master, words) in enumerate(steps):
        x = x0 + i * (pw + gap)
        f.rect(x, y0, pw, 340, stroke=RULE, fill=PAPER, rx=8)
        f.badge(x + 22, y0 + 24, i + 1, INK)
        f.text(x + 42, y0 + 30, title, size=15, weight="bold")
        # the two cards
        f.area(x + 14, y0 + 56, 70, 60, "off")
        f.text(x + 49, y0 + 82, "slot 2", size=12, anchor="middle", weight="bold")
        f.text(x + 49, y0 + 98, "arbiter", size=11, anchor="middle", color=MUTED)
        f.area(x + pw - 84, y0 + 56, 70, 60, "off")
        f.text(x + pw - 49, y0 + 82, "slot 5", size=12, anchor="middle", weight="bold")
        f.text(x + pw - 49, y0 + 98, "disk", size=11, anchor="middle", color=MUTED)
        # the request pair
        for k, (name, low, frm) in enumerate([("-BREQ5", not req, "r"), ("-BGNT5", not gnt, "l")]):
            yy = y0 + 146 + k * 36
            a, b = (x + pw - 84, x + 84) if frm == "r" else (x + 84, x + pw - 84)
            f.wire([(a, yy), (b, yy)], CTRL, 4 if low else 1.5, arrow="end" if low else None)
            f.text(x + pw / 2, yy - 10, name + (" low" if low else " high"), size=11, anchor="middle", color=CTRL,
                   weight="bold" if low else "normal")
        # the bus
        yb = y0 + 220
        dash = None if master else "6 4"
        f.path("M%g,%g L%g,%g" % (x + 14, yb, x + pw - 14, yb), ADDR, 3, dash=dash)
        f.path("M%g,%g L%g,%g" % (x + 14, yb + 8, x + pw - 14, yb + 8), DATA, 3, dash=dash)
        if master:
            mx = x + 49 if master == "slot2" else x + pw - 49
            f.wire([(mx, y0 + 116), (mx, yb - 4)], ADDR, 2.5)
        f.text(x + pw / 2, yb + 26, "J1: address, data, strobes", size=11, anchor="middle", color=MUTED)
        f.lines(x + 14, y0 + 276, words, size=13, gap=18)
        if i < 4:
            f.wire([(x + pw + 1, y0 + 170), (x + pw + gap - 1, y0 + 170)], INK, 2)
    f.text(24, 448, "The slot matters only in step 2: when two cards ask at the same clock edge, slot 0 wins, then the "
                    "highest-numbered slot.", size=12, color=MUTED)
    f.save(out("dma.svg"))


# ---------------------------------------------------------------------------------------------------------------
def layers():
    f = Figure(1000, 480, "The six copper layers of the backplane, top to bottom")
    f.title_block("Inside the board: six copper layers", "A cross-section, not to scale. The board is 1.6 mm thick.")
    rows = [("F.Cu (top)", "column a's tracks", "track"), ("In1", "the ground plane", "gnd"),
            ("In2", "column b's tracks", "track"), ("In3", "the request lines' short climbs, a few links", "track"),
            ("In4", "the +5 V plane", "v5"), ("B.Cu (bottom)", "column c's tracks", "track")]
    y = 90
    for name, what, k in rows:
        if k == "track":
            f.rect(200, y, 360, 14, stroke=RULE, fill=PAPER, rx=0, sw=1)
            for t in ((1, 4) if name == "In3" else range(9)):
                f.rect(212 + t * 38, y + 2, 22, 10, stroke=INK, fill=INK, rx=1, sw=0.8)
        elif k == "gnd":
            f.rect(200, y, 360, 14, stroke="#4b5563", fill="#9ca3af", rx=0, sw=1)
        else:
            f.rect(200, y, 360, 14, stroke=AREA["brown"][0], fill=AREA["brown"][0], rx=0, sw=1)
        f.text(186, y + 12, name, size=14, anchor="end", weight="bold")
        f.text(580, y + 12, what, size=13, weight="bold" if k != "track" else "normal",
               color=AREA["brown"][0] if k == "v5" else INK)
        y += 14
        if name != "B.Cu (bottom)":
            f.rect(200, y, 360, 46, stroke="#d6d3d1", fill="#f5f5f4", rx=0, sw=0.5)
            y += 46
    f.text(380, y + 26, "between copper layers: the board's insulating core", size=12, anchor="middle", color=MUTED)
    f.lines(24, y + 60, ["A whole plane lies between any two layers of long bus tracks, so two parallel lines 37 cm long",
                         "do not couple into each other."], size=13, gap=18)
    f.legend(24, y + 112, [("wire", INK, "copper tracks"), ("wire", "#9ca3af", "ground plane"),
                           ("wire", AREA["brown"][0], "+5 V plane")], size=12)
    f.h = y + 130
    f.save(out("layers.svg"))


# ---------------------------------------------------------------------------------------------------------------
GROUPS = {
    "sockets": ["S%dJ%d" % (s, j) for s in range(10) for j in (1, 2, 3)],
    "pullups": ["RN%d" % i for i in range(1, 13)] + ["R2", "R3", "R4", "R6", "R9", "R10", "R11"],
    "clock": ["R7", "C1", "R8", "C2"],
    "pgood": ["U1", "R5", "C45", "C46", "C47"],
    "power": ["P1", "P2", "P3", "P4", "C43", "C44", "D1", "R1"],
    "holes": ["H%d" % i for i in range(1, 19)],
}
TAG = {"U1": "U1 TL7705A", "D1": "D1 +5V", "RN1": "RN1", "R7": "R7", "R8": "R8", "R5": "R5", "P1": "P1 +5V",
       "P2": "P2 GND", "P3": "P3 +5V", "P4": "P4 GND", "C43": "C43", "C44": "C44", "RN4": "RN2-RN12", "R2": "R2, R3, R9, R10"}
INSET = (390.0, 22.0, 462.0, 280.0)     # the back field, board mm: drawn again, larger, beside the board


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
    the back field again, larger, with its parts tagged."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(RENDER).convert("RGBA")
    # board mm -> pixels: the board's green spans x 30-2369, y 29-1966 for 477 x 394.7 mm
    def P(bx, by): return 30 + 4.9036 * bx, 29 + 4.9075 * by
    boxes = pad_boxes()
    over = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    hexrgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
    rects = {}
    for kind, refs in GROUPS.items():
        line = RENDER_LINE[kind]
        for ref in refs:
            x0, y0, x1, y1 = boxes[ref]
            pad = 0.6 if kind == "sockets" else 1.0
            (l, t), (r_, b) = P(x0 - pad, y0 - pad), P(x1 + pad, y1 + pad)
            alpha = 30 if kind == "sockets" else 110
            d.rounded_rectangle([l, t, r_, b], 5, fill=hexrgb(line) + (alpha,), outline=hexrgb(line) + (255,),
                                width=3 if kind in ("sockets", "holes") else 4)
            rects[ref] = (l, t, r_, b, line)
    im = Image.alpha_composite(im, over)
    # the inset: the back field, cropped and enlarged
    (ix0, iy0), (ix1, iy1) = P(INSET[0], INSET[1]), P(INSET[2], INSET[3])
    k = 1.5
    inset = im.crop((int(ix0), int(iy0), int(ix1), int(iy1)))
    inset = inset.resize((int(inset.width * k), int(inset.height * k)), Image.LANCZOS)
    gap = 60
    sheet = Image.new("RGBA", (im.width + gap + inset.width, max(im.height, inset.height + 80)), (255, 255, 255, 255))
    sheet.paste(im, (0, 0))
    ox, oy = im.width + gap, 80
    sheet.paste(inset, (ox, oy))
    d = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 30)
    big = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 44)
    d.rectangle([ix0, iy0, ix1, iy1], outline=(31, 35, 40, 255), width=4)
    d.line([(ix1, iy0), (ox, oy)], fill=(87, 96, 106, 255), width=3)
    d.line([(ix1, iy1), (ox, oy + inset.height)], fill=(87, 96, 106, 255), width=3)
    d.rectangle([ox, oy, ox + inset.width, oy + inset.height], outline=(31, 35, 40, 255), width=4)
    d.text((ox, 20), "the back field, enlarged", font=big, fill=(31, 35, 40, 255))
    for ref, text in TAG.items():
        l, t, r_, b, line = rects[ref]
        if ref == "D1":
            cx, by = (l + r_) / 2, b
        else:
            cx, by = ox + ((l + r_) / 2 - ix0) * k, oy + (b - iy0) * k
        w = d.textlength(text, font=font)
        box = [cx - w / 2 - 7, by + 4, cx + w / 2 + 7, by + 44]
        d.rounded_rectangle(box, 6, fill=(255, 255, 255, 245), outline=hexrgb(line) + (255,), width=4)
        d.text((cx - w / 2, by + 6), text, font=font, fill=(31, 35, 40, 255))
    legend = [("sockets", "sockets"), ("pullups", "pull-ups"), ("clock", "clock termination"),
              ("pgood", "power good"), ("power", "power: entry, bulk caps, LED"), ("holes", "mounting holes")]
    cols, lh = 3, 64
    rows = (len(legend) + cols - 1) // cols
    full = Image.new("RGBA", (sheet.width, sheet.height + 40 + lh * rows), (255, 255, 255, 255))
    full.paste(sheet, (0, 0))
    d = ImageDraw.Draw(full)
    lf = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 46)
    for i, (kk, t) in enumerate(legend):
        x = 40 + (i % cols) * (full.width - 40) / cols
        y = sheet.height + 30 + (i // cols) * lh
        d.rounded_rectangle([x, y, x + 52, y + 44], 6, fill=hexrgb(AREA[kk][1]), outline=hexrgb(AREA[kk][0]), width=5)
        d.text((x + 68, y), t, font=lf, fill=(31, 35, 40, 255))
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
    clock()
    power_good()
    dma()
    layers()
    tinted_render()
