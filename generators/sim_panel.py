#!/usr/bin/env python3
"""sim_panel.py -- the front panel's interface card and its panel board together, at gate level (D156).

The two netlists (card_panel.py, card_fpanel.py) joined by their cable, J4 pin for pin; the bus around them is
this script: a CPU's bus cycles into window 4 and elsewhere, a memory answering the card's own DMA cycles, the
local link's lines, and the levers on the panel (a lever on joins its input to ground). The card's 4 MHz scan
and the bus clock run side by side, on a 41.7 ns step (the scan's oscillator every 3, CLK every 4). The
debounce divider is shortened for the run: the frame counter is set to 255 before each frame, so every frame
takes the levers' latch (the card takes it every 256th, 21 ms).

What it checks:
  * console mode: LAMPA, LAMPD, LAMPS written by the CPU reach the panel's lamps (CONSOLE, HALT, KERNEL ...);
  * the levers: SR and SW read back (HALT, REG, the buttons held), -CONREQ low with HALT up, the ID (5),
    the revision and the interrupt status word (0), the lamp registers not answered (a bus error);
  * the console RAM: words and bytes;
  * running: the bus listener's address, data and WRITE on the lamps (BUS), the path listener's R (PATHS);
  * DMA while running: LOAD ADDR, EXAM (a read the memory answers; the DATA lamps), EXAM again (+4), DEP
    (a write of SR), and EXAM at REG (ERROR).

    python3 sim_panel.py        PASS ... and exit 0, or the first failure and exit 1
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import card_panel, card_fpanel                  # noqa: E402
import p32sim                                   # noqa: E402
from p32sim import Sim                          # noqa: E402
from p32net import DEV                          # noqa: E402

WIN4 = 0xFFFFC000

class Joined:
    """The card (C.) and the panel (P.) as one netlist: their J4 pins joined, VCC and GND shared."""
    def __init__(self, card, panel):
        self.parts, self.nets, self.nc = {}, {}, set()
        parent = {}
        def find(x):
            parent.setdefault(x, x)
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        def name(tag, n):
            return n if n in ("VCC", "GND") else "%s.%s" % (tag, n)
        where = {}
        for tag, c in (("C", card), ("P", panel)):
            for n, ps in c.nets.items():
                for r, p in ps:
                    where[(tag, r, p)] = name(tag, n)
        def join(a, b):
            pa, pb = find(a), find(b)
            if pa != pb:
                if pb in ("VCC", "GND"):
                    parent[pa] = pb
                else:
                    parent[pb] = pa
        for tag, c in (("C", card), ("P", panel)):      # (the cable's 100 R series resistors: wires here)
            for r, (dev, fn, val) in c.parts.items():
                if dev == "R" and val == "100":
                    join(where[(tag, r, "1")], where[(tag, r, "2")])
        for pin in range(1, 17):
            a, b = where.get(("C", "J4", str(pin))), where.get(("P", "J4", str(pin)))
            if a and b:
                join(a, b)
        for tag, c in (("C", card), ("P", panel)):
            for r, part in c.parts.items():
                if r == "J4" or part[0] == "DIN96":
                    continue
                self.parts["%s.%s" % (tag, r)] = part
            for n, ps in c.nets.items():
                root = find(name(tag, n))
                self.nets.setdefault(root, []).extend(("%s.%s" % (tag, r), p) for r, p in ps
                                                      if r != "J4" and c.parts[r][0] != "DIN96")
            for r, p in c.nc:
                if r != "J4" and c.parts.get(r, ("",))[0] != "DIN96":
                    self.nc.add(("%s.%s" % (tag, r), p))

class Bench:
    def __init__(self):
        card, G, role = card_panel.build()
        panel = card_fpanel.build()[0]
        self.role = {k: "C." + r for k, r in role.items()}
        self.sys = Joined(card, panel)
        s = self.s = Sim(self.sys, G.values())
        for n in (["-ACK", "-WAIT", "-CONREQ", "PWROK", "-MRD", "-MWR", "-IACK", "-BREQ"] +
                  ["A%d" % i for i in range(2, 32)] + ["D%d" % i for i in range(32)] + ["BE%d" % k for k in range(4)]):
            s.pull["C." + n] = 1                        # (the backplane's pull-ups)
        self.t = 0
        self.lev = {}                                   # the panel's levers: name -> on
        self.f = lambda n, v: s._force("C." + n, v)
        for n, v in (("CLK", 0), ("OSC", 0), ("-RES", 0), ("-BGNT", 1), ("-CONMODE", 1), ("-CPUHOLD", 1),
                     ("SUPER", 1), ("CCLK", 0)):
            self.f(n, v)
        for i in range(32):
            self.f("LR%d" % i, 0)
        for n in card_panel.PATH_FIELDS:
            self.f(n, 0)
        self.bus_idle()
        s.settle()

    # ---- the clocks: a step of 1/24 us
    def step(self, n=1):
        for _ in range(n):
            self.t += 1
            if self.t % 3 == 0:
                self.f("OSC", 1 - (self.s.val.get("C.OSC") or 0))
            if self.t % 4 == 0:
                self.f("CLK", 1 - (self.s.val.get("C.CLK") or 0))
            self.s.settle()
    def clk_rise(self):
        """Run to the next rising edge of CLK (the start of a bus clock)."""
        while True:
            was = self.s.val.get("C.CLK")
            self.step()
            if was == 0 and self.s.val.get("C.CLK") == 1:
                return
    def v(self, n):
        return self.s.val.get("C." + n)

    # ---- the levers and the lamps
    def lever(self, name, on):
        self.s._force("P.SW_" + name, 0 if on else None)
    def sr(self, value):
        for k in range(32):
            self.lever("SR%d" % k, value >> k & 1)
    def frame_end(self):
        while True:
            was = self.v("LLATCH")
            self.step()
            if was == 0 and self.v("LLATCH") == 1:
                return
    def frame(self, n=1):
        """n whole frames, each taking the levers' latch (the debounce divider shortened: the frame counter
        set to 255 as each starts)."""
        self.frame_end()
        for _ in range(n):
            while self.v("LOADN") != 0:                 # (after the last frame's count: in this one's period 0)
                self.step()
            for k in ("frm0", "frm1"):
                self.s.state.setdefault(self.role[k], {"q": 15})["q"] = 15
                self.s._poke.add(self.role[k])
            self.s.settle()
            self.frame_end()
    def lamps(self):
        """{lamp name: lit} from the panel's TPIC6B595s' drain registers."""
        out = {}
        for ref, (dev, fn, val) in self.sys.parts.items():
            if dev != "TPIC6B595":
                continue
            st = self.s.state.get(ref, {})
            for d in range(8):
                n = self.s.pinnet.get((ref, "DRAIN%d" % d))
                if n is None:
                    continue
                name = n.split(".")[-1]
                if name.startswith("LD_"):
                    out[name[3:]] = bool(st.get("out", 0) >> d & 1)
        return out
    def lamp_word(self, prefix):
        L = self.lamps()
        return sum(1 << k for k in range(32) if L.get("%s%d" % (prefix, k)))

    # ---- the bus: the CPU's cycles (one clock, stretched by -WAIT), a memory answering the card's
    def bus_idle(self):
        for n in ["-MRD", "-MWR", "-IACK"] + ["A%d" % i for i in range(2, 32)] + ["BE%d" % k for k in range(4)]:
            self.f(n, None)
        for i in range(32):
            self.f("D%d" % i, None)
        self.f("-ACK", None)
    def cycle(self, addr, write=None, be=15, ack_other=False):
        """One bus cycle by the CPU: a read (write None) returns (data, acked); a write returns acked."""
        self.clk_rise()
        for i in range(2, 32):
            self.f("A%d" % i, addr >> i & 1)
        for k in range(4):
            self.f("BE%d" % k, be >> k & 1)
        self.f("-MRD" if write is None else "-MWR", 0)
        if write is not None:
            for i in range(32):
                self.f("D%d" % i, write >> i & 1)
        if ack_other:
            self.f("-ACK", 0)                           # (another card answers)
        while True:
            self.step()
            if self.v("CLK") == 0:
                break
        acked = self.v("-ACK") == 0
        while True:                                     # to the clock's end, then on while -WAIT
            was = self.v("CLK")
            self.step()
            if was == 0 and self.v("CLK") == 1:
                if self.v("-WAIT") != 0:
                    break
        data = sum((self.v("D%d" % i) or 0) << i for i in range(32))
        self.bus_idle()
        self.s.settle()
        return (data, acked) if write is None else acked
    def serve_dma(self, mem, clocks=40):
        """Grant the card's -BREQ and answer its cycle from mem; returns (addr, write data or None)."""
        for _ in range(clocks):
            self.clk_rise()
            if self.v("-BREQ") == 0:
                break
        else:
            raise SystemExit("FAIL: no -BREQ")
        self.f("-BGNT", 0)
        got = None
        for _ in range(clocks):
            self.clk_rise()
            # the memory: combinational on the card's strobes
            for _ in range(6):
                self.step()
                rd, wr = self.v("-MRD") == 0, self.v("-MWR") == 0
                if rd or wr:
                    a = sum((self.v("A%d" % i) or 0) << i for i in range(2, 32))
                    self.f("-ACK", 0)
                    if rd:
                        for i in range(32):
                            self.f("D%d" % i, mem.get(a, 0) >> i & 1)
                        got = (a, None)
                    else:
                        d = sum((self.v("D%d" % i) or 0) << i for i in range(32))
                        got = (a, d)
            if got and self.v("-BREQ") == 1:
                break
            if got and self.v("-MRD") == 1 and self.v("-MWR") == 1:
                self.f("-ACK", None)
                for i in range(32):
                    self.f("D%d" % i, None)
        self.f("-ACK", None)
        for i in range(32):
            self.f("D%d" % i, None)
        self.f("-BGNT", 1)
        if got and got[1] is None:
            got = (got[0], None)
        if got and got[1] is not None:
            mem[got[0]] = got[1]
        for _ in range(4):
            self.clk_rise()
        return got

