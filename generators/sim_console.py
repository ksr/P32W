#!/usr/bin/env python3
"""sim_console.py -- the CPU card, the panel interface card and the panel board together, at gate level (D156).

The boot ROM's console program run on the machine as wired, worked from the panel's levers. Three netlists are
joined as the backplane and the panel's cable join them:

  * the CPU card (card_cpu.py: the real control store, its CONSOLE and CONREQ GALs) and the MMU / data card
    (card_mmu.py), as sim_sys.py joins them;
  * the panel interface card (card_panel.py) in slot 3: its bus lines, the local link it listens to (LR, the
    path fields, CCLK, -CONMODE, -CPUHOLD, SUPER), -CONREQ, PWROK, its -BREQ3 / -BGNT3 pair, and -PANELIN tied
    to ground as the card ties it (p32bus.PRESENT);
  * the panel board (card_fpanel.py) on the card's J4 ribbon, pin for pin (sim_panel.py's join: the cable's
    100 R series resistors as wires).

Only memory and the boot ROM are a model: p32uemu's bus model answers what the MMU / data card asks outside
window 4 (as in sim_sys.py's runs). Window 4 is the card's: its RAM holds the console's save area and stack,
its SR, SW, LAMPA, LAMPD, LAMPS, ID registers are the card's chips.

The levers are the panel board's switch nets (a lever on joins its input to ground); the lamps are read back
from the panel's TPIC6B595 drain registers. The card's 4 MHz scan oscillator runs beside the CPU's 24 MHz one
(every third 41.7 ns step), and the debounce is shortened as sim_panel.py's is: every frame takes the levers'
latch (the card takes it every 256th, 21 ms; that would be about 63,000 bus clocks a lever).

The script is p32emu's -FP language (p32io.h), run against the hardware:
  sr HEX | halt | run | reg | mem | paths | bus    the levers, set at once
  press BUTTON     the lever on until the console has seen it, then off; the line's lamps once the release
                   is latched and the console waits again (or the program runs)
  console          wait until console mode, the console waiting at its poll loop; the lamps
  after N          wait N instructions
  end              stop
"press reset" is not taken (the card's RESET pulls PWROK: not this run's).

A line of lamps goes to the log after each press and console, as p32emu -FL writes it. Then the run is
compared with p32emu (and p32uemu) on the same script (--compare):
  * the lamps: every line in console mode exactly, but for the HALT lamp, which is lit in console mode
    (GAL PSW's HALTL, front-panel-design.md section 4) where p32emu's -FL line writes HALT for the lever
    alone. A line after a press that set the program running is not compared: p32emu writes it at once,
    and here the run may be over before the panel's next frame (a frame is 82 us);
  * the state trace at every instruction, less the console's idle reads of SW (the poll loop, con_poll to
    its beqz): a lever here is a level the console sees through the card's frame latch, where p32emu's is a
    pulse at an instruction boundary, so the number of idle reads differs;
  * HALT up at power-on: the card's -CONREQ is low before the reset sequence ends, so the CPU card enters
    console mode at that END (CPC 0, CR1 0), where the emulators, whose script acts at the first instruction
    boundary, run the ROM's first instruction first (CPC 4, CR1 1). That instruction is dropped from their
    trace, and in the first console session a line may differ by those two words only;
  * a program halted from the panel while it runs stops where the card's latch took HALT, not after the
    script's N: p32emu is given the N that stops it at the same instruction, and must stop there.

    python3 sim_console.py [-s TRACE] [-L LAMPS] [--compare] SCRIPT monitor.bin
"""
import os, sys, argparse, subprocess, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import card_panel, card_fpanel                          # noqa: E402
import sim_sys                                          # noqa: E402

ROOT = os.path.normpath(os.path.join(HERE, ".."))
WIN4 = 0xFFFFC000
CONMASK = 0x10                                          # the trace's st: CON

