#!/usr/bin/env python3
"""The CPU card and the MMU / data card together, at gate level.

Both netlists (card_cpu.py, card_mmu.py) joined as the backplane joins them:
their J1-J3 nets are one, everything else stays on its card (CPU.name,
MMU.name). Only memory and the devices are a model: p32uemu's, as bus slaves
on J1 (emulator/p32busmodel.c's bm_phys / bm_iack), answering each bus
cycle the MMU / data card runs (-MRD, -MWR, -IACK; A2-A31, BE0-BE3, D0-D31;
-ACK). Everything the CPU sees of memory -- MAR, translation, the TLB and
its faults, steering, byte enables, BADADDR, the bus lock -- is now the
MMU / data card as wired. The state trace and the HALT line are
sim_cpu.py's, to compare with p32emu and p32uemu.

    python3 sim_sys.py [-s TRACE] [-l N] image.bin
"""
import os, sys, ctypes, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import card_cpu, card_mmu, card_mem, card_io, card_disk, card_video  # noqa: E402
import sim_cpu                                          # noqa: E402
from p32net import CONNECTORS                           # noqa: E402
from p32bus import SIGNALS, PRESENT                     # noqa: E402
import p32sim                                           # noqa: E402
from p32sim import Sim                                  # noqa: E402
import p32ucode as UC                                   # noqa: E402

SHARED = set(SIGNALS) | {"VCC", "GND"}

# a card's own radial pair, as the backplane names it in that card's slot
SLOT_NETS = {"DBG": {"-BREQ": "-BREQ0", "-BGNT": "-BGNT0"},     # the debug card: slot 0 (D64)
             "DSK": {"-BREQ": "-BREQ3", "-BGNT": "-BGNT3"}}     # the disk card: slot 3 (its DMA engine, D75)

OPTIONS = []                                            # (the option lists given to the model)

class System:
    """Cards as one netlist (what p32sim.Sim needs: parts, nets, nc)."""
    def __init__(self, cards):
        self.parts, self.nets, self.nc = {}, {}, set()
        # a card that is in ties its "I am in" line to its ground (D102): on the backplane that line
        # is then ground, for every card that has it
        tied = {PRESENT[card.name] for tag, card in cards if card.name in PRESENT}
        for tag, card in cards:
            for ref, part in card.parts.items():
                if ref in CONNECTORS:
                    continue                            # (the backplane joins them: no part)
                self.parts["%s.%s" % (tag, ref)] = part
            for net, pins in card.nets.items():
                net = SLOT_NETS.get(tag, {}).get(net, net)
                net = "GND" if net in tied else net
                name = net if net in SHARED else "%s.%s" % (tag, net)
                self.nets.setdefault(name, []).extend(("%s.%s" % (tag, r), p) for r, p in pins if r not in CONNECTORS)

MEMTOP = 0x04000000                                     # the memory cards' windows (D52)
IOWIN = 0xFFFFF000                                      # the I/O card's window, 7 (D52)
DISKWIN = 0xFFFFE000                                    # the disk card's, 6
VIDWIN = 0xFFFFD000                                     # the video card's, 5

