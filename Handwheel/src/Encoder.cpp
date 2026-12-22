#include "Encoder.h"

#include <driver/pcnt.h>

#include "config.h"

namespace {

const pcnt_unit_t UNIT = PCNT_UNIT_0;
const int COUNTS_PER_CLICK = 4;
// the counter goes back to 0 at these limits; read often enough the difference stays far below them
const int16_t COUNT_LIMIT = 20000;
// pulses shorter than this many APB cycles (80 MHz) are noise; at 500 rpm an edge comes every 300 us
const uint16_t FILTER_CYCLES = 1000;
// after switching the supply on the outputs settle, the edges of that are no turn
const unsigned long SETTLE_MS = 50;

}  // namespace

void Encoder::begin() {
#if defined(ENCODER_PIN_A) && defined(ENCODER_PIN_B)
  enabled_ = true;
  // x4 quadrature: each channel counts both edges of one signal, the other one gives the direction
  pcnt_config_t config = {};
  config.unit = UNIT;
  config.counter_h_lim = COUNT_LIMIT;
  config.counter_l_lim = -COUNT_LIMIT;

  config.channel = PCNT_CHANNEL_0;
  config.pulse_gpio_num = ENCODER_PIN_A;
  config.ctrl_gpio_num = ENCODER_PIN_B;
  config.pos_mode = PCNT_COUNT_DEC;
  config.neg_mode = PCNT_COUNT_INC;
  config.lctrl_mode = PCNT_MODE_REVERSE;
  config.hctrl_mode = PCNT_MODE_KEEP;
  pcnt_unit_config(&config);

  config.channel = PCNT_CHANNEL_1;
  config.pulse_gpio_num = ENCODER_PIN_B;
  config.ctrl_gpio_num = ENCODER_PIN_A;
  config.pos_mode = PCNT_COUNT_INC;
  config.neg_mode = PCNT_COUNT_DEC;
  pcnt_unit_config(&config);

  // pcnt_unit_config turns the pins' pull-ups on, the divider decides the level
  gpio_pullup_dis(static_cast<gpio_num_t>(ENCODER_PIN_A));
  gpio_pullup_dis(static_cast<gpio_num_t>(ENCODER_PIN_B));

  pcnt_set_filter_value(UNIT, FILTER_CYCLES);
  pcnt_filter_enable(UNIT);
  pcnt_counter_pause(UNIT);
  pcnt_counter_clear(UNIT);
  pcnt_counter_resume(UNIT);
#endif
#ifdef ENCODER_POWER_PIN
  pinMode(ENCODER_POWER_PIN, OUTPUT);
  digitalWrite(ENCODER_POWER_PIN, LOW);
#endif
  setPower(true);
}

void Encoder::setPower(bool on) {
  if (on == powered_) return;
  powered_ = on;
  poweredAt_ = millis();
#ifdef ENCODER_POWER_PIN
  digitalWrite(ENCODER_POWER_PIN, on ? HIGH : LOW);
#endif
}

int Encoder::takeClicks() {
  if (!enabled_) return 0;
  int16_t count = 0;
  pcnt_get_counter_value(UNIT, &count);
  int delta = count - lastCount_;
  lastCount_ = count;
  if (delta > COUNT_LIMIT / 2) delta -= COUNT_LIMIT;  // it went back to 0 at a limit
  else if (delta < -COUNT_LIMIT / 2) delta += COUNT_LIMIT;
  if (!powered_ || millis() - poweredAt_ < SETTLE_MS) {
    counts_ = 0;
    return 0;
  }
#ifdef ENCODER_REVERSE
  delta = -delta;
#endif
  counts_ += delta;
  int clicks = counts_ / COUNTS_PER_CLICK;  // rounds towards 0, the rest stays for the next detent
  counts_ -= clicks * COUNTS_PER_CLICK;
  return clicks;
}
