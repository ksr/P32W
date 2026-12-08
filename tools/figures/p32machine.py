"""The P32W machine as one picture, shared by every card's "how it works" page: the backplane lying flat with its ten
slots, the cards standing in it, and the bus as three coloured lines (address, data, control).

    from p32machine import in_the_machine
    in_the_machine(path, "mem", links)     draws the machine with the memory card marked
    bus_cycle(path)                         one read and one write on the bus, against CLK

The slots are as docs/backplane.md gives them: slot 0 the debug card, slot 1 the CPU card, slot 2 the MMU/data
card, slots 3 to 9 for the memory, I/O, disk and video cards in any order. Slots 3 to 9 are drawn in one possible
arrangement, and the picture says so.
"""
from cardfig import Figure, Timing, AREA, ADDR, DATA, CTRL, INK, MUTED, RULE

# (slot, key, name, a few words). The key is the card's how-it-works page: docs/<key>-how-it-works.md.
CARDS = [
    (0, "debug-card", "Debug", ["test equipment:", "records the bus", "and the local", "link; can run", "bus cycles"]),
    (1, "cpu-card", "CPU", ["runs the", "program; makes", "the clock CLK", "and the reset"]),
    (2, "mmu-card", "MMU/data", ["does the CPU's", "bus reads and", "writes; its MMU", "(memory", "management", "unit) maps the", "addresses"]),
    (3, "mem-card", "Memory", ["RAM for the", "first 16 MiB,", "and the boot", "ROM"]),
    (4, "mem-card", "Memory", ["RAM for the", "next 16 MiB"]),
    (5, "io-card", "I/O", ["serial ports,", "the console,", "timer, clock,", "USB, network"]),
    (6, "disk-card", "Disk", ["the disks; can", "copy to and", "from memory by", "itself (DMA)"]),
    (7, "video-card", "Video", ["the screen,", "keyboard and", "mouse"]),
    (8, None, "free", ["room for more", "memory cards"]),
    (9, None, "free", []),
]

LINE_Y = {ADDR: 410, DATA: 428, CTRL: 446}
LINK = "#1f2328"          # the local link on J3: ink, as in the backplane page's wiring picture
LINK_Y = 466


