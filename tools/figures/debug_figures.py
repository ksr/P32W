"""The figures of docs/debug-card-how-it-works.md: the P32W debug card drawn for a hobbyist or a builder who has never
seen the P32W.

    python3 tools/figures/debug_figures.py          writes docs/images/debug-card-*.svg and the tinted render

Every fact drawn here is from docs/debug-card-theory.md, docs/debug-card.md, the netlist generators/card_debug.py (the
slices and their lines, the local bus map of GAL DBADR, DBDRV's enables, DBSEQ's states, DBCLK's phases, the trigger
RAMs' address halves), the firmware's README (hardware/debug-card/firmware) and the board
hardware/debug-card/kicad/debug-card.kicad_pcb (the part positions are read from it). The card is not built: the times
are the design's (debug-card-theory sections 8, 10, 11, 13).
"""
import math, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cardfig import Figure, name_areas, Timing, AREA, RENDER as RENDER_LINE, ADDR, DATA, CTRL, INK, MUTED, RULE, PAPER  # noqa: E402
from p32machine import in_the_machine  # noqa: E402

# the card's six areas and their colours (the key of the page's table in section 3)
name_areas(capture="teal", drive="pink", trigger="yellow", control="violet", host="orange", front="grey", mark="off")
LINK = "#1f2328"        # the local link (J3), drawn black as in the machine picture

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(REPO, "docs", "images")
PCB = os.path.join(REPO, "hardware", "debug-card", "kicad", "debug-card.kicad_pcb")
RENDER = os.path.join(REPO, "hardware", "debug-card", "kicad", "debug-card-render-top.png")


def out(name): return os.path.join(OUT, "debug-card-" + name)


# ---------------------------------------------------------------------------------------------------------------
def machine():
    links = {0: [(ADDR, "both"), (DATA, "both"), (CTRL, "both")]}
    in_the_machine(out("in-the-machine.svg"), "debug-card", links,
                   "Where the debug card sits in the machine",
                   "Slot 0, the front slot: every line of the bus, every slot's bus request and grant, and the local "
                   "link reach it.",
                   notes=["The debug card (slot 0, always) records every line it reaches. In DRIVE it can also drive "
                          "them: by borrowing the bus through the arbiter beside a running",
                          "CPU, or, with the CPU card pulled out, on its own. A USB cable joins its front edge to a "
                          "Mac."], j3=True)


# ---------------------------------------------------------------------------------------------------------------
def guard():
    """Who may drive: the mode switch, the two cards' ground ties, GAL DBDRV and its enables."""
    f = Figure(1280, 750, "How the debug card decides what it may drive: the mode switch, the host's ALONE bit and two "
                          "lines that say which cards are in, into GAL DBDRV")
    f.title_block("What the card may drive, decided by wiring (with one exception)",
                  "Three inputs the firmware cannot override: the MODE switch, and the CPU and MMU/data cards' own "
                  "ground ties. The host's bits only ask. The exception, LR, is marked.")
    # the switch
    f.area(40, 100, 300, 150, "front", rx=6)
    f.text(190, 126, "S1, the MODE switch", size=14, anchor="middle", weight="bold")
    f.rect(110, 150, 160, 34, stroke=INK, fill="#e5e7eb", rx=4)
    f.rect(118, 154, 60, 26, stroke=INK, fill=INK, rx=3)
    f.text(148, 205, "LISTEN: ground", size=12, anchor="middle")
    f.text(240, 205, "DRIVE: +5 V", size=12, anchor="middle")
    f.text(190, 232, "net DRIVE: 1 at DRIVE, 0 at LISTEN", size=12, anchor="middle", color=MUTED)
    f.wire([(340, 175), (470, 175)], CTRL, 2.5)
    f.text(350, 166, "DRIVE", size=12, color=CTRL, weight="bold")
    # the two cards' ties
    for i, (card, sig, slot) in enumerate((("the CPU card (slot 1)", "-CPUIN", "J3 B28"),
                                           ("the MMU/data card (slot 2)", "-MMUIN", "J3 B30"))):
        y = 290 + i * 120
        f.rect(40, y, 300, 90, stroke=INK, fill="#ffffff", rx=6)
        f.text(56, y + 26, card, size=13, weight="bold")
        f.text(56, y + 50, "ties %s (%s) to its ground:" % (sig, slot), size=12)
        f.text(56, y + 70, "low while the card is in its slot", size=12, color=MUTED)
        f.wire([(340, y + 45), (470, y + 45)], CTRL, 2.5)
        f.text(350, y + 36, sig, size=12, color=CTRL, weight="bold")
        f.path("M%g,%g L%g,%g" % (410, y + 45, 410, y + 10), CTRL, 1.5)
        f.text(410, y - 8, "10k to +5 V:", size=11, color=MUTED, anchor="middle")
        f.text(410, y + 5, "high when out", size=11, color=MUTED, anchor="middle")
    # the host's bits
    f.rect(40, 530, 300, 76, stroke=INK, fill="#ffffff", rx=6)
    f.text(56, 556, "the host's control register CTRL0:", size=13, weight="bold")
    f.text(56, 580, "ALONE, and a bit for each group", size=12)
    f.text(56, 598, "(GD, GBUS, GSYS, GLR, GJ3)", size=12, color=MUTED)
    f.wire([(340, 568), (470, 568)], CTRL, 2.5)
    # DBDRV
    f.chip(472, 130, 200, 476, "control", "U136 GAL DBDRV", "the drive enables", None, size=14)
    f.lines(490, 420, ["alone =", "  DRIVE and ALONE", "  and no CPU card", "", "the bus is the card's =",
                       "  alone and no", "  MMU/data card"], size=12)
    # the enables
    rows = [("D (slices 0-3)", "the bus is the card's and GD, or a DMA cycle writing"),
            ("BUS (slices 4-8)", "the bus is the card's and GBUS, or a DMA cycle"),
            ("SYS (slices 9-10)", "alone and GSYS"),
            ("GNT (slice 11)", "the bus is the card's and GSYS"),
            ("LR (slices 12-15)", "alone and GLR; MMU/data card in: only the firmware guards"),
            ("J3 (slices 16-18)", "alone and GJ3"),
            ("CLK, -CLK", "alone"),
            ("-ACK, -WAIT, -LOCK, -IRQ0-7", "DRIVE and the host's bit (no ALONE needed)"),
            ("-BREQ0; PWROK", "DRIVE and a DMA cycle (DBSEQ); DRIVE and MRES")]
    for i, (g, when) in enumerate(rows):
        y = 130 + i * 54
        f.wire([(674, y + 22), (740, y + 22)], CTRL, 2)
        f.area(742, y, 500, 46, "drive", rx=5)
        f.text(756, y + 20, g, size=13, weight="bold")
        f.text(756, y + 38, "on when: " + when, size=12)
    f.text(742, 640, "Every enable also needs DRIVE: at LISTEN nothing is on, whatever the firmware does.", size=12,
           color=MUTED)
    f.text(24, 676, "The last two rows' lines are pulled by open-collector 7406s, gated by DRIVE, not by GAL DBDRV; they "
                    "are drawn here because the switch rules them too.", size=12)
    f.text(24, 696, "LR: the wiring stops it only when the CPU card is in. With the MMU/data card alone in, the firmware "
                    "refuses GLR while the J3 lines it drives tell that card to drive R.", size=12)
    f.legend(24, 724, [("wire", CTRL, "control lines"), ("front", "front edge"), ("control", "control logic"),
                       ("drive", "drive registers and their enables")], size=12)
    f.save(out("guard.svg"))


