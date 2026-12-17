#!/usr/bin/env python3
"""The timing analyses p32timing.py runs (D70): which cards, which
oscillator, its period, the phase generators' quiet inputs, clocks made
off the boards' logic, and the exceptions, each with its reason."""
from p32timing import Exc

# How long before a read cycle's last edge a slave's data must be on the backplane's D lines: what the machine
# needs at worst case (p32timing.read_setup() works it out, prints it in docs/timing.md and fails if it is more
# than this). A device that answers from a clock of its own is checked against it: the video card's chip, in
# generators/sim_video_timing.py.
READ_SETUP = 140.0

OSC_3MHZ = 1e3 / 24.0          # the CPU card's 24 MHz: a 3 MHz microcycle
OSC_4MHZ = 1e3 / 32.0          # its 32 MHz, with the clock jumper fitted (D74): 4 MHz
OSC_5MHZ = 1e3 / 40.0          # explore/5mhz: a 40 MHz oscillator, a 5 MHz microcycle

MACHINE_EXC = [
    # An acknowledge cycle writes no hardware control register: its one microword (p32ucode.py, D57) puts the
    # vector in CAUSE, in the register file, and p32ucode.check_word fails any IACK word whose RDST is CRHW. So
    # ASIDW_N and TLBHIW_N stay high in it, whatever its -ACK does to ABORT (explore/5mhz; Ken: "Yes, add the
    # tool rules on explore/5mhz first". Found by the track delays: on main, routed, -4.8 ns at 3 MHz worst case)
    Exc(None, "an acknowledge cycle writes no hardware control register (its microword writes CAUSE)",
        thru=["-IACK", "mmu/IACKSEL"], tofn=["ASID bits*", "TLBHI bits*"], pin=["-E"]),
    # the debug card's capture SRAMs are read back, and its trigger RAMs set
    # up, only while it captures nothing (D64)
    Exc(None, "the debug card's capture SRAMs are read back, and its trigger RAMs set up, only while stopped",
        thrufn=["*onto the local bus", "trigger RAM*write data*"]),
    # the opcode mux takes R only in the step after FETCH (a read): the
    # instruction arriving from memory (cpu-card-theory 5)
    Exc(None, "the opcode mux takes R only after a FETCH (a read cycle)", mode="write",
        thru=["LR[0-9]*"], thrufn=["opcode mux*"]),
    Exc(None, "the opcode mux takes R only after a FETCH (a read cycle)", mode="internal",
        thru=["LR[0-9]*"], thrufn=["opcode mux*"]),
    # the I/O card's byte devices take two clocks, -WAIT holding the first
    # (D72): their data, on the card's byte bus, and their strobes have both
    Exc(1, "the I/O card's byte devices: two clocks, -WAIT holding the first (D72)",
        thru=["io/ID[0-9]", "io/IORDN", "io/IOWRN", "io/REQCLK", "io/POCLK", "io/RTCAS",
              "io/REPOEN", "io/STATOEN", "io/PORDN", "io/PINRDN"],
        notclock=["io/RTCAS"]),     # (the clock's AS falls as the first clock ends, D161: the number on ID has one)
    Exc(1, "the I/O card's byte devices: two clocks, -WAIT holding the first (D72)",
        clock=["io/IOWRN", "io/REQCLK", "io/POCLK"]),     # (not the clock's AS: it falls as the first clock ends, D161)
    # explore/5mhz, milestone 5 (Ken: "The wait state"): a read of the memory card's boot ROM takes two clocks,
    # -WAIT holding the first (GAL MWE's W1, as D72): what comes through the flash has a clock more. (-WAIT
    # itself, from the ROM's select, is timed as it is: it must be low before the first clock ends.)
    Exc(1, "the memory card's boot ROM: two clocks, -WAIT holding the first (explore/5mhz, milestone 5)",
        thrufn=["boot ROM*"]),
    # the register file is written in phases 0-2, its address multiplexers then
    # selecting the write address (WPH high): the read address does not reach it
    Exc(None, "a register-file write uses the write address (WPH selects it in phases 0-2)",
        thru=["cpu/RA[0-9]*", "cpu/RB[0-9]*"], tofn=["register file*"]),
    # interrupt requests come when they come: IPEND samples them at a commit
    # (a synchronizer); a crossing, not a timed path
    Exc(None, "the -IRQ lines are asynchronous to the CPU (IPEND samples them)", thru=["-IRQ*"]),
    # the control store's SRAMs are written only while the loader counts (explore/5mhz, milestone 4): their
    # address is then the count, through the 74ACT157s' B inputs and the opcode mux's fourth (OPS = 3 in
    # reset), and their data the flash's; the sequencer's address sources reach them only to be read
    Exc(None, "the control store is written only from the loader's count and the flash (milestone 4)",
        clock=["*SWE"], tofn=["control store, microword bits*"],
        thru=["cpu/NCOND", "cpu/NSTEP[0-3]", "cpu/NUSEQ", "cpu/IR*", "LR*", "cpu/NISEQ*"]),
    # instructions are fetched from memory cards only: a device's read data never
    # reaches the instruction register or the opcode decode
    Exc(None, "instructions come only from memory: no fetch from a device card", mode="read",
        thru=["io/*", "disk/*", "video/*"], frm=["cpu/*", "mmu/*", "io/*", "disk/*", "video/*"],
        tofn=["pipeline register*", "IR bits*", "opcode*", "control store*"]),
    # The three below were hidden until every path was timed: a later path the list already relaxed, or excused,
    # hid each of them at the registers they reach (2026-12-08).
    # the video card's chip access is four clocks, -WAIT holding three (D104): U9 opens the data buffers in the
    # middle of clock 2 and the read data is taken at the end of clock 4. The chip's own times are
    # generators/sim_video_timing.py's.
    Exc(2, "the video card's chip access: four clocks, U9 opens the buffers in clock 2, the data taken at clock 4's "
        "end (D104)", frm=["video/U9"], mode="read"),
    # a disk port access is three clocks, -WAIT holding two (D66): the port's data buffers open only in the strobe
    # step (DOEN needs STRB, GAL DKSEQ's), and the data is taken at the end of clock 3: one clock after the strobe
    # step begins, two after the cycle does
    Exc(1, "a disk port access: three clocks (D66); its data taken a clock after DKSEQ's strobe step begins",
        frm=["disk/U8"], thru=["disk/P[0-9]_DD*", "disk/DOEN[0-9]"]),
    Exc(2, "a disk port access: three clocks (D66); its data taken at the end of clock 3",
        thru=["disk/P[0-9]_DD*", "disk/DOEN[0-9]"]),
    # a load's size and sign (SIZE0, SIZE1, SIGNED, from the opcode decode table) shape only a load or a store
    # (FAULTA's access_size: a fetch is a word), and a load's data never reaches the opcode mux or the IR, which
    # take R only after a FETCH. A GAL's model gives every input an arc to every output, so the tool cannot see it.
    Exc(None, "a load's size never shapes a fetch, and a load's data never reaches the opcode mux", mode="read",
        thru=["SIZE[01]", "SIGNED"], thrufn=["opcode mux*"]),
    Exc(None, "a load's size never shapes a fetch, and a load's data never reaches the IR", mode="read",
        thru=["SIZE[01]", "SIGNED"], tofn=["IR bits*"]),
    # a load's or a store's size and sign come from the IR through the opcode decode table; the IR is loaded by a
    # fetch, and no instruction loads or stores in the step after its fetch (checked below, from the microcode),
    # so the IR has settled a whole cycle before any access whose size it gives
    Exc(1, "a load's or store's size from the IR: no access in the step after the fetch that loads the IR",
        frmfn=["IR bits*"], thru=["SIZE[01]", "SIGNED"]),
    # in a read step R is the bus's data (p32ucode's static check) and goes only where the step names: the IR, the
    # register file, or (a swap's LOADW) the MAR; never the PC, the MDR or the control registers (checked below,
    # from the microcode). The PC's and the MAR's loads in a read step come from the PC and the MAR's own counter.
    Exc(None, "a read step's data goes only to the IR, the register file or (LOADW) the MAR", mode="read",
        thru=["LR[0-9]*"], tofn=["MDR bits*", "PC bits*", "shadow PC*", "TLBHI*", "TLBLO*", "ASID*", "STATUS*"]),
    # the disk card's vector (VHIT needs -IACK) is read only in an acknowledge step, which writes R to the register
    # file (CAUSE), not to the MAR: the MAR takes R only in a swap's LOADW
    Exc(None, "an acknowledge's vector goes to CAUSE in the register file, never to the MAR", mode="read",
        thru=["disk/VHIT"], tofn=["MAR bits*"]),
    # (D166, explore/5mhz) the TLB is written only in the cycle after TLBW (TLBWP: its -WE), and in that cycle GAL
    # XLAT selects TLBHI for the index and TLBHI8 for the half whatever its other inputs do: the index mux's other
    # sources and XLAT's other inputs never reach the TLB's address while it is written
    Exc(None, "a TLB write's index is TLBHI's alone (XLAT selects it while TLBWP, D166)", clock=["mmu/TLBWE_N"],
        thru=["MARPC", "RDST[0-9]", "BASE*", "mmu/SPC*", "mmu/MAR[0-9]*", "mmu/XMATCH", "mmu/TW", "mmu/MATCH",
              "mmu/ISFETCH", "mmu/ERHALF", "mmu/BUSK", "mmu/XL", "STALL", "mmu/STALL"]),
    # an acknowledge cycle's -ACK never makes a fault: FAULT2 ignores ACKN in it (no answer is vector FF), and no
    # bus cycle follows an acknowledge cycle directly (INTR's next step has none), so IACKSEL's fall after one
    # reaches no -ACK either
    Exc(None, "an acknowledge cycle's -ACK is no bus error (FAULT2 ignores ACKN in it)",
        thru=["mmu/IACKSEL", "-IACK"], tofn=["FAULT, its cause, STALL*"]),     # (FC2's D ignores it: milestone 2)
    # the ALU's result latches: clocked by the FPGA after an ALUGO commit, read
    # (RSRC = ALU) in a later microword, never the one that started it
    Exc(1, "the ALU's result: read in a later microcycle than ALUGO's (D21)", frmfn=["ALU result*"]),
]

