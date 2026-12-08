"""The figures of docs/mmu-card-how-it-works.md: the P32W MMU/data card drawn for a hobbyist or a builder who has
never seen the P32W.

    python3 tools/figures/mmu_figures.py          writes docs/images/mmu-card-*.svg and the tinted render

Every fact drawn here is from docs/mmu-card-theory.md, docs/mmu-card.md, docs/isa-system.md, the netlist
generators/card_mmu.py (the TLB entry's bits, the fault order of outcome(), GAL STEER's lanes, GAL ARB's priority)
and the board hardware/mmu-card/kicad/mmu-card.kicad_pcb (the part positions are read from it). The card is not
built: the times are the design's (mmu-card-theory section 11).
"""
import math, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cardfig import Figure, name_areas, Timing, AREA, RENDER as RENDER_LINE, ADDR, DATA, CTRL, INK, MUTED, RULE, PAPER  # noqa: E402
from p32machine import in_the_machine  # noqa: E402

# the card's seven areas and their colours (the key of the page's table in section 3). The TLB's RAMs keep the
# memory colour of every system, teal.
name_areas(mar="orange", tlb="teal", fault="pink", bus="violet", steer="brown", cregs="yellow", glue="grey",
           mark="off")     # (the machine picture marks this card by its heavy outline alone)

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(REPO, "docs", "images")
PCB = os.path.join(REPO, "hardware", "mmu-card", "kicad", "mmu-card.kicad_pcb")
RENDER = os.path.join(REPO, "hardware", "mmu-card", "kicad", "mmu-card-render-top.png")


def out(name): return os.path.join(OUT, "mmu-card-" + name)


# ---------------------------------------------------------------------------------------------------------------
def machine():
    links = {0: [(ADDR, "both"), (DATA, "both"), (CTRL, "both")],
             1: [(CTRL, "both")],
             2: [(ADDR, "out"), (DATA, "both"), (CTRL, "both")],
             3: [(ADDR, "in"), (DATA, "both"), (CTRL, "both")]}
    in_the_machine(out("in-the-machine.svg"), "mmu-card", links,
                   "Where the MMU/data card sits in the machine",
                   "The MMU/data card is the CPU's door to memory: it runs every bus cycle the CPU needs.",
                   notes=["The MMU/data card drives the address and the strobes for every card, carries the data both "
                          "ways, and hears -ACK from the card that answers (slot 3, a memory card, drawn as one example).",
                          "Its arbiter also decides which card may use the bus when the disk or debug card asks."],
                   j3=True)


