"""The figures of docs/mem-card-how-it-works.md: the P32W memory card drawn for a hobbyist or a builder who has never
seen the P32W.

    python3 tools/figures/mem_figures.py          writes docs/images/mem-card-*.svg and the tinted render

Every fact drawn here is from docs/mem-card-theory.md, docs/mem-card.md, docs/bus.md, the netlist
generators/card_mem.py (the three GALs' equations) and the board hardware/mem-card/kicad/mem-card.kicad_pcb (the
part positions are read from it).
"""
import math, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cardfig import Figure, name_areas, Timing, AREA, RENDER, RENDER as RENDER_LINE, ADDR, DATA, CTRL, INK, MUTED, RULE, PAPER  # noqa: E402
from p32machine import in_the_machine  # noqa: E402

# the memory card's areas and their colours (the key of the page's table in section 3)
name_areas(ram="teal", rom="yellow", decode="violet", strobes="pink", buffers="grey", jumpers="orange",
           power="brown", mark="teal")

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(REPO, "docs", "images")
PCB = os.path.join(REPO, "hardware", "mem-card", "kicad", "mem-card.kicad_pcb")
RENDER_PNG = os.path.join(REPO, "hardware", "mem-card", "kicad", "mem-card-render-top.png")
LIGHTBLUE = "#dbeafe"


def out(name): return os.path.join(OUT, "mem-card-" + name)


# ---------------------------------------------------------------------------------------------------------------
def machine():
    links = {2: [(ADDR, "out"), (DATA, "both"), (CTRL, "both")],
             1: [(CTRL, "out", "CLK")],
             3: [(ADDR, "in"), (DATA, "both"), (CTRL, "both")],
             4: [(ADDR, "in"), (DATA, "both"), (CTRL, "both")]}
    in_the_machine(out("in-the-machine.svg"), "mem-card", links,
                   "Where the memory card sits in the machine",
                   "Up to four memory cards share the bus. The MMU/data card runs each cycle; a memory card only answers.",
                   notes=["Arrows are drawn only for an ordinary memory cycle: the MMU/data card drives the address and "
                          "the strobes; the memory card answers on -ACK and, for a read, drives the data.",
                          "The disk and debug cards can also run cycles of their own (DMA); the memory card answers "
                          "them exactly as it answers the MMU/data card."])


# ---------------------------------------------------------------------------------------------------------------
def memory_map():
    f = Figure(1120, 740, "The bottom 64 MiB of the P32W's physical addresses: four windows, and window 0's banks")
    f.title_block("Memory: four windows of 16 MiB, each window eight banks of 2 MiB",
                  "Left: the bottom 64 MiB, one window per memory card. Right: window 0 enlarged, for a card with two "
                  "banks fitted.")
    # the four windows
    x, w, top, bot = 150, 190, 150, 640
    k = (bot - top) / 4.0
    for win in range(4):
        y0 = bot - (win + 1) * k
        f.area(x, y0, w, k, "ram", rx=0)
        f.text(x + w / 2, y0 + k / 2 - 4, "window %d" % win, size=16, anchor="middle", weight="bold",
               color=AREA["ram"][0])
        f.text(x + w / 2, y0 + k / 2 + 16, "(one card)", size=12, anchor="middle")
        f.text(x - 12, bot - win * k + 5, "0x%04X_0000" % (win * 0x100), size=13, anchor="end", mono=True)
    f.text(x - 12, top + 5, "0x0400_0000", size=13, anchor="end", mono=True)
    f.rect(x, top - 76, w, 66, stroke=MUTED, fill="#ffffff", rx=0, dash="5 4")
    f.text(x + w / 2, top - 54, "above 64 MiB: not memory", size=12, anchor="middle", color=MUTED, weight="bold")
    f.text(x + w / 2, top - 36, "the I/O, disk and video cards'", size=11, anchor="middle", color=MUTED)
    f.text(x + w / 2, top - 21, "registers are at the very top", size=11, anchor="middle", color=MUTED)
    f.rect(x, top, w, bot - top, stroke=INK, sw=2, rx=0)
    # window 0 enlarged: the zoom lines run in the clear space between the two columns
    bx, bw = 560, 210
    kb = (bot - top) / 8.0
    f.path("M%g,%g L%g,%g M%g,%g L%g,%g" % (x + w, bot - k, bx, top, x + w, bot, bx, bot), MUTED, 1.2, dash="4 4")
    fitted = 2
    lx = bx + bw + 10                       # the addresses, at the right of the banks
    for b in range(8):
        y0 = bot - (b + 1) * kb
        if b < fitted:
            f.area(bx, y0, bw, kb, "ram", rx=0)
        else:
            f.rect(bx, y0, bw, kb, stroke=MUTED, fill="#ffffff", rx=0, dash="5 4")
        f.text(lx, bot - b * kb + 5, "0x00%X0_0000" % (b * 2), size=12, mono=True)
        if b == 0:
            f.area(bx, y0 + kb / 2, bw, kb / 2, "rom", rx=0)
            f.text(bx + bw / 2, y0 + kb * 0.75 + 5, "boot ROM: the first MiB", size=12, anchor="middle",
                   weight="bold", color=AREA["rom"][0])
            f.text(bx + bw / 2, y0 + kb * 0.25 + 5, "bank 0: RAM from here", size=12, anchor="middle",
                   weight="bold", color=AREA["ram"][0])
            f.text(lx, y0 + kb / 2 + 5, "0x0010_0000", size=12, mono=True, weight="bold", color=AREA["rom"][0])
        else:
            lab = "bank %d" % b if b < fitted else "bank %d: not fitted" % b
            f.text(bx + bw / 2, y0 + kb / 2 + 5, lab, size=13, anchor="middle", weight="bold",
                   color=AREA["ram"][0] if b < fitted else MUTED)
    f.text(lx, top + 5, "0x0100_0000", size=12, mono=True)
    f.rect(bx, top, bw, bot - top, stroke=INK, sw=2, rx=0)
    nx = lx + 120
    by0, by1 = bot - fitted * kb + 4, bot - 4
    f.path("M%g,%g L%g,%g L%g,%g L%g,%g" % (nx - 8, by0, nx - 2, by0, nx - 2, by1, nx - 8, by1), INK, 1.5)
    f.lines(nx + 6, (by0 + by1) / 2 - 10, ["fitted: the card answers", "(BANKS = 1: banks 0 and 1)"], size=12)
    by0, by1 = top + 4, bot - fitted * kb - 4
    f.path("M%g,%g L%g,%g L%g,%g L%g,%g" % (nx - 8, by0, nx - 2, by0, nx - 2, by1, nx - 8, by1), MUTED, 1.5)
    f.lines(nx + 6, (by0 + by1) / 2 - 20, ["not fitted: nobody", "answers, and the", "MMU/data card reports",
                                           "a bus error"], size=12, color=MUTED)
    f.lines(bx, bot + 24, ["The ROM is on the card whose ROMEN jumper is open,", "which must be window 0's card."],
            size=12, color=AREA["rom"][0])
    f.legend(24, 718, [("ram", "RAM"), ("rom", "boot ROM"), ("off", "not memory, or not fitted: no answer")], size=13)
    f.text(560, 718, "Each address is where the block above it starts.", size=12, color=MUTED)
    f.save(out("map.svg"))


