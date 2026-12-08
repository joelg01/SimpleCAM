#include "Jogger.h"

#include "config.h"

namespace {

const unsigned long POLL_MS = 500;           // position update interval
const unsigned long JOG_TIMEOUT_MS = 60000;  // a jog waits for M400 (a turn may retract Z first)

// X Y Z: a relative G1 inside SAVE/RESTORE_GCODE_STATE followed by M400, so the request only
// returns when the move is done.
// A B C: Rotate_Axes (Macros/CNC_Mill/Rotary.cfg) with the new angle and the current rotation point,
// so [rotary_frame] stays in step with the axes and the program zero stays where it is.
String jogScript(int axis, float distance, const MachinePosition &position) {
  if (isRotary(axis)) {
    return String("Rotate_Axes ") + AXES[axis] + "=" + String(position.values[axis] + distance, 3) +
           " X=" + String(position.rotationPoint[0], 3) + " Y=" + String(position.rotationPoint[1], 3) +
           " Z=" + String(position.rotationPoint[2], 3) + "\\nM400";
  }
  int feed = axis == 2 ? JOG_FEED_Z : JOG_FEED_XY;
  return String("SAVE_GCODE_STATE NAME=handwheel\\nG91\\nG1 ") + AXES[axis] + String(distance, 3) +
         " F" + feed + "\\nRESTORE_GCODE_STATE NAME=handwheel\\nM400";
}

}  // namespace

class Jogger::Lock {
 public:
  explicit Lock(SemaphoreHandle_t mutex) : mutex_(mutex) { xSemaphoreTake(mutex_, portMAX_DELAY); }
  ~Lock() { xSemaphoreGive(mutex_); }

 private:
  SemaphoreHandle_t mutex_;
};

Jogger::Jogger(Moonraker &moonraker) : moonraker_(moonraker) {}

void Jogger::begin() {
  mutex_ = xSemaphoreCreateMutex();
  xTaskCreatePinnedToCore(taskEntry, "jogger", 8192, this, 1, nullptr, 0);
}

void Jogger::queue(int axis, float distance) {
  Lock lock(mutex_);
  if (pendingDistance_ != 0 && pendingAxis_ != axis) return;
  pendingAxis_ = axis;
  pendingDistance_ += distance;
  version_++;
}

bool Jogger::idle() {
  Lock lock(mutex_);
  return pendingDistance_ == 0 && !busy_;
}

void Jogger::clearStatus() { setStatus("", false); }

JogState Jogger::state() {
  Lock lock(mutex_);
  return state_;
}

unsigned long Jogger::version() {
  Lock lock(mutex_);
  return version_;
}

void Jogger::setStatus(const String &text, bool isError) {
  Lock lock(mutex_);
  state_.status = text;
  state_.statusIsError = isError;
  version_++;
}

void Jogger::taskEntry(void *jogger) { static_cast<Jogger *>(jogger)->run(); }

void Jogger::run() {
  unsigned long lastPoll = 0;
  for (;;) {
    bool pending;
    {
      Lock lock(mutex_);
      pending = pendingDistance_ != 0;
    }
    if (pending) {
      sendPending();
      lastPoll = millis();
    } else if (lastPoll == 0 || millis() - lastPoll > POLL_MS) {
      poll();
      lastPoll = millis();
    } else {
      vTaskDelay(pdMS_TO_TICKS(10));
    }
  }
}

void Jogger::poll() {
  MachinePosition position = moonraker_.queryPosition();
  Lock lock(mutex_);
  state_.position = position;
  version_++;
}

void Jogger::sendPending() {
  String script;
  {
    Lock lock(mutex_);
    int axis = pendingAxis_;
    float distance = pendingDistance_;
    pendingDistance_ = 0;
    // a turn is an absolute angle, a linear jog is relative and needs no position
    if (isRotary(axis) && !state_.position.rotaryKnown) {
      state_.status = "Rotary angles unknown";
      state_.statusIsError = true;
      version_++;
      return;
    }
    script = jogScript(axis, distance, state_.position);
    busy_ = true;
    version_++;
  }
  String error;
  if (moonraker_.sendGcode(script, JOG_TIMEOUT_MS, error)) setStatus("", false);
  else setStatus(error, true);
  poll();
  Lock lock(mutex_);
  busy_ = false;
  version_++;
}
