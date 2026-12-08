"""The figures of docs/video-card-how-it-works.md: the P32W video card, revision 2, drawn for a hobbyist or a builder
who has never seen the P32W.

    python3 tools/figures/video_figures.py          writes docs/images/video-card-*.svg and the tinted render

Every fact drawn here is from docs/video-card-acrtc.md (sections 4.1 to 4.6: the register page, the four-clock
cycle and its table of times, the interrupts, the PS/2 registers and flags), the netlist generators/card_video.py (the
parts and their jobs, KEPT_ICS and TEXT_A, the jumpers' order and nets, the 74LS145s' and the 74F138's wiring, the
dot path's nets) and the board hardware/video-card/kicad/video-card.kicad_pcb (the part positions are read from it).
The card is not built: the times are the design's.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cardfig import Figure, name_areas, Timing, AREA, RENDER as RENDER_LINE, ADDR, DATA, CTRL, INK, MUTED, RULE, PAPER  # noqa: E402
from p32machine import in_the_machine  # noqa: E402
import disk_figures  # noqa: E402  (its pad_boxes() reads any board's footprints)

# the card's eight areas and their colours (the key of the page's table in section 3)
name_areas(bus="violet", chip="teal", dots="pink", font="yellow", texta="brown", ps2="orange", irq="grey", jump="off",
           mark="off")

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(REPO, "docs", "images")
PCB = os.path.join(REPO, "hardware", "video-card", "kicad", "video-card.kicad_pcb")
RENDER = os.path.join(REPO, "hardware", "video-card", "kicad", "video-card-render-top.png")
HD = "#0e7490"          # the card's own data bus HD0-HD15 (the chip's data lines), drawn apart from the bus's data


def out(name): return os.path.join(OUT, "video-card-" + name)


def jumper(f, x, y, fitted):
    """Two pins, with the jumper's cap on them if fitted."""
    for dy in (0, 16):
        f.rect(x, y + dy, 12, 12, stroke=INK, fill="#d4a017", sw=1, rx=2)
    if fitted:
        f.rect(x - 4, y - 4, 20, 36, stroke=INK, fill=INK, sw=1, rx=3)


# ---------------------------------------------------------------------------------------------------------------
def machine():
    links = {1: [(CTRL, "out"), (CTRL, "in", "-IRQ4")],
             2: [(ADDR, "out"), (DATA, "both"), (CTRL, "both")],
             7: [(ADDR, "in"), (DATA, "both"), (CTRL, "both")]}
    in_the_machine(out("in-the-machine.svg"), "video-card", links,
                   "Where the video card sits in the machine",
                   "The video card answers the reads and writes addressed to its few registers, and asks for "
                   "interrupts. The picture's memory is on the card, not on the bus.",
                   notes=["The MMU/data card drives the address and the strobes; the video card (slot 7, one possible "
                          "place) carries the data both ways and answers with -ACK and -WAIT.",
                          "Its interrupt requests (level 4 by default) go to the CPU card, which drives the clock CLK "
                          "and reset. The monitor, keyboard and mouse plug into its front edge."])


