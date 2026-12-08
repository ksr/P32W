"""The figures of docs/io-card-how-it-works.md: the P32W I/O card drawn for a hobbyist or a builder who has never
seen the P32W.

    python3 tools/figures/io_figures.py          writes docs/images/io-card-*.svg and the tinted render

Every fact drawn here is from docs/io-card-theory.md, docs/io-card.md, docs/programmers-guide.md section 6, the
netlist generators/card_io.py (the register map of IODEC1 and IODEC2, GAL IOSTB's strobes, the 74LS145s' wiring, the
jumper order, GAL MBOX's flags, IOVEC's vector) and the board hardware/io-card/kicad/io-card.kicad_pcb (the part
positions are read from it). The card is not built: the times are the design's (io-card-theory section 15).
"""
import math, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cardfig import Figure, name_areas, Timing, AREA, RENDER as RENDER_LINE, ADDR, DATA, CTRL, INK, MUTED, RULE, PAPER  # noqa: E402
from p32machine import in_the_machine  # noqa: E402

# the card's seven areas and their colours (the key of the page's table in section 3)
name_areas(bus="violet", serial="teal", timer="pink", rtc="yellow", net="orange", ports="brown", irq="grey",
           mark="off")     # (the machine picture marks this card by its heavy outline alone)

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(REPO, "docs", "images")
PCB = os.path.join(REPO, "hardware", "io-card", "kicad", "io-card.kicad_pcb")
RENDER = os.path.join(REPO, "hardware", "io-card", "kicad", "io-card-render-top.png")


def out(name): return os.path.join(OUT, "io-card-" + name)


# ---------------------------------------------------------------------------------------------------------------
def machine():
    links = {1: [(CTRL, "out"), (CTRL, "in", "-IRQ0-7")],
             2: [(ADDR, "out"), (DATA, "both"), (CTRL, "both")],
             5: [(ADDR, "in"), (DATA, "both"), (CTRL, "both")]}
    in_the_machine(out("in-the-machine.svg"), "io-card", links,
                   "Where the I/O card sits in the machine",
                   "The I/O card answers the reads and writes addressed to its registers, and asks for interrupts.",
                   notes=["The MMU/data card drives the address and the strobes; the I/O card (slot 5, one possible "
                          "place) carries the data both ways and answers with -ACK and, for a byte register, -WAIT.",
                          "Its interrupt requests, -IRQ0 to -IRQ7, go to the CPU card, which drives the clock CLK and reset. Its cables leave by the front "
                          "edge, at the top of the card."])


# ---------------------------------------------------------------------------------------------------------------
UART_REGS = ["data", "IER", "IIR / FCR", "LCR", "MCR", "LSR", "MSR", "SCR"]
MAP = [  # (offset of the word, [(first byte, bytes, area, label)], a note on the right)
    (0x00, [(k, 1, "serial", UART_REGS[k]) for k in range(4)], "UART 0, the console"),
    (0x04, [(k, 1, "serial", UART_REGS[4 + k]) for k in range(4)], "UART 0"),
    (0x08, [(k, 1, "serial", UART_REGS[k]) for k in range(4)], "UART 1"),
    (0x0C, [(k, 1, "serial", UART_REGS[4 + k]) for k in range(4)], "UART 1"),
    (0x10, [(0, 4, "timer", "TCOUNT: the count")], "the timer"),
    (0x14, [(0, 4, "timer", "TRELOAD: the start value")], "the timer"),
    (0x18, [(0, 4, "timer", "TCTRL: bit 0 EN, bit 1 PEND")], "the timer"),
    (0x20, [(0, 1, "ports", "in"), (1, 1, "ports", "out")], "the ports"),
    (0x30, [(k, 1, "serial", UART_REGS[k]) for k in range(4)], "UART 2"),
    (0x34, [(k, 1, "serial", UART_REGS[4 + k]) for k in range(4)], "UART 2"),
    (0x38, [(k, 1, "serial", UART_REGS[k]) for k in range(4)], "UART 3"),
    (0x3C, [(k, 1, "serial", UART_REGS[4 + k]) for k in range(4)], "UART 3"),
    (0x40, [(0, 1, "rtc", "reg. no."), (1, 1, "rtc", "register")], "the real-time clock"),
    (0x50, [(0, 1, "net", "USB 0 data"), (1, 1, "net", "USB 0 cmd/stat"), (2, 1, "net", "NDATA"),
            (3, 1, "net", "NSTAT")], "USB 0, the network"),
    (0x54, [(0, 1, "net", "USB 1 data"), (1, 1, "net", "USB 1 cmd/stat")], "USB 1"),
    (0xF0, [(0, 1, "irq", "ID: 1"), (1, 1, "irq", "revision: 0")], "every device card has these"),
    (0xF4, [(0, 4, "irq", "the interrupt status: a bit per device")], "every device card has this"),
]