# ---------------------------------------------------------------------------------------------------------------
def block_diagram():
    f = Figure(1320, 950, "Block diagram of the P32W debug card: the bus at the bottom, the 22 slices above it, the "
                          "trigger and control in the middle, the host link and front edge at the top")
    f.title_block("The debug card: block diagram",
                  "Drawn as the card stands: the bus connectors at the bottom, the front edge with the Pico, the "
                  "switch and the lamps at the top.")
    AY, DY, KY, LY = 770, 790, 810, 830
    f.rect(24, 76, 1272, 34, stroke=INK, fill="#f6f8fa", sw=1.5, rx=4)
    f.text(660, 99, "the front edge: the DRIVE, LISTEN and POWER lamps, two hex digits, the Pico's USB socket, the "
                    "MODE switch", size=13, anchor="middle", weight="bold")
    # the front and the host link
    f.chip(40, 140, 260, 80, "front", "its parts", "S1, D2-D4, U143-U144", "switch, lamps, status digits",
           size=13)
    f.chip(340, 140, 280, 80, "host", "the host link", "A1 Pico 2, U1 74LVC245", "USB to a Mac; 3.3 V to 5 V",
           size=13)
    f.wire([(480, 138), (480, 112)], AREA["host"][0], 3, arrow="both")
    f.text(488, 128, "USB", size=11, color=AREA["host"][0], weight="bold")
    f.wire([(170, 138), (170, 112)], AREA["front"][0], 2, arrow="both")
    # the local bus
    XB = 260
    LB = AREA["host"][0]
    f.wire([(40, XB + 8), (1280, XB + 8)], LB, 6, arrow=None)
    f.text(1280, XB - 8, "the card's local bus: XD0-7 (data), XA0-6 (register number), -XWR, -XRD", size=12,
           anchor="end", color=LB, weight="bold")
    f.wire([(480, 222), (480, XB + 2)], LB, 3, arrow="both")
    f.wire([(250, XB + 2), (250, 224)], LB, 2, arrow="end")
    f.text(258, 244, "the status digits", size=11, color=LB, weight="bold")
    # control and trigger
    f.chip(40, 310, 420, 130, "control", "control logic", "GALs DBADR, DBCAP, DBSEQ, DBCLK, DBDRV;",
           "the registers, counters, the 24 MHz oscillator", size=13)
    f.wire([(250, XB + 14), (250, 308)], LB, 2.5, arrow="both")
    f.chip(500, 310, 300, 130, "trigger", "the trigger", "GAL DBTRIG; 2 x CY7C199,",
           "8 x 74HCT157, 2 x 74HCT08", size=13)
    f.wire([(650, XB + 14), (650, 308)], LB, 2.5, arrow="end")
    f.text(658, 296, "set up from the host", size=11, color=LB, weight="bold")
    # the slices
    f.chip(840, 300, 440, 200, "capture", "the 22 slices", "each: a 74ACT574 sample register, a CY7C199 RAM,",
           "a 74HCT541 to the local bus", size=13)
    f.area(870, 440, 380, 44, "drive", rx=5)
    f.text(1060, 467, "slices 0-18: a 74HCT574 drive register each", size=12, anchor="middle")
    f.wire([(1060, XB + 14), (1060, 298)], LB, 3, arrow="both")
    f.text(1068, 290, "read a sample; load a drive register", size=11, color=LB, weight="bold")
    # the control's outputs
    f.wire([(462, 360), (498, 360)], CTRL, 2)
    f.text(466, 352, "SETUP", size=10, color=CTRL, weight="bold")
    f.wire([(802, 400), (838, 400)], CTRL, 2)
    f.text(806, 392, "TRIG", size=11, color=CTRL, weight="bold")
    f.wire([(250, 442), (250, 540), (838, 540), (838, 480)], CTRL, 2.5, arrow=None)
    f.wire([(838, 480), (868, 480)], CTRL, 2.5)
    f.text(572, 557, "sample clock, write, capture address; the drive enables", size=11, color=CTRL, weight="bold")
    # open-drain drivers
    f.chip(580, 570, 240, 80, "drive", "U139, U141, U142: 7406", "-ACK, -WAIT, -LOCK,", "-IRQ0-7, -BREQ0, PWROK",
           size=13)
    f.wire([(330, 442), (330, 610), (578, 610)], CTRL, 2.5)
    # wires to the bus
    f.wire([(120, 442), (120, 748)], CTRL, 2.5, arrow="both")
    f.lines(128, 600, ["out: CLK, -CLK (alone),", "XCLK, -XCLKEN;", "in: CLK, -CLK, -BGNT0"], size=11, color=CTRL, weight="bold")
    f.wire([(540, AY), (540, 444)], ADDR, 2.5, arrow="end")
    f.text(532, 470, "A2-A31", size=11, color=ADDR, weight="bold", anchor="end")
    f.wire([(560, 748), (560, 444)], CTRL, 2.5, arrow="end")
    f.text(568, 500, "-MRD, -MWR, -IACK", size=11, color=CTRL, weight="bold")
    f.wire([(700, 652), (700, 748)], CTRL, 2.5, arrow="end")
    f.wire([(900, 502), (900, 748)], ADDR, 3, arrow="both")
    f.wire([(960, 502), (960, 748)], DATA, 3, arrow="both")
    f.wire([(1020, 502), (1020, 748)], CTRL, 3, arrow="both")
    f.wire([(1150, 502), (1150, 748)], LINK, 3, arrow="both")
    f.lines(1158, 580, ["every line in,", "slices 0-18's", "groups out"], size=11, weight="bold")
    # the bus
    f.rect(24, 750, 1272, 92, stroke=INK, fill="#f6f8fa", sw=1.5, rx=4)
    for y, c, label in ((AY, ADDR, "the address, BE0-BE3"), (DY, DATA, "the data D0-D31"),
                        (KY, CTRL, "the strobes, -ACK, -WAIT, CLK, -RES, -IRQ0-7, every -BREQ and -BGNT, -FAST"),
                        (LY, LINK, "J3, the local link: LR0-31, the CPU card's control lines, FAULT, STALL, "
                                   "-CPUIN, -MMUIN")):
        f.path("M%g,%g L%g,%g" % (34, y, 1286, y), c, 2.5)
        f.text(1200, y - 4, label, size=11, color=c, weight="bold", anchor="end")
    f.text(660, 864, "J1, J2, J3: 167 lines sampled (all but XCLK and -XCLKEN, the card's own outputs)", size=14,
           anchor="middle", weight="bold")
    f.legend(24, 890, [("wire", ADDR, "address"), ("wire", DATA, "data"), ("wire", CTRL, "control lines"),
                       ("wire", LINK, "local link"), ("wire", AREA["host"][0], "the card's own local bus")], size=12)
    f.legend(24, 924, [("capture", "capture"), ("drive", "drive"), ("trigger", "trigger"),
                        ("control", "control logic"), ("host", "host link"), ("front", "front edge")], size=12)
    f.save(out("block-diagram.svg"))