# ---------------------------------------------------------------------------------------------------------------
def register_map():
    f = Figure(1200, 670, "The video card's registers: the top 256 bytes of its window, a row per 32-bit word")
    f.title_block("The registers: the top 256 bytes of the card's window",
                  "At the default jumpers, window 5: DF00 means 0xFFFF_DF00. A row is one 32-bit word; a column is one "
                  "byte lane.")
    x0, cw, rh, y0 = 150, 190, 50, 150
    for k in range(4):
        cx = x0 + (3 - k) * cw + cw / 2
        f.text(cx, y0 - 30, "+%d: lane %d" % (k, k), size=13, anchor="middle", weight="bold")
        f.text(cx, y0 - 12, "D%d-D%d" % (8 * k, 8 * k + 7), size=12, anchor="middle", color=MUTED, mono=True)

    def empty(y, lanes):
        for k in lanes:
            f.rect(x0 + (3 - k) * cw + 2, y + 2, cw - 4, rh - 4, stroke=RULE, fill=PAPER, sw=1, rx=4, dash="4 3")

    def cell(y, first, n, kind, a, b=None):
        xa = x0 + (3 - (first + n - 1)) * cw
        f.area(xa + 2, y + 2, n * cw - 4, rh - 4, kind, rx=4)
        if b:
            f.text(xa + n * cw / 2, y + 21, a, size=13, anchor="middle", weight="bold")
            f.text(xa + n * cw / 2, y + 39, b, size=12, anchor="middle", color=MUTED)
        else:
            f.text(xa + n * cw / 2, y + rh / 2 + 5, a, size=13, anchor="middle", weight="bold")

    rows = [("DF00", lambda y: (cell(y, 0, 2, "chip", "read: the chip's status", "write: its address register"),
                                empty(y, (2, 3))), "the chip: a halfword"),
            ("DF04", lambda y: (cell(y, 0, 2, "chip", "the register addressed,", "or the FIFOs (commands)"),
                                empty(y, (2, 3))), "the chip: a halfword"),
            ("DF08", lambda y: (cell(y, 0, 1, "ps2", "read: card status", "write: a PS/2 command"),
                                empty(y, (1, 2, 3))), "a byte"),
            ("DF0C", lambda y: (cell(y, 0, 1, "ps2", "read: PS/2 data", "(clears FULL)"),
                                empty(y, (1, 2, 3))), "a byte, read only")]
    y = y0
    for addr, draw, note in rows:
        f.text(x0 - 12, y + rh / 2 + 5, addr, size=14, anchor="end", mono=True, weight="bold")
        draw(y)
        f.text(x0 + 4 * cw + 14, y + rh / 2 + 5, note, size=13, color=MUTED)
        y += rh + 4
    f.rect(x0, y, 4 * cw, 26, stroke=RULE, fill="#f6f8fa", sw=1, rx=0, dash="4 3")
    f.text(x0 + 2 * cw, y + 18, "DF10-DFEF: nothing answers, a bus error", size=12, anchor="middle", color=MUTED,
           italic=True)
    y += 34
    f.text(x0 - 12, y + rh / 2 + 5, "DFF0", size=14, anchor="end", mono=True, weight="bold")
    cell(y, 0, 1, "irq", "ID: 3")
    cell(y, 1, 1, "irq", "revision: 2")
    empty(y, (2, 3))
    f.text(x0 + 4 * cw + 14, y + rh / 2 + 5, "every device card has these", size=13, color=MUTED)
    y += rh + 4
    f.text(x0 - 12, y + rh / 2 + 5, "DFF4", size=14, anchor="end", mono=True, weight="bold")
    cell(y, 0, 4, "irq", "the interrupt status: bit 0 PS/2, bit 1 the chip")
    f.text(x0 + 4 * cw + 14, y + rh / 2 + 5, "a word", size=13, color=MUTED)
    y += rh + 30
    f.lines(24, y, ["The chip's 16 data lines are wired to lanes 0 and 1, so each of its two registers is one "
                    "halfword access: four bus clocks, three of them wait states.",
                    "The card's own registers answer in one clock, but a PS/2 command (a write of DF08) takes two.",
                    "Any other address in the page, or a valid address at the wrong size, gets no -ACK: a bus "
                    "error. So does a write to DF0C."], size=13, gap=21)
    f.legend(24, y + 90, [("chip", "the chip (the ACRTC)"), ("ps2", "the PS/2 section"),
                          ("irq", "ID, interrupt status")], size=13)
    f.save(out("register-map.svg"))