# ---------------------------------------------------------------------------------------------------------------
def block_diagram():
    f = Figure(1320, 850, "Block diagram of the P32W MMU/data card: from the local link to the bus and back")
    f.title_block("The MMU/data card: block diagram",
                  "The local link to the CPU card on the left, the bus on the right. An access runs along the top "
                  "and back through the steering in one microcycle.")
    # the two connectors as rails
    f.area(24, 86, 44, 704, "off", sw=2)
    f.text(46, 440, "J3: the local link, to and from the CPU card", size=14, anchor="middle", weight="bold",
           rotate=-90)
    f.area(1252, 86, 44, 704, "off", sw=2)
    f.text(1274, 440, "J1, J2: the bus, to and from every card", size=14, anchor="middle", weight="bold",
           rotate=90)

    # above the blocks: what the microword asks for, and what comes back
    f.wire([(68, 104), (880, 104)], CTRL, 2.5, arrow=None)
    for x in (250, 880):
        f.wire([(x, 104), (x, 148)], CTRL, 2.5)
    f.text(270, 98, "MEM, SIZE, the commit: the kind and size of access the microcode asks for", size=12, color=CTRL,
           weight="bold")
    f.wire([(940, 150), (940, 128), (68, 128)], CTRL, 2.5)
    f.text(560, 122, "FAULT, its cause, STALL: back to the CPU card", size=12, color=CTRL, weight="bold")

    # R: the CPU card's result bus, running down beside the local link
    RX = 112
    f.wire([(68, 470), (RX, 470)], DATA, 6, arrow=None)
    f.wire([(RX, 170), (RX, 760)], DATA, 6, arrow=None)
    f.text(RX - 30, 462, "R", size=18, weight="bold", color=DATA, anchor="middle")

    # MAR and the shadow PC
    f.chip(150, 150, 210, 96, "mar", "MAR, shadow PC", "U1-U25", "the address of this access", size=14)
    f.wire([(RX, 198), (148, 198)], DATA, 3)
    # the TLB
    f.chip(450, 150, 250, 120, "tlb", "the TLB", "U26-U45: 7 RAMs, 4 x 74F521", "MATCH: made in U46 LOCKG", size=14)
    f.wire([(360, 198), (448, 198)], ADDR, 3)
    f.lines(368, 222, ["page number", "and index"], size=11, color=ADDR, weight="bold")
    # the faults
    f.chip(790, 150, 220, 96, "fault", "the faults", "U47-U49", "FAULTA, FAULTB, FAULT2", size=14)
    f.wire([(700, 188), (788, 188)], CTRL, 3)
    f.lines(708, 210, ["MATCH, V,", "W, X"], size=11, color=CTRL, weight="bold")
    f.wire([(1250, 220), (1012, 220)], CTRL, 2.5)
    f.text(1030, 212, "-ACK, -WAIT", size=11, color=CTRL, weight="bold")

    # the bus cycle
    f.chip(790, 320, 220, 110, "bus", "the bus cycle", "U50-U64: drivers, GAL STROBE", "address, strobes, data",
           size=13)
    f.wire([(900, 246), (900, 318)], CTRL, 3)
    f.text(908, 290, "BUSCYC: run it", size=11, color=CTRL, weight="bold")
    f.wire([(600, 270), (600, 350), (788, 350)], ADDR, 3)
    f.lines(612, 312, ["the physical page,", "MAR's bits 11-2"], size=11, color=ADDR, weight="bold")
    f.wire([(RX, 405), (788, 405)], DATA, 3)
    f.text(140, 398, "store data, from R", size=11, color=DATA, weight="bold")
    for y, c, label in ((340, ADDR, "A2-A31"), (372, CTRL, "-MRD, -MWR, -IACK, BE0-BE3"),
                        (404, DATA, "D0-D31: a store")):
        f.wire([(1012, y), (1250, y)], c, 2.5)
        f.text(1022, y - 6, label, size=11, color=c, weight="bold")

    # the arbiter and the lock
    f.chip(790, 560, 220, 96, "bus", "the arbiter, the lock", "U46 LOCKG, U65 ARB, U66", "who may use the bus",
           size=13)
    f.wire([(1250, 600), (1012, 600)], CTRL, 2.5, arrow="both")
    f.lines(1022, 572, ["-BREQ, -BGNT", "(slots 0, 3-9), -LOCK"], size=11, color=CTRL, weight="bold", gap=14)
    f.wire([(900, 558), (900, 432)], CTRL, 3)
    f.lines(908, 486, ["another card has the bus:", "drivers off; STALL if", "the CPU wants it"], size=11,
            color=CTRL, weight="bold")

    # the control registers and R's sources
    f.chip(150, 470, 250, 96, "cregs", "control registers", "U67-U92", "TLBHI, TLBLO, ASID, BADADDR", size=14)
    # ASID to the comparators; TLBHI and TLBLO into the RAMs for TLBW
    f.wire([(380, 468), (380, 300), (520, 300), (520, 272)], DATA, 2.5)
    f.lines(388, 330, ["ASID: compared;", "TLBHI, TLBLO:", "written by TLBW"], size=11, color=DATA, weight="bold")
    f.lines(800, 266, ["a fault also loads", "BADADDR, TLBHI"], size=11, color=CTRL, weight="bold")
    f.wire([(RX, 518), (148, 518)], DATA, 3, arrow="both")
    f.chip(150, 596, 250, 70, "glue", "R's sources", "U93-U114", "MAR, a register onto R", size=13)
    f.wire([(275, 566), (275, 594)], DATA, 2.5)
    f.wire([(148, 631), (RX, 631)], DATA, 3)
    # the load steering
    f.chip(150, 696, 250, 80, "steer", "load steering", "U115-U127", "a byte or halfword to R's bottom", size=13)
    f.wire([(148, 736), (RX, 736)], DATA, 3)
    f.wire([(1250, 736), (402, 736)], DATA, 3)
    f.text(700, 728, "D0-D31: a load's data, from the card that answers", size=11, color=DATA, weight="bold")

    f.legend(24, 828, [("wire", ADDR, "address"), ("wire", DATA, "data (R, D)"), ("wire", CTRL, "control"),
                       ("mar", "MAR, shadow PC"), ("tlb", "TLB"), ("fault", "faults"), ("bus", "bus cycle, arbiter"),
                       ("steer", "load steering"), ("cregs", "control registers"), ("glue", "R's sources, glue")],
             size=12)
    f.save(out("block-diagram.svg"))


