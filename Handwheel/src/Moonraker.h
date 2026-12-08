// HTTP requests to Moonraker. Each call blocks until the answer is there, so they run in the Jogger's task.
#pragma once

#include <Arduino.h>
#include "Axes.h"

class HTTPClient;

// Position of all axes as Klipper reports it
struct MachinePosition {
  float values[AXIS_COUNT] = {0, 0, 0, 0, 0, 0};
  float rotationPoint[3] = {0, 0, 0};  // of the last SET_ROTARY_FRAME, Rotate_Axes needs it again
  bool linearKnown = false;
  bool rotaryKnown = false;  // false if [rotary_frame] isn't configured

  bool known(int axis) const { return isRotary(axis) ? rotaryKnown : linearKnown; }
};

class Moonraker {
 public:
  Moonraker(const char *host, int port, const char *apiKey);

  // Runs a script (lines separated by "\\n", a JSON escaped newline) and returns when Klipper is done
  // with it. On failure error is the reason.
  bool sendGcode(const String &script, unsigned long timeoutMs, String &error);

  // gcode_move.gcode_position and [rotary_frame] a, b, c, point; the parts it can't read are marked unknown
  MachinePosition queryPosition();

 private:
  String url(const char *path) const;
  void addApiKey(HTTPClient &http) const;

  String host_;
  int port_;
  String apiKey_;
};