# ---------------------------------------------------------------------------------------------------------------
def block_diagram():
    f = Figure(1320, 990, "Block diagram of the P32W video card: the bus at the bottom, the bus side and the chip in "
                          "the middle, the dot path and the front edge at the top")
    f.title_block("The video card: block diagram",
                  "Drawn as the card stands: the bus connectors at the bottom, the front edge with the VGA and PS/2 "
                  "sockets at the top.")
    f.rect(24, 76, 1272, 34, stroke=INK, fill="#f6f8fa", sw=1.5, rx=4)
    f.text(660, 99, "the front edge: the POWER lamp, the RAM jumper, VGA (DE-15), KEYBOARD and MOUSE (mini-DIN-6), "
                    "the ATmega's programming header", size=13, anchor="middle", weight="bold")
    # the dot path, under the VGA socket
    f.chip(560, 170, 380, 110, "dots", "the dot path", "U16 25.175 MHz, U17 the dot counter, U36-U38 74F299,",
           "U39, U40 the colour register; the gates; R, G, B resistors", size=13)
    f.wire([(750, 168), (750, 112)], AREA["dots"][0], 3)
    f.text(758, 146, "R, G, B, HSYNC, VSYNC", size=11, color=AREA["dots"][0], weight="bold")
    # the PS/2 section, under its sockets
    f.chip(1000, 170, 290, 110, "ps2", "the PS/2 section", "U51 ATmega328P, U52 data register,",
           "U53 command register, U54 FULL, BUSY", size=13)
    f.wire([(1145, 168), (1145, 112)], AREA["ps2"][0], 3, arrow="both")
    f.text(1153, 146, "keyboard, mouse", size=11, color=AREA["ps2"][0], weight="bold")
    # the font, text method A
    f.chip(330, 170, 200, 110, "font", "the font", "U34 27C256; U35 puts", "its byte on the word", size=13)
    f.chip(40, 170, 260, 110, "texta", "text method A", "U43-U50: eight sockets, its own", "character ROM; empty for now",
           size=13)
    # the chip and its memory
    f.chip(40, 340, 300, 130, "chip", "U15 HD63484 ACRTC", "the chip: screen timing,", "drawing, memory cycles",
           size=13)
    f.chip(400, 340, 540, 130, "chip", "the frame buffer", "U28, U29 74ACT573 address latches; U30, U31 RAMs,",
           "128K x 8 each; U32, U33 74ACT245 to the chip", size=13)
    f.wire([(342, 420), (398, 420)], AREA["chip"][0], 4, arrow="both")
    f.text(370, 412, "MAD", size=11, color=AREA["chip"][0], weight="bold", anchor="middle")
    f.wire([(760, 338), (760, 282)], AREA["chip"][0], 4, arrow="end")
    f.text(768, 318, "16-bit words to show", size=11, color=AREA["chip"][0], weight="bold")
    f.wire([(500, 282), (500, 338)], AREA["font"][0], 3, arrow="end")
    f.text(508, 330, "character shapes", size=11, color=AREA["font"][0], weight="bold")
    f.wire([(190, 338), (190, 282)], AREA["chip"][0], 3, arrow="end")
    f.text(198, 318, "a character screen", size=11, color=AREA["chip"][0], weight="bold")
    f.wire([(320, 338), (320, 304), (580, 304), (580, 282)], CTRL, 2.5, arrow="both")
    f.text(334, 298, "HSYNC, VSYNC; 2CLK", size=11, color=CTRL, weight="bold")
    # the card's own data bus HD
    HY = 540
    f.wire([(40, HY), (1290, HY)], HD, 6, arrow=None)
    f.text(240, HY - 10, "the card's data bus HD0-HD15: the chip's data lines", size=13, color=HD, weight="bold")
    f.wire([(190, 472), (190, HY - 4)], HD, 3, arrow="both")
    f.wire([(1060, 282), (1060, HY - 4)], HD, 3, arrow="both")
    f.text(1052, 500, "PS/2 data, command", size=11, color=HD, weight="bold", anchor="end")
    # the bus side
    f.chip(40, 600, 540, 130, "bus", "the bus side", "U1-U14: buffers, 2 x 74HCT688,",
           "GALs VSEL, VDEC, VWT, VRD; U9 makes CS; U10, U11", size=13)
    f.wire([(500, HY + 4), (500, 598)], HD, 3, arrow="both")
    f.text(508, 576, "lanes 0, 1", size=11, color=HD, weight="bold")
    f.wire([(70, 598), (70, 472)], CTRL, 2.5, arrow="end")
    f.text(78, 590, "CS, RS, R/W", size=11, color=CTRL, weight="bold")
    f.wire([(560, 598), (560, 572), (1140, 572), (1140, 282)], CTRL, 2.5, arrow="end")
    f.text(1148, 466, "the PS/2 strobes", size=11, color=CTRL, weight="bold")
    # the jumpers and the interrupts
    f.chip(640, 600, 200, 130, "jump", "the jumpers", "JP1-JP10: the window,", "the levels, TEXT", size=13)
    f.chip(900, 600, 390, 130, "irq", "the interrupts", "U55, U56 74LS145, U57 74F138,", "U58 GAL VINT: tells VRD the device", size=13)
    f.wire([(638, 690), (582, 690)], CTRL, 2.5, arrow="end")
    f.text(610, 680, "window", size=11, color=CTRL, weight="bold", anchor="middle")
    f.wire([(842, 690), (898, 690)], CTRL, 2.5, arrow="end")
    f.text(870, 680, "levels", size=11, color=CTRL, weight="bold", anchor="middle")
    f.wire([(150, 472), (150, 504), (1000, 504), (1000, 598)], CTRL, 2.5, arrow="end")
    f.text(470, 498, "the chip's IRQ", size=11, color=CTRL, weight="bold", anchor="middle")
    f.wire([(1270, 282), (1270, 598)], CTRL, 2.5, arrow="end")
    f.text(1262, 330, "FULL", size=11, color=CTRL, weight="bold", anchor="end")
    # the bus
    AY, DY, KY = 800, 822, 844
    f.wire([(120, 774), (120, 732)], ADDR, 3)
    f.text(128, 772, "A2-A31, BE0-BE3", size=11, color=ADDR, weight="bold")
    f.wire([(250, 732), (250, 768)], DATA, 3, arrow="both")
    f.lines(258, 750, ["D0-D15; zeros on", "D16-D31 (U12, U13)"], size=11, color=DATA, weight="bold")
    f.wire([(392, 774), (392, 732)], CTRL, 3, arrow="end")
    f.lines(400, 750, ["-MRD, -MWR, -IACK,", "CLK, -CLK, -RES"], size=11, color=CTRL, weight="bold")
    f.wire([(530, 732), (530, 768)], CTRL, 3)
    f.text(538, 760, "-ACK, -WAIT", size=11, color=CTRL, weight="bold")
    f.wire([(1090, 732), (1090, 768)], CTRL, 3)
    f.text(1098, 760, "-IRQ0-7", size=11, color=CTRL, weight="bold")
    f.wire([(1190, 774), (1190, 732)], CTRL, 3, arrow="end")
    f.text(1198, 760, "-IACK, A4-A2", size=11, color=CTRL, weight="bold")
    f.rect(24, 776, 1272, 80, stroke=INK, fill="#f6f8fa", sw=1.5, rx=4)
    for y, c, label in ((AY, ADDR, "the address, BE0-BE3"), (DY, DATA, "the data D0-D31"),
                        (KY, CTRL, "the strobes, CLK, -CLK, -RES, -ACK, -WAIT, -IRQ0-7, -IACK")):
        f.path("M%g,%g L%g,%g" % (34, y, 1286, y), c, 2.5)
        f.text(1280, y - 5, label, size=11, color=c, weight="bold", anchor="end")
    f.text(660, 894, "J1, J2: the bus (J3 brings only power in this slot)", size=14, anchor="middle", weight="bold")
    f.legend(24, 930, [("wire", ADDR, "address"), ("wire", DATA, "data"), ("wire", CTRL, "control"),
                       ("wire", HD, "the card's data bus")], size=12)
    f.legend(24, 962, [("bus", "bus side"), ("chip", "the chip and its memory"), ("dots", "dot path"),
                       ("font", "font"), ("texta", "text method A"), ("ps2", "PS/2"), ("irq", "interrupts"),
                       ("jump", "jumpers")], size=12)
    f.save(out("block-diagram.svg"))


