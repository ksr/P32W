#pragma once
#include "Arduino.h"
struct SPISettings { SPISettings(long, int, int) {} };
struct SPIT { void begin() {} void beginTransaction(SPISettings) {} void endTransaction() {} uint8_t transfer(uint8_t); };
extern SPIT SPI;
