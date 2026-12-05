// P32W front panel tester: an Arduino Nano (5 V) drives the panel board through its 16-way ribbon (J4),
// in place of the interface card, to test the panel board on its own (D156; README.md beside this file).
//
// The frame is the interface card's (generators/p32panel.py, GAL PSCAN): SWITCH LOAD low loads the
// panel's 74HCT165s; 80 SCK edges shift the lamp bits out on LAMP DATA while the switch bits come back on
// SWITCH DATA; then LAMP LATCH copies the TPIC6B595s' shift registers to their drains.
//
// Wiring (Nano pin - ribbon pin): D13 SCK - 3, D9 LAMP LATCH - 5, D8 SWITCH LOAD - 7, D11 LAMP DATA - 9,
// D12 SWITCH DATA - 11; GND - 2; +5V - 1, 13, 15 (see README.md: the panel's 5 V).
//
// Commands on the serial monitor (115200 baud): e echo (the default), w walk, r rows, a all, o off,
// p print the levers.

#include <SPI.h>
#include "panel_names.h"

const uint8_t PIN_LATCH = 9;     // LAMP LATCH: the TPICs' RCK, on its rising edge
const uint8_t PIN_LOAD = 8;      // SWITCH LOAD: the 74HCT165s' SH/-LD, low loads
const uint8_t PIN_SWDATA = 12;   // MISO

uint8_t lamps[NLAMP / 8];        // bit i of the frame (sent i-th): lamps[i / 8] bit 7 - i % 8; 1 = lit
uint8_t sw[NLAMP / 8];           // what came back, the same way; a switch that is on reads 0
uint8_t last[NSWITCH / 8];
char mode = 'e';
uint8_t step = 0;
unsigned long tick = 0;

void frame() {
  digitalWrite(PIN_LOAD, LOW);   // the 165s take the levers
  delayMicroseconds(1);
  digitalWrite(PIN_LOAD, HIGH);
  SPI.beginTransaction(SPISettings(1000000, MSBFIRST, SPI_MODE0));
  for (uint8_t k = 0; k < NLAMP / 8; k++)
    sw[k] = SPI.transfer(lamps[k]);
  SPI.endTransaction();
  digitalWrite(PIN_LATCH, HIGH); // the TPICs' drains take the new lamps
  digitalWrite(PIN_LATCH, LOW);
}

bool bit(const uint8_t *a, uint8_t i) { return a[i / 8] & (0x80 >> (i % 8)); }
void setLamp(uint8_t i, bool on) { if (on) lamps[i / 8] |= 0x80 >> (i % 8); else lamps[i / 8] &= ~(0x80 >> (i % 8)); }
bool switchOn(uint8_t i) { return !bit(sw, i); }
int lampIndex(const char *name) {
  for (uint8_t i = 0; i < NLAMP; i++)
    if (LAMP_SENT[i] && !strcmp(LAMP_SENT[i], name)) return i;
  return -1;
}

void printLevers() {
  Serial.print(F("on:"));
  for (uint8_t i = 0; i < NSWITCH; i++)
    if (SWITCH_RECEIVED[i] && switchOn(i)) { Serial.print(' '); Serial.print(SWITCH_RECEIVED[i]); }
  Serial.println();
}

// echo: SR k lights DATA k; HALT, REG and PATHS their lamps; the momentary levers ADDRESS 0-6.
void echo() {
  memset(lamps, 0, sizeof lamps);
  uint8_t mom = 0;
  for (uint8_t i = 0; i < NSWITCH; i++) {
    const char *n = SWITCH_RECEIVED[i];
    if (!n || !switchOn(i)) continue;
    char want[10] = "";
    if (n[0] == 'S' && n[1] == 'R') { strcpy(want, "DATA"); strcat(want, n + 2); }
    else if (!strcmp(n, "HALT") || !strcmp(n, "REG")) strcpy(want, n);
    else if (!strcmp(n, "PATHS")) strcpy(want, "RUN");
    else if (strcmp(n, "PRES")) { strcpy(want, "ADDR"); itoa(mom++, want + 4, 10); }
    int j = want[0] ? lampIndex(want) : -1;
    if (j >= 0) setLamp(j, true);
  }
  bool changed = false;                       // print a line when a lever moves
  for (uint8_t k = 0; k < NSWITCH / 8; k++) if (sw[k] != last[k]) changed = true;
  if (changed) { memcpy(last, sw, sizeof last); printLevers(); }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_LATCH, OUTPUT); digitalWrite(PIN_LATCH, LOW);
  pinMode(PIN_LOAD, OUTPUT); digitalWrite(PIN_LOAD, HIGH);
  pinMode(PIN_SWDATA, INPUT_PULLUP);          // no panel: every switch reads off, as on the card
  SPI.begin();
  frame();
  int pres = -1;
  for (uint8_t i = 0; i < NSWITCH; i++) if (SWITCH_RECEIVED[i] && !strcmp(SWITCH_RECEIVED[i], "PRES")) pres = i;
  Serial.println(F("P32W panel tester: e echo, w walk, r rows, a all, o off, p print"));
  Serial.println(pres >= 0 && switchOn(pres) ? F("PRES: panel present") : F("PRES: NO PANEL (check the cable)"));
}

void loop() {
  if (Serial.available()) {
    char c = Serial.read();
    if (strchr("ewrao", c)) { mode = c; step = 0; memset(lamps, 0, sizeof lamps); Serial.print(F("mode ")); Serial.println(c); }
    if (c == 'a') Serial.println(F("all on: about 350 mA, use the bench 5 V"));
    if (c == 'p') printLevers();
  }
  bool slow = millis() - tick >= 250;
  if (slow) tick = millis();
  switch (mode) {
    case 'e': echo(); break;
    case 'w':                                   // one lamp at a time, in chain order, named on serial
      if (slow) {
        while (!LAMP_SENT[step]) step = (step + 1) % NLAMP;
        memset(lamps, 0, sizeof lamps); setLamp(step, true);
        Serial.println(LAMP_SENT[step]);
        step = (step + 1) % NLAMP;
      }
      break;
    case 'r':                                   // DATA, then ADDRESS, then the status lamps: a row lit at a time
      if (slow && (tick / 250) % 4 == 0) {
        const char *row[] = {"DATA", "ADDR", 0};
        memset(lamps, 0, sizeof lamps);
        for (uint8_t i = 0; i < NLAMP; i++) {
          const char *n = LAMP_SENT[i];
          if (!n) continue;
          bool isData = !strncmp(n, "DATA", 4), isAddr = !strncmp(n, "ADDR", 4);
          if ((step == 0 && isData) || (step == 1 && isAddr) || (step == 2 && !isData && !isAddr)) setLamp(i, true);
        }
        Serial.println(step == 2 ? "status" : row[step]);
        step = (step + 1) % 3;
      }
      break;
    case 'a':
      for (uint8_t i = 0; i < NLAMP; i++) if (LAMP_SENT[i]) setLamp(i, true);
      break;
    case 'o': memset(lamps, 0, sizeof lamps); break;
  }
  frame();
}
