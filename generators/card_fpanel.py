#!/usr/bin/env python3
"""The P32W front panel board (D156): docs/front-panel-design.md section 7.

The panel's face: a 447 x 120 mm board, 2 layers (Ken, 2026-12-03: an exception to D77 for this board), black
mask and white legend, hung in a 3U rack opening on its 16-way ribbon to the interface card (card_panel.py).
Its chains are p32panel.py's, so the two boards agree on every bit:

  * the lamps: ten TPIC6B595s (open-drain sinks) shift LAMP DATA in on SCK and take it to their drains on
    LAMP LATCH; each lamp a 3 mm LED from +5 V through 680 R (an isolated network a TPIC): red ADDRESS and
    DATA, green POWER and RUN, amber the rest. POWER is lit from +5 V, as on every card.
  * the levers: six 74HCT165s load them on SWITCH LOAD and send them out on SCK, onto SWITCH DATA. A lever
    that is on joins its input to ground (10k pull-ups); PRES is wired to ground, spare inputs to +5 V.
    The 32 SR levers and HALT / RUN, MEM / REG, PATHS / BUS are on-on toggles; LOAD ADDR, EXAM / DEP (up
    EXAM, down DEP), CONT, STEP, START, BOOT and RESET are spring-return (on)-off-(on) toggles (Ken).
  * the cable: a 74HCT14 pair a line takes SCK, LAMP LATCH and SWITCH LOAD through Schmitt inputs (a 1.5 m
    ribbon's ringing must not shift twice); a 74HCT244 takes LAMP DATA and drives SWITCH DATA back through
    100 R. 10k pull-downs hold the inputs still with no cable.

    python3 card_fpanel.py [--bom]
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from p32sheets import sheets  # noqa: E402
from p32net import Card, CARDS, check, bom, DEV                # noqa: E402
from p32bus import CONNECTORS                                 # noqa: E402
import p32panel as P                                          # noqa: E402

NAME = "front-panel"
LAMP_COLOUR = lambda n: "red" if n.startswith(("DATA", "ADDR")) else "green" if n == "RUN" else "amber"
TOGGLES = [("SR%d" % k, ("1", "0")) for k in range(32)] + [("HALT", ("HALT", "RUN")), ("REG", ("REG", "MEM")),
                                                           ("PATHS", ("PATHS", "BUS"))]
MOMENTARY = [("LOAD", None, ("LOAD ADDR", "")), ("EXAM", "DEP", ("EXAM", "DEP")), ("CONT", None, ("CONT", "")),
             ("STEP", None, ("STEP", "")), ("START", None, ("START", "")), ("BOOT", None, ("BOOT", "")),
             ("RESET", None, ("RESET", ""))]

def build():
    c = Card(NAME, "P32W FRONT PANEL")
    for j in CONNECTORS:                    # (a card's bus connectors: the panel has its cable)
        del c.parts[j]
    groups = {}
    def keep(grp, ref):
        groups.setdefault(grp, []).append(ref)
        return ref
    def part(ref, dev, fn, grp, value=None):
        c.part(ref, dev, fn, value=value)
        return keep(grp, ref)
    def w(ref, pin, net):
        c.net(net, (ref, pin))
    n = {"U": 0, "R": 0, "RN": 0, "D": 0, "S": 0}
    def ref(k):
        n[k] += 1
        return "%s%d" % (k, n[k])

    # ---- the cable and its receivers
    S_CAB = "The cable: receivers and the switch data's driver"
    part("J4", "IDC16", "the cable from the interface card (16-way, at the back)", S_CAB)
    sig = {"SCK": "SCK_C", "LAMP LATCH": "LLATCH_C", "SWITCH LOAD": "LOAD_C", "LAMP DATA": "LDATA_C",
           "SWITCH DATA": "SWDATA_C"}
    for pin, what in P.CABLE.items():
        if what == "+5V":
            w("J4", str(pin), "VCC")
        elif what == "GND":
            w("J4", str(pin), "GND")
        elif what == "SPARE":
            c.unused("J4", str(pin))
        else:
            w("J4", str(pin), sig[what])
    rx = part(ref("U"), "74HCT14", "receivers (two Schmitt inverters a line): SCK, LAMP LATCH, SWITCH LOAD", S_CAB)
    for g, (a, mid, y) in enumerate((("SCK_C", "SCK_N", "SCK"), ("LLATCH_C", "LLATCH_N", "LLATCH"),
                                     ("LOAD_C", "LOAD_N", "LOADN"))):
        w(rx, "%dA" % (2 * g + 1), a); w(rx, "%dY" % (2 * g + 1), mid)
        w(rx, "%dA" % (2 * g + 2), mid); w(rx, "%dY" % (2 * g + 2), y)
    bf = part(ref("U"), "74HCT244", "LAMP DATA in; SWITCH DATA out (100 R)", S_CAB)
    w(bf, "-1G", "GND"); w(bf, "-2G", "GND")
    w(bf, "1A1", "LDATA_C"); w(bf, "1Y1", "LDATA")
    w(bf, "1A2", "SWDATA"); w(bf, "1Y2", "SWDATA_D")
    for p_ in ("1A3", "1A4", "2A1", "2A2", "2A3", "2A4"):
        w(bf, p_, "GND")
    c.unused(bf, "1Y3", "1Y4", "2Y1", "2Y2", "2Y3", "2Y4")
    r = part(ref("R"), "R", "SWITCH DATA series resistor", S_CAB, value="100")
    w(r, "1", "SWDATA_D"); w(r, "2", "SWDATA_C")
    rn = part(ref("RN"), "RNET9", "the cable's inputs pulled down (no cable: still)", S_CAB, value="10k x 8 bussed")
    w(rn, "COM", "GND")
    for k, net in enumerate(("SCK_C", "LLATCH_C", "LOAD_C", "LDATA_C"), 1):
        w(rn, "R%d" % k, net)
    c.unused(rn, "R5", "R6", "R7", "R8")

    # ---- the lamps
    labels = {}
    for t in range(P.NLAMP // 8):
        S_L = "The lamps: TPIC6B595s %d and %d, resistors, LEDs" % (t - t % 2, t - t % 2 + 1)   # (two a sheet: A1 at most)
        u = part(ref("U"), "TPIC6B595", "lamps %d: %s" % (t, ", ".join(x or "-" for x in P.PANEL_LAMPS[8 * t:8 * t + 8])), S_L)
        w(u, "SER IN", "LDATA" if t == 0 else "LCH%d" % (t - 1))
        if t < P.NLAMP // 8 - 1:
            w(u, "SER OUT", "LCH%d" % t)
        else:
            c.unused(u, "SER OUT")
        w(u, "SRCK", "SCK"); w(u, "RCK", "LLATCH"); w(u, "-SRCLR", "VCC"); w(u, "-G", "GND")
        c.unused(u, "NC1", "NC20")
        net = part(ref("RN"), "RNET16", "lamp resistors %d" % t, S_L, value="680 x 8 isolated")
        for d in range(8):
            name = P.lamp_panel(t, d)
            if not name:
                c.unused(u, "DRAIN%d" % d); c.unused(net, "R%dA" % (d + 1), "R%dB" % (d + 1))
                continue
            led = part(ref("D"), "LED", "lamp %s" % name, S_L, value="LED 3mm %s" % LAMP_COLOUR(name))
            labels[led] = name
            w(led, "A", "VCC"); w(led, "K", "LK_%s" % name)
            w(net, "R%dA" % (d + 1), "LK_%s" % name); w(net, "R%dB" % (d + 1), "LD_%s" % name)
            w(u, "DRAIN%d" % d, "LD_%s" % name)
    led = part(ref("D"), "LED", "lamp POWER (from +5 V)", S_L, value="LED 3mm green")
    labels[led] = "POWER"
    r = part(ref("R"), "R", "POWER lamp resistor", S_L, value="680")
    w(r, "1", "VCC"); w(r, "2", "PWRLED_A"); w(led, "A", "PWRLED_A"); w(led, "K", "GND")

    # ---- the levers
    S_SW = "The levers: 74HCT165 chain and pull-ups"
    S_SW2 = lambda nm: ("The levers: SR 0-15" if nm[:2] == "SR" and int(nm[2:]) < 16 else
                        "The levers: SR 16-31" if nm[:2] == "SR" else "The levers: the function levers")
    inputs = []
    for chip in range(P.NSWITCH // 8):
        u = part(ref("U"), "74HCT165", "levers %d" % chip, S_SW)
        w(u, "-LD", "LOADN"); w(u, "CLK", "SCK"); w(u, "INH", "GND")
        w(u, "SER", "GND" if chip == 0 else "SCH%d" % (chip - 1))
        w(u, "QH", "SCH%d" % chip if chip < P.NSWITCH // 8 - 1 else "SWDATA"); c.unused(u, "-QH")
        for letter in P.HGFE:
            name = P.switch_panel(chip, letter)
            if name is None:
                w(u, letter, "VCC")                     # (a spare input: off)
            elif name == "PRES":
                w(u, letter, "GND")                     # (the panel is here)
            else:
                w(u, letter, "SW_%s" % name)
                inputs.append("SW_%s" % name)
    for k in range(0, len(inputs), 8):
        rn = part(ref("RN"), "RNET9", "lever pull-ups %s-%s" % (inputs[k], inputs[min(k + 7, len(inputs) - 1)]), S_SW,
                  value="10k x 8 bussed")
        w(rn, "COM", "VCC")
        for j, net in enumerate(inputs[k:k + 8], 1):
            w(rn, "R%d" % j, net)
        c.unused(rn, *["R%d" % j for j in range(len(inputs[k:k + 8]) + 1, 9)])
    panel = {}
    for name, (up, down) in TOGGLES:
        s = part(ref("S"), "SW_TOGGLE", "lever %s: up %s, down %s" % (name, up, down), S_SW2(name))
        w(s, "2", "GND"); w(s, "1", "SW_%s" % name); c.unused(s, "3")
        panel[s] = [(up, down)]
    for name, other, (up, down) in MOMENTARY:
        s = part(ref("S"), "SW_TOGGLE_MOM", "lever %s (spring return)%s" % (up, ", down %s" % down if down else ""), S_SW2(name))
        w(s, "2", "GND"); w(s, "1", "SW_%s" % name)
        if other:
            w(s, "3", "SW_%s" % other)
        else:
            c.unused(s, "3")
        panel[s] = [(up, down)]

    # ---- power: decoupling, bulk (the panel takes +5 V from the cable)
    S_PWR = "Power: decoupling and bulk capacitors"
    ics = sorted((r_ for r_ in c.parts if r_.startswith("U")), key=lambda r_: int(r_[1:]))
    for i, u in enumerate(ics, 1):
        cap = part("C%d" % i, "C100N", "decoupling " + u, S_PWR)
        w(cap, "1", "VCC"); w(cap, "2", "GND")
        for p_, (num_, t) in DEV[c.parts[u][0]]["pins"].items():
            if t == "pwr":
                w(u, p_, "VCC")
            elif t == "gnd":
                w(u, p_, "GND")
    bulk = part("C%d" % (len(ics) + 1), "C47U", "bulk, at the cable", S_PWR)
    w(bulk, "+", "VCC"); w(bulk, "-", "GND")
    c.labels = labels                                   # (each lamp's name on the silkscreen, stage 4)
    c.panel = panel                                     # (each lever's two ends)
    c.sheets = sheets(c, [(t, groups[t]) for t in groups])                    # (in the order made)
    CARDS[c.name] = c
    return c, {}, {}

def main():
    c = build()[0]
    errs = check(c)
    if errs:
        print("\n".join(errs[:60]))
        sys.exit("front panel: %d errors" % len(errs))
    ics = [r for r in c.parts if r.startswith("U")]
    leds = [r for r in c.parts if r.startswith("D")]
    sws = [r for r in c.parts if r.startswith("S")]
    print("front panel OK: %d ICs, %d lamps, %d levers, %d nets, %d parts" % (len(ics), len(leds), len(sws), len(c.nets),
                                                                             len(c.parts)))
    if "--bom" in sys.argv:
        for (v, pkg), refs in bom(c):
            print("%4d  %-48s %-18s %s" % (len(refs), v, pkg, " ".join(refs[:8]) + (" ..." if len(refs) > 8 else "")))

if __name__ == "__main__":
    main()
