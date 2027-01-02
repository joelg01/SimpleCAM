// HTTP requests to Moonraker. Each call blocks until the answer is there, so they run in the Jogger's
// tasks. Each task has its own Moonraker: the connection is kept open between requests and isn't shared.
#pragma once

#include <Arduino.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include "Axes.h"

// Whether the machine runs a job (print_stats of Klipper). Jogging is only allowed when it is Free
enum class Job { Unknown, Free, Running, Paused };

// Position of all axes: X Y Z where the machine is right now, in program coordinates
struct MachinePosition {
  float values[AXIS_COUNT] = {0, 0, 0, 0, 0, 0};
  float rotationPoint[3] = {0, 0, 0};  // of the last SET_ROTARY_FRAME, Rotate_Axes needs it again
  bool linearKnown = false;
  bool rotaryKnown = false;  // false if [rotary_frame] isn't configured
  Job job = Job::Unknown;

  bool known(int axis) const { return isRotary(axis) ? rotaryKnown : linearKnown; }
};

class Moonraker {
 public:
  Moonraker(const char *host, int port, const char *apiKey);

  // Runs a script (lines separated by "\\n", a JSON escaped newline) and returns when Klipper is done
  // with it. On failure error is the reason.
  bool sendGcode(const String &script, unsigned long timeoutMs, String &error);

  // The live X Y Z and [rotary_frame] a, b, c, point, and the state of the job; the parts it can't read are marked unknown
  MachinePosition queryPosition();

 private:
  String url(const char *path) const;
  // GET without body, else POST of the JSON body; returns the HTTP code or a negative HTTPClient error
  int request(const char *path, const String *body, unsigned long timeoutMs, String &response);

  // one TCP connection for all requests (HTTP keep-alive), so a jog doesn't wait for a new one
  WiFiClient client_;
  HTTPClient http_;

  String host_;
  int port_;
  String apiKey_;
};
