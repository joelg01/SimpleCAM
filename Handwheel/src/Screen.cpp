#include "Screen.h"

#include <WiFi.h>

namespace {

const int LABEL_W = 44;  // column of the button labels on the right edge
const int ROW_H = 52;    // axis list: rows around the middle button

String formatPosition(const JogState &state, int axis) {
  return state.position.known(axis) ? String(state.position.values[axis], 3) : String("---");
}

// Why jogging doesn't work, "" if it does
const char *blockedText(Job job) {
  switch (job) {
    case Job::Running: return "Job running, no jogging";
    case Job::Paused: return "Job paused, no jogging";
    case Job::Unknown: return "Machine state unknown, no jogging";
    default: return "";
  }
}

// Up to 3 decimals without trailing zeros
String formatStep(int axis, int stepIndex) {
  String text(stepSize(axis, stepIndex), 3);
  while (text.endsWith("0")) text.remove(text.length() - 1);
  if (text.endsWith(".")) text.remove(text.length() - 1);
  return text + (isRotary(axis) ? " deg" : " mm");
}

// X red, Y green, Z blue, A B C the same colors light; dim for the outer rows of the list
uint32_t axisColor(int axis, bool dim) {
  static const uint8_t RGB[][3] = {
      {255, 40, 40}, {40, 220, 40}, {50, 110, 255},     // X Y Z
      {255, 150, 150}, {150, 255, 150}, {150, 190, 255}  // A B C
  };
  const uint8_t *c = RGB[axis];
  return dim ? M5Canvas::color888(c[0] / 2, c[1] / 2, c[2] / 2) : M5Canvas::color888(c[0], c[1], c[2]);
}

}  // namespace

Screen::Screen() : canvas_(&M5.Display) {}

void Screen::begin() {
  M5.Display.setRotation(1);
  width_ = M5.Display.width();
  height_ = M5.Display.height();
  contentW_ = width_ - LABEL_W;
  // 8 bit colors: a full screen 16 bit sprite doesn't fit without PSRAM
  canvas_.setColorDepth(8);
  canvas_.createSprite(width_, height_);
}

// button heights 65, 160, 255 of 320 like on the case
int Screen::buttonY(int fromTop) const {
  static const int Y[] = {65, 160, 255};
  return Y[fromTop] * height_ / 320;
}

void Screen::showConnecting(const char *ssid) {
  M5.Display.fillScreen(TFT_BLACK);
  M5.Display.setFont(&fonts::FreeSans12pt7b);
  M5.Display.setTextColor(TFT_WHITE);
  M5.Display.setTextDatum(middle_center);
  M5.Display.drawString("Connecting to", contentW_ / 2, height_ / 2 - 15);
  M5.Display.drawString(ssid, contentW_ / 2, height_ / 2 + 15);
}

void Screen::drawButtonLabels(const char *top, const char *middle, const char *bottom) {
  int x = contentW_ + LABEL_W / 2;
  canvas_.drawFastVLine(contentW_, 0, height_, TFT_DARKGREY);
  canvas_.setFont(&fonts::FreeSansBold9pt7b);
  canvas_.setTextColor(TFT_LIGHTGREY);
  canvas_.setTextDatum(middle_center);
  canvas_.drawString(top, x, buttonY(0));
  canvas_.drawString(middle, x, buttonY(1));
  canvas_.drawString(bottom, x, buttonY(2));
}

bool Screen::setBattery(int level, bool external) {
  if (level == batteryLevel_ && external == batteryExternal_) return false;
  batteryLevel_ = level;
  batteryExternal_ = external;
  return true;
}

