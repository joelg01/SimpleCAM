// The three buttons, read in their own task every few milliseconds. A redraw of the screen takes
// longer than a fast click, so reading them in the main loop (M5.update) lost clicks. Every press,
// click and hold goes into a queue the main loop empties, none is lost while it draws.
#pragma once

#include <Arduino.h>
#include <atomic>

class Buttons {
 public:
  // The buttons are on the right side of the screen
  enum Id : uint8_t { Top, Middle, Bottom, COUNT };
  enum class Type : uint8_t {
    Press,  // went down
    Click,  // released before it was held
    Hold,   // held down for HOLD_MS, no click follows
  };
  struct Event {
    Id button;
    Type type;
  };

  // Starts the task (core 1 like the main loop, but with a higher priority, so it runs while it draws)
  void begin();
  // The next event, false if there is none
  bool next(Event &event);
  // Pressed now and for at least ms
  bool heldFor(Id button, unsigned long ms) const;

 private:
  struct State {
    std::atomic<bool> pressed{false};
    std::atomic<uint32_t> pressedSince{0};
    bool raw = false;
    uint32_t rawSince = 0;
    bool holdSent = false;
  };

  static void taskEntry(void *buttons);
  void run();
  void send(Id button, Type type);

  QueueHandle_t queue_ = nullptr;
  State states_[COUNT];
};
