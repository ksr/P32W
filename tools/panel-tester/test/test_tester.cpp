// Runs panel-tester.ino against a model of the panel board: ten TPIC6B595s and six 74HCT165s wired as
// panel_model.h (from p32panel.py's lamp_panel and switch_panel, the boards' own wiring) says.
#include <string>
#include <set>
#include "Arduino.h"
#include "SPI.h"
#include "panel_model.h"
SerialT Serial; SPIT SPI;
static unsigned long now = 0;
static uint8_t tpic[80], drains[80];          // a stage's bit; what the drains show (1 = lamp lit)
static uint8_t chain[48];                     // the 165s' bits, in the order they leave on SWITCH DATA
static std::set<std::string> on;              // the levers that are on (PRES always, on the panel)
static bool present = true;
static int shifted = 0;
void pinMode(uint8_t, uint8_t) {}
void delayMicroseconds(unsigned) {}
unsigned long millis() { return now; }
void digitalWrite(uint8_t pin, uint8_t v) {
  if (pin == 8 && v == LOW) {                 // SWITCH LOAD: each 165 takes its inputs (on = low)
    for (int c = 0; c < 6; c++) for (int k = 0; k < 8; k++) {
      const char *n = PANEL_SWITCH[c][k];     // chip c, input "HGFEDCBA"[k] (H leaves first)
      int i = (5 - c) * 8 + k;
      chain[i] = !present ? 1 : (n && (on.count(n) || !strcmp(n, "PRES"))) ? 0 : 1;   // PRES: wired to ground
    }
    shifted = 0;
  }
  if (pin == 9 && v == HIGH) memcpy(drains, tpic, sizeof drains);   // LAMP LATCH
}
uint8_t SPIT::transfer(uint8_t out) {
  uint8_t in = 0;
  for (int b = 7; b >= 0; b--) {
    in = (in << 1) | (shifted < 48 ? chain[shifted] : 1);           // QH, then the SCK edge
    for (int s = 79; s > 0; s--) tpic[s] = tpic[s - 1];
    tpic[0] = (out >> b) & 1;
    shifted++;
  }
  return in;
}
#include "../panel-tester.ino"

static std::set<std::string> lit() {
  std::set<std::string> r;
  for (int p = 0; p < 80; p++) if (drains[p] && PANEL_STAGE[p]) r.insert(PANEL_STAGE[p]);
  return r;
}
static int fails = 0;
static void want(bool ok, const std::string &what) { if (!ok) { printf("FAIL  panel tester: %s\n", what.c_str()); fails++; } }

int main() {
  setup();
  want(Serial.out.find("panel present") != std::string::npos, "PRES not seen");
  // echo: every SR lever lights its DATA lamp, and only that
  for (int k = 0; k < 32; k++) {
    on = {"SR" + std::to_string(k)}; loop(); loop();   // (echo shows the frame before)
    want(lit() == std::set<std::string>{"DATA" + std::to_string(k)}, "echo of SR" + std::to_string(k));
  }
  on = {"HALT", "REG"}; loop(); loop();
  want(lit() == std::set<std::string>{"HALT", "REG"}, "echo of HALT, REG");
  on = {"EXAM"}; loop(); loop();
  want(lit().size() == 1, "echo of EXAM: one lamp");
  want(Serial.out.find("on: EXAM") != std::string::npos, "EXAM not printed");
  // walk: each lamp the sketch names is the one the panel lights
  Serial.in = "w"; on = {};
  int seen = 0;
  for (int t = 0; t < 80; t++) {
    now += 250; size_t at = Serial.out.size(); loop();
    std::string name = Serial.out.substr(at); if (!name.empty() && name.back() == '\n') name.pop_back();
    if (name.rfind("mode", 0) == 0) { name = name.substr(name.find('\n') + 1); }
    auto l = lit();
    want(l.size() == 1 && *l.begin() == name, "walk: printed " + name + ", lit " + (l.empty() ? "none" : *l.begin()));
    seen++;
  }
  // no panel: PRES missing
  present = false; Serial.out.clear(); setup();
  want(Serial.out.find("NO PANEL") != std::string::npos, "no panel not reported");
  if (!fails) printf("PASS  panel tester (panel-tester.ino against a model of the panel's chains): echo of 32 SR levers, HALT, REG, EXAM; a walk of %d steps; PRES\n", seen);
  return fails ? 1 : 0;
}