# ---------------------------------------------------------------------------------------------------------------
def address_space():
    f = Figure(1120, 560, "The P32W's 4 GiB address space as user mode and supervisor mode see it")
    f.title_block("The address space: 4 GiB, seen from each mode",
                  "A 32-bit address reaches 4 GiB. User mode sees only the lower half, through the TLB; supervisor "
                  "mode sees the physical addresses as they are.")
    top, mid, bot, w = 120, 290, 460, 230
    for x, head in ((200, "user mode"), (640, "supervisor mode")):
        f.text(x + w / 2, top - 14, head, size=15, anchor="middle", weight="bold")
    # user mode
    f.rect(200, top, w, mid - top, stroke=AREA["fault"][0], fill=AREA["fault"][1], sw=2, rx=0)
    f.lines(200 + w / 2, top + 66, [("not allowed", {"weight": "bold"}), "a privilege fault"], size=14,
            anchor="middle")
    f.rect(200, mid, w, bot - mid, stroke=AREA["tlb"][0], fill=AREA["tlb"][1], sw=2, rx=0)
    f.lines(200 + w / 2, mid + 56, [("translated", {"weight": "bold"}), "page by page,", "through the TLB"],
            size=14, anchor="middle")
    # supervisor mode
    dev, ram = top + 44, bot - 120        # (not to scale: the device registers are 32 KiB, the RAM 64 MiB)
    f.rect(640, top, w, bot - top, stroke=AREA["off"][0], fill="#f3f4f6", sw=2, rx=0)
    f.rect(640, top, w, dev - top, stroke=AREA["off"][0], fill=PAPER, sw=2, rx=0)
    f.text(640 + w / 2, top + 27, "the cards' device registers", size=13, anchor="middle", weight="bold")
    f.lines(640 + w / 2, (dev + ram) / 2 - 8, ["nothing answers here:", "an access is a bus error"], size=13,
            anchor="middle", color=MUTED)
    f.rect(640, ram, w, bot - ram, stroke=AREA["off"][0], fill=PAPER, sw=2, rx=0)
    f.lines(640 + w / 2, ram + 26, [("the memory cards: RAM", {"weight": "bold"}), "(up to 64 MiB) and the boot ROM:",
                                    "the operating system and", "the programs' pages"], size=13, anchor="middle")
    for y, a in ((dev, "0xFFFF_8000"), (ram, "0x0400_0000")):
        f.text(640 + w + 10, y + 5, a, size=13, mono=True)
    f.text(640 + w + 10, top + 140, "not to scale", size=12, color=MUTED, italic=True)
    for y, a in ((top, "0xFFFF_FFFF"), (mid, "0x8000_0000"), (bot, "0x0000_0000")):
        yy = y + 14 if y == top else (y - 4 if y == bot else y + 5)
        f.text(190, yy, a, size=13, anchor="end", mono=True)
        if y != mid:
            f.text(630, yy, a, size=13, anchor="end", mono=True)
    f.text(200 + w + 14, mid - 6, "the upper half", size=12, color=MUTED)
    f.text(200 + w + 14, mid + 18, "the lower half", size=12, color=MUTED)
    f.text(24, 494, "MAR's top bit tells the halves apart. GAL FAULTA reads it with the mode: in user mode an access to "
                    "the upper half is refused before any bus cycle.", size=13)
    f.text(24, 514, "In supervisor mode nothing is translated: the address is used as it is, the physical map on the "
                    "right.", size=13)
    f.legend(24, 542, [("tlb", "translated through the TLB"), ("fault", "refused: a privilege fault")], size=13)
    f.save(out("address-space.svg"))


# ---------------------------------------------------------------------------------------------------------------
ENTRY = [(0, 19, "VPN", "the virtual page number", "tlb"), (20, 27, "ASID", "whose page", "tlb"),
         (28, 47, "PFN", "the physical page", "bus"), (48, 48, "V", "valid", "fault"),
         (49, 49, "W", "writable", "fault"), (50, 50, "X", "executable", "fault")]


