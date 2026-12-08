"""The figures of docs/disk-card-how-it-works.md: the P32W disk card drawn for a hobbyist or a builder who has never
seen the P32W.

    python3 tools/figures/disk_figures.py          writes docs/images/disk-card-*.svg and the tinted render

Every fact drawn here is from docs/disk-card-theory.md, docs/disk-card.md, docs/programmers-guide.md section 6.4, the
netlist generators/card_disk.py (the register map of DKDEC and DKDMA, DKSEQ's three states, DKENG's word sequence,
the jumper order, the 74LS145's and 74HCT85's wiring) and the board hardware/disk-card/kicad/disk-card.kicad_pcb (the
part positions are read from it). The card is not built: the times are the design's (disk-card-theory sections 5, 8).
"""
import math, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cardfig import Figure, name_areas, Timing, AREA, RENDER as RENDER_LINE, ADDR, DATA, CTRL, INK, MUTED, RULE, PAPER  # noqa: E402
from p32machine import in_the_machine  # noqa: E402

# the card's six areas and their colours (the key of the page's table in section 3)
name_areas(bus="violet", cardbus="brown", ports="teal", irq="grey", dma="orange", jump="yellow", mark="off")

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(REPO, "docs", "images")
PCB = os.path.join(REPO, "hardware", "disk-card", "kicad", "disk-card.kicad_pcb")
RENDER = os.path.join(REPO, "hardware", "disk-card", "kicad", "disk-card-render-top.png")


def out(name): return os.path.join(OUT, "disk-card-" + name)


def jumper(f, x, y, fitted):
    """Two pins, with the jumper's cap on them if fitted."""
    for dy in (0, 16):
        f.rect(x, y + dy, 12, 12, stroke=INK, fill="#d4a017", sw=1, rx=2)
    if fitted:
        f.rect(x - 4, y - 4, 20, 36, stroke=INK, fill=INK, sw=1, rx=3)


# ---------------------------------------------------------------------------------------------------------------
def machine():
    links = {1: [(CTRL, "out"), (CTRL, "in", "-IRQ1")],
             2: [(ADDR, "out"), (DATA, "both"), (CTRL, "both")],
             3: [(ADDR, "in"), (DATA, "both"), (CTRL, "both")],
             6: [(ADDR, "both"), (DATA, "both"), (CTRL, "both")]}
    in_the_machine(out("in-the-machine.svg"), "disk-card", links,
                   "Where the disk card sits in the machine",
                   "The disk card answers the CPU's reads and writes of its registers, and can also run cycles of its "
                   "own to memory.",
                   notes=["As a slave the disk card (slot 6, one possible place) hears the address from the MMU/data "
                          "card and answers. As a master, while its DMA engine copies,",
                          "it drives the address and strobes itself, to a memory card (slot 3 drawn as the example); the "
                          "MMU/data card's arbiter grants it the bus. Its interrupt goes to the CPU card, which drives the clock CLK and reset."])


# ---------------------------------------------------------------------------------------------------------------
PORT_ROWS = [  # (offset, [(first byte, bytes, label)], note)
    (0x00, [(0, 1, "data, low byte"), (1, 1, "error / features"), (2, 1, "sector count"), (3, 1, "LBA 7-0")],
     "the task file (-CS0)"),
    (0x04, [(0, 1, "LBA 15-8"), (1, 1, "LBA 23-16"), (2, 1, "drive / head"), (3, 1, "status / command")],
     "the task file (-CS0)"),
    (0x08, [(k, 1, "-") for k in range(4)], "the control block (-CS1)"),
    (0x0C, [(0, 1, "-"), (1, 1, "-"), (2, 1, "alt. status / control"), (3, 1, "-")], "the control block (-CS1)"),
]


