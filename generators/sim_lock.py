#!/usr/bin/env python3
"""The bus lock at gate level (D54, D164): the CPU card and the MMU / data
card as wired (sim_sys.py), a program of SWAPs and plain loads
(emulator/test/lock_test.asm), and a DMA master on slot 0 that asks for the
bus (-BREQ0) at a chosen point, keeps the grant two bus clocks and lets go.
What the arbiter grants, and at which CLK edge, is then checked against the
rule, not against the design:

  during    the request arrives in the middle of a locked LOADW: no grant
            at any CLK edge from the LOADW's start to its STOREW's commit
            (or a fault); it comes at the first edge after that commit.
  before    the request is already up in the microcycle before the locked
            LOADW: granted at the LOADW's start edge, as any request is
            (the LOADW then waits for the bus).
  unlocked  the request arrives in the middle of a plain load: granted at
            the next CLK edge.

The edge at which the arbiter decides is the one between oscillator phase 7
and 0; what it saw is the state sampled just before (phase 7). The tenure
is tracked from the microcode's fields on the local link (MEM, LOCKREQ) and
the commits, never from LOCKED or -LOCK.

    python3 sim_lock.py SCENARIO image.bin      (exit 0: every request as the rule says)
"""
import os, sys, subprocess, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sim_sys                                          # noqa: E402
import p32ucode as UC                                   # noqa: E402

LOADW, STOREW, LOAD = UC.MEM["LOADW"], UC.MEM["STOREW"], UC.MEM["LOAD"]
HOLD_EDGES = 2                                          # the master keeps the bus two bus clocks