# ---------------------------------------------------------------------------------------------------------------
def chip_access():
    """A read of the chip over four clocks, in half clocks of 167 ns at 3 MHz; a write's CS drawn below it."""
    f = Figure(1280, 900, "A read of the chip on the video card: four clocks, three of them wait states")
    f.title_block("An access to the chip takes four clocks: 1.33 µs at 3 MHz",
                  "A halfword read of DF04, with a write's CS beneath. Design figures; the card is not built. Edges marked 'after the decode' "
                  "are drawn, not timed.")
    T = lambda ns: ns / 333.3
    t = Timing(f, 24, 150, 230, row_h=54, name_w=170)
    t.steps(4, [""] * 4, 140, 740)
    for k in range(4):
        f.text((t.X(k) + t.X(k + 1)) / 2, 122, "clock %d" % (k + 1) + ("" if k == 3 else ": a wait"), size=13,
               anchor="middle", weight="bold")
    a = T(110)          # the MMU/data card's address and strobe on the bus (its load-timing picture)
    dec = a + 0.15      # after the decode: drawn, not timed
    clk = [(-0.15, 0, 0)] + [(k + h * 0.5, k + h * 0.5 + 0.5, 1 - h) for k in range(4) for h in (0, 1)] + [(4, 4.15, 1)]
    t.signal("CLK", clk, CTRL)
    t.signal("A, -MRD", [(-0.15, a, "x"), (a, 4.03, "bus"), (4.03, 4.15, "x")], ADDR,
             note=("from the MMU/data card", a + 0.03))
    t.signal("-ACK", [(-0.15, dec, 1), (dec, 4.04, 0), (4.04, 4.15, 1)], CTRL, note=("after the decode", dec + 0.03))
    t.signal("-WAIT", [(-0.15, dec, 1), (dec, 3.03, 0), (3.03, 4.15, 1)], CTRL,
             note=("low in clocks 1-3: three waits", dec + 0.03))
    t.signal("RS, R/W", [(-0.15, 1.03, "x"), (1.03, 4.15, "bus")], CTRL,
             note=("held from the end of clock 1 until a clock after the cycle", 1.06))
    t.signal("CS", [(-0.15, 1.53, 1), (1.53, 4.03, 0), (4.03, 4.15, 1)], CTRL,
             note=("a read: low from mid clock 2 until RUN clears it at the end, 833 ns", 1.56))
    t.signal("CS, a write", [(-0.15, 1.53, 1), (1.53, 3.53, 0), (3.53, 4.15, 1)], CTRL,
             note=("a write: high from mid clock 4, 667 ns", 1.56))
    t.signal("HD0-15", [(-0.15, 1.55, "z"), (1.55, 1.5 + T(358), "x"), (1.5 + T(358), 4.06, "bus"), (4.06, 4.15, "z")],
             HD, note=("the chip's data valid within 358 ns of CS falling", 1.58), label_color=HD)
    t.signal("D0-D15", [(-0.15, 1.57, "z"), (1.57, 1.55 + T(358), "x"), (1.55 + T(358), 4.08, "bus"),
                        (4.08, 4.15, "z")], DATA, note=("lanes 0, 1: the buffers open from mid clock 2", 1.6))
    f.wire([(t.X(4), 600), (t.X(4), 726)], INK, 1.5, dash="3 3", arrow=None)
    f.text(t.X(4) - 6, 738, "the MMU/data card takes the data", size=12, color=INK, weight="bold", anchor="end")
    # the chip's own clock, not in step
    y2 = 670
    f.text(24, y2 + 5, "the chip's 2CLK", size=13, color=MUTED, weight="bold", mono=True)
    per = T(158.9)
    x = 0.21
    pts = []
    while x < 4.15:
        pts.append((x, min(x + per / 2, 4.15)))
        x += per
    for p, q in pts:
        f.path("M%g,%g L%g,%g L%g,%g L%g,%g" % (t.X(p), y2 + 10, t.X(p), y2 - 6, t.X(q), y2 - 6, t.X(q), y2 + 10),
               MUTED, 1.2)
    f.text(t.X(0), y2 + 30, "6.294 MHz, a quarter of the dot clock: it has no fixed relation to CLK, so the "
                            "chip may see CS fall anywhere in its own cycle.", size=12, color=MUTED, italic=True)
    for k in range(5):
        xx = t.X(k)
        f.path("M%g,%g L%g,%g" % (xx, 748, xx, 756), INK, 1.5)
        f.text(xx, 772, ["0", "333", "667", "1000", "1333 ns"][k], size=12, anchor="middle")
    f.lines(24, 806, ["The chip asks for CS low at least 477 ns, and gives its read data up to 358 ns after CS falls. "
                      "At 4 MHz a write's CS is 500 ns, the tightest figure.",
                      "CS comes from a flip-flop clocked by -CLK (the middle of each clock), never from gates: it cannot flicker while an "
                      "address settles. RUN, a register of GAL VWT, clears it as clock 4 ends."], size=13, gap=20)
    t.key(24, 870)
    f.save(out("chip-access.svg"))