def _no_access_after_fetch():
    """The microcode facts two exceptions above rest on: no instruction's first step after its fetch is a load,
    a store or a swap's access; and a read step's R goes only to the IR, the register file or the MAR."""
    import os, sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "microcode"))
    import p32ucode as M
    M.build()
    sized = {M.MEM[k] for k in ("LOAD", "STORE", "LOADW", "STOREW", "CHECKW")}
    hits = sorted({k for k, steps in M.U.items() if steps for word in steps[0] if M.field(word, "MEM") in sized})
    if hits:
        raise SystemExit("p32timing_config: an access in the step after a fetch (%s): the IR's size exception "
                         "no longer holds" % (hits,))
    # and the one the read step's exception rests on: a read step's R goes only to the IR, the register file or MAR
    reads = {M.MEM[k] for k in ("FETCH", "LOAD", "LOADW", "IACK")}
    allowed = {M.RDST[k] for k in ("IR", "REG", "MAR")}
    words = [M.FETCH] + [st for steps in M.U.values() for st in steps]
    odd = {M.field(wd, "RDST") for st in words for wd in st if M.field(wd, "MEM") in reads} - allowed
    if odd:
        raise SystemExit("p32timing_config: a read step loads R into %s: the read step's exception no longer holds"
                         % sorted(odd))
    # and the one the device figure's rule rests on (D159): the only read into the MAR is RET's stack read (LOADW),
    # and the stack is never on a device card, so the MAR's read paths are a memory card's alone (MEMORY_ONLY)
    into_mar = sorted({(k, M.field(wd, "MEM")) for k, steps in M.U.items() for st in steps for wd in st
                       if M.field(wd, "MEM") in reads and M.field(wd, "RDST") == M.RDST["MAR"]})
    if into_mar != [((0, M.OPC["RET"][0]), M.MEM["LOADW"])]:
        raise SystemExit("p32timing_config: a read into the MAR other than RET's stack read (%s): D159's device "
                         "figure no longer holds" % into_mar)