# ---------------------------------------------------------------------------------------------------------------
def hopwire(f, pts, color, sw, hops=(), arrow=None, r=7):
    """A wire through pts that hops over other wires at the points in hops (each on one of its segments): a small
    half circle, so a crossing can never be taken for a join (a join has a dot)."""
    d = "M%g,%g" % pts[0]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        on = [h for h in hops if (x0 == x1 == h[0] and min(y0, y1) < h[1] < max(y0, y1)) or
              (y0 == y1 == h[1] and min(x0, x1) < h[0] < max(x0, x1))]
        if x0 == x1:
            sgn = 1 if y1 > y0 else -1
            for hx, hy in sorted(on, key=lambda h: sgn * h[1]):
                d += " L%g,%g A%g,%g 0 0 %d %g,%g" % (x0, hy - sgn * r, r, r, 1 if sgn > 0 else 0, x0, hy + sgn * r)
        else:
            sgn = 1 if x1 > x0 else -1
            for hx, hy in sorted(on, key=lambda h: sgn * h[0]):
                d += " L%g,%g A%g,%g 0 0 %d %g,%g" % (hx - sgn * r, y0, r, r, 1 if sgn > 0 else 0, hx + sgn * r, y0)
        d += " L%g,%g" % (x1, y1)
    f.path(d, color, sw, arrow)


