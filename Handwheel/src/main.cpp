// Handwheel for the Klipper CNC on an M5Stack Basic Core (ESP32).
//
// The three buttons are on the right side of the screen (240 x 320), the labels are next to them.
// Axis selection: the axes X Y Z A B C are listed above each other, the selected one always in
// the middle next to the middle button. The top button scrolls up, the bottom one down, the middle one opens the jog screen.
// Jog screen: the top button moves the axis positive, the bottom one negative (held down it repeats),
// the middle button goes back to the axis selection, holding it changes the step size.
//
// The moves are sent to Moonraker over WiFi (POST /printer/gcode/script).
// X Y Z: a relative G1 inside SAVE/RESTORE_GCODE_STATE followed by M400, so the request only
// returns when the move is done and holding a button never queues moves ahead.
// A B C: Rotate_Axes (Macros/CNC_Mill/Rotary.cfg) with the new angle and the current rotation point,
// so [rotary_frame] stays in step with the axes and the program zero stays where it is.
// Rotate_Axes raises Z to 5 mm below its maximum before it turns (on the test bench only for B).
//
// PlatformIO project (platformio.ini): board m5stack-core-esp32, library M5Unified.
// Copy include/config.example.h to include/config.h and enter WiFi and machine address first.

#include <Arduino.h>
#include <M5Unified.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include "config.h"

static const char AXES[] = {'X', 'Y', 'Z', 'A', 'B', 'C'};
static const int AXIS_COUNT = sizeof(AXES);
static const int FIRST_ROTARY = 3;
static const float STEPS[] = {0.01f, 0.1f, 1.0f, 10.0f};
static const int STEP_COUNT = sizeof(STEPS) / sizeof(STEPS[0]);

static const unsigned long REPEAT_DELAY_MS = 400;   // hold this long before a jog repeats
static const unsigned long POLL_MS = 500;           // position update interval
static const unsigned long JOG_TIMEOUT_MS = 60000;  // a jog waits for M400 (a turn may retract Z first)

// Layout: a column of button labels on the right edge, the rest is the content.
// The sizes come from the screen (setup), button heights are 65, 160, 255 of 320 like on the case.
static const int LABEL_W = 44;
static const int ROW_H = 52;  // axis list: rows around the middle button
int screenW = 240;
int screenH = 320;
int contentW = 196;

int buttonY(int fromTop) {  // 0 top, 1 middle, 2 bottom
  static const int Y[] = {65, 160, 255};
  return Y[fromTop] * screenH / 320;
}

enum class Mode { Select, Jog };

Mode mode = Mode::Select;
int axis = 0;
int stepIndex = 2;  // 1 mm or 1 degree
float position[AXIS_COUNT] = {0, 0, 0, 0, 0, 0};
bool linearKnown = false;
bool rotaryKnown = false;  // false if [rotary_frame] isn't configured
float rotationPoint[3] = {0, 0, 0};
String status = "";
bool statusIsError = false;
unsigned long lastPoll = 0;

M5Canvas canvas(&M5.Display);

bool isRotary(int a) { return a >= FIRST_ROTARY; }

bool positionKnown(int a) { return isRotary(a) ? rotaryKnown : linearKnown; }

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

// Reads count numbers of a JSON array that starts at the first '[' after from
bool readArray(const String &body, int from, float *values, int count) {
  int open = from >= 0 ? body.indexOf('[', from) : -1;
  if (open < 0) return false;
  const char *p = body.c_str() + open + 1;
  for (int i = 0; i < count; i++) {
    char *end;
    values[i] = strtof(p, &end);
    if (end == p) return false;
    p = end;
    while (*p == ',' || *p == ' ') p++;
  }
  return true;
}

// Reads the number of "name": inside the object that starts at from
bool readNumber(const String &body, int from, const char *name, float &value) {
  int key = from >= 0 ? body.indexOf(String("\"") + name + "\"", from) : -1;
  int colon = key >= 0 ? body.indexOf(':', key) : -1;
  if (colon < 0) return false;
  const char *p = body.c_str() + colon + 1;
  char *end;
  value = strtof(p, &end);
  return end != p;
}