class PanelCard:
    """The interface card and its panel board as one card (the name the backplane knows it by: its -PANELIN
    tied): the card's nets keep their names (its bus side), the panel board's are FP.name; J4 and the cable's
    series resistors joined through."""
    def __init__(self, card, panel):
        self.name = card.name
        self.parts, self.nets, self.nc = {}, {}, set()
        parent = {}
        def find(x):
            parent.setdefault(x, x)
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        def name(tag, n):
            return n if n in ("VCC", "GND") or tag == "C" else "FP." + n
        def join(a, b):
            pa, pb = find(a), find(b)
            if pa != pb:
                if pb in ("VCC", "GND") or (pb[:3] != "FP." and pa[:3] == "FP."):
                    parent[pa] = pb                     # (the card's name wins: its bus nets)
                else:
                    parent[pb] = pa
        where = {}
        for tag, c in (("C", card), ("P", panel)):
            for n, ps in c.nets.items():
                for r, p in ps:
                    where[(tag, r, p)] = name(tag, n)
        for tag, c in (("C", card), ("P", panel)):
            for r, (dev, fn, val) in c.parts.items():
                if dev == "R" and val == "100":
                    join(where[(tag, r, "1")], where[(tag, r, "2")])
        for pin in range(1, 17):
            a, b = where.get(("C", "J4", str(pin))), where.get(("P", "J4", str(pin)))
            if a and b:
                join(a, b)
        ref = lambda tag, r: r if tag == "C" else "FP." + r
        for tag, c in (("C", card), ("P", panel)):
            for r, part in c.parts.items():
                if r == "J4" or (tag == "P" and part[0] == "DIN96"):
                    continue
                self.parts[ref(tag, r)] = part
            for n, ps in c.nets.items():
                root = find(name(tag, n))
                self.nets.setdefault(root, []).extend((ref(tag, r), p) for r, p in ps if r != "J4")
            for r, p in c.nc:
                if r != "J4":
                    self.nc.add((ref(tag, r), p))

class Done(Exception):
    pass