def register_map():
    f = Figure(1200, 900, "The disk card's registers: the top 256 bytes of its window, a row per 32-bit word")
    f.title_block("The registers: the top 256 bytes of the card's window",
                  "At the default jumpers, window 6: EF00 means 0xFFFF_EF00. A row is one 32-bit word; a column is one "
                  "byte lane. The first four rows are one port's 16 bytes, from its first address +0.")
    x0, cw, rh, y0 = 150, 190, 44, 150
    for k in range(4):
        cx = x0 + (3 - k) * cw + cw / 2
        f.text(cx, y0 - 30, "+%d: lane %d" % (k, k), size=13, anchor="middle", weight="bold")
        f.text(cx, y0 - 12, "D%d-D%d" % (8 * k, 8 * k + 7), size=12, anchor="middle", color=MUTED, mono=True)
    y = y0
    for off, cells, note in PORT_ROWS:
        f.text(x0 - 12, y + rh / 2 + 5, "+%X" % off, size=14, anchor="end", mono=True, weight="bold")
        for first, n, label in cells:
            xa = x0 + (3 - first) * cw
            dim = label == "-"
            f.rect(xa + 2, y + 2, cw - 4, rh - 4, stroke=AREA["ports"][0], fill=PAPER if dim else AREA["ports"][1],
                   sw=1.5 if dim else 2, rx=4, dash="4 3" if dim else None)
            f.text(xa + cw / 2, y + rh / 2 + 5, "(not used by ATA)" if dim else label, size=13 if not dim else 12,
                   anchor="middle", color=MUTED if dim else INK, italic=dim)
        f.text(x0 + 4 * cw + 14, y + rh / 2 + 5, note, size=13, color=MUTED)
        if off == 0:
            # the 16-bit data register: lanes 0 and 1 together
            f.rect(x0 + 2 * cw - 3, y - 3, 2 * cw + 6, rh + 6, stroke=INK, sw=2, rx=6, dash="7 4")
        y += rh + 4
    f.text(x0 + 3 * cw, y + 18, "The dashed outline: a halfword at +0 is the 16-bit data register, through which a "
                                "sector passes; a byte at +1 is the error / features register.", size=12, anchor="middle", color=MUTED)
    y += 30
    for i, (base, what) in enumerate(((0x00, "port 0: CompactFlash 0, the boot disk"),
                                      (0x10, "port 1: CompactFlash 1"),
                                      (0x20, "port 2: IDE channel A, master and slave"),
                                      (0x30, "port 3: IDE channel B, master and slave"))):
        yy = y + i * 36
        f.text(x0 - 12, yy + 24, "EF%02X" % base, size=14, anchor="end", mono=True, weight="bold")
        f.area(x0 + 2, yy + 4, 4 * cw - 4, 30, "ports", rx=4)
        f.text(x0 + 2 * cw, yy + 24, "%s: 16 bytes, as above" % what, size=13, anchor="middle")
    y += 4 * 36 + 10
    for off, label in ((0x40, "DMAADR: the address of the next word"), (0x44, "DMACNT: the words left"),
                       (0x48, "DMACTL: the engine's control and status")):
        f.text(x0 - 12, y + rh / 2 + 5, "EF%02X" % off, size=14, anchor="end", mono=True, weight="bold")
        f.area(x0 + 2, y + 2, 4 * cw - 4, rh - 4, "dma", rx=4)
        f.text(x0 + 2 * cw, y + rh / 2 + 5, label, size=13, anchor="middle", weight="bold")
        f.text(x0 + 4 * cw + 14, y + rh / 2 + 5, "the DMA engine", size=13, color=MUTED)
        y += rh + 4
    f.rect(x0, y, 4 * cw, 26, stroke=RULE, fill="#f6f8fa", sw=1, rx=0, dash="4 3")
    f.text(x0 + 2 * cw, y + 18, "EF4C-EFEF: nothing answers, a bus error", size=12, anchor="middle", color=MUTED,
           italic=True)
    y += 34
    f.text(x0 - 12, y + rh / 2 + 5, "EFF0", size=14, anchor="end", mono=True, weight="bold")
    for k, label in ((0, "ID: 2"), (1, "revision: 1")):
        xa = x0 + (3 - k) * cw
        f.area(xa + 2, y + 2, cw - 4, rh - 4, "irq", rx=4)
        f.text(xa + cw / 2, y + rh / 2 + 5, label, size=13, anchor="middle")
    for k in (2, 3):
        f.rect(x0 + (3 - k) * cw + 2, y + 2, cw - 4, rh - 4, stroke=RULE, fill=PAPER, sw=1, rx=4, dash="4 3")
    f.text(x0 + 4 * cw + 14, y + rh / 2 + 5, "every device card has these", size=13, color=MUTED)
    y += rh + 4
    f.text(x0 - 12, y + rh / 2 + 5, "EFF4", size=14, anchor="end", mono=True, weight="bold")
    f.area(x0 + 2, y + 2, 4 * cw - 4, rh - 4, "irq", rx=4)
    f.text(x0 + 2 * cw, y + rh / 2 + 5, "the interrupt status: bits 0-3 the ports, bit 4 the engine", size=13,
           anchor="middle", weight="bold")
    y += rh + 4
    f.text(24, y + 24, "Every byte of EF00-EF3F answers a byte access, and reaches the drive; the data register also "
                       "answers a halfword. The DMA registers and EFF4 answer only words.", size=13)
    f.text(24, y + 44, "Any other address, or a right address at the wrong size, gives a bus error.", size=13)
    f.legend(24, y + 76, [("ports", "a port's registers (the drive's own)"), ("dma", "the DMA engine"),
                          ("irq", "ID, interrupt status")], size=13)
    f.save(out("register-map.svg"))