def register_map():
    f = Figure(1200, 1180, "The I/O card's registers: the top 256 bytes of its window, a row per 32-bit word")
    f.title_block("The registers: the top 256 bytes of the card's window",
                  "At the default jumpers, window 7: FF00 below means 0xFFFF_FF00. A row is one 32-bit word; a column "
                  "is one byte lane.")
    x0, cw, rh, y0 = 150, 190, 44, 150
    for k in range(4):
        cx = x0 + (3 - k) * cw + cw / 2
        f.text(cx, y0 - 30, "+%d: lane %d" % (k, k), size=13, anchor="middle", weight="bold")
        f.text(cx, y0 - 12, "D%d-D%d" % (8 * k, 8 * k + 7), size=12, anchor="middle", color=MUTED, mono=True)
    y = y0
    prev = None
    for off, cells, note in MAP:
        if prev is not None and off - prev > 4:
            # a gap: nothing answers there
            f.rect(x0, y, 4 * cw, 26, stroke=RULE, fill="#f6f8fa", sw=1, rx=0, dash="4 3")
            span = "FF%02X-FF%02X" % (prev + 4, off - 1)
            f.text(x0 + 2 * cw, y + 18, "%s: nothing answers, a bus error" % span, size=12, anchor="middle",
                   color=MUTED, italic=True)
            y += 34
        f.text(x0 - 12, y + rh / 2 + 5, "FF%02X" % off, size=14, anchor="end", mono=True, weight="bold")
        used = set()
        for first, n, area, label in cells:
            used.update(range(first, first + n))
            xa = x0 + (3 - (first + n - 1)) * cw
            f.area(xa + 2, y + 2, n * cw - 4, rh - 4, area, rx=4)
            f.text(xa + n * cw / 2, y + rh / 2 + 5, label, size=13, anchor="middle", weight="bold" if n == 4 else
                   "normal")
        for k in range(4):
            if k not in used:
                f.rect(x0 + (3 - k) * cw + 2, y + 2, cw - 4, rh - 4, stroke=RULE, fill=PAPER, sw=1, rx=4, dash="4 3")
        f.text(x0 + 4 * cw + 14, y + rh / 2 + 5, note, size=13, color=MUTED)
        prev = off
        y += rh + 4
    f.text(24, y + 22, "A byte register answers only a byte access, a word register only a word access. Every other "
                       "byte, and the right one at the wrong size, is a bus error.", size=13)
    f.text(24, y + 42, "The dashed boxes are bytes that answer nothing. The output port (FF21) reads back "
                       "what was last written to it.", size=13)
    f.legend(24, y + 74, [("serial", "the serial ports"), ("timer", "the timer"), ("ports", "the ports"),
                          ("rtc", "the real-time clock"), ("net", "USB, network"), ("irq", "ID, interrupt status")],
             size=13)
    f.save(out("register-map.svg"))


