#!/usr/bin/env python3
"""p32fpanel_pcb.py -- the front panel board's KiCad board (D156; docs/front-panel-design.md section 7), placed
here; routed by Freerouting (generators/build_board.sh front-panel). Run under KiCad's Python. The netlist is
card_fpanel.py's.

The board is the panel's face (Ken, 2026-12-03): 447 x 120 mm, 2 layers (an exception to D77 for this board),
black mask, white legend, hung in the rack; it does not stand in the bus, so its legend reads upright as it
hangs, at KiCad's angle 0 (the "connector down" rule's exception for this board).

  * The face (F): the lamps and the levers. The 32 switch-register levers at a 9 mm pitch, 3 mm more between
    the groups of four (bit 31 at the left); 8 mm on, the ten function levers at 12 mm (HALT / RUN, MEM / REG,
    PATHS / BUS, LOAD ADDR, EXAM / DEP, CONT, STEP, START, BOOT, RESET). Over the register levers the DATA and
    ADDRESS lamps, each over its bit's lever; over the function levers the eleven status lamps (POWER, RUN,
    CONSOLE, HALT, KERNEL, USER, READ, WRITE, MEM, REG, ERROR) at 10.8 mm (MEM: Ken, 2026-12-04). Every lever is turned so that up joins its common
    to pin 1, the netlist's "up" (card_fpanel.TOGGLES, MOMENTARY).
  * The back (B): everything else, lying down in three rows between the lamps and the levers, where the face
    has no part:
    the TPIC6B595s and their resistor networks, the 74HCT165s and their pull-ups, the cable's receivers, the
    16-way header (vertical, at the back, D156) and the bulk capacitor, each part as near as it goes to the
    lamps or levers it serves; each chip's 100 nF beside it.
  * The legend (F.SilkS, angle 0): the board's name, revision and cottageworker.com; each lamp's name or bit;
    each lever's bit, or its two positions (up over it, down under it); the groups of four marked. The face
    carries no references: every part's reference and value is on the back's silkscreen beside it, where the
    parts are soldered and checked (the face is the panel; Ken to confirm).
  * The legend's reference blocks (Ken, 2026-12-04): the register numbers for EXAM at REG, under the status
    lamps; the PATHS display's fields, under ADDRESS 15-0; the STATUS bits and CAUSE codes, along the top;
    the procedures, along the bottom; DISPLAY under the PATHS / BUS lever.
  * Four M3 mounting holes, one at each corner, 4.5 mm in from both edges: 3.2 mm, not plated, no copper
    within 3 mm of the centre (a 6 mm screw head and 1 mm more; Ken, 2026-12-04: "M3 is fine").
  * GND poured on both layers after routing (kicad_tools finish fills it); VCC and GND tracks 0.6 mm.
GENERATORS ARE CANON: edit this file or card_fpanel.py, then rebuild.
"""
import os, sys, pcbnew
from pcbnew import VECTOR2I

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "microcode"))
import p32kicad_pcb as K                                  # noqa: E402  (the cards' geometry and helpers)
from p32net import DEV, FOOTPRINT                         # noqa: E402
import card_fpanel as F                                   # noqa: E402
import p32panel as PN                                     # noqa: E402

mm, P = K.mm, K.P
BW, BH = 447.0, 120.0
X0 = 9.5                    # the first register lever (bit 31)
SR_P, GRP = 9.0, 3.0        # the register levers' pitch, the extra between groups of four
FX0, F_P = 328.0, 12.0      # the first function lever, their pitch
ST_P = 10.8                 # the status lamps' pitch (eleven from FX0: the last at 436)
HOLE_IN, HOLE_KEEP = 4.5, 3.0   # the M3 holes: their centres from the edges; no copper within this radius
Y_LEVER = 90.0              # the levers' pivots
Y_DATA, Y_ADDR = 22.0, 36.0 # the lamp rows (the status lamps level with DATA)
Y_ROWS = (49.5, 61.5, 73.5) # the back's three rows of parts, lying down, between the lamps and the levers
ROWH = 10.5                 # (a row's height: a DIP lying down, its courtyard)
FUNCS = ["HALT", "REG", "PATHS", "LOAD", "EXAM", "CONT", "STEP", "START", "BOOT", "RESET"]
STATUS = ["POWER"] + PN.STATUS_LAMPS                       # left to right over the function levers

