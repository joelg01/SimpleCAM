// Sends the jogs and polls the position in its own FreeRTOS task, so the main loop never waits for
// the network and reads every button press. Clicks during a move add up and are sent as one move
// when it is done. All state shared with the task is behind a mutex; the main loop reads a copy.
#pragma once

#include <Arduino.h>
#include "Moonraker.h"

// What the screen shows, copied out of the Jogger
struct JogState {
  MachinePosition position;
  String status;
  bool statusIsError = false;
};

class Jogger {
 public:
  explicit Jogger(Moonraker &moonraker);

  // Starts the task (on core 0, the Arduino loop runs on core 1)
  void begin();

  // Adds a distance to the pending move. Ignored while a move of another axis is pending.
  void queue(int axis, float distance);
  // No move pending or running: a held button may repeat
  bool idle();
  void clearStatus();

  JogState state();
  // Counts the changes of the state, the main loop redraws when it changes
  unsigned long version();

 private:
  class Lock;

  static void taskEntry(void *jogger);
  void run();
  void poll();
  void sendPending();
  void setStatus(const String &text, bool isError);

  Moonraker &moonraker_;
  SemaphoreHandle_t mutex_ = nullptr;
  JogState state_;
  int pendingAxis_ = 0;
  float pendingDistance_ = 0;
  bool busy_ = false;
  unsigned long version_ = 0;
};