# ---------------------------------------------------------------------------------------------------------------
def block_diagram():
    f = Figure(1320, 920, "Block diagram of the P32W I/O card: the bus at the bottom, the devices on the byte bus, the "
                          "front edge at the top")
    f.title_block("The I/O card: block diagram",
                  "Drawn as the card stands: the bus connectors at the bottom, the cable connectors along the front "
                  "edge at the top.")
    # the front edge
    f.rect(24, 76, 1272, 34, stroke=INK, fill="#f6f8fa", sw=1.5, rx=4)
    f.text(660, 99, "the front edge: DE-9 serial plugs, USB sockets, the network's RJ45, the port headers",
           size=13, anchor="middle", weight="bold")
    # the devices
    devs = [(40, 210, "serial", "UARTs 0-3", "U15, U17, U19, U21", "TL16C550; MAX232A each"),
            (270, 150, "rtc", "the RTC", "U58 DS12C887", "date and time"),
            (440, 180, "net", "USB 0, USB 1", "J10, J11", "CH376S modules"),
            (640, 230, "net", "the mailbox", "U60 MBOX, U62, U64", "to the Pico and network"),
            (890, 160, "ports", "the ports", "U55-U57", "8 in, 8 out")]
    DY, DH = 190, 100
    for x, w, k, a, b, c in devs:
        f.chip(x, DY, w, DH, k, a, b, c, size=13)
    for x, w, k, a, b, c in devs:
        if k != "rtc":
            f.wire([(x + w / 2, DY - 2), (x + w / 2, 112)], AREA[k][0], 3, arrow="both")
    f.lines(352, 140, ["(its own", "battery)"], size=11, color=MUTED, anchor="middle")
    # the timer and the status, on D directly
    f.chip(1080, DY, 210, DH, "timer", "the timer", "U23-U48", "8 x 74F163: 32 bits", size=13)
    f.chip(1080, 420, 160, 92, "irq", "the status bus", "U49-U54", "TCTRL, FFF4 to D", size=13)
    f.wire([(1185, DY + DH), (1185, 418)], CTRL, 2.5)
    f.text(1193, 360, "EN, PEND", size=11, color=CTRL, weight="bold")
    # the byte bus
    BY = 380
    f.wire([(60, BY), (1050, BY)], DATA, 6, arrow=None)
    f.text(70, BY + 24, "the byte bus ID0-ID7", size=14, color=DATA, weight="bold")
    for x, w, k, a, b, c in devs:
        f.wire([(x + w / 2, DY + DH + 2), (x + w / 2, BY - 4)], DATA, 3, arrow="both")
    # the requests to the interrupts
    RQ = 320
    f.wire([(140, RQ), (1100, RQ)], CTRL, 2, dash="6 4", arrow=None)
    f.wire([(1000, RQ), (1000, 548)], CTRL, 2, dash="6 4")
    f.path("M%g,%g L%g,%g" % (1100, DY + DH, 1100, RQ), CTRL, 2, dash="6 4")
    f.dot(1100, RQ, CTRL)
    for x, w, k, a, b, c in devs:
        if k != "ports":
            f.dot(x + w / 2 + 18, RQ, CTRL)
            f.path("M%g,%g L%g,%g" % (x + w / 2 + 18, DY + DH, x + w / 2 + 18, RQ), CTRL, 2, dash="6 4")
    f.text(1006, 536, "each device's request", size=11, color=CTRL, weight="bold")
    # the lane transceivers
    f.chip(420, 440, 300, 78, "bus", "the lane transceivers", "U10-U13: 4 x 74HCT245", "only the lane in use on",
           size=13)
    f.wire([(570, BY + 4), (570, 438)], DATA, 3, arrow="both")
    f.wire([(570, 520), (570, 742)], DATA, 3, arrow="both")
    # the decode
    f.chip(40, 560, 330, 120, "bus", "the decode and the strobes", "U1-U9, U59: buffers, 2 x 74HCT688,",
           "GALs IOSEL, IOBE, IODEC1, IODEC2, IOSTB, NSTB", size=13)
    f.wire([(120, 760), (120, 682)], ADDR, 3)
    f.text(112, 708, "A2-A31, BE0-BE3", size=11, color=ADDR, weight="bold", anchor="end")
    f.wire([(240, 804), (240, 682)], CTRL, 3)
    f.lines(248, 712, ["-MRD, -MWR,", "-IACK, CLK"], size=11, color=CTRL, weight="bold")
    f.wire([(355, 682), (355, 804)], CTRL, 3)
    f.text(363, 720, "-ACK, -WAIT", size=11, color=CTRL, weight="bold")
    f.wire([(40, 600), (28, 600), (28, 350), (60, 350), (1050, 350)], CTRL, 2.5, arrow=None)
    for x, w, k, a, b, c in devs:
        f.wire([(x + w / 2 - 22, 350), (x + w / 2 - 22, DY + DH + 2)], CTRL, 2)
    f.wire([(1050, 350), (1070, 350), (1070, 260), (1078, 260)], CTRL, 2)
    f.text(20, 475, "a select for each register; -RD, -WR", size=11, color=CTRL, weight="bold", anchor="middle",
           rotate=-90)
    f.wire([(340, 558), (340, 480), (418, 480)], CTRL, 2.5)
    f.text(348, 472, "lane", size=11, color=CTRL, weight="bold")
    # the interrupts
    f.chip(760, 550, 290, 130, "irq", "the interrupts", "U67-U85: 9 x 74LS145, 74F138,",
           "GALs IVA-IVE, IOPRI, IOVEC", size=13)
    f.wire([(860, 682), (860, 804)], CTRL, 3)
    f.text(868, 712, "-IRQ0 to -IRQ7", size=11, color=CTRL, weight="bold")
    f.wire([(940, 548), (940, BY + 4)], DATA, 2.5)
    f.text(932, 470, "the vector", size=11, color=DATA, weight="bold", anchor="end")
    f.wire([(1185, 514), (1185, 742)], DATA, 3, arrow="end")
    f.wire([(1250, 742), (1250, 302)], DATA, 3, arrow="both")
    f.text(1240, 560, "D0-D31", size=11, color=DATA, weight="bold", anchor="end")
    # the bus
    f.rect(24, 740, 1272, 76, stroke=INK, fill="#f6f8fa", sw=1.5, rx=4)
    for y, c, label in ((760, ADDR, "the address, BE0-BE3"), (782, DATA, "the data D0-D31"),
                        (804, CTRL, "the strobes, CLK, -ACK, -WAIT, -IRQ0-7")):
        f.path("M%g,%g L%g,%g" % (34, y, 1286, y), c, 2.5)
        f.text(620, y - 5, label, size=11, color=c, weight="bold")
    f.text(660, 840, "J1, J2: the bus (J3 brings only power in this slot)", size=14, anchor="middle", weight="bold")
    f.legend(24, 866, [("wire", ADDR, "address"), ("wire", DATA, "data"), ("wire", CTRL, "control"),
                       ("bus", "bus and decode"), ("serial", "serial"), ("timer", "timer"), ("rtc", "RTC")],
             size=12)
    f.legend(24, 894, [("net", "USB, network"), ("ports", "ports"), ("irq", "interrupts, status")], size=12)
    f.path("M%g,%g L%g,%g" % (500, 890, 540, 890), CTRL, 2, dash="6 4")
    f.text(548, 894, "a request, to the interrupts", size=12)
    f.save(out("block-diagram.svg"))