class ConsoleSim(sim_sys.SystemSim):
    def __init__(self, image, script, trace, lamps, listing):
        card, Gp, role = card_panel.build()
        panel = card_fpanel.build()[0]
        sim_sys.SLOT_NETS["PNL"] = {"-BREQ": "-BREQ3", "-BGNT": "-BGNT3"}     # slot 3's pair (D156)
        self.prole = {k: "PNL." + r for k, r in role.items()}
        super().__init__(image, trace, 0, extra=[("PNL", PanelCard(card, panel), Gp)])
        s = self.sim
        self.pull_up("PWROK", "-CONREQ")                # (the backplane's and the power supply's pull-ups)
        self.lamps_out = open(lamps, "w") if lamps else None
        self.script = [ln.split("#")[0].split() for ln in open(script)]
        self.script = [w for w in self.script if w]
        self.line = 0
        self.wait = None                                # what the current line waits for
        self.osc_n = 0
        self.frames = 0                                 # LLATCH rises so far
        self.armed = False
        self.prev_pc = None
        self.idle = 0                                   # idle reads of SW seen (the console waiting)
        self.seg = []                                   # [con, instructions] runs, for the comparison
        poll = beq = None
        lines = open(listing).read().splitlines()
        for i, ln in enumerate(lines):
            if ln.strip() == "con_poll:":
                poll = int(lines[i + 1].split()[0], 16)
            if "beqz  r2, con_poll" in ln:
                beq = int(ln.split()[0], 16)
        if poll is None or beq is None:
            sys.exit("sim_console: con_poll not found in %s" % listing)
        self.poll, self.beq = poll, beq
        s._force("PNL.OSC", 0)
        for k in range(32):
            self.lever("SR%d" % k, 0)
        s.settle()

    def v(self, n):
        """(sim_sys's check "an exception with VBR still 0" reads GOINTR; console entry is GOINTR too, by GAL
        CONREQ's CONGO, and needs no VBR: the HALT lever up at power-on enters it before the ROM's first
        instruction sets one.)"""
        if n == "GOINTR" and super().v("CONGO"):
            return 0
        return super().v(n)

    # ---- the panel
    def lever(self, name, on):
        self.sim._force("PNL.FP.SW_" + name, 0 if on else None)
    def pv(self, n):
        return self.sim.val.get("PNL." + n)
    def lamps(self):
        out = {}
        for ref, (dev, fn, val) in self.card.parts.items():
            if dev != "TPIC6B595":
                continue
            st = self.sim.state.get(ref, {})
            for d in range(8):
                n = self.sim.pinnet.get((ref, "DRAIN%d" % d))
                if n is None:
                    continue
                nm = n.split(".")[-1]
                if nm.startswith("LD_"):
                    out[nm[3:]] = bool(st.get("out", 0) >> d & 1)
        return out
    def lamp_line(self):
        L = self.lamps()
        w = lambda p: sum(1 << k for k in range(32) if L.get("%s%d" % (p, k)))
        line = "ADDRESS %08X DATA %08X" % (w("ADDR"), w("DATA"))
        for n in ("CONSOLE", "RUN", "HALT", "KERNEL", "USER", "READ", "WRITE", "MEM", "REG", "ERROR"):
            if L.get(n):
                line += " " + n
        return line

    def hook(self, phase):
        """Each 41.7 ns: the card's 4 MHz oscillator every third; the debounce shortened (every frame latches)."""
        s = self.sim
        self.osc_n += 1
        if self.osc_n % 3 == 0:
            s._force("PNL.OSC", 1 - (s.val.get("PNL.OSC") or 0))
        ll = self.pv("LLATCH")
        if ll == 1 and not self.last_ll:
            self.frames += 1
            self.armed = True
        self.last_ll = ll
        if self.armed and self.pv("LOADN") == 0:
            self.armed = False
            for k in ("frm0", "frm1"):
                s.state.setdefault(self.prole[k], {"q": 15})["q"] = 15
                s._poke.add(self.prole[k])
    last_ll = 0

    # ---- each instruction start (its state written): the script
    def write_trace(self):
        super().write_trace()
        pc, con = self.pc(), self.v("CON")
        if not self.seg or self.seg[-1][0] != con:
            self.seg.append([con, 0])
        self.seg[-1][1] += 1
        if con and pc == self.poll and self.prev_pc == self.beq:
            self.idle += 1
        self.at_pc = pc
        self.prev_pc = pc
        self.step_script()

    def log(self):
        line = self.lamp_line()
        if self.lamps_out:
            self.lamps_out.write(line + "\n")
            self.lamps_out.flush()

    def step_script(self):
        """Run the script until a line waits."""
        while True:
            w = self.wait
            if w is not None:
                k = w[0]
                if k == "frames":
                    return                              # (hook() moves it)
                if k == "after":
                    if self.icount < w[1]:
                        return
                elif k == "seen":                       # the console has taken the press
                    if not (self.at_pc == self.beq + 4 or not self.v("CON")):
                        return
                    self.lever(w[1], 0)                 # let go: wait for the latch to take it
                    self.wait = ("frames", self.frames + 2, "settle")
                    return
                elif k == "settle":                     # the release latched: waiting again, or running
                    if self.v("CON") and self.idle <= w[1]:
                        return
                    self.wait = ("frames", self.frames + 2, "log")      # (the lamps: a frame shows what was
                    return                                              # there as it began)
                elif k == "console":
                    if not (self.v("CON") and self.idle > w[1]):
                        return
                    self.wait = ("frames", self.frames + 2, "log")
                    return
                self.wait = None
            if self.line >= len(self.script):
                raise Done()
            words = self.script[self.line]
            self.line += 1
            cmd, arg = words[0], (words[1] if len(words) > 1 else "")
            if cmd == "sr":
                v = int(arg, 16)
                for k in range(32):
                    self.lever("SR%d" % k, v >> k & 1)
            elif cmd in ("halt", "run"):
                self.lever("HALT", cmd == "halt")
            elif cmd in ("reg", "mem"):
                self.lever("REG", cmd == "reg")
            elif cmd in ("paths", "bus"):
                self.lever("PATHS", cmd == "paths")
            elif cmd == "after":
                self.wait = ("after", self.icount + int(arg, 0))
            elif cmd == "console":
                self.wait = ("console", self.idle)
            elif cmd == "press":
                b = {"load": "LOAD", "exam": "EXAM", "dep": "DEP", "cont": "CONT", "step": "STEP",
                     "start": "START", "boot": "BOOT"}.get(arg)
                if b is None:
                    sys.exit("sim_console: script line %d: press %s is not run at gate level" % (self.line, arg))
                self.lever(b, 1)
                self.wait = ("seen", b)
            elif cmd == "end":
                raise Done()
            else:
                sys.exit("sim_console: script line %d: not a panel command: %s" % (self.line, " ".join(words)))

    def frames_due(self):
        w = self.wait
        if w and w[0] == "frames" and self.frames >= w[1]:
            nxt = w[2]
            if nxt == "settle":
                self.wait = ("settle", self.idle)
            elif nxt == "log":
                self.log()
                self.wait = None
            return True
        return False

    def run(self):
        s = self.sim
        self.step_script()                              # (the levers set before power comes up)
        # power-on: PWROK held low until the card has latched the levers twice (a real supply's reset is longer
        # than the 21 ms latch); then let go to its pull-up
        while self.frames < 3:
            self.tick()
        s._force("PWROK", None)
        while True:
            self.tick()
            if self.frames_due():
                self.step_script()

