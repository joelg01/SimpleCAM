#include "Jogger.h"

#include "config.h"

namespace {

const unsigned long POLL_MS = 500;           // position update interval
const unsigned long LIVE_POLL_MS = 250;      // while a jog runs, Klipper updates live_position every 0.25 s
const unsigned long JOG_TIMEOUT_MS = 60000;  // a jog waits for M400 (a turn may retract Z first)
const unsigned long WHEEL_SEND_MS = 100;     // a new target of the wheel at most this often
const unsigned long JOB_VALID_MS = 2000;     // without a newer answer the state of the job is unknown
const unsigned long WHEEL_SETTLE_MS = 300;   // without a detent the wheel session ends

// X Y Z: a relative G1 inside SAVE/RESTORE_GCODE_STATE followed by M400, so the request only
// returns when the move is done.
// A B C: Rotate_Axes (Macros/CNC_Mill/Rotary.cfg) with the new angle and the current rotation point,
// so [rotary_frame] stays in step with the axes and the program zero stays where it is.
String jogScript(int axis, float distance, const MachinePosition &position) {
  if (isRotary(axis)) {
    return String("Rotate_Axes ") + AXES[axis] + "=" + String(turnTarget(axis, position.values[axis], distance), 3) +
           " X=" + String(position.rotationPoint[0], 3) + " Y=" + String(position.rotationPoint[1], 3) +
           " Z=" + String(position.rotationPoint[2], 3) + "\\nM400";
  }
  int feed = axis == 2 ? JOG_FEED_Z : JOG_FEED_XY;
  return String("SAVE_GCODE_STATE NAME=handwheel\\nG91\\nG1 ") + AXES[axis] + String(distance, 3) +
         " F" + feed + "\\nRESTORE_GCODE_STATE NAME=handwheel\\nM400";
}

// A move of the wheel: X Y Z relative without M400, so the request returns as soon as Klipper has
// queued it; A B C the absolute angle (a turn has to finish before the next one)
String wheelScript(int axis, double amount, const MachinePosition &position) {
  if (isRotary(axis)) {
    return String("Rotate_Axes ") + AXES[axis] + "=" + String(amount, 3) +
           " X=" + String(position.rotationPoint[0], 3) + " Y=" + String(position.rotationPoint[1], 3) +
           " Z=" + String(position.rotationPoint[2], 3) + "\\nM400";
  }
  int feed = axis == 2 ? JOG_FEED_Z : JOG_FEED_XY;
  return String("SAVE_GCODE_STATE NAME=handwheel\\nG91\\nG1 ") + AXES[axis] + String(amount, 3) +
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

Jogger::Jogger(Moonraker &moonraker, Moonraker &live) : moonraker_(moonraker), live_(live) {}

void Jogger::begin() {
  mutex_ = xSemaphoreCreateMutex();
  xTaskCreatePinnedToCore(taskEntry, "jogger", 8192, this, 1, nullptr, 0);
  xTaskCreatePinnedToCore(liveTaskEntry, "live", 8192, this, 1, nullptr, 0);
}

void Jogger::queue(int axis, float distance) {
  Lock lock(mutex_);
  if (currentJob() != Job::Free) return;
  if (pendingDistance_ != 0 && pendingAxis_ != axis) return;
  pendingAxis_ = axis;
  pendingDistance_ += distance;
  version_++;
}

void Jogger::wheel(int axis, float distance) {
  Lock lock(mutex_);
  if (currentJob() != Job::Free) return;
  if ((wheelActive_ || wheelDistance_ != 0) && wheelAxis_ != axis) return;
  wheelAxis_ = axis;
  wheelDistance_ += distance;
  wheelLastInput_ = millis();
}

bool Jogger::idle() {
  Lock lock(mutex_);
  return pendingDistance_ == 0 && !busy_ && !wheelActive_ && wheelDistance_ == 0;
}

bool Jogger::blocked() {
  Lock lock(mutex_);
  return currentJob() != Job::Free;
}

void Jogger::updateJob(Job job) {
  if (job == Job::Unknown) return;  // one lost answer: the last state counts for JOB_VALID_MS
  job_ = job;
  jobReadAt_ = millis();
}

Job Jogger::currentJob() const {
  return millis() - jobReadAt_ > JOB_VALID_MS ? Job::Unknown : job_;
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
  JogState result = state_;
  result.job = currentJob();
  return result;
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

void Jogger::liveTaskEntry(void *jogger) { static_cast<Jogger *>(jogger)->runLive(); }

void Jogger::runLive() {
  for (;;) {
    bool busy;
    {
      Lock lock(mutex_);
      busy = busy_;
    }
    if (busy) {
      MachinePosition position = live_.queryPosition();
      Lock lock(mutex_);
      updateJob(position.job);
      // only X Y Z: the angles belong to the other task, which calculates the next turn from them
      if (busy_ && position.linearKnown) {
        for (int i = 0; i < 3; i++) state_.position.values[i] = position.values[i];
        state_.position.linearKnown = true;
        version_++;
      }
    }
    vTaskDelay(pdMS_TO_TICKS(busy ? LIVE_POLL_MS : 20));
  }
}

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
  updateJob(position.job);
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
    // a job started since the press: drop it
    if (currentJob() != Job::Free) return;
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
    if (currentJob() != Job::Free) {
      // a job started: drop what wasn't sent, and no M400, it would wait in the middle of the job
      wheelDistance_ = 0;
      wheelSent_ = 0;
      wheelActive_ = false;
      busy_ = false;
      version_++;
      return;
    }
    axis = wheelAxis_;
    active = wheelActive_;
    distance = wheelDistance_;
    sent = wheelSent_;
    lastInput = wheelLastInput_;
  }

  if (!active) {
    // X Y Z move relative and need no position, so the first move goes out at once. A turn is an
    // absolute angle from the last polled one, like the buttons'.
    Lock lock(mutex_);
    if (isRotary(axis) && !state_.position.rotaryKnown) {
      state_.status = "Rotary angles unknown";
      state_.statusIsError = true;
      version_++;
      wheelDistance_ = 0;
      return;
    }
    wheelReference_ = state_.position.values[axis];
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
    if (isRotary(axis)) {
      if (sendWheelMove(axis, turnTarget(axis, reference, distance), position)) {
        Lock lock(mutex_);
        wheelSent_ = distance;
      }
      return;
    }
    // the move as written (3 decimals) is what counts as sent, so the rounding never adds up
    double move = round((distance - sent) * 1000) / 1000;
    if (move == 0) {
      Lock lock(mutex_);
      wheelSent_ = distance;
      return;
    }
    if (sendWheelMove(axis, move, position)) {
      Lock lock(mutex_);
      wheelSent_ = sent + move;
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

// amount: the distance of X Y Z, the angle of A B C. Returns false and ends the session if the
// machine refused the move.
bool Jogger::sendWheelMove(int axis, double amount, const MachinePosition &position) {
  String script = wheelScript(axis, amount, position);
  {
    Lock lock(mutex_);
    state_.command = commandText(script);
    version_++;
  }
  String error;
  if (moonraker_.sendGcode(script, JOG_TIMEOUT_MS, error)) {
    Lock lock(mutex_);
    // a turn is done when the request returns, X Y Z still move: runLive() reads where they are
    if (isRotary(axis)) state_.position.values[axis] = amount;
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