_no_access_after_fetch()

DISK_DMA_EXC = [
    # the I/O card's byte devices take two clocks, -WAIT holding the first (D72)
    MACHINE_EXC[3], MACHINE_EXC[4],
]

DEBUG_EXC = [
    # in its timing mode the sample latches are a logic analyser's: they take
    # every line at their own 12 MHz, whenever it changes (D73)
    Exc(None, "the timing mode samples the lines asynchronously, as a logic analyser does", tofn=["*sample latch*"]),
    # the host reads the capture SRAMs, and writes the trigger RAMs, over the
    # card's local bus only while nothing is captured (D64)
    Exc(None, "the capture SRAMs are read back, and the trigger RAMs set up, only while stopped",
        thrufn=["*onto the local bus", "trigger RAM*write data*"]),
    # it listens or drives, never both (D64)
    Exc(None, "the card listens or drives, never both", thrufn=["*drive register*"],
        tofn=["*sample latch*", "*trigger*", "the capture", "*capture SRAM*"]),
]

# The video card (revision 2, the HD63484 card: D103, D106, D107) is in the machine's runs for its bus side: the
# decode, -ACK and -WAIT, the cycle's GAL, the CS flip-flop on -CLK, its own registers onto D, the command latch.
# Its chip and its ATmega328P have clocks of their own: nothing is timed into or out of them here. What the chip
# asks of the card, at every phase of its clock, and the memory side and the dots (YACC1-D's video card V3, by
# that card's own check at eight corners) are generators/sim_video_timing.py's.
# the phase generators while the machine runs: CLKGEN, and (explore/5mhz, milestone 4) GAL LOADER idle -- no
# reset, the store loaded (DONE): LOADING low, the count's clear let go, -SWE high; LDCLK runs but the count
# cannot move (ENP = LOADING)
MACHINE_GEN = {"CLKGEN": {"STALL": 0, "HOLD": 0, "ALUGOK": 1, "LOADING": 0},
               "LOADER": {"RESBTN": 0, "PWROK": 1, "DONE": 1}}
