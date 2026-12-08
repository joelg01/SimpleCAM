// Handwheel for the Klipper CNC on an M5Stack Basic Core (ESP32).
//
// The three buttons are on the right side of the screen (240 x 320), the labels are next to them.
// Axis selection: the axes X Y Z A B C are listed above each other, the selected one always in the
// middle next to the middle button. The top button scrolls up, the bottom one down, the middle one
// opens the jog screen.
// Jog screen: the top button moves the axis positive, the bottom one negative (held down it repeats),
// the middle button goes back to the axis selection, holding it changes the step size.
//
// Files: Moonraker (HTTP requests), Jogger (sends the moves and polls the position in its own task,
// so the main loop never waits for the network), Buttons (read in their own task, so no click is
// lost while the screen draws), Screen (drawing), Axes.h (axes and steps).
// This file decides what the buttons do and which screen is shown.
//
// PlatformIO project (platformio.ini): board m5stack-core-esp32, library M5Unified.
// Copy include/config.example.h to include/config.h and enter WiFi and machine address first.

#include <Arduino.h>
#include <M5Unified.h>
#include <WiFi.h>

#include "Axes.h"
#include "Buttons.h"
#include "Jogger.h"
#include "Moonraker.h"
#include "Screen.h"
#include "config.h"

static const unsigned long REPEAT_DELAY_MS = 400;  // hold this long before a jog repeats

enum class Mode { Select, Jog };

Moonraker moonraker(MOONRAKER_HOST, MOONRAKER_PORT, MOONRAKER_API_KEY);
Jogger jogger(moonraker);
Screen screen;
Buttons buttons;

Mode mode = Mode::Select;
int axis = 0;
int stepIndex = 2;  // 1 mm or 1 degree
unsigned long drawnVersion = 0;

void connectWifi() {
  screen.showConnecting(WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 15000) delay(200);
}

// WiFi power saving delays each answer by up to a few hundred ms, so the radio stays fully on
// while an axis is selected for jogging and saves power on the axis list
void setMode(Mode newMode) {
  mode = newMode;
  WiFi.setSleep(mode != Mode::Jog);
}

void draw() {
  JogState state = jogger.state();
  if (mode == Mode::Select) screen.drawSelect(state, axis);
  else screen.drawJog(state, axis, stepIndex);
}

// Returns true if the screen has to be redrawn
bool handle(const Buttons::Event &event) {
  using Type = Buttons::Type;
  if (mode == Mode::Select) {
    if (event.type == Type::Press && event.button == Buttons::Top) axis = (axis + AXIS_COUNT - 1) % AXIS_COUNT;
    else if (event.type == Type::Press && event.button == Buttons::Bottom) axis = (axis + 1) % AXIS_COUNT;
    else if (event.type == Type::Click && event.button == Buttons::Middle) {
      setMode(Mode::Jog);
      jogger.clearStatus();
    } else return false;
    return true;
  }
  if (event.button == Buttons::Middle) {
    if (event.type == Type::Hold) stepIndex = (stepIndex + 1) % STEP_COUNT;
    else if (event.type == Type::Click) setMode(Mode::Select);
    else return false;
    return true;
  }
  // every press is a step, the Jogger adds up the ones during a move
  if (event.type == Type::Press) jogger.queue(axis, event.button == Buttons::Top ? STEPS[stepIndex] : -STEPS[stepIndex]);
  return false;
}

// A held jog button repeats once the last move is done, so it never runs ahead of the machine
void repeatHeld() {
  if (mode != Mode::Jog || !jogger.idle()) return;
  if (buttons.heldFor(Buttons::Top, REPEAT_DELAY_MS)) jogger.queue(axis, STEPS[stepIndex]);
  else if (buttons.heldFor(Buttons::Bottom, REPEAT_DELAY_MS)) jogger.queue(axis, -STEPS[stepIndex]);
}

void setup() {
  auto cfg = M5.config();
  M5.begin(cfg);
  screen.begin();
  connectWifi();
  jogger.begin();
  buttons.begin();
  draw();
}

void loop() {
  bool changed = false;
  Buttons::Event event;
  while (buttons.next(event)) changed |= handle(event);
  repeatHeld();

  // the Jogger's task changes the position and status, redraw when it did
  unsigned long version = jogger.version();
  if (changed || version != drawnVersion) {
    drawnVersion = version;
    draw();
  }
  delay(10);
}