# ---------------------------------------------------------------------------------------------------------------
def byte_timing():
    """A byte read and a byte write over two clocks, in half clocks of 167 ns at 3 MHz."""
    T = lambda ns: ns / (333.3 / 2)
    a = T(110)          # the MMU/data card's address and strobe on the bus (its load-timing picture)
    dec = a + 0.25      # after the decode: drawn, not timed
    f = Figure(1240, 900, "A byte read and a byte write on the I/O card: two clocks, with -WAIT holding the first")
    f.title_block("A byte register takes two clocks: 667 ns at 3 MHz",
                  "-WAIT holds the cycle for one extra clock. Design figures; the card is not built. Edges marked "
                  "'after the decode' are drawn by eye, not to a computed time.")
    t = Timing(f, 24, 150, 230, row_h=58, name_w=170)
    t.steps(4, ["clock 1, CLK high", "clock 1, CLK low", "clock 2, CLK high", "clock 2, CLK low"], 140, 790)
    t.signal("CLK", [(-0.3, 0, 0), (0, 1, 1), (1, 2, 0), (2, 3, 1), (3, 4, 0), (4, 4.3, 1)], CTRL)
    t.signal("A, BE0-3", [(-0.3, a, "x"), (a, 4.05, "bus"), (4.05, 4.3, "x")], ADDR,
             note=("on the bus at about 110 ns", a + 0.05))
    t.signal("-MRD, -MWR", [(-0.3, a, 1), (a, 4.05, 0), (4.05, 4.3, 1)], CTRL, note=("the strobe", a + 0.05))
    t.signal("-ACK", [(-0.3, dec, 1), (dec, 4.1, 0), (4.1, 4.3, 1)], CTRL,
             note=("after the decode: this card answers", dec + 0.05))
    t.signal("-WAIT", [(-0.3, dec, 1), (dec, 2.08, 0), (2.08, 4.3, 1)], CTRL,
             note=("low through clock 1: asks for one more clock", dec + 0.05))
    t.signal("W1", [(-0.3, 2.08, 0), (2.08, 4.08, 1), (4.08, 4.3, 0)], CTRL, note=("set: the second clock", 2.13))
    t.signal("-RD (a read)", [(-0.3, 1.03, 1), (1.03, 4.08, 0), (4.08, 4.3, 1)], CTRL,
             note=("from the middle of clock 1 to the end", 1.08))
    t.signal("D (a read)", [(-0.3, 1.2, "z"), (1.2, 1.8, "x"), (1.8, 4.12, "bus"), (4.12, 4.3, "z")], DATA,
             note=("the device's byte, steady well before the end", 1.85))
    t.signal("-WR (a write)", [(-0.3, 1.03, 1), (1.03, 3.03, 0), (3.03, 4.3, 1)], CTRL,
             note=("one whole clock; then half a clock of hold", 1.08))
    t.signal("D (a write)", [(-0.3, a + 0.2, "x"), (a + 0.2, 4.1, "bus"), (4.1, 4.3, "x")], DATA,
             note=("the MMU/data card's byte", a + 0.25))
    for k in range(5):
        x = t.X(k)
        f.path("M%g,%g L%g,%g" % (x, 788, x, 796), INK, 1.5)
        f.text(x, 812, ["0", "167", "333", "500", "667 ns"][k], size=12, anchor="middle")
    f.text(24, 846, "At the edge that ends clock 1 the MMU/data card sees -WAIT low and stretches the cycle by "
                    "one more clock, everything unchanged; at the edge that ends clock 2 it takes a read's data.", size=13)
    t.key(24, 880)
    f.save(out("byte-timing.svg"))