def sr_x(bit):
    i = 31 - bit
    return X0 + SR_P * i + GRP * (i // 4)

def fn_x(j):
    return FX0 + F_P * j

def st_x(j):
    return FX0 + ST_P * j

def holes(board):
    """The four M3 mounting holes, not plated, board-only (not parts: no schematic, no BOM), each in a copper
    keepout on both layers."""
    import math
    lib = os.path.join(K.FP, "MountingHole.pretty")
    for i, (x, y) in enumerate(((HOLE_IN, HOLE_IN), (BW - HOLE_IN, HOLE_IN), (BW - HOLE_IN, BH - HOLE_IN),
                                (HOLE_IN, BH - HOLE_IN)), 1):
        fp = pcbnew.FootprintLoad(lib, "MountingHole_3.2mm_M3")
        fp.SetReference("H%d" % i); fp.SetValue("M3")
        fp.SetBoardOnly(True); fp.SetExcludedFromBOM(True); fp.SetExcludedFromPosFiles(True)
        fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
        fp.SetPosition(P(x, y)); board.Add(fp)
        z = pcbnew.ZONE(board)
        ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu)
        z.SetLayerSet(ls); z.SetIsRuleArea(True)
        z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)   # (the hole itself is an NPTH pad)
        o = z.Outline(); o.NewOutline()
        for k in range(32):
            a = 2 * math.pi * k / 32
            o.Append(mm(x + HOLE_KEEP * math.cos(a)), mm(y + HOLE_KEEP * math.sin(a)))
        board.Add(z)