def entry_strip(f, x, y, cw, values=None, h=46):
    """The 51-bit TLB entry as one strip, bit 50 at the left; values: {field: text} written in the fields."""
    for lo, hi, name, words, kind in ENTRY:
        x0 = x + (50 - hi) * cw
        w = (hi - lo + 1) * cw
        f.area(x0, y, w, h, kind, sw=2.5, rx=4)
        txt = values.get(name, name) if values else name
        f.text(x0 + w / 2, y + h / 2 + 6, txt, size=15 if w > 40 else 14, anchor="middle", weight="bold",
               mono=values is not None)
        f.text(x0 + w, y - 8, str(lo), size=11, anchor="end", color=MUTED)
        if hi != lo:
            f.text(x0 + 3, y - 8, str(hi), size=11, color=MUTED)


def tlb_entry():
    f = Figure(1180, 400, "One TLB entry: the virtual page, the ASID, the physical page and V, W, X")
    f.title_block("One TLB entry: 51 bits",
                  "Seven 8-bit static RAMs side by side hold it (51 of their 56 bits). The index chooses the entry; "
                  "these bits say whether it matches.")
    cw, x, y = 21, 40, 128
    entry_strip(f, x, y, cw)
    for lo, hi, name, words, kind in ENTRY:
        x0 = x + (50 - hi) * cw
        w = (hi - lo + 1) * cw
        if hi != lo:
            f.text(x0 + w / 2, y + 74, words, size=13, anchor="middle", color=MUTED)
    f.text(x + (50 - 50) * cw + 1.5 * cw, y + 74, "X, W, V", size=13, anchor="middle", color=MUTED)
    rows = [("tlb", "VPN and ASID: what a lookup must match. Four 74F521 comparators check them against MAR's page "
                    "number and the ASID register: MATCH."),
            ("bus", "PFN: where the page really is. It becomes address bits 31-12 on the bus."),
            ("fault", "V, W, X: read by GAL FAULTB. No V: a TLB miss. A store without W, or a fetch without X: a "
                      "protection fault.")]
    for i, (kind, text) in enumerate(rows):
        yy = 250 + i * 34
        f.area(40, yy - 15, 22, 18, kind, rx=3)
        f.text(72, yy, text, size=13)
    f.text(40, 372, "An address's last 12 bits (the place inside the 4 KiB page) are never stored: they pass from MAR "
                    "to the bus unchanged.", size=13, color=MUTED)
    f.save(out("tlb-entry.svg"))


# ---------------------------------------------------------------------------------------------------------------
def load_timing():
    """A load across one 333 ns microcycle, in phases of 41.7 ns (the CPU card's eighths)."""
    ph = 333.3 / 8
    T = lambda ns: ns / ph
    f = Figure(1240, 830, "The timing of a load through the MMU/data card in one microcycle")
    f.title_block("A load in one microcycle: 333 ns at 3 MHz",
                  "From the commit that loads MAR to the commit that takes the data. First estimates from the parts' "
                  "datasheets; the card is not built.")
    t = Timing(f, 24, 150, 118, row_h=60, name_w=170)
    t.steps(8, ["" for i in range(8)], 130, 690)
    t.signal("CCLK", [(-0.4, 0, 0), (0, 4, 1), (4, 8, 0), (8, 8.4, 1)], CTRL,
             note=("the commit", 0.1))
    t.signal("MAR", [(-0.4, 0, "bus"), (0, T(25), "x"), (T(25), 8.4, "bus")], ADDR,
             note=("takes the address at 0; valid at 25 ns", T(25) + 0.1))
    t.signal("TLB entry", [(-0.4, T(40), "x"), (T(40), 8.4, "bus")], AREA["tlb"][0], note=("out at 40 ns", T(40) + 0.1),
             label_color=AREA["tlb"][0])
    t.signal("BUSCYC", [(-0.4, T(90), 0), (T(90), 8.4, 1)], CTRL, note=("MATCH, no fault: 90 ns", T(90) + 0.1))
    t.signal("A2-A31", [(-0.4, T(110), "x"), (T(110), 8.4, "bus")], ADDR,
             note=("the physical address on the bus: 110 ns", T(110) + 0.1))
    t.signal("-MRD", [(-0.4, T(110), 1), (T(110), 8.2, 0), (8.2, 8.4, 1)], CTRL, note=("the strobe", T(110) + 0.1))
    t.signal("-ACK", [(-0.4, T(140), 1), (T(140), 8.3, 0), (8.3, 8.4, 1)], CTRL,
             note=("the memory card answers", T(140) + 0.1))
    t.signal("D0-D31", [(-0.4, T(140), "z"), (T(140), T(200), "x"), (T(200), 8.3, "bus"), (8.3, 8.4, "z")], DATA,
             note=("data: 200 ns", T(200) + 0.1))
    t.signal("R", [(-0.4, 0, "bus"), (0, T(220), "x"), (T(220), 8.2, "bus")], DATA,
             note=("the address until 0; the data, steered: 220 ns", T(220) + 0.1))
    for ns, lab in [(k * 333.3 / 8, "%d" % round(k * 333.3 / 8)) for k in range(8)] + [(333.3, "333 ns")]:
        x = t.X(T(ns))
        f.path("M%g,%g L%g,%g" % (x, 694, x, 702), INK, 1.5)
        f.text(x, 718, lab, size=12, anchor="middle")
    f.text(24, 760, "The strobe, -ACK and the data end a little after the next commit, as on the bus-cycle picture. "
                    "A slow card would also pull -WAIT, and the whole microcycle would repeat.", size=13)
    t.key(24, 800)
    f.save(out("load-timing.svg"))


