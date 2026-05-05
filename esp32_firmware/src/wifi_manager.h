#pragma once
#include <Arduino.h>

class WiFiManager {
public:
    // Connect to WiFi. Blocks until connected or timeout.
    // Returns true on success.
    bool connect(const char* ssid, const char* password, uint32_t timeoutMs);

    // Returns true if currently connected.
    bool isConnected() const;

    // Call from loop() — reconnects silently if connection dropped.
    void maintain();

    // Current RSSI in dBm (0 if not connected).
    int8_t rssi() const;

private:
    const char* _ssid     = nullptr;
    const char* _password = nullptr;
    uint32_t    _timeoutMs = 15000;
};
