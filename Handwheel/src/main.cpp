// Handwheel for the Klipper CNC on an M5Stack Basic Core (ESP32).
//
// The three buttons are on the right side of the screen (240 x 320), the labels are next to them.
// Axis selection: the axes X Y Z A B C are listed above each other, the selected one always in the
// middle next to the middle button. The top button scrolls up, the bottom one down, the middle one
// opens the step screen.
// Step screen: the three step sizes (JOG_STEPS_MM / JOG_STEPS_DEG in config.h) next to the buttons,
// a click on one opens the jog screen with it. An axis that only stops at fixed angles
// (JOG_INCREMENTS_DEG) has 9, 3 and 1 increments there. Holding the middle button goes back to the axes.
// Jog screen: the top button moves the axis positive, the bottom one negative (held down it repeats),
// the middle button goes back to the axis selection, holding it goes to the step screen.
// Wheel (Encoder, optional): on the axis list it scrolls like the top and bottom buttons, on the jog
// screen each detent is one step (clockwise positive), always: the Jogger counts what it has sent,
// so turning faster than the machine only makes it arrive later. Turning it keeps the screen on; with ENCODER_POWER_PIN its supply is off while the screen is dark.
// While a job runs or is paused nothing can be jogged, also when the state of the machine isn't known. What is
// pressed or turned then is dropped, the screen says why.
// Power: the screen dims after a while without a button press and goes dark later (on USB power it
// stays dimmed, so it charges faster but can still be read). A press on the
// dark screen only wakes it. After a minute without a press it also goes back to the axis list, so a
// later touch doesn't move an axis and the WiFi can save power. After 5 minutes without a press on battery it turns itself off, the
// power button on the left side turns it on again. The CPU runs at 80 MHz, the battery state is
// shown at the bottom right.
//
// Files: Moonraker (HTTP requests), Jogger (sends the moves and polls the position in its own task,
// so the main loop never waits for the network), Buttons (read in their own task, so no click is
// lost while the screen draws), Encoder (the wheel, counted in hardware), Screen (drawing),
// Axes.h (axes and steps).
// This file decides what the buttons do and which screen is shown.
//
// PlatformIO project (platformio.ini): board m5stack-core-esp32, library M5Unified.
// Copy include/config.example.h to include/config.h and enter WiFi and machine address first.

#include <Arduino.h>
#include <M5Unified.h>
#include <WiFi.h>

#include "Axes.h"
#include "Buttons.h"
#include "Encoder.h"
#include "Jogger.h"
#include "Moonraker.h"
#include "Screen.h"
#include "config.h"

static const unsigned long REPEAT_DELAY_MS = 400;  // hold this long before a jog repeats
static const unsigned long DIM_AFTER_MS = 20000;   // without a button press
static const unsigned long OFF_AFTER_MS = 60000;
static const unsigned long AXES_AFTER_MS = 60000;  // back to the axis list
static const unsigned long POWER_OFF_AFTER_MS = 300000;  // on battery, turns the handwheel off
static const unsigned long BATTERY_POLL_MS = 5000;
static const uint8_t BRIGHTNESS_ON = 80;  // of 255, the backlight is one of the biggest loads
static const uint8_t BRIGHTNESS_DIM = 10;

enum class Mode { Select, Step, Jog };

Moonraker moonraker(MOONRAKER_HOST, MOONRAKER_PORT, MOONRAKER_API_KEY);
Moonraker liveMoonraker(MOONRAKER_HOST, MOONRAKER_PORT, MOONRAKER_API_KEY);  // the Jogger's second connection
Jogger jogger(moonraker, liveMoonraker);
Screen screen;
Buttons buttons;
Encoder encoder;

Mode mode = Mode::Select;
int axis = 0;
int stepIndex = 1;  // the middle one of the three
unsigned long drawnVersion = 0;

enum class Light { On, Dim, Off };
Light light = Light::On;
unsigned long lastActivity = 0;
// the button that woke the dark screen: its events are ignored until it is released
int wakeButton = -1;
bool wakeButtonHeld = false;  // it sent its Hold, so no Click follows
unsigned long lastBatteryPoll = 0;
bool onExternalPower = false;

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
  else if (mode == Mode::Step) screen.drawStep(axis, stepIndex);
  else screen.drawJog(state, axis, stepIndex);
}

void setLight(Light newLight) {
  if (newLight == light) return;
  light = newLight;
  M5.Display.setBrightness(light == Light::On ? BRIGHTNESS_ON : light == Light::Dim ? BRIGHTNESS_DIM : 0);
  if (light == Light::Off) M5.Display.sleep();
  encoder.setPower(light != Light::Off);
}

// Returns true if the screen has to be redrawn. A press on the dark screen only wakes it.
bool wake(const Buttons::Event &event) {
  lastActivity = millis();
  if (light == Light::Off) {
    M5.Display.wakeup();
    setLight(Light::On);
    wakeButton = event.button;
    wakeButtonHeld = false;
    return true;  // nothing was drawn while it was dark
  }
  setLight(Light::On);
  return false;
}

// The waking button counts as released at its Click, or after its Hold once it is up again
bool ignoreWakeButton(const Buttons::Event &event) {
  if (event.button != wakeButton) return false;
  if (event.type == Buttons::Type::Click) wakeButton = -1;
  else if (event.type == Buttons::Type::Hold) wakeButtonHeld = true;
  return true;
}

