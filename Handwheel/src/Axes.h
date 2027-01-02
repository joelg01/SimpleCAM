// The axes the handwheel jogs and its step sizes.
#pragma once

#include <math.h>

#include "config.h"

static const char AXES[] = {'X', 'Y', 'Z', 'A', 'B', 'C'};
static const int AXIS_COUNT = sizeof(AXES);
static const int FIRST_ROTARY = 3;  // A B C turn in degrees, through Rotate_Axes

inline bool isRotary(int axis) { return axis >= FIRST_ROTARY; }

// The three step sizes, top to bottom on the step screen. config.h can set its own.
#ifndef JOG_STEPS_MM
#define JOG_STEPS_MM {1.0f, 0.1f, 0.01f}
#endif
#ifndef JOG_STEPS_DEG
#define JOG_STEPS_DEG {10.0f, 1.0f, 0.1f}
#endif

// Degrees between the angles A, B and C can stop at, for an axis that locks at fixed angles (counted
// from 0), 0 for any angle. config.h sets them, like the increments in the machine model of the app.
#ifndef JOG_INCREMENTS_DEG
#define JOG_INCREMENTS_DEG {0.0f, 0.0f, 0.0f}
#endif

static const int STEP_COUNT = 3;
static const float STEPS_MM[STEP_COUNT] = JOG_STEPS_MM;    // X Y Z
static const float STEPS_DEG[STEP_COUNT] = JOG_STEPS_DEG;  // A B C

static const float INCREMENTS_DEG[] = JOG_INCREMENTS_DEG;  // A B C
static_assert(sizeof(INCREMENTS_DEG) == (AXIS_COUNT - FIRST_ROTARY) * sizeof(float), "JOG_INCREMENTS_DEG needs A, B and C");
static const int INCREMENT_STEPS[STEP_COUNT] = {9, 3, 1};  // steps of an axis with an increment, in increments

inline float increment(int axis) { return isRotary(axis) ? INCREMENTS_DEG[axis - FIRST_ROTARY] : 0.0f; }

inline float stepSize(int axis, int stepIndex) {
  if (increment(axis) > 0) return INCREMENT_STEPS[stepIndex] * increment(axis);
  return (isRotary(axis) ? STEPS_DEG : STEPS_MM)[stepIndex];
}

// The angle a rotary axis turns to from angle by distance (steps of stepSize). With an increment only
// angles it can stop at: from between two stops the first increment only goes to the next one. The
// jog buttons of the app do the same (next_stop in Backend/machineModel.py)
inline double turnTarget(int axis, double angle, double distance) {
  double step = increment(axis);
  if (step <= 0) return angle + distance;
  const double tolerance = 0.001 / step;
  double stop = distance > 0   ? floor(angle / step + tolerance)
                : distance < 0 ? ceil(angle / step - tolerance)
                               : round(angle / step);
  return (stop + round(distance / step)) * step;
}
