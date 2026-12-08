// Copy this file to config.h and fill in your values. Every include/config*.h
// except this template is git-ignored, so per-machine copies (config.cnc.h, ...) stay local.
#pragma once

#define WIFI_SSID         "your-wifi"
#define WIFI_PASSWORD     "your-password"

// IP address of the Klipper machine (an IP is more reliable than a .local name)
#define MOONRAKER_HOST    "192.168.1.50"
#define MOONRAKER_PORT    7125
// Only needed if Moonraker doesn't list the handwheel's network as trusted_clients
#define MOONRAKER_API_KEY ""

// Jog feeds in mm/min
#define JOG_FEED_XY       1500
#define JOG_FEED_Z        600
