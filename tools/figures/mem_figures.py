"""The figures of docs/mem-card-how-it-works.md: the P32W memory card drawn for a hobbyist or a builder who has never
seen the P32W.

    python3 tools/figures/mem_figures.py          writes docs/images/mem-card-*.svg and the tinted render

Every fact drawn here is from docs/mem-card-theory.md, docs/mem-card.md, docs/bus.md, the netlist
generators/card_mem.py (the three GALs' equations) and the board hardware/mem-card/kicad/mem-card.kicad_pcb (the
part positions are read from it).
"""
import math, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cardfig import Figure, name_areas, Timing, AREA, RENDER as RENDER_LINE, ADDR, DATA, CTRL, INK, MUTED, RULE, PAPER  # noqa: E402
from p32machine import in_the_machine  # noqa: E402

# the memory card's areas and their colours (the key of the page's table in section 3)
name_areas(ram="teal", rom="yellow", decode="violet", strobes="pink", buffers="grey", jumpers="orange",
           power="brown", mark="teal")

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(REPO, "docs", "images")
PCB = os.path.join(REPO, "hardware", "mem-card", "kicad", "mem-card.kicad_pcb")
RENDER = os.path.join(REPO, "hardware", "mem-card", "kicad", "mem-card-render-top.png")
LIGHTBLUE = "#dbeafe"


def out(name): return os.path.join(OUT, "mem-card-" + name)


# ---------------------------------------------------------------------------------------------------------------
def machine():
    links = {2: [(ADDR, "out"), (DATA, "both"), (CTRL, "both")],
             1: [(CTRL, "out")],
             3: [(ADDR, "in"), (DATA, "both"), (CTRL, "both")],
             4: [(ADDR, "in"), (DATA, "both"), (CTRL, "both")]}
    in_the_machine(out("in-the-machine.svg"), "mem-card", links,
                   "Where the memory card sits in the machine",
                   "Up to four memory cards share the bus. The MMU / data card runs each cycle; a memory card only answers.",
                   notes=["The MMU / data card drives the address and the strobes; the memory card answers on -ACK "
                          "and, for a read, drives the data. The CPU card makes CLK.",
                          "The disk and debug cards can also run cycles of their own (DMA); the memory card answers "
                          "them in just the same way."])