# ---------------------------------------------------------------------------------------------------------------
def steering():
    f = Figure(1180, 600, "Load steering: a signed byte from lane 1 moved to the bottom of R and extended")
    f.title_block("Load steering: LB r1, 9(r2), the byte at 0x0012_3239, in lane 1",
                  "The byte arrives in lane 1 of the data bus. GAL STEER sends it to R's bits 7-0 and fills the "
                  "rest with copies of its top bit.")
    bw, gap, x0 = 230, 20, 110
    X = lambda i: x0 + (3 - i) * (bw + gap)     # byte 3 at the left, as the bits are written
    yl, yr = 140, 400
    lane = {3: "??", 2: "??", 1: "F4", 0: "??"}
    for i in range(4):
        x = X(i)
        on = i == 1
        f.rect(x, yl, bw, 56, stroke=DATA if on else RULE, fill="#dcfce7" if on else "#f9fafb", sw=3 if on else 1.5)
        f.text(x + bw / 2, yl + 36, lane[i], size=20, anchor="middle", mono=True, weight="bold",
               color=INK if on else MUTED)
        f.text(x + bw / 2, yl - 10, "lane %d: D%d-D%d" % (i, 8 * i + 7, 8 * i), size=13, anchor="middle",
               color=DATA if on else MUTED, weight="bold" if on else "normal")
    f.text(x0 - 12, yl + 34, "the bus", size=13, anchor="end", color=MUTED)
    f.text(X(1) + bw + 8, yl + 86, "BE1: the only lane enabled", size=12, color=CTRL, weight="bold")
    f.text(X(3), yl + 86, "?? : driven by the memory card, not used", size=12, color=MUTED)
    rv = {3: "FF", 2: "FF", 1: "FF", 0: "F4"}
    for i in range(4):
        x = X(i)
        f.area(x, yr, bw, 56, "steer", sw=2.5)
        f.text(x + bw / 2, yr + 36, rv[i], size=20, anchor="middle", mono=True, weight="bold")
        f.text(x + bw / 2, yr + 80, "R bits %d-%d" % (8 * i + 7, 8 * i), size=13, anchor="middle", color=MUTED)
    f.text(x0 - 12, yr + 34, "R", size=16, anchor="end", color=DATA, weight="bold")
    # lane 1 down to R's byte 0
    xs, xe = X(1) + bw / 2, X(0) + bw / 2
    f.wire([(xs, yl + 56), (xs, 280), (xe, 280), (xe, yr - 2)], DATA, 4, head=15)
    f.text(xe + 10, 330, "lane 1 to R's bits 7-0", size=13, color=DATA, weight="bold")
    f.text(X(0) + 6, yr + 52, "bit 7", size=11, color=CTRL, weight="bold")
    # the fill: bit 7 copied into bytes 1-3
    f.wire([(X(0) + 20, yr + 56), (X(0) + 20, yr + 106), (X(3) + 24, yr + 106), (X(3) + 24, yr + 58)],
           CTRL, 2.5, dash="6 4")
    for i in (1, 2):
        f.wire([(X(i) + 24, yr + 106), (X(i) + 24, yr + 58)], CTRL, 2.5, dash="6 4")
    f.text(X(3), yr + 132, "the fill: bit 7 of F4 is 1, so R's bits 31-8 are all 1s (FF)", size=13, color=CTRL,
           weight="bold", anchor="start")
    f.text(24, 572, "R now carries 0xFFFF_FFF4, which is -12: a negative byte stays negative in 32 bits. An unsigned "
                    "load (LBU) fills with 0s instead.", size=13)
    f.save(out("steering.svg"))