// A small battery below the bottom button label, a yellow flash while on USB power
void Screen::drawBattery() {
  const int w = 28, h = 13;
  int x = contentW_ + (LABEL_W - w - 3) / 2;
  int y = height_ - h - 8;
  uint16_t color = batteryLevel_ < 0 ? TFT_DARKGREY : batteryLevel_ > 50 ? TFT_GREEN
                 : batteryLevel_ > 25 ? TFT_YELLOW : TFT_RED;
  canvas_.drawRect(x, y, w, h, TFT_LIGHTGREY);
  canvas_.fillRect(x + w, y + 4, 3, h - 8, TFT_LIGHTGREY);  // the tip
  if (batteryLevel_ > 0) canvas_.fillRect(x + 2, y + 2, (w - 4) * min(batteryLevel_, 100) / 100, h - 4, color);
  if (batteryExternal_) {
    int cx = x + w / 2, cy = y + h / 2;
    canvas_.fillTriangle(cx + 2, y - 2, cx - 5, cy + 1, cx + 1, cy + 1, TFT_BLACK);
    canvas_.fillTriangle(cx - 2, y + h + 1, cx + 5, cy - 1, cx - 1, cy - 1, TFT_BLACK);
    canvas_.fillTriangle(cx + 1, y, cx - 4, cy + 1, cx, cy + 1, TFT_YELLOW);
    canvas_.fillTriangle(cx - 1, y + h - 1, cx + 4, cy - 1, cx, cy - 1, TFT_YELLOW);
  }
}

void Screen::drawStatus(const JogState &state) {
  String text = state.status;
  bool error = state.statusIsError;
  bool blocked = state.job != Job::Free;
  if (blocked) text = blockedText(state.job);
  if (WiFi.status() != WL_CONNECTED) {
    text = "WiFi disconnected";
    error = true;
    blocked = false;
  }
  if (text.length() == 0) return;
  canvas_.setFont(&fonts::Font2);
  canvas_.setTextColor(blocked ? TFT_ORANGE : error ? TFT_RED : TFT_GREEN);
  canvas_.setTextDatum(bottom_center);
  // at most two lines, broken at the last space that fits
  int maxW = contentW_ - 4;
  String first = text;
  String second = "";
  if (canvas_.textWidth(text) > maxW) {
    int cut = text.length();
    while (cut > 0 && (text[cut] != ' ' || canvas_.textWidth(text.substring(0, cut)) > maxW)) cut--;
    if (cut == 0) cut = text.length() / 2;
    first = text.substring(0, cut);
    second = text.substring(cut);
    second.trim();
    while (second.length() > 0 && canvas_.textWidth(second) > maxW) second.remove(second.length() - 1);
  }
  int bottomY = height_ - 2;
  if (second.length() > 0) {
    canvas_.drawString(second, contentW_ / 2, bottomY);
    bottomY -= 16;
  }
  canvas_.drawString(first, contentW_ / 2, bottomY);
}

void Screen::drawWrapped(const String &text, int y, int maxLines) {
  canvas_.setFont(&fonts::Font2);
  canvas_.setTextDatum(top_center);
  int maxW = contentW_ - 4;
  String rest = text;
  for (int line = 0; line < maxLines && rest.length() > 0; line++) {
    int cut = rest.length();
    if (line < maxLines - 1)
      while (canvas_.textWidth(rest.substring(0, cut)) > maxW) {
        int space = rest.lastIndexOf(' ', cut - 1);
        if (space <= 0) break;
        cut = space;
      }
    String part = rest.substring(0, cut);
    while (part.length() > 0 && canvas_.textWidth(part) > maxW) part.remove(part.length() - 1);
    canvas_.drawString(part, contentW_ / 2, y + line * 16);
    rest = rest.substring(cut);
    rest.trim();
  }
}

void Screen::drawSelect(const JogState &state, int axis) {
  canvas_.fillScreen(TFT_BLACK);
  // the others above and below in the order X Y Z A B C
  for (int row = -2; row <= 2; row++) {
    int a = axis + row;
    if (a < 0 || a >= AXIS_COUNT) continue;
    int y = buttonY(1) + row * ROW_H;
    bool selected = row == 0;
    bool outer = row == -2 || row == 2;
    if (selected) drawFrame(y);

    canvas_.setFont(&fonts::FreeSansBold18pt7b);
    canvas_.setTextDatum(middle_left);
    canvas_.setTextColor(axisColor(a, outer));
    canvas_.drawString(String(AXES[a]), 14, y);
    canvas_.setTextColor(outer ? TFT_DARKGREY : TFT_WHITE);
    canvas_.setFont(&fonts::FreeSans12pt7b);
    canvas_.setTextDatum(middle_right);
    canvas_.drawString(formatPosition(state, a), contentW_ - 14, y);
  }
  drawStatus(state);
  drawButtonLabels("^", "OK", "v");
  drawBattery();
  canvas_.pushSprite(0, 0);
}