def block_diagram(example=False):
    if example:
        f = Figure(1240, 770, "The read of 0x0154_3210 followed through the memory card's block diagram")
        f.title_block("Following a read of 0x0154_3210 through the card",
                      "A card jumpered for window 1 with four banks (BANKS = 3) and ROMEN fitted. The boxes give each "
                      "line's value in this read; the numbers are the steps in the text.")
    else:
        f = Figure(1240, 770, "Block diagram of the P32W memory card: address path, data path and control signals")
        f.title_block("The memory card: block diagram",
                      "The bus connectors are at the left and signals flow to the right. On the card itself the "
                      "connectors are along the bottom edge.")
    f.rect(24, 96, 52, 580, stroke=MUTED, fill="#f3f4f6", rx=4)
    f.text(56, 386, "J1, J2: the bus connectors (J3: power only)", size=14, anchor="middle", weight="bold",
           rotate=-90)

    def jumper_box(x, y, w, h, rows, to):
        f.area(x, y, w, h, "jumpers", rx=4)
        f.lines(x + w / 2, y + 15, rows, size=11, anchor="middle", gap=13, weight="bold", color=AREA["jumpers"][0])
        f.wire([(x + w, to), (x + w + 18, to)], CTRL, 2)

    XR, XX = 450, 500          # the CARDRD branch down to MWE; the XOEN, DIRW run down to the 74HCT245s
    YB = 372                   # BE0-BE3 and CLK from the bus into MWE
    YA = 300                   # A21-A23 from the bus to the 74HCT138
    # ---- MSEL: is it for this card? ----
    f.chip(280, 110, 150, 96, "decode", "U1  GAL MSEL", "ATF22V10C", "is it for this card?")
    f.wire([(76, 128), (280, 128)], ADDR, 3)
    f.text(82, 120, "A24-A31", size=12, color=ADDR, weight="bold")
    f.wire([(76, 192), (280, 192)], CTRL, 2)
    f.text(82, 184, "-MRD, -MWR", size=12, color=CTRL, weight="bold")
    jumper_box(168, 144, 94, 32, ["JP1, JP2: WIN"], 160)

    # ---- MBANK: where, and does it answer? ----
    f.chip(580, 110, 160, 150, "decode", "U2  GAL MBANK", "ATF22V10C", "where, and does", size=14)
    f.text(660, 222, "the card answer?", size=12, anchor="middle", color=MUTED, italic=True)
    f.wire([(430, 135), (580, 135)], CTRL, 2.5)
    f.wire([(430, 165), (580, 165)], CTRL, 2.5)
    f.text(474, 129, "CARDWR", size=11, color=CTRL, weight="bold")
    f.text(474, 159, "CARDRD", size=11, color=CTRL, weight="bold")
    f.dot(XR, 165, CTRL)
    jumper_box(470, 184, 92, 36, ["JP3-JP6:", "BANKS, ROMEN"], 206)
    f.wire([(76, 244), (580, 244)], ADDR, 3)
    f.text(82, 236, "A20-A23", size=12, color=ADDR, weight="bold")

    # ---- -ACK out through the 7406 ----
    f.chip(800, 96, 130, 56, "decode", "U48  7406", None, "open-collector", size=13)
    f.wire([(740, 125), (800, 125)], CTRL, 2.5)
    f.text(748, 119, "ACK", size=11, color=CTRL, weight="bold")
    f.wire([(865, 96), (865, 80), (90, 80), (90, 104), (76, 104)], CTRL, 2.5)
    f.text(300, 74, "-ACK: \"this card answers\" (pulls the shared line low)", size=12, color=CTRL, weight="bold")

    # ---- the bank decoder: A21-A23 from the bus, under MBANK ----
    f.chip(800, 222, 130, 84, "decode", "U11", "74HCT138", "which bank?", size=13)
    f.wire([(740, 245), (800, 245)], CTRL, 2.5)
    f.text(746, 239, "RAMENN", size=11, color=CTRL, weight="bold")
    hopwire(f, [(76, YA), (780, YA), (780, 290), (800, 290)], ADDR, 2.5, hops=[(XR, YA), (XX, YA), (680, YA)])
    f.text(82, YA - 8, "A21-A23", size=12, color=ADDR, weight="bold")
    f.wire([(930, 268), (1010, 268)], CTRL, 4)
    f.text(936, 260, "BANK0_N to", size=11, color=CTRL, weight="bold")
    f.text(936, 286, "BANK7_N", size=11, color=CTRL, weight="bold")
    f.wire([(740, 180), (1010, 180)], CTRL, 2.5)
    f.text(946, 174, "ROMCSN", size=11, color=CTRL, weight="bold")

    # ---- the chips ----
    f.chip(1010, 130, 200, 80, "rom", "U44-U47", "4 x SST39SF020A", "boot ROM, window 0 only", size=13)
    f.chip(1010, 240, 200, 420, "ram", "U12-U43", "32 x AS6C4008", "8 banks x 4 lanes", size=15)
    f.text(1110, 228, "the ROM shares the RAM's MA, MD and -OE lines", size=10, anchor="middle", color=MUTED)

    # ---- MWE: the strobes ----
    f.chip(600, 350, 140, 92, "strobes", "U3  GAL MWE", "ATF22V10C", "strobes", size=14)
    hopwire(f, [(680, 260), (680, 350)], CTRL, 2.5, arrow="end")
    f.text(686, 334, "RAMWR", size=11, color=CTRL, weight="bold")
    hopwire(f, [(XR, 165), (XR, 330), (630, 330), (630, 350)], CTRL, 2.5, hops=[(XR, 244), (XX, 330)],
            arrow="end")
    f.text(520, 324, "CARDRD", size=11, color=CTRL, weight="bold")
    hopwire(f, [(76, YB), (600, YB)], CTRL, 3, hops=[(XX, YB)], arrow="end")
    f.text(82, YB - 8, "BE0-BE3, CLK", size=12, color=CTRL, weight="bold")
    f.wire([(740, 380), (1010, 380)], CTRL, 3)
    f.text(750, 372, "WE0N to WE3N: each lane's -WE", size=12, color=CTRL, weight="bold")
    f.wire([(740, 424), (1010, 424)], CTRL, 3)
    f.text(750, 416, "RDOEN: every chip's -OE", size=12, color=CTRL, weight="bold")

    # ---- data path ----
    f.chip(280, 480, 150, 70, "buffers", "U7-U10", "4 x 74HCT245", "data, one per lane", size=13)
    f.wire([(76, 515), (280, 515)], DATA, 4, arrow="both")
    f.text(82, 507, "D0-D31", size=12, color=DATA, weight="bold")
    f.wire([(430, 515), (1010, 515)], DATA, 4, arrow="both")
    f.text(450, 507, "MD0-MD31: each lane's 8 lines to the chips of that lane", size=12, color=DATA, weight="bold")
    hopwire(f, [(600, 260), (600, 280), (XX, 280), (XX, 462), (355, 462), (355, 480)], CTRL, 2.5, arrow="end")
    f.text(367, 456, "XOEN, DIRW", size=11, color=CTRL, weight="bold")

    # ---- address buffers ----
    f.chip(280, 590, 150, 70, "buffers", "U4-U6", "3 x 74HCT541", "address buffers", size=13)
    f.wire([(76, 625), (280, 625)], ADDR, 4)
    f.text(82, 617, "A2-A20", size=12, color=ADDR, weight="bold")
    f.wire([(430, 625), (1010, 625)], ADDR, 4)
    f.text(450, 617, "MA0-MA18: the same 19 lines to every chip (the ROM uses 18)", size=12, color=ADDR, weight="bold")

    f.legend(24, 712, [("wire", ADDR, "address"), ("wire", DATA, "data"), ("wire", CTRL, "control and selects"),
                       ("decode", "decode"), ("strobes", "strobes"), ("buffers", "buffers"), ("ram", "RAM"),
                       ("rom", "ROM"), ("jumpers", "jumpers")], size=12)
    hopwire(f, [(30, 742), (70, 742)], INK, 2, hops=[(50, 742)])
    f.path("M50,732 L50,752", INK, 2)
    f.text(80, 746, "a hop: the wires cross without joining", size=12)
    f.wire([(380, 742), (420, 742)], INK, 2, arrow=None)
    f.path("M400,742 L400,752", INK, 2)
    f.dot(400, 742, INK)
    f.text(430, 746, "a dot: they join", size=12)
    f.text(600, 746, "A name ending in N is active when low (BANK2_N low selects bank 2).", size=12)
    if not example:
        f.save(out("block-diagram.svg"))
        return

    def tag(x, y, text, color):
        w = len(text) * 6.6 + 14
        f.rect(x, y - 13, w, 19, stroke=color, fill="#ffffff", rx=4, sw=1.6)
        f.text(x + 7, y + 1, text, size=11, color=color, weight="bold")

    tag(150, 116, "= 0x01: window 1", ADDR)
    tag(150, 210, "-MRD low: a read", CTRL)
    tag(90, 162, "WIN = 1", AREA["jumpers"][0])
    tag(530, 157, "high", CTRL)
    tag(150, 260, "= 0101: bank 2", ADDR)
    tag(150, 316, "= 010", ADDR)
    tag(748, 140, "high", CTRL)
    tag(300, 92, "low: the card answers", CTRL)
    tag(760, 198, "high: ROMEN fitted", CTRL)
    tag(746, 262, "low", CTRL)
    tag(800, 326, "BANK2_N low: U20-U23 selected", CTRL)
    tag(750, 396, "all high: a read", CTRL)
    tag(750, 440, "low: the chips put out", CTRL)
    tag(367, 478 - 40, "on; DIRW: toward the bus", CTRL)
    tag(82, 534, "the word, by about 200 ns", DATA)
    tag(450, 642, "= 0x50C84 in every chip", ADDR)
    for n, (bx, by) in enumerate([(286, 104), (586, 104), (806, 216), (286, 584), (606, 344)], 1):
        f.badge(bx, by, n, INK)
    f.badge(286, 474, 5, INK)
    f.save(out("worked-example.svg"))