# ---------------------------------------------------------------------------------------------------------------
def arbiter():
    f = Figure(1180, 560, "The bus arbiter: requests from slots 0 and 3 to 9, one grant at a time, by priority")
    f.title_block("The arbiter: one master at a time",
                  "GAL ARB on this card. Each slot that may be master has its own request and grant wires.")
    slots = [0, 3, 4, 5, 6, 7, 8, 9]
    ax, ay, aw, ah = 520, 150, 190, 330
    f.chip(ax, ay, aw, ah, "bus", "U65 GAL ARB", "the arbiter", "clocked by CLK", size=15)
    for i, s in enumerate(slots):
        y = 162 + i * 40
        f.area(60, y, 140, 30, "off", rx=4)
        f.text(130, y + 20, "slot %d%s" % (s, " (debug)" if s == 0 else ""), size=13, anchor="middle",
               weight="bold")
        f.wire([(200, y + 9), (ax - 2, y + 9)], CTRL, 2)
        f.wire([(ax, y + 22), (202, y + 22)], CTRL, 2, dash="6 4")
        if i == 0:
            f.text(300, y + 4, "-BREQ0 in", size=11, color=CTRL, weight="bold")
            f.text(390, y + 4, "-BGNT0 out (dashed)", size=11, color=CTRL, weight="bold")
    f.chip(ax + 10, 76, aw - 20, 40, "bus", "U46 GAL LOCKG", None, None, size=12)
    f.wire([(ax + aw / 2, 118), (ax + aw / 2, ay - 2)], CTRL, 2.5)
    f.text(ax + aw / 2 + 8, 138, "-LOCK: while low, no new grant", size=12, color=CTRL, weight="bold")
    f.text(60, 492, "Slots 1 and 2 (the CPU card and this card) never ask.", size=12, color=MUTED)
    # the priority ladder
    px = 790
    f.text(px, 172, "Who wins, when several ask at once:", size=14, weight="bold")
    order = ["slot 0, the debug card", "slot 9", "slot 8", "slot 7", "slot 6", "slot 5", "slot 4", "slot 3"]
    for i, s in enumerate(order):
        f.badge(px + 14, 204 + i * 32, i + 1, AREA["bus"][0], r=11)
        f.text(px + 36, 209 + i * 32, s, size=13)
    f.text(24, 506, "At a rising edge of CLK, if no grant is out and -LOCK is high, ARB grants the first request in "
                    "that order. The master keeps the bus while it holds its request;", size=13)
    f.text(24, 526, "when it lets go, its grant drops at the next edge. With no grant out the bus is this card's, "
                    "for the CPU.", size=13)
    f.legend(24, 550, [("wire", CTRL, "a request (-BREQ), into ARB")], size=12)
    f.path("M%g,%g L%g,%g" % (300, 546, 336, 546), CTRL, 2.5, dash="6 4")
    f.text(344, 550, "a grant (-BGNT), back to the slot", size=12)
    f.save(out("arbiter.svg"))


# ---------------------------------------------------------------------------------------------------------------
def bit_strip(f, x, y, bits, cw, fields, values, ch=40, labels=(31, 18, 17, 12, 11, 0)):
    """bits: the high bit; fields: [(hi, lo, kind)]; values: {bit: 0/1}. Bit numbers above, at labels."""
    for hi, lo, kind in fields:
        s, fill = AREA[kind]
        x0 = x + (bits - hi) * cw
        f.rect(x0, y, (hi - lo + 1) * cw, ch, stroke=s, fill=fill, sw=2.5, rx=4)
        for b in range(lo, hi + 1):
            bx = x + (bits - b) * cw
            if b != lo:
                f.path("M%g,%g L%g,%g" % (bx + cw, y + 6, bx + cw, y + ch - 6), s, 0.8)
            f.text(bx + cw / 2, y + ch / 2 + 6, str(values.get(b, 0)), size=15, anchor="middle", mono=True,
                   weight="bold")
    for b in labels:
        if b <= bits:
            f.text(x + (bits - b) * cw + cw / 2, y - 8, str(b), size=11, anchor="middle", color=MUTED)