// A dark fill with an orange frame, so a colored letter stays readable
void Screen::drawFrame(int y) {
  canvas_.fillRoundRect(4, y - ROW_H / 2 + 3, contentW_ - 8, ROW_H - 6, 8, (uint16_t)0x2104);  // RGB565 dark grey
  canvas_.drawRoundRect(4, y - ROW_H / 2 + 3, contentW_ - 8, ROW_H - 6, 8, TFT_ORANGE);
  canvas_.drawRoundRect(5, y - ROW_H / 2 + 4, contentW_ - 10, ROW_H - 8, 7, TFT_ORANGE);
}

void Screen::drawStep(int axis, int stepIndex) {
  canvas_.fillScreen(TFT_BLACK);
  canvas_.setFont(&fonts::FreeSans12pt7b);
  canvas_.setTextDatum(top_center);
  canvas_.setTextColor(axisColor(axis, false));
  canvas_.drawString(String(AXES[axis]) + " step", contentW_ / 2, 6);
  for (int i = 0; i < STEP_COUNT; i++) {
    int y = buttonY(i);
    if (i == stepIndex) drawFrame(y);
    canvas_.setFont(&fonts::FreeSansBold18pt7b);
    canvas_.setTextDatum(middle_center);
    canvas_.setTextColor(TFT_WHITE);
    canvas_.drawString(formatStep(axis, i), contentW_ / 2, y);
  }
  canvas_.setFont(&fonts::Font2);
  canvas_.setTextColor(TFT_DARKGREY);
  canvas_.setTextDatum(bottom_center);
  canvas_.drawString("hold middle: axes", contentW_ / 2, height_ - 4);
  drawButtonLabels("<", "<", "<");
  drawBattery();
  canvas_.pushSprite(0, 0);
}

void Screen::drawJog(const JogState &state, int axis, int stepIndex) {
  canvas_.fillScreen(TFT_BLACK);
  int middle = buttonY(1);
  canvas_.setFont(&fonts::FreeSansBold18pt7b);
  canvas_.setTextDatum(top_left);
  String letter(AXES[axis]);
  int titleX = (contentW_ - canvas_.textWidth("Jog " + letter)) / 2;
  canvas_.setTextColor(TFT_ORANGE);
  canvas_.drawString("Jog ", titleX, 10);
  canvas_.setTextColor(axisColor(axis, false));
  canvas_.drawString(letter, titleX + canvas_.textWidth("Jog "), 10);

  canvas_.setTextColor(TFT_WHITE);
  canvas_.setTextDatum(middle_center);
  canvas_.drawString(formatPosition(state, axis), contentW_ / 2, middle - 20);

  canvas_.setFont(&fonts::FreeSans12pt7b);
  canvas_.setTextColor(TFT_CYAN);
  canvas_.drawString(String("Step ") + formatStep(axis, stepIndex), contentW_ / 2, middle + 30);
  canvas_.setFont(&fonts::Font2);
  canvas_.setTextColor(TFT_DARKGREY);
  canvas_.drawString("hold Back: step size", contentW_ / 2, middle + 58);
  if (isRotary(axis)) canvas_.drawString("turning raises Z first", contentW_ / 2, middle + 78);
  // the move sent last; a status (an error) at the bottom takes its place
  if (state.command.length() > 0 && state.status.length() == 0 && state.job == Job::Free &&
      WiFi.status() == WL_CONNECTED) {
    canvas_.setTextColor(TFT_LIGHTGREY);
    drawWrapped(state.command, middle + (isRotary(axis) ? 92 : 72), 3);
  }

  drawStatus(state);
  drawButtonLabels("+", "Back", "-");
  drawBattery();
  canvas_.pushSprite(0, 0);
}