# ---------------------------------------------------------------------------------------------------------------
def block_diagram():
    f = Figure(1320, 950, "Block diagram of the P32W disk card: the bus at the bottom, the card bus CD in the middle, "
                          "the four ports and the front edge at the top")
    f.title_block("The disk card: block diagram",
                  "Drawn as the card stands: the bus connectors at the bottom, the drive connectors along the front "
                  "edge at the top.")
    AY, DY, KY, BB = 780, 802, 824, 836
    f.rect(24, 76, 1272, 34, stroke=INK, fill="#f6f8fa", sw=1.5, rx=4)
    f.text(660, 99, "the front edge: J4, J5 (CompactFlash adapters), J6, J7 (IDE ribbon cables), the DISK lamps",
           size=13, anchor="middle", weight="bold")
    ports = [(40, "port 0", "U24-U26", "J4: CompactFlash 0"), (250, "port 1", "U27-U29", "J5: CompactFlash 1"),
             (460, "port 2", "U30-U32", "J6: IDE channel A"), (670, "port 3", "U33-U35", "J7: IDE channel B")]
    PY, PH, PW = 190, 100, 190
    for x, a, b, c in ports:
        f.chip(x, PY, PW, PH, "ports", a, b, c, size=13)
        f.wire([(x + PW / 2, PY - 2), (x + PW / 2, 112)], AREA["ports"][0], 3, arrow="both")
    f.lines(146, 140, ["DD0-DD15, DA2-0,", "-CS0, -CS1, -DIOR, -DIOW"], size=11, color=MUTED)
    # the port control
    f.chip(890, PY, 190, PH, "ports", "port control", "U21-U23", "DKPORT0/1, 74HCT153", size=13)
    f.wire([(985, 188), (985, 168), (200, 168)], CTRL, 2.5, arrow=None)
    for xp, _a, _b, _c in ports:
        f.wire([(xp + PW - 30, 168), (xp + PW - 30, PY - 2)], CTRL, 2.5, arrow="end")
    f.lines(1000, 140, ["each port's chip", "selects, strobes"], size=11, color=CTRL, weight="bold")
    # the card bus
    CY = 380
    f.wire([(40, CY), (1080, CY)], DATA, 6, arrow=None)
    f.text(790, CY - 10, "the card bus CD0-CD15", size=14, color=DATA, weight="bold")
    for x, a, b, c in ports:
        f.wire([(x + PW / 2, PY + PH + 2), (x + PW / 2, CY - 4)], DATA, 3, arrow="both")
    # the read register and lane transceivers
    f.chip(300, 430, 190, 80, "cardbus", "the read register", "U19, U20: 74HCT574", "holds a drive's data", size=13)
    f.wire([(395, CY + 4), (395, 428)], DATA, 3, arrow="both")
    f.chip(530, 430, 230, 80, "cardbus", "lane transceivers", "U11-U15: 5 x 74HCT245", "CD to the right lanes", size=13)
    f.wire([(645, CY + 4), (645, 428)], DATA, 3, arrow="both")
    f.wire([(560, 512), (560, 754)], DATA, 3, arrow="both")
    f.chip(590, 560, 250, 60, "cardbus", "U16-U18: 74HCT541, zeros", None, "U16: D8-D15; U17, U18: D16-D31", size=13)
    f.wire([(675, 622), (675, 754)], DATA, 2.5, arrow="end")
    # the decode and the sequencer
    f.chip(40, 560, 330, 130, "bus", "the decode and the sequencer", "U1-U10: buffers, 2 x 74HCT688,",
           "GALs DKSEL, DKBE, DKDEC, DKSEQ, DKSTB", size=13)
    f.wire([(120, AY), (120, 692)], ADDR, 3)
    f.text(128, 740, "A2-A31, BE0-BE3", size=11, color=ADDR, weight="bold")
    f.wire([(240, KY), (240, 692)], CTRL, 3)
    f.lines(248, 722, ["-MRD, -MWR,", "-IACK, CLK"], size=11, color=CTRL, weight="bold")
    f.wire([(345, 692), (345, KY)], CTRL, 3)
    f.text(353, 740, "-ACK, -WAIT", size=11, color=CTRL, weight="bold")
    # the decode's control: up to the ports' control and the lanes
    f.wire([(280, 558), (280, 340), (985, 340), (985, 292)], CTRL, 2.5, arrow="end")
    f.lines(993, 312, ["the port's number,", "its register, S"], size=11, color=CTRL, weight="bold")
    f.wire([(372, 600), (510, 600), (510, 470), (528, 470)], CTRL, 2.5, arrow="end")
    f.text(442, 594, "lanes", size=11, color=CTRL, weight="bold", anchor="middle")
    # the interrupts
    f.chip(40, 430, 220, 80, "irq", "the interrupts", "U36-U39", "DKIRQ, DKVEC, 74LS145, '85", size=13)
    f.wire([(150, 428), (150, CY + 4)], DATA, 2.5, arrow="end")
    f.text(158, 410, "ID, status, vector", size=11, color=DATA, weight="bold")
    f.wire([(200, 558), (200, 512)], CTRL, 2.5, arrow="end")
    f.text(192, 540, "-IACK, A4-A2", size=11, color=CTRL, weight="bold", anchor="end")
    f.wire([(40, 470), (12, 470), (12, 852), (500, 852), (500, BB)], CTRL, 2.5, arrow="end")
    f.text(40, 870, "-IRQ (one level for the card)", size=11, color=CTRL, weight="bold")
    # the DMA engine
    f.chip(860, 420, 430, 200, "dma", "the DMA engine", "U40-U80",
           "6 GALs, 12 x 74F163, 8 x 74HCT574 word buffers, drivers", size=13)
    f.text(1075, 560, "GALs DKDMA, DKDCTL, DKENG, DKEOUT, DKPSEL, DKMWD", size=11, color=MUTED, anchor="middle")
    f.wire([(1040, CY + 4), (1040, 418)], DATA, 3, arrow="both")
    f.text(1048, 404, "halfwords", size=11, color=DATA, weight="bold")
    f.wire([(1080, 622), (1080, 754)], DATA, 3, arrow="both")
    f.text(1088, 700, "words; its registers", size=11, color=DATA, weight="bold")
    f.wire([(960, 622), (960, AY)], ADDR, 3)
    f.text(952, 700, "as a master: the address", size=11, color=ADDR, weight="bold", anchor="end")
    f.wire([(1220, 622), (1220, 754)], CTRL, 3, arrow="both")
    f.lines(1228, 700, ["-BREQ out,", "-BGNT in,", "-MRD, -MWR"], size=11, color=CTRL, weight="bold")
    f.wire([(1180, 418), (1180, 292), (1082, 292)], CTRL, 2.5, arrow="end")
    f.lines(1188, 330, ["which port", "(DKPSEL)"], size=11, color=CTRL, weight="bold")
    f.wire([(900, 622), (900, 660), (373, 660)], CTRL, 2.5, arrow="end")
    f.text(700, 654, "the engine's port step (EACC)", size=11, color=CTRL, weight="bold")
    # the bus
    f.rect(24, 756, 1272, 80, stroke=INK, fill="#f6f8fa", sw=1.5, rx=4)
    for y, c, label in ((AY, ADDR, "the address, BE0-BE3"), (DY, DATA, "the data D0-D31"),
                        (KY, CTRL, "the strobes, CLK, -ACK, -WAIT, -IRQ0-7, -IACK, -BREQ, -BGNT")):
        f.path("M%g,%g L%g,%g" % (34, y, 1286, y), c, 2.5)
        f.text(760, y - 5, label, size=11, color=c, weight="bold")
    f.text(900, 874, "J1, J2: the bus (J3 brings only power in this slot)", size=14, anchor="middle", weight="bold")
    f.legend(24, 906, [("wire", ADDR, "address"), ("wire", DATA, "data"), ("wire", CTRL, "control"),
                       ("bus", "bus and decode"), ("cardbus", "card bus"), ("ports", "ports"), ("irq", "interrupts"),
                       ("dma", "DMA engine")], size=12)
    f.save(out("block-diagram.svg"))