void pollPosition() {
  linearKnown = false;
  rotaryKnown = false;
  if (WiFi.status() != WL_CONNECTED) return;
  HTTPClient http;
  http.begin(baseUrl() + "/printer/objects/query?gcode_move=gcode_position&rotary_frame=a,b,c,point");
  http.setTimeout(1000);
  addApiKey(http);
  int code = http.GET();
  if (code == 200) {
    String body = http.getString();
    linearKnown = readArray(body, body.indexOf("\"gcode_position\""), position, 3);
    int frame = body.indexOf("\"rotary_frame\"");
    rotaryKnown = frame >= 0 &&
                  readNumber(body, frame, "a", position[3]) &&
                  readNumber(body, frame, "b", position[4]) &&
                  readNumber(body, frame, "c", position[5]) &&
                  readArray(body, body.indexOf("\"point\"", frame), rotationPoint, 3);
  }
  http.end();
}

void jog(int direction) {
  float distance = direction * STEPS[stepIndex];
  String script;
  if (isRotary(axis)) {
    if (!rotaryKnown) {
      setStatus("Rotary angles unknown", true);
      return;
    }
    script = String("Rotate_Axes ") + AXES[axis] + "=" + String(position[axis] + distance, 3) +
             " X=" + String(rotationPoint[0], 3) + " Y=" + String(rotationPoint[1], 3) +
             " Z=" + String(rotationPoint[2], 3) + "\\nM400";
  } else {
    int feed = axis == 2 ? JOG_FEED_Z : JOG_FEED_XY;
    script = String("SAVE_GCODE_STATE NAME=handwheel\\nG91\\nG1 ") + AXES[axis] +
             String(distance, 3) + " F" + feed +
             "\\nRESTORE_GCODE_STATE NAME=handwheel\\nM400";
  }
  if (sendGcode(script)) setStatus("", false);
  pollPosition();
  lastPoll = millis();
}

// ---------------------------------------------------------------- Display

String formatPosition(int a) {
  return positionKnown(a) ? String(position[a], 3) : String("---");
}

String formatStep() {
  float step = STEPS[stepIndex];
  return String(step, step < 0.1f ? 2 : step < 1.0f ? 1 : 0) + (isRotary(axis) ? " deg" : " mm");
}

// Labels next to the buttons on the right edge, top to bottom
void drawButtonLabels(const char *top, const char *middle, const char *bottom) {
  int x = contentW + LABEL_W / 2;
  canvas.drawFastVLine(contentW, 0, screenH, TFT_DARKGREY);
  canvas.setFont(&fonts::FreeSansBold9pt7b);
  canvas.setTextColor(TFT_LIGHTGREY);
  canvas.setTextDatum(middle_center);
  canvas.drawString(top, x, buttonY(0));
  canvas.drawString(middle, x, buttonY(1));
  canvas.drawString(bottom, x, buttonY(2));
}

void drawStatus() {
  String text = status;
  bool error = statusIsError;
  if (WiFi.status() != WL_CONNECTED) {
    text = "WiFi disconnected";
    error = true;
  }
  if (text.length() == 0) return;
  canvas.setFont(&fonts::Font2);
  canvas.setTextColor(error ? TFT_RED : TFT_GREEN);
  canvas.setTextDatum(bottom_center);
  // at most two lines, broken at the last space that fits
  String first = text;
  String second = "";
  if (canvas.textWidth(text) > contentW - 4) {
    int cut = text.length();
    while (cut > 0 && (text[cut] != ' ' || canvas.textWidth(text.substring(0, cut)) > contentW - 4)) cut--;
    if (cut == 0) cut = text.length() / 2;
    first = text.substring(0, cut);
    second = text.substring(cut);
    second.trim();
    while (second.length() > 0 && canvas.textWidth(second) > contentW - 4) second.remove(second.length() - 1);
  }
  int bottomY = screenH - 2;
  if (second.length() > 0) {
    canvas.drawString(second, contentW / 2, bottomY);
    bottomY -= 16;
  }
  canvas.drawString(first, contentW / 2, bottomY);
}

