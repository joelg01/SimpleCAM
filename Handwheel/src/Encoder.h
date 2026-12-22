// The hand wheel encoder (MBL600-100P-5L: 100 detents per turn, 5 V, AM26LS31 line driver).
// A and B go through a voltage divider (10k to the pin, 20k or 22k from the pin to GND) to two GPIOs, A- and
// B- stay unconnected. The ESP32's pulse counter (PCNT) counts every edge of both signals in hardware,
// so no step is lost while the screen draws or the network blocks; one detent is 4 counts.
// Optional: ENCODER_POWER_PIN switches its 5 V (a P-MOSFET through an NPN, high = on), because the
// line driver draws up to 100 mA even while the wheel stands still.
#pragma once

#include <Arduino.h>

class Encoder {
 public:
  // Sets up the counter, does nothing without ENCODER_PIN_A/B in config.h
  void begin();
  // Turns its supply on or off (without ENCODER_POWER_PIN it stays on)
  void setPower(bool on);
  // The detents turned since the last call, positive clockwise (ENCODER_REVERSE flips it)
  int takeClicks();

 private:
  bool enabled_ = false;
  bool powered_ = false;
  unsigned long poweredAt_ = 0;
  int16_t lastCount_ = 0;
  int counts_ = 0;  // counted but not yet a whole detent
};