def main():
    b = Bench()
    bad = []
    def want(ok, what):
        if not ok:
            bad.append(what)
            print("FAIL " + what)
            sys.exit(1)
    for _ in range(4):
        b.clk_rise()
    b.f("-RES", 1)
    b.f("PWROK", None)
    # ---- console mode: the lamps
    b.f("-CONMODE", 0)
    want(b.cycle(WIN4 + 0xF08, 0x12345678), "LAMPA written: no -ACK")
    want(b.cycle(WIN4 + 0xF0C, 0x9ABCDEF0), "LAMPD written: no -ACK")
    want(b.cycle(WIN4 + 0xF10, 0x15), "LAMPS written: no -ACK")
    b.frame(2)
    L = b.lamps()
    want(b.lamp_word("ADDR") == 0x12345678, "ADDRESS lamps %08X" % b.lamp_word("ADDR"))
    want(b.lamp_word("DATA") == 0x9ABCDEF0, "DATA lamps %08X" % b.lamp_word("DATA"))
    ST = ("RUN", "CONSOLE", "HALT", "KERNEL", "USER", "READ", "WRITE", "MEM", "REG", "ERROR")
    st = sorted(n for n in ST if L.get(n))
    want(st == ["CONSOLE", "HALT", "KERNEL", "READ", "REG"], "status lamps %s" % st)
    want(b.cycle(WIN4 + 0xF10, 0x11), "LAMPS written: no -ACK")      # (REG off: a memory address, so MEM)
    b.frame(2)
    st = sorted(n for n in ST if b.lamps().get(n))
    want(st == ["CONSOLE", "HALT", "KERNEL", "MEM", "READ"], "status lamps at MEM %s" % st)
    # ---- the levers
    b.sr(0xCAFEF00D)
    b.lever("HALT", 1); b.lever("REG", 1); b.lever("LOAD", 1)
    b.frame(2)
    d, a = b.cycle(WIN4 + 0xF00)
    want(a and d == 0xCAFEF00D, "SR read %08X (acked %s)" % (d, a))
    d, a = b.cycle(WIN4 + 0xF04)
    want(a and d == 0x103, "SW read %08X (acked %s)" % (d, a))
    want(b.v("-CONREQ") == 0, "-CONREQ high with HALT up")
    d, a = b.cycle(WIN4 + 0xFF0, be=1)
    want(a and d & 0xFF == 5, "ID read %02X (acked %s)" % (d & 0xFF, a))
    d, a = b.cycle(WIN4 + 0xFF4)
    want(a and d == 0, "ISR read %08X (acked %s)" % (d, a))
    d, a = b.cycle(WIN4 + 0xF08)
    want(not a, "LAMPA read back answered")
    b.lever("HALT", 0); b.lever("REG", 0); b.lever("LOAD", 0)
    b.frame(2)
    want(b.v("-CONREQ") == 1, "-CONREQ low with HALT down")
    # ---- the console RAM
    want(b.cycle(WIN4 + 0x40, 0x11223344), "RAM write: no -ACK")
    want(b.cycle(WIN4 + 0x44, 0xA5000000, be=8), "RAM byte write: no -ACK")
    d, a = b.cycle(WIN4 + 0x40)
    want(a and d == 0x11223344, "RAM read %08X" % d)
    d, a = b.cycle(WIN4 + 0x44, be=8)
    want(a and d >> 24 == 0xA5, "RAM byte read %08X" % d)
    # ---- running: the bus listener (BUS), the path listener (PATHS)
    b.f("-CONMODE", 1)
    b.cycle(0x00001234 & ~3, 0x55AA00FF, ack_other=True)
    b.frame(2)
    L = b.lamps()
    want(b.lamp_word("ADDR") == 0x00001234 & ~3 and b.lamp_word("DATA") == 0x55AA00FF and L.get("WRITE") and
         L.get("RUN") and not L.get("CONSOLE") and not L.get("MEM"), "BUS lamps %08X %08X %s" % (b.lamp_word("ADDR"), b.lamp_word("DATA"),
                                                                           sorted(k for k, x in L.items() if x and not k[:4] in ("ADDR", "DATA"))))
    b.lever("PATHS", 1)
    for i in range(32):
        b.f("LR%d" % i, 0x0BADF00D >> i & 1)
    b.f("RSRC0", 1); b.f("MEM1", 1)
    b.f("CCLK", 1); b.s.settle(); b.f("CCLK", 0); b.s.settle()
    b.frame(2)
    want(b.lamp_word("DATA") == 0x0BADF00D and b.lamp_word("ADDR") == (1 | 1 << 8),
         "PATHS lamps %08X %08X" % (b.lamp_word("ADDR"), b.lamp_word("DATA")))
    b.lever("PATHS", 0)
    # ---- DMA while running: LOAD ADDR, EXAM, EXAM (+4), DEP, EXAM at REG
    mem = {0x2000: 0xDEADBEEF, 0x2004: 0x01234567}
    b.sr(0x00002000)
    b.frame(1)
    b.lever("LOAD", 1); b.frame(1); b.lever("LOAD", 0); b.frame(1)
    for _ in range(8):
        b.clk_rise()
    b.frame(1)
    want(b.lamp_word("ADDR") == 0x2000, "LOAD ADDR: ADDRESS lamps %08X" % b.lamp_word("ADDR"))
    b.lever("EXAM", 1); b.frame(1)
    got = b.serve_dma(mem)
    b.lever("EXAM", 0); b.frame(2)
    want(got == (0x2000, None) and b.lamp_word("DATA") == 0xDEADBEEF and b.lamps().get("READ") and b.lamps().get("MEM"),
         "EXAM: cycle %s, DATA lamps %08X" % (got, b.lamp_word("DATA")))
    b.lever("EXAM", 1); b.frame(1)
    got = b.serve_dma(mem)
    b.lever("EXAM", 0); b.frame(2)
    want(got == (0x2004, None) and b.lamp_word("ADDR") == 0x2004 and b.lamp_word("DATA") == 0x01234567,
         "EXAM again: cycle %s, lamps %08X %08X" % (got, b.lamp_word("ADDR"), b.lamp_word("DATA")))
    b.sr(0x600DCAFE); b.frame(1)
    b.lever("DEP", 1); b.frame(1)
    got = b.serve_dma(mem)
    b.lever("DEP", 0); b.frame(2)
    want(got == (0x2004, 0x600DCAFE) and b.lamps().get("WRITE") and b.lamp_word("DATA") == 0x600DCAFE,
         "DEP: cycle %s, DATA lamps %08X" % (got, b.lamp_word("DATA")))
    b.lever("REG", 1); b.frame(1)
    b.lever("EXAM", 1); b.frame(1)
    for _ in range(8):
        b.clk_rise()
    b.lever("EXAM", 0); b.frame(2)
    want(b.lamps().get("ERROR") and b.v("-BREQ") == 1, "EXAM at REG: no ERROR, or a DMA request")
    print("PASS panel card at gate level (with its panel: console lamps, levers, SR, SW, ID, RAM, the bus and "
          "path listeners, DMA LOAD ADDR, EXAM, EXAM +4, DEP, EXAM at REG; MEM at MEM, dark at REG and BUS)")

if __name__ == "__main__":
    main()