# ---------------------------------------------------------------------------------------------------------------
def timer():
    f = Figure(1200, 660, "The interval timer: TCOUNT counts down once a microsecond from TRELOAD to 0, then reloads "
                          "and sets PEND")
    f.title_block("The interval timer: a count down, a reload, an interrupt",
                  "As the kernel sets it: TRELOAD = 20,000 and one count a microsecond, so PEND sets every 20 ms, "
                  "50 times a second.")
    gx, gy, gw, gh = 140, 110, 900, 220
    f.path("M%g,%g L%g,%g L%g,%g" % (gx, gy - 10, gx, gy + gh, gx + gw + 30, gy + gh), INK, 1.5)
    f.text(gx - 10, gy + 5, "20,000", size=13, anchor="end", mono=True)
    f.text(gx - 10, gy + gh + 5, "0", size=13, anchor="end", mono=True)
    f.text(gx - 10, gy + gh / 2 + 5, "TCOUNT", size=13, anchor="end", weight="bold", color=AREA["timer"][0])
    period = gw / 3.2
    d = "M%g,%g" % (gx, gy)
    for i in range(3):
        x0 = gx + i * period
        d += " L%g,%g L%g,%g" % (x0 + period, gy + gh, x0 + period, gy)
    d += " L%g,%g" % (gx + gw, gy + (gw - 3 * period) / period * gh)
    f.path(d, AREA["timer"][0], 3)
    for i in range(1, 4):
        x = gx + i * period
        f.wire([(x, gy + gh + 46), (x, gy + gh + 8)], CTRL, 2.5)
        f.text(x, gy + gh + 64, "PEND sets", size=12, anchor="middle", color=CTRL, weight="bold")
        f.text(x, gy + gh + 22 + 60, "%d ms" % (20 * i), size=12, anchor="middle", color=MUTED)
    f.text(gx + 14, gy + gh - 16, "down by 1 every 1 \u00b5s", size=12, color=MUTED, italic=True)
    f.text(gx + period + 8, gy - 6, "reloaded from TRELOAD", size=12, color=MUTED, italic=True)
    # the registers and the build
    y = 470
    f.chip(40, y, 250, 80, "timer", "TCOUNT (FF10)", "74F163 x 8", "holds the count, inverted", size=13)
    f.chip(330, y, 250, 80, "timer", "TRELOAD (FF14)", "74HCT374 x 4", "holds the start value, inverted", size=13)
    f.chip(620, y, 250, 80, "timer", "TCTRL (FF18)", "GAL TIMCTL", "bit 0 EN, bit 1 PEND", size=13)
    f.chip(910, y, 250, 80, "timer", "the inverting buffers", "74HCT540 x 12", "invert on the way in and out", size=13)
    f.wire([(455, y + 82), (455, y + 96), (165, y + 96), (165, y + 84)], AREA["timer"][0], 2.5)
    f.text(310, y + 112, "reload", size=11, color=AREA["timer"][0], anchor="middle", weight="bold")
    f.text(24, 610, "The counters count the inverse of TCOUNT up, which is the same as counting TCOUNT down; TCOUNT = 0 "
                    "is then the counters all ones, signalled by their carry.", size=13)
    f.text(24, 632, "Writing 1 to TCTRL's bit 1 clears PEND; writing 3 keeps the timer on and clears PEND.", size=13)
    f.save(out("timer.svg"))


