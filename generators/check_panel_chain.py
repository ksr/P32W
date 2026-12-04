#!/usr/bin/env python3
"""check_panel_chain.py -- the front panel's two chains, end to end, as wired (D156).

Follows the shift chains through the two netlists themselves (card_panel.py, the interface card; card_fpanel.py,
the panel board), not through p32panel.py's helpers that wrote them: from the card's LAMP DATA back through its
74HCT165s, and from the panel's LAMP DATA on through its TPIC6B595s; from the panel's SWITCH DATA back through its
74HCT165s, and from the card's receiver on through its 74HCT595s. After a frame's shifts (80 lamp bits, 48 switch
bits), each lamp must be the one the card's lamp bus means, and each lever the card bit that names it.

    python3 check_panel_chain.py      PASS ... and exit 0, or the mismatches and exit 1
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import card_panel, card_fpanel                  # noqa: E402

def pins_of(c):
    where = {}
    for net, ps in c.nets.items():
        for rp in ps:
            where[rp] = net
    return where

def chain_back(c, where, out_net, dev, out_pin, in_pin, data):
    """The chips of type dev from the one whose out_pin is out_net back to the first: [ref, ...] last first."""
    refs = []
    net = out_net
    while True:
        r = [ref for ref, (d, f, v) in c.parts.items() if d == dev and where.get((ref, out_pin)) == net]
        if not r:
            break
        refs.append(r[0])
        net = where.get((r[0], in_pin))
    return refs

def chain_on(c, where, in_net, dev, in_pin, out_pin):
    refs, net = [], in_net
    while True:
        r = [ref for ref, (d, f, v) in c.parts.items() if d == dev and where.get((ref, in_pin)) == net]
        if not r:
            break
        refs.append(r[0])
        net = where.get((r[0], out_pin))
    return refs

def main():
    card = card_panel.build()[0]
    panel = card_fpanel.build()[0]
    cw, pw = pins_of(card), pins_of(panel)
    bad = []
    # the cable: the same pin carries the same line at both ends
    for pin in range(1, 17):
        a, b = cw.get(("J4", str(pin))), pw.get(("J4", str(pin)))
        if (a in ("VCC", "GND") or b in ("VCC", "GND")) and a != b:
            bad.append("cable pin %d: %s on the card, %s on the panel" % (pin, a, b))
    # lamps: bits as the card sends them (the 165 on LAMP DATA first, its H first)
    sent = []
    for ref in chain_back(card, cw, "LDATA", "74HCT165", "QH", "SER", None):
        sent += [cw[(ref, x)] for x in "HGFEDCBA"]
    tpics = chain_on(panel, pw, "LDATA", "TPIC6B595", "SER IN", "SER OUT")
    stages = [(t, "DRAIN%d" % d) for t in tpics for d in range(8)]
    if len(sent) != 80 or len(stages) != 80:
        bad.append("lamp chains: %d bits sent, %d stages" % (len(sent), len(stages)))
    lamp_of = {}
    for led, name in panel.labels.items():
        k = pw.get((led, "K"))
        lamp_of[k] = name
    for i, net in enumerate(sent[:80]):
        t, drain = stages[79 - i]
        d = pw.get((t, drain))
        name = None
        if d is not None:
            res = [r for (r, p), n in pw.items() if n == d and panel.parts[r][0] == "RNET16"]
            if res:
                pin = [p for (r, p), n in pw.items() if r == res[0] and n == d][0]
                other = pin[:-1] + ("A" if pin.endswith("B") else "B")
                name = lamp_of.get(pw.get((res[0], other)))
        want = card_panel.LAMP_NET.get(name, "GND") if name else "GND"
        if net != want:
            bad.append("lamp bit %d: the card sends %s, the panel lights %s" % (i, net, name))
    # switches: bits as the panel sends them (its last 165's H first), into the card's 595s after the inverter
    sent = []
    for ref in chain_back(panel, pw, "SWDATA", "74HCT165", "QH", "SER", None):
        sent += [pw[(ref, x)] for x in "HGFEDCBA"]
    sws = chain_on(card, cw, "SDIN", "74HCT595", "SER", "QH'")
    stages = [(s, "Q" + x) for s in sws for x in "ABCDEFGH"]
    if len(sent) != 48 or len(stages) != 48:
        bad.append("switch chains: %d bits sent, %d stages" % (len(sent), len(stages)))
    for i, net in enumerate(sent[:48]):
        s, q = stages[47 - i]
        got = cw.get((s, q))
        if net.startswith("SW_SR"):
            ok = got == "CD%d" % int(net[5:])
        elif net.startswith("SW_"):
            ok = got == net
        else:                                           # PRES (ground on the panel) and the spares (+5 V)
            ok = (net == "GND" and got == "SW_PRES") or (net == "VCC" and got is None)
        if not ok:
            bad.append("switch bit %d: the panel sends %s, the card has %s" % (i, net, got))
    if bad:
        print("FAIL panel chains:\n  " + "\n  ".join(bad[:30]))
        sys.exit(1)
    print("PASS panel chains (the cable pin for pin; 80 lamp bits and 48 switch bits, card and panel as wired)")

if __name__ == "__main__":
    main()
