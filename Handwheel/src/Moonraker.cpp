#include "Moonraker.h"

namespace {

const unsigned long QUERY_TIMEOUT_MS = 1000;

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

// "print_stats": {"state": "printing"}: printing, paused, or one without a job (standby, complete, cancelled, error)
Job readJob(const String &body) {
  int stats = body.indexOf("\"print_stats\"");
  int key = stats >= 0 ? body.indexOf("\"state\"", stats) : -1;
  int colon = key >= 0 ? body.indexOf(':', key) : -1;
  int start = colon >= 0 ? body.indexOf('"', colon) : -1;
  int end = start >= 0 ? body.indexOf('"', start + 1) : -1;
  if (end <= start + 1) return Job::Unknown;
  String state = body.substring(start + 1, end);
  if (state == "printing") return Job::Running;
  if (state == "paused") return Job::Paused;
  return Job::Free;
}

// gcode_position is where the queued moves end, motion_report.live_position where the machine is now,
// but in machine coordinates. toolhead.position is the end of the queue in machine coordinates, so the
// way still to go is live - toolhead, which only has to be turned back by B: [rotary_frame] moves by
// R_B * program (see Macros/rotary_frame.py), A and C don't turn the program axes.
void applyLivePosition(const String &body, float b, float *values) {
  float live[3], end[3];
  int toolhead = body.indexOf("\"toolhead\"");
  if (toolhead < 0 || !readArray(body, body.indexOf("\"live_position\""), live, 3) ||
      !readArray(body, body.indexOf("\"position\"", toolhead), end, 3)) return;
  float d[3];
  for (int i = 0; i < 3; i++) d[i] = live[i] - end[i];
  float c = cosf(b * DEG_TO_RAD), s = sinf(b * DEG_TO_RAD);
  float turned[3] = {c * d[0] - s * d[2], d[1], s * d[0] + c * d[2]};
  for (int i = 0; i < 3; i++)
    if (fabsf(turned[i]) >= 0.0005f) values[i] += turned[i];  // less is rounding, the machine is there
}

}  // namespace

Moonraker::Moonraker(const char *host, int port, const char *apiKey)
    : host_(host), port_(port), apiKey_(apiKey) {}

String Moonraker::url(const char *path) const {
  return String("http://") + host_ + ":" + port_ + path;
}

int Moonraker::request(const char *path, const String *body, unsigned long timeoutMs, String &response) {
  int code = HTTPC_ERROR_CONNECTION_REFUSED;
  for (int attempt = 0; attempt < 2; attempt++) {
    http_.setReuse(true);
    if (!http_.begin(client_, url(path))) return HTTPC_ERROR_CONNECTION_REFUSED;
    http_.setTimeout(timeoutMs);
    if (apiKey_.length() > 0) http_.addHeader("X-Api-Key", apiKey_);
    if (body) http_.addHeader("Content-Type", "application/json");
    code = body ? http_.POST(*body) : http_.GET();
    response = code > 0 ? http_.getString() : String();
    http_.end();  // keeps the connection open if Moonraker does
    // HTTPClient writes the header and the body separately: without this the body waits for the
    // ACK of the header (Nagle). Set on the open socket, so from the second request on.
    if (client_.connected()) client_.setNoDelay(true);
    // a kept connection that Moonraker has closed fails while sending: nothing arrived, send it again
    bool notSent = code == HTTPC_ERROR_CONNECTION_REFUSED || code == HTTPC_ERROR_SEND_HEADER_FAILED ||
                   code == HTTPC_ERROR_SEND_PAYLOAD_FAILED;
    // after a timeout a late answer could be read as the next one's: start a new connection
    if (code <= 0) client_.stop();
    if (!notSent) break;
  }
  return code;
}

bool Moonraker::sendGcode(const String &script, unsigned long timeoutMs, String &error) {
  if (WiFi.status() != WL_CONNECTED) {
    error = "No WiFi";
    return false;
  }
  String payload = "{\"script\": \"" + script + "\"}";
  String body;
  int code = request("/printer/gcode/script", &payload, timeoutMs, body);
  if (code == 200) return true;
  error = errorMessage(body, code);
  return false;
}

MachinePosition Moonraker::queryPosition() {
  MachinePosition result;
  if (WiFi.status() != WL_CONNECTED) return result;
  String body;
  if (request("/printer/objects/query?gcode_move=gcode_position&motion_report=live_position"
              "&toolhead=position&rotary_frame=a,b,c,point&print_stats=state",
              nullptr, QUERY_TIMEOUT_MS, body) == 200) {
    result.job = readJob(body);
    result.linearKnown = readArray(body, body.indexOf("\"gcode_position\""), result.values, 3);
    int frame = body.indexOf("\"rotary_frame\"");
    result.rotaryKnown = frame >= 0 &&
                         readNumber(body, frame, "a", result.values[3]) &&
                         readNumber(body, frame, "b", result.values[4]) &&
                         readNumber(body, frame, "c", result.values[5]) &&
                         readArray(body, body.indexOf("\"point\"", frame), result.rotationPoint, 3);
    if (result.linearKnown) applyLivePosition(body, result.rotaryKnown ? result.values[4] : 0, result.values);
  }
  return result;
}
