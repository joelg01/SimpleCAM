// Everything drawn on the display. The three buttons are on the right side of the screen, their
// labels are in a column next to them; the rest of the width is the content.
#pragma once

#include <M5Unified.h>
#include "Jogger.h"

class Screen {
 public:
  Screen();

  void begin();
  void showConnecting(const char *ssid);
  // The axes above each other, the selected one in the middle next to the middle button
  void drawSelect(const JogState &state, int axis);
  // The three step sizes next to the buttons, the one chosen last framed
  void drawStep(int axis, int stepIndex);
  void drawJog(const JogState &state, int axis, int stepIndex);
  // Level 0-100 (the Basic reports 25 % steps, below 0 unknown), external: on USB power.
  // Returns true if it changed.
  bool setBattery(int level, bool external);

 private:
  int buttonY(int fromTop) const;  // 0 top, 1 middle, 2 bottom
  void drawButtonLabels(const char *top, const char *middle, const char *bottom);
  void drawStatus(const JogState &state);
  // Font2, broken at spaces into at most maxLines lines centered from y down
  void drawWrapped(const String &text, int y, int maxLines);
  void drawBattery();
  void drawFrame(int y);  // the frame of the selected row around height y

  M5Canvas canvas_;
  int width_ = 240;
  int height_ = 320;
  int contentW_ = 196;
  int batteryLevel_ = -1;
  bool batteryExternal_ = false;
};