def strip(trace, lo, hi):
    """The trace less the console's idle reads (con_poll through its beqz)."""
    return [ln for ln in trace if not (lo <= int(ln[:8], 16) <= hi)]

def segments(trace):
    seg = []
    for ln in trace:
        con = int(ln.split("st=")[1].split()[0], 16) & CONMASK != 0
        if not seg or seg[-1][0] != con:
            seg.append([con, 0])
        seg[-1][1] += 1
    return seg

def power_on(g_trace, e_trace):
    """HALT up at power-on: the card's -CONREQ is low before the reset sequence ends, so the CPU card enters
    console mode at that END, before the ROM's first instruction (CPC 0, CR1 0). The emulators' script acts
    at instruction boundaries, the first after the reset: they run the ROM's first instruction (mfcr r1, STATUS)
    and enter with CPC 4, CR1 1. Returns the emulator's trace less that instruction, and how many of the first
    lines (the first console session, to the first exit) are compared by PC alone; (e_trace, 0) otherwise."""
    con = lambda ln: int(ln.split("st=")[1].split()[0], 16) & CONMASK != 0
    if g_trace and e_trace and con(g_trace[0]) and not con(e_trace[0]):
        first = next((i for i, ln in enumerate(g_trace) if not con(ln)), len(g_trace))
        return e_trace[1:], first
    return e_trace, 0

def power_on_only(x, y):
    """In the first console session, a line may differ only by the power-on entry's two words: CPC 0 against
    4, CR1 0 against 1 (copied into the save area and read back by the console)."""
    return all(p == q or (p, q) in (("00000000", "00000004"), ("00000000", "00000001"))
               for p, q in zip(x.split(), y.split()))

def emu_run(emu, script, image, extra=()):
    d = tempfile.mkdtemp(prefix="p32con")
    fp, fl, tr = (os.path.join(d, n) for n in ("s.fp", "l.out", "s.trace"))
    open(fp, "w").write("".join(" ".join(w) + "\n" for w in script))
    r = subprocess.run([emu, "-l", "2000000"] + list(extra) + ["-FP", fp, "-FL", fl, "-s", tr, image],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True)
    return r.returncode, open(fl).read().splitlines(), open(tr).read().splitlines(), r.stderr

