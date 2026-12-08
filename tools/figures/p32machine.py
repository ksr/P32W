"""The P32W machine as one picture, shared by every card's "how it works" page: the backplane lying flat with its ten
slots, the cards standing in it, and the bus as three coloured lines (address, data, control).

    from p32machine import in_the_machine
    in_the_machine(path, "mem", links)     draws the machine with the memory card marked

The slots are as docs/backplane.md gives them: slot 0 the debug card, slot 1 the CPU card, slot 2 the MMU/data
card, slots 3 to 9 for the memory, I/O, disk and video cards in any order. Slots 3 to 9 are drawn in one possible
arrangement, and the picture says so.
"""
from cardfig import Figure, AREA, ADDR, DATA, CTRL, INK, MUTED, RULE

# (slot, key, name, a few words). The key is the card's how-it-works page: docs/<key>-how-it-works.md.
CARDS = [
    (0, "debug-card", "Debug", ["the test bench:", "records the bus", "and can run bus", "cycles itself;", "run from a Mac"]),
    (1, "cpu-card", "CPU", ["runs the program;", "makes CLK, the", "clock every card", "uses"]),
    (2, "mmu-card", "MMU/data", ["the CPU's door to", "the bus: turns", "addresses into", "physical ones and", "runs each cycle"]),
    (3, "mem-card", "Memory", ["window 0:", "RAM and the", "boot ROM"]),
    (4, "mem-card", "Memory", ["window 1:", "more RAM"]),
    (5, "io-card", "I/O", ["serial ports and", "the console, the", "timer and clock,", "USB, the network"]),
    (6, "disk-card", "Disk", ["the disks; can", "read and write", "memory on its", "own (DMA)"]),
    (7, "video-card", "Video", ["the screen,", "the keyboard", "and the mouse"]),
    (8, None, "free", ["room for two", "more memory", "cards"]),
    (9, None, "free", []),
]

LINE_Y = {ADDR: 452, DATA: 470, CTRL: 488}


def in_the_machine(path, mark, links, title, sub, notes=()):
    """mark: the key of the card the page is about (every card with that key is drawn heavier).
    links: {slot: [(colour, 'in' | 'out' | 'both') or (colour, direction, label), ...]}: the arrows between a card and
    the bus, with an optional signal name beside the arrow; a slot without an entry gets no arrows.
    notes: extra lines of text under the legend."""
    f = Figure(1320, 626 + 18 * (len(notes) + (mark == "backplane")), title)
    f.title_block(title, sub)
    w, gap, x0, top, bot = 110, 6, 40, 150, 372
    board = mark == "backplane"
    # the local link: J3 joins slots 0, 1 and 2 only (docs/bus.md: the CPU <-> MMU/data link, the debug card a
    # third drop)
    f.rect(x0 - 6, 92, 3 * w + 2 * gap + 12, 30, stroke=MUTED, fill="#f3f4f6", rx=4)
    f.text(x0 + (3 * w + 2 * gap) / 2, 112, "J3, the local link: CPU to MMU/data, debug on it too", size=12,
           anchor="middle", color=MUTED)
    # the frame seen from the side: the backplane flat, the cards standing in it edge-on
    sx, sy = 960, 118
    f.text(sx, 70, "Seen from the side:", size=12, color=MUTED, weight="bold")
    f.rect(sx, sy, 10 * 30 + 4, 7, stroke=INK, fill="#d1d5db", rx=1, sw=1)
    for i in range(10):
        cx = sx + 8 + i * 30
        f.rect(cx, sy - 38, 3, 38, stroke=AREA["mark"][0] if CARDS[i][1] == mark else INK,
               fill="#e5e7eb", rx=0, sw=1.2)
    f.text(sx - 8, sy + 8, "slot 0, the front", size=11, color=MUTED, anchor="end")
    f.text(sx + 10 * 30 + 12, sy + 8, "slot 9", size=11, color=MUTED)
    for slot, key, name, words in CARDS:
        x = x0 + slot * (w + gap)
        f.path("M%g,122 L%g,%g" % (x + w / 2, x + w / 2, top), MUTED, 1.5) if slot < 3 else None
        if key is None:
            f.rect(x, top, w, bot - top, stroke=MUTED, fill="#ffffff", dash="5 4")
        else:
            kind = "mark" if key == mark else "off"
            f.area(x, top, w, bot - top, kind, sw=3.5 if key == mark else 1.5)
        f.text(x + 8, top - 8, "slot %d" % slot, size=12, color=MUTED, weight="bold")
        f.text(x + w / 2, top + 24, name, size=14, anchor="middle", weight="bold",
               color=AREA["mark"][0] if key == mark else (INK if key else MUTED))
        f.lines(x + 10, top + 50, words, size=12, gap=17, color=INK if key else MUTED)
        for j, link in enumerate(links.get(slot, [])):
            c, d = link[0], link[1]
            lx = x + 24 + j * 31
            y1, y2 = bot, LINE_Y[c]
            # the wire stops at the backplane's edge, so an arrowhead pointing down shows on white
            f.wire([(lx, y1), (lx, 437)] if d == "out" else [(lx, 437), (lx, y1)], c, 4,
                   arrow="both" if d == "both" else "end", head=17)
            f.wire([(lx, 437), (lx, y2)], c, 4, arrow=None)
            if len(link) > 2:
                f.text(lx + 7, bot - 6, link[2], size=12, color=c, weight="bold")
    # the backplane and the bus on it; past slot 9, the back: the parts no card holds, and the power entry
    right = x0 + 10 * (w + gap) - gap
    end = 1300
    f.rect(x0 - 10, 438, end - x0 + 10, 64, stroke=INK, fill="#fafafa", rx=4, sw=4 if board else 1.5)
    for c, y in LINE_Y.items():
        f.path("M%g,%g L%g,%g" % (x0, y, right + 14, y), c, 4)
    f.path("M%g,442 L%g,498" % (right + 22, right + 22), MUTED, 1, dash="3 3")
    f.lines(right + 30, 456, ["the back:", "pull-ups,", "clock end,", "power in"], size=11, gap=12, color=MUTED)
    f.wire([(end - 8, 300), (end - 8, 436)], AREA["brown"][0], 4)
    f.lines(end - 14, 266, ["+5 V", "supply"], size=12, anchor="middle", weight="bold", gap=15, color=AREA["brown"][0])
    f.text(x0, 528, "The backplane (the bar above) lies flat; each card stands in it on three 96-pin connectors, J1, J2 "
                    "and J3. Slots 3 to 9 take the memory, I/O, disk and video cards in any order: this is one "
                    "arrangement.", size=13)
    f.legend(x0, 560, [("wire", ADDR, "address"), ("wire", DATA, "data"), ("wire", CTRL, "control: strobes, -ACK, CLK")]
             + ([] if board else [("mark", "the card on this page")]), size=12)
    f.text(x0, 588, "An arrow into a card: the card listens to those lines. An arrow out of a card: the card drives "
                    "them. Both ways: either.", size=12)
    if board:
        notes = ("The heavy outline is the backplane, the board on this page.",) + tuple(notes)
    for i, n in enumerate(notes):
        f.text(x0, 614 + 18 * i, n, size=12, color=MUTED)
    f.save(path)