# ---------------------------------------------------------------------------------------------------------------
ADDR_EX = 0x0154_3210
FIELDS = [  # (high bit, low bit, name, fill, stroke)
    (31, 26, "must be 0", "#f3f4f6", "#4b5563"),
    (25, 24, "window", AREA["jumpers"][1], AREA["jumpers"][0]),
    (23, 21, "bank", AREA["decode"][1], AREA["decode"][0]),
    (20, 2, "word in the bank: MA0-MA18", AREA["ram"][1], AREA["ram"][0]),
    (1, 0, "byte", "#ffffff", "#4b5563"),
]


def address_fields():
    f = Figure(1180, 350, "The 32 address bits as the memory card splits them, with 0x0154_3210 written out")
    f.title_block("How the card splits an address: 0x0154_3210",
                  "Bits 31 to 0, high bit at the left; each group of four bits is one hex digit. Each field is used by "
                  "a different part of the card.")
    x0, y, cw = 40, 132, 33
    for g in range(8):                              # the hex digit over each group of four bits
        xg = x0 + g * 4 * cw + g * 4
        f.text(xg + 2 * cw - 2, y - 26, "%X" % ((ADDR_EX >> (28 - 4 * g)) & 15), size=17, anchor="middle",
               mono=True, weight="bold", color=ADDR)
    for i in range(32):
        bit = 31 - i
        x = x0 + i * cw + (i // 4) * 4
        fld = next(F for F in FIELDS if F[1] <= bit <= F[0])
        dash = "4 3" if bit < 2 else None
        f.rect(x, y, cw - 3, 36, stroke=fld[4], fill=fld[3], rx=3, sw=1.8, dash=dash)
        v = (ADDR_EX >> bit) & 1
        f.text(x + (cw - 3) / 2, y + 25, str(v), size=16, anchor="middle", mono=True,
               weight="bold", color=INK if bit >= 2 else MUTED)
        f.text(x + (cw - 3) / 2, y - 6, str(bit), size=10, anchor="middle", color=MUTED)
    for hi, lo, name, fill, stroke in FIELDS:
        xa = x0 + (31 - hi) * cw + ((31 - hi) // 4) * 4
        xb = x0 + (31 - lo) * cw + ((31 - lo) // 4) * 4 + cw - 3
        f.path("M%g,%g L%g,%g L%g,%g L%g,%g" % (xa, y + 46, xa, y + 54, xb, y + 54, xb, y + 46), stroke, 2)
        f.text((xa + xb) / 2, y + 72, name, size=13, anchor="middle", weight="bold", color=stroke)
    rows = [("A31-A26", "000000", "all 0: the address is memory (the bottom 64 MiB)", "GAL MSEL"),
            ("A25-A24", "01", "window 1: must match the card's WIN jumpers", "GAL MSEL"),
            ("A23-A21", "010", "bank 2", "GAL MBANK and the 74HCT138"),
            ("A20-A2", "0x50C84", "the word inside the bank: the same position in each of the four chips",
             "the 74HCT541s, then every chip"),
            ("A1-A0", "(00)", "not on the bus: BE0-BE3 say which bytes instead", "")]
    for i, (bits, val, mean, who) in enumerate(rows):
        yy = 242 + i * 20
        f.text(40, yy, bits, size=12, mono=True, weight="bold", color=FIELDS[i][4])
        f.text(120, yy, val, size=12, mono=True, weight="bold")
        f.text(200, yy, mean, size=12)
        f.text(800, yy, who, size=12, color=MUTED)
    f.save(out("address-fields.svg"))


# ---------------------------------------------------------------------------------------------------------------
JUMPERS = ["WIN0", "WIN1", "BANKS0", "BANKS1", "BANKS2", "ROMEN"]
PIN = "#9ca3af"


def two_pin(f, x, y, fitted, s=1.0):
    """A 2-pin header, pins side by side, with its link drawn when fitted."""
    for dx in (0, 22 * s):
        f.rect(x + dx - 7 * s, y - 7 * s, 14 * s, 14 * s, stroke=INK, fill=PIN, rx=2, sw=1)
    if fitted:
        f.rect(x - 13 * s, y - 12 * s, 48 * s, 24 * s, stroke="#111", fill="#222", rx=6, sw=1)


def jumpers():
    f = Figure(1000, 600, "The six jumpers of the memory card, set for window 0's card with two banks and the boot ROM")
    f.title_block("The jumpers: window 0's card, two banks, the boot ROM",
                  "Drawn as they are on the card when it stands in the machine: in a column at the right-hand edge, "
                  "near the bottom.")
    setting = {"WIN0": 1, "WIN1": 1, "BANKS0": 0, "BANKS1": 1, "BANKS2": 1, "ROMEN": 0}
    meaning = {"WIN0": "window bit 0 = 0", "WIN1": "window bit 1 = 0", "BANKS0": "BANKS bit 0 = 1",
               "BANKS1": "BANKS bit 1 = 0", "BANKS2": "BANKS bit 2 = 0", "ROMEN": "ROMEN = 1: this card has the ROM"}
    col = AREA["jumpers"][0]
    # a strip of the card, its right-hand side the card's edge
    f.rect(170, 92, 150, 6 * 58 + 20, stroke=RULE, fill="#f6f8fa", rx=0, sw=1)
    f.path("M320,92 L320,%g" % (92 + 6 * 58 + 20), INK, 4)
    f.text(338, 92 + (6 * 58 + 20) / 2, "the right-hand edge of the card", size=12, anchor="middle", color=MUTED,
           rotate=90)
    for i, name in enumerate(reversed(JUMPERS)):
        y = 130 + i * 58
        jp = 6 - i
        f.text(150, y + 5, "JP%d %s" % (jp, name), size=14, anchor="end", weight="bold", color=col)
        two_pin(f, 230, y, setting[name])
        f.text(370, y - 2, "fitted: reads 0" if setting[name] else "open: reads 1", size=13, weight="bold",
               color=INK if setting[name] else MUTED)
        f.text(370, y + 15, meaning[name], size=12, color=MUTED)
    nx = 620
    f.area(nx, 100, 350, 112, "jumpers")
    f.lines(nx + 16, 126, [("WIN = 00 = 0: window 0", {"weight": "bold"}),
                           ("BANKS = 001 = 1: banks 0 and 1 fitted", {"weight": "bold"}),
                           "(BANKS is the number of the highest bank)",
                           ("ROMEN = 1: the ROM is on this card", {"weight": "bold"})], size=13, gap=22)
    # one jumper's circuit: +5 V, the 10k, the line to the GAL, the jumper to ground
    cx, top = 700, 262
    f.text(nx, top, "One jumper's circuit:", size=13, weight="bold")
    f.text(cx, top + 26, "+5 V", size=13, anchor="middle", weight="bold")
    f.path("M%g,%g L%g,%g" % (cx - 18, top + 34, cx + 18, top + 34), INK, 2)
    f.path("M%g,%g L%g,%g" % (cx, top + 34, cx, top + 50), INK, 2)
    f.rect(cx - 9, top + 50, 18, 46, stroke=INK, fill="#ffffff", rx=2, sw=2)
    f.text(cx - 16, top + 78, "10k (RN1)", size=12, anchor="end")
    f.path("M%g,%g L%g,%g" % (cx, top + 96, cx, top + 160), INK, 2)
    f.dot(cx, top + 124, INK)
    f.wire([(cx, top + 124), (cx + 150, top + 124)], CTRL, 2)
    f.text(cx + 156, top + 128, "to the GAL", size=12, color=CTRL)
    two_pin(f, cx + 11, top + 172, True, s=0.8)
    f.text(cx - 26, top + 176, "jumper", size=12, anchor="end")
    f.path("M%g,%g L%g,%g" % (cx, top + 184, cx, top + 200), INK, 2)
    for k, hw in enumerate((16, 10, 4)):
        f.path("M%g,%g L%g,%g" % (cx - hw, top + 200 + 5 * k, cx + hw, top + 200 + 5 * k), INK, 2)
    f.lines(cx + 62, top + 166, ["fitted: the line is", "held at 0 V, reads 0;", "open: the 10k pulls",
                                 "it to +5 V, reads 1"], size=12, gap=16, color=MUTED)
    f.text(24, 520, "On the board the jumpers are JP1 to JP6, each with its name printed beside it on the silkscreen "
                    "(the white", size=12, color=MUTED)
    f.text(24, 538, "lettering on the board). Their pull-up resistors, RN1 (eight 10k in one package), are above "
                    "them and to the left.", size=12, color=MUTED)
    f.legend(24, 574, [("jumpers", "the jumpers")], size=12)
    f.save(out("jumpers.svg"))


def jumper_examples():
    cases = [("Window 0, 2 banks", "4 MiB fitted, 3 usable;", "the ROM", (1, 1, 1, 1, 0, 0)),
             ("Window 0, 8 banks", "16 MiB fitted, 15 usable;", "the ROM", (1, 1, 0, 0, 0, 0)),
             ("Window 1, 4 banks", "8 MiB", "", (1, 0, 1, 0, 0, 1)),
             ("Window 3, 1 bank", "2 MiB", "", (0, 0, 1, 1, 1, 1))]
    f = Figure(1100, 620, "Four example cards and their jumper settings")
    f.title_block("Four example cards",
                  "Each drawn as on the card, JP6 at the top. A black link is a fitted jumper (reads 0); two bare pins "
                  "are an open one (reads 1).")
    order = ["WIN1", "WIN0", "BANKS2", "BANKS1", "BANKS0", "ROMEN"]
    col = AREA["jumpers"][0]
    for i, name in enumerate(reversed(JUMPERS)):        # JP6 at the top
        y = 200 + i * 52
        f.text(180, y + 5, "JP%d %s" % (6 - i, name), size=14, anchor="end", weight="bold", color=col)
    for c, (l1, l2, l3, fit) in enumerate(cases):
        x = 230 + c * 215
        f.rect(x, 96, 195, 480, stroke=RULE, fill="#fafafa" if c % 2 else PAPER, rx=4, sw=1)
        f.lines(x + 97, 120, [(l1, {"weight": "bold"}), l2, l3], size=13, anchor="middle", gap=18)
        v = dict(zip(order, fit))
        for i, name in enumerate(reversed(JUMPERS)):
            two_pin(f, x + 86, 200 + i * 52, v[name])
        win = (0 if v["WIN1"] else 2) + (0 if v["WIN0"] else 1)
        banks = (0 if v["BANKS2"] else 4) + (0 if v["BANKS1"] else 2) + (0 if v["BANKS0"] else 1)
        f.lines(x + 97, 528, ["WIN = %d, BANKS = %d" % (win, banks), "ROMEN = %d" % (0 if v["ROMEN"] else 1)],
                size=13, anchor="middle", gap=18, weight="bold", mono=True)
    f.text(24, 604, "Every card on the bus needs its own window. Only window 0's card has ROMEN open; on every other "
                    "card it is fitted.", size=12, color=MUTED)
    f.save(out("jumper-examples.svg"))


# ---------------------------------------------------------------------------------------------------------------
def timing(write):
    # time in half-cycles of CLK: 1 = 166.7 ns at 3 MHz; 0.66 = 110 ns, 0.84 = 140 ns, 1.2 = 200 ns
    ns = lambda t: t * 1000 / 6.0
    kind = "write" if write else "read"
    f = Figure(1100, 730, "A %s on the memory card: one bus cycle" % kind)
    f.title_block("A %s: one bus cycle, 333 ns at 3 MHz" % kind,
                  "CLK is high in the first half of the cycle, low in the second. A name that starts with a dash "
                  "(-ACK) is active when low.")
    t = Timing(f, 24, 120, 330, row_h=52, name_w=190)
    t.steps(2, ["first half: 0-167 ns", "second half: 167-333 ns"], 104, 520)
    f.text(t.X(2.2), 96, "next cycle", size=13, anchor="middle", color=MUTED, weight="bold")
    t.signal("CLK", [(-0.1, 0, 0), (0, 1, 1), (1, 2, 0), (2, 2.4, 1)], CTRL)
    t.signal("A2-A31", [(0, 0.66, "x"), (0.66, 2.1, "bus"), (2.1, 2.4, "x")], ADDR,
             note=("valid from about 110 ns: the MMU/data card translates the address first", 0.68))
    t.signal("BE0-BE3", [(0, 0.66, "x"), (0.66, 2.1, "bus"), (2.1, 2.4, "x")], CTRL,
             note=("which lanes; with the address" if write else "a read puts out all four lanes", 0.68))
    strobe = "-MWR" if write else "-MRD"
    t.signal(strobe, [(0, 0.66, 1), (0.66, 2.05, 0), (2.05, 2.4, 1)], CTRL,
             note=("low from about 110 ns, with the address", 0.68))
    if write:
        t.signal("D0-D31", [(0, 0.66, "x"), (0.66, 2.12, "bus"), (2.12, 2.4, "x")], DATA,
                 note=("the data to store, from the MMU/data card, with the address", 0.68))
    y_ack, _, lo_ack = t.signal("-ACK", [(0, 0.84, 1), (0.84, 2.1, 0), (2.1, 2.4, 1)], CTRL)
    # the decode: from the address valid to -ACK low
    xa, xb = t.X(0.66), t.X(0.84)
    f.path("M%g,%g L%g,%g L%g,%g L%g,%g" % (xa, lo_ack + 4, xa, lo_ack + 9, xb, lo_ack + 9, xb, lo_ack + 4), MUTED, 1.5)
    f.text(xb + 6, lo_ack + 14, "about 30 ns of decoding (two GALs)", size=12, color=MUTED, italic=True)
    # a line between the bus and the card's own signals
    t.row += 0.5
    yd = t.y0 + t.row * t.rh - 8
    f.path("M%g,%g L%g,%g" % (24, yd, t.X(2.4), yd), MUTED, 1, dash="2 3")
    f.text(t.X(2.4), yd - 5, "above: on the bus; below: inside the card", size=11, color=MUTED, anchor="end")
    if write:
        t.signal("-WE", [(0, 1.04, 1), (1.04, 2.02, 0), (2.02, 2.4, 1)], CTRL,
                 note=("only for the enabled lanes", 1.06))
        xa, xb = t.X(0.66), t.X(1.04)
        yb = t.y0 + (t.row - 1) * t.rh + 18
        f.path("M%g,%g L%g,%g" % (xa, yb, xb, yb), MUTED, 1.5, arrow="both")
        f.text((xa + xb) / 2, yb + 15, "about 60 ns", size=11, anchor="middle", color=MUTED)
        words = ["At this edge -WE rises and the", "RAM stores; the MMU/data card", "checks -ACK (high: a bus error)."]
    else:
        t.signal("-OE", [(0, 0.84, 1), (0.84, 2.1, 0), (2.1, 2.4, 1)], CTRL)
        t.signal("D0-D31", [(0, 0.84, "z"), (0.84, 1.2, "x"), (1.2, 2.12, "bus"), (2.12, 2.4, "z")], DATA,
                 note=("the chips' data, on the bus by about 200 ns", 1.22))
        words = ["At this edge the MMU/data card checks", "-ACK (high: a bus error), and the", "CPU card takes the data."]
    f.wire([(t.X(2), 600), (t.X(2), 562)], CTRL, 2.5)
    f.lines(t.X(2) - 10, 590, words, size=13, weight="bold", color=CTRL, anchor="end", gap=17)
    # the time scale
    for tt in (0, 0.66, 0.84, 1, 1.2, 2):
        x = t.X(tt)
        f.path("M%g,%g L%g,%g" % (x, 520, x, 528), INK, 1.5)
        f.text(x, 542 if tt not in (0.84, 1.2) else 556, "%d ns" % round(ns(tt)), size=11, anchor="middle",
               color=INK)
    f.text(24, 660, "Design figures, from the parts' datasheets and the gate-by-gate simulation.", size=12,
           color=MUTED)
    t.key(24, 696)
    f.save(out("write-cycle.svg" if write else "read-cycle.svg"))


def one_bank():
    f = Figure(1260, 600, "How the RAM chips are wired: a column shares a select, a row shares its data lines and -WE")
    f.title_block("The RAM wired: columns share a select, rows share data and -WE",
                  "The 32 RAM chips as they stand on the card, bank 0 at the left, lane 0 at the bottom. Bank 2 and "
                  "lane 0 are marked.")
    x0, y0, cw, ch, gx, gy = 170, 132, 70, 56, 14, 22
    X = lambda b: x0 + b * (cw + gx)
    Y = lambda l: y0 + (3 - l) * (ch + gy)
    for b in range(8):
        f.text(X(b) + cw / 2, y0 - 34, "bank %d" % b, size=12, anchor="middle", weight="bold", color=AREA["ram"][0])
        for l in range(4):
            sel = (b, l) == (2, 0)
            f.area(X(b), Y(l), cw, ch, "ram", rx=4, sw=3.5 if sel else 1.5)
            f.text(X(b) + cw / 2, Y(l) + ch / 2 + 5, "U%d" % (12 + 4 * b + l), size=13, anchor="middle",
                   weight="bold" if sel else "normal")
    for l in range(4):
        f.text(x0 - 14, Y(l) + ch / 2 - 2, "lane %d" % l, size=12, anchor="end", weight="bold", color=AREA["ram"][0])
        f.text(x0 - 14, Y(l) + ch / 2 + 13, "MD%d-MD%d" % (8 * l, 8 * l + 7), size=11, anchor="end", color=MUTED)
    # the column: one select; the row: one set of data lines and one -WE
    f.rect(X(2) - 6, Y(3) - 8, cw + 12, 4 * ch + 3 * gy + 16, stroke=CTRL, sw=3, rx=8)
    f.text(X(2) + cw / 2, y0 - 14, "BANK2_N", size=12, anchor="middle", weight="bold", color=CTRL)
    f.rect(X(0) - 8, Y(0) - 6, 8 * cw + 7 * gx + 16, ch + 12, stroke=DATA, sw=3, rx=8)
    f.lines(x0, Y(0) + ch + 30, [("Bank 2's column: one select, BANK2_N, goes to all four of its chips (their -CE pins).",
                                  {"color": CTRL}),
                                 ("Lane 0's row: the eight data lines MD0-MD7 and one write strobe, WE0N, go to all "
                                  "eight of its chips, one in each bank.", {"color": DATA}),
                                 "MA0-MA18 and the read enable RDOEN go to every chip.",
                                 ("Only U20, where the column and the row cross, takes part in lane 0 of a cycle in "
                                  "bank 2:", {"weight": "bold"}),
                                 "in a write that enables lane 0, it stores the byte on MD0-MD7 as WE0N rises; in a read, "
                                 "it puts out its byte onto MD0-MD7."], size=13, gap=21)
    # one chip's pins
    cx, cy, w, h = 1050, 150, 120, 220
    f.area(cx, cy, w, h, "ram", sw=3.5)
    f.lines(cx + w / 2, cy - 30, [("One chip's pins: U20", {"weight": "bold"}), "(AS6C4008, bank 2, lane 0)"],
            size=13, anchor="middle", gap=17)
    pins = [(cy + 30, "19 address pins", "MA0-MA18: every chip", ADDR, 4),
            (cy + 90, "-CE", "BANK2_N: its column", CTRL, 2.5),
            (cy + 140, "-OE", "RDOEN: every chip", CTRL, 2.5),
            (cy + 190, "-WE", "WE0N: its row", CTRL, 2.5)]
    for y, pin, net, c, sw in pins:
        f.wire([(cx - 70, y), (cx, y)], c, sw)
        f.text(cx - 76, y + 4, net, size=12, anchor="end", color=c, weight="bold")
        f.text(cx + 6, y + 4, pin, size=11, color=MUTED)
    f.wire([(cx + w, cy + 60), (cx + w + 40, cy + 60)], DATA, 4, arrow="both")
    f.text(cx + w - 6, cy + 64, "8 data", size=11, anchor="end", color=MUTED)
    f.lines(cx + w + 6, cy + 86, ["MD0-MD7:", "its row"], size=12, color=DATA, weight="bold", gap=15)
    f.legend(24, 580, [("wire", ADDR, "address"), ("wire", DATA, "data"), ("wire", CTRL, "selects and strobes"),
                       ("ram", "RAM")], size=12)
    f.save(out("one-bank.svg"))


# ---------------------------------------------------------------------------------------------------------------
GROUPS = {
    "ram": ["U%d" % i for i in range(12, 44)],
    "rom": ["U44", "U45", "U46", "U47"],
    "decode": ["U1", "U2", "U11", "U48"],
    "strobes": ["U3"],
    "buffers": ["U4", "U5", "U6", "U7", "U8", "U9", "U10"],
    "jumpers": ["JP1", "JP2", "JP3", "JP4", "JP5", "JP6", "RN1"],
    "power": ["D1", "R1", "C49"] + ["C%d" % i for i in range(1, 49)],
}
TAG = {"U1": "U1 MSEL", "U2": "U2 MBANK", "U3": "U3 MWE", "D1": "D1 POWER", "R1": "R1",
       "U4": "U4 address", "U5": "U5 address", "U6": "U6 address",
       "U7": "U7 data", "U8": "U8 data", "U9": "U9 data", "U10": "U10 data"}
NO_TAG = {"JP2", "JP3", "JP4", "JP5"} | {"C%d" % i for i in range(1, 49)}
TAG_AT = {"JP1": "JP1-JP6"}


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


def tinted_render():
    """The KiCad render turned to stand connector down, each area outlined and tinted in its colour, the connectors
    labelled, the card's size marked, and the jumper corner enlarged beside it."""
    from PIL import Image, ImageDraw, ImageFont
    RENDER["power"] = AREA["power"][0]          # a dark brown on the board, clearly not the jumpers' orange
    im = Image.open(RENDER_PNG).convert("RGBA")
    W, H = im.size
    # board mm -> pixels of the render as drawn (bus at the left): the board's green spans x 76-2248, y 29-2371
    # for 340 x 366.7 mm. The picture is then turned a quarter turn counter-clockwise: drawn (x, y) -> (y, W - x).
    def P(bx, by):
        x, y = 76 + 6.388 * bx, 29 + 6.387 * by
        return y, W - 1 - x
    im = im.rotate(90, expand=True)
    plain = im.copy()
    boxes = pad_boxes()
    over = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 24)
    hexrgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
    onboard = lambda h: tuple(round(c * 165 / 255 + g * (255 - 165) / 255) for c, g in zip(hexrgb(h), (39, 70, 50)))   # a tint as it looks on the board
    tags = []
    for kind, refs in GROUPS.items():
        line = RENDER_LINE[kind]
        if kind == "jumpers":           # the six jumpers as one block, RN1 on its own
            xs = [boxes[r] for r in refs if r.startswith("JP")]
            boxes["JP1"] = (min(b[0] for b in xs), min(b[1] for b in xs), max(b[2] for b in xs), max(b[3] for b in xs))
            refs = ["JP1", "RN1"]
        for ref in refs:
            x0, y0, x1, y1 = boxes[ref]
            (ax, ay), (bx, by) = P(x0 - 1.2, y0 - 1.2), P(x1 + 1.2, y1 + 1.2)
            l, r_, t, b = min(ax, bx), max(ax, bx), min(ay, by), max(ay, by)
            d.rounded_rectangle([l, t, r_, b], 8, fill=hexrgb(line) + (165,), outline=hexrgb(line) + (255,),
                                width=5 if kind != "power" or not ref.startswith("C") or ref == "C49" else 4)
            if ref not in NO_TAG:
                tags.append(((l + r_) / 2, t, TAG_AT.get(ref, TAG.get(ref, ref)), line))
    for j in ("J1", "J2", "J3"):        # the bus connectors, labelled on themselves
        x0, y0, x1, y1 = boxes[j]
        (ax, ay), (bx, by) = P(x0, y0), P(x1, y1)
        tags.append(((ax + bx) / 2, min(ay, by) - 12, j + ": bus connector", "#1f2328"))
    im = Image.alpha_composite(im, over)
    d = ImageDraw.Draw(im)
    for cx, ty, text, line in tags:
        w = d.textlength(text, font=font)
        box = [cx - w / 2 - 6, ty + 6, cx + w / 2 + 6, ty + 36]
        d.rounded_rectangle(box, 5, fill=(255, 255, 255, 240), outline=hexrgb(line) + (255,), width=3)
        d.text((cx - w / 2, ty + 7), text, font=font, fill=(31, 35, 40, 255))
    # the sheet: bank and lane labels at the top and left, the size below and at the right, the inset at the right
    lf = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 30)
    pad, right, below = 150, 760, 110
    sheet = Image.new("RGBA", (im.width + pad + right, im.height + pad + below), (255, 255, 255, 255))
    sheet.paste(im, (pad, pad))
    d = ImageDraw.Draw(sheet)
    for b in range(9):
        ref = "U%d" % (12 + 4 * b) if b < 8 else "U44"
        x0, y0, x1, y1 = boxes[ref]
        (ax, _), (bx, _) = P(x0, y0), P(x1, y1)
        t = "bank %d" % b if b < 8 else "ROM"
        w = d.textlength(t, font=lf)
        d.text((pad + (ax + bx) / 2 - w / 2, 60), t, font=lf, fill=hexrgb(AREA["rom" if b == 8 else "ram"][0]))
    for lane in range(4):
        x0, y0, x1, y1 = boxes["U%d" % (12 + lane)]
        (_, ay), (_, by) = P(x0, y0), P(x1, y1)
        d.text((14, pad + (ay + by) / 2 - 16), "lane %d" % lane, font=lf, fill=hexrgb(AREA["ram"][0]))
    ink = (31, 35, 40, 255)
    # the card's size: the connector edge (the 9U height of a card rack) and the depth
    (lx, _), (rx, _) = P(0, 0), P(0, 366.7)
    (_, ty), (_, by_) = P(340, 0), P(0, 0)
    yb = pad + im.height + 50
    d.line([(pad + lx, yb), (pad + rx, yb)], fill=ink, width=3)
    for xx in (pad + lx, pad + rx):
        d.line([(xx, yb - 14), (xx, yb + 14)], fill=ink, width=3)
    t = "366.7 mm: the connector edge (9U)"
    d.text((pad + (lx + rx) / 2 - d.textlength(t, font=lf) / 2, yb + 14), t, font=lf, fill=ink)
    xr = pad + im.width + 40
    d.line([(xr, pad + ty), (xr, pad + by_)], fill=ink, width=3)
    for yy in (pad + ty, pad + by_):
        d.line([(xr - 14, yy), (xr + 14, yy)], fill=ink, width=3)
    d.text((xr + 14, pad + (ty + by_) / 2 - 16), "340 mm", font=lf, fill=ink)
    # the jumper corner, enlarged from the plain render so the board's own lettering shows
    (ax, ay), (bx, by) = P(24, 330), P(80, 366.7)
    crop = plain.crop((int(min(ax, bx)), int(min(ay, by)), int(max(ax, bx)), int(max(ay, by))))
    k = 420 / crop.width
    crop = crop.resize((420, int(crop.height * k)), Image.LANCZOS)
    ix, iy = pad + im.width + 250, pad + im.height - crop.height - 40
    sheet.paste(crop, (ix, iy))
    d.rectangle([ix - 4, iy - 4, ix + crop.width + 4, iy + crop.height + 4], outline=hexrgb(RENDER_LINE["jumpers"]),
                width=5)
    d.text((ix, iy - 124), "The jumper corner,", font=lf, fill=ink)
    d.text((ix, iy - 84), "enlarged: each name", font=lf, fill=(87, 96, 106, 255))
    d.text((ix, iy - 44), "is printed beside it", font=lf, fill=(87, 96, 106, 255))
    legend = [("ram", "RAM"), ("rom", "boot ROM"), ("decode", "decode"), ("strobes", "strobes"),
              ("buffers", "buffers"), ("jumpers", "jumpers JP1-JP6, RN1"),
              ("power", "power: D1 POWER, R1, C49; C1-C48, the bypass capacitors (small discs) beside each chip")]
    cols, lh = 3, 52
    rows = (len(legend) - 1 + cols - 1) // cols + 1
    full = Image.new("RGBA", (sheet.width, sheet.height + 30 + lh * rows), (255, 255, 255, 255))
    full.paste(sheet, (0, 0))
    d = ImageDraw.Draw(full)
    for i, (k_, t) in enumerate(legend):
        if k_ == "power":
            x, y = 30, sheet.height + 24 + (rows - 1) * lh
        else:
            x = 30 + (i % cols) * (full.width - 30) / cols
            y = sheet.height + 24 + (i // cols) * lh
        d.rounded_rectangle([x, y, x + 34, y + 30], 5, fill=onboard(RENDER_LINE[k_]), outline=hexrgb(RENDER_LINE[k_]), width=4)
        d.text((x + 46, y), t, font=lf, fill=ink)
    full = full.convert("RGB")
    full.thumbnail((1400, 1500))
    clean = Image.new("RGB", full.size)                 # a fresh image: no text chunks or other metadata
    clean.putdata(list(full.getdata()))
    clean.save(out("render-tinted.png"), optimize=True)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    machine()
    memory_map()
    block_diagram()
    address_fields()
    block_diagram(example=True)
    jumpers()
    jumper_examples()
    one_bank()
    timing(False)
    timing(True)
    tinted_render()