# ---------------------------------------------------------------------------------------------------------------
SLICES = [  # (lines, group)
    ("D0-7", "D"), ("D8-15", "D"), ("D16-23", "D"), ("D24-31", "D"),
    ("A2-9", "BUS"), ("A10-17", "BUS"), ("A18-25", "BUS"), ("A26-31, BE0-1", "BUS"),
    ("BE2-3, -MRD, -MWR, -IACK", "BUS"),
    ("-RES, -BREQ3-9", "SYS"), ("-BREQ10, CLK, -CLK, -FAST", "SYS"), ("-BGNT3-10", "GNT"),
    ("LR0-7", "LR"), ("LR8-15", "LR"), ("LR16-23", "LR"), ("LR24-31", "LR"),
    ("RSRC0-3, RDST0-2, MEM0", "J3"), ("MEM1-2, SIZE0-1, SIGNED, SUPER, TLBW, CRSEL0", "J3"),
    ("CRSEL1-2, -WSTB, LOCKREQ, PCINC, MARPC, MARINC, CCLK", "J3"),
    ("PWROK, -LOCK, -IRQ0-5", None), ("-IRQ6-7, -BREQ0, -BGNT0, -ACK, -WAIT, FAULT, FC0", None),
    ("FC1-3, STALL, -CPUIN, -MMUIN", None)]


