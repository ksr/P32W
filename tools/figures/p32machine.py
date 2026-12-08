"""The P32W machine as one picture, shared by every card's "how it works" page: the backplane lying flat with its ten
slots, the cards standing in it, and the bus as three coloured lines (address, data, control).

    from p32machine import in_the_machine
    in_the_machine(path, "mem", links)     draws the machine with the memory card marked

The slots are as docs/backplane.md gives them: slot 0 the debug card, slot 1 the CPU card, slot 2 the MMU / data
card, slots 3 to 9 for the memory, I/O, disk and video cards in any order. Slots 3 to 9 are drawn in one possible
arrangement, and the picture says so.
"""
from cardfig import Figure, AREA, ADDR, DATA, CTRL, INK, MUTED, RULE

# (slot, key, name, a few words). The key is the card's how-it-works page: docs/<key>-how-it-works.md.
CARDS = [
    (0, "debug-card", "Debug", ["the test bench:", "records the bus;", "driven from a Mac,", "can run cycles", "of its own"]),
    (1, "cpu-card", "CPU", ["runs the program;", "makes CLK, the", "clock every card", "uses"]),
    (2, "mmu-card", "MMU / data", ["the CPU's door to", "the bus: turns", "addresses into", "physical ones and", "runs each cycle"]),
    (3, "mem-card", "Memory", ["window 0:", "RAM and the", "boot ROM"]),
    (4, "mem-card", "Memory", ["window 1:", "more RAM"]),
    (5, "io-card", "I/O", ["serial ports and", "the console, the", "timer and clock,", "USB, the network"]),
    (6, "disk-card", "Disk", ["the disks;", "can copy to", "memory by itself", "(DMA)"]),
    (7, "video-card", "Video", ["the screen,", "the keyboard", "and the mouse"]),
    (8, None, "free", ["room for two", "more memory", "cards"]),
    (9, None, "free", []),
]

LINE_Y = {ADDR: 452, DATA: 470, CTRL: 488}


def in_the_machine(path, mark, links, title, sub, notes=()):
    """mark: the key of the card the page is about (every card with that key is drawn heavier).
    links: {slot: [(colour, 'in' | 'out' | 'both'), ...]}: the arrows between a card and the bus; a slot without an
    entry gets no arrows. notes: extra lines of text under the legend."""
    f = Figure(1320, 600 + 18 * (len(notes) + (mark == "backplane")), title)
    f.title_block(title, sub)
    w, gap, x0, top, bot = 110, 6, 40, 150, 420
    board = mark == "backplane"
    # the local link: J3 joins slots 0, 1 and 2 only
    f.rect(x0 - 6, 92, 3 * w + 2 * gap + 12, 30, stroke=MUTED, fill="#f3f4f6", rx=4)
    f.text(x0 + (3 * w + 2 * gap) / 2, 112, "the local link (J3): slots 0, 1 and 2 only", size=12, anchor="middle",
           color=MUTED)
    for slot, key, name, words in CARDS:
        x = x0 + slot * (w + gap)
        f.path("M%g,122 L%g,%g" % (x + w - 12, x + w - 12, top), MUTED, 1.5) if slot < 3 else None
        if key is None:
            f.rect(x, top, w, bot - top, stroke=MUTED, fill="#ffffff", dash="5 4")
        else:
            kind = "mark" if key == mark else "off"
            f.area(x, top, w, bot - top, kind, sw=3.5 if key == mark else 1.5)
        f.text(x + 8, top - 8, "slot %d" % slot, size=12, color=MUTED, weight="bold")
        f.text(x + w / 2, top + 24, name, size=14, anchor="middle", weight="bold",
               color=AREA["mark"][0] if key == mark else (INK if key else MUTED))
        f.lines(x + 10, top + 50, words, size=12, gap=17, color=INK if key else MUTED)
        for j, (c, d) in enumerate(links.get(slot, [])):
            lx = x + 30 + j * 28
            y1, y2 = bot, LINE_Y[c]
            # the wire stops at the backplane's edge, so an arrowhead pointing down shows on white
            f.wire([(lx, y1), (lx, 437)] if d == "out" else [(lx, 437), (lx, y1)], c, 2.5,
                   arrow="both" if d == "both" else "end")
            f.wire([(lx, 437), (lx, y2)], c, 2.5, arrow=None)
    # the backplane and the bus on it; past slot 9, the back: the parts no card holds, and the power entry
    right = x0 + 10 * (w + gap) - gap
    end = 1300
    f.rect(x0 - 10, 438, end - x0 + 10, 64, stroke=INK, fill="#fafafa", rx=4, sw=4 if board else 1.5)
    for c, y in LINE_Y.items():
        f.path("M%g,%g L%g,%g" % (x0, y, right + 14, y), c, 4)
    f.path("M%g,442 L%g,498" % (right + 22, right + 22), MUTED, 1, dash="3 3")
    f.lines(right + 30, 456, ["the back:", "pull-ups,", "clock end,", "power in"], size=11, gap=12, color=MUTED)
    f.wire([(end - 8, 330), (end - 8, 436)], AREA["brown"][0], 4)
    f.lines(end - 14, 296, ["+5 V", "supply"], size=12, anchor="middle", weight="bold", gap=15, color=AREA["brown"][0])
    f.text(x0, 528, "The backplane (the bar above) lies flat; each card stands in it on three 96-pin connectors (J1, J2, J3). "
                    "Slots 3 to 9 take any of the general cards: this is one possible arrangement.", size=13)
    f.legend(x0, 560, [("wire", ADDR, "address"), ("wire", DATA, "data"), ("wire", CTRL, "control: strobes, -ACK, CLK")]
             + ([] if board else [("mark", "the card on this page")]), size=12)
    if board:
        notes = ("The heavy outline is the backplane, the board on this page.",) + tuple(notes)
    f.text(x0 + 720, 560, "arrow into a card: it listens; out of a card: it drives", size=12, color=MUTED)
    for i, n in enumerate(notes):
        f.text(x0, 588 + 18 * i, n, size=12, color=MUTED)
    f.save(path)