# ---------------------------------------------------------------------------------------------------------------
def mailbox():
    f = Figure(1280, 700, "The network mailbox: the request register, the reply register and the flags between the P32W and "
                          "the Pico")
    f.title_block("The mailbox between the P32W and the Pico",
                  "Two one-byte registers and a few flags. The P32W's side runs at 5 V on the bus clock CLK; the Pico's "
                  "side runs at 3.3 V on its own clock.")
    # the 5 V / 3.3 V line
    f.path("M%g,%g L%g,%g" % (490, 80, 490, 600), MUTED, 2, dash="8 6")
    f.text(480, 96, "5 V: the P32W's side", size=12, color=MUTED, anchor="end", weight="bold")
    f.text(500, 96, "3.3 V: U63, U66 and the Pico (the 74HCT parts read 3.3 V as a 1)", size=12, color=MUTED,
           weight="bold")
    # the byte bus
    f.wire([(60, 130), (60, 520)], DATA, 6, arrow=None)
    f.text(46, 330, "the byte bus ID0-ID7", size=13, color=DATA, weight="bold", anchor="middle", rotate=-90)
    # request path
    f.chip(200, 140, 220, 80, "net", "the request register", "U62 74HCT574", "NDATA, written", size=13)
    f.wire([(62, 180), (198, 180)], DATA, 3)
    f.chip(560, 140, 220, 80, "net", "U63 74LVC244", "at 3.3 V", "on while -PRD is low", size=13)
    f.wire([(420, 180), (558, 180)], DATA, 3)
    # reply path
    f.chip(200, 300, 220, 80, "net", "the reply register", "U64 74HCT574", "NDATA, read", size=13)
    f.wire([(198, 340), (62, 340)], DATA, 3)
    # the Pico's data pins
    f.wire([(780, 180), (960, 180)], DATA, 3, arrow=None)
    f.wire([(960, 180), (960, 340), (422, 340)], DATA, 3, arrow="end")
    f.text(952, 260, "PD0-PD7", size=12, color=DATA, weight="bold", anchor="end")
    f.text(952, 276, "(GP0-GP7)", size=11, color=MUTED, anchor="end")
    # the Pico and the network
    f.chip(1030, 140, 220, 150, "net", "A1 Pico 2 W", "its own firmware", "GP8 -PRD, GP9 PWR", size=13)
    f.wire([(962, 180), (1028, 180)], DATA, 3, arrow="both")
    f.chip(1030, 360, 220, 100, "net", "A2 WIZ850io", "W5500, RJ45", "on the front edge", size=13)
    f.wire([(1140, 292), (1140, 358)], CTRL, 2.5, arrow="both")
    f.text(1148, 330, "SPI", size=12, color=CTRL, weight="bold")
    # the Pico's strobes straight to the registers: -PRD turns U63 on, PWR clocks the reply register
    f.wire([(1028, 205), (784, 205)], CTRL, 2.5, arrow="end")
    f.text(800, 224, "-PRD (GP8)", size=11, color=CTRL, weight="bold")
    f.wire([(1028, 230), (980, 230), (980, 365), (424, 365)], CTRL, 2.5, arrow="end")
    f.text(500, 386, "PWR (GP9): clocks the reply register", size=11, color=CTRL, weight="bold")
    # MBOX and the status
    f.chip(200, 450, 260, 110, "net", "U60 GAL MBOX", "holds the flags, clocked by CLK", "TXE, RXF, IEN; the RESET pulse", size=13)
    f.chip(560, 450, 220, 80, "net", "U66 CD74HC4050", "at 3.3 V", "TXE, RXF to the Pico", size=13)
    f.wire([(460, 490), (558, 490)], CTRL, 2.5)
    f.wire([(780, 490), (1000, 490), (1000, 250), (1028, 250)], CTRL, 2.5)
    f.text(790, 482, "TXE, RXF (GP10, GP11)", size=11, color=CTRL, weight="bold")
    f.wire([(1028, 270), (1010, 270), (1010, 590), (330, 590), (330, 562)], CTRL, 2.5)
    f.text(560, 584, "-PRD, PWR: synchronised, the leading edge only", size=11, color=CTRL, weight="bold")
    f.chip(480, 620, 300, 56, "net", "U65 74HCT244: NSTAT", None, None, size=13)
    f.wire([(1018, 284), (1018, 648), (782, 648)], CTRL, 2.5)
    f.text(1026, 640, "READY, ATTN (GP12, GP13)", size=11, color=CTRL, weight="bold")
    f.wire([(478, 648), (62, 648), (62, 522)], DATA, 2.5)
    f.wire([(460, 530), (520, 530), (520, 618)], CTRL, 2)
    f.text(528, 610, "RXF, TXE, IEN", size=11, color=CTRL, weight="bold")
    f.save(out("mailbox.svg"))


# ---------------------------------------------------------------------------------------------------------------
JUMPER_DEVS = [("the timer", 0), ("UART 0", 2), ("UART 1", 3), ("UART 2", 2), ("UART 3", 3), ("the RTC", 5),
               ("USB 0", 6), ("USB 1", 6), ("network", 7)]


def jumper(f, x, y, fitted):
    """Two pins, with the jumper's cap on them if fitted."""
    for dy in (0, 16):
        f.rect(x, y + dy, 12, 12, stroke=INK, fill="#d4a017", sw=1, rx=2)
    if fitted:
        f.rect(x - 4, y - 4, 20, 36, stroke=INK, fill=INK, sw=1, rx=3)


def jumpers():
    f = Figure(1300, 440, "The thirty jumpers at their defaults: the window, and each device's interrupt level")
    f.title_block("The thirty jumpers, at their defaults",
                  "Fitted reads 0, open reads 1. On the card they run up its right-hand edge as it stands, JP1 nearest "
                  "the bus; here they are laid on their side.")
    x, y = 40, 150
    groups = [("the window", 7, 1)] + [(n, lv, 4 + 3 * i) for i, (n, lv) in enumerate(JUMPER_DEVS)]
    for gi, (name, value, jp) in enumerate(groups):
        kind = "bus" if gi == 0 else ("timer" if gi == 1 else "serial" if gi <= 5 else "rtc" if gi == 6 else "net")
        f.area(x - 10, y - 40, 116, 200, kind, rx=6)
        f.text(x + 48, y - 18, name, size=13, anchor="middle", weight="bold")
        for b in range(3):
            jx = x + (2 - b) * 36
            fitted = not (value >> b & 1)
            jumper(f, jx + 6, y + 10, fitted)
            f.text(jx + 12, y + 64, "JP%d" % (jp + b), size=11, anchor="middle", mono=True)
            f.text(jx + 12, y + 82, "bit %d" % b, size=11, anchor="middle", color=MUTED)
            f.text(jx + 12, y + 104, "1" if value >> b & 1 else "0", size=15, anchor="middle", mono=True,
                   weight="bold")
        f.text(x + 48, y + 140, ("window %d" if gi == 0 else "level %d") % value, size=14, anchor="middle",
               weight="bold")
        x += 124
    f.text(24, 350, "Bit 2 on the left, as a number is written. The timer's level 0 is all three fitted; "
                    "UART 1's level 3 (011) is bit 2 fitted, bits 1 and 0 open.", size=13)
    f.text(24, 372, "Devices on this card may share a level. No other card may use a level this card uses.", size=13)
    jumper(f, 30, 392, True)
    f.text(56, 414, "fitted: 0", size=13)
    jumper(f, 170, 392, False)
    f.text(196, 414, "open: 1", size=13)
    f.save(out("jumpers.svg"))


