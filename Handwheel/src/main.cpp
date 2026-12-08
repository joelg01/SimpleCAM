// Handwheel for the Klipper CNC on an M5Stack Basic Core (ESP32).
//
// Axis selection: left/right button choose X, Y or Z, the middle button opens the jog screen.
// Jog screen: left moves the axis negative, right positive (held down it repeats),
// the middle button goes back to the axis selection, holding it changes the step size.
//
// The moves are sent to Moonraker over WiFi (POST /printer/gcode/script). Each jog is
// a relative G1 inside SAVE/RESTORE_GCODE_STATE followed by M400, so the request only
// returns when the move is done and holding a button never queues moves ahead.
//
// PlatformIO project (platformio.ini): board m5stack-core-esp32, library M5Unified.
// Copy include/config.example.h to include/config.h and enter WiFi and machine address first.

#include <Arduino.h>
#include <M5Unified.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include "config.h"

static const char AXES[] = {'X', 'Y', 'Z'};
static const float STEPS[] = {0.01f, 0.1f, 1.0f, 10.0f};
static const int STEP_COUNT = sizeof(STEPS) / sizeof(STEPS[0]);

static const unsigned long REPEAT_DELAY_MS = 400;   // hold this long before a jog repeats
static const unsigned long POLL_MS = 500;           // position update interval
static const unsigned long JOG_TIMEOUT_MS = 30000;  // a jog waits for M400

// x of the three buttons below the screen
static const int BUTTON_X[] = {65, 160, 255};

enum class Mode { Select, Jog };

Mode mode = Mode::Select;
int axis = 0;
int stepIndex = 2;  // 1 mm
float position[3] = {0, 0, 0};
bool positionKnown = false;
String status = "";
bool statusIsError = false;
unsigned long lastPoll = 0;

M5Canvas canvas(&M5.Display);

// ---------------------------------------------------------------- Moonraker

String baseUrl() {
  return String("http://") + MOONRAKER_HOST + ":" + MOONRAKER_PORT;
}

void addApiKey(HTTPClient &http) {
  if (strlen(MOONRAKER_API_KEY) > 0) http.addHeader("X-Api-Key", MOONRAKER_API_KEY);
}

void setStatus(const String &text, bool isError) {
  status = text;
  statusIsError = isError;
}

// Moonraker errors look like {"error": {"code": 400, "message": "...", ...}}
String errorMessage(const String &body, int code) {
  int key = body.indexOf("\"message\"");
  if (key >= 0) {
    int start = body.indexOf('"', body.indexOf(':', key) + 1);
    int end = body.indexOf('"', start + 1);
    if (start >= 0 && end > start) return body.substring(start + 1, end);
  }
  if (code < 0) return HTTPClient::errorToString(code);
  return String("HTTP ") + code;
}

// script lines are separated by "\\n" (a JSON escaped newline)
bool sendGcode(const String &script) {
  if (WiFi.status() != WL_CONNECTED) {
    setStatus("No WiFi", true);
    return false;
  }
  HTTPClient http;
  http.begin(baseUrl() + "/printer/gcode/script");
  http.setTimeout(JOG_TIMEOUT_MS);
  http.addHeader("Content-Type", "application/json");
  addApiKey(http);
  int code = http.POST("{\"script\": \"" + script + "\"}");
  String body = http.getString();
  http.end();
  if (code == 200) return true;
  setStatus(errorMessage(body, code), true);
  return false;
}

void pollPosition() {
  if (WiFi.status() != WL_CONNECTED) {
    positionKnown = false;
    return;
  }
  HTTPClient http;
  http.begin(baseUrl() + "/printer/objects/query?gcode_move=gcode_position");
  http.setTimeout(1000);
  addApiKey(http);
  int code = http.GET();
  positionKnown = false;
  if (code == 200) {
    String body = http.getString();
    int key = body.indexOf("gcode_position");
    int open = key >= 0 ? body.indexOf('[', key) : -1;
    if (open >= 0) {
      const char *p = body.c_str() + open + 1;
      bool ok = true;
      for (int a = 0; a < 3 && ok; a++) {
        char *end;
        position[a] = strtof(p, &end);
        ok = end != p;
        p = end;
        while (*p == ',' || *p == ' ') p++;
      }
      positionKnown = ok;
    }
  }
  http.end();
}

void jog(int direction) {
  float distance = direction * STEPS[stepIndex];
  int feed = axis == 2 ? JOG_FEED_Z : JOG_FEED_XY;
  String script = String("SAVE_GCODE_STATE NAME=handwheel\\nG91\\nG1 ") + AXES[axis] +
                  String(distance, 3) + " F" + feed +
                  "\\nRESTORE_GCODE_STATE NAME=handwheel\\nM400";
  if (sendGcode(script)) setStatus("", false);
  pollPosition();
  lastPoll = millis();
}

// ---------------------------------------------------------------- Display

String formatPosition(int a) {
  return positionKnown ? String(position[a], 3) : String("---");
}

String formatStep() {
  float step = STEPS[stepIndex];
  return String(step, step < 0.1f ? 2 : step < 1.0f ? 1 : 0) + " mm";
}

