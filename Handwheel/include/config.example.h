// Copy this file to config.h and fill in your values. Every include/config*.h
// except this template is git-ignored, so per-machine copies (config.cnc.h, ...) stay local.
#pragma once

#define WIFI_SSID "your-wifi"
#define WIFI_PASSWORD "your-password"

// IP address of the Klipper machine (an IP is more reliable than a .local name)
#define MOONRAKER_HOST "192.168.1.50"
#define MOONRAKER_PORT 7125
// Only needed if Moonraker doesn't list the handwheel's network as trusted_clients
#define MOONRAKER_API_KEY ""

// Jog feeds in mm/min
#define JOG_FEED_XY 1500
#define JOG_FEED_Z 600

// The three step sizes to choose from after selecting an axis, top to bottom
#define JOG_STEPS_MM {1.0f, 0.1f, 0.01f}  // X Y Z
#define JOG_STEPS_DEG {10.0f, 1.0f, 0.1f} // A B C
// Degrees between the angles A, B and C can stop at, 0 for any angle. An axis with one is jogged by 9, 3
// or 1 increments instead of the steps above. The same as the Increment in the machine model of the app.
#define JOG_INCREMENTS_DEG {0.0f, 0.0f, 0.0f} // A B C, e.g. {0.0f, 5.0f, 0.0f} for B every 5 degrees

// Hand wheel encoder (optional, leave out ENCODER_PIN_A/B without one). A and B each through a
// divider (10k to the pin, 20k from the pin to GND): the outputs are 5 V, the ESP32 takes 3.3 V.
// Without the dividers on the board the pins float and the axis could move by itself.
#define ENCODER_PIN_A 16
#define ENCODER_PIN_B 17
// #define ENCODER_REVERSE            // clockwise should move negative
// #define ENCODER_POWER_PIN 26       // switches its 5 V (P-MOSFET through an NPN, high = on)