def build():
    card = F.build()[0]
    parts, nets = card.parts, card.nets
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)
    ds = board.GetDesignSettings()
    ds.m_NetSettings.GetDefaultNetclass().SetClearance(mm(0.2))
    pw = pcbnew.NETCLASS("POWER")                          # the lamps' current: 0.6 mm tracks
    pw.SetClearance(mm(0.2)); pw.SetTrackWidth(mm(0.6)); pw.SetViaDiameter(mm(1.0)); pw.SetViaDrill(mm(0.5))
    ds.m_NetSettings.SetNetclass("POWER", pw)
    for n in ("GND", "VCC"):
        ds.m_NetSettings.SetNetclassPatternAssignment(n, "POWER")
    netobj = {}
    for n in nets:
        ni = pcbnew.NETINFO_ITEM(board, n); board.Add(ni); netobj[n] = ni
    fps = {}
    def load(ref):
        dev, fn, val = parts[ref]
        lib, name = FOOTPRINT[DEV[dev]["pkg"]].split(":")
        fp = pcbnew.FootprintLoad(os.path.join(K.P32LIB if lib == "P32W" else K.FP, lib + ".pretty"), name)
        if fp is None:
            raise SystemExit("front panel: no footprint %s for %s" % (name, ref))
        fp.SetFPID(pcbnew.LIB_ID(lib, name)); fp.SetReference(ref); fp.SetValue(val)
        if fp.GetAttributes() & pcbnew.FP_SMD:
            raise SystemExit("front panel: %s is not through-hole" % ref)
        board.Add(fp); fps[ref] = fp
        return fp
    def centre(ref, x, y, rot=0, back=False):
        fp = fps.get(ref) or load(ref)
        if back and not fp.IsFlipped():
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        K.place_centered(fp, x, y, rot)
        return fp
    def size(ref, rot):
        fp = fps.get(ref) or load(ref)
        return K.size_after(fp, rot)

    # ---- the face: levers, lamps
    sw_of = {}                                             # lever name -> ref
    for r, (dev, fn, val) in parts.items():
        if dev in ("SW_TOGGLE", "SW_TOGGLE_MOM"):
            sw_of[fn.split()[1].rstrip(":")] = r
    for b in range(32):
        centre(sw_of["SR%d" % b], sr_x(b), Y_LEVER, 180)
    for j, name in enumerate(FUNCS):
        centre(sw_of[name], fn_x(j), Y_LEVER, 180)
    for r in sw_of.values():                               # up joins the common to pin 1
        pd = {p.GetNumber(): p.GetPosition().y for p in fps[r].Pads()}
        assert pd["1"] > pd["2"] > pd["3"], ("a lever's turn", r)
    led_of = {name: led for led, name in card.labels.items()}
    for b in range(32):
        K.round_led(centre(led_of["DATA%d" % b], sr_x(b), Y_DATA))
        K.round_led(centre(led_of["ADDR%d" % b], sr_x(b), Y_ADDR))
    for j, name in enumerate(STATUS):
        K.round_led(centre(led_of[name], st_x(j), Y_DATA))

    # ---- the back: each part at the mean x of what it serves on the face, packed along the band
    face = {r for r in fps}
    xs_of = {}
    for n, ps in nets.items():
        if n in ("GND", "VCC"):
            continue
        fx = [pcbnew.ToMM(p.GetPosition().x) for r, pin in ps if r in face
              for p in fps[r].Pads() if p.GetNumber() == DEV[parts[r][0]]["pins"][pin][0]]
        for r, pin in ps:
            if r not in face:
                xs_of.setdefault(r, []).extend(fx)
    capfor = {fn.split()[1]: r for r, (dev, fn, val) in parts.items() if fn.startswith("decoupling ")}
    back = [r for r in parts if r not in face and r not in capfor.values()]
    tx = {r: (sum(xs_of[r]) / len(xs_of[r]) if xs_of.get(r) else None) for r in back}
    nbr = {r: set() for r in back}                         # (back parts that share a signal net)
    for n, ps in nets.items():
        if n in ("GND", "VCC"):
            continue
        qs = {q for q, _ in ps if q in nbr}
        for q in qs:
            nbr[q] |= qs - {q}
    for _ in range(6):                                     # a part with nothing on the face: at the mean of its
        for r in back:                                     # placed neighbours on the back, round by round
            if tx[r] is None:
                got = [tx[q] for q in nbr[r] if tx[q] is not None]
                if got:
                    tx[r] = sum(got) / len(got)
    J = next(r for r in back if parts[r][0] == "IDC16")
    tx[J] = tx[J] if tx[J] is not None else BW - 60.0
    for r in back:
        if tx[r] is None:
            tx[r] = tx[J]
    GAP, CAPW = 2.0, 4.0
    items = []
    for r in back:                                         # every part lying down (its long side along the row)
        rot = 90 if DEV[parts[r][0]]["pkg"].startswith(("DIP", "SIP")) else 0
        w, h = size(r, rot)
        if h > w:
            rot = (rot + 90) % 180; w, h = size(r, rot)
        if h > ROWH:
            raise SystemExit("front panel: %s is %.1f mm tall, more than a row" % (r, h))
        items.append((tx[r], r, rot, w + (CAPW if r in capfor else 0.0), w))
    items.sort()
    ends = [3.0] * len(Y_ROWS)                             # where each row's parts end so far
    placed = []
    for t, r, rot, cw, w in items:                         # each part into the row where it lands nearest its target
        k = min(range(len(Y_ROWS)), key=lambda k: (abs(max(ends[k], t - cw / 2) + cw / 2 - t), k))
        x0 = max(ends[k], t - cw / 2)
        placed.append((k, r, x0, rot, cw, w)); ends[k] = x0 + cw + GAP
    for k in range(len(Y_ROWS)):                           # a row past the right edge slides back, as little as it may
        row = [p for p in placed if p[0] == k]
        lim, back_ = BW - 3.0, []
        for kk, r, x0, rot, cw, w in reversed(row):
            x0 = min(x0, lim - cw); back_.append((kk, r, x0, rot, cw, w)); lim = x0 - GAP
        if back_ and back_[-1][2] < 3.0:
            raise SystemExit("front panel: the back's row %d is full (%.0f mm over)" % (k, 3.0 - back_[-1][2]))
        placed = [p for p in placed if p[0] != k] + back_
    for k, r, x0, rot, cw, w in placed:
        centre(r, x0 + w / 2, Y_ROWS[k], rot, back=True)
        if r in capfor:
            centre(capfor[r], x0 + w + CAPW / 2, Y_ROWS[k], 90, back=True)

    # ---- pads to nets; the unused pins as KiCad's schematic names them
    for n, ps in nets.items():
        for r, pin in ps:
            num = DEV[parts[r][0]]["pins"][pin][0]
            for pd in fps[r].Pads():
                if pd.GetNumber() == num:
                    pd.SetNet(netobj[n])
    for r, pin in card.nc:
        num = DEV[parts[r][0]]["pins"][pin][0]
        kname = ("~{%s}" % pin[1:] if pin.startswith("-") else pin).replace(" ", "_")   # (KiCad: a space in a pin name is _)
        ni = pcbnew.NETINFO_ITEM(board, "unconnected-(%s-Pad%s)" % (r, num) if kname == num
                                 else "unconnected-(%s-%s-Pad%s)" % (r, kname, num))
        board.Add(ni)
        for pd in fps[r].Pads():
            if pd.GetNumber() == num:
                pd.SetNet(ni)
    unplaced = [r for r in parts if r not in fps]
    if unplaced:
        raise SystemExit("front panel: not placed: %s" % ", ".join(unplaced))

    # ---- outline; GND on both layers (filled after routing)
    for xa, ya, xb, yb in ((0, 0, BW, 0), (BW, 0, BW, BH), (BW, BH, 0, BH), (0, BH, 0, 0)):
        e = pcbnew.PCB_SHAPE(board); e.SetShape(pcbnew.SHAPE_T_SEGMENT)
        e.SetStart(P(xa, ya)); e.SetEnd(P(xb, yb)); e.SetLayer(pcbnew.Edge_Cuts); e.SetWidth(mm(0.15)); board.Add(e)
    holes(board)
    label(board, card, fps, led_of, sw_of)
    outdir = os.environ.get("P32_PCB_OUT") or os.path.join(ROOT, "hardware", F.NAME, "kicad")
    os.makedirs(outdir, exist_ok=True)
    out = os.path.join(outdir, F.NAME + ".kicad_pcb")
    pcbnew.SaveBoard(out, board)
    stackup(out)
    return out, card