# ---------------------------------------------------------------------------------------------------------------
def port_timing():
    """A port read over three clocks, in half clocks of 167 ns at 3 MHz."""
    T = lambda ns: ns / (333.3 / 2)
    a = T(110)          # the MMU/data card's address and strobe on the bus (its load-timing picture)
    dec = a + 0.25      # after the decode: drawn, not timed
    f = Figure(1240, 900, "A read of a drive's data register on the disk card: three clocks, with -WAIT holding the "
                           "first two")
    f.title_block("A port read takes three clocks: 1 \u00b5s at 3 MHz",
                  "The halfword read of section 10.1. Design figures; the card is not built. Edges marked 'after the "
                  "decode' are drawn, not timed.")
    t = Timing(f, 24, 150, 168, row_h=58, name_w=170)
    t.steps(6, [""] * 6, 140, 770)
    for k, lab in ((0, "clock 1, S = 0: address"), (2, "clock 2, S = 1: strobe"), (4, "clock 3, S = 2: recovery")):
        f.text((t.X(k) + t.X(k + 2)) / 2, 122, lab, size=13, anchor="middle", weight="bold")
    t.signal("CLK", [(-0.3, 0, 0), (0, 1, 1), (1, 2, 0), (2, 3, 1), (3, 4, 0), (4, 5, 1), (5, 6, 0), (6, 6.3, 1)], CTRL)
    t.signal("A, BE0-1", [(-0.3, a, "x"), (a, 6.05, "bus"), (6.05, 6.3, "x")], ADDR, note=("about 110 ns", a + 0.05))
    t.signal("-MRD", [(-0.3, a, 1), (a, 6.05, 0), (6.05, 6.3, 1)], CTRL)
    t.signal("-ACK", [(-0.3, dec, 1), (dec, 6.1, 0), (6.1, 6.3, 1)], CTRL, note=("after the decode", dec + 0.05))
    t.signal("-WAIT", [(-0.3, dec, 1), (dec, 4.08, 0), (4.08, 6.3, 1)], CTRL,
             note=("low in S = 0 and S = 1: adds two clocks", dec + 0.05))
    t.signal("DA2-0, -CS0", [(-0.3, dec + 0.1, "x"), (dec + 0.1, 6.15, "bus"), (6.15, 6.3, "x")], AREA["ports"][0],
             note=("on port 2's cable: register 0", dec + 0.15), label_color=AREA["ports"][0])
    t.signal("-DIOR", [(-0.3, 2.06, 1), (2.06, 4.06, 0), (4.06, 6.3, 1)], CTRL,
             note=("one whole clock: 333 ns", 2.11))
    t.signal("DD0-15", [(-0.3, 2.4, "z"), (2.4, 3.0, "x"), (3.0, 4.3, "bus"), (4.3, 6.3, "z")], DATA,
             note=("the drive's two bytes", 3.05))
    t.signal("CD0-15", [(-0.3, 2.4, "z"), (2.4, 3.0, "x"), (3.0, 6.08, "bus"), (6.08, 6.3, "z")], DATA,
             note=("from the drive; then from the read register", 4.15))
    t.signal("D0-D15", [(-0.3, dec + 0.1, "z"), (dec + 0.1, 3.0, "x"), (3.0, 6.1, "bus"), (6.1, 6.3, "z")], DATA,
             note=("lanes 0 and 1: CD, passed through", 4.15))
    f.wire([(t.X(4.06), 500), (t.X(4.06), 735)], INK, 1.5, dash="3 3", arrow=None)
    f.text(t.X(4.06) + 6, 752, "-DIOR rises: the read register takes CD", size=12, color=INK, weight="bold")
    for k in range(7):
        x = t.X(k)
        f.path("M%g,%g L%g,%g" % (x, 768, x, 776), INK, 1.5)
        f.text(x, 792, ["0", "167", "333", "500", "667", "833", "1000 ns"][k], size=12, anchor="middle")
    f.text(24, 828, "-WAIT is low at the end of clocks 1 and 2, so the MMU/data card stretches the cycle by a clock each time; it "
                    "takes the halfword at the end of clock 3.", size=13)
    t.key(24, 866)
    f.save(out("port-timing.svg"))