# ---------------------------------------------------------------------------------------------------------------
def interrupts():
    f = Figure(1280, 790, "Interrupts: each device's 74LS145 pulls the -IRQ line of its jumpered level; the "
                          "acknowledge cycle returns a vector")
    f.title_block("Interrupts: asking, and saying who asked",
                  "Above: one device's request on its level (the timer, level 0). Below: the acknowledge cycle, in "
                  "which the card puts the vector on lane 0.")
    # asking
    f.chip(40, 120, 170, 70, "timer", "the timer", "PEND", None, size=13)
    f.chip(270, 120, 130, 70, "irq", "74HCT14", None, "inverts", size=13)
    f.wire([(210, 155), (268, 155)], CTRL, 2.5)
    f.chip(470, 100, 200, 250, "irq", "U69 74LS145", "a 4-to-10 decoder,", "open-collector outputs", size=13)
    f.wire([(400, 155), (468, 155)], CTRL, 2.5)
    f.text(410, 146, "D", size=12, color=CTRL, weight="bold")
    for i, (lab, jp) in enumerate((("C", "JP6"), ("B", "JP5"), ("A", "JP4"))):
        yy = 230 + i * 34
        jumper(f, 330, yy - 14, True)
        f.text(320, yy + 5, jp, size=11, anchor="end", mono=True)
        f.wire([(346, yy), (468, yy)], CTRL, 2)
        f.text(452, yy - 4, lab, size=12, color=CTRL, weight="bold", anchor="end")
    f.text(240, 340, "the level jumpers, all fitted: 0", size=12, color=MUTED, anchor="middle")
    for k in range(10):
        yy = 112 + k * 24
        if k < 8:
            f.wire([(672, yy), (790, yy)], CTRL, 2, arrow=None)
            f.text(800, yy + 5, "-IRQ%d" % k, size=12, color=CTRL, weight="bold", mono=True)
        else:
            f.path("M%g,%g L%g,%g" % (672, yy, 700, yy), MUTED, 2)
            f.text(708, yy + 5, "output %d: not connected" % k, size=12, color=MUTED)
    f.lines(880, 130, [("Asking:", {"weight": "bold"}), "D = 0, so the code is CBA = 0:",
                       "output 0 pulls -IRQ0 low.", "",
                       ("Not asking:", {"weight": "bold"}), "D = 1, so the code is 8 + 0 = 8:",
                       "output 8, wired to nothing.", "",
                       "A device on level 5, not asking:", "the code is 8 + 5 = 13; for 10 to 15",
                       "the 74LS145 pulls no output at all.", "",
                       "Outputs can only pull low, so devices", "on one level share its line."], size=13)
    # the acknowledge
    y = 430
    f.text(24, y - 14, "Who is it? The acknowledge cycle for level n", size=15, weight="bold")
    steps = [("irq", "74F138", "-IACK, A4-A2 = n", "one line: level n"),
             ("irq", "GALs IVA-IVE", "two devices each", "asking, on level n?"),
             ("irq", "GAL IOPRI", "the lowest such", "device number"),
             ("irq", "GAL IOVEC", "window x 16 + device", "onto the byte bus"),
             ("bus", "lane 0's 245, IOSTB", "the vector on D0-D7", "-ACK: this card answers")]
    for i, (k, a, b, c) in enumerate(steps):
        x = 40 + i * 246
        f.chip(x, y + 20, 210, 100, k, a, b, c, size=13)
        f.badge(x + 14, y + 34, i + 1, INK, r=11)
        if i:
            f.wire([(x - 34, y + 70), (x - 2, y + 70)], CTRL if i < 4 else DATA, 2.5)
    f.text(24, y + 160, "With the default jumpers (window 7) and the timer asking on level 0: the vector is "
                        "7 x 16 + 0 = 0x70. It lands in bits 15-8 of the CPU's CAUSE register.", size=13)
    f.text(24, y + 182, "If none of this card's devices is asking on level n, the card stays silent.", size=13)
    # the status register
    sy = y + 230
    f.text(24, sy, "The interrupt status register, FFF4: a bit per device, the same request that drives its level",
           size=15, weight="bold")
    names = ["timer", "UART 0", "UART 1", "UART 2", "UART 3", "RTC", "USB 0", "USB 1", "network"]
    kinds = ["timer", "serial", "serial", "serial", "serial", "rtc", "net", "net", "net"]
    for b in range(9):
        x = 40 + (8 - b) * 130
        f.area(x, sy + 18, 122, 50, kinds[b], rx=4)
        f.text(x + 61, sy + 40, "bit %d" % b, size=12, anchor="middle", color=MUTED)
        f.text(x + 61, sy + 58, names[b], size=13, anchor="middle", weight="bold")
    f.text(24, sy + 100, "Bits 9 to 31 read 0. Reading FFF4 changes nothing.", size=13)
    f.save(out("interrupts.svg"))