# ---------------------------------------------------------------------------------------------------------------
def memory_map():
    f = Figure(1060, 720, "The bottom 64 MiB of the P32W's physical addresses: four windows, and window 0's banks")
    f.title_block("Memory: four windows of 16 MiB, each window eight banks of 2 MiB",
                  "Left: the bottom 64 MiB, one window per memory card. Right: window 0 opened up, on a card with "
                  "four banks fitted.")
    # the four windows
    x, w, top, bot = 150, 190, 130, 620
    k = (bot - top) / 4.0
    for win in range(4):
        y0 = bot - (win + 1) * k
        f.area(x, y0, w, k, "ram", rx=0)
        f.text(x + w / 2, y0 + k / 2 - 4, "window %d" % win, size=16, anchor="middle", weight="bold",
               color=AREA["ram"][0])
        f.text(x + w / 2, y0 + k / 2 + 16, "one memory card", size=12, anchor="middle")
        f.text(x - 12, bot - win * k + 5, "0x%04X_0000" % (win * 0x100), size=13, anchor="end", mono=True)
    f.text(x - 12, top + 5, "0x0400_0000", size=13, anchor="end", mono=True)
    f.rect(x, top - 60, w, 52, stroke=MUTED, fill="#ffffff", rx=0, dash="5 4")
    f.text(x + w / 2, top - 38, "above 64 MiB: not memory", size=12, anchor="middle", color=MUTED, weight="bold")
    f.text(x + w / 2, top - 20, "(the other cards answer high up)", size=11, anchor="middle", color=MUTED)
    f.rect(x, top, w, bot - top, stroke=INK, sw=2, rx=0)
    # window 0 opened up
    bx, bw = 640, 210
    kb = (bot - top) / 8.0
    f.path("M%g,%g L%g,%g M%g,%g L%g,%g" % (x + w, bot - k, bx, top, x + w, bot, bx, bot), MUTED, 1.2, dash="4 4")
    fitted = 4
    for b in range(8):
        y0 = bot - (b + 1) * kb
        if b < fitted:
            f.area(bx, y0, bw, kb, "ram", rx=0)
        else:
            f.rect(bx, y0, bw, kb, stroke=MUTED, fill="#ffffff", rx=0, dash="5 4")
        f.text(bx - 12, bot - b * kb + 5, "0x00%X0_0000" % (b * 2), size=12, anchor="end", mono=True)
        if b == 0:
            f.area(bx, y0 + kb / 2, bw, kb / 2, "rom", rx=0)
            f.text(bx + bw / 2, y0 + kb * 0.75 + 5, "boot ROM: the first MiB", size=12, anchor="middle",
                   weight="bold", color=AREA["rom"][0])
            f.text(bx + bw / 2, y0 + kb * 0.25 + 5, "bank 0 (its first MiB is hidden)", size=12, anchor="middle",
                   weight="bold", color=AREA["ram"][0])
        else:
            lab = "bank %d" % b if b < fitted else "bank %d: not fitted" % b
            f.text(bx + bw / 2, y0 + kb / 2 + 5, lab, size=13, anchor="middle", weight="bold",
                   color=AREA["ram"][0] if b < fitted else MUTED)
    f.text(bx - 12, top + 5, "0x0100_0000", size=12, anchor="end", mono=True)
    f.rect(bx, top, bw, bot - top, stroke=INK, sw=2, rx=0)
    nx = bx + bw + 22
    by0, by1 = bot - fitted * kb + 4, bot - 4
    f.path("M%g,%g L%g,%g L%g,%g L%g,%g" % (nx - 8, by0, nx - 2, by0, nx - 2, by1, nx - 8, by1), INK, 1.5)
    f.lines(nx + 6, (by0 + by1) / 2 - 20, ["fitted: the card answers", "(BANKS jumpers = 3,", "one less than four)"],
            size=12)
    by0, by1 = top + 4, bot - fitted * kb - 4
    f.path("M%g,%g L%g,%g L%g,%g L%g,%g" % (nx - 8, by0, nx - 2, by0, nx - 2, by1, nx - 8, by1), MUTED, 1.5)
    f.lines(nx + 6, (by0 + by1) / 2 - 20, ["not fitted: nobody", "answers, and the", "MMU / data card reports",
                                           "a bus error"], size=12, color=MUTED)
    f.lines(nx + 6, bot + 18, ["the ROM is on window 0's card only", "(ROMEN open)"], size=11, color=AREA["rom"][0])
    f.legend(24, 702, [("ram", "RAM"), ("rom", "boot ROM"), ("off", "not memory, or not fitted: no answer")], size=13)
    f.text(640, 702, "each address marks the start of its block", size=12, color=MUTED)
    f.save(out("map.svg"))


# ---------------------------------------------------------------------------------------------------------------
def stub(f, x, y, label, color, side="left", length=34, arrow="end", size=12):
    """A short wire into a box with the signal's name on it (instead of a long wire across the drawing)."""
    if side == "left":
        f.wire([(x - length, y), (x, y)], color, 2, arrow)
        f.text(x - length - 4, y + 4, label, size=size, anchor="end", color=color)
    else:
        f.wire([(x, y), (x + length, y)], color, 2, arrow)
        f.text(x + length + 4, y + 4, label, size=size, color=color)