def worked_example():
    f = Figure(1240, 800, "LB r1, 9(r2) in user mode: the address 0x0040_1239 followed through the TLB to the bus as "
                          "0x0012_3239")
    f.title_block("A signed byte load, end to end: LB r1, 9(r2), in user mode, process 5",
                  "r2 = 0x0040_1230, so MAR = 0x0040_1239. The page 0x00401 is in the TLB, mapped to physical page "
                  "0x00123.")
    cw, x = 30, 150
    va = 0x00401239
    f.badge(40, 146, 1, INK)
    f.text(62, 151, "MAR", size=15, weight="bold")
    bit_strip(f, x, 126, 31, cw, [(31, 18, "tlb"), (17, 12, "mar"), (11, 0, "glue")],
              {b: va >> b & 1 for b in range(32)})
    for (hi, lo, lines_) in ((31, 18, ["the page number is bits 31-12, 0x00401:", "all 20 are compared with the VPN"]),
                             (17, 12, ["the index:", "000001 = entry 1"]),
                             (11, 0, ["the place in the page, 0x239:", "passes straight through"])):
        cx = x + (31 - hi) * cw + (hi - lo + 1) * cw / 2
        f.lines(cx, 192, lines_, size=12, anchor="middle", color=MUTED)
    # the entry
    f.badge(40, 300, 2, INK)
    f.text(62, 305, "the TLB", size=15, weight="bold")
    f.text(62, 323, "entry 1, data half", size=12, color=MUTED)
    ecw = 18.4
    ex = 180
    entry_strip(f, ex, 280, ecw, values={"VPN": "0x00401", "ASID": "5", "PFN": "0x00123", "V": "1", "W": "1",
                                         "X": "0"})
    ix = x + (31 - 17) * cw + 3 * cw
    f.wire([(ix, 228), (ix, 252)], ADDR, 2.5)
    f.text(ix + 8, 248, "selects entry 1", size=12, color=ADDR, weight="bold")
    # the comparison
    f.badge(40, 400, 3, INK)
    f.text(62, 405, "the comparison", size=15, weight="bold")
    vx = ex + (50 - 19) * ecw + 10 * ecw
    ax_ = ex + (50 - 27) * ecw + 4 * ecw
    f.wire([(vx, 326), (vx, 380)], CTRL, 2.5)
    f.wire([(ax_, 326), (ax_, 380)], CTRL, 2.5)
    f.area(ax_ - 140, 382, vx - ax_ + 180, 40, "tlb", rx=6)
    f.text((ax_ - 140 + vx + 40) / 2, 408, "VPN = MAR's page number, ASID = 5 = the ASID register: MATCH", size=13,
           anchor="middle", weight="bold")
    f.area(1060, 382, 150, 40, "cregs", rx=6)
    f.text(1135, 408, "ASID register: 5", size=13, anchor="middle", weight="bold")
    f.wire([(1058, 402), (vx + 42, 402)], CTRL, 2.5)
    # the checks
    f.badge(40, 478, 4, INK)
    f.text(62, 483, "the checks", size=15, weight="bold")
    f.area(200, 456, 760, 46, "fault", rx=6)
    f.text(580, 485, "a byte: aligned; user mode, lower half; valid; a load needs neither W nor X: no fault, BUSCYC",
           size=13, anchor="middle", weight="bold")
    # the physical address
    pa = 0x00123239
    f.badge(40, 590, 5, INK)
    f.text(62, 595, "on the bus", size=15, weight="bold")
    bit_strip(f, x, 570, 31, cw, [(31, 12, "bus"), (11, 2, "glue")], {b: pa >> b & 1 for b in range(32)},
              labels=(31, 12, 11, 2))
    f.rect(x + 30 * cw, 570, 2 * cw, 40, stroke=CTRL, fill=PAPER, sw=2, rx=4, dash="4 3")
    f.text(x + 31 * cw, 596, "BE1", size=13, anchor="middle", color=CTRL, weight="bold")
    f.text(x + 31 * cw, 562, "1-0", size=11, anchor="middle", color=MUTED)
    px = ex + (50 - 47) * ecw + 10 * ecw
    f.wire([(px, 326), (px, 454)], ADDR, 2.5, arrow=None)
    f.wire([(px, 504), (px, 566)], ADDR, 2.5)
    f.text(px + 8, 548, "the PFN, 0x00123", size=12, color=ADDR, weight="bold")
    ox = x + (31 - 5) * cw
    f.wire([(ox, 228), (ox, 240), (1220, 240), (1220, 540), (ox, 540), (ox, 566)], ADDR, 2.5)
    f.lines(1212, 520, ["the place in", "the page"], size=12, color=ADDR, weight="bold", anchor="end")
    f.lines(x + 16 * cw, 640, ["0x0012_3239 goes out on A2-A31 with -MRD; bits 1-0 become one byte enable, BE1.",
                               "The memory card for the bottom 16 MiB answers with the byte 0xF4 in lane 1;",
                               "the steering puts 0xFFFF_FFF4 (-12) on R for r1"],
            size=13, anchor="middle")
    f.legend(24, 766, [("tlb", "the TLB, and what it compares"), ("mar", "the index"), ("fault", "the checks"),
                       ("bus", "the physical page, to the bus"), ("glue", "the place in the page, unchanged"),
                       ("cregs", "a control register")], size=12)
    f.legend(24, 790, [("wire", ADDR, "address bits"), ("wire", CTRL, "compared")], size=12)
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