MACHINE_KNOWN = {"cpu/RESBTN": [0] * 8, "PWROK": [1] * 8, "cpu/LDDONE": [1] * 8}   # (the same, edge by edge)
LOADING_KNOWN = {"cpu/RESBTN": [0] * 8, "PWROK": [1] * 8, "cpu/LDDONE": [0] * 8}
# ... and while it loads: the CPU card held in reset, BUSY and LOADING, CCLK not rising, the count stepping,
# the flash read and the SRAMs written each microcycle
LOADING_GEN = {"CLKGEN": {"STALL": 0, "HOLD": 0, "ALUGOK": 1, "LOADING": 1},
               "LOADER": {"RESBTN": 0, "PWROK": 1, "DONE": 0, "_init": {"BUSY": 1, "LDCLRN": 1, "LOADING": 1, "SWEN": 1}}}

RUNS = [
    dict(name="the machine at 3 MHz", cards=["cpu", "mmu", "mem", "io", "disk", "video", "debug"],
         root="cpu/OSC", period=OSC_3MHZ, phases=8,
         gen=MACHINE_GEN, known=MACHINE_KNOWN,
         # the FPGA clocks the result latches (CKLO / CKHI) at most 200 ns after ACLK (D21: a division, 18 of its clocks)
         virtual={"cpu/CKLO": ("cpu/ACLK", 200.0), "cpu/CKHI": ("cpu/ACLK", 200.0)},
         exceptions=MACHINE_EXC,
         modes=["read", "write", "internal"],
         # GAL PANEL (reset, run / step, halt): its registers change at a commit (the
         # edge that starts phase 0) or with a button, never mid-cycle while running
         launch_only={"cpu/U3": ([0], "GAL PANEL: the front panel's state changes at a commit, or with a button")}),
    # the clock jumper fitted (D74): 4 MHz is promised at typical delays only
    # (worst case is 3 MHz, above), so only the typical corner is timed
    dict(name="the machine at 4 MHz (the clock jumper)", cards=["cpu", "mmu", "mem", "io", "disk", "video", "debug"],
         root="cpu/OSC", period=OSC_4MHZ, phases=8, corners=["typ"],
         gen=MACHINE_GEN, known=MACHINE_KNOWN,
         virtual={"cpu/CKLO": ("cpu/ACLK", 200.0), "cpu/CKHI": ("cpu/ACLK", 200.0)},
         exceptions=MACHINE_EXC,
         modes=["read", "write", "internal"],
         launch_only={"cpu/U3": ([0], "GAL PANEL: the front panel's state changes at a commit, or with a button")}),
    # explore/5mhz: the machine at 5 MHz, both corners (milestone 0: what fails as it stands)
    dict(name="the machine at 5 MHz", cards=["cpu", "mmu", "mem", "io", "disk", "video", "debug"],
         root="cpu/OSC", period=OSC_5MHZ, phases=8,
         gen=MACHINE_GEN, known=MACHINE_KNOWN,
         virtual={"cpu/CKLO": ("cpu/ACLK", 200.0), "cpu/CKHI": ("cpu/ACLK", 200.0)},
         exceptions=MACHINE_EXC,
         modes=["read", "write", "internal"],
         launch_only={"cpu/U3": ([0], "GAL PANEL: the front panel's state changes at a commit, or with a button")}),
    # explore/5mhz, milestone 4: the control store's loader, the CPU card alone, at 5 MHz (worst case and typical):
    # the count into the flash and, through the 74ACT157s and the opcode mux, the SRAMs; the flash's data into
    # the SRAMs at -SWE; the count's carry chain; DONE into GAL LOADER
    dict(name="the control store's loader at 5 MHz", cards=["cpu"],
         root="cpu/OSC", period=OSC_5MHZ, phases=8, gen=LOADING_GEN, known=LOADING_KNOWN, exceptions=MACHINE_EXC,
         launch_only={"cpu/U3": ([0], "GAL PANEL: the front panel's state changes at a commit, or with a button")}),
    # the disk card's DMA engine as master (D75): its read and write cycles,
    # the slave cards answering (the CPU and the MMU / data card are held and
    # drive nothing); CLK the bus clock, the cards registering on its rise
    dict(name="the disk card's DMA cycles (3 MHz)", cards=["disk", "mem", "io", "video"], root="CLK",
         period=1e3 / 3.0, phases=1, master=("disk",), modes=["read", "write"], exceptions=DISK_DMA_EXC),
    dict(name="the debug card alone (12 MHz timing mode)", cards=["debug"], root="debug/OSC", period=OSC_3MHZ, phases=8,
         gen={"DBCLK": {"CLKRUN": 1, "STEPQ": 0, "CLKOE": 1}}, exceptions=DEBUG_EXC),
]