def block_diagram():
    f = Figure(1240, 740, "Block diagram of the P32W memory card: address path, data path and control signals")
    f.title_block("The memory card: block diagram",
                  "Signals flow left to right from the bus connectors. On the card itself the connectors are along "
                  "the bottom edge.")
    f.rect(24, 96, 52, 580, stroke=MUTED, fill="#f3f4f6", rx=4)
    f.text(56, 386, "J1, J2: the bus connectors", size=14, anchor="middle", weight="bold", rotate=-90)

    def jumper_box(x, y, w, h, rows, to):
        f.area(x, y, w, h, "jumpers", rx=4)
        f.lines(x + w / 2, y + 15, rows, size=11, anchor="middle", gap=13, weight="bold", color=AREA["jumpers"][0])
        f.wire([(x + w, to), (x + w + 18, to)], CTRL, 2)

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
    f.text(450, 129, "CARDRD", size=11, color=CTRL, weight="bold")
    f.text(450, 159, "CARDWR", size=11, color=CTRL, weight="bold")
    f.dot(440, 135, CTRL)
    jumper_box(456, 184, 106, 36, ["JP3-JP6:", "BANKS, ROMEN"], 206)
    f.wire([(76, 244), (580, 244)], ADDR, 3)
    f.text(82, 236, "A20-A23", size=12, color=ADDR, weight="bold")

    # ---- -ACK out through the 7406 ----
    f.chip(800, 96, 130, 56, "decode", "U48  7406", None, "open collector", size=13)
    f.wire([(740, 125), (800, 125)], CTRL, 2.5)
    f.text(748, 119, "ACK", size=11, color=CTRL, weight="bold")
    f.wire([(865, 96), (865, 80), (90, 80), (90, 104), (76, 104)], CTRL, 2.5)
    f.text(300, 74, "-ACK: \"this card answers\" (pulls the shared line low)", size=12, color=CTRL, weight="bold")

    # ---- the bank decoder ----
    f.chip(800, 222, 130, 84, "decode", "U11", "74HCT138", "which bank?", size=13)
    f.wire([(740, 245), (800, 245)], CTRL, 2.5)
    f.text(746, 239, "RAMENN", size=11, color=CTRL, weight="bold")
    f.wire([(865, 332), (865, 306)], ADDR, 2.5)
    f.text(873, 330, "A21-A23 from the bus", size=11, color=ADDR)
    f.wire([(930, 268), (1010, 268)], CTRL, 4)
    f.text(936, 260, "bank selects", size=11, color=CTRL, weight="bold")
    f.text(936, 286, "BANK0_N-7_N", size=10, color=CTRL, weight="bold")
    f.wire([(740, 180), (1010, 180)], CTRL, 2.5)
    f.text(946, 174, "ROMCSN", size=11, color=CTRL, weight="bold")

    # ---- the chips ----
    f.chip(1010, 130, 200, 80, "rom", "U44-U47", "4 x SST39SF020A", "boot ROM, window 0 only", size=13)
    f.chip(1010, 240, 200, 420, "ram", "U12-U43", "32 x AS6C4008", "8 banks x 4 lanes", size=15)
    f.wire([(1110, 212), (1110, 238)], INK, 2, arrow="both")
    f.text(1102, 229, "MA, MD, -OE shared", size=11, anchor="end", color=MUTED)

    # ---- MWE: the strobes ----
    f.chip(600, 340, 140, 92, "strobes", "U3  GAL MWE", "ATF22V10C", "strobes", size=14)
    f.wire([(660, 260), (660, 340)], CTRL, 2.5)
    f.text(666, 290, "RAMWR", size=11, color=CTRL, weight="bold")
    stub(f, 600, 356, "BE0-BE3", CTRL, length=30, size=11)
    stub(f, 600, 386, "CLK", CTRL, length=30, size=11)
    f.wire([(440, 135), (440, 416), (600, 416)], CTRL, 2.5)
    f.text(448, 410, "CARDRD", size=11, color=CTRL, weight="bold")
    f.wire([(740, 370), (1010, 370)], CTRL, 3)
    f.text(750, 362, "WE0N-WE3N: each lane's -WE", size=12, color=CTRL, weight="bold")
    f.wire([(740, 414), (1010, 414)], CTRL, 3)
    f.text(750, 406, "RDOEN: every chip's -OE", size=12, color=CTRL, weight="bold")

    # ---- data path ----
    f.chip(280, 470, 150, 70, "buffers", "U7-U10", "4 x 74HCT245", "data, one per lane", size=13)
    f.wire([(76, 505), (280, 505)], DATA, 4, arrow="both")
    f.text(82, 497, "D0-D31", size=12, color=DATA, weight="bold")
    f.wire([(430, 505), (1010, 505)], DATA, 4, arrow="both")
    f.text(450, 497, "MD0-MD31: each lane's 8 lines to the chips of that lane", size=12, color=DATA, weight="bold")
    f.wire([(590, 260), (590, 300), (470, 300), (470, 452), (355, 452), (355, 470)], CTRL, 2.5)
    f.text(367, 446, "XOEN, DIRW", size=11, color=CTRL, weight="bold")

    # ---- address buffers ----
    f.chip(280, 580, 150, 70, "buffers", "U4-U6", "3 x 74HCT541", "address buffers", size=13)
    f.wire([(76, 615), (280, 615)], ADDR, 4)
    f.text(82, 607, "A2-A20", size=12, color=ADDR, weight="bold")
    f.wire([(430, 615), (1010, 615)], ADDR, 4)
    f.text(450, 607, "MA0-MA18: the same 19 lines to every chip (the ROM uses 18)", size=12, color=ADDR, weight="bold")

    f.legend(24, 712, [("wire", ADDR, "address"), ("wire", DATA, "data"), ("wire", CTRL, "control and selects"),
                       ("decode", "decode"), ("strobes", "strobes"), ("buffers", "buffers"), ("ram", "RAM"),
                       ("rom", "ROM"), ("jumpers", "jumpers")], size=12)
    f.save(out("block-diagram.svg"))