STACKUP = """    (stackup
      (layer "F.SilkS" (type "Top Silk Screen") (color "White"))
      (layer "F.Paste" (type "Top Solder Paste"))
      (layer "F.Mask" (type "Top Solder Mask") (color "Black") (thickness 0.01))
      (layer "F.Cu" (type "copper") (thickness 0.035))
      (layer "dielectric 1" (type "core") (thickness 1.51) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
      (layer "B.Cu" (type "copper") (thickness 0.035))
      (layer "B.Mask" (type "Bottom Solder Mask") (color "Black") (thickness 0.01))
      (layer "B.Paste" (type "Bottom Solder Paste"))
      (layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))
      (copper_finish "HAL lead-free")
      (dielectric_constraints no)
    )
"""

def stackup(path):
    """black mask, white legend (Ken, 2026-12-03), written into the board's setup: KiCad's Python cannot reach
    the stackup. KiCad keeps it from then on (routing, finishing); the fab reads the colour from the order."""
    t = open(path).read()
    if "(stackup" not in t:
        t = t.replace("(setup\n", "(setup\n" + STACKUP, 1)
        open(path, "w").write(t)

def pour(board):
    """GND on both layers, for after routing (kicad_tools finish fills the zones)"""
    gnd = board.FindNet("GND")
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNet(gnd)
        z.SetIsFilled(True); K.thermals(z)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetLocalClearance(mm(0.3)); z.SetMinThickness(mm(0.25))
        o = z.Outline(); o.NewOutline()
        for x, y in ((1, 1), (BW - 1, 1), (BW - 1, BH - 1), (1, BH - 1)):
            o.Append(mm(x), mm(y))
        board.Add(z)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())