class LockSim(sim_sys.SystemSim):
    def __init__(self, image, scenario, targets=()):
        super().__init__(image)
        self.scenario, self.targets = scenario, set(targets)
        self.ucount = 0                                 # commits so far
        self.in_tenure, self.end_tenure = False, False  # the rule's lock: a locked LOADW to its STOREW's commit
        self.pre = None                                 # the state the arbiter saw at the last edge
        self.req = None                                 # the request up: its record
        self.granted_edges = None                       # edges the master has had the bus
        self.edges = 0                                  # CLK edges so far
        self.results, self.errors = [], []
        self.waits = 0                                  # clocks a CPU bus cycle waited for the master
        self.loadw_starts = []                          # (--record) the commit after which each locked LOADW runs
        self.sim._force("-BREQ0", 1)
        self.sim.settle()

    def mm(self):
        return self.bits(["MEM0", "MEM1", "MEM2"])

    def hook(self, phase):
        s, v = self.sim, self.v
        if phase == 0:                                  # just after a CLK edge: what the arbiter did there
            self.edges += 1
            bgnt = s.val.get("-BGNT0")
            if self.req and self.granted_edges is None and bgnt == 0:
                self.grant()
            elif self.granted_edges is not None:
                self.granted_edges += 1
                if self.granted_edges == HOLD_EDGES:
                    s._force("-BREQ0", 1)               # the master is done: lets go
                    s.settle()
                elif self.granted_edges > HOLD_EDGES and bgnt == 1:
                    self.req, self.granted_edges = None, None
                    self.answer_bus()                   # the CPU's held cycle comes back onto the bus
            if self.end_tenure:
                self.in_tenure = self.end_tenure = False
        locking = self.mm() == LOADW and v("LOCKREQ")
        if phase == 7:                                  # the state the arbiter is about to see
            commit = not v("STALL") and not v("HOLD") and not v("LOADING")
            if self.granted_edges is not None and self.granted_edges < HOLD_EDGES and self.mm() != 0:
                self.waits += 0 if commit else 1        # the CPU's cycle held while the master has the bus
                if commit and self.mm() in (LOADW, STOREW, LOAD):
                    self.errors.append("a CPU bus cycle committed while the master had the bus")
            if locking and not self.in_tenure:
                self.in_tenure = True
                self.loadw_starts.append(self.ucount)
            if commit and self.in_tenure and (self.mm() == STOREW or v("FAULT")):
                self.end_tenure = True                  # (ends after this edge: the STOREW's commit decides locked)
            self.pre = dict(edge=self.edges + 1, locked=self.in_tenure, ucount=self.ucount, mm=self.mm(),
                            commit=commit, tenure_ends=self.end_tenure)
            if commit and not v("RESET"):
                self.ucount += 1
        if phase == 2 and self.req is None:             # a request arrives, mid-microcycle
            ask = {"during": locking,
                   "unlocked": self.mm() == LOAD,
                   "before": self.ucount in self.targets}.get(self.scenario)
            if ask:
                self.req = dict(edge=self.edges, ucount=self.ucount, mm=self.mm(), tenure=self.in_tenure)
                s._force("-BREQ0", 0)
                s.settle()

    def answer_bus(self):
        """sim_sys answers a bus cycle once, as its microcycle begins. A CPU cycle that waited (STALL) while
        the master had the bus puts its strobes out only once the grant drops: answer it then, the same way."""
        import ctypes
        s, g, lib = self.sim, self.sim.val.get, self.lib
        self.bus_d, self.bus_ack = None, 0
        a = sum((g("A%d" % i) or 0) << i for i in range(2, 32))
        be = sum((g("BE%d" % i) or 0) << i for i in range(4))
        out = ctypes.c_uint32()
        self.bus_a = a
        if g("-MRD") == 0:
            self.bus_ack = lib.bm_phys(0, a, be, 0, ctypes.byref(out))
            self.bus_d = out.value if self.bus_ack else None
        elif g("-MWR") == 0:
            data = sum((g("D%d" % i) or 0) << i for i in range(32))
            self.bus_ack = lib.bm_phys(1, a, be, data, ctypes.byref(out))
        s._poke.add("BUS")
        s.settle()

    def grant(self):
        """-BGNT0 fell at the edge just passed: check it against the rule."""
        r, p = self.req, self.pre
        wait = p["edge"] - r["edge"]                    # edges from the request to the grant (1: the next edge)
        self.granted_edges = 0
        res = dict(wait=wait, ucount=r["ucount"])
        if p["locked"]:
            self.errors.append("granted at edge %d inside a locked tenure (the request came at microcycle %d)"
                               % (p["edge"], r["ucount"]))
        if self.scenario == "during":
            res["after_storew"] = p["edge"] - self.storew_edge if self.storew_edge else None
            if res["after_storew"] != 1:
                self.errors.append("granted %s edges after the STOREW's commit, not at the next edge"
                                   % res["after_storew"])
        elif self.scenario == "before":
            starts = self.mm() == LOADW and self.v("LOCKREQ")     # (after the edge: the LOADW is the microcycle now)
            if wait != 1 or p["ucount"] != r["ucount"] or not starts:
                self.errors.append("a request pending before the LOADW granted after %d edges, not at its start" % wait)
        elif self.scenario == "unlocked" and wait != 1:
            self.errors.append("a request in a plain load granted after %d edges, not at the next edge" % wait)
        self.results.append(res)

    storew_edge = None
    def tick(self):
        pre_end = self.end_tenure
        super().tick()
        if self.end_tenure and not pre_end:
            self.storew_edge = self.edges + 1           # the STOREW's commit edge comes next

    def stop(self, msg, status):
        if not msg.startswith("HALT"):
            self.errors.append("the program did not HALT: " + msg)
        elif status != 0:
            self.errors.append("HALT with r1 != 0: " + msg)
        if self.scenario == "record":
            print(" ".join(str(u) for u in self.loadw_starts))
            sys.exit(0 if not self.errors else 1)
        n = len(self.results)
        if n == 0:
            self.errors.append("no request was granted")
        waits = sorted({r["wait"] for r in self.results})
        if self.scenario == "before" and self.waits < n:
            self.errors.append("the locked LOADW did not wait for the master (%d clocks held)" % self.waits)
        sys.stderr.write("%s; %s: %d requests granted, %s edges from request to grant, CPU bus cycles held %d clocks%s\n" % (
            msg, self.scenario, n, "/".join(map(str, waits)), self.waits,
            "" if not self.errors else "; " + "; ".join(self.errors[:3])))
        sys.exit(1 if self.errors else 0)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scenario", choices=["during", "before", "unlocked", "record"])
    ap.add_argument("image")
    a = ap.parse_args()
    targets = ()
    if a.scenario == "before":                          # where the locked LOADWs start, from a run with no DMA
        out = subprocess.run([sys.executable, __file__, "record", a.image], capture_output=True, text=True)
        if out.returncode:
            sys.exit("sim_lock: the record run failed: " + out.stderr.strip()[-300:])
        targets = [int(u) - 1 for u in out.stdout.split()]     # the microcycle before each
    LockSim(a.image, a.scenario, targets).run()

if __name__ == "__main__":
    main()
