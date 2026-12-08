#include "Buttons.h"

namespace {

// M5Stack Basic: BtnC (top) GPIO 37, BtnB 38, BtnA (bottom) 39, low while pressed
const uint8_t PINS[Buttons::COUNT] = {37, 38, 39};
const uint32_t SAMPLE_MS = 5;
// a change counts when it stays this long. GPIO 39 sees short false pulses while WiFi is on.
const uint32_t DEBOUNCE_MS = 15;
const uint32_t HOLD_MS = 500;

}  // namespace

void Buttons::begin() {
  for (uint8_t pin : PINS) pinMode(pin, INPUT);
  queue_ = xQueueCreate(32, sizeof(Event));
  xTaskCreatePinnedToCore(taskEntry, "buttons", 2048, this, 2, nullptr, 1);
}

bool Buttons::next(Event &event) { return xQueueReceive(queue_, &event, 0) == pdTRUE; }

bool Buttons::heldFor(Id button, unsigned long ms) const {
  const State &state = states_[button];
  return state.pressed && millis() - state.pressedSince >= ms;
}

void Buttons::taskEntry(void *buttons) { static_cast<Buttons *>(buttons)->run(); }

void Buttons::send(Id button, Type type) {
  Event event{button, type};
  xQueueSend(queue_, &event, 0);  // a full queue drops the event instead of blocking the buttons
}

void Buttons::run() {
  for (;;) {
    uint32_t now = millis();
    for (int i = 0; i < COUNT; i++) {
      State &state = states_[i];
      Id id = static_cast<Id>(i);
      bool raw = digitalRead(PINS[i]) == LOW;
      if (raw != state.raw) {
        state.raw = raw;
        state.rawSince = now;
      }
      if (state.raw != state.pressed && now - state.rawSince >= DEBOUNCE_MS) {
        if (state.raw) {
          state.pressedSince = now;
          state.holdSent = false;
          state.pressed = true;
          send(id, Type::Press);
        } else {
          state.pressed = false;
          if (!state.holdSent) send(id, Type::Click);
        }
      }
      if (state.pressed && !state.holdSent && now - state.pressedSince >= HOLD_MS) {
        state.holdSent = true;
        send(id, Type::Hold);
      }
    }
    vTaskDelay(pdMS_TO_TICKS(SAMPLE_MS));
  }
}