# ---------------------------------------------------------------------------------------------------------------
def dot_path():
    f = Figure(1300, 720, "The dot path on the video card: the chip's memory read out a 16-bit word at a time, shifted "
                          "out a dot at a time to the VGA socket")
    f.title_block("How the picture is made: a word from memory, sixteen dots",
                  "The chip owns the frame buffer. In each of its memory cycles it reads a word to show, or works on a "
                  "drawing.")
    # the chip and the memory
    f.chip(40, 110, 260, 130, "chip", "U15 the ACRTC", "screen addresses, with", "drawing in the gaps", size=13)
    f.chip(380, 110, 230, 130, "chip", "U28, U29", "74ACT573: hold the", "address (VA0-VA15)", size=13)
    f.wire([(302, 160), (378, 160)], ADDR, 3)
    f.text(340, 150, "MA, MAD", size=11, color=ADDR, weight="bold", anchor="middle")
    f.chip(690, 110, 260, 130, "chip", "U30, U31: two RAMs", "128K x 8 each: the frame", "buffer, 128K words", size=13)
    f.wire([(612, 175), (688, 175)], ADDR, 3)
    f.chip(1030, 110, 230, 130, "chip", "U32, U33", "74ACT245: the word to", "the chip when it draws", size=13)
    f.wire([(952, 160), (1028, 160)], DATA, 3, arrow="both")
    f.wire([(1145, 108), (1145, 90), (170, 90), (170, 108)], DATA, 2.5, arrow="end")
    f.text(660, 84, "a drawing cycle: the word goes to the chip (MAD), and back changed", size=11, color=DATA,
           weight="bold", anchor="middle")
    f.chip(760, 270, 240, 80, "font", "U34 the font, U35", "where MA19 is high: a", "character's shape", size=13)
    f.wire([(880, 268), (880, 242)], DATA, 3, arrow="end")
    # the shift registers
    f.chip(380, 430, 260, 120, "dots", "U36, U37: 74F299", "the word loaded once, then", "shifted out a dot a clock", size=13)
    f.wire([(720, 242), (720, 410), (510, 410), (510, 428)], DATA, 3)
    f.text(712, 404, "DL0-7, DH0-7: the word read to show", size=11, color=DATA, weight="bold", anchor="end")
    f.chip(40, 430, 260, 120, "dots", "U16 25.175 MHz", "U17 74F163: counts the dots,", "makes the chip's 2CLK", size=13)
    f.wire([(302, 490), (378, 490)], CTRL, 2.5)
    f.text(340, 480, "the dot clock", size=11, color=CTRL, weight="bold", anchor="middle")
    f.wire([(130, 428), (130, 242)], CTRL, 2.5)
    f.text(138, 340, "2CLK = dot clock / 4", size=11, color=CTRL, weight="bold")
    f.chip(720, 430, 230, 120, "dots", "U38, U41", "the dot delayed to line up,", "then gated by colour", size=13)
    f.wire([(642, 490), (718, 490)], DATA, 3)
    f.text(680, 480, "a dot", size=11, color=DATA, weight="bold", anchor="middle")
    f.chip(720, 590, 230, 90, "dots", "U39, U40", "the colour register: which", "of R, G, B light; sync polarity", size=13)
    f.wire([(835, 588), (835, 552)], CTRL, 2.5)
    f.chip(1030, 430, 230, 120, "dots", "J4: VGA (DE-15)", "R, G, B through 470 ohms;", "HSYNC, VSYNC through 68 ohms",
           size=13)
    f.wire([(952, 490), (1028, 490)], DATA, 3)
    f.text(990, 480, "R G B", size=11, color=DATA, weight="bold", anchor="middle")
    f.wire([(250, 242), (250, 380), (1180, 380), (1180, 428)], CTRL, 2.5)
    f.text(1010, 374, "HSYNC, VSYNC (U42 sets their polarity)", size=11, color=CTRL, weight="bold")
    f.lines(24, 612, ["One screen is 640 x 480 dots,", "one bit a dot: 19,200 words.", "The RAMs have room for six;",
                      "in use: one, and the font's", "eight pictures below it."], size=13, gap=19)
    f.lines(380, 612, ["25.175 million dots a second:", "a word every 16 dots,", "four of the chip's cycles."],
            size=13, gap=19)
    f.legend(24, 706, [("wire", ADDR, "address"), ("wire", DATA, "data, dots"), ("wire", CTRL, "clocks, syncs"),
                       ("chip", "the chip and its memory"), ("font", "font"), ("dots", "dot path")], size=12)
    f.save(out("dot-path.svg"))


