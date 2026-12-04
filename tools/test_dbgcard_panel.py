#!/usr/bin/env python3
"""test_dbgcard_panel.py -- tools/dbgcard.py's software panel (D156; docs/front-panel-design.md section 8a)
against a stand-in for the machine: the firmware's CON, RD and WR on a memory, and a console that keeps the
save area as software/monitor/console.inc does (CONPAGE, C_AREA, V_CMD, V_COUNT, V_STATE). The console
program itself is tested in both emulators by make test (softpanel, bothpanels); this checks the Mac's side
of the same protocol.

    python3 tools/test_dbgcard_panel.py        PASS ... and exit 0, or the failures and exit 1
"""
import io, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dbgcard                                          # noqa: E402
from dbgcard import CONPAGE, C_AREA, PANEL_RAM, V_ADDR, V_CMD, V_COUNT, V_STATE   # noqa: E402


class Machine:
    """The card's firmware (CON, RD, WR) and, behind it, a CPU running a counting loop at 0x100000 with the
    console program: -CONREQ low enters console mode at the next instruction; a command in V_CMD is taken
    there. One instruction runs between commands to the card."""
    def __init__(self, panel_card=False):
        self.mem, self.con = {}, 0
        self.area = PANEL_RAM if panel_card else CONPAGE
        self.regs = [0] * 24
        self.regs[16], self.regs[17], self.regs[23] = 0x100000, 1, 0x1FF000     # pc, status (S), ssp
        self.in_console = False
        self.count = 0
    def rd(self, a):
        return self.mem.get(a, 0)
    def wr(self, a, v):
        self.mem[a] = v & 0xFFFFFFFF
    def instruction(self):                              # the program: r1 += 1, r2 += 3
        r = self.regs
        r[1], r[2], r[16] = r[1] + 1, r[2] + 3, r[16] + 4
    def enter(self):
        a = self.area
        for n, v in enumerate(self.regs):
            self.wr(a + 4 * n, v)
        self.wr(CONPAGE + C_AREA, a)
        self.wr(a + V_CMD, 0)
        self.count += 1
        self.wr(a + V_COUNT, self.count)
        self.wr(a + V_ADDR, self.regs[16])
        self.wr(a + V_STATE, 1)
        self.in_console = True
    def leave(self):
        a = self.area
        self.wr(a + V_STATE, 0)
        self.regs = [self.rd(a + 4 * n) for n in range(24)]
        self.regs[0] = 0
        self.in_console = False
        self.instruction()                              # (CRET's END: one instruction before the next check)
    def tick(self):
        if not self.in_console:
            if self.con & 1:
                self.enter()
            else:
                self.instruction()
            return
        a = self.area
        c = self.rd(a + V_CMD)
        if not c:
            return
        self.wr(a + V_CMD, 0)
        if c == 2:                                      # START
            self.wr(a + 4 * 16, self.rd(a + V_ADDR))
            for n in range(1, 15):
                self.wr(a + 4 * n, 0)
            self.wr(a + 4 * 17, 1)
        elif c == 3:                                    # BOOT (the monitor's pboot)
            self.wr(a + 4 * 16, 0x400)
            self.wr(a + 4 * 17, 1)
        self.leave()
    def command(self, line):
        w = line.split()
        out = []
        if w[0] == "CON":
            if len(w) > 1:
                self.con = int(w[1], 16)
            out.append("OK con=%X" % self.con if len(w) == 1 else "OK")
        elif w[0] == "RD":
            a, n = int(w[1], 16), int(w[2], 16)
            out.append("%08X: %s" % (a, " ".join("%08X" % self.rd(a + 4 * k) for k in range(n))))
            out.append("OK")
        elif w[0] == "WR":
            a = int(w[1], 16)
            for k, t in enumerate(w[2:]):
                self.wr(a + 4 * k, int(t, 16))
            out.append("OK")
        else:
            out.append("ERR syntax")
        self.tick()
        return out


def main():
    bad = []
    def want(ok, what):
        if not ok:
            bad.append(what)
    for panel_card in (False, True):
        m = Machine(panel_card)
        pn = dbgcard.Panel(dbgcard.Card(m), timeout=0.5, wait=m.tick)
        where = "with the panel card" if panel_card else "no panel card"
        a, n = pn.halt()
        want(a == m.area and pn.con() & 1, "%s: halt: the area %08X, CON %X" % (where, a, pn.con()))
        r = pn.regs()
        want(r["pc"] == m.regs[16] and r["r15"] == 0x1FF000, "%s: regs: pc %08X, r15 %08X" % (where, r["pc"], r["r15"]))
        pc0 = r["pc"]
        pcs = pn.step(3)
        want(pcs == [pc0 + 4, pc0 + 8, pc0 + 12], "%s: step 3: %s" % (where, ["%08X" % p for p in pcs]))
        pn.setreg("r1", 0x7C0)
        pn.setreg("r0", 5)
        r = pn.regs()
        want(r["r1"] == 0x7C0 and r["r0"] == 0, "%s: reg r1 7C0, r0 5: r1 %08X, r0 %08X" % (where, r["r1"], r["r0"]))
        out = io.StringIO()
        dbgcard.panel_cli(pn, "reg", ["sp"], out)
        want(out.getvalue() == "r15 001FF000\n", "%s: reg sp: %r" % (where, out.getvalue()))
        pn.cont()
        want(not m.in_console and not pn.con() & 1, "%s: cont: running" % where)
        for _ in range(5):
            m.tick()
        pn.halt()
        r = pn.regs()
        want(r["r1"] > 0x7C0, "%s: cont, halt: r1 %08X past 7C0" % (where, r["r1"]))
        w = pn.start(0x100000)
        r = pn.regs()
        want(w and r["pc"] == 0x100004 and r["r1"] == 1 and r["r2"] == 3,
             "%s: start 100000, halted: pc %08X r1 %08X r2 %08X" % (where, r["pc"], r["r1"], r["r2"]))
        pn.con(panelin=True)
        want(pn.con() == 3, "%s: panelin on: CON %X" % (where, pn.con()))
        pn.con(panelin=False)
        pn.boot()
        want(not m.in_console and m.regs[16] == 0x404, "%s: boot: pc %08X" % (where, m.regs[16]))
        try:
            pn.regs()
            want(False, "%s: regs while running: no error" % where)
        except dbgcard.CardError:
            pass
    if bad:
        print("FAIL dbgcard panel:\n  " + "\n  ".join(bad))
        sys.exit(1)
    print("PASS dbgcard panel (the software panel's protocol, with and without the panel card: halt, registers, "
          "step, set, cont, start, panelin, boot)")


if __name__ == "__main__":
    main()
