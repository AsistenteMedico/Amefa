#include "wifi_manager.h"
#include <WiFi.h>
#include "include/config.h"

bool WiFiManager::connect(const char* ssid, const char* password, uint32_t timeoutMs) {
    _ssid      = ssid;
    _password  = password;
    _timeoutMs = timeoutMs;

    LOGI("Connecting to WiFi SSID: %s", ssid);
    WiFi.mode(WIFI_STA);
    WiFi.begin(ssid, password);

    uint32_t start = millis();
    while (WiFi.status() != WL_CONNECTED) {
        if (millis() - start > timeoutMs) {
            LOGE("WiFi connection timeout");
            return false;
        }
        delay(200);
    }
    LOGI("WiFi connected. IP: %s  RSSI: %d dBm",
         WiFi.localIP().toString().c_str(), WiFi.RSSI());
    return true;
}

bool WiFiManager::isConnected() const {
    return WiFi.status() == WL_CONNECTED;
}

void WiFiManager::maintain() {
    if (!isConnected()) {
        LOGI("WiFi lost, reconnecting...");
        WiFi.reconnect();
        uint32_t start = millis();
        while (WiFi.status() != WL_CONNECTED && millis() - start < _timeoutMs) {
            delay(200);
        }
        if (isConnected()) {
            LOGI("WiFi reconnected. IP: %s", WiFi.localIP().toString().c_str());
        } else {
            LOGE("WiFi reconnection failed");
        }
    }
}

int8_t WiFiManager::rssi() const {
    return isConnected() ? static_cast<int8_t>(WiFi.RSSI()) : 0;
}