def compare(sim, script, image, trace_path, lamps):
    """The gate-level run against p32emu and p32uemu on the same script (see the module's text)."""
    E = os.path.join(ROOT, "emulator")
    g_trace = open(trace_path).read().splitlines()
    g_seg = segments(g_trace)
    st, e_lamps, e_trace, err = emu_run(os.path.join(E, "p32emu"), script, image)
    if st:
        return "p32emu on the script: status %d %s" % (st, err.strip())
    e_trace, first = power_on(g_trace, e_trace)
    e_seg = segments(e_trace)
    if len(e_seg) != len(g_seg):
        return "console mode entered %d times at gate level, %d in p32emu" % (len(g_seg), len(e_seg))
    # each 'after N' of the script, in turn: p32emu's N moved so its program stops where the card's latch
    # stopped it (one at a time: where one run stops changes the next run's length)
    adj = [list(w) for w in script]
    afters = [i for i, w in enumerate(adj) if w[0] == "after"]
    moved = []
    while True:
        runs = [k for k, (c, n) in enumerate(g_seg) if not c and n != e_seg[k][1]]
        if not runs or not afters:
            break
        i, k = afters.pop(0), runs[0]
        n = int(adj[i][1], 0) + g_seg[k][1] - e_seg[k][1]
        moved.append("after %s -> %d" % (adj[i][1], n))
        adj[i] = ["after", str(n)]
        st, e_lamps, e_trace, err = emu_run(os.path.join(E, "p32emu"), adj, image)
        if st:
            return "p32emu on the adjusted script: status %d %s" % (st, err.strip())
        e_trace, first = power_on(g_trace, e_trace)
        e_seg = segments(e_trace)
        if len(e_seg) != len(g_seg):
            return "console mode entered %d times at gate level, %d in p32emu" % (len(g_seg), len(e_seg))
    if [(c, 0 if c else n) for c, n in e_seg] != [(c, 0 if c else n) for c, n in g_seg]:   # (console: idle reads)
        return "console mode and running differ: gate %s, p32emu %s" % (g_seg, e_seg)
    ust, u_lamps, u_trace, err = emu_run(os.path.join(E, "p32uemu"), adj, image,
                                         ["-u", os.path.join(ROOT, "microcode", "p32ucode.bin")])
    if ust or power_on(g_trace, u_trace)[0] != e_trace or u_lamps != e_lamps:
        return "p32uemu differs from p32emu on the adjusted script (status %d)" % ust
    na = len(strip(g_trace[:first], sim.poll, sim.beq))
    a, b = strip(g_trace, sim.poll, sim.beq), strip(e_trace, sim.poll, sim.beq)
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y and not (i < na and power_on_only(x, y)):
            return "state differs at the %dth instruction outside the idle reads:\n  gate  %s\n  p32emu %s" % (i + 1, x, y)
    if len(a) != len(b):
        return "%d instructions outside the idle reads at gate level, %d in p32emu" % (len(a), len(b))
    g_l = open(lamps).read().splitlines()
    if len(g_l) != len(e_lamps):
        return "%d lamp lines at gate level, %d from p32emu" % (len(g_l), len(e_lamps))
    running = 0
    for i, (x, y) in enumerate(zip(g_l, e_lamps)):
        if " CONSOLE" not in y:
            running += 1                                # (a press that set the program running: see above)
            continue
        if " HALT" not in y:                            # the HALT lamp is lit in console mode (GAL PSW's HALTL,
            y = y.replace(" CONSOLE", " CONSOLE HALT")  # front-panel-design.md section 4); p32emu's -FL line
                                                        # writes HALT for the lever alone
        if (x[16:] != y[16:]) if (i == 0 and first) else (x != y):
            return "lamps, line %d:\n  gate   %s\n  p32emu %s" % (i + 1, x, y)
    nd = sum(1 for x, y in zip(a[:na], b) if x != y)
    return ("PASS", len(a), len(g_trace), len(g_l) - running, moved, nd)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-s", dest="trace")
    ap.add_argument("-L", dest="lamps")
    ap.add_argument("--compare", action="store_true")
    ap.add_argument("script")
    ap.add_argument("image")
    a = ap.parse_args()
    tmp = tempfile.mkdtemp(prefix="p32con")
    trace = a.trace or os.path.join(tmp, "g.trace")
    lamps = a.lamps or os.path.join(tmp, "g.lamps")
    listing = os.path.splitext(a.image)[0] + ".lst"
    t0 = time.time()
    sim = ConsoleSim(a.image, a.script, trace, lamps, listing)
    try:
        sim.run()
    except Done:
        pass
    sim.trace.close()
    sim.lamps_out.close()
    took = time.time() - t0
    sys.stderr.write("sim_console: script done (%d instructions, %d cycles, %d frames, %.0f s)\n"
                     % (sim.icount, sim.cycles, sim.frames, took))
    if not a.compare:
        return
    script = [ln.split("#")[0].split() for ln in open(a.script)]
    r = compare(sim, [w for w in script if w], a.image, trace, lamps)
    if isinstance(r, str):
        print("FAIL " + r)
        sys.exit(1)
    _, n, total, nl, moved, nd = r
    print("PASS CPU + MMU / data + panel cards and the panel board, gate level: the boot ROM's console worked from "
          "the levers (deposit, start with HALT up, examine, continue, halt, deposit a register, continue to the "
          "program's HALT; %d instructions, %d of them outside the console's idle reads as p32emu and p32uemu "
          "have them (%d differ only by the power-on entry's CPC 0 / CR1 0); %d lamp lines in console mode as "
          "p32emu's%s)" % (total, n, nd, nl, "; p32emu's " + ", ".join(moved) if moved else ""))

if __name__ == "__main__":
    main()