# ---------------------------------------------------------------------------------------------------------------
def jumpers():
    f = Figure(940, 400, "The six jumpers at their defaults: the window and the interrupt level")
    f.title_block("The six jumpers, at their defaults",
                  "Fitted reads 0, open reads 1. On the card they run up its right-hand edge as it stands, JP1 nearest "
                  "the bus.")
    x, y = 40, 150
    for name, value, jp, names in (("the window", 6, 1, ["WIN0", "WIN1", "WIN2"]),
                                   ("the interrupt level", 1, 4, ["L0", "L1", "L2"])):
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
        x += 240
    f.lines(530, 150, ["Bit 2 on the left, as a number is written.", "",
                       "Window 6 is 110: WIN0 fitted,", "WIN1 and WIN2 open.", "",
                       "Level 1 is 001: L0 open,", "L1 and L2 fitted.", "",
                       "No other card may use this card's level."], size=13)
    jumper(f, 30, 352, True)
    f.text(56, 374, "fitted: 0", size=13)
    jumper(f, 170, 352, False)
    f.text(196, 374, "open: 1", size=13)
    f.save(out("jumpers.svg"))


# ---------------------------------------------------------------------------------------------------------------
def interrupts():
    f = Figure(1280, 760, "Interrupts on the disk card: five sources share one level; the acknowledge cycle returns a "
                          "vector naming the source")
    f.title_block("Interrupts: five sources, one level, a vector for each",
                  "Above: asking. Below: the acknowledge cycle, in which the card says which source asked. At the "
                  "default jumpers: window 6, level 1.")
    srcs = [("ports", "port 0: INTRQ0"), ("ports", "port 1: INTRQ1"), ("ports", "port 2: INTRQ2"),
            ("ports", "port 3: INTRQ3"), ("dma", "the engine: DMAIRQ")]
    for i, (k, lab) in enumerate(srcs):
        y = 100 + i * 44
        f.area(40, y, 220, 34, k, rx=4)
        f.text(150, y + 22, lab, size=13, anchor="middle")
        f.wire([(260, y + 17), (338, y + 17)], CTRL, 2)
    f.chip(340, 100, 140, 210, "irq", "U36 GAL DKIRQ", "anyone asking?", None, size=13)
    f.chip(600, 100, 200, 250, "irq", "U38 74LS145", "a 4-to-10 decoder,", "open-collector outputs", size=13)
    f.wire([(482, 150), (598, 150)], CTRL, 2.5)
    f.text(500, 142, "D: ANYN", size=12, color=CTRL, weight="bold")
    for i, (lab, jp, fitted) in enumerate((("C", "JP6 L2", True), ("B", "JP5 L1", True), ("A", "JP4 L0", False))):
        yy = 250 + i * 34
        jumper(f, 540, yy - 14, fitted)
        f.text(530, yy + 5, jp, size=11, anchor="end", mono=True)
        f.wire([(556, yy), (598, yy)], CTRL, 2)
        f.text(577, yy - 7, lab, size=12, color=CTRL, weight="bold", anchor="middle")
    for k in range(10):
        yy = 112 + k * 24
        if k < 8:
            f.wire([(802, yy), (900, yy)], CTRL, 2.5 if k == 1 else 1.5, arrow=None)
            f.text(910, yy + 5, "-IRQ%d" % k, size=12, color=CTRL if k == 1 else MUTED, weight="bold", mono=True)
        else:
            f.path("M%g,%g L%g,%g" % (802, yy, 830, yy), MUTED, 2)
            f.text(838, yy + 5, "output %d: not connected" % k, size=12, color=MUTED)
    f.lines(1000, 130, [("Asking:", {"weight": "bold"}), "D = 0, the code is CBA = 1:", "-IRQ1 is pulled low.", "",
                        ("Nobody asking:", {"weight": "bold"}), "D = 1, the code is 9:", "wired to nothing."], size=13)
    # the acknowledge
    y = 420
    f.text(24, y - 14, "Who is it? The acknowledge cycle for level 1", size=15, weight="bold")
    steps = [("irq", "U39 74HCT85", "-IACK low, A4-A2 = 1:", "they match the jumpers: EQ"),
             ("irq", "U36 GAL DKIRQ", "EQ and a source asking:", "VHIT, the card answers"),
             ("irq", "U37 GAL DKVEC", "window x 16 + the", "lowest asking source"),
             ("cardbus", "lane 0's 245", "the vector on D0-D7", "-ACK from DKSTB")]
    for i, (k, a, b, c) in enumerate(steps):
        x = 40 + i * 306
        f.chip(x, y + 10, 260, 100, k, a, b, c, size=13)
        f.badge(x + 14, y + 24, i + 1, INK, r=11)
        if i:
            f.wire([(x - 44, y + 60), (x - 2, y + 60)], CTRL if i < 3 else DATA, 2.5)
    f.text(24, y + 150, "Port 2 asking, at the default jumpers: the vector is 6 x 16 + 2 = 0x62, and the CPU's CAUSE "
                        "register becomes 0x8000_6201.", size=13)
    f.text(24, y + 172, "If no source is asking any more, the card does not answer.", size=13)
    sy = y + 216
    f.text(24, sy, "The interrupt status register, EFF4: a bit per source", size=15, weight="bold")
    names = ["port 0", "port 1", "port 2", "port 3", "the engine"]
    for b in range(5):
        x = 40 + (4 - b) * 150
        f.area(x, sy + 18, 140, 50, "dma" if b == 4 else "ports", rx=4)
        f.text(x + 70, sy + 40, "bit %d" % b, size=12, anchor="middle", color=MUTED)
        f.text(x + 70, sy + 58, names[b], size=13, anchor="middle", weight="bold")
    f.text(800, sy + 48, "Bits 5 to 31 read 0.", size=13)
    f.save(out("interrupts.svg"))