def in_the_machine(path, mark, links, title, sub, notes=(), j3=False):
    """mark: the key of the card the page is about (every card with that key is drawn heavier).
    links: {slot: [(colour, 'in' | 'out' | 'both') or (colour, direction, label), ...]}: the arrows between a card and
    the bus, with an optional signal name beside the arrow; a slot without an entry gets no arrows.
    j3: give slots 0, 1 and 2 a black two-way arrow to the local link too (the link itself is always drawn).
    notes: extra lines of text under the legend."""
    board = mark == "backplane"
    notes = (("The heavy outline is the backplane, the board on this page.",) if board else ()) + tuple(notes)
    f = Figure(1320, 618 + 18 * len(notes), title)
    f.title_block(title, sub)
    w, gap, x0, top, bot = 110, 6, 40, 150, 330
    bar0, bar1 = 396, 480
    # the frame seen from the side: the backplane flat, the cards standing in it edge-on
    sx, sy = 960, 118
    f.text(sx, 70, "Seen from the side:", size=12, color=MUTED, weight="bold")
    f.rect(sx, sy, 10 * 30 + 4, 7, stroke=INK, fill="#d1d5db", rx=1, sw=1)
    for i in range(10):
        cx = sx + 8 + i * 30
        f.rect(cx, sy - 38, 3, 38, stroke=AREA["mark"][0] if CARDS[i][1] == mark else INK,
               fill="#e5e7eb", rx=0, sw=1.2)
    f.text(sx - 8, sy + 8, "slot 0", size=11, color=MUTED, anchor="end")
    f.text(sx + 10 * 30 + 12, sy + 8, "slot 9", size=11, color=MUTED)
    for slot, key, name, words in CARDS:
        x = x0 + slot * (w + gap)
        if key is None:
            f.rect(x, top, w, bot - top, stroke=MUTED, fill="#ffffff", dash="5 4")
        else:
            kind = "mark" if key == mark else "off"
            f.area(x, top, w, bot - top, kind, sw=3.5 if key == mark else 1.5)
        f.text(x + 8, top - 8, "slot %d" % slot, size=12, color=MUTED, weight="bold")
        f.text(x + w / 2, top + 24, name, size=14, anchor="middle", weight="bold",
               color=INK if key else MUTED)
        f.lines(x + 9, top + 50, words, size=12, gap=17, color=INK if key else MUTED)
        arrows = list(links.get(slot, [])) + ([(LINK, "both")] if j3 and slot < 3 else [])
        for j, link in enumerate(arrows):
            c, d = link[0], link[1]
            lx = x + 17 + j * 25
            y2 = LINK_Y if c == LINK else LINE_Y[c]
            # the wire stops at the backplane's edge, so an arrowhead pointing down shows on white
            f.wire([(lx, bot), (lx, bar0 - 1)] if d == "out" else [(lx, bar0 - 1), (lx, bot)], c, 4,
                   arrow="both" if d == "both" else "end", head=17)
            f.wire([(lx, bar0 - 1), (lx, y2)], c, 4, arrow=None)
            if len(link) > 2:
                f.text(lx + 7, bot - 6, link[2], size=12, color=c, weight="bold")
    # the backplane and the bus on it; past slot 9, the back: the parts no card holds, and the power entry
    right = x0 + 10 * (w + gap) - gap
    end = 1300
    f.rect(x0 - 10, bar0, end - x0 + 10, bar1 - bar0, stroke=INK, fill="#fafafa", rx=4, sw=4 if board else 1.5)
    for c, y in LINE_Y.items():
        f.path("M%g,%g L%g,%g" % (x0, y, right + 14, y), c, 4)
    # the local link: J3 joins slots 0, 1 and 2 only (docs/bus.md: the CPU <-> MMU/data link, the debug card a
    # third drop)
    f.path("M%g,%g L%g,%g" % (x0, LINK_Y, x0 + 3 * w + 2 * gap - 10, LINK_Y), LINK, 4)
    f.text(x0 + 3 * w + 2 * gap + 4, LINK_Y + 5, "J3, the local link, slots 0 to 2 only: the CPU card's own wires to the MMU/data card (and the debug card)", size=12, color=INK,
           weight="bold")
    f.path("M%g,%g L%g,%g" % (right + 22, bar0 + 4, right + 22, bar1 - 4), MUTED, 1, dash="3 3")
    f.lines(right + 30, bar0 + 15, ["the back:", "pull-ups,", "the resistor", "ending CLK,", "power in"], size=11, gap=13,
            color=MUTED)
    f.wire([(end - 8, 260), (end - 8, bar0 - 2)], AREA["brown"][0], 4)
    f.lines(end - 14, 226, ["+5 V", "supply"], size=12, anchor="middle", weight="bold", gap=15, color=AREA["brown"][0])
    f.lines(x0, 506, ["The backplane (the bar) lies flat; each card stands in it on three 96-pin connectors, J1, J2 "
                      "and J3. Each coloured line stands for many wires.",
                      "Slots 3 to 9 take the memory, I/O, disk and video cards in any order: this is one arrangement."],
            size=13, gap=18)
    f.legend(x0, 556, [("wire", ADDR, "address"), ("wire", DATA, "data"), ("wire", CTRL, "control: strobes, -ACK, clock, reset, interrupts"),
                       ("wire", LINK, "the local link (J3)")]
             + ([] if board else [("mark", "the card on this page")]), size=12)
    f.text(x0, 584, "An arrow into a card: the card listens to those lines. An arrow out of a card: the card drives "
                    "them. A two-headed arrow: the card does both. Only some arrows are drawn: every card is on the bus.", size=12)
    for i, n in enumerate(notes):
        f.text(x0, 610 + 18 * i, n, size=12, color=MUTED)
    f.save(path)


