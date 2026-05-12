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
    static uint32_t lastAttemptMs = 0;
    static uint32_t reconnectStartMs = 0;
    static bool reconnecting = false;

    if (isConnected()) {
        reconnecting = false;
        return;
    }

    if (!isConnected()) {
        uint32_t now = millis();

        if (!reconnecting && (now - lastAttemptMs >= 2000)) {
            LOGI("WiFi lost, reconnecting...");
            WiFi.reconnect();
            reconnecting = true;
            reconnectStartMs = now;
            lastAttemptMs = now;
        }

        if (isConnected()) {
            LOGI("WiFi reconnected. IP: %s", WiFi.localIP().toString().c_str());
            reconnecting = false;
        } else {
            uint32_t attemptBudgetMs = _timeoutMs > 2000 ? 2000 : _timeoutMs;
            if (reconnecting && (now - reconnectStartMs >= attemptBudgetMs)) {
                reconnecting = false;
                LOGE("WiFi reconnection attempt timed out");
            }
        }
    }
}

int8_t WiFiManager::rssi() const {
    return isConnected() ? static_cast<int8_t>(WiFi.RSSI()) : 0;
}
