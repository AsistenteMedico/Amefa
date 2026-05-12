#include "time_utils.h"
#include "include/config.h"
#include <configTime.h>

bool TimeUtils::_timeSynced = false;
uint32_t TimeUtils::_bootTimeSeconds = 0;
uint32_t TimeUtils::_bootMillis = 0;

bool TimeUtils::initializeTime(uint32_t timeoutMs) {
    const char* ntpServer = "pool.ntp.org";
    const long gmtOffset_sec = 0;              // UTC
    const int daylightOffset_sec = 0;

    LOGI("TimeUtils: syncing with NTP server %s (timeout=%u ms)", ntpServer, timeoutMs);
    
    configTime(gmtOffset_sec, daylightOffset_sec, ntpServer);

    if (_waitForNTP(timeoutMs)) {
        time_t now = time(nullptr);
        _bootTimeSeconds = (uint32_t)now;
        _bootMillis = millis();
        _timeSynced = true;
        LOGI("TimeUtils: NTP sync success. Time: %u (unix)", _bootTimeSeconds);
        return true;
    }

    LOGE("TimeUtils: NTP sync timeout after %u ms", timeoutMs);
    _timeSynced = false;
    return false;
}

bool TimeUtils::_waitForNTP(uint32_t timeoutMs) {
    uint32_t start = millis();
    time_t now;

    while (millis() - start < timeoutMs) {
        now = time(nullptr);
        // ESP32 returns a valid timestamp (> year 2000 epoch) when synced
        if (now > 946684800UL) {  // 2000-01-01 00:00:00 UTC
            return true;
        }
        delay(100);
    }
    return false;
}

uint32_t TimeUtils::getUnixTimestamp() {
    if (_timeSynced) {
        uint32_t elapsedMs = millis() - _bootMillis;
        uint32_t elapsedSec = elapsedMs / 1000U;
        return _bootTimeSeconds + elapsedSec;
    }

    // Fallback: use millis() with a minimum sanity check
    // This won't overflow for 49 days, but timestamps after that wrap.
    // Better to have wrong time than crash—log a warning.
    static bool warned = false;
    if (!warned) {
        LOGW("TimeUtils: using fallback millis()/1000; sync recommended");
        warned = true;
    }
    return (uint32_t)(millis() / 1000U);
}

void TimeUtils::setTime(uint32_t timestamp) {
    time_t t = (time_t)timestamp;
    struct tm timeinfo;
    gmtime_r(&t, &timeinfo);
    
    const int year = 1900 + timeinfo.tm_year;
    const int month = timeinfo.tm_mon + 1;
    const int day = timeinfo.tm_mday;
    const int hour = timeinfo.tm_hour;
    const int minute = timeinfo.tm_min;
    const int second = timeinfo.tm_sec;

    timegm(&timeinfo);
    _bootTimeSeconds = timestamp;
    _bootMillis = millis();
    _timeSynced = true;
    LOGI("TimeUtils: time set manually to %04d-%02d-%02d %02d:%02d:%02d UTC",
         year, month, day, hour, minute, second);
}

bool TimeUtils::isTimeSynced() {
    return _timeSynced;
}