# ---------------------------------------------------------------------------------------------------------------
def ps2():
    f = Figure(1280, 560, "The PS/2 section of the video card: two registers and two flags between the P32W and the "
                          "ATmega")
    f.title_block("The keyboard and the mouse: two registers, two flags",
                  "The ATmega never touches the P32W's bus. Each side leaves a byte in a register and sets a flag; the "
                  "other side takes it and clears the flag.")
    f.chip(40, 140, 250, 300, "bus", "the P32W", "through the bus side:", "reads DF0C, writes DF08", size=13)
    f.chip(990, 140, 250, 300, "ps2", "U51 ATmega328P", "16 MHz; firmware from", "the YACC1 design", size=13)
    # the data register and FULL
    f.chip(440, 130, 360, 90, "ps2", "U52 the data register", "74HCT574: holds the byte", "the ATmega leaves", size=13)
    f.wire([(988, 175), (802, 175)], DATA, 3)
    f.text(895, 166, "a byte; LDDATA", size=11, color=DATA, weight="bold", anchor="middle")
    f.wire([(438, 175), (292, 175)], DATA, 3)
    f.text(365, 166, "read DF0C", size=11, color=DATA, weight="bold", anchor="middle")
    f.rect(602, 250, 36, 36, stroke=INK, fill="#fbbf24", sw=2, rx=3)
    f.text(650, 266, "FULL (U54, a flip-flop)", size=14, weight="bold")
    f.text(650, 284, "set by the load; cleared a clock after DF0C is read", size=12, color=MUTED)
    f.wire([(988, 250), (640, 250)], CTRL, 2.5, arrow="end")
    f.text(900, 244, "sets", size=11, color=CTRL, weight="bold")
    f.wire([(292, 250), (600, 250)], CTRL, 2.5, arrow="end")
    f.text(330, 244, "clears", size=11, color=CTRL, weight="bold")
    # the command register and BUSY
    f.chip(440, 330, 360, 90, "ps2", "U53 the command register", "74HCT574: holds a command", "for the ATmega", size=13)
    f.wire([(292, 375), (438, 375)], DATA, 3)
    f.text(365, 366, "write DF08", size=11, color=DATA, weight="bold", anchor="middle")
    f.wire([(802, 375), (988, 375)], DATA, 3)
    f.text(895, 366, "-RDCMD", size=11, color=DATA, weight="bold", anchor="middle")
    f.rect(602, 450, 36, 36, stroke=INK, fill="#fbbf24", sw=2, rx=3)
    f.text(650, 466, "BUSY (U54, a flip-flop)", size=14, weight="bold")
    f.text(650, 484, "set when the P32W writes a command; cleared when the ATmega reads it", size=12, color=MUTED)
    f.wire([(292, 450), (600, 450)], CTRL, 2.5, arrow="end")
    f.text(330, 444, "sets", size=11, color=CTRL, weight="bold")
    f.wire([(988, 450), (640, 450)], CTRL, 2.5, arrow="end")
    f.text(900, 444, "clears", size=11, color=CTRL, weight="bold")
    f.text(24, 530, "Software reads DF0C only while FULL is set, and writes DF08 only while BUSY is clear. Both flags "
                    "are in card status, DF08 (bits 0 and 2); U54, a 74HCT74, holds them.", size=13)
    f.save(out("ps2.svg"))


# ---------------------------------------------------------------------------------------------------------------
def interrupts():
    f = Figure(1280, 830, "Interrupts on the video card: two devices, each with its own level; the acknowledge cycle "
                          "returns a vector naming the device")
    f.title_block("Interrupts: two devices, a level and a vector each",
                  "Above: asking. Below: the acknowledge cycle, in which the card says which device asked. At the "
                  "default jumpers: window 5, both on level 4.")
    for d, (kind, name, asks, jp) in enumerate((("ps2", "device 0: PS/2", "FULL, with the ATmega's interrupts on",
                                                 ("JP6 PL2", "JP5 PL1", "JP4 PL0")),
                                                ("chip", "device 1: the chip", "its IRQ pin, for the events software enabled",
                                                 ("JP9 CL2", "JP8 CL1", "JP7 CL0")))):
        y = 100 + d * 200
        f.area(40, y, 300, 60, kind, rx=4)
        f.text(190, y + 25, name, size=13, anchor="middle", weight="bold")
        f.text(190, y + 45, asks, size=11, anchor="middle", color=MUTED)
        f.wire([(340, y + 30), (598, y + 30)], CTRL, 2.5)
        f.text(360, y + 22, "D: 0 while asking", size=12, color=CTRL, weight="bold")
        f.chip(600, y, 170, 170, "irq", "U%d 74LS145" % (55 + d), "a decoder with", "open-collector outputs", size=13)
        for i, (lab, fit, pin) in enumerate(zip(jp, (False, True, True), "CBA")):
            yy = y + 72 + i * 42
            jumper(f, 540, yy - 14, fit)
            f.text(530, yy + 5, lab, size=11, anchor="end", mono=True)
            f.wire([(556, yy), (598, yy)], CTRL, 1.5)
            f.text(577, yy - 5, pin, size=11, color=CTRL, weight="bold", anchor="middle")
    f.wire([(772, 185), (880, 185), (880, 285)], CTRL, 2.5, arrow=None)
    f.wire([(772, 385), (880, 385), (880, 285), (940, 285)], CTRL, 2.5)
    f.text(950, 290, "-IRQ4: the line the jumpers choose", size=13, color=CTRL, weight="bold")
    f.lines(950, 326, ["Level 4 is CBA = 100: A and B fitted (0),", "C open (1). While a device is not asking,",
                       "its D is 1: code 12 here, no output.", "At levels 0 and 1 the code is 8 or 9,",
                       "outputs that are not connected."], size=12, color=MUTED)
    # the acknowledge
    y = 530
    f.text(24, y - 14, "Who is it? The acknowledge cycle for level 4", size=15, weight="bold")
    steps = [("irq", "U57 74F138", "-IACK low, A4-A2 = 4:", "line 4 of 8 goes low"),
             ("irq", "U58 GAL VINT", "which device asks on", "that level, by its jumpers"),
             ("bus", "U14 GAL VRD", "the vector on HD0-HD7:", "window x 16 + device"),
             ("bus", "U10, lane 0's buffer", "the vector on D0-D7;", "-ACK from VDEC")]
    for i, (k, a, b, c) in enumerate(steps):
        x = 40 + i * 306
        f.chip(x, y + 10, 260, 100, k, a, b, c, size=13)
        f.badge(x + 14, y + 24, i + 1, INK, r=11)
        if i:
            f.wire([(x - 44, y + 60), (x - 2, y + 60)], CTRL if i < 3 else DATA, 2.5)
    f.text(24, y + 150, "The keyboard asking, at the default jumpers: the vector is 5 x 16 + 0 = 0x50 (the chip: 0x51), "
                        "and the CPU's CAUSE register becomes 0x8000_5004.", size=13)
    f.text(24, y + 172, "If both ask on the same level, the card answers for the lower-numbered device, PS/2.", size=13)
    sy = y + 216
    f.text(24, sy, "The interrupt status register, DFF4", size=15, weight="bold")
    for b, (k, name) in enumerate((("ps2", "PS/2"), ("chip", "the chip"))):
        x = 40 + (1 - b) * 150
        f.area(x, sy + 18, 140, 50, k, rx=4)
        f.text(x + 70, sy + 40, "bit %d" % b, size=12, anchor="middle", color=MUTED)
        f.text(x + 70, sy + 58, name, size=13, anchor="middle", weight="bold")
    f.text(360, sy + 48, "Bits 2 to 31 read 0.", size=13)
    f.save(out("interrupts.svg"))