# ---------------------------------------------------------------------------------------------------------------
def timer_interrupt():
    f = Figure(1280, 560, "The timer's interrupt, end to end: from the count reaching 0 to the handler clearing PEND")
    f.title_block("The timer's interrupt, end to end",
                  "At the default jumpers: window 7, the timer on level 0.")
    steps = [("timer", "1. The count reaches 0", ["The counters are all ones.", "At the next clock GAL TIMCTL",
                                                   "reloads them and sets PEND."]),
             ("irq", "2. -IRQ0 goes low", ["The timer's 74LS145 pulls it.", "FFF4 bit 0 reads 1. The CPU",
                                            "finishes its instruction."]),
             ("irq", "3. The acknowledge", ["A4-A2 = 0. The card puts", "0x70 on lane 0 and answers.",
                                             "CAUSE = 0x8000_7000."]),
             ("timer", "4. The handler", ["writes 3 to TCTRL: EN stays", "on, PEND clears, and the",
                                           "74LS145 lets -IRQ0 go."])]
    for i, (k, head, rows) in enumerate(steps):
        x = 130 + i * 287
        f.area(x, 100, 260, 140, k, rx=8)
        f.text(x + 14, 128, head, size=15, weight="bold")
        f.lines(x + 14, 158, rows, size=13)
        if i:
            f.wire([(x - 26, 170), (x - 3, 170)], INK, 2.5)
    t = Timing(f, 30, 300, 287, row_h=58, name_w=100)
    t.steps(4, ["", "", "", ""], 290, 470)
    t.signal("PEND", [(0, 0.15, 0), (0.15, 3.55, 1), (3.55, 4, 0)], CTRL)
    t.signal("-IRQ0", [(0, 0.2, 1), (0.2, 3.6, 0), (3.6, 4, 1)], CTRL)
    t.signal("-IACK", [(0, 2.2, 1), (2.2, 2.6, 0), (2.6, 4, 1)], CTRL, note=("one bus cycle", 2.65))
    f.text(30, 520, "Not to scale: step 3 is one bus cycle within the CPU's interrupt sequence; step 4 comes after the handler's "
                    "first instructions.", size=13)
    t.key(30, 545)
    f.save(out("timer-interrupt.svg"))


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


U = lambda a, b: ["U%d" % i for i in range(a, b + 1)]
GROUPS = {
    "bus": U(1, 13) + ["U59", "U86"],
    "serial": U(14, 22) + ["J4", "J5", "J6", "J7"],
    "timer": U(23, 48),
    "rtc": ["U58"],
    "net": U(60, 66) + ["J10", "J11", "A1", "A2"],
    "ports": U(55, 57) + ["J8", "J9", "RN2"],
    "irq": U(49, 54) + U(67, 85) + ["RN1", "RN3", "RN4", "RN5", "RN6"] + ["JP%d" % i for i in range(1, 31)],
}
TAG = {"U5": "IOSEL", "U9": "IOSTB", "U15": "UART 0", "U25": "74F163", "U58": "DS12C887", "U60": "MBOX",
       "U69": "74LS145", "U85": "IOVEC", "A1": "Pico", "A2": "WIZ850io", "J4": "DB9", "J10": "USB", "J8": "ports",
       "JP16": "jumpers"}


def tinted_render():
    """The KiCad render turned to stand connector down, each part tinted in its area's colour."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(RENDER).convert("RGBA")
    W, H = im.size
    # board mm -> pixels of the render as drawn (bus at the left): the same frame as the MMU/data card's render,
    # 6.389 px/mm from (77, 28). Then a quarter turn counter-clockwise: drawn (x, y) -> (y, W - x).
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
    legend = [("bus", "bus and decode"), ("serial", "serial ports"), ("timer", "timer"), ("rtc", "real-time clock"),
              ("net", "USB, network"), ("ports", "ports"), ("irq", "interrupts, status, jumpers")]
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
    byte_timing()
    timer()
    mailbox()
    jumpers()
    interrupts()
    timer_interrupt()
    tinted_render()