def label(board, card, fps, led_of, sw_of):
    C_, L_, R_ = pcbnew.GR_TEXT_H_ALIGN_CENTER, pcbnew.GR_TEXT_H_ALIGN_LEFT, pcbnew.GR_TEXT_H_ALIGN_RIGHT
    for d in [d for d in board.GetDrawings() if d.Type() == pcbnew.PCB_TEXT_T]:
        board.Remove(d)
    def text(s, x, y, size=1.5, just=C_, layer=pcbnew.F_SilkS, thick=None):
        t = pcbnew.PCB_TEXT(board); t.SetText(s); t.SetLayer(layer)
        t.SetTextSize(VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(thick or size * 0.15))
        t.SetHorizJustify(just); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        t.SetPosition(P(x, y))
        if layer == pcbnew.B_SilkS:
            t.SetMirrored(True)
        board.Add(t)
        return t
    def line(xa, ya, xb, yb, w=0.25):
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(P(xa, ya)); s.SetEnd(P(xb, yb)); s.SetLayer(pcbnew.F_SilkS); s.SetWidth(mm(w)); board.Add(s)
    # the face: the name line, the rows, the groups, the levers
    text("P32W FRONT PANEL   REV %s   cottageworker.com" % getattr(card, "rev", "1"), 10.0, 7.0, 2.0, L_)
    text("DATA", sr_x(31) - 3.0, Y_DATA - 5.0, 1.6, L_)
    text("ADDRESS", sr_x(31) - 3.0, Y_ADDR - 5.0, 1.6, L_)
    text("SWITCH REGISTER", (sr_x(31) + sr_x(0)) / 2, 109.0, 1.8)
    for g in range(8):                                    # the groups of four: a bar under each, its hex digit's bits
        xa, xb = sr_x(31 - 4 * g) - 3.5, sr_x(28 - 4 * g) + 3.5
        for y in (Y_DATA + 4.0, Y_ADDR + 4.0, 104.0):
            line(xa, y, xb, y)
    for b in range(32):
        text("%d" % b, sr_x(b), 100.5, 1.4)
    for j, name in enumerate(STATUS):
        text(name, st_x(j), Y_DATA - 5.0, 1.3)
    ups = {n: ud for n, ud in F.TOGGLES}
    ups.update({n: ud for n, other, ud in F.MOMENTARY})
    for j, name in enumerate(FUNCS):
        up, down = ups[name]
        if up == "LOAD ADDR":
            text("LOAD", fn_x(j), Y_LEVER - 11.4, 1.3); text("ADDR", fn_x(j), Y_LEVER - 9.4, 1.3)
        else:
            text(up, fn_x(j), Y_LEVER - 9.4, 1.3)
        if down:
            text(down, fn_x(j), Y_LEVER + 10.5, 1.3)
    text("DISPLAY", fn_x(FUNCS.index("PATHS")), Y_LEVER + 12.7, 1.1)     # (under BUS: what the lever selects)
    # the register numbers, for EXAM / DEP at REG (front-panel-design.md section 4), under the status lamps
    text("REGISTERS AT REG", st_x(0) - 1.5, 28.0, 1.1, L_)
    for col, lines in enumerate((["0-15  R0-R15", "  (R15: USP or SSP)", "16  PC", "17  STATUS"],
                                 ["18  EPC", "19  CAUSE", "20  BADADDR", "21  VBR"],
                                 ["22  USP", "23  SSP"])):
        for k, ln in enumerate(lines):
            text(ln, st_x(0) - 1.5 + 39.0 * col, 30.6 + 2.2 * k, 1.0, L_)
    # the PATHS display's fields on ADDRESS 15-0 (card_panel.PATH_FIELDS), under those lamps
    yf = Y_ADDR + 6.3
    fields, b0 = [], 0
    for name, n in (("RSRC", 4), ("RDST", 3), ("MEM", 3), ("SIZE", 2), ("PCINC", 1), ("MARPC", 1), ("MARINC", 1),
                    ("LOCK", 1)):
        fields.append((name, b0, b0 + n - 1)); b0 += n
    assert b0 == 16
    for name, lo, hi in fields:
        text(name, (sr_x(lo) + sr_x(hi)) / 2, yf, 0.9)
    text("AT DISPLAY PATHS: DATA = R; ADDRESS 15-0 =", sr_x(15) - 5.0, yf, 0.9, R_)
    # the STATUS bits and CAUSE codes, for EXAM of registers 17 and 19 (isa-system.md), along the top
    text("STATUS (17):  BIT 0 S SUPERVISOR,  1 IE INTERRUPTS ON,  2 PS PREVIOUS S,  3 PIE PREVIOUS IE", 100.0, 3.6, 1.2, L_)
    text("CAUSE (19):  1 ILLEGAL  2 PRIVILEGE  3 MISALIGNED  4 BUSERROR  5 SYSCALL  6 BREAK  8 TLB MISS FETCH  "
         "9 TLB MISS LOAD  10 TLB MISS STORE  11 PROTECT;  BIT 31 INTERRUPT, 15-8 ITS VECTOR", 100.0, 7.0, 1.2, L_)
    # the procedures, along the bottom
    for col, lines in enumerate((
            ["EXAMINE: SET SR TO THE ADDRESS, LOAD ADDR, EXAM; EXAM AGAIN: THE NEXT (+4 AT MEM, +1 AT REG)",
             "DEPOSIT: SET SR TO THE DATA, DEP; DEP AGAIN: STEPS TO THE NEXT, THEN WRITES",
             "START: SET SR TO THE ADDRESS, LOAD ADDR, HALT DOWN, START"],
            ["STEP: HALT UP, STEP (OR CONT): ONE INSTRUCTION.   CONTINUE: HALT DOWN, CONT",
             "REGISTERS (MEM / REG AT REG) AND RESET: ONLY AT HALT",
             "MEMORY: EXAM AND DEP ALSO WHILE RUNNING"])):
        for k, ln in enumerate(lines):
            text(ln, 12.0 + 215.0 * col, 112.2 + 2.6 * k, 1.2, L_)
    # the back: every part's reference and value, beside it (mirrored: read from the back)
    for r, fp in fps.items():
        dev = card.parts[r][0]
        crt = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd).BBox()
        x = pcbnew.ToMM(crt.GetCenter().x)
        val = K.short_value(dev, fp.GetValue())
        if dev == "LED":
            val = fp.GetValue().split()[-1]                # its colour
        elif dev in ("SW_TOGGLE", "SW_TOGGLE_MOM"):
            val = "ON-ON" if dev == "SW_TOGGLE" else "MOM"
        fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
        if fp.IsFlipped():                                 # one line over it, in the 2 mm between the back's rows
            yr = min(Y_ROWS, key=lambda y: abs(y - pcbnew.ToMM(crt.GetCenter().y)))   # (its row: all at one height)
            text("%s %s" % (r, val), x, yr - ROWH / 2 - 0.4, 0.8, layer=pcbnew.B_SilkS)
        elif dev == "LED":                                 # under the lamp, on the back
            y = pcbnew.ToMM(crt.GetBottom()) + 1.0
            text(r, x, y, 0.8, layer=pcbnew.B_SilkS); text(val, x, y + 1.2, 0.8, layer=pcbnew.B_SilkS)
        else:                                              # a lever: over its body, on the back
            y = pcbnew.ToMM(crt.GetTop()) - 1.0
            text(val, x, y, 0.8, layer=pcbnew.B_SilkS); text(r, x, y - 1.2, 0.8, layer=pcbnew.B_SilkS)