# ---------------------------------------------------------------------------------------------------------------
def jumpers():
    f = Figure(1180, 430, "The video card's eleven jumpers at their defaults: the window, two interrupt levels, TEXT "
                          "and the RAM size")
    f.title_block("The jumpers, at their defaults",
                  "Fitted reads 0, open reads 1. JP1-JP10 are in a row low on the right-hand edge as the card stands, "
                  "JP1 nearest the bus; JP11 is at the front edge.")
    x, y = 40, 150
    for name, value, jp, names in (("the window", 5, 1, ["WIN0", "WIN1", "WIN2"]),
                                   ("PS/2's level", 4, 4, ["PL0", "PL1", "PL2"]),
                                   ("the chip's level", 4, 7, ["CL0", "CL1", "CL2"])):
        f.area(x - 10, y - 40, 200, 200, "jump", rx=6)
        f.text(x + 90, y - 18, name, size=13, anchor="middle", weight="bold")
        for b in range(3):
            jx = x + 20 + (2 - b) * 56
            fitted = not (value >> b & 1)
            jumper(f, jx + 6, y + 10, fitted)
            f.text(jx + 12, y + 64, "JP%d" % (jp + b), size=11, anchor="middle", mono=True)
            f.text(jx + 12, y + 82, names[b], size=11, anchor="middle", color=MUTED, mono=True)
            f.text(jx + 12, y + 104, "1" if value >> b & 1 else "0", size=15, anchor="middle", mono=True,
                   weight="bold")
        f.text(x + 90, y + 140, ("window %d" if jp == 1 else "level %d") % value, size=14, anchor="middle",
               weight="bold")
        x += 230
    # TEXT
    f.area(x - 10, y - 40, 110, 200, "jump", rx=6)
    f.text(x + 45, y - 18, "TEXT", size=13, anchor="middle", weight="bold")
    jumper(f, x + 39, y + 10, False)
    f.text(x + 45, y + 64, "JP10", size=11, anchor="middle", mono=True)
    f.text(x + 45, y + 104, "1", size=15, anchor="middle", mono=True, weight="bold")
    f.lines(x + 45, y + 130, ["open: method A", "not fitted"], size=12, anchor="middle")
    x += 140
    # the RAM jumper
    f.area(x - 10, y - 40, 140, 200, "jump", rx=6)
    f.text(x + 60, y - 18, "the RAM size", size=13, anchor="middle", weight="bold")
    for i in range(3):
        f.rect(x + 54, y + 4 + i * 18, 12, 12, stroke=INK, fill="#d4a017", sw=1, rx=2)
        f.text(x + 46, y + 14 + i * 18, str(i + 1), size=11, anchor="end", mono=True)
    f.rect(x + 50, y, 20, 36, stroke=INK, fill=INK, sw=1, rx=3)
    f.text(x + 60, y + 82, "JP11", size=11, anchor="middle", mono=True)
    f.lines(x + 60, y + 110, ["1-2: 128K RAMs", "(2-3: 512K)"], size=12, anchor="middle")
    f.lines(24, 380, ["Drawn with bit 2 on the left, as a binary number is written (on the board JP1 is nearest the bus). Window 5 is 101: WIN1 fitted, WIN0 and WIN2 open. "
                      "Level 4 is 100: bits 0 and 1 fitted, bit 2 open.",
                      "No other card may use the same window, or the same level; the card's own two devices may share one level."], size=13, gap=20)
    f.save(out("jumpers.svg"))