def bus_cycle(path, notes=()):
    """One ordinary read and one ordinary write on the bus, back to back, as every card sees them. The times are the
    design figures the memory page draws (docs/mem-card-how-it-works.md, timing; docs/bus.md; mmu-card-theory §6):
    the MMU/data card puts out the address, byte enables, strobe and a write's data together, about 110 ns into the
    cycle, gated by its BUSCYC; the addressed card pulls -ACK low once it has decoded the address; the master checks
    -ACK at the CLK edge that ends the cycle, and a read's data is taken there."""
    ns = lambda t: t * 1000 / 6.0          # time in half-cycles of CLK: 1 = 166.7 ns at 3 MHz
    f = Figure(1240, 680 + 18 * len(notes), "One read and one write on the bus, against the clock CLK")
    f.title_block("One bus cycle: a read, then a write",
                  "Each cycle is one period of CLK: 333 ns at 3 MHz. CLK is high in its first half and low in its "
                  "second. The master here is the MMU/data card, for the CPU.")
    t = Timing(f, 24, 140, 230, row_h=52, name_w=150)
    t.steps(4, ["first half", "second half", "first half", "second half"], 120, 520)
    for a, words in ((0, "cycle 1: a read"), (2, "cycle 2: a write")):
        f.text((t.X(a) + t.X(a + 2)) / 2, 96, words, size=15, anchor="middle", weight="bold")
    t.signal("CLK", [(-0.1, 0, 0), (0, 1, 1), (1, 2, 0), (2, 3, 1), (3, 4, 0), (4, 4.3, 1)], CTRL)
    t.signal("A2-A31, BE", [(0, 0.66, "x"), (0.66, 2.1, "bus"), (2.1, 2.66, "x"), (2.66, 4.1, "bus"), (4.1, 4.3, "x")],
             ADDR, note=("from the master: valid from about 110 ns", 0.68))
    t.signal("-MRD", [(0, 0.66, 1), (0.66, 2.05, 0), (2.05, 4.3, 1)], CTRL)
    t.signal("-MWR", [(0, 2.66, 1), (2.66, 4.05, 0), (4.05, 4.3, 1)], CTRL)
    t.signal("D0-D31", [(0, 0.84, "z"), (0.84, 1.2, "x"), (1.2, 2.12, "bus"), (2.12, 2.66, "z"), (2.66, 4.12, "bus"),
                        (4.12, 4.3, "z")], DATA)
    f.text(t.X(1.22), t.y0 + (t.row - 1) * t.rh + 50, "read: from the card that answers", size=12, color=MUTED,
           italic=True)
    f.text(t.X(2.68), t.y0 + (t.row - 1) * t.rh + 50, "write: from the master", size=12, color=MUTED, italic=True)
    t.signal("-ACK", [(0, 0.84, 1), (0.84, 2.1, 0), (2.1, 2.84, 1), (2.84, 4.1, 0), (4.1, 4.3, 1)], CTRL,
             note=("the card that owns the address answers", 1.03))
    t.signal("-WAIT", [(-0.1, 4.3, 1)], CTRL, note=("high: no card asks for more time", 0.1))
    # the edges that end the cycles
    for e, words in ((2, ["The read ends: the master checks", "-ACK and takes the data."]),
                     (4, ["The write ends: the master", "checks -ACK."])):
        f.wire([(t.X(e), 590), (t.X(e), 548)], CTRL, 2.5)
        f.lines(t.X(e) - 8, 574, words, size=12, weight="bold", color=CTRL, anchor="end", gap=15)
    for tt in (0, 0.66, 1, 2):
        x = t.X(tt)
        f.path("M%g,%g L%g,%g" % (x, 522, x, 530), INK, 1.5)
        f.text(x, 544, "%d ns" % round(ns(tt)), size=11, anchor="middle", color=INK)
    f.lines(24, 618, ["If -ACK is still high at the end, no card answered that address: a bus error. A slow card pulls "
                      "-WAIT low, and the cycle takes another period of CLK."], size=12, gap=16, color=MUTED)
    for i, n in enumerate(notes):
        f.text(24, 636 + 18 * i, n, size=12, color=MUTED)
    t.key(24, 662 + 18 * len(notes))
    f.save(path)