# ---------------------------------------------------------------------------------------------------------------
def dma_engine():
    f = Figure(1280, 620, "The DMA engine moving a word from a drive to memory: two port reads into the in buffer, "
                          "then one bus write")
    f.title_block("The DMA engine: a sector a word at a time, drive to memory",
                  "DIR = 0. From memory to the drive the arrows turn round: a bus read into the out buffer, then two "
                  "port writes.")
    # the drive and the port side
    f.chip(30, 120, 200, 100, "ports", "the drive", "the port DMACTL picks:", "its data register", size=13)
    f.chip(300, 120, 260, 100, "ports", "the port side", "the circuits the CPU uses", "three clocks a halfword",
           size=13)
    f.wire([(232, 170), (298, 170)], DATA, 3)
    f.text(240, 160, "DD", size=12, color=DATA, weight="bold")
    # the in buffer
    f.chip(650, 100, 240, 60, "dma", "in buffer, high half", "2 x 74HCT574", None, size=13)
    f.chip(650, 180, 240, 60, "dma", "in buffer, low half", "2 x 74HCT574", None, size=13)
    f.wire([(562, 150), (600, 150), (600, 130), (648, 130)], DATA, 3)
    f.wire([(600, 150), (600, 210), (648, 210)], DATA, 3)
    f.lines(568, 260, ["CD: 1st read into the low half,", "2nd into the high half"], size=12, color=DATA,
            weight="bold")
    # the bus side
    f.chip(960, 100, 290, 140, "dma", "the bus side", "-BREQ, -BGNT; one write cycle:", "the address, BE0-3, -MWR",
           size=13)
    f.wire([(892, 170), (958, 170)], DATA, 3)
    f.text(900, 160, "D0-D31", size=12, color=DATA, weight="bold")
    f.chip(960, 300, 290, 80, "off", "a memory card", None, "answers with -ACK", size=13)
    f.wire([(1105, 242), (1105, 298)], DATA, 3)
    f.text(1113, 276, "the word", size=12, color=DATA, weight="bold")
    # the registers
    regs = [("DMAADR", "8 x 74F163: A31-A2,", "counts up a word at a time"),
            ("DMACNT", "4 x 74F163: the count,", "inverted, counts up"),
            ("DMACTL", "GAL DKDCTL:", "RUN, DIR, port, IE, DONE, ERR"),
            ("the sequence", "GAL DKENG:", "which step, PH = 0, 1, 2")]
    for i, (a, b, c) in enumerate(regs):
        x = 30 + i * 310
        f.chip(x, 430, 280, 90, "dma", a, b, c, size=13)
    f.wire([(1105, 384), (1105, 426)], CTRL, 2.5, arrow="end")
    f.text(1113, 410, "-ACK: the next step", size=11, color=CTRL, weight="bold")
    f.wire([(170, 428), (170, 400), (940, 400), (940, 200), (958, 200)], ADDR, 2.5)
    f.text(200, 394, "the address, onto A2-A31 in the bus cycle", size=12, color=ADDR, weight="bold")
    f.text(24, 560, "After each word the address counts up by one word and the words left go down by one; at a count of 0 the "
                    "engine stops, sets DONE and, if IE is 1, asks for an interrupt.", size=13)
    f.text(24, 582, "A bus cycle that no card answers stops it with ERR: DMAADR then holds the failing address.",
           size=13)
    f.legend(24, 606, [("ports", "the port circuits, shared with the CPU"), ("dma", "the DMA engine"),
                       ("wire", DATA, "data"), ("wire", ADDR, "address"),
                       ("wire", CTRL, "control")], size=12)
    f.save(out("dma-engine.svg"))