# ---------------------------------------------------------------------------------------------------------------
def key_press():
    f = Figure(1300, 566, "A key press on the video card, from the keyboard to the console: six steps")
    f.title_block("A key press reaches the console",
                  "Section 11's example at the default jumpers: the user presses A; the kernel echoes a.")
    steps = [("ps2", "1. the key", ["the ATmega makes", "0x61 ('a'), loads", "the data register: FULL"]),
             ("irq", "2. the request", ["FULL set: U55", "pulls -IRQ4 low"]),
             ("irq", "3. acknowledge", ["-IACK, A4-A2 = 4:", "the card gives the", "vector 0x50"]),
             ("ps2", "4. the read", ["the handler reads", "DF0C: 0x61; FULL", "clears: -IRQ4 let go"]),
             ("chip", "5. the echo", ["about 20 words: the", "cursor off, AGCPY,", "the cursor back"]),
             ("chip", "6. FIFO empty", ["words still wait: the", "chip asks, vector", "0x51; eight more"])]
    w, g = 186, 22
    for i, (k, head, rows) in enumerate(steps):
        x = 30 + i * (w + g)
        f.area(x, 110, w, 130, k, rx=6)
        f.text(x + w / 2, 138, head, size=14, anchor="middle", weight="bold")
        f.lines(x + w / 2, 168, rows, size=12, anchor="middle", gap=19)
        if i:
            f.wire([(x - g + 2, 175), (x - 2, 175)], INK, 2.5)
    f.text(30, 290, "On the bus", size=15, weight="bold")
    rows = [("step 3", "an acknowledge cycle: one clock", "-IACK low, A4-A2 = 4; the card puts 0x50 on D0-D7 and "
                                                           "pulls -ACK"),
            ("step 4", "a byte read of 0xFFFF_DF0C: one clock", "the byte 0x61 on D0-D7; FULL clears a clock later"),
            ("step 5", "DF00 = 0, a status read of DF00, eight halfword writes of DF04",
             "each a four-clock chip access, three clocks of it waits: ten of them, 40 clocks, 13.3 µs at 3 MHz"),
            ("step 6", "DF00 = CCR, DF04 = the interrupt mask",
             "the chip's \"write FIFO empty\" interrupt on while words wait in the kernel, off again when none do")]
    for i, (a, b, c) in enumerate(rows):
        y = 322 + i * 50
        f.text(30, y, a, size=13, weight="bold", mono=True)
        f.text(120, y, b, size=13, weight="bold")
        f.text(120, y + 20, c, size=12, color=MUTED)
    f.legend(30, 544, [("ps2", "the PS/2 section"), ("irq", "interrupts"), ("chip", "the chip")], size=12)
    f.save(out("key-press.svg"))


# ---------------------------------------------------------------------------------------------------------------
U = lambda a, b: ["U%d" % i for i in range(a, b + 1)]
GROUPS = {
    "bus": U(1, 14),
    "chip": ["U15"] + U(28, 33),
    "dots": U(16, 27) + U(36, 42) + ["J4"],
    "font": ["U34", "U35"],
    "texta": U(43, 50),
    "ps2": U(51, 54) + ["Y1", "J5", "J6", "J7"],
    "irq": U(55, 58),
    "jump": ["JP%d" % i for i in range(1, 12)] + ["D1"],
}
TAG = {"U8": "VWT", "U9": "CS", "U15": "ACRTC", "U16": "25.175 MHz", "U30": "RAMs", "U34": "font", "U37": "shift",
       "U43": "method A", "U51": "ATmega", "U58": "VINT", "J4": "VGA", "J5": "KEYBOARD, MOUSE",
       "JP1": "jumpers", "JP11": "RAM", "D1": "POWER"}


def tinted_render():
    """The KiCad render turned to stand connector down, each part tinted in its area's colour."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(RENDER).convert("RGBA")
    W, H = im.size
    # board mm -> pixels of the render as drawn (bus at the left): 6.389 px/mm from (77, 28), as the other cards'
    # renders (the board's outline ends at 2250 px; the front-edge sockets stand out past it).
    # Then a quarter turn counter-clockwise: drawn (x, y) -> (y, W - x).
    def P(bx, by):
        x, y = 77 + 6.389 * bx, 28 + 6.389 * by
        return y, W - 1 - x
    im = im.rotate(90, expand=True)
    disk_figures.PCB = PCB
    boxes = disk_figures.pad_boxes()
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
    for ref, text in (("J1", "J1: the bus"), ("J2", "J2: the bus"), ("J3", "J3: power")):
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
    legend = [("bus", "bus side"), ("chip", "the chip, its memory"), ("dots", "dot path"), ("font", "font"),
              ("texta", "text method A"), ("ps2", "PS/2"), ("irq", "interrupts"), ("jump", "jumpers, POWER lamp")]
    lf = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 40)
    cols, lh = 4, 66
    rows = (len(legend) + cols - 1) // cols
    top = 90
    full = Image.new("RGBA", (im.width + 40, im.height + top + 40 + lh * rows), (255, 255, 255, 255))
    full.paste(im, (20, top))
    d = ImageDraw.Draw(full)
    d.text((24, 22), "The card standing in the machine, its connectors along the bottom. (The board's silkscreen text "
                     "still reads sideways.)", font=lf, fill=(87, 96, 106, 255))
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
    register_map()
    block_diagram()
    chip_access()
    dot_path()
    ps2()
    interrupts()
    jumpers()
    key_press()
    tinted_render()