# ---------------------------------------------------------------- the hold check's own rules (p32timing --hold)
# Paths the hold check takes for a race that cannot happen: at the edge where the capture acts, the launch's
# register does not change. Used by the hold check only, never the setup check. (explore/5mhz; Ken: "Yes, add
# the tool rules on explore/5mhz first".)
HOLD_EXC = [
    # BADADDR loads at a fault (its -E is FAULT_N); every fault aborts (GAL EVENTS: FAULT -> ABORT), and ABORT_N
    # gates all that moves MAR: RDST (its load, cpu U191), MARINC and MARPC (U192). So MAR is held at that edge.
    Exc(None, "MAR is held at the edge where BADADDR loads (a fault aborts: no MAR load, count or MARPC)",
        frmfn=["MAR bits*", "MAR control*"], tofn=["BADADDR bits*"]),
    # A byte device's strobes (D72, D161): the clock's AS falls at the end of an access's first clock, -IOWR rises
    # in the middle of its second (BCLK falling with W1), half a clock or more before the bus moves on. The
    # tool takes these strobes, made by a GAL from BCLK, as acting at every edge of BCLK.
    Exc(None, "a byte device's strobes act within its access, at least half a clock before the bus moves (D72, D161)",
        tofn=["real-time clock*", "UART *"]),
]
