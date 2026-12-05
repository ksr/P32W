"""The front panel's two shift chains (D156; docs/front-panel-design.md sections 6, 7): which lamp and which
switch each bit is, as the interface card (card_panel.py) and the panel board (card_fpanel.py) wire them. Both
netlists take their chain positions from here, so they cannot disagree about the order.

The cable carries one frame at a time (GAL PSCAN on the interface card): the card's 74HCT165s and the
panel's 74HCT165s load in the frame's first microsecond (SWITCH LOAD low), then 80 SCK edges shift both
chains at once, then LAMP LATCH copies the panel's TPIC6B595s' shift registers to their drains.

  * The lamps: 80 bits, the card's ten 74HCT165s (chip 9's QH onto LAMP DATA) into the panel's ten
    TPIC6B595s (LAMP DATA into TPIC 0's SER IN). The bit sent i-th (0 first) ends in panel stage 79 - i.
  * The switches: 48 bits, the panel's six 74HCT165s (chip 5's QH onto SWITCH DATA) into the card's six
    74HCT595s (SWITCH DATA, inverted by a 74HCT14, into 595 0's SER). The bit sent i-th ends in card stage
    47 - i, where SWITCH LATCH (the 595s' RCLK) copies the 48 bits after the 48th edge.

A switch that is on pulls its 74HCT165 input to ground, and the card's receiver inverts, so on is 1 in the
card's registers; a missing or unplugged cable reads as every switch off (the card pulls SWITCH DATA up).
PRES is wired to ground on the panel: 1 only with a panel on the cable.
"""

HGFE = "HGFEDCBA"           # a 74HCT165's inputs in the order its QH sends them
STAGES = "ABCDEFGH"         # a 74HCT595's outputs, first stage first

# ---- the lamps: panel index p = TPIC (p // 8), drain (p % 8)
STATUS_LAMPS = ["RUN", "CONSOLE", "HALT", "KERNEL", "USER", "READ", "WRITE", "MEM", "REG", "ERROR"]   # (MEM: Ken, 2026-12-04)
PANEL_LAMPS = (["DATA%d" % k for k in range(32)] + ["ADDR%d" % k for k in range(32)] + STATUS_LAMPS +
               [None] * 6)                                        # (six drains spare; POWER is lit from +5 V)
NLAMP = len(PANEL_LAMPS)                                          # 80: ten 74HCT165s, ten TPIC6B595s
assert NLAMP == 80

def lamp_card(chip, letter):
    """The lamp at the card's 74HCT165 `chip` (0-9), input `letter`: a PANEL_LAMPS name or None."""
    i = (9 - chip) * 8 + HGFE.index(letter)
    return PANEL_LAMPS[NLAMP - 1 - i]

def lamp_panel(tpic, drain):
    return PANEL_LAMPS[tpic * 8 + drain]

# ---- the switches: card index s = 595 (s // 8), stage (s % 8)
LEVERS = ["HALT", "REG", "PATHS", "PRES", "RESET", None, None, None]          # 595 4 (always enabled)
BUTTONS = ["LOAD", "EXAM", "DEP", "CONT", "STEP", "START", "BOOT", None]      # 595 5 (always enabled)
CARD_SWITCHES = ["SR%d" % k for k in range(32)] + LEVERS + BUTTONS
NSWITCH = len(CARD_SWITCHES)                                      # 48: six 74HCT165s, six 74HCT595s
assert NSWITCH == 48

def switch_panel(chip, letter):
    """The switch at the panel's 74HCT165 `chip` (0-5), input `letter`: a CARD_SWITCHES name or None."""
    i = (5 - chip) * 8 + HGFE.index(letter)
    return CARD_SWITCHES[NSWITCH - 1 - i]

def switch_card(n595, stage):
    return CARD_SWITCHES[n595 * 8 + STAGES.index(stage)]

# ---- the frame (GAL PSCAN): SCK periods of 1 us (the card's 4 MHz oscillator / 4)
F_LOAD = 0                  # SWITCH LOAD low: both 74HCT165 chains load
F_SHIFT = range(1, 81)      # an SCK pulse in each: 80 shifts
F_SWLATCH = 49              # after the 48th shift: SWITCH LATCH (on a debounce frame only)
F_LAMPLATCH = 81            # after the 80th: LAMP LATCH
F_LAST = 81                 # 82 periods a frame: about 12,200 frames a second

# ---- the cable: a 16-way IDC ribbon, 0.1 inch (front-panel-design.md section 7)
CABLE = {1: "+5V", 2: "GND", 3: "SCK", 4: "GND", 5: "LAMP LATCH", 6: "GND", 7: "SWITCH LOAD", 8: "GND",
         9: "LAMP DATA", 10: "GND", 11: "SWITCH DATA", 12: "GND", 13: "+5V", 14: "SPARE", 15: "+5V", 16: "SPARE"}