if __name__ == "__main__":
    if sys.argv[1:2] == ["--pour"]:                       # (build_board.sh, after the routing is imported)
        b = pcbnew.LoadBoard(sys.argv[2])
        if not any(z.GetNetname() == "GND" and not z.GetIsRuleArea() for z in b.Zones()):
            pour(b)
        pcbnew.SaveBoard(sys.argv[2], b)
        print("poured GND on both layers:", sys.argv[2])
        # a GND pad whose spokes the routed tracks block ("starved_thermal", a
        # DRC error) joins the pour solid; the rest keep their spokes (D90)
        import json, re, subprocess, tempfile
        cli = os.path.join(os.path.dirname(sys.executable).split("/Frameworks/")[0], "MacOS", "kicad-cli")
        for _ in range(3):
            rpt = tempfile.mktemp(suffix=".json")
            subprocess.run([cli, "pcb", "drc", "--refill-zones", "--save-board", "--format", "json",
                            "-o", rpt, sys.argv[2]], capture_output=True)
            v = json.load(open(rpt)); os.remove(rpt)
            starved = set()
            for e in v.get("violations", []):
                if e.get("type") != "starved_thermal": continue
                for it in e.get("items", []):
                    m = re.search(r"pad (\S+) \[GND\] of (\S+)", it.get("description", ""))
                    if m: starved.add((m.group(2), m.group(1)))
            if not starved: break
            b = pcbnew.LoadBoard(sys.argv[2])
            for f in b.GetFootprints():
                for pd in f.Pads():
                    if (f.GetReference(), pd.GetNumber()) in starved:
                        pd.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
            pcbnew.ZONE_FILLER(b).Fill(b.Zones())
            pcbnew.SaveBoard(sys.argv[2], b)
            print("GND pads joined solid (their spokes blocked by tracks):", ", ".join("%s-%s" % p for p in sorted(starved)))
        sys.stdout.flush(); os._exit(0)
    out, card = build()
    print("wrote %s (%.0f x %.0f mm, 2 layers, %d parts)" % (out, BW, BH, len(card.parts)))
    sys.stdout.flush(); os._exit(0)