void drawSelect() {
  // the selected axis in the middle, the others above and below in the order X Y Z A B C
  for (int row = -2; row <= 2; row++) {
    int a = axis + row;
    if (a < 0 || a >= AXIS_COUNT) continue;
    int y = buttonY(1) + row * ROW_H;
    bool selected = row == 0;
    if (selected) canvas.fillRoundRect(4, y - ROW_H / 2 + 3, contentW - 8, ROW_H - 6, 8, TFT_ORANGE);
    uint16_t color = selected ? TFT_BLACK : (row == -2 || row == 2 ? TFT_DARKGREY : TFT_WHITE);
    canvas.setTextColor(color);

    canvas.setFont(&fonts::FreeSansBold18pt7b);
    canvas.setTextDatum(middle_left);
    canvas.drawString(String(AXES[a]), 14, y);
    canvas.setFont(&fonts::FreeSans12pt7b);
    canvas.setTextDatum(middle_right);
    canvas.drawString(formatPosition(a), contentW - 14, y);
  }
  drawStatus();
  drawButtonLabels("^", "OK", "v");
}

void drawJog() {
  canvas.setFont(&fonts::FreeSansBold18pt7b);
  canvas.setTextColor(TFT_ORANGE);
  canvas.setTextDatum(top_center);
  canvas.drawString(String("Jog ") + AXES[axis], contentW / 2, 10);

  canvas.setFont(&fonts::FreeSansBold18pt7b);
  canvas.setTextColor(TFT_WHITE);
  canvas.setTextDatum(middle_center);
  canvas.drawString(formatPosition(axis), contentW / 2, buttonY(1) - 20);

  canvas.setFont(&fonts::FreeSans12pt7b);
  canvas.setTextColor(TFT_CYAN);
  canvas.drawString(String("Step ") + formatStep(), contentW / 2, buttonY(1) + 30);
  canvas.setFont(&fonts::Font2);
  canvas.setTextColor(TFT_DARKGREY);
  canvas.drawString("hold Back: step size", contentW / 2, buttonY(1) + 58);
  if (isRotary(axis)) canvas.drawString("turning raises Z first", contentW / 2, buttonY(1) + 78);

  drawStatus();
  drawButtonLabels("+", "Back", "-");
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
  M5.Display.drawString("Connecting to", contentW / 2, screenH / 2 - 15);
  M5.Display.drawString(WIFI_SSID, contentW / 2, screenH / 2 + 15);

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 15000) delay(200);
}

bool repeating(m5::Button_Class &button) {
  return button.isPressed() && (button.wasPressed() || button.pressedFor(REPEAT_DELAY_MS));
}

void setup() {
  auto cfg = M5.config();
  M5.begin(cfg);
  M5.Display.setRotation(1);
  // 8 bit colors: a full screen 16 bit sprite doesn't fit without PSRAM
  canvas.setColorDepth(8);
  screenW = M5.Display.width();
  screenH = M5.Display.height();
  contentW = screenW - LABEL_W;
  canvas.createSprite(screenW, screenH);

  connectWifi();
  pollPosition();
  lastPoll = millis();
  drawScreen();
}

void loop() {
  M5.update();
  bool changed = false;
  m5::Button_Class &top = M5.BtnC;
  m5::Button_Class &bottom = M5.BtnA;

  if (mode == Mode::Select) {
    if (top.wasPressed()) { axis = (axis + AXIS_COUNT - 1) % AXIS_COUNT; changed = true; }
    if (bottom.wasPressed()) { axis = (axis + 1) % AXIS_COUNT; changed = true; }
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
    } else if (repeating(top)) {
      jog(+1);
      changed = true;
    } else if (repeating(bottom)) {
      jog(-1);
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
