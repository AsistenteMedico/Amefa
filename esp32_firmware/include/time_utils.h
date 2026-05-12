#pragma once
#include <Arduino.h>
#include <time.h>

class TimeUtils {
public:
    // Initializes NTP/SNTP sync. Call once in setup().
    // Returns true if time was synchronized successfully within timeout.
    static bool initializeTime(uint32_t timeoutMs = 10000);

    // Get current Unix timestamp (seconds since epoch).
    // Falls back to millis()/1000 if NTP sync has failed and no manual sync done.
    static uint32_t getUnixTimestamp();

    // Set time manually (useful if no NTP available).
    // timestamp: seconds since Unix epoch
    static void setTime(uint32_t timestamp);

    // Returns true if time has been synced (either via NTP or manually).
    static bool isTimeSynced();

private:
    static bool _timeSynced;
    static uint32_t _bootTimeSeconds;
    static uint32_t _bootMillis;

    static bool _waitForNTP(uint32_t timeoutMs);
};
