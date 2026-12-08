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
// so no button press is lost while a request waits), Screen (drawing), Axes.h (axes and steps).
// This file holds the buttons and which screen is shown.
//
// PlatformIO project (platformio.ini): board m5stack-core-esp32, library M5Unified.
// Copy include/config.example.h to include/config.h and enter WiFi and machine address first.

#include <Arduino.h>
#include <M5Unified.h>
#include <WiFi.h>

#include "Axes.h"
#include "Jogger.h"
#include "Moonraker.h"
#include "Screen.h"
#include "config.h"

static const unsigned long REPEAT_DELAY_MS = 400;  // hold this long before a jog repeats

enum class Mode { Select, Jog };

Moonraker moonraker(MOONRAKER_HOST, MOONRAKER_PORT, MOONRAKER_API_KEY);
Jogger jogger(moonraker);
Screen screen;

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

void draw() {
  JogState state = jogger.state();
  if (mode == Mode::Select) screen.drawSelect(state, axis);
  else screen.drawJog(state, axis, stepIndex);
}

// a click always counts, holding repeats once the last move is done, so it never runs ahead
bool jogButton(m5::Button_Class &button) {
  return button.wasPressed() || (button.pressedFor(REPEAT_DELAY_MS) && jogger.idle());
}

void setup() {
  auto cfg = M5.config();
  M5.begin(cfg);
  screen.begin();
  connectWifi();
  jogger.begin();
  draw();
}

void loop() {
  M5.update();
  bool changed = false;
  m5::Button_Class &top = M5.BtnC;
  m5::Button_Class &middle = M5.BtnB;
  m5::Button_Class &bottom = M5.BtnA;

  if (mode == Mode::Select) {
    if (top.wasPressed()) { axis = (axis + AXIS_COUNT - 1) % AXIS_COUNT; changed = true; }
    if (bottom.wasPressed()) { axis = (axis + 1) % AXIS_COUNT; changed = true; }
    if (middle.wasClicked()) {
      mode = Mode::Jog;
      jogger.clearStatus();
      changed = true;
    }
  } else {
    if (middle.wasHold()) {
      stepIndex = (stepIndex + 1) % STEP_COUNT;
      changed = true;
    } else if (middle.wasClicked()) {
      mode = Mode::Select;
      changed = true;
    } else if (jogButton(top)) {
      jogger.queue(axis, STEPS[stepIndex]);
    } else if (jogButton(bottom)) {
      jogger.queue(axis, -STEPS[stepIndex]);
    }
  }

  // the Jogger's task changes the position and status, redraw when it did
  unsigned long version = jogger.version();
  if (changed || version != drawnVersion) {
    drawnVersion = version;
    draw();
  }
  delay(10);
}