void drawButtonLabels(const char *left, const char *middle, const char *right) {
  canvas.setFont(&fonts::FreeSans9pt7b);
  canvas.setTextColor(TFT_LIGHTGREY);
  canvas.setTextDatum(bottom_center);
  canvas.drawString(left, BUTTON_X[0], 238);
  canvas.drawString(middle, BUTTON_X[1], 238);
  canvas.drawString(right, BUTTON_X[2], 238);
}

void drawStatus() {
  String text = status;
  bool error = statusIsError;
  if (WiFi.status() != WL_CONNECTED) {
    text = "WiFi disconnected";
    error = true;
  }
  if (text.length() == 0) return;
  canvas.setFont(&fonts::FreeSans9pt7b);
  canvas.setTextColor(error ? TFT_RED : TFT_GREEN);
  canvas.setTextDatum(middle_center);
  canvas.drawString(text.substring(0, 40), 160, 200);
}

void drawSelect() {
  canvas.setFont(&fonts::FreeSansBold12pt7b);
  canvas.setTextColor(TFT_WHITE);
  canvas.setTextDatum(top_center);
  canvas.drawString("Select axis", 160, 8);

  for (int a = 0; a < 3; a++) {
    int x = BUTTON_X[a] - 45;
    bool selected = a == axis;
    if (selected) canvas.fillRoundRect(x, 45, 90, 125, 8, TFT_ORANGE);
    else canvas.drawRoundRect(x, 45, 90, 125, 8, TFT_DARKGREY);
    uint16_t color = selected ? TFT_BLACK : TFT_WHITE;

    canvas.setTextColor(color);
    canvas.setTextDatum(middle_center);
    canvas.setFont(&fonts::FreeSansBold24pt7b);
    canvas.drawString(String(AXES[a]), BUTTON_X[a], 92);
    canvas.setFont(&fonts::FreeSans9pt7b);
    canvas.drawString(formatPosition(a), BUTTON_X[a], 145);
  }
  drawStatus();
  drawButtonLabels("<", "OK", ">");
}

void drawJog() {
  canvas.setFont(&fonts::FreeSansBold18pt7b);
  canvas.setTextColor(TFT_ORANGE);
  canvas.setTextDatum(top_center);
  canvas.drawString(String("Jog ") + AXES[axis], 160, 8);

  canvas.setFont(&fonts::FreeSansBold24pt7b);
  canvas.setTextColor(TFT_WHITE);
  canvas.setTextDatum(middle_center);
  canvas.drawString(formatPosition(axis), 160, 100);

  canvas.setFont(&fonts::FreeSans12pt7b);
  canvas.setTextColor(TFT_CYAN);
  canvas.drawString(String("Step ") + formatStep(), 160, 155);

  drawStatus();
  drawButtonLabels("-", "Back / hold: step", "+");
}

void drawScreen() {
  canvas.fillScreen(TFT_BLACK);
  if (mode == Mode::Select) drawSelect();
  else drawJog();
  canvas.pushSprite(0, 0);
}

// ---------------------------------------------------------------- Main

void connectWifi() {
  M5.Display.fillScreen(TFT_BLACK);
  M5.Display.setFont(&fonts::FreeSans12pt7b);
  M5.Display.setTextColor(TFT_WHITE);
  M5.Display.setTextDatum(middle_center);
  M5.Display.drawString("Connecting to", 160, 100);
  M5.Display.drawString(WIFI_SSID, 160, 130);

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 15000) delay(200);
}

void setup() {
  auto cfg = M5.config();
  M5.begin(cfg);
  M5.Display.setRotation(1);
  // 8 bit colors: a full screen 16 bit sprite doesn't fit without PSRAM
  canvas.setColorDepth(8);
  canvas.createSprite(M5.Display.width(), M5.Display.height());

  connectWifi();
  pollPosition();
  lastPoll = millis();
  drawScreen();
}

void loop() {
  M5.update();
  bool changed = false;

  if (mode == Mode::Select) {
    if (M5.BtnA.wasPressed()) { axis = (axis + 2) % 3; changed = true; }
    if (M5.BtnC.wasPressed()) { axis = (axis + 1) % 3; changed = true; }
    if (M5.BtnB.wasClicked()) {
      mode = Mode::Jog;
      setStatus("", false);
      changed = true;
    }
  } else {
    if (M5.BtnB.wasHold()) {
      stepIndex = (stepIndex + 1) % STEP_COUNT;
      changed = true;
    } else if (M5.BtnB.wasClicked()) {
      mode = Mode::Select;
      changed = true;
    } else if (M5.BtnA.isPressed() && (M5.BtnA.wasPressed() || M5.BtnA.pressedFor(REPEAT_DELAY_MS))) {
      jog(-1);
      changed = true;
    } else if (M5.BtnC.isPressed() && (M5.BtnC.wasPressed() || M5.BtnC.pressedFor(REPEAT_DELAY_MS))) {
      jog(+1);
      changed = true;
    }
  }

  if (millis() - lastPoll > POLL_MS) {
    pollPosition();
    lastPoll = millis();
    changed = true;
  }
  if (changed) drawScreen();
  delay(10);
}