def slices():
    f = Figure(1280, 1040, "One slice of the debug card in detail, then all 22 slices with the lines each carries")
    f.title_block("The slices: 167 lines in 22 slices of up to eight",
                  "Above: one slice, the same little circuit 22 times. Below: what each slice carries, and which "
                  "group its drive register belongs to.")
    # one slice
    f.text(24, 100, "One slice (slice 0 drawn: D0-D7)", size=15, weight="bold")
    f.wire([(40, 200), (140, 200)], DATA, 3, arrow="end")
    f.text(40, 190, "8 lines", size=12, color=DATA, weight="bold")
    f.chip(142, 150, 200, 100, "capture", "U18 74ACT574", "the sample register", "takes the lines at each sample",
           size=13)
    f.wire([(344, 200), (440, 200)], DATA, 3, arrow="both")
    f.text(350, 190, "the slice's bus", size=11, color=DATA, weight="bold")
    f.chip(442, 150, 220, 100, "capture", "U19 CY7C199", "the capture RAM", "32K x 8: one sample an address",
           size=13)
    f.wire([(552, 252), (552, 300)], ADDR, 2.5, arrow="end")
    f.text(560, 290, "CA14-0, the capture address (shared)", size=11, color=ADDR, weight="bold")
    f.chip(700, 150, 220, 100, "capture", "U20 74HCT541", "onto the local bus", "for the Pico to read", size=13)
    f.wire([(664, 200), (698, 200)], DATA, 3)
    f.wire([(922, 200), (980, 200)], DATA, 3)
    f.text(986, 205, "XD0-7", size=12, color=DATA, weight="bold")
    f.area(142, 320, 520, 80, "drive", rx=6)
    f.text(160, 348, "U21 74HCT574: the drive register (slices 0-18 only)", size=13, weight="bold")
    f.text(160, 372, "loaded from XD0-7; drives the same 8 lines while its group is enabled", size=12)
    f.wire([(980, 222), (980, 360), (664, 360)], DATA, 2.5, arrow="end")
    f.wire([(140, 360), (90, 360), (90, 204)], DATA, 2.5, arrow="end")
    f.text(24, 440, "The RAM is on the slice's bus beside the sample register: while a capture runs the register drives the bus and "
                    "the RAM stores it; afterwards the RAM drives it, so the Pico reads the stored samples.", size=12)
    # the strip
    f.text(24, 500, "All 22 slices", size=15, weight="bold")
    bw, bh, gx = 50, 380, 4
    for i, (lines, grp) in enumerate(SLICES):
        x = 24 + i * (bw + gx)
        f.area(x, 520, bw, bh, "capture", rx=4)
        f.text(x + bw / 2, 540, str(i), size=14, anchor="middle", weight="bold")
        if len(lines) > 26:
            cut = lines.rfind(", ", 0, len(lines) // 2 + 6)
            parts = [lines[:cut + 1], lines[cut + 2:]]
        else:
            parts = [lines]
        for k, part in enumerate(parts):
            xo = x + bw / 2 + 4 - (k - (len(parts) - 1) / 2) * 15
            f.text(xo, 556, part, size=11, rotate=90)
        if grp:
            f.area(x + 3, 520 + bh - 36, bw - 6, 30, "drive", rx=3)
            f.text(x + bw / 2, 520 + bh - 16, grp, size=11, anchor="middle", weight="bold")
        else:
            f.text(x + bw / 2, 520 + bh - 16, "-", size=12, anchor="middle", color=MUTED)
    for x0, x1, lab in ((0, 8, "the bus cycle: D, BUS"), (9, 11, "the system lines"), (12, 18, "the local link"),
                        (19, 21, "no drive register")):
        xa, xb = 24 + x0 * (bw + gx), 24 + x1 * (bw + gx) + bw
        f.path("M%g,%g L%g,%g" % (xa, 916, xb, 916), INK, 1.5)
        f.text((xa + xb) / 2, 936, lab, size=12, anchor="middle", weight="bold")
    f.text(24, 972, "Slices 19 to 21 have no drive register: the lines in them that the card can pull have open-collector "
                    "7406s of their own, and CLK and -CLK come from GAL DBCLK.", size=12)
    f.legend(24, 1010, [("wire", DATA, "data"), ("wire", ADDR, "address"), ("capture", "capture: sample register, RAM, buffer"),
                       ("drive", "drive register and its group")], size=12)
    f.save(out("slices.svg"))


# ---------------------------------------------------------------------------------------------------------------
def ring():
    """The circular capture buffer: written round and round until the trigger, then n more samples."""
    f = Figure(1120, 690, "The capture buffer as a ring of 32,768 sample addresses, with the trigger and the samples "
                          "kept before and after it")
    f.title_block("The capture: a ring of 32,768 samples",
                  "The write position goes round, overwriting the oldest sample, until the trigger; then n more "
                  "samples, and it stops.")
    cx, cy, r0, r1 = 360, 340, 150, 210
    def pt(a, r): return cx + r * math.sin(math.radians(a)), cy - r * math.cos(math.radians(a))
    def seg(a0, a1, kind, dash=None):
        large = 1 if (a1 - a0) % 360 > 180 else 0
        (x0, y0), (x1, y1), (x2, y2), (x3, y3) = pt(a0, r1), pt(a1, r1), pt(a1, r0), pt(a0, r0)
        s, fl = AREA[kind]
        f.path("M%g,%g A%g,%g 0 %d 1 %g,%g L%g,%g A%g,%g 0 %d 0 %g,%g Z" % (x0, y0, r1, r1, large, x1, y1, x2, y2,
                                                                          r0, r0, large, x3, y3), s, 2, fill=fl,
               dash=dash)
    # trigger at 200 degrees, stop at 260: before it, everything back round to just after the stop
    trig, stop = 200, 260
    seg(stop + 2, 360 + trig - 1, "capture")
    seg(trig + 1, stop, "trigger")
    for a, lab, anchor in ((trig, "the trigger's sample", "end"), (stop, "the stop: CA", "end")):
        (xa, ya), (xb, yb) = pt(a, r0 - 10), pt(a, r1 + 30)
        f.wire([(xa, ya), (xb, yb)], CTRL, 2.5, arrow=None)
        f.text(xb - 6, yb + (16 if a == trig else -4), lab, size=13, color=CTRL, weight="bold", anchor=anchor)
    # direction
    (xa, ya), (xb, yb) = pt(20, r1 + 18), pt(60, r1 + 18)
    f.path("M%g,%g A%g,%g 0 0 1 %g,%g" % (xa, ya, r1 + 18, r1 + 18, xb, yb), INK, 2, arrow="end")
    f.text(cx, cy - 80, "the write position goes round", size=12, anchor="middle")
    f.text(cx, cy - 62, "clockwise, as the arrow shows", size=12, anchor="middle")
    f.text(cx, cy - 6, "32,768 addresses", size=14, anchor="middle", weight="bold")
    f.text(cx, cy + 16, "(CA14-0)", size=12, anchor="middle", color=MUTED, mono=True)
    # the text on the right
    f.lines(660, 140, [("1. ARM.", {"weight": "bold"}),
                       "   Every sample edge the sample registers take all 167 lines,",
                       "   and the RAMs write them at CA, which steps by one.",
                       "   At 32,768 it goes back to 0: the oldest is overwritten,",
                       "   and bit 7 of register 42 says the ring has wrapped.",
                       "",
                       ("2. The trigger.", {"weight": "bold"}),
                       "   A bus cycle at an address a pattern matches.",
                       "   From that edge the post-trigger counter counts.",
                       "",
                       ("3. n samples later: DONE.", {"weight": "bold"}),
                       "   The capture stops; CA points one past the last",
                       "   sample written. The trigger's sample is at CA - n - 1.",
                       "",
                       ("4. Reading back.", {"weight": "bold"}),
                       "   Oldest first: from CA round to CA - 1 if the ring wrapped; from 0 if not."], size=13)
    f.text(24, 636, "Sampled on CLK, one sample a microcycle: 32,768 samples are about 11 ms at 3 MHz. Sampled at 12 MHz, "
                    "four a microcycle: about 2.7 ms.", size=13)
    f.legend(24, 666, [("capture", "samples kept from before the trigger"),
                       ("trigger", "the n samples after it"), ("wire", CTRL, "a marked moment")], size=12)
    f.save(out("ring.svg"))


# ---------------------------------------------------------------------------------------------------------------
def trigger():
    f = Figure(1280, 640, "The trigger: the address split in two halves, each looking up a small RAM; a pattern "
                          "matches when both halves' bits are 1")
    f.title_block("The trigger is a lookup, not a comparator",
                  "Eight patterns at once, each any set of low halves with any set of high halves: one word, a mask, "
                  "or a range.")
    f.rect(40, 100, 560, 46, stroke=ADDR, fill="#eff6ff", rx=4, sw=2)
    f.text(180, 129, "A31 ... A17", size=14, anchor="middle", color=ADDR, weight="bold", mono=True)
    f.text(460, 129, "A16 ... A2", size=14, anchor="middle", color=ADDR, weight="bold", mono=True)
    f.path("M320,100 L320,146", ADDR, 2)
    f.text(620, 129, "the address of the bus cycle", size=13, color=ADDR)
    for x, name, half, ex in ((100, "RAM B (U131)", "A31-A17", "B's bit 0 is 1 at 000C"),
                              (380, "RAM A (U129)", "A16-A2", "A's bit 0 is 1 at 0000")):
        f.wire([(x + 80, 148), (x + 80, 218)], ADDR, 3)
        f.text(x + 88, 190, "15 bits", size=11, color=ADDR, weight="bold")
        f.chip(x, 220, 200, 100, "trigger", name, "CY7C199, 32K x 8", "bit i: pattern i", size=13)
        f.text(x + 108, 346, ex, size=12, color=MUTED)
        f.wire([(x + 100, 322), (x + 100, 398)], DATA, 3)
        f.text(x + 108, 380, "8 bits", size=11, color=DATA, weight="bold")
    f.chip(100, 400, 480, 70, "trigger", "U133, U134: 2 x 74HCT08", None, "bit i of A AND bit i of B: M0-M7", size=13)
    f.wire([(582, 435), (698, 435)], DATA, 3)
    f.text(600, 426, "M0-M7", size=12, color=DATA, weight="bold")
    f.chip(700, 380, 240, 120, "trigger", "U120 GAL DBTRIG", "TRIG =", "TNOW, or a bus cycle that any M matches",
           size=13)
    for i, (lab, y) in enumerate((("-MRD, -MWR, -IACK: a bus cycle", 210), ("TNOW: trigger now (host)", 250),
                                  ("SETUP: no trigger while set up", 290))):
        f.wire([(980, y), (900, y), (900, 378)] if i == 0 else [(980, y), (900 - i * 60, y), (900 - i * 60, 378)],
               CTRL, 2)
        f.text(990, y + 5, lab, size=12, color=CTRL, weight="bold")
    f.wire([(942, 440), (1040, 440)], CTRL, 3)
    f.text(1048, 445, "TRIG, to GAL DBCAP", size=13, color=CTRL, weight="bold")
    f.lines(24, 530, ["Setting up (SETUP = 1): eight 74HCT157s switch the RAMs' address inputs from the bus to the "
                      "host's setup address TS, and the host writes each RAM's byte at",
                      "every address. The example: pattern 0 on the word 0x0018_0000, whose A16-A2 are 0000 and whose "
                      "A31-A17 are 000C. A's bit 0 is 1 only at 0000, B's only at 000C.",
                      "A range within one half is a run of 1s in one RAM; a mask is a 1 at every value of the "
                      "don't-care bits. Reads and writes trigger alike."], size=13)
    f.legend(24, 620, [("wire", ADDR, "address"), ("wire", DATA, "data (the RAMs' bits)"), ("wire", CTRL, "control lines"),
                       ("trigger", "trigger")], size=12)
    f.save(out("trigger.svg"))


# ---------------------------------------------------------------------------------------------------------------
def dma_timing():
    f = Figure(1240, 820, "One bus cycle run by the debug card by DMA beside a running CPU: five clock edges")
    f.title_block("Writing one word by DMA: five CLK edges",
                  "The CPU, MMU/data and memory cards in, the switch at DRIVE, nobody else asking for the bus. The "
                  "numbered edges are the ones the text walks through.")
    t = Timing(f, 24, 140, 160, row_h=56, name_w=190)
    t.steps(6, ["", "", "", "", "", ""], 130, 690)
    for k in range(6):
        f.text(t.X(k), 122, "edge %d" % k if k else "", size=12, anchor="middle", weight="bold")
    clk = [(-0.4, 0, 0)] + [(k + h * 0.5, k + h * 0.5 + 0.5, 1 - h) for k in range(6) for h in (0, 1)]
    t.signal("CLK", clk[:-1] + [(5.5, 6.1, 0)], CTRL)
    t.signal("GO (status bit 2)", [(-0.4, 0.4, 0), (0.4, 4.05, 1), (4.05, 6.1, 0)], CTRL,
             note=("the host writes GO", 0.45))
    t.signal("-BREQ0", [(-0.4, 1.05, 1), (1.05, 4.05, 0), (4.05, 6.1, 1)], CTRL, note=("the card asks", 1.1))
    t.signal("-BGNT0", [(-0.4, 2.05, 1), (2.05, 5.05, 0), (5.05, 6.1, 1)], CTRL, note=("the arbiter grants", 2.1))
    t.signal("A, BE, -MWR", [(-0.4, 2.05, "bus"), (2.05, 3.05, "z"), (3.05, 3.2, "x"), (3.2, 4.05, "bus"),
                             (4.05, 5.05, "z"), (5.05, 5.2, "x"), (5.2, 6.1, "bus")], ADDR,
             note=("the MMU/data card's; off while granted; the debug card's from edge 3 to edge 4", 0.05))
    t.signal("D0-D31", [(-0.4, 3.05, "z"), (3.05, 3.2, "x"), (3.2, 4.05, "bus"), (4.05, 6.1, "z")], DATA,
             note=("the word, from the card", 3.25))
    t.signal("-ACK", [(-0.4, 3.3, 1), (3.3, 4.08, 0), (4.08, 6.1, 1)], CTRL, note=("the memory card", 3.35))
    t.signal("SNAP", [(-0.4, 4.05, 0), (4.05, 5.05, 1), (5.05, 6.1, 0)], CTRL,
             note=("the sample registers took the lines at edge 4", 4.1))
    for k in range(7):
        x = t.X(k)
        f.path("M%g,%g L%g,%g" % (x, 688, x, 696), INK, 1.5)
        f.text(x, 712, ["0 ns", "333", "667", "1000", "1333", "1667", "2000"][k], size=12, anchor="middle")
    f.text(24, 712, "time from the first CLK rise", size=12, color=MUTED)
    f.text(24, 748, "From GO to done, three or four clocks: about 1 to 1.3 us at 3 MHz. The CPU waits only if it wants "
                    "the bus while -BGNT0 is low (edges 2 to 5).", size=13)
    t.key(24, 788)
    f.save(out("dma-timing.svg"))


# ---------------------------------------------------------------------------------------------------------------
def xclk():
    f = Figure(1240, 520, "Stepping the CPU card on the debug card's XCLK: one pulse per STEP, one of the CPU's eight "
                          "phases per pulse")
    f.title_block("Stepping the machine a phase at a time",
                  "XCLKEN set (with the machine held in reset while it changes): the CPU card takes XCLK as its "
                  "oscillator. Each STEP is one pulse.")
    t = Timing(f, 24, 150, 120, row_h=70, name_w=200)
    t.steps(8, ["STEP %d" % (k + 1) for k in range(8)], 140, 400)
    t.signal("XCLK", sum([[(k, k + 0.15, 0), (k + 0.15, k + 0.4, 1), (k + 0.4, k + 1, 0)] for k in range(8)], []),
             CTRL, note=("one oscillator period high", 0.45))
    t.signal("the CPU card's phase", [(0, 0.15, "bus")] + [(k + 0.15, k + 1.15, "bus") for k in range(7)] +
             [(7.15, 8, "bus")], INK)
    f.text(t.X(0.075), 150 + 70 + 38, "0", size=11, anchor="middle", weight="bold")
    for k in range(8):
        f.text(t.X(k + (0.65 if k < 7 else 0.575)), 150 + 70 + 38, str((k + 1) % 8), size=14, anchor="middle",
               weight="bold")
    t.signal("CLK", [(0, 0.15, 1), (0.15, 3.15, 1), (3.15, 7.15, 0), (7.15, 8, 1)], CTRL,
             note=("high in phases 0-3, low in 4-7", 0.2))
    f.text(24, 432, "Eight STEPs are one microcycle, one bus clock; nothing moves between them. With CLKRUN as well "
                    "XCLK runs at 12 MHz, and the machine at 1.5 MHz.", size=13)
    f.text(24, 456, "The time between STEPs is the host's: milliseconds or hours. Each pulse's rising edge moves the phase "
                    "on by one.", size=13)
    t.key(24, 496)
    f.save(out("xclk.svg"))


# ---------------------------------------------------------------------------------------------------------------
def regmap():
    """The card's local bus: what the Pico reads and writes at each register number."""
    f = Figure(1240, 760, "The debug card's registers on its own local bus, numbers 00 to 4E, as the Pico writes and "
                          "reads them")
    f.title_block("The card's registers, on its local bus",
                  "Seen only by the Pico, never by the P32W: register numbers XA0-6, in hex. A write and a read at "
                  "the same number are often different registers.")
    hx, wx, rx = 40, 140, 690
    f.text(hx, 110, "XA", size=13, weight="bold", mono=True)
    f.text(wx, 110, "a write", size=13, weight="bold")
    f.text(rx, 110, "a read", size=13, weight="bold")
    rows = [("00-12", ("slice 0-18's drive register", "drive"), ("slice 0-18's sample (register or RAM)", "capture")),
            ("13-15", ("nothing", None), ("slice 19-21's sample", "capture")),
            ("40", ("CTRL0: ALONE, the group bits, ODACK, ODWAIT", "control"), ("status: DRIVE, -BGNT0, GO, ...",
                                                                                  "control")),
            ("41", ("CTRL1: ODLOCK, CLKRUN, SCLKSEL, SETUP, TNOW, LIVE, DMAWR, XCLKEN", "control"),
             ("the capture address CA, bits 7-0", "control")),
            ("42, 43", ("the post-trigger count, bits 7-0, 15-8", "control"),
             ("42: CA bits 14-8; bit 7: wrapped", "control")),
            ("44", ("GO: one DMA cycle", "control"), ("-", None)),
            ("45", ("ARM: a capture", "control"), ("-", None)),
            ("46", ("STEP: one CLK period alone, or one XCLK pulse", "control"), ("-", None)),
            ("47", ("CSTEP: CA + 1", "control"), ("-", None)),
            ("48, 49", ("the trigger setup address TS (49 bit 7: MRES)", "trigger"), ("as 40, 41", None)),
            ("4A, 4B", ("trigger RAM A, B at TS", "trigger"), ("4A as 42", None)),
            ("4C", ("CAPCLR: CA = 0", "control"), ("-", None)),
            ("4D", ("the status display: two hex digits", "front"), ("-", None)),
            ("4E", ("the interrupt lines: bit n pulls -IRQn low", "drive"), ("-", None))]
    y = 124
    for xa, (w, wk), (r, rk) in rows:
        h = 38
        f.text(hx, y + 25, xa, size=13, mono=True, weight="bold")
        for x, text, k in ((wx, w, wk), (rx, r, rk)):
            if k:
                f.area(x, y, 520, h - 4, k, rx=4)
            else:
                f.rect(x, y, 520, h - 4, stroke=RULE, fill="#ffffff", rx=4, dash="4 3")
            f.text(x + 12, y + 22, text, size=12, color=INK if k else MUTED)
        y += h
    f.text(24, y + 24, "GO, ARM, STEP, CSTEP and CAPCLR act by the write itself; their data is not used. Numbers 16 to "
                       "3F answer nothing. The control registers cannot be read back: the firmware keeps copies.",
           size=12)
    f.legend(24, y + 56, [("capture", "a slice's sample"), ("drive", "drive"), ("control", "control logic"),
                          ("trigger", "trigger"), ("front", "front edge")], size=12)
    f.save(out("regmap.svg"))


# ---------------------------------------------------------------------------------------------------------------
def pad_boxes():
    """Each footprint's extent on the board, from its pads: ref -> (x0, y0, x1, y1) in board mm."""
    src = open(PCB).read()
    res = {}
    for blk in src.split("\n\t(footprint ")[1:]:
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


def front_edge():
    """The front edge as it stands, to scale from the board: the lamps, the digits, the Pico, the switch."""
    b = pad_boxes()
    S, X0, EDGE, BX = 8.0, 40, 150, 340.0  # px per mm; board y -> x; the edge (board x = 340) at y = EDGE
    BOT = EDGE + (BX - b["A1"][0]) * S     # the Pico's far end
    f = Figure(1240, BOT + 90, "The debug card's front edge as it stands, to scale from the board: three lamps, two hex "
                          "digits, the Pico with its USB socket, and the MODE switch")
    f.title_block("The front edge, as the card stands",
                  "To scale from the board file (the left-hand 130 mm of the edge). The labels in capitals are printed on the board.")
    X = lambda by: X0 + by * S
    Y = lambda bx: EDGE + (BX - bx) * S
    f.path("M%g,%g L%g,%g" % (X0 - 10, EDGE, X(130), EDGE), INK, 3)
    f.text(X(130), EDGE - 10, "the front edge", size=12, anchor="end", color=MUTED)
    parts = [("D2", "DRIVE", "#dc2626"), ("D3", "LISTEN", "#16a34a"), ("D4", "POWER", "#16a34a")]
    for ref, lab, col in parts:
        x0, y0, x1, y1 = b[ref]
        cx = X((y0 + y1) / 2)
        f.circle(cx, Y(329.7), 12, stroke=INK, fill=col)
        f.text(cx, Y(329.7) + 36, lab, size=12, anchor="middle", weight="bold")
        f.text(cx, Y(329.7) + 54, ref, size=11, anchor="middle", color=MUTED, mono=True)
    for ref, dig in (("U143", "high"), ("U144", "low")):
        x0, y0, x1, y1 = b[ref]
        f.rect(X(y0), Y(x1), (y1 - y0) * S, (x1 - x0) * S, stroke=INK, fill="#3f1d1d", rx=3)
        f.text(X((y0 + y1) / 2), Y((x0 + x1) / 2) + 14, "8", size=40, anchor="middle", color="#ef4444", mono=True)
        f.text(X((y0 + y1) / 2), Y(x0) + 18, ref, size=11, anchor="middle", color=MUTED, mono=True)
        f.text(X((y0 + y1) / 2), Y(x0) + 34, "the %s digit" % dig, size=11, anchor="middle", color=MUTED)
    x0, y0, x1, y1 = b["A1"]
    f.area(X(y0), Y(x1), (y1 - y0) * S, (x1 - x0) * S, "host", rx=4)
    f.text(X((y0 + y1) / 2), Y((x0 + x1) / 2), "A1: the Pico 2", size=13, anchor="middle", weight="bold")
    f.rect(X((y0 + y1) / 2) - 32, EDGE - 18, 64, 26, stroke=INK, fill="#9ca3af", rx=3)
    f.text(X((y0 + y1) / 2), EDGE - 26, "USB, facing out", size=12, anchor="middle", weight="bold")
    x0, y0, x1, y1 = b["S1"]
    f.rect(X(y0), Y(x1), (y1 - y0) * S, (x1 - x0) * S, stroke=INK, fill="#e5e7eb", rx=3)
    f.rect(X(108.3) - 12, EDGE - 32, 24, 34, stroke=INK, fill=INK, rx=3)
    f.text(X(100.64), EDGE - 40, "DRIVE", size=12, anchor="middle", weight="bold")
    f.text(X(116.03), EDGE - 40, "LISTEN", size=12, anchor="middle", weight="bold")
    f.text(X(108.3), Y(x0) + 22, "S1: MODE", size=12, anchor="middle", weight="bold")
    f.text(X(108.3), Y(x0) + 40, "the lever stands about 4 mm past the edge", size=11, anchor="middle", color=MUTED)
    # scale
    f.path("M%g,%g L%g,%g" % (X(0), BOT - 20, X(10), BOT - 20), INK, 2)
    f.text(X(5), BOT, "10 mm", size=11, anchor="middle")
    f.text(24, BOT + 50, "The DRIVE lamp is red, LISTEN and POWER green. Which end of S1's travel is LISTEN is to be "
                       "checked on the part with a meter.", size=12)
    f.save(out("front-edge.svg"))


# ---------------------------------------------------------------------------------------------------------------
U = lambda a, b: ["U%d" % i for i in range(a, b + 1)]
_SL = [(18 + 4 * k, 19 + 4 * k, 20 + 4 * k, 21 + 4 * k) for k in range(19)] + [(94, 95, 96, None), (97, 98, 99, None),
                                                                              (100, 101, 102, None)]
GROUPS = {
    "capture": ["U%d" % u for s in _SL for u in s[:3]],
    "drive": ["U%d" % s[3] for s in _SL if s[3]] + ["U139", "U140", "U141", "U142"],
    "trigger": ["U120"] + U(121, 134),
    "control": U(2, 17) + U(103, 119) + U(135, 138),
    "host": ["A1", "U1", "D1"],
    "front": ["S1", "D2", "D3", "D4", "U143", "U144"],
}
TAG = {"U2": "DBADR", "U19": "capture RAM", "U21": "drive register", "U103": "DBCAP", "U120": "DBTRIG",
       "U135": "DBSEQ", "U136": "DBDRV", "U137": "DBCLK", "U129": "trigger RAMs", "A1": "Pico", "S1": "MODE",
       "U143": "status digits", "U104": "24 MHz"}


def tinted_render():
    """The KiCad render turned to stand connector down, each part tinted in its area's colour."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(RENDER).convert("RGBA")
    W, H = im.size
    # board mm -> pixels of the render as drawn (bus at the left): the same scale as the other cards' renders,
    # 6.389 px/mm from (77, 28). Then a quarter turn counter-clockwise: drawn (x, y) -> (y, W - x).
    def P(bx, by):
        x, y = OX + 6.389 * bx, 28 + 6.389 * by
        return y, W - 1 - x
    OX = 77 + (W - 2278)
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
    for ref, text in (("J1", "J1"), ("J2", "J2"), ("J3", "J3: the local link")):
        x0, y0, x1, y1 = boxes[ref]
        (ax, ay), (bx, by) = P(x0, y0), P(x1, y1)
        tags.append(((ax + bx) / 2, min(ay, by), text, "#1f2328"))
    im = Image.alpha_composite(im, over)
    d = ImageDraw.Draw(im)
    for cx, ty, text, line in tags:
        w = d.textlength(text, font=font)
        cx = min(max(cx, w / 2 + 10), im.width - w / 2 - 10)
        ty = max(ty, 44)
        box = [cx - w / 2 - 7, ty - 40, cx + w / 2 + 7, ty - 4]
        d.rounded_rectangle(box, 5, fill=(255, 255, 255, 240), outline=hexrgb(line) + (255,), width=4)
        d.text((cx - w / 2, ty - 38), text, font=font, fill=(31, 35, 40, 255))
    legend = [("capture", "capture: the slices"), ("drive", "drive registers"), ("trigger", "trigger"),
              ("control", "control logic"), ("host", "host link"), ("front", "front edge")]
    lf = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 40)
    cols, lh = 3, 66
    rows = (len(legend) + cols - 1) // cols
    top = 90
    full = Image.new("RGBA", (im.width + 40, im.height + top + 40 + lh * rows), (255, 255, 255, 255))
    full.paste(im, (20, top))
    d = ImageDraw.Draw(full)
    d.text((24, 22), "The card standing in the machine, its connectors along the bottom, its labels upright.",
           font=lf, fill=(87, 96, 106, 255))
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
    guard()
    block_diagram()
    slices()
    ring()
    trigger()
    dma_timing()
    xclk()
    regmap()
    front_edge()
    tinted_render()
