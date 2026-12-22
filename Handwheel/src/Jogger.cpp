#include "Jogger.h"

#include "config.h"

namespace {

const unsigned long POLL_MS = 500;           // position update interval
const unsigned long JOG_TIMEOUT_MS = 60000;  // a jog waits for M400 (a turn may retract Z first)
const unsigned long WHEEL_SEND_MS = 100;     // a new target of the wheel at most this often
const unsigned long WHEEL_SETTLE_MS = 300;   // without a detent the wheel session ends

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

// The wheel's absolute target: G90 instead of G91 and no M400, so the request returns as soon as
// Klipper has queued the move. A turn is absolute anyway and has to finish before the next one.
String wheelScript(int axis, double target, const MachinePosition &position) {
  if (isRotary(axis)) {
    return String("Rotate_Axes ") + AXES[axis] + "=" + String(target, 3) +
           " X=" + String(position.rotationPoint[0], 3) + " Y=" + String(position.rotationPoint[1], 3) +
           " Z=" + String(position.rotationPoint[2], 3) + "\\nM400";
  }
  int feed = axis == 2 ? JOG_FEED_Z : JOG_FEED_XY;
  return String("SAVE_GCODE_STATE NAME=handwheel\\nG90\\nG1 ") + AXES[axis] + String(target, 3) +
         " F" + feed + "\\nRESTORE_GCODE_STATE NAME=handwheel";
}

// The script as the screen shows it: one line, the lines that keep the G-code state left out
String commandText(String script) {
  script.replace("SAVE_GCODE_STATE NAME=handwheel\\n", "");
  script.replace("\\nRESTORE_GCODE_STATE NAME=handwheel", "");
  script.replace("\\n", " ");
  return script;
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

void Jogger::wheel(int axis, float distance) {
  Lock lock(mutex_);
  if ((wheelActive_ || wheelDistance_ != 0) && wheelAxis_ != axis) return;
  wheelAxis_ = axis;
  wheelDistance_ += distance;
  wheelLastInput_ = millis();
}

bool Jogger::idle() {
  Lock lock(mutex_);
  return pendingDistance_ == 0 && !busy_ && !wheelActive_ && wheelDistance_ == 0;
}

void Jogger::clearStatus() {
  Lock lock(mutex_);
  state_.status = "";
  state_.statusIsError = false;
  state_.command = "";
  version_++;
}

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
    bool pending, wheel;
    {
      Lock lock(mutex_);
      pending = pendingDistance_ != 0;
      wheel = wheelActive_ || wheelDistance_ != 0;
    }
    // a button move waits until the wheel session is over
    if (wheel) {
      runWheel();
      lastPoll = millis();
    } else if (pending) {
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
    state_.command = commandText(script);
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

// One step of the wheel session: start it, send the newest target, or wait for the machine and end it
void Jogger::runWheel() {
  int axis;
  bool active;
  double distance, sent;
  unsigned long lastInput;
  {
    Lock lock(mutex_);
    axis = wheelAxis_;
    active = wheelActive_;
    distance = wheelDistance_;
    sent = wheelSent_;
    lastInput = wheelLastInput_;
  }

  if (!active) {
    // gcode_position is where the queued moves end, also while the machine still moves
    MachinePosition position = moonraker_.queryPosition();
    Lock lock(mutex_);
    state_.position = position;
    version_++;
    if (!position.known(axis)) {
      state_.status = isRotary(axis) ? "Rotary angles unknown" : "Position unknown";
      state_.statusIsError = true;
      wheelDistance_ = 0;
      return;
    }
    wheelReference_ = position.values[axis];
    wheelSent_ = 0;
    wheelLastSend_ = 0;
    wheelActive_ = true;
    busy_ = true;
    return;
  }

  if (distance != sent) {
    if (wheelLastSend_ != 0 && millis() - wheelLastSend_ < WHEEL_SEND_MS) {
      vTaskDelay(pdMS_TO_TICKS(10));
      return;
    }
    wheelLastSend_ = millis();
    MachinePosition position;
    double reference;
    {
      Lock lock(mutex_);
      position = state_.position;
      reference = wheelReference_;
    }
    if (sendWheelTarget(axis, reference + distance, position)) {
      Lock lock(mutex_);
      wheelSent_ = distance;
    }
    return;
  }

  if (millis() - lastInput < WHEEL_SETTLE_MS) {
    vTaskDelay(pdMS_TO_TICKS(10));
    return;
  }
  // the wheel stands still and the last target is sent: wait until the machine is there
  String error;
  if (!moonraker_.sendGcode("M400", JOG_TIMEOUT_MS, error)) setStatus(error, true);
  poll();
  Lock lock(mutex_);
  // detents during the wait start the next session from the position reached
  wheelDistance_ -= wheelSent_;
  if (fabs(wheelDistance_) < 1e-6) wheelDistance_ = 0;
  wheelSent_ = 0;
  wheelActive_ = false;
  busy_ = false;
  version_++;
}

// Returns false and ends the session if the machine refused the move
bool Jogger::sendWheelTarget(int axis, double target, const MachinePosition &position) {
  String script = wheelScript(axis, target, position);
  {
    Lock lock(mutex_);
    state_.command = commandText(script);
    version_++;
  }
  String error;
  if (moonraker_.sendGcode(script, JOG_TIMEOUT_MS, error)) {
    Lock lock(mutex_);
    state_.position.values[axis] = target;  // the commanded position, as gcode_position reports it
    state_.status = "";
    state_.statusIsError = false;
    version_++;
    return true;
  }
  setStatus(error, true);
  poll();
  Lock lock(mutex_);
  // what wasn't sent is dropped: a later session starts from wherever the machine is
  wheelDistance_ = 0;
  wheelSent_ = 0;
  wheelActive_ = false;
  busy_ = false;
  version_++;
  return false;
}