# ---------------------------------------------------------------------------------------------------------------
def dma_word():
    f = Figure(1280, 600, "One word from the drive to memory: twelve clocks, two port reads and one bus write")
    f.title_block("One word, drive to memory: 12 clocks",
                  "Drive to memory (DIR = 0), with nothing else using the card or the bus. The bus is the engine's for clocks 10 to 12 only.")
    t = Timing(f, 24, 230, 90, row_h=58, name_w=110)
    kinds = ["ports"] * 3 + ["off"] + ["ports"] * 3 + ["off"] + ["dma"] * 4
    words = ["1st read", "", "", "pause", "2nd read", "", "", "pause", "ask", "grant", "write", "let go"]
    for k in range(12):
        x = t.X(k)
        f.area(x + 2, 110, 86, 70, kinds[k], rx=4)
        f.text(x + 45, 134, str(k + 1), size=15, anchor="middle", weight="bold")
        f.text(x + 45, 160, words[k], size=11, anchor="middle", color=MUTED)
    f.text(t.X(1.5), 98, "the low halfword", size=12, anchor="middle", color=AREA["ports"][0], weight="bold")
    f.text(t.X(5.5), 98, "the high halfword", size=12, anchor="middle", color=AREA["ports"][0], weight="bold")
    f.text(t.X(10), 98, "the bus side", size=12, anchor="middle", color=AREA["dma"][0], weight="bold")
    t.steps(12, [""] * 12, 196, 480)
    t.signal("-DIOR", [(-0.2, 1, 1), (1, 2, 0), (2, 5, 1), (5, 6, 0), (6, 12.2, 1)], CTRL,
             note=("clock 2: the low half", 1.05))
    t.signal("-BREQ", [(-0.2, 8, 1), (8, 11, 0), (11, 12.2, 1)], CTRL, note=("the engine asks", 8.05))
    t.signal("-BGNT", [(-0.2, 9, 1), (9, 12, 0), (12, 12.2, 1)], CTRL, note=("the arbiter grants", 9.05))
    t.signal("-MWR", [(-0.2, 10.3, 1), (10.3, 11.02, 0), (11.02, 12.2, 1)], CTRL)
    f.text(t.X(10.3), 470, "the write", size=12, color=MUTED, italic=True)
    f.text(24, 520, "A sector of 512 bytes is 128 words: 1,536 clocks, about 0.5 ms at 3 MHz. While -BGNT is high "
                    "the bus is free for the CPU.", size=13)
    t.key(24, 556)
    f.legend(560, 561, [("ports", "a port step"), ("off", "a pause"), ("dma", "the bus side")], size=12)
    f.save(out("dma-word.svg"))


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
    "bus": U(1, 10),
    "cardbus": U(11, 20),
    "ports": U(21, 35) + ["J4", "J5", "J6", "J7", "D1", "D2", "D3", "D4"] + ["RN%d" % i for i in range(1, 9)],
    "irq": U(36, 39),
    "dma": U(40, 80),
    "jump": ["JP%d" % i for i in range(1, 7)] + ["RN9", "D5"],
}
TAG = {"U5": "DKSEL", "U8": "DKSEQ", "U11": "lanes", "U19": "read register", "U24": "port 0", "U30": "port 2",
       "U37": "DKVEC", "U42": "DKENG", "U46": "74F163", "U72": "word buffer", "J4": "J4", "J6": "J6", "D1": "DISK 0",
       "JP6": "jumpers"}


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
    legend = [("bus", "bus and decode"), ("cardbus", "card bus"), ("ports", "ports, DISK lamps"),
              ("irq", "interrupts"), ("dma", "DMA engine"), ("jump", "jumpers, POWER lamp")]
    lf = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 40)
    cols, lh = 3, 66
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
    port_timing()
    jumpers()
    interrupts()
    dma_engine()
    dma_word()
    tinted_render()