U = lambda a, b: ["U%d" % i for i in range(a, b + 1)]
GROUPS = {
    "mar": U(1, 25),
    "tlb": U(26, 45),
    "fault": U(47, 49),
    "bus": U(46, 46) + U(50, 66) + ["RN1", "RN2", "R1"],
    "cregs": U(67, 92),
    "steer": U(115, 127),
    "glue": U(93, 114) + U(128, 130) + ["RN3"],
}
TAG = {"U1": "MMUCTL", "U10": "MAR", "U18": "shadow PC", "U28": "TLB RAM", "U42": "74F521", "U47": "FAULTA",
       "U60": "STROBE", "U65": "ARB", "U75": "TLBHI", "U115": "STEER"}


def tinted_render():
    """The KiCad render turned to stand connector down, each part tinted in its area's colour."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(RENDER).convert("RGBA")
    W, H = im.size
    # board mm -> pixels of the render as drawn (bus at the left): the same frame as the CPU card's render, 340 x
    # 366.7 mm at 6.389 px/mm from (77, 28). Then a quarter turn counter-clockwise: drawn (x, y) -> (y, W - x).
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
    for ref, text in (("J1", "J1: the bus"), ("J2", "J2: the bus"), ("J3", "J3: the local link")):
        x0, y0, x1, y1 = boxes[ref]
        (ax, ay), (bx, by) = P(x0, y0), P(x1, y1)
        tags.append(((ax + bx) / 2, min(ay, by), text, "#1f2328"))
    im = Image.alpha_composite(im, over)
    d = ImageDraw.Draw(im)
    for cx, ty, text, line in tags:
        w = d.textlength(text, font=font)
        box = [cx - w / 2 - 7, ty - 40, cx + w / 2 + 7, ty - 4]
        d.rounded_rectangle(box, 5, fill=(255, 255, 255, 240), outline=hexrgb(line) + (255,), width=4)
        d.text((cx - w / 2, ty - 38), text, font=font, fill=(31, 35, 40, 255))
    legend = [("mar", "MAR, shadow PC"), ("tlb", "TLB"), ("fault", "faults"), ("bus", "the bus, arbiter, lock"),
              ("steer", "load steering"), ("cregs", "control registers"), ("glue", "R's sources, glue")]
    lf = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 40)
    cols, lh = 4, 66
    rows = (len(legend) + cols - 1) // cols
    top = 90
    full = Image.new("RGBA", (im.width + 40, im.height + top + 40 + lh * rows), (255, 255, 255, 255))
    full.paste(im, (20, top))
    d = ImageDraw.Draw(full)
    d.text((24, 22), "The card standing in the machine, its connectors along the bottom. (The board's own printing "
                     "is still upside down.)", font=lf,
           fill=(87, 96, 106, 255))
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
    address_space()
    tlb_entry()
    load_timing()
    steering()
    arbiter()
    worked_example()
    tinted_render()
