// Sends the jogs and polls the position in its own FreeRTOS task, so the main loop never waits for
// the network and reads every button press. Clicks during a move add up and are sent as one move
// when it is done. The wheel sends its moves while it turns and counts them (see wheel()), so every detent arrives.
// While a job runs or is paused, or the state of the machine isn't known, every jog is dropped.
// All state shared with the task is behind a mutex; the main loop reads a copy.
#pragma once

#include <Arduino.h>
#include "Moonraker.h"

// What the screen shows, copied out of the Jogger
struct JogState {
  MachinePosition position;
  String status;
  bool statusIsError = false;
  Job job = Job::Unknown;  // jogging only works while it is Free
  String command;  // the last move sent, without the SAVE/RESTORE_GCODE_STATE around it
};

class Jogger {
 public:
  // live: a second connection, for the position while moonraker waits for a move
  Jogger(Moonraker &moonraker, Moonraker &live);

  // Starts the tasks (on core 0, the Arduino loop runs on core 1)
  void begin();

  // Adds a distance to the pending move. Ignored while a move of another axis is pending.
  void queue(int axis, float distance);
  // Adds the detents of the wheel. The first ones start a session: every WHEEL_SEND_MS the task sends
  // what was turned since the last move (X Y Z a relative move without M400, Klipper joins them into
  // one motion; A B C a turn to the angle at the start + all detents). It counts what it has sent,
  // so however fast it turns, the axis ends exactly that far away. A while after the last detent it
  // waits for the machine to get there and ends the session. Ignored while a session of another
  // axis runs.
  void wheel(int axis, float distance);
  // No move pending or running: a held button may repeat
  bool idle();
  // A job runs or is paused, or the state is unknown: queue() and wheel() ignore everything
  bool blocked();
  // Clears the status and the last command
  void clearStatus();

  JogState state();
  // Counts the changes of the state, the main loop redraws when it changes
  unsigned long version();

 private:
  class Lock;

  static void taskEntry(void *jogger);
  static void liveTaskEntry(void *jogger);
  void run();
  // Second task: reads X Y Z while a jog runs, because the requests of the first one wait for the machine
  void runLive();
  void poll();
  // These two with the mutex taken
  void updateJob(Job job);
  Job currentJob() const;
  void sendPending();
  void runWheel();
  bool sendWheelMove(int axis, double amount, const MachinePosition &position);
  void setStatus(const String &text, bool isError);

  Moonraker &moonraker_;
  Moonraker &live_;
  SemaphoreHandle_t mutex_ = nullptr;
  JogState state_;
  int pendingAxis_ = 0;
  float pendingDistance_ = 0;
  bool busy_ = false;
  Job job_ = Job::Unknown;  // the last state read, and when
  unsigned long jobReadAt_ = 0;
  // wheel session
  bool wheelActive_ = false;
  int wheelAxis_ = 0;
  double wheelReference_ = 0;  // angle of a rotary axis when the session started
  double wheelDistance_ = 0;   // all detents of the session (or waiting for the next one)
  double wheelSent_ = 0;       // the part of it the machine was told
  unsigned long wheelLastInput_ = 0;
  unsigned long wheelLastSend_ = 0;
  unsigned long version_ = 0;
};
