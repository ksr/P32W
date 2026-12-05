# The front panel tester

An Arduino Nano on stripboard that drives the P32W front panel board through its 16-way ribbon (J4), in
place of the interface card, so the panel board can be tested on its own (D156, Ken 2026-12-04: "the
tester on stripboard"). It is a bench tool, not part of the machine: no PCB, nothing on the bus.

It runs the interface card's frame (`generators/p32panel.py`, GAL PSCAN): SWITCH LOAD low loads the
panel's 74HCT165s, 80 SCK edges shift the lamp bits out while the lever bits come back, and LAMP LATCH
shows the new lamps. The chains' order comes from `p32panel.py`, as the boards' netlists do:
`gen_names.py` writes `panel_names.h`, so the tester cannot disagree with the boards.

## Parts

- an Arduino Nano (ATmega328P, 5 V)
- a 2 x 8 box header, 0.1 inch (the ribbon from the panel plugs in), or a 16-way IDC plug on the ribbon
- stripboard, about 70 x 40 mm, with the tracks cut between the header's two rows
- a 2-pin screw terminal for the bench 5 V (all lamps on draw about 350 mA)

## Wiring

| Nano | Ribbon pin | Signal |
|---|---|---|
| D13 (SCK) | 3 | SCK |
| D9 | 5 | LAMP LATCH |
| D8 | 7 | SWITCH LOAD |
| D11 (MOSI) | 9 | LAMP DATA |
| D12 (MISO) | 11 | SWITCH DATA |
| GND | 2, 4, 6, 8, 10, 12 | GND |
| (the bench 5 V) | 1, 13, 15 | +5V |

Pins 14 and 16 are spare: leave them open.

**The panel's 5 V.** Take it from a bench supply on the screw terminal, with its ground joined to the
Nano's. The Nano on USB alone can run the walk and the echo (a few lamps at once), but not `a` (all on).
Do not join the bench 5 V to the Nano's 5V pin while USB is plugged in.

## Use

Build and upload `panel-tester.ino` with the Arduino IDE (board: Arduino Nano). Open the serial monitor
at 115200 baud. At start it says whether PRES is seen (the panel wires PRES to ground): NO PANEL means
the cable, its orientation or the panel's 74HCT165 chain.

| Key | Mode |
|---|---|
| `e` | echo (the default): SR *k* lights DATA *k*; HALT and REG their lamps; PATHS lights RUN; each momentary lever an ADDRESS lamp. A line is printed when a lever moves |
| `w` | walk: one lamp at a time, in chain order, its name printed. A dark lamp, or a lamp lit out of turn, is a fault at that place |
| `r` | rows: DATA, then ADDRESS, then the status lamps, a row at a time |
| `a` | all lamps on (bench 5 V only) |
| `o` | all off |
| `p` | print the levers that are on |

## Tests

`make test` (in `emulator/`) runs `gen_names.py --check` and `test/test_tester.cpp`: the sketch, compiled
for the Mac against a stand-in for the Arduino core, drives a model of the panel's ten TPIC6B595s and six
74HCT165s wired as `p32panel.py`'s `lamp_panel` and `switch_panel` say, and must light and read what it
names.