class SystemSim(sim_cpu.CPU):
    holds = None                                        # (--holds: the hold-time cures' watch, D161)
    def __init__(self, image, trace=None, limit=0, memcard=False, iocard=False, ioargs=(), diskcard=False, extra=(),
                 fast=False, videocard=False):
        self.lib = sim_cpu.library()
        lib = self.lib
        U32 = ctypes.c_uint32
        lib.bm_phys.argtypes = [ctypes.c_int, U32, ctypes.c_uint, U32, ctypes.POINTER(U32)]
        lib.bm_iack.argtypes = [ctypes.c_uint, ctypes.POINTER(U32)]
        lib.bm_iack_other.argtypes = [ctypes.c_uint, ctypes.POINTER(U32)]
        lib.bm_ipend_other.restype = U32
        lib.bm_option.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_char_p)]
        for f in ("bm_uart_read", "bm_usb_read", "bm_rtc_read", "bm_net_get"):
            getattr(lib, f).restype = ctypes.c_uint
        if lib.bm_init(image.encode()):
            sys.exit("sim_sys: no memory")
        iocard = iocard or diskcard or videocard        # (the disk and video cards: the I/O card's timer at -C timing)
        self.iocard = iocard
        self.diskcard = diskcard
        self.videocard = videocard
        self.vid_irq, self.vid_hz, self.commits = 0, 4000000 if fast else 3000000, 0
        self.devs = []
        self.osc_ticks = 0
        if ioargs:
            # the model keeps pointers into the text (the video card's -V file, written by
            # its atexit handler after Python has freed its own objects): C copies, never freed
            libc = ctypes.CDLL(None)
            libc.strdup.restype, libc.strdup.argtypes = ctypes.c_void_p, [ctypes.c_char_p]
            argv = (ctypes.c_void_p * len(ioargs))(*[libc.strdup(a.encode()) for a in ioargs])
            OPTIONS.append(argv)
            if lib.bm_option(len(ioargs), ctypes.cast(argv, ctypes.POINTER(ctypes.c_char_p))):
                sys.exit("sim_sys: bad I/O option in %s" % " ".join(ioargs))
        cpu, Gc, rc = card_cpu.build()
        mmu, Gm, rm = card_mmu.build()
        cards = [("CPU", cpu), ("MMU", mmu)]
        self.G = dict(Gc, **Gm)
        self.memcard = memcard
        if memcard:                                     # the memory card at gate level, window 0 with the ROM
            mem, Gr, rr = card_mem.build()
            cards.append(("MEM", mem))
            self.G.update(Gr)
        if iocard:                                      # the I/O card at gate level, its default jumpers (D52)
            io, Gi, ri = card_io.build()
            cards.append(("IO", io))
            self.G.update(Gi)
        if diskcard:                                    # the disk card at gate level, window 6, level 1 (D52)
            dk, Gd, rd = card_disk.build()
            cards.append(("DSK", dk))
            self.G.update(Gd)
        if videocard:                                   # the video card at gate level, window 5, both devices on level 4 (D52)
            vd, Gv, rv = card_video.build()
            cards.append(("VID", vd))
            self.G.update(Gv)
        for tag, card, G in extra:                      # (more cards at gate level: the debug card's harness)
            cards.append((tag, card))
            self.G.update(G)
        self.card = self.join(cards)
        self.role = {k: "CPU." + v for k, v in rc.items()}
        s = self.sim = Sim(self.card, self.G.values())
        s.alu = p32sim.alu_guard(lib.bm_alu, UC.ALU.values())
        mc = os.path.join(sim_cpu.ROOT, "microcode")
        for k in range(UC.WORD_BYTES):
            s.rom[self.role["ucode%d" % k]] = open(os.path.join(mc, "u%d.bin" % k), "rb").read()
        s.rom[self.role["decop"]] = open(os.path.join(mc, "dec_op.bin"), "rb").read()
        s.rom[self.role["deccr"]] = open(os.path.join(mc, "dec_cr.bin"), "rb").read()
        self.load = False                                # (milestone 4: the store's SRAMs preloaded; sim_cpu.run)
        card_cpu.preload_store(s, self.role, net=lambda n: "CPU." + n if "CPU." + n in self.card.nets else n)
        self.pull_up("-ACK", "-WAIT", "-LOCK")          # open-drain: the backplane's pull-ups
        self.pull_up("-MRD", "-MWR", "-IACK")           # three-state: its holds, which matter while a device
                                                        # is master (the disk card's DMA drives no -IACK)
        if memcard:
            img = open(image, "rb").read()
            for lane in range(4):                       # the ROM's byte lanes
                s.rom["MEM." + rr["rom%d" % lane]] = img[lane::4]
            for j in ("WIN0", "WIN1"):                  # window 0: both window jumpers fitted
                s._force("MEM." + j, 0)
        if self.iocard:
            self.irq_setup()
        if iocard:
            self.io_setup(ri, ioargs)
        if diskcard:
            self.disk_setup(rd)
        if videocard:
            self.video_setup(vd, rv)
        # memory and the devices: a bus slave model in the simulator
        self.bus_d, self.bus_ack = None, 0
        pins = {("BUS", "D%d" % i): "D%d" % i for i in range(32)}
        pins[("BUS", "-ACK")] = "-ACK"
        for st in ["-MRD", "-MWR", "-IACK"] + ["A%d" % i for i in range(2, 32)]:
            pins[("BUS", st)] = st                      # (a slave answers only while it is asked, at its address)
            s.listen.setdefault(st, set()).add("BUS")
        self.bus_a = None
        s.pinnet.update(pins)
        s.models["BUS"] = self._bus
        self.trace = open(trace, "w") if trace else None
        self.limit = limit
        self.icount = self.cycles = 0
        self.fault = 0
        self.pending_trace = False
        # the oscillators are on the CPU card; the clock jumper (D74) picks one
        # through its 74ACT157 onto OSC, and -FAST tells the I/O card's timer
        self.osc = "CPU.OSC32" if fast else "CPU.OSC24"
        s._force(self.osc, 0)
        s._force("CPU.OSC24" if fast else "CPU.OSC32", 0)
        self.pull_up("-FAST")                           # (the backplane's pull-up: open = 3 MHz)
        s._force("CPU.STEPSW", 0)                       # the CLOCK switch at RUN (D76)
        if fast:
            s._force("-FAST", 0)
        s._force("PWROK", 0)
        self.irq(0)
        s.settle()

    # ---- the backplane, as the bus definition has it (sim_backplane.py: the board's own)
    def join(self, cards):
        return System(cards)

    def pull_up(self, *nets):
        for n in nets:
            self.sim.pull[n] = 1

    # ---- the I/O card's chips whose insides are p32io.h's models
    def add_dev(self, ref, model, clocks=()):
        """A chip whose insides are p32io.h's model: it reads its pins and is
        evaluated when they change; clocks: the pins whose rising edge it acts on."""
        s = self.sim
        from p32net import DEV
        s.models[ref] = model
        for p in DEV[self.card.parts[ref][0]]["pins"]:
            n = s.pinnet.get((ref, p))
            if n is not None:
                s.listen.setdefault(n, set()).add(ref)
        for c in clocks:
            s.clocked.setdefault(s.pinnet.get((ref, c)), set()).add(ref)
        self.devs.append(ref)

    def irq_setup(self):
        """-IRQ0-7 from the cards at gate level (open drain) and, for the cards
        still modelled, an open-drain driver from the bus model."""
        s = self.sim
        self.pull_up(*["-IRQ%d" % n for n in range(8)])     # (the backplane's pull-ups)
        self.other_irq = 0
        pins = {("OTHERIRQ", "-IRQ%d" % n): "-IRQ%d" % n for n in range(8)}
        s.pinnet.update(pins)
        s.models["OTHERIRQ"] = lambda ref, edge: {} if edge else \
            {"-IRQ%d" % n: (0 if self.other_irq >> n & 1 else None) for n in range(8)}
        self.timctl = None

    def io_setup(self, ri, ioargs):
        s = self.sim
        self.io_role = {k: "IO." + v for k, v in ri.items()}
        for net, v in card_io.defaults().items():
            if v == 0:
                s._force("IO." + net, 0)                # a fitted jumper; open ones read their pull-up
        port = 0
        for i, a in enumerate(ioargs):
            if a == "-p" and i + 1 < len(ioargs):
                port = int(ioargs[i + 1], 0)
        for i in range(8):
            s._force("IO.PI%d" % i, port >> i & 1)
        for k in range(4):
            self.add_dev(self.io_role["uart%d" % k], self._uart(k), ["-WR1"])
        self.add_dev(self.io_role["rtc"], self._rtc, ["-WR"])
        for k in range(2):
            self.add_dev(self.io_role["usb%d" % k], self._usb(k), ["16"])
        self.add_dev(self.io_role["pico"], self._pico, [])
        s.clocked.setdefault("IO.BCLK", set()).add(self.io_role["pico"])
        self.timctl = self.io_role["TIMCTL"]

    def disk_setup(self, rd):
        s = self.sim
        self.lib.bm_disk_gate(1)
        self.dk_role = {k: "DSK." + v for k, v in rd.items()}
        for net, v in card_disk.defaults().items():
            if v == 0:
                s._force("DSK." + net, 0)
        for p in range(card_disk.NPORT):
            self.add_dev(self.dk_role["port%d" % p], self._ata(p), [str(card_disk.ATA["-DIOW"])])

    def video_setup(self, vd, rv):
        """The video card (revision 2, D107) at gate level: its bus side as wired. Its two parts with no gates here
        are p32io.h's models at their pins: the chip's host side, the ATmega328P's firmware. The chip's memory side
        and the dots stand still (no dot clock): generators/sim_video_timing.py runs those."""
        s = self.sim
        self.lib.bm_video_gate(1)
        self.lib.bm_vid_time.argtypes = [ctypes.c_ulonglong, ctypes.c_uint]
        for f in ("bm_vid_chip_read", "bm_ps2_head"):
            getattr(self.lib, f).restype = ctypes.c_uint
        self.lib.bm_ps2_read_seen.argtypes = self.lib.bm_ps2_write_seen.argtypes = [ctypes.c_ulonglong]
        self.lib.bm_ps2_next.argtypes = [ctypes.POINTER(ctypes.c_longlong)]
        self.lib.bm_ps2_ready()                         # (the ATmega started long ago: a gate-level run is short)
        self.ps2 = {"ref": "VID." + rv["mcu"], "md": None, "src": 0, "ld": 1, "rdcmd": 1, "intreq": 0, "armed": False}
        for net, v in card_video.defaults().items():
            if v == 0:
                s._force("VID." + net, 0)
        self.add_dev("VID." + vd.kept["IC1"], self._acrtc())
        self.add_dev("VID." + rv["mcu"], self._atmega())

    def _acrtc(self):
        """The HD63484's host side. A read is taken as CS falls (the middle of the cycle's clock 2) and its word
        held on D0-D15 while CS is low; a write is taken as CS rises (the middle of clock 4). The chip's time for
        either is the cycle count as the access's first clock began, as p32uemu -C's is; its IRQ pin is looked
        up once a microcycle (after_commit)."""
        lib = self.lib
        D = ["D%d" % i for i in range(16)]
        def m(ref, edge):
            if edge:
                return {}
            g = lambda p: self.sim.get(ref, p)
            st = self.sim.state.setdefault(ref, {"cs": 1, "rw": 1, "rs": 0, "rd": False, "val": 0})
            cs, rw, rs = g("-CS"), g("R/W"), g("RS")
            if st["cs"] == 0 and cs == 1 and st["rw"] == 0:
                lib.bm_vid_time(self.cycles - 3, self.vid_hz)
                lib.bm_vid_chip_write(st["rs"], self._byte(ref, D))
            if cs == 0:
                st["rw"], st["rs"] = rw, rs or 0
            if cs == 0 and rw == 1:
                if not st["rd"]:
                    lib.bm_vid_time(self.cycles - 1, self.vid_hz)
                    st["rd"], st["val"] = True, lib.bm_vid_chip_read(rs or 0)
                out = {p: st["val"] >> i & 1 for i, p in enumerate(D)}
            else:
                st["rd"] = False
                out = {p: None for p in D}
            st["cs"] = cs
            out["-IRQ"] = 0 if self.vid_irq else None
            return out
        return m

    PS2_MD = ["PC%d" % i for i in range(6)] + ["PB0", "PB1"]

    def _atmega(self):
        """The PS/2 section's ATmega328P: its pins, as ps2_clock() last set them (MD0-7 driven or let go, LDDATA,
        -RDCMD, SRC, INTREQ)."""
        def m(ref, edge):
            if edge:
                return {}
            st = self.ps2
            if self.sim.get(ref, "-RESET") == 0:
                st.update(md=None, ld=1, rdcmd=1, intreq=0)
            out = {p: (None if st["md"] is None else st["md"] >> i & 1) for i, p in enumerate(self.PS2_MD)}
            out.update({"PD6": st["ld"], "PD7": st["rdcmd"], "PB5": st["src"], "PB4": st["intreq"]})
            return out
        return m

    def ps2_clock(self):
        """The ATmega328P's firmware (YACC1-D's embedded/video-ps2), once a bus clock as it begins (D109). What it
        does, and in which clock, is p32io.h's model of it, the one p32uemu -C runs: a byte into the data latch
        about 50 us after FULL was cleared, the command latch read about 30 us after BUSY rose, one thing at a
        time. Here its pins move for it: MD0-7, SRC and LDDATA low a clock, then LDDATA's rise (the latch and
        FULL take the byte), MD held a clock more; -RDCMD low a clock (BUSY cleared, the command read off MD).
        FULL and BUSY are the card's own flip-flops, so the model is told what the card did (FCLRN low: +0C was
        read the clock before; CMDQ high: a command was written), and after each clock its FULL and BUSY must be
        the card's: the run stops if they are not."""
        s, lib, st, c = self.sim, self.lib, self.ps2, self.cycles
        ref = st["ref"]
        if self.v("RESET"):
            return
        fclrn, cmdq = s.val.get("VID.FCLRN"), s.val.get("VID.CMDQ")
        if fclrn == 0 and st["armed"]:
            lib.bm_ps2_read_seen(c - 1)
        st["armed"] = st["armed"] or fclrn == 1         # (FCLRN is low from the reset until the first clock)
        if cmdq == 1:
            lib.bm_ps2_write_seen(c - 1)
        lib.bm_vid_time(c, self.vid_hz)
        when = ctypes.c_longlong()
        k = lib.bm_ps2_next(ctypes.byref(when))
        if k and when.value < c:
            self.stop("the PS/2 firmware's model is behind: %d due in clock %d, this is %d" % (k, when.value, c), 255)
        st["rdcmd"] = 1
        if st["ld"] == 0:
            st["ld"] = 1                                # LDDATA's rise
        elif st["md"] is not None:
            st["md"] = None                             # the byte held a clock after it: let go
        if k == 1 and when.value == c:
            st["rdcmd"] = 0
            s._poke.add(ref)
            s.settle()
            bits = [s.get(ref, p) for p in self.PS2_MD]
            if None in bits:
                self.stop("-RDCMD low and no command on MD0-7: %r" % (bits,), 255)
            lib.bm_ps2_cmdbyte(sum(b << i for i, b in enumerate(bits)))
        elif k == 2 and when.value == c + 1:
            x = lib.bm_ps2_head()
            st.update(md=x & 0xFF, src=x >> 8 & 1, ld=0)
        lib.bm_ps2_run()
        st["intreq"] = lib.bm_ps2_intreq()
        s._poke.add(ref)
        s.settle()
        full, busy = s.get(ref, "PB2") or 0, s.get(ref, "PB3") or 0
        if full != lib.bm_ps2_full() or busy != lib.bm_ps2_busy():
            self.stop("clock %d: the card's FULL, BUSY are %d, %d; the firmware's model has %d, %d"
                      % (c, full, busy, lib.bm_ps2_full(), lib.bm_ps2_busy()), 255)

    def _ata(self, port):
        """A port's cable: its drives as p32io.h models them, reached through
        the header's pins (a register: -CS0 / -CS1 and DA2-0; the data
        register 16 bits wide when the card's access is a halfword)."""
        A = card_disk.ATA
        DD = [str(A["DD%d" % i]) for i in range(16)]
        lib = self.lib
        def m(ref, edge):
            g = lambda name: self.sim.get(ref, str(A[name]))
            cs0, cs1 = g("-CS0") == 0, g("-CS1") == 0
            reg = lambda: (8 if cs1 else 0) | (g("DA0") or 0) | (g("DA1") or 0) << 1 | (g("DA2") or 0) << 2
            # (the data register is 16 bits for the CPU's halfword and every DMA access)
            wide = lambda: reg() == 0 and bool(self.sim.val.get("DSK.WIDE") or self.sim.val.get("DSK.EACC"))
            present = lib.bm_ata_present(port)
            if edge:
                if present and (cs0 or cs1):
                    n = 2 if wide() else 1
                    lib.bm_ata_write(port, reg(), n, self._byte(ref, DD[:8 * n]))
                return {}
            if present:
                pins = DD if (cs0 or cs1) and wide() else DD[:8]
                out = self._reader(ref, cs0 or cs1, g("-DIOR") == 0,
                                   lambda: lib.bm_ata_read(port, reg(), 2 if len(pins) == 16 else 1), pins)
                if len(pins) == 8:
                    out.update({p: None for p in DD[8:]})
            else:
                out = {p: None for p in DD}
            out[str(A["INTRQ"])] = 1 if lib.bm_ata_intrq(port) else None
            return out
        return m

    def irq(self, ipend):
        if not getattr(self, "iocard", False) or not hasattr(self, "other_irq"):
            return super().irq(ipend)
        v = self.lib.bm_ipend_other()
        if v != self.other_irq:
            self.other_irq = v
            self.sim._poke.add("OTHERIRQ")

    def _byte(self, ref, names):
        return sum((self.sim.get(ref, n) or 0) << i for i, n in enumerate(names))

    def _reader(self, ref, selected, reading, read, pins):
        """A read happens once, as the strobe starts; its byte is held on the
        pins until the strobe ends (a register read may have effects)."""
        st = self.sim.state.setdefault(ref, {"rd": False, "val": 0})
        if selected and reading:
            if not st["rd"]:
                st["rd"], st["val"] = True, read()
            return {p: st["val"] >> i & 1 for i, p in enumerate(pins)}
        st["rd"] = False
        return {p: None for p in pins}

    def _uart(self, n):
        D = ["D%d" % i for i in range(8)]
        def m(ref, edge):
            g = lambda p: self.sim.get(ref, p)
            reg = lambda: self._byte(ref, ["A0", "A1", "A2"])
            sel = g("-CS2") == 0
            if edge:
                if sel:
                    self.lib.bm_uart_write(n, reg(), self._byte(ref, D))
                return {}
            out = self._reader(ref, sel, g("-RD1") == 0, lambda: self.lib.bm_uart_read(n, reg()), D)
            out["INTRPT"] = 1 if self.lib.bm_uart_irq(n) else 0
            return out
        return m

    def _rtc(self, ref, edge):
        AD = ["AD%d" % i for i in range(8)]
        g = lambda p: self.sim.get(ref, p)
        st = self.sim.state.setdefault(ref + "#as", {"as": 0})
        if edge:
            if g("-CS") == 0:
                self.lib.bm_rtc_write(self._byte(ref, AD))
            return {}
        a = g("AS") or 0
        if a:
            st["ad"] = self._byte(ref, AD)              # (the address latch follows AD while AS is high ...)
        elif st["as"]:
            self.lib.bm_rtc_index(st["ad"])             # (... and holds it as AS falls)
        st["as"] = a
        out = self._reader(ref, g("-CS") == 0, g("-RD") == 0, self.lib.bm_rtc_read, AD)
        out["-IRQ"] = None                              # (no clock interrupts are modelled)
        return out

    def _usb(self, n):
        D = [str(1 + 2 * i) for i in range(8)]          # the module's header: D0-D7 on the odd pins
        def m(ref, edge):
            g = lambda p: self.sim.get(ref, p)
            sel = g("12") == 0
            if edge:
                if sel:
                    self.lib.bm_usb_write(n, g("10") or 0, self._byte(ref, D))
                return {}
            out = self._reader(ref, sel, g("14") == 0, lambda: self.lib.bm_usb_read(n, g("10") or 0), D)
            out["8"] = 0 if self.lib.bm_usb_int(n) else 1
            return out
        return m

    def _pico(self, ref, edge):
        """The network coprocessor's firmware, as the mailbox sees it: it takes
        each request byte from the request latch (-PRD, until the card says
        TXE) and puts each reply byte into the reply latch (PWR, until RXF),
        at the bus clock's edges; the protocol itself is p32io.h's."""
        lib, g = self.lib, (lambda p: self.sim.get(ref, p))
        st = self.sim.state.setdefault(ref, {"s": "idle", "prd": 1, "pwr": 0, "pd": None, "reset": 0})
        PD = ["GP%d" % i for i in range(8)]
        if edge:
            run = g("RUN")
            if run == 0:
                if not st["reset"]:
                    lib.bm_net_reset()
                st.update(s="idle", prd=1, pwr=0, pd=None, reset=1)
                return {}
            st["reset"] = 0
            if not lib.bm_net_ready():
                return {}
            s_ = st["s"]
            if s_ == "idle":
                if g("GP10") == 0:                      # TXE low: a request byte is waiting
                    st.update(s="take", prd=0)
                elif lib.bm_net_avail() and g("GP11") == 0:     # RXF low: the reply latch is empty
                    st.update(s="put", pd=None)
            elif s_ == "take":
                if st["pd"] is None:
                    st["pd"] = -1
                    lib.bm_net_put(self._byte(ref, PD))         # (PD driven by the request buffer now)
                elif g("GP10") == 1:                    # the card saw it: let go
                    st.update(s="idle", prd=1, pd=None)
            elif s_ == "put":
                if st["pd"] is None:
                    st["pd"] = lib.bm_net_get()          # the byte on PD first ...
                elif not st["pwr"]:
                    st["pwr"] = 1                       # ... then PWR clocks it into the reply latch
                elif g("GP11") == 1:                    # RXF: the card has it
                    st.update(s="idle", pwr=0, pd=None)
            return {}
        out = {"GP8": st["prd"], "GP9": st["pwr"], "GP12": 1 if (lib.bm_net_ready() and g("RUN") != 0) else 0,
               "GP13": 1 if lib.bm_net_attn() else 0}
        drive = st["s"] == "put" and st["pd"] not in (None, -1)
        out.update({p: (st["pd"] >> i & 1 if drive else None) for i, p in enumerate(PD)})
        return out

    def _bus(self, ref, edge):
        if edge:
            return {}
        g = lambda p: self.sim.get("BUS", p)
        here = sum((g("A%d" % i) or 0) << i for i in range(2, 32)) == self.bus_a
        reading = here and (g("-MRD") == 0 or g("-IACK") == 0)
        asked = reading or (here and g("-MWR") == 0)
        d = self.bus_d if reading else None
        out = {"D%d" % i: (None if d is None else d >> i & 1) for i in range(32)}
        out["-ACK"] = 0 if (self.bus_ack and asked) else None
        return out

    def v(self, n):
        local = "CPU." + n
        return self.sim.val.get(local if local in self.card.nets else n) or 0

    def tick(self):
        s = self.sim
        pre = self.phase()
        commit = pre == 7 and not self.v("STALL") and not self.v("HOLD") and not self.v("LOADING")
        running = commit and not self.v("RESET")
        if running and self.v("HALTMODE"):
            self.cycles += 1
            self.stop("HALT at %08X, r1=%08X (%d instructions, %d cycles)" % (
                self.pc() - 4, self.reg(1), self.icount, self.cycles), self.reg(1) & 0xFF)
        if running and (self.v("GOTRAP") or self.v("GOINTR")) and self.reg(19) == 0:
            self.stop("EXCEPTION: no handler (VBR = 0) at pc %08X" % (self.pc() - 4), 255)
        if (self.iocard or self.memcard) and pre == 7 and self.v("STALL") and not self.v("RESET"):
            self.cycles += 1                            # a wait state (-WAIT: STALL holds the microcycle; the memory
                                                        # card's boot ROM reads too, explore/5mhz milestone 5)
        elif pre == 7 and self.v("STALL") and not self.v("RESET") and (s.val.get("TW") or s.val.get("MMU.TW")):
            self.cycles += 1                            # D166's translation wait (counted by p32uemu too)
        if self.iocard and pre == 7 and not self.v("STALL") and self.v("HOLD") and self.v("WAITHOLD") \
                and not self.v("RESET"):
            self.cycles += 1                            # WAIT holds its microcycle (p32uemu -C)
            if self.timctl and not s.state.get(self.timctl, {}).get("EN"):
                self.stop("STOP: WAIT with no possible wake-up", 255)
        self.osc_ticks += 1
        tw = pre == 7 and (s.val.get("TW") or s.val.get("MMU.TW"))   # (D166's wait, in this microcycle)
        self.hook(pre)
        s._force(self.osc, 1)
        s.settle()
        s._force(self.osc, 0)
        s.settle()
        if commit and running:
            self.cycles += 1
        if self.videocard and pre == 7:
            self.ps2_clock()                            # (every bus clock, a wait state's too: the ATmega's own time)
        if commit:
            self.after_commit(running)
        elif pre == 7 and tw and not self.v("RESET"):
            self.arm_bus()                              # (the microcycle after D166's wait: its bus cycle starts now)
        if self.pending_trace and self.phase() == 3:
            self.pending_trace = False
            if self.trace:
                self.write_trace()
        if self.holds is not None:
            self.check_holds()

    # ---- the hold-time cures (D161), watched at every oscillator period
    HOLD_CLOCK = 8                                      # oscillator periods in a bus clock

    def check_holds(self):
        """The disk card's read latch: its outputs go on CD (RLOEN falls) a whole bus clock after its clock
        (DIORN rises), never at the same edge. The I/O card's clock: the register number on ID, and the
        write (-MWR low), held for a whole bus clock after AS falls. The timer's reload latch: its value on D,
        through the 540s onto LD, held for a whole bus clock after its clock RCLK rises (D163)."""
        h, t = self.holds, self.osc_ticks
        val = lambda n: self.sim.val.get(n)
        if self.diskcard:
            dior, rlo = val("DSK.DIORN"), val("DSK.RLOEN")
            if h["dior"] == 0 and dior == 1:
                h["dior_t"] = t
            if h["rlo"] == 1 and rlo == 0:
                gap = t - h.get("dior_t", -10 ** 9)
                h["reads"] += 1
                h["read_gap"] = min(h["read_gap"], gap)
                if gap < self.HOLD_CLOCK:
                    self.stop("HOLD: the disk card's read latch went on CD %d oscillator periods after its clock" % gap, 254)
            h["dior"], h["rlo"] = dior, rlo
        if self.iocard:
            a = val("IO.RTCAS")
            idb = tuple(val("IO.ID%d" % i) for i in range(8))
            mwr = val("-MWR")
            if h["as"] == 1 and a == 0:
                h["as_t"], h["as_id"] = t, idb
            if "as_t" in h:
                held = t - h["as_t"]
                if idb != h["as_id"] or mwr != 0:
                    h["writes"] += 1
                    h["as_gap"] = min(h["as_gap"], held)
                    if held < self.HOLD_CLOCK:
                        self.stop("HOLD: the clock's register number held %d oscillator periods after AS fell" % held, 254)
                    del h["as_t"]
            h["as"] = a
            # the timer's reload latch (D163): its value's source, the bus D through the 540s (D2LDN low), held a
            # whole bus clock after its clock RCLK rises. (Not the load bus LD itself: once the 540s let go, the
            # latch drives LD with what it took, so LD shows no change even where the hold was a race.)
            rclk = val("IO.RCLK")
            ld = (val("IO.D2LDN"),) + tuple(val("D%d" % i) for i in range(32))
            # (the source as it was just before the clock rose: a change in the same step is a hold of 0)
            if "rclk_t" in h and h["rclk"] == 0 and rclk == 1:
                self._reload_held(t)
            if h["rclk"] == 0 and rclk == 1:
                h["rclk_t"], h["rclk_ld"] = t, h["ld_prev"]
            if "rclk_t" in h and ld != h["rclk_ld"]:
                self._reload_held(t)
            h["rclk"], h["ld_prev"] = rclk, ld

    def _reload_held(self, t):
        h = self.holds
        held = t - h.pop("rclk_t")
        h["reloads"] += 1
        h["rclk_gap"] = min(h["rclk_gap"], held)
        if held < self.HOLD_CLOCK:
            self.stop("HOLD: the timer's reload value held %d oscillator periods after RCLK rose" % held, 254)

    def stop(self, msg, status):
        if self.holds is not None and status != 254:
            h = self.holds
            sys.stderr.write("holds: %d disk-port reads, the latch on CD %s periods after its clock at the least; "
                             "%d clock AS, the number held %s periods after AS fell at the least; "
                             "%d reload latch clocks, the value held %s periods after at the least\n"
                             % (h["reads"], h["read_gap"] if h["reads"] else "-", h["writes"],
                                h["as_gap"] if h["writes"] else "-", h["reloads"],
                                h["rclk_gap"] if h["reloads"] else "-"))
        super().stop(msg, status)

    def hook(self, phase):
        """Each oscillator period, before its edge (a harness's own work)."""

    def after_commit(self, running):
        s, lib = self.sim, self.lib
        self.out_of_reset(running)
        if running and not self.v("USEQ") and self.word("STEP", 4) == 0 and not self.v("FC2"):
            # an instruction starts (not the fetch FC2 aborts: the bus error decided a cycle late, milestone 2)
            if self.limit and self.icount >= self.limit:
                self.stop("STOP: instruction limit reached", 255)
            self.icount += 1
            self.pending_trace = True
            if not self.iocard:
                lib.bm_tick()
        if running and self.field("MODE") == UC.MODE["WAIT"] and not self.iocard:
            if lib.bm_wait((~self.word("IMN", 8)) & 0xFF):
                self.stop("STOP: WAIT with no possible wake-up", 255)
        if self.videocard:                              # the chip's IRQ, as this microcycle begins
            self.commits += 1
            lib.bm_vid_time(self.cycles, self.vid_hz)
            self.vid_irq = lib.bm_vid_chip_irq()
        if self.iocard:
            s._poke.update(self.devs)                   # (the devices' state may have moved: input, the network)
        self.irq(lib.bm_ipend())
        self.arm_bus()

    def arm_bus(self):
        """The bus cycle the MMU / data card runs in this microcycle, answered once. Also after the microcycle
        D166's translation wait held (TW, no strobes out): its bus cycle starts in the next one."""
        s, lib = self.sim, self.lib
        self.bus_d, self.bus_ack, self.bus_a = None, 0, None
        s._poke.add("BUS")
        s.settle()
        g = self.sim.val.get
        a = sum((g("A%d" % i) or 0) << i for i in range(2, 32))
        be = sum((g("BE%d" % i) or 0) << i for i in range(4))
        out = ctypes.c_uint32()
        self.bus_a = a
        if self.memcard and a < MEMTOP and (g("-MRD") == 0 or g("-MWR") == 0):
            pass                                        # (the memory card's: it answers itself)
        elif getattr(self, "io_role", None) and a >= IOWIN and (g("-MRD") == 0 or g("-MWR") == 0):
            pass                                        # (the I/O card's window: it answers itself)
        elif self.diskcard and DISKWIN <= a < IOWIN and (g("-MRD") == 0 or g("-MWR") == 0):
            pass                                        # (the disk card's window: it answers itself)
        elif self.videocard and VIDWIN <= a < DISKWIN and (g("-MRD") == 0 or g("-MWR") == 0):
            pass                                        # (the video card's window: it answers itself)
        elif self.iocard and g("-IACK") == 0:
            self.bus_ack = lib.bm_iack_other(a >> 2 & 7, ctypes.byref(out))
            self.bus_d = out.value if self.bus_ack else None
        elif g("-MRD") == 0:
            self.bus_ack = lib.bm_phys(0, a, be, 0, ctypes.byref(out))
            self.bus_d = out.value if self.bus_ack else None
        elif g("-MWR") == 0:
            data = sum((g("D%d" % i) or 0) << i for i in range(32))
            self.bus_ack = lib.bm_phys(1, a, be, data, ctypes.byref(out))
        elif g("-IACK") == 0:
            self.bus_ack = lib.bm_iack(a >> 2 & 7, ctypes.byref(out))
            self.bus_d = out.value if self.bus_ack else None
        s._poke.add("BUS")
        self.irq(lib.bm_ipend())
        s.settle()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-s", dest="trace")
    ap.add_argument("-l", dest="limit", type=int, default=0)
    ap.add_argument("--mem", action="store_true", help="the memory card at gate level too")
    ap.add_argument("--io", action="store_true", help="the I/O card at gate level too (its timer: compare with p32uemu -C)")
    ap.add_argument("--disk", action="store_true", help="the disk card at gate level too (two wait states: compare with p32uemu -C)")
    ap.add_argument("--video", action="store_true", help="the video card at gate level too (compare with p32uemu -C)")
    ap.add_argument("--fast", action="store_true", help="the CPU card's clock jumper fitted (D74): compare with p32uemu -C -F")
    ap.add_argument("--holds", action="store_true", help="watch the hold-time cures (D161, D163): the disk read latch, the clock's AS, the timer's reload latch")
    ap.add_argument("--opt", action="append", default=[], help="an emulator I/O option for the devices, e.g. --opt=-p --opt=0x5A")
    ap.add_argument("image")
    a = ap.parse_args()
    sim = SystemSim(a.image, a.trace, a.limit, a.mem, a.io, a.opt, a.disk, fast=a.fast, videocard=a.video)
    sim.holds = {"dior": None, "rlo": None, "as": None, "reads": 0, "read_gap": 10 ** 9, "writes": 0,
                 "as_gap": 10 ** 9, "rclk": None, "reloads": 0, "rclk_gap": 10 ** 9, "ld_prev": None} if a.holds else None
    sim.run()

if __name__ == "__main__":
    main()