// Returns true if the screen has to be redrawn
bool updateLight() {
  if (wakeButton >= 0 && wakeButtonHeld && !buttons.heldFor(static_cast<Buttons::Id>(wakeButton), 0)) wakeButton = -1;
  // plugging in or out counts as a press: it wakes the screen, and the time on USB power doesn't
  // turn the handwheel off as soon as it is unplugged
  static bool wasExternal = false;
  if (onExternalPower != wasExternal) {
    wasExternal = onExternalPower;
    lastActivity = millis();
    bool wasOff = light == Light::Off;
    if (wasOff) M5.Display.wakeup();
    setLight(Light::On);
    return wasOff;  // nothing was drawn while it was dark
  }
  // a held jog button keeps the screen on
  for (int b = 0; b < Buttons::COUNT; b++)
    if (buttons.heldFor(static_cast<Buttons::Id>(b), 0)) lastActivity = millis();
  unsigned long idle = millis() - lastActivity;
  // switches the IP5306 boost back to auto off and sleeps, the IP5306 then cuts the power
  if (!onExternalPower && idle >= POWER_OFF_AFTER_MS) M5.Power.powerOff();
  // on USB power it only dims
  if (!onExternalPower && idle >= OFF_AFTER_MS) setLight(Light::Off);
  else if (idle >= DIM_AFTER_MS) setLight(Light::Dim);
  // a jog that is still running stays on the screen until it is done
  if (idle >= AXES_AFTER_MS && mode != Mode::Select && jogger.idle()) {
    setMode(Mode::Select);
    return true;
  }
  return false;
}

// Returns true if the battery display changed
bool pollBattery() {
  if (lastBatteryPoll != 0 && millis() - lastBatteryPoll < BATTERY_POLL_MS) return false;
  lastBatteryPoll = millis();
  int level = M5.Power.getBatteryLevel();
  auto charge = M5.Power.getChargeState();
  onExternalPower = charge == m5::charge_state_t::charging || charge == m5::charge_state_t::full;
  return screen.setBattery(level, onExternalPower);
}

// Returns true if the screen has to be redrawn
bool handle(const Buttons::Event &event) {
  using Type = Buttons::Type;
  if (mode == Mode::Select) {
    if (event.type == Type::Press && event.button == Buttons::Top) axis = (axis + AXIS_COUNT - 1) % AXIS_COUNT;
    else if (event.type == Type::Press && event.button == Buttons::Bottom) axis = (axis + 1) % AXIS_COUNT;
    else if (event.type == Type::Click && event.button == Buttons::Middle) setMode(Mode::Step);
    else return false;
    return true;
  }
  if (mode == Mode::Step) {
    // a click, so the press can't move the axis once the jog screen is open
    if (event.type == Type::Click) {
      stepIndex = event.button;  // Top, Middle, Bottom = 0, 1, 2
      setMode(Mode::Jog);
      jogger.clearStatus();
    } else if (event.type == Type::Hold && event.button == Buttons::Middle) setMode(Mode::Select);
    else return false;
    return true;
  }
  if (event.button == Buttons::Middle) {
    if (event.type == Type::Hold) setMode(Mode::Step);
    else if (event.type == Type::Click) setMode(Mode::Select);
    else return false;
    return true;
  }
  // every press is a step, the Jogger adds up the ones during a move
  float step = stepSize(axis, stepIndex);
  if (event.type == Type::Press) jogger.queue(axis, event.button == Buttons::Top ? step : -step);
  return false;
}

// Returns true if the screen has to be redrawn. Detents on the dark screen only wake it.
bool handleWheel(int clicks) {
  lastActivity = millis();
  if (light == Light::Off) {
    M5.Display.wakeup();
    setLight(Light::On);
    return true;
  }
  setLight(Light::On);
  if (mode == Mode::Select) {
    axis = ((axis + clicks) % AXIS_COUNT + AXIS_COUNT) % AXIS_COUNT;
    return true;
  }
  if (mode == Mode::Jog) jogger.wheel(axis, clicks * stepSize(axis, stepIndex));
  return false;
}

// A held jog button repeats once the last move is done, so it never runs ahead of the machine
void repeatHeld() {
  // a button held while jogging was blocked doesn't start to jog when the job ends, only after it was released
  static bool heldBlocked = false;
  if (jogger.blocked()) heldBlocked = true;
  else if (!buttons.heldFor(Buttons::Top, 0) && !buttons.heldFor(Buttons::Bottom, 0)) heldBlocked = false;
  if (heldBlocked) return;
  if (mode != Mode::Jog || !jogger.idle() || wakeButton >= 0) return;
  float step = stepSize(axis, stepIndex);
  if (buttons.heldFor(Buttons::Top, REPEAT_DELAY_MS)) jogger.queue(axis, step);
  else if (buttons.heldFor(Buttons::Bottom, REPEAT_DELAY_MS)) jogger.queue(axis, -step);
}

void setup() {
  setCpuFrequencyMhz(80);  // enough for WiFi and drawing, saves battery
  auto cfg = M5.config();
  M5.begin(cfg);
  // the IP5306 switches the battery off when the load stays low, as it can with a dark screen
  M5.Power.Ip5306.setPowerBoostKeepOn(true);
  screen.begin();
  M5.Display.setBrightness(BRIGHTNESS_ON);
  pollBattery();
  connectWifi();
  jogger.begin();
  buttons.begin();
  encoder.begin();
  lastActivity = millis();
  draw();
}

void loop() {
  bool changed = false;
  Buttons::Event event;
  while (buttons.next(event)) {
    changed |= wake(event);
    if (!ignoreWakeButton(event)) changed |= handle(event);
  }
  int clicks = encoder.takeClicks();
  if (clicks != 0) changed |= handleWheel(clicks);
  repeatHeld();
  changed |= pollBattery();
  changed |= updateLight();

  // the Jogger's task changes the position and status, redraw when it did. Not while dark,
  // waking redraws.
  unsigned long version = jogger.version();
  if (light != Light::Off && (changed || version != drawnVersion)) {
    drawnVersion = version;
    draw();
  }
  delay(10);
}