# ---------------------------------------------------------------------------------------------------------------
ADDR_EX = 0x0154_3210
FIELDS = [  # (high bit, low bit, name, fill, stroke)
    (31, 26, "must be 0", "#f3f4f6", "#9ca3af"),
    (25, 24, "window", LIGHTBLUE, ADDR),
    (23, 21, "bank", AREA["decode"][1], AREA["decode"][0]),
    (20, 2, "word in the bank: MA0-MA18", AREA["ram"][1], AREA["ram"][0]),
    (1, 0, "byte", "#ffffff", "#9ca3af"),
]


def address_fields():
    f = Figure(1180, 330, "The 32 address bits as the memory card cuts them, with 0x0154_3210 written out")
    f.title_block("How the card reads an address: 0x0154_3210",
                  "Bits 31 to 0, high bit at the left. Each field is used by a different part of the card.")
    x0, y, cw = 40, 112, 33
    for i in range(32):
        bit = 31 - i
        x = x0 + i * cw + (i // 4) * 4
        fld = next(F for F in FIELDS if F[1] <= bit <= F[0])
        dash = "4 3" if bit < 2 else None
        f.rect(x, y, cw - 3, 36, stroke=fld[4], fill=fld[3], rx=3, sw=1.8, dash=dash)
        v = (ADDR_EX >> bit) & 1
        f.text(x + (cw - 3) / 2, y + 25, str(v) if bit >= 2 else "-", size=16, anchor="middle", mono=True,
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
            ("A20-A2", "0x50C84", "the word inside the bank: the same byte number in each of the four chips",
             "the 74HCT541s, then every chip"),
            ("A1-A0", "", "not on the bus: the byte enables BE0-BE3 say which bytes", "")]
    for i, (bits, val, mean, who) in enumerate(rows):
        yy = 222 + i * 20
        f.text(40, yy, bits, size=12, mono=True, weight="bold", color=FIELDS[i][4])
        f.text(120, yy, val, size=12, mono=True, weight="bold")
        f.text(200, yy, mean, size=12)
        f.text(800, yy, who, size=12, color=MUTED)
    f.save(out("address-fields.svg"))


def address_walk():
    f = Figure(1200, 380, "The read of 0x0154_3210 followed through the memory card, step by step")
    f.title_block("Following a read of 0x0154_3210",
                  "On a card jumpered for window 1 with four banks fitted. Each step is drawn in its area's colour.")
    steps = [
        ("decode", "The window", "U1 MSEL", ["A31-A26 = 0, and", "A25-A24 = 01: window 1.", "The WIN jumpers say 1,",
                                            "so the cycle is for", "this card. -MRD is low:", "CARDRD goes high."]),
        ("decode", "The bank", "U2 MBANK", ["A23-A21 = 010: bank 2.", "BANKS = 3, and 2 is", "3 or below: fitted.",
                                           "Not window 0: not", "the ROM. ACK goes high,", "the 7406 pulls -ACK low."]),
        ("decode", "The chips", "U11 74HCT138", ["Bank 2 → BANK2_N low.", "Its four chips are", "selected:",
                                                "U20 (lane 0), U21,", "U22, U23 (lane 3)."]),
        ("buffers", "The word", "U4-U6 74HCT541", ["A20-A2 = 0x50C84 goes", "onto MA0-MA18: each", "of the four chips",
                                                  "looks at its own", "byte 0x50C84."]),
        ("strobes", "The data", "U3 MWE, U7-U10", ["A read: -OE low. Each", "chip puts out its byte;", "the 74HCT245s pass",
                                                  "them to D0-D31,", "one chip per lane."]),
    ]
    pw, gap, x0, y0 = 220, 14, 24, 76
    for i, (kind, title, who, words) in enumerate(steps):
        x = x0 + i * (pw + gap)
        col = AREA[kind][0]
        f.area(x, y0, pw, 240, kind, rx=8)
        f.badge(x + 24, y0 + 26, i + 1, col)
        f.text(x + 46, y0 + 32, title, size=16, weight="bold", color=col)
        f.rect(x + 10, y0 + 50, pw - 20, 28, stroke=RULE, fill=PAPER, rx=4, sw=1)
        f.text(x + pw / 2, y0 + 69, who, size=13, anchor="middle", mono=True, weight="bold")
        f.lines(x + 14, y0 + 108, words, size=13, gap=20)
        if i < 4:
            f.wire([(x + pw + 1, y0 + 120), (x + pw + gap - 1, y0 + 120)], INK, 2)
    f.text(24, 342, "Had the card only two banks (BANKS = 1), bank 2 would not be fitted: MBANK would not raise ACK, "
                    "nothing would answer,", size=12, color=MUTED)
    f.text(24, 360, "and the CPU would get a bus error.", size=12, color=MUTED)
    f.save(out("address-walk.svg"))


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
    f = Figure(1000, 560, "The six jumpers of the memory card, set for window 0's card with two banks and the boot ROM")
    f.title_block("The jumpers: window 0's card, two banks, the boot ROM",
                  "Drawn as they sit on the card standing in the machine: a column at the right-hand edge, near the "
                  "bottom.")
    setting = {"WIN0": 1, "WIN1": 1, "BANKS0": 0, "BANKS1": 1, "BANKS2": 1, "ROMEN": 0}
    meaning = {"WIN0": "window bit 0 = 0", "WIN1": "window bit 1 = 0", "BANKS0": "banks bit 0 = 1",
               "BANKS1": "banks bit 1 = 0", "BANKS2": "banks bit 2 = 0", "ROMEN": "open: this card has the ROM"}
    f.rect(170, 92, 170, 6 * 58 + 20, stroke=INK, fill="#f6f8fa", rx=6)
    f.text(255, 86, "the card's edge →", size=11, color=MUTED, anchor="middle")
    for i, name in enumerate(reversed(JUMPERS)):
        y = 130 + i * 58
        jp = 6 - i
        kind = "rom" if name == "ROMEN" else "jumpers"
        f.text(150, y + 5, "JP%d %s" % (jp, name), size=14, anchor="end", weight="bold", color=AREA[kind][0])
        two_pin(f, 240, y, setting[name])
        f.text(360, y - 2, "fitted: reads 0" if setting[name] else "open: reads 1", size=13, weight="bold",
               color=INK if setting[name] else MUTED)
        f.text(360, y + 15, meaning[name], size=12, color=MUTED)
    nx = 600
    f.area(nx, 100, 370, 130, "jumpers")
    f.lines(nx + 16, 126, [("WIN1, WIN0 = 0, 0: window 0", {"weight": "bold"}),
                           "BANKS2-0 = 0, 0, 1 = 1: two banks", "(the count is one less than the banks)",
                           ("ROMEN open: the ROM is on this card", {"weight": "bold"})], size=13, gap=22)
    f.area(nx, 250, 370, 128, "off")
    f.lines(nx + 16, 276, ["Each jumper joins its line to ground.", "When it is off, a 10k resistor in RN1",
                           "pulls the line up to +5 V. So a fitted", "jumper reads 0, an open one reads 1."],
            size=13, gap=22)
    f.text(24, 520, "On the board the six are JP1 to JP6, labelled on the silkscreen beside each one, with RN1 "
                    "(10k x 8) beside them, to their left.", size=12, color=MUTED)
    f.legend(24, 546, [("jumpers", "window and bank count"), ("rom", "the ROM jumper")], size=12)
    f.save(out("jumpers.svg"))


def jumper_examples():
    cases = [("Window 0, 2 banks (4 MiB), the ROM", (1, 1, 1, 1, 0, 0)),
             ("Window 0, 8 banks (16 MiB), the ROM", (1, 1, 0, 0, 0, 0)),
             ("Window 1, 4 banks (8 MiB)", (1, 0, 1, 0, 0, 1)),
             ("Window 3, 1 bank (2 MiB)", (0, 0, 1, 1, 1, 1))]
    f = Figure(1100, 120 + 62 * len(cases) + 40, "Four example cards and their jumper settings")
    f.title_block("Four example cards", "A black link is a fitted jumper (reads 0); bare pins are open (reads 1).")
    xs = [420 + i * 110 for i in range(6)]
    order = ["WIN1", "WIN0", "BANKS2", "BANKS1", "BANKS0", "ROMEN"]   # as the page's table
    for x, name in zip(xs, order):
        f.text(x + 11, 104, name, size=13, anchor="middle", weight="bold",
               color=AREA["rom" if name == "ROMEN" else "jumpers"][0])
    for r, (label, fit) in enumerate(cases):
        y = 140 + r * 62
        f.rect(16, y - 26, 1068, 54, stroke=RULE, fill="#fafafa" if r % 2 else PAPER, rx=4, sw=1)
        f.text(30, y + 5, label, size=14, weight="bold")
        for x, v in zip(xs, fit):
            two_pin(f, x, y, v)
    f.text(24, 120 + 62 * len(cases) + 22, "Every card on the bus needs its own window. Only window 0's card has "
                                          "ROMEN open; on every other card it is fitted.", size=12, color=MUTED)
    f.save(out("jumper-examples.svg"))


# ---------------------------------------------------------------------------------------------------------------
def timing(write):
    # time in half-cycles of CLK: 1 = 166.7 ns at 3 MHz; 0.66 = 110 ns, 0.84 = 140 ns, 1.2 = 200 ns
    if write:
        f = Figure(1100, 600, "A write to the memory card: one bus cycle")
        f.title_block("A write: one bus cycle, 333 ns at 3 MHz",
                      "CLK is high in the first half of the cycle, low in the second. A name starting with - is "
                      "active when low.")
    else:
        f = Figure(1100, 600, "A read from the memory card: one bus cycle")
        f.title_block("A read: one bus cycle, 333 ns at 3 MHz",
                      "CLK is high in the first half of the cycle, low in the second. A name starting with - is "
                      "active when low.")
    t = Timing(f, 24, 120, 330, row_h=52, name_w=190)
    t.steps(2, ["first half: 0-167 ns", "second half: 167-333 ns"], 104, 470)
    f.text(t.X(2.2), 96, "next", size=13, anchor="middle", color=MUTED, weight="bold")
    t.signal("CLK", [(0, 1, 1), (1, 2, 0), (2, 2.4, 1)], CTRL)
    t.signal("A2-A31, BE0-3", [(0, 0.66, "x"), (0.66, 2.1, "bus"), (2.1, 2.4, "x")], ADDR,
             note=("valid by ~110 ns: the MMU / data card translates first", 0.68))
    if write:
        t.signal("-MWR", [(0, 0.05, 1), (0.05, 2.05, 0), (2.05, 2.4, 1)], CTRL)
        t.signal("D0-D31", [(0, 0.2, "x"), (0.2, 2.12, "bus"), (2.12, 2.4, "x")], DATA,
                 note=("the CPU's data, from the start of the cycle", 0.22))
        t.signal("-ACK", [(0, 0.84, 1), (0.84, 2.1, 0), (2.1, 2.4, 1)], CTRL, note=("~30 ns of decoding", 0.86))
        t.signal("chip -WE", [(0, 1.04, 1), (1.04, 2.02, 0), (2.02, 2.4, 1)], CTRL,
                 note=("only for the enabled lanes", 1.06))
        f.wire([(t.X(2.02), 474), (t.X(2.02), 430)], CTRL, 2.5)
        f.lines(t.X(2.02) - 8, 492, ["the RAM stores the data here:", "-WE rises with CLK"], size=13, weight="bold",
                color=CTRL, anchor="end")
    else:
        t.signal("-MRD", [(0, 0.05, 1), (0.05, 2.05, 0), (2.05, 2.4, 1)], CTRL)
        t.signal("-ACK", [(0, 0.84, 1), (0.84, 2.1, 0), (2.1, 2.4, 1)], CTRL, note=("~30 ns of decoding", 0.86))
        t.signal("chip -OE", [(0, 0.84, 1), (0.84, 2.1, 0), (2.1, 2.4, 1)], CTRL)
        t.signal("D0-D31", [(0, 0.84, "z"), (0.84, 1.2, "x"), (1.2, 2.12, "bus"), (2.12, 2.4, "z")], DATA,
                 note=("the chips' data, on the bus by ~200 ns", 1.22))
        f.wire([(t.X(2), 474), (t.X(2), 430)], CTRL, 2.5)
        f.lines(t.X(2) - 8, 492, ["the CPU card takes the data here:", "the rising edge of CLK"], size=13,
                weight="bold", color=CTRL, anchor="end")
    f.text(24, 548, "Times are the design's, from the parts' datasheets and the simulation; the card has not been "
                    "built.", size=12, color=MUTED)
    t.key(24, 578)
    f.save(out("write-cycle.svg" if write else "read-cycle.svg"))


# ---------------------------------------------------------------------------------------------------------------
GROUPS = {
    "ram": ["U%d" % i for i in range(12, 44)],
    "rom": ["U44", "U45", "U46", "U47"],
    "decode": ["U1", "U2", "U11", "U48"],
    "strobes": ["U3"],
    "buffers": ["U4", "U5", "U6", "U7", "U8", "U9", "U10"],
    "jumpers": ["JP1", "JP2", "JP3", "JP4", "JP5", "JP6", "RN1"],
    "power": ["D1", "R1", "C49"],
}
TAG = {"U1": "U1 MSEL", "U2": "U2 MBANK", "U3": "U3 MWE", "D1": "D1 POWER"}
NO_TAG = {"R1", "JP2", "JP3", "JP4", "JP5"}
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
    """The KiCad render turned to stand connector down, each area outlined and tinted in its colour."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(RENDER).convert("RGBA")
    W, H = im.size
    # board mm -> pixels of the render as drawn (bus at the left): the board's green spans x 76-2248, y 29-2371
    # for 340 x 366.7 mm. The picture is then turned a quarter turn counter-clockwise: drawn (x, y) -> (y, W - x).
    def P(bx, by):
        x, y = 76 + 6.388 * bx, 29 + 6.387 * by
        return y, W - 1 - x
    im = im.rotate(90, expand=True)
    boxes = pad_boxes()
    over = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 24)
    hexrgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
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
            d.rounded_rectangle([l, t, r_, b], 8, fill=hexrgb(line) + (80,), outline=hexrgb(line) + (255,), width=5)
            if ref not in NO_TAG:
                tags.append(((l + r_) / 2, t, TAG_AT.get(ref, TAG.get(ref, ref)), line))
    im = Image.alpha_composite(im, over)
    d = ImageDraw.Draw(im)
    for cx, ty, text, line in tags:
        w = d.textlength(text, font=font)
        box = [cx - w / 2 - 6, ty + 6, cx + w / 2 + 6, ty + 36]
        d.rounded_rectangle(box, 5, fill=(255, 255, 255, 240), outline=hexrgb(line) + (255,), width=3)
        d.text((cx - w / 2, ty + 7), text, font=font, fill=(31, 35, 40, 255))
    # the bank and lane labels, outside the board
    lf = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 30)
    pad = 150
    sheet = Image.new("RGBA", (im.width + pad, im.height + pad), (255, 255, 255, 255))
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
    legend = [("ram", "RAM"), ("rom", "boot ROM"), ("decode", "decode"), ("strobes", "strobes"),
              ("buffers", "buffers"), ("jumpers", "jumpers, RN1"), ("power", "POWER LED, R1, C49")]
    cols, lh = 4, 52
    rows = (len(legend) + cols - 1) // cols
    full = Image.new("RGBA", (sheet.width, sheet.height + 30 + lh * rows), (255, 255, 255, 255))
    full.paste(sheet, (0, 0))
    d = ImageDraw.Draw(full)
    lf = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 30)
    for i, (k, t) in enumerate(legend):
        x = 30 + (i % cols) * (full.width - 30) / cols
        y = sheet.height + 24 + (i // cols) * lh
        d.rounded_rectangle([x, y, x + 34, y + 30], 5, fill=hexrgb(AREA[k][1]), outline=hexrgb(AREA[k][0]), width=4)
        d.text((x + 46, y), t, font=lf, fill=(31, 35, 40, 255))
    d.text((30, 20), "The bus connectors J1, J2, J3 are along the bottom edge.", font=lf, fill=(87, 96, 106, 255))
    full = full.convert("RGB")
    full.thumbnail((1200, 1400))
    clean = Image.new("RGB", full.size)                 # a fresh image: no text chunks or other metadata
    clean.putdata(list(full.getdata()))
    clean.save(out("render-tinted.png"), optimize=True)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    machine()
    memory_map()
    block_diagram()
    address_fields()
    address_walk()
    jumpers()
    jumper_examples()
    timing(False)
    timing(True)
    tinted_render()
