// A stand-in for the Arduino core, for test_tester.cpp: just what panel-tester.ino uses.
#pragma once
#include <cstdint>
#include <string>
#include <cstring>
#include <cstdio>
#include <cstdlib>
#define F(s) (s)
#define LOW 0
#define HIGH 1
#define OUTPUT 1
#define INPUT_PULLUP 2
#define MSBFIRST 1
#define SPI_MODE0 0
void pinMode(uint8_t, uint8_t);
void digitalWrite(uint8_t pin, uint8_t v);
void delayMicroseconds(unsigned);
unsigned long millis();
inline char *itoa(int v, char *s, int) { snprintf(s, 12, "%d", v); return s; }
struct SerialT {
  std::string out; std::string in;
  void begin(long) {}
  int available() { return !in.empty(); }
  char read() { char c = in[0]; in.erase(0, 1); return c; }
  void print(const char *s) { out += s; }
  void print(char c) { out += c; }
  void println(const char *s) { out += s; out += '\n'; }
  void println(char c) { out += c; out += '\n'; }
  void println() { out += '\n'; }
};
extern SerialT Serial;
